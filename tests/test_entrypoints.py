"""CLI regressions; fixtures are synthetic and never use manuscripts."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
PYTHON = [sys.executable, "-I", "-B", "-X", "utf8"]
ENTRYPOINTS = ("check.py", "check-en-research.py", "check-en-review.py", "check-zh-research.py")
PROFILES = ("zh-research", "zh-review", "en-research-hpj", "en-review-hpj", "en-nature", "zh-generic", "en-generic")


class EntrypointTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="journal-style-test-")
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.draft = self.work / "draft.txt"
        self.draft.write_text("We agree. Moreover, we checked the results.", encoding="utf-8")

    def cli(self, *args, script="check.py", scripts=SCRIPTS, cwd=None):
        return subprocess.run(
            PYTHON + [str(scripts / script)] + [str(arg) for arg in args],
            cwd=cwd or self.work, capture_output=True, text=True,
            encoding="utf-8", timeout=30,
        )

    def test_A01_help_exit_zero(self):
        for script in ENTRYPOINTS:
            with self.subTest(script=script):
                result = self.cli("--help", script=script)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("--profile", result.stdout)

    def test_A02_profile_missing_value_exit_two(self):
        for script in ENTRYPOINTS:
            with self.subTest(script=script):
                result = self.cli(self.draft, "--profile", script=script)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_A03_unknown_profile_exit_two(self):
        for script in ENTRYPOINTS:
            with self.subTest(script=script):
                result = self.cli(self.draft, "--profile", "unknown-journal", script=script)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_A04_json_is_one_document(self):
        result = self.cli(self.draft, "--profile", "en-research-hpj", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["schema_version"], "1.0")
        self.assertIn("warnings", report)

    def test_A05_blank_and_punctuation_exit_one(self):
        for text in ("", " \n\t\ufeff", ".,!?；，。！？——()[]"):
            with self.subTest(text=text):
                self.draft.write_text(text, encoding="utf-8")
                result = self.cli(self.draft, "--profile", "en-generic", "--json")
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)

    def test_A06_unknown_extension_exit_one(self):
        path = self.work / "input.xyz"
        path.write_text("We agree.", encoding="utf-8")
        result = self.cli(path, "--profile", "en-generic", "--json")
        self.assertEqual(result.returncode, 1)
        self.assertIn("扩展名", result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)

    def test_A07_chinese_path_with_spaces(self):
        path = self.work / "中文 空格稿件.txt"
        path.write_text("本研究表明结果可靠。", encoding="utf-8-sig")
        result = self.cli(path, "--profile", "zh-generic", "--scope", "body", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["metrics"]["han_count"]["value"], 9)

    def test_A08_manuscript_hash_unchanged_no_output_files(self):
        before_hash = hashlib.sha256(self.draft.read_bytes()).hexdigest()
        before_files = sorted(path.name for path in self.work.iterdir())
        result = self.cli(self.draft, "--profile", "en-generic", "--scope", "body", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(hashlib.sha256(self.draft.read_bytes()).hexdigest(), before_hash)
        self.assertEqual(sorted(path.name for path in self.work.iterdir()), before_files)

    def test_A09_four_entrypoints_have_identical_metrics(self):
        for profile in PROFILES:
            reports = []
            for script in ENTRYPOINTS:
                with self.subTest(profile=profile, script=script):
                    result = self.cli(self.draft, "--profile", profile, "--scope", "body", "--json", script=script)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    reports.append(json.loads(result.stdout)["metrics"])
            for report in reports[1:]:
                self.assertEqual(report, reports[0])

    def test_A10_imports_are_silent_and_do_not_access_manuscripts_or_write(self):
        # Import required stdlib modules before installing a process-local audit guard.
        # The guard permits only source/bytecode reads for the four tested scripts.
        code = r'''
import argparse, contextlib, importlib.util, io, json, math, numbers
from pathlib import Path
import re, runpy, statistics, sys, xml.etree.ElementTree, zipfile
root = Path(sys.argv[1]).resolve()
paths = [root / name for name in sys.argv[2:]]
allowed = {str(path).casefold() for path in paths}

def guard(event, args):
    if event == "open":
        path, mode, flags = args
        if isinstance(path, int):
            raise AssertionError("unexpected file descriptor access")
        file = Path(path).resolve()
        if flags & (1 | 2 | 64 | 512 | 1024):
            raise AssertionError("import attempted to write a file")
        bytecode = file.parent == root / "__pycache__" and file.suffix == ".pyc"
        if str(file).casefold() not in allowed and not bytecode:
            raise AssertionError("unexpected import read: " + str(file))
    if event in {"os.listdir", "os.scandir", "os.mkdir", "os.remove", "os.rename", "os.chdir"}:
        raise AssertionError("unexpected import side effect: " + event)

sys.addaudithook(guard)
stdout, stderr = io.StringIO(), io.StringIO()
with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
    for i, path in enumerate(paths):
        spec = importlib.util.spec_from_file_location("entrypoint_" + str(i), path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        assert callable(module.main)
assert not stdout.getvalue(), stdout.getvalue()
assert not stderr.getvalue(), stderr.getvalue()
'''
        before = sorted(path.name for path in self.work.iterdir())
        result = subprocess.run(PYTHON + ["-c", code, str(SCRIPTS), *ENTRYPOINTS],
                                cwd=self.work, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")
        self.assertEqual(sorted(path.name for path in self.work.iterdir()), before)

    def test_A11_strict_utf8_and_bom(self):
        self.draft.write_bytes(b"We agree.\xff")
        result = self.cli(self.draft, "--profile", "en-generic", "--json")
        self.assertEqual(result.returncode, 1)
        self.assertIn("解码", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.stdout, "")
        self.draft.write_text("We agree.", encoding="utf-8-sig")
        result = self.cli(self.draft, "--profile", "en-generic", "--scope", "body", "--json")
        self.assertEqual(json.loads(result.stdout)["metrics"]["word_count"]["value"], 2)

    def test_A12_profile_is_required_for_all_entrypoints(self):
        for script in ENTRYPOINTS:
            result = self.cli(self.draft, "--json", script=script)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("--profile", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_A13_missing_and_corrupt_files_are_concise_errors(self):
        for name in ("missing.txt", "broken.docx", "broken.pdf"):
            path = self.work / name
            if name != "missing.txt":
                path.write_bytes(b"not a document")
            with self.subTest(name=name):
                result = self.cli(path, "--profile", "en-generic", "--json")
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)
                self.assertIn("check:", result.stderr)

    def test_A14_unknown_scope_is_an_argument_error(self):
        result = self.cli(self.draft, "--profile", "en-generic", "--scope", "everything")
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("Traceback", result.stderr)

    def test_P01_unrelated_working_directory(self):
        elsewhere = self.work / "elsewhere"
        elsewhere.mkdir()
        result = self.cli(self.draft, "--profile", "en-generic", "--scope", "body", "--json", cwd=elsewhere)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["profile"], "en-generic")
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_P02_complete_copy_to_chinese_space_path_cli_only(self):
        # Do not launch the copied suite here: an external harness runs that once.
        target = self.work / "完整候选 中文 空格"
        shutil.copytree(ROOT, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        self.assertTrue((target / "tests" / "test_check.py").is_file())
        self.assertTrue((target / "references" / "baselines.json").is_file())
        for script in ENTRYPOINTS:
            result = self.cli(self.draft, "--profile", "en-generic", "--scope", "body", "--json",
                              script=script, scripts=target / "scripts")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["metrics"]["word_count"]["value"], 7)

    def test_P03_missing_or_corrupt_baseline_fails_closed(self):
        target = self.work / "candidate"
        shutil.copytree(ROOT, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        baseline = target / "references" / "baselines.json"
        for content in (None, "{broken", "{}", '{"schema_version":"wrong"}'):
            with self.subTest(content=content):
                if content is None:
                    baseline.unlink()
                else:
                    baseline.write_text(content, encoding="utf-8")
                result = self.cli(self.draft, "--profile", "en-generic", "--scope", "body", "--json",
                                  scripts=target / "scripts")
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertIn("Baseline error", result.stderr)
                self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
