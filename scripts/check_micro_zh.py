#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读检查中文论文的微观 AI 味与标点病灶（纯标准库，零外部依赖）。"""
import argparse
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

SCHEMA_VERSION = "1.0"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
SUPPORTED_EXTS = {".docx", ".md", ".txt"}

REF_HEADING_RE = re.compile(
    r"^\s*(?:#+\s*)?(?:(?:\d+(?:\.\d+)*|[一二三四五六七八九十]+)[.、．]?\s*)?(参考文献|References?)\b",
    re.I,
)
ABSTRACT_PREFIX_RE = re.compile(r"^摘\s*要\s*[：:]\s*")
SKIP_LABEL_RE = re.compile(r"^(关键词|关键字|Key\s*words?|注|Note)\s*[：:]", re.I)
HEADING_NUM_RE = re.compile(r"^\d+(?:\.\d+)*[\s　]+\S.{1,50}$")
CAPTION_RE = re.compile(r"^(图|表|Fig\.?|Table)\s*\d+", re.I)
AUTHOR_YEAR_RE = re.compile(
    r"[A-Za-z\u4e00-\u9fff]{1,20}(?:\s+[A-Za-z]{1,4})?(?:\s*(?:等|和|与|&|et\s+al\.?))?[，,]\s*(?:19|20)\d{2}[a-z]?",
    re.I,
)

GRAND = (
    "详尽 全面 剖析 综上所述 总体而言 具体如下 多维路径 强健 稳健 适用边界 稳定落地 效果悬殊"
).split()
SYSTEM_OK = (
    "生态系统 系统发育 系统分析 系统研究 系统评价 系统综述 系统调查 系统试验 系统验证 "
    "神经系统 免疫系统 维管系统 操作系统 信息系统 管理系统 灌溉系统 循环系统 分类系统 "
    "控制系统 系统调控 系统进化 系统树 系统性 系统学 系统论 系统化 该系统 本系统 系统内 系统中"
).split()
GENERIC_BANNED = (
    "阻水 层位 终点 功能缺失验证 生境温度 表达峰 含量峰 关键转折期 关键窗口期 转运解析 果皮定向编辑示范"
).split()
WAX_BANNED = "混提 晶貌 整果失水 整果失重 浸果 奇碳 偶碳 结构失稳 晶体失稳".split()

CATS = [
    ("colon", "段中冒号"),
    ("grand", "空泛高大上套话"),
    ("parallel", "机械对称连接词"),
    ("quote", "普通词双引号"),
    ("paren", "超长解释性小括号"),
    ("banned", "英文压缩词与禁词"),
]

ORD_ASPECT = {"第一方面": 1, "第二方面": 2, "第三方面": 3}
ORD_SEQ = {"首先": 1, "其次": 2, "再次": 3, "最后": 4}
DISCLAIMER = (
    "启发式微观文风线索，不打分、不判合格/不合格；"
    "默认扫描摘要与正文、跳过表格与参考文献，命中项须回原文复核。"
)


class CheckMicroError(Exception):
    """可安全向用户输出的只读检查输入错误（无堆栈回溯）。"""


def cjk_len(s):
    return sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")


def clean(s):
    s = s.replace("\u00a0", " ").replace("\u3000", " ")
    s = re.sub(r"^\s*[>*#]+\s*", "", s)
    return re.sub(r"\s+", " ", s.replace("**", "").replace("__", "").replace("`", "")).strip()


def context(text, start, end, width=10):
    a, b = max(0, start - width), min(len(text), end + width)
    left = ("…" if a else "") + text[a:start]
    hit = text[start:end]
    if len(hit) > 80:
        hit = hit[:77] + "…"
    right = text[end:b] + ("…" if b < len(text) else "")
    return f"{left}【{hit}】{right}"


def add(findings, cat, no, text, start, end, match=None):
    findings[cat].append(
        {"paragraph": no, "snippet": context(text, start, end), "match": match or text[start:end]}
    )


def in_paren(s, pos):
    d_zh = 0
    d_en = 0
    for ch in s[:pos]:
        if ch == "（":
            d_zh += 1
        elif ch == "）" and d_zh:
            d_zh -= 1
        elif ch == "(":
            d_en += 1
        elif ch == ")" and d_en:
            d_en -= 1
    return d_zh > 0 or d_en > 0


