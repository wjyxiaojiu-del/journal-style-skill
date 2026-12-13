# -*- coding: utf-8 -*-
"""Read-only, plain-text journal-style measurements; no quality pass/fail score."""
import argparse
import contextlib
import io
import json
import math
from numbers import Real
from pathlib import Path
import re
import statistics
import sys
import warnings
import xml.etree.ElementTree as ET
import zipfile

SCHEMA_VERSION = "1.0"
EXTRACTOR_VERSION = "text-v1"
VOCABULARY_VERSION = "lexicon-v1"
PROFILES = (
    "zh-research", "zh-review", "en-research-hpj", "en-review-hpj",
    "en-nature", "zh-generic", "en-generic",
)
SCOPES = ("full", "body", "abstract", "excerpt")
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

# These are vocabularies, not numerical baselines. Matches are lexical, not semantic.
ZH_LEXICON = {
    "self_reference_density": r"本研究|本文中|本文",
    "report_verb_density": r"表明",
    "result_phrase_density": r"结果显示|结果表明",
    "purpose_density": r"为了|为探究|为明确|旨在",
    "gap_density": r"有待|亟待|仍需",
    "however_density": r"然而|但",
    "moreover_density": r"同时|此外",
}
EN_LEXICON = {
    "we_density": r"we",
    "self_reference_density": r"this\s+review|we\s+review|we\s+summarize|we\s+discuss|we\s+synthesize",
    "moreover_density": r"moreover|furthermore|in\s+addition",
    "however_density": r"however",
    "notable_density": r"notably|interestingly|importantly",
    "gap_density": r"remains|open\s+question|knowledge\s+gap|warrant|future",
    "here_we_density": r"here\s+we",
}
HEADING_LABELS = {
    "references": "references", "参考文献": "references",
    "introduction": "introduction", "引言": "introduction", "前言": "introduction",
    "abstract": "abstract", "摘要": "abstract",
    "keywords": "keywords", "keyword": "keywords",
    "关键词": "keywords", "关键字": "keywords",
}
MANUAL_METRICS = {"passive_candidate_density", "figure_count", "table_count",
                  "reference_count", "citation_density"}

# Heuristic review-writing signals. These are lexical leads, not scores, not a
# pass/fail gate, and not journal requirements. They never feed compare_metric.
REVIEW_SIGNAL_VERSION = "review-signals-v1"
REVIEW_SIGNAL_PROFILES = {"zh-review", "zh-generic"}
REVIEW_SIGNAL_DISCLAIMER = (
    "启发式线索：仅提示可复查的写作现象，不打分、不判合格/不合格、不构成期刊要求；"
    "命中不等于缺陷，未命中不等于通过。"
)
REVIEW_SIGNAL_PATTERNS = {
    "paragraph_tail_summary_rate": r"可见|综上所述|综上|总体而言|这些差异表明|这表明|由此可见|总而言之",
    "defensive_hedge_rate": (r"不宜.{0,12}外推|不可.{0,12}外推|不可直接混淆|仅\s*\d+\s*次重复"
                             r"|未设.{0,15}对照|需结合.{0,20}加以判读|难以独立解释|尚难拆分"),
    "weak_transition_opener_rate": r"此外|同时|另外|值得注意的是|需要指出的是|进一步地|与此同时|除此之外",
}
REVIEW_SIGNAL_NOTES = {
    "paragraph_tail_summary_rate": "段末句命中机械总结口癖；句按 。！？ 切分（不切 ；），仅看最后一句",
    "defensive_hedge_rate": "段内命中审计式叠甲措辞；单条方法学局限本身合法，成片出现才需复查",
    "weak_transition_opener_rate": "段首 12 字内命中空洞转场词；真实逻辑衔接不需要这些词开场",
    "long_sentence_rate": "候选段落内按 。！？ 切分后汉字数 >50 的句子占比；阈值是启发式，不是刊规",
}
REVIEW_SIGNAL_IDS = ("paragraph_tail_summary_rate", "defensive_hedge_rate",
                     "weak_transition_opener_rate", "long_sentence_rate")


