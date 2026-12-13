"""Synthetic unit/extraction regressions for the public checker interfaces."""
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock
import warnings
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check.py"
SPEC = importlib.util.spec_from_file_location("journal_style_check", SCRIPT)
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)
PYTHON = [sys.executable, "-I", "-B", "-X", "utf8"]


def verified_profile(metric_id="word_count", unit="words", scope="body", q25=0, q75=10):
    # Synthetic evidence remains in memory; never written to runtime baselines.
    return {
        "status": "verified", "comparison_enabled": True,
        "metrics": {metric_id: {
            "status": "verified", "unit": unit, "scope": scope,
            "extractor_version": "text-v1", "vocabulary_version": "lexicon-v1",
            "q25": q25, "q75": q75,
        }},
    }


class MetricTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.baselines = CHECK.load_baselines()

    def report(self, text="We agree.", profile="en-generic", scope="body", baseline=None):
        data = self.baselines
        if baseline is not None:
            data = copy.deepcopy(data)
            data["profiles"][profile] = baseline
        return CHECK.analyze(text, profile, scope, data)

    def test_M01_ten_per_twenty_thousand_is_five(self):
        self.assertEqual(CHECK.density_per_10000(10, 20000), 5)

    def test_M02_zero_density_is_preserved(self):
        self.assertEqual(CHECK.density_per_10000(0, 20000), 0)
        metric = self.report("Results agree.")["metrics"]["we_density"]
        self.assertEqual(metric["value"], 0)
        self.assertEqual(metric["numerator"], 0)
        self.assertEqual(metric["measurement_status"], "measured")

    def test_M03_zero_or_missing_denominator_is_null(self):
        self.assertIsNone(CHECK.density_per_10000(10, 0))
        self.assertIsNone(CHECK.density_per_10000(0, 0))
        self.assertIsNone(CHECK.density_per_10000(10, None))
        self.assertIsNone(CHECK.density_per_10000(None, 20000))
        self.assertIsNone(CHECK.density_per_10000(None, None))

    def test_M04_zero_median_is_not_removed(self):
        self.assertEqual(CHECK.summarize_valid([0, 0, 10]),
                         {"n_valid": 3, "n_missing": 0, "median": 0, "q25": 0, "q75": 5})

    def test_M05_missing_is_not_zero(self):
        self.assertEqual(CHECK.summarize_valid([None, 0, 10]),
                         {"n_valid": 2, "n_missing": 1, "median": 5, "q25": 2.5, "q75": 7.5})

    def test_M06_chinese_lexicons_have_stable_ids_and_counts(self):
        research = "本研究本文表明结果显示结果表明为了为探究为明确旨在有待亟待仍需然而但同时此外。"
        review = "本文中本文以期为提供理论参考同时此外然而但有待亟待仍需表明。"
        expected_research = {"self_reference_density": 2, "report_verb_density": 2,
                             "result_phrase_density": 2, "purpose_density": 4,
                             "gap_density": 3, "however_density": 2, "moreover_density": 2}
        expected_review = {"self_reference_density": 2, "report_verb_density": 1,
                           "result_phrase_density": 0, "purpose_density": 2,
                           "gap_density": 3, "however_density": 2, "moreover_density": 2}
        for profile, text, counts in (("zh-research", research, expected_research),
                                      ("zh-generic", research, expected_research),
                                      ("zh-review", review, expected_review)):
            metrics = self.report(text, profile)["metrics"]
            for metric_id, count in counts.items():
                with self.subTest(profile=profile, metric=metric_id):
                    self.assertEqual(metrics[metric_id]["numerator"], count)
                    self.assertEqual(metrics[metric_id]["unit"], "occurrences_per_10000_han")
            self.assertNotIn("word_count", metrics)
            self.assertNotIn("we_density", metrics)

    def test_M07_appended_bibliography_does_not_change_body_metrics(self):
        body = "We agree. Moreover, results remain stable."
        original = self.report(body)["metrics"]
        for heading in ("References", "REFERENCES", "R E F E R E N C E S", "8. References",
                        "[12] References:", "IV References", "参考文献", "五、参 考 文 献"):
            with self.subTest(heading=heading):
                appended = self.report(body + "\n" + heading + "\nWe however notably report. Fig. 99. Table 88.")
                self.assertEqual(appended["metrics"], original)
        zh = "本研究表明结果可靠。"
        self.assertEqual(self.report(zh, "zh-research")["metrics"],
                         self.report(zh + "\n参考文献\n结果显示此外然而。", "zh-research")["metrics"])

    def test_M08_sentence_mentions_of_references_are_not_boundaries(self):
        body = "We agree. The references were checked. We conclude."
        self.assertEqual(self.report(body)["metrics"]["word_count"]["value"], 8)
        text = "Title\nIntroduction\n" + body + "\nReferences\nOther words."
        self.assertEqual(self.report(text, scope="full")["metrics"]["word_count"]["value"], 8)
        self.assertEqual(self.report(text, scope="full")["metrics"]["sentence_count"]["value"], 3)

    def test_M09_abstract_excerpt_and_unknown_full_do_not_use_body_baseline(self):
        for scope in ("abstract", "excerpt", "full"):
            with self.subTest(scope=scope):
                metric = self.report(scope=scope, baseline=verified_profile())["metrics"]["word_count"]
                self.assertEqual(metric["comparison_status"], "not_compared")
                if scope == "full":
                    self.assertIsNone(metric["value"])
                    self.assertEqual(metric["measurement_status"], "unavailable")
                else:
                    self.assertIn("scope mismatch", metric["reason"])

    def test_M10_short_english_sentences_are_retained(self):
        metrics = self.report()["metrics"]
        for metric_id, expected in (("word_count", 2), ("sentence_count", 1),
                                    ("avg_sentence_words", 2), ("short_sentence_pct", 100),
                                    ("long_sentence_pct", 0)):
            self.assertEqual(metrics[metric_id]["value"], expected)
        metrics = self.report("We agree. Yes.")["metrics"]
        self.assertEqual(metrics["sentence_count"]["value"], 2)
        self.assertEqual(metrics["avg_sentence_words"]["value"], 1.5)

    def test_M11_all_legacy_numbers_are_disabled(self):
        profiles = self.baselines["profiles"]
        self.assertEqual(len(profiles), 7)
        numerical = 0
        for name, baseline in profiles.items():
            self.assertIs(baseline["comparison_enabled"], False)
            for metric in baseline["metrics"].values():
                if "legacy_value" in metric:
                    numerical += 1
                    self.assertEqual(metric["status"], "legacy_unverified")
            for metric in self.report("We agree. 本文表明。", name)["metrics"].values():
                self.assertEqual(metric["comparison_status"], "not_compared")
        self.assertEqual(numerical, 54)
        enabled_legacy = verified_profile()
        enabled_legacy["metrics"]["word_count"]["status"] = "legacy_unverified"
        comparison = CHECK.compare_metric("word_count", self.report()["metrics"]["word_count"], enabled_legacy)
        self.assertEqual(comparison["comparison_status"], "not_compared")
        self.assertIn("not verified", comparison["reason"])

    def test_M12_mismatched_metadata_has_specific_reason(self):
        measurement = self.report()["metrics"]["word_count"]
        for field, mismatch in (("unit", "han"), ("scope", "abstract"),
                                 ("extractor_version", "text-v0"), ("vocabulary_version", "lexicon-v0")):
            with self.subTest(field=field):
                profile = verified_profile()
                profile["metrics"]["word_count"][field] = mismatch
                comparison = CHECK.compare_metric("word_count", measurement, profile)
                self.assertEqual(comparison["comparison_status"], "not_compared")
                self.assertIn(field + " mismatch", comparison["reason"])
                self.assertIn(mismatch, comparison["reason"])

    def test_M13_invalid_numeric_inputs_are_rejected(self):
        for invalid in (True, False, "0", float("nan"), float("inf"), -float("inf"), object()):
            with self.subTest(value=repr(invalid)):
                with self.assertRaises(ValueError):
                    CHECK.summarize_valid([0, invalid])
                with self.assertRaises(ValueError):
                    CHECK.density_per_10000(invalid, 10)
                with self.assertRaises(ValueError):
                    CHECK.density_per_10000(1, invalid)
        for count, denominator in ((-1, 10), (0, -1), (-1, None), (-1, 0)):
            with self.assertRaises(ValueError):
                CHECK.density_per_10000(count, denominator)

    def test_M14_inclusive_quartiles_and_small_samples(self):
        self.assertEqual(CHECK.summarize_valid([1, 2, 3, 4]),
                         {"n_valid": 4, "n_missing": 0, "median": 2.5, "q25": 1.75, "q75": 3.25})
        for values, n, missing, median in (([], 0, 0, None), ([None], 0, 1, None), ([0], 1, 0, 0)):
            self.assertEqual(CHECK.summarize_valid(values),
                             {"n_valid": n, "n_missing": missing, "median": median, "q25": None, "q75": None})

    def test_M15_report_schema_and_language_units(self):
        for profile in CHECK.PROFILES:
            report = self.report("We agree. 本文表明。", profile)
            self.assertEqual(report["schema_version"], "1.0")
            self.assertEqual(report["extractor_version"], "text-v1")
            self.assertEqual(report["vocabulary_version"], "lexicon-v1")
            self.assertIsInstance(report["warnings"], list)
            self.assertNotIn("passed", report)
            for metric_id, metric in report["metrics"].items():
                self.assertEqual(metric["id"], metric_id)
                for key in ("value", "numerator", "denominator", "unit", "measurement_status",
                            "comparison_status", "reason", "scope", "extractor_version", "vocabulary_version"):
                    self.assertIn(key, metric)
                self.assertIn(metric["measurement_status"], {"measured", "unavailable", "manual_review"})
                self.assertIn(metric["comparison_status"], {"within_reference", "outside_reference", "not_compared"})
            if profile.startswith("en"):
                self.assertNotIn("han_count", report["metrics"])
                self.assertNotIn("abstract_han_count", report["metrics"])
                self.assertEqual(report["metrics"]["avg_sentence_words"]["unit"], "words_per_sentence")
                self.assertEqual(report["metrics"]["we_density"]["unit"], "occurrences_per_10000_words")
            else:
                self.assertEqual(report["metrics"]["avg_sentence_han"]["unit"], "han_per_sentence")

    def test_M16_english_boundaries_match_punctuation_not_substrings(self):
        metrics = self.report("Moreover, furthermore; in addition. However, notably importantly interestingly. "
                              "We weed. This review and we review. Here we agree. "
                              "Future remains an open question with a knowledge gap we warrant.")["metrics"]
        for metric_id, expected in (("moreover_density", 3), ("however_density", 1),
                                    ("notable_density", 3), ("we_density", 4),
                                    ("self_reference_density", 2), ("here_we_density", 1),
                                    ("gap_density", 5)):
            self.assertEqual(metrics[metric_id]["numerator"], expected, metric_id)

    def test_M17_full_excludes_title_authors_abstract_keywords_references(self):
        text = "A very long title\nAuthor Person\nAbstract\nAn abstract only.\nKeywords\nplant; gene\n1. Introduction\nWe agree.\n8 REFERENCES\nSmith and others wrote this."
        report = self.report(text, scope="full", baseline=verified_profile(q25=2, q75=2))
        self.assertEqual(report["metrics"]["word_count"]["value"], 2)
        self.assertEqual(report["metrics"]["abstract_word_count"]["value"], 3)
        self.assertEqual(report["metrics"]["word_count"]["scope"], "body")
        self.assertEqual(report["metrics"]["word_count"]["comparison_status"], "within_reference")
        self.assertEqual(report["sections"]["body"]["status"], "available")
        self.assertNotIn("text", report["sections"]["body"])

    def test_M18_ambiguous_full_boundaries_are_unavailable(self):
        for text in ("We agree.", "Introduction\nWe agree.", "We agree.\nReferences\nSmith.",
                     "Introduction\nContents\nIntroduction\nWe agree.\nReferences\nSmith.",
                     "References\nIntroduction\nWe agree.",
                     "Introduction\nAbstract\nWe agree.\nReferences\nSmith."):
            with self.subTest(text=text):
                report = self.report(text, scope="full", baseline=verified_profile())
                metric = report["metrics"]["word_count"]
                self.assertIsNone(metric["value"])
                self.assertEqual(metric["measurement_status"], "unavailable")
                self.assertEqual(metric["comparison_status"], "not_compared")
                self.assertTrue(report["warnings"])

    def test_M19_abstract_labels_are_conservative(self):
        zh = "标题\n摘 要：\n本文表明。\n关 键 词：\n植物\n1 引 言\n本研究可靠。\n参 考 文 献\n作者。"
        report = self.report(zh, "zh-research", "full")
        self.assertEqual(report["metrics"]["abstract_han_count"]["value"], 4)
        self.assertEqual(report["metrics"]["han_count"]["value"], 5)
        for text in ("Title\nAn unlabelled abstract.\nIntroduction\nWe agree.\nReferences",
                     "Abstract\nAn abstract without a terminator.",
                     "Abstract: Inline text.\nKeywords: plants\nIntroduction\nWe agree.\nReferences",
                     "Abstract\nA paragraph.\nKeywords: plants\nIntroduction\nWe agree.\nReferences",
                     "Abstract\nFirst.\nAbstract\nSecond.\nKeywords"):
            with self.subTest(text=text):
                self.assertIsNone(self.report(text, scope="full")["metrics"]["abstract_word_count"]["value"])
        self.assertEqual(self.report("We agree.", scope="abstract")["metrics"]["abstract_word_count"]["value"], 2)

    def test_M20_verified_interval_includes_zero_and_outside_is_descriptive(self):
        measurement = self.report("Results agree.")["metrics"]["we_density"]
        profile = verified_profile("we_density", "occurrences_per_10000_words", q25=0, q75=0)
        self.assertEqual(CHECK.compare_metric("we_density", measurement, profile)["comparison_status"], "within_reference")
        profile["metrics"]["we_density"]["q25"] = 1
        profile["metrics"]["we_density"]["q75"] = 2
        comparison = CHECK.compare_metric("we_density", measurement, profile)
        self.assertEqual(comparison["comparison_status"], "outside_reference")
        self.assertIn("not a quality failure", comparison["reason"])

    def test_M21_invalid_quartiles_and_metric_identity_prevent_comparison(self):
        measurement = self.report()["metrics"]["word_count"]
        for low, high in ((None, 10), (0, None), (10, 0), (False, 10),
                          (0, float("nan")), (0, float("inf")), (-1, 1), ("0", 1)):
            comparison = CHECK.compare_metric("word_count", measurement, verified_profile(q25=low, q75=high))
            self.assertEqual(comparison["comparison_status"], "not_compared")
            self.assertIn("q25/q75", comparison["reason"])
        profile = verified_profile()
        profile["metrics"]["word_count"]["id"] = "han_count"
        self.assertIn("ID mismatch", CHECK.compare_metric("word_count", measurement, profile)["reason"])
        self.assertIn("ID mismatch", CHECK.compare_metric("han_count", measurement, profile)["reason"])
        self.assertIn("ID absent", CHECK.compare_metric("word_count", measurement, verified_profile("han_count"))["reason"])

    def test_M22_manual_measurements_never_compare_even_to_verified(self):
        report = self.report("We were grown. We were tired. Fig. 99. Table 50. [1] (Smith, 2020).")
        for metric_id in ("passive_candidate_density", "figure_count", "table_count", "reference_count", "citation_density"):
            measurement = report["metrics"][metric_id]
            self.assertIsNone(measurement["value"])
            self.assertIsNone(measurement["numerator"])
            self.assertEqual(measurement["measurement_status"], "manual_review")
            profile = verified_profile(metric_id, measurement["unit"], measurement["scope"])
            self.assertEqual(CHECK.compare_metric(metric_id, measurement, profile)["comparison_status"], "not_compared")
            forged = dict(measurement, value=0, measurement_status="measured")
            self.assertEqual(CHECK.compare_metric(metric_id, forged, profile)["comparison_status"], "not_compared")

    def test_M23_sentence_percentage_thresholds_are_strict(self):
        text = ". ".join(" ".join(["word"] * length) for length in (9, 10, 30, 31)) + "."
        metrics = self.report(text)["metrics"]
        self.assertEqual(metrics["sentence_count"]["value"], 4)
        self.assertEqual(metrics["word_count"]["value"], 80)
        self.assertEqual(metrics["avg_sentence_words"]["value"], 20)
        self.assertEqual(metrics["short_sentence_pct"]["value"], 25)
        self.assertEqual(metrics["long_sentence_pct"]["value"], 25)

    def test_M24_zero_language_denominator_is_not_a_measured_density(self):
        metrics = self.report("中文正文。")["metrics"]
        self.assertEqual(metrics["word_count"]["value"], 0)
        self.assertIsNone(metrics["we_density"]["value"])
        self.assertEqual(metrics["we_density"]["denominator"], 0)
        self.assertEqual(metrics["we_density"]["measurement_status"], "unavailable")

    def test_M25_measurement_must_be_available_and_profile_explicitly_enabled(self):
        measurement = self.report()["metrics"]["word_count"]
        for status in ("unavailable", "manual_review"):
            altered = dict(measurement, measurement_status=status)
            self.assertEqual(CHECK.compare_metric("word_count", altered, verified_profile())["comparison_status"], "not_compared")
        for value in (None, True, float("nan"), float("inf")):
            altered = dict(measurement, value=value)
            self.assertEqual(CHECK.compare_metric("word_count", altered, verified_profile())["comparison_status"], "not_compared")
        for enabled in (False, 1, "true", None):
            profile = verified_profile()
            profile["comparison_enabled"] = enabled
            self.assertEqual(CHECK.compare_metric("word_count", measurement, profile)["comparison_status"], "not_compared")


class ExtractionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="journal-style-extract-")
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.docx = self.work / "合成 多run.docx"
        xml = '''<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>
<w:p><w:r><w:rPr><w:i/></w:rPr><w:t>Cs</w:t></w:r><w:r><w:t>ABC</w:t></w:r><w:r><w:rPr><w:vertAlign w:val="subscript"/></w:rPr><w:t>1</w:t></w:r><w:r><w:t xml:space="preserve"> responds.</w:t></w:r></w:p>
<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Table cell text.</w:t></w:r></w:p></w:tc></w:tr></w:tbl>
<w:p><w:r><w:t>Another</w:t><w:br/><w:t>line.</w:t></w:r></w:p>
</w:body></w:document>'''
        with zipfile.ZipFile(self.docx, "w") as archive:
            archive.writestr("word/document.xml", xml)
        self.pdf = self.work / "synthetic.pdf"
        self.pdf.write_bytes(b"mocked PDF input")

    def report(self):
        return CHECK.analyze(CHECK.extract_text(self.docx), "en-generic", "body")

    def invoke_main(self, path):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            status = CHECK.main([str(path), "--profile", "en-generic", "--scope", "body", "--json"])
        return status, stdout.getvalue(), stderr.getvalue()

    def test_D01_italic_subscript_docx_is_not_format_validated(self):
        before = hashlib.sha256(self.docx.read_bytes()).hexdigest()
        report = self.report()
        caps = report["capabilities"]
        self.assertEqual(caps["plain_text"]["status"], "supported")
        self.assertEqual(caps["font_italic_validation"]["status"], "unsupported")
        self.assertEqual(caps["superscript_subscript_validation"]["status"], "unsupported")
        self.assertEqual(caps["gene_entity_validation"]["status"], "unsupported")
        self.assertEqual(caps["reference_field_integrity"]["status"], "manual_review")
        self.assertEqual(hashlib.sha256(self.docx.read_bytes()).hexdigest(), before)
        status, stdout, stderr = self.invoke_main(self.docx)
        self.assertEqual(status, 0, stderr)
        self.assertEqual(json.loads(stdout)["capabilities"], caps)
        self.assertEqual(hashlib.sha256(self.docx.read_bytes()).hexdigest(), before)

    def test_D02_table_text_is_read_without_structure_claim(self):
        self.assertIn("Table cell text.", CHECK.extract_text(self.docx))
        self.assertEqual(self.report()["capabilities"]["table_structure_validation"]["status"], "unsupported")
        self.assertEqual(self.report()["metrics"]["table_count"]["measurement_status"], "manual_review")
        self.assertIsNone(self.report()["metrics"]["table_count"]["value"])

    def test_D03_multi_run_gene_text_is_not_split(self):
        text = CHECK.extract_text(self.docx)
        self.assertTrue(text.startswith("CsABC1 responds.\n"), text)
        self.assertIn("CsABC1", CHECK.words(text))
        self.assertIn("Another\nline.", text)
        self.assertNotIn("Cs ABC 1", text)

    def test_D04_no_text_pdf_errors_with_manual_or_ocr_advice(self):
        document = mock.MagicMock()
        document.__enter__.return_value = [types.SimpleNamespace(get_text=lambda kind: " \n")]
        fake_fitz = types.SimpleNamespace(open=lambda path: document)
        with mock.patch.dict(sys.modules, {"fitz": fake_fitz}):
            status, stdout, stderr = self.invoke_main(self.pdf)
        self.assertEqual(status, 1)
        self.assertEqual(stdout, "")
        self.assertIn("人工", stderr)
        self.assertIn("OCR", stderr)
        self.assertNotIn("Traceback", stderr)
        document.__exit__.assert_called_once()

    def test_D05_missing_fitz_is_a_readable_error(self):
        with mock.patch.dict(sys.modules, {"fitz": None}):
            status, stdout, stderr = self.invoke_main(self.pdf)
        self.assertEqual(status, 1)
        self.assertEqual(stdout, "")
        self.assertIn("fitz", stderr)
        self.assertIn("不会安装", stderr)
        self.assertNotIn("Traceback", stderr)

    def test_D06_real_pdf_integration_text_and_empty(self):
        try:
            import fitz
        except ImportError:
            self.skipTest("PyMuPDF/fitz unavailable: real PDF integration skipped; D04/D05 mocks still run")
        for has_text in (False, True):
            path = self.work / ("text.pdf" if has_text else "blank.pdf")
            with fitz.open() as document:
                page = document.new_page()
                if has_text:
                    page.insert_text((72, 72), "We agree.")
                document.save(str(path))
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            result = subprocess.run(PYTHON + [str(SCRIPT), str(path), "--profile", "en-generic", "--scope", "body", "--json"],
                                    cwd=self.work, capture_output=True, text=True, encoding="utf-8", timeout=30)
            if has_text:
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["metrics"]["word_count"]["value"], 2)
            else:
                self.assertEqual(result.returncode, 1)
                self.assertIn("OCR", result.stderr)
                self.assertEqual(result.stdout, "")
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

    def test_D07_extractor_stdout_is_in_json_warnings_only(self):
        def get_text(kind):
            print("synthetic extractor warning")
            return "We agree."
        document = mock.MagicMock()
        document.__enter__.return_value = [types.SimpleNamespace(get_text=get_text)]
        with mock.patch.dict(sys.modules, {"fitz": types.SimpleNamespace(open=lambda path: document)}):
            status, stdout, stderr = self.invoke_main(self.pdf)
        self.assertEqual(status, 0, stderr)
        report = json.loads(stdout)
        self.assertTrue(any("synthetic extractor warning" in warning for warning in report["warnings"]))
        self.assertEqual(stderr, "")

    def test_D08_extractor_python_warnings_are_in_json(self):
        def get_text(kind):
            warnings.warn("synthetic runtime warning", RuntimeWarning)
            return "We agree."
        document = mock.MagicMock()
        document.__enter__.return_value = [types.SimpleNamespace(get_text=get_text)]
        with mock.patch.dict(sys.modules, {"fitz": types.SimpleNamespace(open=lambda path: document)}):
            status, stdout, stderr = self.invoke_main(self.pdf)
        self.assertEqual(status, 0, stderr)
        self.assertEqual(stderr, "")
        self.assertTrue(any("synthetic runtime warning" in item for item in json.loads(stdout)["warnings"]))

    def test_D09_extractor_stderr_diagnostics_are_in_json(self):
        def get_text(kind):
            print("synthetic stderr diagnostic", file=sys.stderr)
            return "We agree."
        document = mock.MagicMock()
        document.__enter__.return_value = [types.SimpleNamespace(get_text=get_text)]
        with mock.patch.dict(sys.modules, {"fitz": types.SimpleNamespace(open=lambda path: document)}):
            status, stdout, stderr = self.invoke_main(self.pdf)
        self.assertEqual(status, 0, stderr)
        self.assertEqual(stderr, "")
        self.assertTrue(any("synthetic stderr diagnostic" in item for item in json.loads(stdout)["warnings"]))

    def test_D10_nested_textbox_paragraph_is_extracted_once(self):
        for before, after, expected, word_count in (
            ("", "", "\nHowever, we differ.", 3),
            ("<w:r><w:t>Be</w:t></w:r><w:r><w:t>fore.</w:t><w:br/></w:r>",
             "<w:r><w:t>After.</w:t><w:cr/><w:tab/><w:t>End.</w:t></w:r>",
             "Before.\nAfter.\n\tEnd.\nHowever, we differ.", 6),
        ):
            with self.subTest(expected=expected):
                xml = f'''<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
xmlns:v="urn:schemas-microsoft-com:vml"><w:body><w:p>{before}
<w:r><w:pict><v:shape><v:textbox><w:txbxContent>
<w:p><w:r><w:t>However, we differ.</w:t></w:r></w:p>
</w:txbxContent></v:textbox></v:shape></w:pict></w:r>
{after}</w:p></w:body></w:document>'''
                buffer = io.BytesIO()
                with zipfile.ZipFile(buffer, "w") as archive:
                    archive.writestr("word/document.xml", xml)
                buffer.seek(0)
                with mock.patch.object(CHECK.zipfile, "ZipFile", return_value=zipfile.ZipFile(buffer)):
                    text = CHECK.extract_text(self.docx)
                metrics = CHECK.analyze(text, "en-generic", "body")["metrics"]
                self.assertEqual(
                    (metrics["word_count"]["value"], metrics["however_density"]["numerator"]),
                    (word_count, 1),
                )
                self.assertEqual(text, expected)


