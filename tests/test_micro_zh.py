"""CLI and unit regressions for scripts/check_micro_zh.py; uses synthetic fixtures only."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_micro_zh.py"
PYTHON = [sys.executable, "-I", "-B", "-X", "utf8"]


def _make_docx(path: Path, body_xml: str) -> None:
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body_xml}</w:body></w:document>"
    )
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", doc_xml)


class CheckMicroZhTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="micro-zh-test-")
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)

    def run_cli(self, *args, cwd=None):
        return subprocess.run(
            PYTHON + [str(SCRIPT)] + [str(a) for a in args],
            cwd=cwd or self.work,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
        )

    def run_json(self, path: Path, *extra):
        res = self.run_cli(path, "--json", *extra)
        self.assertEqual(res.returncode, 0, res.stderr)
        return json.loads(res.stdout)

    def test_01_help_exit_zero(self):
        res = self.run_cli("--help")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("--topic", res.stdout)
        self.assertIn("--json", res.stdout)

    def test_02_markdown_references_truncated(self):
        md = self.work / "draft.md"
        md.write_text(
            "# 论文标题\n\n"
            "摘　要：本文分析果实表面特征。\n\n"
            "正文第一段说明常规表型差异。\n\n"
            "## 参考文献（References）\n\n"
            "Zhang A. 2025. Cuticular wax review: insight. Journal, 10(2): 1-10.\n"
            "Li B. 2026. Another study: note. Plant, 20(1): 15-20.\n",
            encoding="utf-8",
        )
        rep = self.run_json(md)
        self.assertEqual(rep["paragraphs_analyzed"], 2)
        self.assertEqual(rep["counts"]["段中冒号"], 0)
        self.assertEqual(rep["total"], 0)

    def test_03_abstract_label_exempt_but_body_checked(self):
        txt = self.work / "abs.txt"
        txt.write_text(
            "摘　要：本研究详尽讨论了结果：其包含超长说明（这里塞了一段超过八个汉字的冗余解释文字）。\n",
            encoding="utf-8",
        )
        rep = self.run_json(txt)
        self.assertEqual(rep["paragraphs_analyzed"], 1)
        self.assertEqual(rep["counts"]["段中冒号"], 1)
        self.assertEqual(rep["counts"]["空泛高大上套话"], 1)
        self.assertEqual(rep["counts"]["超长解释性小括号"], 1)

    def test_04_synthetic_docx_zero_dep_and_excludes_table_del_refs(self):
        docx = self.work / "sample.docx"
        body = (
            '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>1 引言</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>摘　要：此处用“阻水”概念作详尽概括。</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>正文第一段内容正常</w:t></w:r>'
            '<w:del><w:r><w:t>：已删除的冒号与详尽</w:t></w:r></w:del>'
            '<w:r><w:t>且结构清晰。</w:t></w:r></w:p>'
            '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>表格里的详尽和阻水：不能算正文</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
            '<w:p><w:r><w:t>图 1　表皮蜡质示意：仅图注</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>参考文献（References）</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>Zhang A. 2025. Title: subtitle. J Hort, 1(1): 1-5.</w:t></w:r></w:p>'
        )
        _make_docx(docx, body)
        rep = self.run_json(docx)
        self.assertTrue(rep["tables_excluded"])
        self.assertEqual(rep["paragraphs_analyzed"], 2)
        self.assertEqual(rep["counts"]["段中冒号"], 0)
        self.assertEqual(rep["counts"]["空泛高大上套话"], 1)
        self.assertEqual(rep["counts"]["普通词双引号"], 1)
        self.assertEqual(rep["counts"]["英文压缩词与禁词"], 1)

    def test_05_colon_boundaries(self):
        txt = self.work / "colon.txt"
        txt.write_text(
            "：句首零位冒号测试。\n\n"
            "过表达 MdMYB30：结果显示蜡质增加。\n\n"
            "详见 https://example.org 于 12:30 取样，按 1:2 配比（注：说明）和 doi:10.1000/x，包括下列三项：\n",
            encoding="utf-8",
        )
        rep = self.run_json(txt)
        self.assertEqual(rep["counts"]["段中冒号"], 2)
        hits = [it["paragraph"] for it in rep["findings"]["段中冒号"]]
        self.assertEqual(hits, [1, 2])

    def test_06_parallel_rules(self):
        txt_ok = self.work / "para_ok.txt"
        txt_ok.write_text(
            "一方面提高表皮抗性，另一方面保持水分平衡。\n\n"
            "最后完成生理测定。\n\n"
            "首先准备果实样品。\n",
            encoding="utf-8",
        )
        rep_ok = self.run_json(txt_ok)
        self.assertEqual(rep_ok["counts"]["机械对称连接词"], 0)

        txt_bad = self.work / "para_bad.txt"
        txt_bad.write_text(
            "一方面控制角质厚度，另一方面调控晶体密度。\n\n"
            "一方面减少失水，另一方面提升外观。\n\n"
            "首先测定含量。\n\n"
            "其次分析表达。\n\n"
            "第一方面看结构。\n\n"
            "第二方面看调控。\n",
            encoding="utf-8",
        )
        rep_bad = self.run_json(txt_bad)
        self.assertEqual(rep_bad["counts"]["机械对称连接词"], 3)

    def test_07_paren_full_half_and_citations(self):
        txt = self.work / "paren.txt"
        txt.write_text(
            "引用格式（Zhang 等，2025）和英文引用 (Li et al., 2024; 表 1) 应豁免，"
            "但（2021 年以来多项研究表明该处理受环境波动影响极大）"
            "和(这是半角括号里超过八个汉字的冗余解释内容)以及可提取蜡量（半定量）必须检出。\n",
            encoding="utf-8",
        )
        rep = self.run_json(txt)
        self.assertEqual(rep["counts"]["超长解释性小括号"], 3)

    def test_08_quote_rules(self):
        txt = self.work / "quote.txt"
        txt.write_text(
            "这种“阻水”和“金冠”写法与“V”形微裂纹以及“这是一句超过十二个汉字的完整直接引语内容”不同。\n",
            encoding="utf-8",
        )
        rep = self.run_json(txt)
        matches = [it["match"] for it in rep["findings"]["普通词双引号"]]
        self.assertEqual(matches, ["“阻水”", "“金冠”"])

    def test_09_topic_wax_and_json_contract(self):
        txt = self.work / "wax.txt"
        txt.write_text("短时浸提易混提内外蜡，且多为奇碳烷烃与晶貌变化。\n", encoding="utf-8")
        rep_plain = self.run_json(txt)
        self.assertEqual(rep_plain["counts"]["英文压缩词与禁词"], 0)
        rep_wax = self.run_json(txt, "--topic", "wax")
        self.assertEqual(rep_wax["schema_version"], "1.0")
        self.assertEqual(rep_wax["topic"], "wax")
        self.assertTrue(rep_wax["tables_excluded"])
        self.assertIn("启发式", rep_wax["disclaimer"])
        self.assertEqual(rep_wax["counts"]["英文压缩词与禁词"], 3)

    def test_10_strict_error_handling_no_traceback(self):
        cases = [
            ("unsupported.pdf", b"%PDF-1.4\n"),
            ("unsupported.xyz", b"hello"),
            ("missing.txt", None),
            ("bad_utf8.txt", b"\xe4\xb8\xad\xff\xfe"),
            ("broken.docx", b"not a zip file"),
            ("blank.txt", b"   \n\t "),
            ("punct.txt", "。，！？——（）".encode("utf-8")),
        ]
        for name, payload in cases:
            p = self.work / name
            if payload is not None:
                p.write_bytes(payload)
            with self.subTest(name=name):
                res = self.run_cli(p, "--json")
                self.assertEqual(res.returncode, 1)
                self.assertEqual(res.stdout, "")
                self.assertIn("check_micro_zh:", res.stderr)
                self.assertNotIn("Traceback", res.stderr)

    def test_11_readonly_and_silent_import(self):
        txt = self.work / "ro.txt"
        txt.write_text("本研究表明结果可靠。\n", encoding="utf-8")
        before_hash = hashlib.sha256(txt.read_bytes()).hexdigest()
        before_files = sorted(p.name for p in self.work.iterdir())
        res = self.run_cli(txt, "--json")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(hashlib.sha256(txt.read_bytes()).hexdigest(), before_hash)
        self.assertEqual(sorted(p.name for p in self.work.iterdir()), before_files)

        code = (
            "import argparse, contextlib, importlib.util, io, json, re, sys, xml.etree.ElementTree, zipfile\n"
            "from pathlib import Path\n"
            "script = Path(sys.argv[1]).resolve()\n"
            "allowed = {str(script).casefold()}\n"
            "def guard(ev, args):\n"
            "    if ev == 'open':\n"
            "        p, _, flags = args\n"
            "        if flags & (1 | 2 | 64 | 512 | 1024):\n"
            "            raise AssertionError('write on import')\n"
            "        if isinstance(p, str) and Path(p).resolve().suffix != '.pyc' and str(Path(p).resolve()).casefold() not in allowed:\n"
            "            raise AssertionError('unexpected read on import: ' + p)\n"
            "    if ev in {'os.listdir','os.scandir','os.mkdir','os.remove','os.rename','os.chdir'}:\n"
            "        raise AssertionError('side effect on import: ' + ev)\n"
            "sys.addaudithook(guard)\n"
            "out, err = io.StringIO(), io.StringIO()\n"
            "with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):\n"
            "    spec = importlib.util.spec_from_file_location('check_micro_zh', script)\n"
            "    mod = importlib.util.module_from_spec(spec)\n"
            "    spec.loader.exec_module(mod)\n"
            "    assert callable(mod.main)\n"
            "assert not out.getvalue() and not err.getvalue()\n"
        )
        imp = subprocess.run(
            PYTHON + ["-c", code, str(SCRIPT)],
            cwd=self.work,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
        )
        self.assertEqual(imp.returncode, 0, imp.stderr)
        self.assertEqual(imp.stdout, "")
        self.assertEqual(imp.stderr, "")


if __name__ == "__main__":
    unittest.main()