class CheckError(Exception):
    """An input or baseline error safe to present without a traceback."""


def _finite_number(value):
    return isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value)


def density_per_10000(count, denominator):
    """Return occurrences per 10,000; missing/zero denominator is not a zero rate."""
    if count is None:
        return None
    if not _finite_number(count) or count < 0:
        raise ValueError("count must be a finite, nonnegative number")
    if denominator is not None and (not _finite_number(denominator) or denominator < 0):
        raise ValueError("denominator must be a finite, nonnegative number or None")
    if denominator is None or denominator == 0:
        return None
    return count / denominator * 10000


def summarize_valid(values):
    """Keep real zeros, count None as missing, and use inclusive quartiles."""
    valid = []
    missing = 0
    for value in values:
        if value is None:
            missing += 1
        elif not _finite_number(value):
            raise ValueError("values must be finite numbers or None (not bool)")
        else:
            valid.append(value)
    quartiles = statistics.quantiles(valid, n=4, method="inclusive") if len(valid) >= 2 else None
    return {
        "n_valid": len(valid), "n_missing": missing,
        "median": statistics.median(valid) if valid else None,
        "q25": quartiles[0] if quartiles else None,
        "q75": quartiles[2] if quartiles else None,
    }


def _reject_constant(value):
    raise ValueError("non-finite JSON number: " + value)


def load_baselines():
    """Fail closed on a missing/corrupt file; never fall back to historical values."""
    path = Path(__file__).resolve().parent.parent / "references" / "baselines.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=_reject_constant)
        if not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION:
            raise ValueError("unsupported schema_version")
        profiles = data.get("profiles")
        if not isinstance(profiles, dict) or not set(PROFILES).issubset(profiles):
            raise ValueError("profiles must contain all seven supported profiles")
        for name in PROFILES:
            profile = profiles[name]
            if (not isinstance(profile, dict)
                    or profile.get("language") != name[:2]
                    or not isinstance(profile.get("status"), str)
                    or type(profile.get("comparison_enabled")) is not bool
                    or not isinstance(profile.get("metrics"), dict)):
                raise ValueError("invalid profile: " + name)
            for metric_id, metric in profile["metrics"].items():
                if not isinstance(metric, dict):
                    raise ValueError("invalid metric: " + metric_id)
                for key in ("status", "unit", "scope"):
                    if not isinstance(metric.get(key), str):
                        raise ValueError(metric_id + ": invalid " + key)
                for key in ("extractor_version", "vocabulary_version", "q25", "q75"):
                    if key not in metric:
                        raise ValueError(metric_id + ": missing " + key)
                for key in ("q25", "q75"):
                    if metric[key] is not None and not _finite_number(metric[key]):
                        raise ValueError(metric_id + ": invalid " + key)
        return data
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise CheckError(f"Baseline error ({path}): {exc}") from None