def _docx_paragraph_text(paragraph):
    parts = []

    def walk(node):
        for child in node:
            tag = child.tag
            if tag in {W + "del", W + "moveFrom", W + "p"}:
                continue
            if tag == W + "t":
                parts.append(child.text or "")
            elif tag in {W + "br", W + "cr", W + "tab"}:
                parts.append(" ")
            else:
                walk(child)

    walk(paragraph)
    return "".join(parts).strip()


def _docx_paragraph_style(paragraph):
    ppr = paragraph.find(W + "pPr")
    if ppr is None:
        return ""
    pstyle = ppr.find(W + "pStyle")
    if pstyle is None:
        return ""
    return pstyle.attrib.get(W + "val", "") or ""


def _iter_docx_body_paragraphs(element):
    for child in element:
        if child.tag == W + "tbl":
            continue
        if child.tag == W + "p":
            yield child
        else:
            yield from _iter_docx_body_paragraphs(child)


def iter_text_blocks(raw):
    pending = ""
    for line in raw.splitlines():
        s = line.strip()
        if REF_HEADING_RE.match(s):
            if pending:
                yield pending
            return
        if not s or s.startswith(("#", "|", ">")):
            if pending:
                yield pending
                pending = ""
            continue
        if (
            pending
            and len(pending) >= 35
            and len(s) >= 15
            and not re.search(r"[。！？]$", pending)
            and not (
                HEADING_NUM_RE.match(pending)
                or CAPTION_RE.match(pending)
                or ABSTRACT_PREFIX_RE.match(pending)
                or SKIP_LABEL_RE.match(pending)
            )
        ):
            pending += " " + s
        else:
            if pending:
                yield pending
            pending = s
    if pending:
        yield pending


def read_paragraphs(path):
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTS:
        raise CheckMicroError("仅支持 .docx、.md、.txt；不支持此扩展名。")
    if not path.is_file():
        raise CheckMicroError(f"文件不存在：{path}")

    if ext == ".docx":
        try:
            with zipfile.ZipFile(path) as archive:
                root = ET.fromstring(archive.read("word/document.xml"))
        except (OSError, zipfile.BadZipFile, KeyError, ET.ParseError) as exc:
            raise CheckMicroError(f"无法读取或解析 .docx（{path.name}）：{exc}") from None
        body = root.find(W + "body")
        if body is None:
            raise CheckMicroError("DOCX 缺少正文 word/document.xml body。")

        paras = []
        all_texts = []
        for p in _iter_docx_body_paragraphs(body):
            txt = _docx_paragraph_text(p)
            if not txt:
                continue
            all_texts.append(txt)
            if REF_HEADING_RE.match(txt):
                break
            paras.append((len(paras) + 1, txt, _docx_paragraph_style(p)))
        if not any(ch.isalpha() for block in all_texts for ch in block):
            raise CheckMicroError("输入没有有效文字：空白、仅标点或仅数字不能作为稿件。")
        return paras

    try:
        raw = path.read_text(encoding="utf-8-sig", errors="strict")
    except (OSError, UnicodeError) as exc:
        raise CheckMicroError(f"无法读取/解码 {path.name}：{exc}") from None
    raw = raw.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    if not any(ch.isalpha() for ch in raw):
        raise CheckMicroError("输入没有有效文字：空白、仅标点或仅数字不能作为稿件。")
    return [(i, text, "") for i, text in enumerate(iter_text_blocks(raw), 1)]


def normalize_target_paragraph(no, raw, style):
    if REF_HEADING_RE.match(raw):
        return None
    text = clean(raw)
    if not text or SKIP_LABEL_RE.match(text):
        return None
    low = style.lower()
    if low.startswith(("heading", "title", "subtitle", "author")) or "标题" in style:
        return None
    if raw.lstrip().startswith("#") or CAPTION_RE.match(text):
        return None
    if re.search(r"\[(图题|图注|Caption\b|Small Note\b)", text, re.I):
        return None
    if HEADING_NUM_RE.match(text) and not re.search(r"[。；，]", text):
        return None
    if no <= 2 and len(text) < 90 and not re.search(r"[。！？]", text):
        return None
    if ABSTRACT_PREFIX_RE.match(text):
        text = ABSTRACT_PREFIX_RE.sub("", text, count=1).strip()
    if cjk_len(text) < 4:
        return None
    return text