class ReviewSignalTests(unittest.TestCase):
    """Heuristic review leads: additive, read-only, never a score or a gate."""

    TAIL = ("蜡质决定果面光泽。蓝莓果霜由晶体散射形成。可见，晶体结构决定光学表现。\n"
            "苹果蜡质以烷烃为主。不同品种组分差异明显。这些差异表明，组分具有品种特异性。\n"
            "梨果皮蜡质含量较高。可见，贮藏改变蜡质结构。但机理仍不明确。\n"
            "番茄果实角质层较薄。转录因子调控蜡质合成。MYB 家族参与其中。")
    HEDGE = ("蓝莓果霜由晶体散射形成。该试验仅 3 次重复，未设模拟剥离对照，结论不宜简单跨物种外推。\n"
             "苹果蜡质以烷烃为主。不同品种组分差异明显。")
    OPENER = ("苹果蜡质以烷烃为主。不同品种组分差异明显。\n"
              "此外，梨果皮蜡质含量较高。贮藏期发生重构。\n"
              "同时，番茄角质层较薄。转录因子参与调控。")
    LONG = "本研究" + "蜡质" * 30 + "。结论明确。"

    def test_R01_signals_are_percentages_with_denominators(self):
        data = CHECK.review_signals(self.TAIL, "zh-review")
        self.assertEqual(data["status"], "measured")
        self.assertEqual(data["version"], "review-signals-v1")
        self.assertEqual(data["paragraph_count"], 4)
        self.assertEqual(set(data["signals"]), set(CHECK.REVIEW_SIGNAL_IDS))
        for name, item in data["signals"].items():
            with self.subTest(signal=name):
                self.assertEqual(item["unit"], "percent")
                self.assertGreaterEqual(item["value"], 0)
                self.assertLessEqual(item["value"], 100)
                self.assertLessEqual(item["numerator"], item["denominator"])
                self.assertLessEqual(len(item["examples"]), 3)
                self.assertIn("note", item)

    def test_R02_tail_summary_rate_counts_only_last_sentence(self):
        data = CHECK.review_signals(self.TAIL, "zh-review")
        item = data["signals"]["paragraph_tail_summary_rate"]
        self.assertEqual((item["numerator"], item["denominator"], item["value"]), (2, 4, 50.0))
        self.assertTrue(all("段末" in example for example in item["examples"]))

    def test_R03_defensive_hedge_rate(self):
        item = CHECK.review_signals(self.HEDGE, "zh-review")["signals"]["defensive_hedge_rate"]
        self.assertEqual((item["numerator"], item["denominator"], item["value"]), (1, 2, 50.0))

    def test_R04_weak_transition_opener_rate(self):
        item = CHECK.review_signals(self.OPENER, "zh-review")["signals"]["weak_transition_opener_rate"]
        self.assertEqual((item["numerator"], item["denominator"], item["value"]), (2, 3, 66.7))

    def test_R05_long_sentence_rate_uses_sentence_denominator(self):
        data = CHECK.review_signals(self.LONG, "zh-review")
        item = data["signals"]["long_sentence_rate"]
        self.assertEqual((item["numerator"], item["denominator"], item["value"]), (1, 2, 50.0))
        self.assertEqual(item["denominator"], data["sentence_count"])

    def test_R06_scope_of_applicability_is_explicit(self):
        for profile in ("en-generic", "en-review-hpj", "zh-research"):
            with self.subTest(profile=profile):
                data = CHECK.review_signals(self.TAIL, profile)
                self.assertEqual(data["status"], "not_applicable")
                self.assertEqual(data["signals"], {})
        self.assertEqual(CHECK.review_signals("短句。", "zh-review")["status"], "unavailable")
        self.assertEqual(CHECK.review_signals(None, "zh-review")["status"], "unavailable")

    def test_R07_additive_only_metrics_and_schema_unchanged(self):
        report = CHECK.analyze(self.TAIL, "zh-review", "body")
        self.assertEqual(report["schema_version"], "1.0")
        self.assertIn("review_signals", report)
        self.assertNotIn("review_signals", report["metrics"])
        self.assertNotIn("passed", report)
        self.assertNotIn("score", report)
        self.assertNotIn("score", report["review_signals"])
        for metric_id in ("han_count", "avg_sentence_han", "sentence_count",
                          "figure_count", "table_count", "reference_count", "citation_density"):
            self.assertIn(metric_id, report["metrics"])
        for metric in report["metrics"].values():
            self.assertEqual(metric["comparison_status"], "not_compared")

    def test_R08_cli_json_carries_signals_without_writing(self):
        with tempfile.TemporaryDirectory(prefix="journal-style-signals-") as temp:
            path = Path(temp) / "草稿.txt"
            path.write_text(self.TAIL, encoding="utf-8-sig")
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                status = CHECK.main([str(path), "--profile", "zh-review", "--scope", "body", "--json"])
            report = json.loads(stdout.getvalue())
            self.assertEqual(status, 0)
            self.assertEqual(report["review_signals"]["status"], "measured")
            self.assertEqual(report["review_signals"]["signals"]["paragraph_tail_summary_rate"]["value"], 50.0)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)


if __name__ == "__main__":
    unittest.main()