def extract_text(path):
    """Extract text only, preserving paragraph/page/explicit line breaks."""
    path = Path(path)
    extension = path.suffix.lower()
    if extension not in {".txt", ".docx", ".pdf"}:
        raise CheckError("仅支持 .docx、.pdf、.txt；不支持此扩展名。")
    try:
        if extension == ".txt":
            text = path.read_text(encoding="utf-8-sig", errors="strict")
        elif extension == ".docx":
            with zipfile.ZipFile(path) as archive:
                root = ET.fromstring(archive.read("word/document.xml"))
            body = root.find(W + "body")
            if body is None:
                raise CheckError("DOCX 缺少正文 word/document.xml body。")
            def paragraph_nodes(element):
                # Nested paragraphs are handled separately by nested_paragraphs().
                for child in element:
                    if child.tag != W + "p":
                        yield child
                        yield from paragraph_nodes(child)

            def paragraph_text(paragraph):
                parts = []
                for node in paragraph_nodes(paragraph):
                    if node.tag == W + "t":
                        parts.append(node.text or "")
                    elif node.tag in {W + "br", W + "cr"}:
                        parts.append("\n")
                    elif node.tag == W + "tab":
                        parts.append("\t")
                return "".join(parts)

            def nested_paragraphs(paragraph):
                # Text boxes sit inside a run of their host paragraph; emit them
                # once, right after the host, instead of dropping or doubling them.
                return [node for node in paragraph.iter(W + "p") if node is not paragraph]

            def table_lines(table):
                # One line per row, cells separated by a tab. A table cell must
                # never become a standalone line: bilingual headers routinely
                # carry a lone "References" cell that would read as a heading.
                # Line breaks inside a cell are folded to spaces for the same
                # reason, so a row cannot be split back into several lines.
                lines = []
                for row in table.findall(W + "tr"):
                    cells = []
                    for cell in row.findall(W + "tc"):
                        joined = " ".join(
                            value for value in (paragraph_text(p) for p in cell.iter(W + "p")) if value
                        )
                        cells.append(re.sub(r"[\t\n]+", " ", joined))
                    lines.append("\t".join(cells))
                return lines

            def block_lines(element):
                for child in element:
                    if child.tag == W + "p":
                        yield paragraph_text(child)
                        for nested in nested_paragraphs(child):
                            yield paragraph_text(nested)
                    elif child.tag == W + "tbl":
                        yield from table_lines(child)
                    else:
                        yield from block_lines(child)

            text = "\n".join(block_lines(body))
        else:
            try:
                import fitz
            except ImportError:
                raise CheckError("PDF 提取需要 PyMuPDF (fitz)，当前不可用；本工具不会安装依赖。请人工提取文本后使用 .txt。") from None
            with fitz.open(str(path)) as document:
                text = "\n".join(page.get_text("text") for page in document)
    except CheckError:
        raise
    except Exception as exc:
        raise CheckError(f"无法读取/解码/提取 {path.name}: {exc}") from None
    if not any(char.isalpha() for char in text):
        if extension == ".pdf":
            raise CheckError("PDF 未提取到有效文字（可能为扫描件）；请人工核验或使用外部 OCR。本工具不执行 OCR。")
        raise CheckError("输入没有有效文字：空白、仅标点或仅数字不能作为稿件。")
    return text


def _heading_kind(line):
    # Only whole lines qualify. Whitespace may separate letters in PDF headings.
    compact = re.sub(r"\s+", "", line).casefold()
    labels = "|".join(HEADING_LABELS)
    number = r"(?:\d+(?:\.\d+)*|[ivxlcdm]+|[一二三四五六七八九十百]+)[.)、．]?"
    # Bilingual headings such as 参考文献（References） are still standalone headings.
    gloss = r"(?:[（(][^（）()]{1,40}[）)])?"
    match = re.fullmatch(r"(?:" + number + r"|\[\d+\]|\(\d+\)|（\d+）)?(" + labels + r")[:：]?" + gloss, compact)
    return HEADING_LABELS[match.group(1)] if match else None


def _section(text, status, reason):
    return {"text": text, "status": status, "reason": reason}