def check_colon(no, text, findings):
    stripped = text.rstrip()
    for m in re.finditer(r"[：:]", text):
        p = m.start()
        if p == len(stripped) - 1 or in_paren(text, p):
            continue
        before, after = text[max(0, p - 30):p], text[p + 1:p + 40]
        if after.startswith("//"):
            continue
        window = text[max(0, p - 2):p + 5]
        if re.search(r"(?:^|[^\d])\d{1,2}:\d{2}(?!\d)", window):
            continue
        if re.search(r"\d$", before) and re.match(r"\d", after):
            continue
        if before.rstrip().lower().endswith("doi"):
            continue
        add(findings, "colon", no, text, p, p + 1, m.group(0))


def check_grand(no, text, findings):
    for term in GRAND:
        for m in re.finditer(re.escape(term), text):
            add(findings, "grand", no, text, m.start(), m.end(), term)
    spans = [
        (m.start(), m.end())
        for phrase in SYSTEM_OK
        for m in re.finditer(re.escape(phrase), text)
    ]
    for m in re.finditer("系统", text):
        if not any(a <= m.start() and m.end() <= b for a, b in spans):
            add(findings, "grand", no, text, m.start(), m.end(), "系统")


def parallel_hits(text, kind):
    if kind == "一方面":
        hits = [(m.start(), "一方面") for m in re.finditer(r"(?<!另)一方面", text)]
        hits += [(m.start(), "另一方面") for m in re.finditer("另一方面", text)]
    elif kind == "第一方面":
        hits = [
            (m.start(), x)
            for x in ("第一方面", "第二方面", "第三方面")
            for m in re.finditer(x, text)
        ]
    else:
        hits = [
            (m.start(), x)
            for x in ("首先", "其次", "再次", "最后")
            for m in re.finditer(x, text)
        ]
    return sorted(hits)


def _format_intra_parallel(findings, no, text, hits):
    a, b = hits[0], hits[-1]
    snippet = context(text, a[0], a[0] + len(a[1])) + " … " + context(text, b[0], b[0] + len(b[1]))
    findings["parallel"].append({"paragraph": no, "snippet": snippet, "match": f"{a[1]}…{b[1]}"})


def _format_cross_parallel(findings, p, hp, q, hq):
    snippet = (
        context(p["text"], hp[0][0], hp[0][0] + len(hp[0][1]))
        + " ｜ "
        + context(q["text"], hq[0][0], hq[0][0] + len(hq[0][1]))
    )
    findings["parallel"].append(
        {"paragraph": f"{p['no']}–{q['no']}", "snippet": snippet, "match": f"{hp[0][1]}…{hq[0][1]}"}
    )


def check_parallel(paras, findings):
    for p in paras:
        text, no = p["text"], p["no"]
        h_aspect = parallel_hits(text, "第一方面")
        if len(h_aspect) >= 2:
            _format_intra_parallel(findings, no, text, h_aspect)

        h_seq = parallel_hits(text, "首先")
        if len(h_seq) >= 3 or (
            len({t for _, t in h_seq}) >= 2
            and any(
                ORD_SEQ[h_seq[i][1]] < ORD_SEQ[h_seq[j][1]]
                for i in range(len(h_seq))
                for j in range(i + 1, len(h_seq))
            )
        ):
            _format_intra_parallel(findings, no, text, h_seq)

        h_side = parallel_hits(text, "一方面")
        c_one = sum(1 for _, t in h_side if t == "一方面")
        c_other = sum(1 for _, t in h_side if t == "另一方面")
        if len(h_side) >= 4 or c_one >= 2 or c_other >= 2:
            _format_intra_parallel(findings, no, text, h_side)

    for idx, p in enumerate(paras):
        if idx + 1 < len(paras):
            q = paras[idx + 1]
            hp_a, hq_a = parallel_hits(p["text"], "第一方面"), parallel_hits(q["text"], "第一方面")
            if len(hp_a) == 1 and len(hq_a) == 1 and ORD_ASPECT[hq_a[0][1]] > ORD_ASPECT[hp_a[0][1]]:
                _format_cross_parallel(findings, p, hp_a, q, hq_a)

            hp_s, hq_s = parallel_hits(p["text"], "首先"), parallel_hits(q["text"], "首先")
            if len(hp_s) == 1 and len(hq_s) == 1 and ORD_SEQ[hq_s[0][1]] > ORD_SEQ[hp_s[0][1]]:
                _format_cross_parallel(findings, p, hp_s, q, hq_s)

        hp_side = parallel_hits(p["text"], "一方面")
        if hp_side:
            for offset in (1, 2):
                if idx + offset < len(paras):
                    q = paras[idx + offset]
                    hq_side = parallel_hits(q["text"], "一方面")
                    if hq_side:
                        _format_cross_parallel(findings, p, hp_side, q, hq_side)
                        break