def partition_text(text, scope="full"):
    """Conservative label-based sections, before any whitespace normalization."""
    if scope not in SCOPES:
        raise ValueError("unknown scope: " + scope)
    lines = text.splitlines()
    kinds = [_heading_kind(line) for line in lines]
    refs = [i for i, kind in enumerate(kinds) if kind == "references"]
    intros = [i for i, kind in enumerate(kinds) if kind == "introduction"]
    abstracts = [i for i, kind in enumerate(kinds) if kind == "abstract"]
    ref_start = refs[0] if refs else len(lines)
    before_refs = "\n".join(lines[:ref_start]).strip()
    body = _section(None, "unavailable", "full scope requires unique, ordered standalone Introduction/引言 and References/参考文献 boundaries")
    if scope == "body":
        body = _section(before_refs, "available", "caller-confirmed body; standalone References and following text removed")
    elif scope == "full" and len(intros) == len(refs) == 1 and intros[0] < refs[0]:
        start, end = intros[0], refs[0]
        if not any(kind in {"abstract", "keywords"} for kind in kinds[start + 1:end]):
            body = _section("\n".join(lines[start + 1:end]).strip(), "available", "body between standalone Introduction/引言 and References/参考文献")
    if body["text"] is not None and not any(char.isalpha() for char in body["text"]):
        body = _section(None, "unavailable", "body contains no effective text")

    abstract = _section(None, "unavailable", "no reliable, unique Abstract/摘要 start and Keywords/关键词 or Introduction/引言 end")
    if scope in {"full", "abstract"}:
        if len(abstracts) == 1:
            start = abstracts[0]
            ends = [i for i in range(start + 1, ref_start) if kinds[i] in {"keywords", "introduction"}]
            # An abstract in back matter is not silently treated as front matter.
            if ends and (not intros or start < intros[0]):
                candidate = "\n".join(lines[start + 1:ends[0]]).strip()
                inline_keywords = re.search(r"(?im)^\s*(?:key\s*words?|关\s*键\s*[词字])\s*[:：]", candidate)
                if any(char.isalpha() for char in candidate) and not inline_keywords:
                    abstract = _section(candidate, "available", "abstract delimited by standalone labels")
        elif scope == "abstract" and not any(kinds):
            abstract = _section(before_refs, "available", "caller-confirmed standalone abstract")
    if scope == "body":
        abstract = _section(None, "unavailable", "body scope does not contain an abstract")
    if scope == "excerpt":
        abstract = _section(None, "unavailable", "excerpt is not assumed to be a complete abstract")
        selected = _section(before_refs, "available", "caller-confirmed excerpt; not a body distribution")
    else:
        selected = abstract if scope == "abstract" else body
    if selected["text"] is not None and not any(char.isalpha() for char in selected["text"]):
        selected = _section(None, "unavailable", "selected section contains no effective text")
    references = _section("\n".join(lines[ref_start + 1:]) if refs else None,
                          "available" if refs else "unavailable",
                          "standalone reference heading found; entries not counted" if refs else "no standalone reference heading")
    return {"body": body, "abstract": abstract, "reference_list": references, "selected": selected}


def han(text):
    """Han code points (not all characters or English words)."""
    return sum(1 for char in text if any(lo <= ord(char) <= hi for lo, hi in (
        (0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0xF900, 0xFAFF),
        (0x20000, 0x2EBEF), (0x30000, 0x323AF),
    )))


def words(text):
    """Heuristic Latin tokens; keep alphanumeric gene-like strings together."""
    return re.findall(r"[A-Za-z][A-Za-z0-9]*(?:['’\-][A-Za-z0-9]+)*", text)


def sentence_lengths(text, language):
    """Heuristic punctuation segmentation, without dropping short valid sentences."""
    if language == "zh":
        parts = re.split(r"[。！？!?]+", text)
        return [length for part in parts if (length := han(part)) > 0]
    parts = re.split(r"[.!?]+(?:[\"'’”)]*)(?:\s+|$)", text)
    return [length for part in parts if (length := len(words(part))) > 0]


def _zh_sentences(paragraph):
    # "；" does not end a sentence: splitting on it would cut a knotted long
    # sentence into short pieces and hide exactly what the signal looks for.
    return [part.strip() for part in re.split(r"[。！？!?]+", paragraph) if part.strip()]


def _candidate_paragraphs(text, min_han=15):
    """Body-like paragraphs only: skip headings, captions and table rows.

    Conservative on purpose: a line needs >=15 Han characters and at least one
    sentence punctuation mark. Headings and caption lines are dropped, so the
    denominator is paragraphs, not visual lines. Table rows are emitted as one
    tab-joined line by the DOCX extractor and are dropped here, because a row
    of cells is not a prose paragraph.
    """
    paragraphs = []
    for raw in text.splitlines():
        line = raw.strip()
        if "\t" in line:
            continue
        if han(line) < min_han:
            continue
        if not re.search(r"[。！？；]", line):
            continue
        if re.match(r"^\s*(?:图|表|Fig\.?|Table)\s*\d+", line):
            continue
        paragraphs.append(line)
    return paragraphs


def _snippet(text, limit=48):
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[:limit] + "…"


def review_signals(text, profile, scope="body"):
    """Heuristic review-writing leads; never a score and never compared."""
    base = {
        "version": REVIEW_SIGNAL_VERSION, "scope": scope,
        "disclaimer": REVIEW_SIGNAL_DISCLAIMER, "signals": {},
    }
    if profile not in REVIEW_SIGNAL_PROFILES:
        base.update({
            "status": "not_applicable",
            "reason": "review_signals 仅对中文综述（zh-review / zh-generic）生成；其他 profile 不适用",
            "paragraph_count": None, "sentence_count": None,
        })
        return base
    if text is None or not any(char.isalpha() for char in text):
        base.update({
            "status": "unavailable", "reason": "选中范围内没有可分析文本",
            "paragraph_count": None, "sentence_count": None,
        })
        return base
    paragraphs = _candidate_paragraphs(text)
    if not paragraphs:
        base.update({
            "status": "unavailable",
            "reason": "未识别到正文段落（需 >=15 汉字且含句末标点）",
            "paragraph_count": 0, "sentence_count": 0,
        })
        return base

    sentences = [(index, sentence) for index, paragraph in enumerate(paragraphs)
                 for sentence in _zh_sentences(paragraph)]
    tails = {key: 0 for key in ("paragraph_tail_summary_rate", "defensive_hedge_rate",
                                "weak_transition_opener_rate")}
    examples = {key: [] for key in REVIEW_SIGNAL_PATTERNS}
    for index, paragraph in enumerate(paragraphs):
        tail = _zh_sentences(paragraph)[-1] if _zh_sentences(paragraph) else paragraph
        if re.search(REVIEW_SIGNAL_PATTERNS["paragraph_tail_summary_rate"], tail):
            tails["paragraph_tail_summary_rate"] += 1
            examples["paragraph_tail_summary_rate"].append(f"第{index + 1}段末：{_snippet(tail)}")
        if re.search(REVIEW_SIGNAL_PATTERNS["defensive_hedge_rate"], paragraph):
            tails["defensive_hedge_rate"] += 1
            examples["defensive_hedge_rate"].append(f"第{index + 1}段：{_snippet(paragraph)}")
        if re.match(r"^\s*(?:" + REVIEW_SIGNAL_PATTERNS["weak_transition_opener_rate"] + r")",
                    paragraph[:12]):
            tails["weak_transition_opener_rate"] += 1
            examples["weak_transition_opener_rate"].append(f"第{index + 1}段首：{_snippet(paragraph)}")
    long_hits = [(index, sentence) for index, sentence in sentences if han(sentence) > 50]
    examples["long_sentence_rate"] = [
        f"第{index + 1}段：{_snippet(sentence)}" for index, sentence in long_hits
    ]

    def signal(key, numerator, denominator):
        return {
            "value": round(numerator / denominator * 100, 1) if denominator else None,
            "numerator": numerator, "denominator": denominator,
            "unit": "percent", "note": REVIEW_SIGNAL_NOTES[key],
            "examples": examples[key][:3], "examples_total": len(examples[key]),
            "measurement_status": "measured" if denominator else "unavailable",
        }

    base.update({
        "status": "measured",
        "reason": "启发式字面命中统计；分母为可识别正文段落数（长句信号为句子数）",
        "paragraph_count": len(paragraphs), "sentence_count": len(sentences),
        "signals": {
            "paragraph_tail_summary_rate": signal("paragraph_tail_summary_rate",
                                                  tails["paragraph_tail_summary_rate"], len(paragraphs)),
            "defensive_hedge_rate": signal("defensive_hedge_rate",
                                           tails["defensive_hedge_rate"], len(paragraphs)),
            "weak_transition_opener_rate": signal("weak_transition_opener_rate",
                                                  tails["weak_transition_opener_rate"], len(paragraphs)),
            "long_sentence_rate": signal("long_sentence_rate", len(long_hits), len(sentences)),
        },
    })
    return base