def check_quote(no, text, findings):
    for m in re.finditer(r"“([^”]{1,200})”", text):
        c = m.group(1).strip()
        if len(c) > 12 or re.search(r"[，；。！？]", c):
            continue
        if not cjk_len(c) and re.search(r"[A-Za-zÀ-ÿ]", c):
            continue
        if re.fullmatch(r"[A-Za-z0-9\s\-–—_.·×+/%()（）]+", c):
            continue
        add(findings, "quote", no, text, m.start(), m.end(), m.group(0))


def check_paren(no, text, findings):
    matches = list(re.finditer(r"（([^（）]{1,300})）", text)) + list(re.finditer(r"\(([^()]{1,300})\)", text))
    matches.sort(key=lambda item: item.start())
    for m in matches:
        c = m.group(1).strip()
        if not cjk_len(c):
            continue
        if re.fullmatch(r"\s*(?:表|图|Table|Fig\.?)\s*\d+[A-Za-z]?\s*", c, re.I):
            continue
        if AUTHOR_YEAR_RE.search(c):
            continue
        if cjk_len(c) > 8 or c == "半定量":
            add(findings, "paren", no, text, m.start(), m.end(), m.group(0))


def check_banned(no, text, banned, findings):
    hits = [(m.start(), m.end(), term) for term in banned for m in re.finditer(re.escape(term), text)]
    for start, end, term in sorted(set(hits)):
        add(findings, "banned", no, text, start, end, term)


def format_text(path, analyzed, findings):
    lines = [f"文件：{path}", f"分析段落：{analyzed}（仅扫描摘要与正文；已跳过表格与参考文献）", ""]
    total = 0
    for key, name in CATS:
        items = findings[key]
        total += len(items)
        lines.append(f"[{name}] {len(items)} 处")
        lines += [f"  - 第 {it['paragraph']} 段：{it['snippet']}" for it in items]
    return "\n".join(lines + ["", f"合计：{total} 处", f"说明：{DISCLAIMER}"])


def analyze_file(path, topic=None):
    raw_paras = read_paragraphs(path)
    banned = GENERIC_BANNED + (WAX_BANNED if topic == "wax" else [])
    findings = {key: [] for key, _ in CATS}
    paras = []
    for no, raw, style in raw_paras:
        text = normalize_target_paragraph(no, raw, style)
        if text is None:
            continue
        paras.append({"no": no, "text": text})
        for check in (check_colon, check_grand, check_quote, check_paren):
            check(no, text, findings)
        check_banned(no, text, banned, findings)
    check_parallel(paras, findings)
    return len(paras), findings


def main(argv=None):
    ap = argparse.ArgumentParser(description="只读检查中文论文的微观 AI 味与标点病灶")
    ap.add_argument("path", help=".docx / .md / .txt 文件路径")
    ap.add_argument("--json", action="store_true", help="输出单个 JSON")
    ap.add_argument("--topic", choices=["wax"], help="追加专题禁词；wax 为蜡质专题")
    args = ap.parse_args(argv)
    path = Path(args.path)
    try:
        analyzed, findings = analyze_file(path, topic=args.topic)
    except CheckMicroError as exc:
        print(f"check_micro_zh: {exc}", file=sys.stderr)
        return 1
    if args.json:
        total = sum(len(v) for v in findings.values())
        payload = {
            "schema_version": SCHEMA_VERSION,
            "file": str(path),
            "topic": args.topic,
            "tables_excluded": True,
            "disclaimer": DISCLAIMER,
            "paragraphs_analyzed": analyzed,
            "total": total,
            "counts": {name: len(findings[key]) for key, name in CATS},
            "findings": {name: findings[key] for key, name in CATS},
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(format_text(path, analyzed, findings))
    return 0


if __name__ == "__main__":
    sys.exit(main())