def compare_metric(metric_id, measurement, profile_baseline):
    """Pure comparison gate. The mapping key is the baseline metric's identity."""
    def no(reason):
        return {"comparison_status": "not_compared", "reason": reason}

    if measurement.get("id") != metric_id:
        return no("metric ID mismatch between measurement and requested metric")
    if metric_id in MANUAL_METRICS:
        return no("manual_review metric; passive candidates and structural counts are not comparable")
    if measurement.get("measurement_status") != "measured":
        return no("measurement unavailable or manual_review; no reference comparison")
    if not _finite_number(measurement.get("value")) or measurement["value"] < 0:
        return no("measurement value must be finite and nonnegative")
    if profile_baseline.get("comparison_enabled") is not True:
        return no("profile comparison disabled: " + str(profile_baseline.get("status", "unspecified")))
    reference = profile_baseline.get("metrics", {}).get(metric_id)
    if not isinstance(reference, dict):
        return no("metric ID absent from baseline: " + metric_id)
    if reference.get("id", metric_id) != metric_id:
        return no("metric ID mismatch in baseline")
    if reference.get("status") != "verified":
        return no("baseline metric status is not verified: " + str(reference.get("status")))
    for field in ("unit", "scope", "extractor_version", "vocabulary_version"):
        actual, expected = measurement.get(field), reference.get(field)
        if not actual or not expected or actual != expected:
            return no(f"{field} mismatch: measurement={actual!r}, baseline={expected!r}")
    q25, q75 = reference.get("q25"), reference.get("q75")
    if not _finite_number(q25) or not _finite_number(q75) or not 0 <= q25 <= q75:
        return no("invalid or missing q25/q75 reference interval")
    within = q25 <= measurement["value"] <= q75
    return {
        "comparison_status": "within_reference" if within else "outside_reference",
        "reason": "inside verified Q25–Q75 descriptive interval; not a quality pass" if within else
                  "outside verified Q25–Q75 descriptive interval; not a quality failure",
    }


def _metric(metric_id, value, numerator, denominator, unit, scope, reason="", status=None):
    return {
        "id": metric_id, "value": value, "numerator": numerator, "denominator": denominator,
        "unit": unit, "scope": scope,
        "extractor_version": EXTRACTOR_VERSION, "vocabulary_version": VOCABULARY_VERSION,
        "measurement_status": status or ("measured" if value is not None else "unavailable"),
        "comparison_status": "not_compared", "reason": reason,
    }


def analyze(text, profile, scope="full", baselines=None):
    """Build a report without printing/writing; baselines may be injected for tests."""
    if profile not in PROFILES:
        raise ValueError("unknown profile: " + profile)
    if not any(char.isalpha() for char in text):
        raise CheckError("输入没有有效文字。")
    baselines = load_baselines() if baselines is None else baselines
    baseline = baselines["profiles"][profile]
    language = profile[:2]
    sections = partition_text(text, scope)
    selected = sections["selected"]
    selected_text = selected["text"]
    metric_scope = "body" if scope == "full" else scope
    count_fn = han if language == "zh" else lambda value: len(words(value))
    total = count_fn(selected_text) if selected_text is not None else None
    lengths = sentence_lengths(selected_text, language) if selected_text is not None else None
    n_sentences = len(lengths) if lengths is not None else None
    count_id, average_id, unit = ("han_count", "avg_sentence_han", "han") if language == "zh" else ("word_count", "avg_sentence_words", "words")
    metrics = {}

    def add(metric_id, value, numerator, denominator, metric_unit, reason="", status=None, at_scope=None):
        metrics[metric_id] = _metric(metric_id, value, numerator, denominator, metric_unit,
                                     at_scope or metric_scope, reason or (selected["reason"] if selected_text is None else ""), status)

    add(count_id, total, total, None, unit)
    add("sentence_count", n_sentences, n_sentences, None, "sentences", "heuristic sentence segmentation; no fixed error bound")
    add(average_id, sum(lengths) / n_sentences if n_sentences else None,
        sum(lengths) if lengths is not None else None, n_sentences, unit + "_per_sentence",
        "heuristic sentence segmentation" if n_sentences else "no measurable sentences or section unavailable")
    if language == "en":
        for metric_id, predicate in (("long_sentence_pct", lambda n: n > 30), ("short_sentence_pct", lambda n: n < 10)):
            count = sum(predicate(n) for n in lengths) if lengths is not None else None
            add(metric_id, count / n_sentences * 100 if n_sentences else None,
                count, n_sentences, "percent", "heuristic sentence segmentation; thresholds are strictly >30 and <10 words")

    lexicon = dict(ZH_LEXICON if language == "zh" else EN_LEXICON)
    if profile == "zh-review":
        lexicon["self_reference_density"] = r"本文中|本文"
        lexicon["purpose_density"] = r"以期为|提供理论参考"
    elif profile == "en-nature":
        lexicon["notable_density"] = r"notably|strikingly|remarkably|importantly"
        lexicon["gap_density"] = r"remains|future|warrant"
    density_unit = "occurrences_per_10000_" + unit
    for metric_id, pattern in lexicon.items():
        if language == "en":
            pattern = r"\b(?:" + pattern + r")\b"
        count = len(re.findall(pattern, selected_text, re.I)) if selected_text is not None else None
        value = density_per_10000(count, total) if count is not None else None
        add(metric_id, value, count, total, density_unit,
            "lexical occurrences, not semantic judgments" if total else "section unavailable or zero language-token denominator")

    abstract = sections["abstract"]
    abstract_total = count_fn(abstract["text"]) if abstract["text"] is not None else None
    add("abstract_han_count" if language == "zh" else "abstract_word_count",
        abstract_total, abstract_total, None, unit, abstract["reason"], at_scope="abstract")
    for metric_id, metric_unit, reason in (
        ("figure_count", "figures", "plain text cannot establish actual figure count; maximum figure number is not a count"),
        ("table_count", "tables", "plain text cannot establish table count or structure"),
        ("reference_count", "entries", "bibliography entries require manual verification; citation density is not an entry count"),
        ("citation_density", density_unit, "citation detection is not reliable enough for automatic measurement"),
    ):
        add(metric_id, None, None, None, metric_unit, reason, "manual_review",
            "reference_list" if metric_id == "reference_count" else metric_scope)
    if language == "en":
        add("passive_candidate_density", None, None, None, density_unit,
            "passive candidate heuristic not implemented: participles/adjectives require manual review (including grown/tired)", "manual_review")
    for metric_id, measurement in metrics.items():
        comparison = compare_metric(metric_id, measurement, baseline)
        measurement["comparison_status"] = comparison["comparison_status"]
        measurement["reason"] = "; ".join(filter(None, (measurement["reason"], comparison["reason"])))

    warnings = [
        "报告生成成功不表示质量通过；区间内外仅为描述，不是合格/不合格判定。",
        "分句和词数采用启发式；缩写、小数及版面换行可能影响结果，不承诺固定误差范围。",
        "仅分析抽取的纯文本；不验证斜体、上下标、表格结构或基因实体，不执行 OCR 或引用自动转换。",
    ]
    if not baseline["comparison_enabled"]:
        warnings.append("基线比较禁用：" + baseline["status"] + "；历史数值未被重新认证。")
    if profile in REVIEW_SIGNAL_PROFILES:
        warnings.append("review_signals 为启发式写作线索，不打分、不判合格；命中不等于缺陷。")
    for key in ("selected", "abstract"):
        if sections[key]["status"] == "unavailable":
            warnings.append(key + ": " + sections[key]["reason"])
    capabilities = {
        "plain_text": {"status": "supported", "reason": "text extraction and lexical measurements only"},
        "font_italic_validation": {"status": "unsupported", "reason": "run formatting is not validated"},
        "superscript_subscript_validation": {"status": "unsupported", "reason": "run formatting is not validated"},
        "table_structure_validation": {"status": "unsupported", "reason": "table paragraphs can be read; structure is not validated"},
        "reference_field_integrity": {"status": "manual_review", "reason": "reference fields and entries need manual review"},
        "gene_entity_validation": {"status": "unsupported", "reason": "no gene-entity validation"},
        "ocr": {"status": "unsupported", "reason": "no OCR"},
        "automatic_citation_conversion": {"status": "unsupported", "reason": "read-only; no citation conversion"},
    }
    return {
        "schema_version": SCHEMA_VERSION, "extractor_version": EXTRACTOR_VERSION,
        "vocabulary_version": VOCABULARY_VERSION, "profile": profile, "scope": scope,
        "metrics": metrics, "capabilities": capabilities, "warnings": warnings,
        "review_signals": review_signals(selected_text, profile, metric_scope),
        "sections": {key: {k: v for k, v in section.items() if k != "text"} for key, section in sections.items()},
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only plain-text style measurements; exit 0 means a report, not quality approval.")
    parser.add_argument("path", type=Path, help="input .docx, .pdf or strict UTF-8(-sig) .txt")
    parser.add_argument("--profile", required=True, choices=PROFILES)
    parser.add_argument("--scope", choices=SCOPES, default="full",
                        help="full requires body boundaries; body/abstract/excerpt explicitly describe the supplied text")
    parser.add_argument("--json", action="store_true", help="emit exactly one JSON report on stdout")
    args = parser.parse_args(argv)
    try:
        # Third-party extractor diagnostics must not corrupt JSON stdout.
        diagnostics = io.StringIO()
        with (contextlib.redirect_stdout(diagnostics), contextlib.redirect_stderr(diagnostics),
              warnings.catch_warnings(record=True) as captured):
            warnings.simplefilter("always")
            baselines = load_baselines()
            text = extract_text(args.path)
            report = analyze(text, args.profile, args.scope, baselines)
        report["warnings"].extend(f"{item.category.__name__}: {item.message}" for item in captured)
        if diagnostics.getvalue().strip():
            report["warnings"].append("extractor diagnostics: " + diagnostics.getvalue().strip())
        if args.path.suffix.lower() == ".pdf":
            report["warnings"].append("PDF 文本顺序和版面需人工确认；未执行 OCR。")
        if args.json:
            print(json.dumps(report, ensure_ascii=False, allow_nan=False))
        else:
            print(f"profile={args.profile} scope={args.scope} (report only; not a quality verdict)")
            for metric_id, metric in report["metrics"].items():
                print(f"{metric_id}: {metric['value']} {metric['unit']} [{metric['measurement_status']}; {metric['comparison_status']}] {metric['reason']}")
            signals = report.get("review_signals", {})
            if signals.get("status") == "measured":
                print("review_signals (heuristic leads; not a score, not a verdict):")
                for name, item in signals["signals"].items():
                    print(f"  {name}: {item['value']}% ({item['numerator']}/{item['denominator']}) {item['note']}")
                    for example in item["examples"]:
                        print(f"    - {example}")
            for warning in report["warnings"]:
                print("Warning: " + warning)
        return 0
    except Exception as exc:
        print("check: " + " ".join(str(exc).split()), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
