# -*- coding: utf-8 -*-
"""期刊风格统一体检脚本：check.py <稿件路径> [--profile 目标] [--json]
profiles: zh-research | zh-review | en-research-hpj | en-review-hpj | en-nature
支持 docx / pdf / txt。
"""
import sys, os, re, json, zipfile
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
sys.stdout.reconfigure(encoding="utf-8")

# ---------------- baselines ----------------
BASELINES = {
    "zh-research": {"lang": "zh", "body_han": 7039, "ab_han": 300, "avg_sent": 62,
        "dens": {"本研究|本文": 9.0, "表明": 13.4, "结果显示|结果表明": 4.0, "为了|为探究|为明确|旨在": 2.2,
                  "有待|亟待|仍需": 2.0, "然而|但": 7.6, "同时|此外": 7.9},
        "figs": 8, "tabs": 3, "refs": 34.5},
    "zh-review": {"lang": "zh", "ab_han": 300, "avg_sent": 62,
        "dens": {"本文中|本文": 6.0, "以期为|提供理论参考": 2.0, "同时|此外": 7.9, "然而|但": 7.6,
                  "有待|亟待|仍需": 2.0, "表明": 1.9},
        "refs": 69, "selfref_note": "14/19 篇含'本文中系统'，7/19 含'以期为…提供'"},
    "en-research-hpj": {"lang": "en", "avg_sent": 21.0, "long30": 16.2,
        "dens": {"we": 20.0, "passive": 111.0, "moreover|furthermore|in addition": 8.6, "however": 5.9,
                  "notably|interestingly|importantly": 2.2},
        "figs": 3, "cite": "author-year", "refs": 28.3},
    "en-review-hpj": {"lang": "en", "avg_sent": 21.3, "ab_words": 198, "long30": 16.2,
        "dens": {"this review|we review|we summarize|we discuss|we synthesize": 1.8, "we": 1.4,
                  "passive": 37.3, "moreover|furthermore|in addition": 11.8, "however": 5.9,
                  "notably|interestingly|importantly": 1.8,
                  "remains|open question|knowledge gap|warrant|future": 2.3},
        "cite": "author-year", "refs": 79.3},
    "en-nature": {"lang": "en", "avg_sent": 22.5, "short10": 15.5, "long30": 20.6,
        "dens": {"we": 31.0, "passive": 110.0, "here we": 0.8, "moreover|furthermore|in addition": 4.0,
                  "however": 3.7, "notably|strikingly|remarkably|importantly": 2.1,
                  "remains|future|warrant": 0.8},
        "figs": 10, "numbered_headings": False, "ab_words": 200, "cite": "superscript-number"},
}

def extract_text(path):
    p = path.lower()
    if p.endswith(".docx"):
        with zipfile.ZipFile(path) as z:
            root = ET.fromstring(z.read("word/document.xml"))
        paras = []
        for para in root.iter(W + "p"):
            t = "".join(n.text or "" for n in para.iter(W + "t"))
            if t.strip():
                paras.append(t.strip())
        return "\n".join(paras)
    if p.endswith(".pdf"):
        import fitz
        doc = fitz.open(path)
        t = "".join(pg.get_text() for pg in doc)
        doc.close()
        return t
    with open(path, encoding="utf-8", errors="ignore") as f:
        return f.read()

def han(s): return sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")
def words(s): return re.findall(r"[A-Za-z][A-Za-z'\-]*", s)

def analyze(text, profile):
    t = re.sub(r"\s+", " ", text)
    if BASELINES[profile]["lang"] == "zh":
        total = han(t)
        sents = [s for s in re.split(r"[。！？]", t) if han(s) >= 10]
        avg_sent = round(sum(han(s) for s in sents) / max(len(sents), 1), 1)
        per = lambda c: round(c / max(total, 1) * 10000, 1)
        dens = {pat: per(len(re.findall(pat, t))) for pat in BASELINES[profile]["dens"]}
        out = {"正文汉字": total, "句长(汉字/句)": avg_sent}
    else:
        total = len(words(t))
        sents = [s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z(])", t) if len(words(s)) >= 5]
        lens = [len(words(s)) for s in sents]
        avg_sent = round(sum(lens) / max(len(lens), 1), 1)
        per = lambda c: round(c / max(total, 1) * 10000, 1)
        dens = {}
        for pat in BASELINES[profile]["dens"]:
            if pat == "passive":
                dens["被动语态"] = per(len(re.findall(r"\b(?:was|were|is|are|been)\s+\w{3,}ed\b", t)))
            else:
                dens[pat.split("|")[0]] = per(len(re.findall(r"(?i)\b(?:" + pat + r")\b", t)))
        out = {"words": total, "avg_sent": avg_sent}
        if "long30" in BASELINES[profile]:
            out["long30%"] = round(sum(1 for L in lens if L > 30) / max(len(lens), 1) * 100, 1)
        if "short10" in BASELINES[profile]:
            out["short10%"] = round(sum(1 for L in lens if L < 10) / max(len(lens), 1) * 100, 1)
    for k, v in dens.items():
        out[k] = v
    # abstract
    if BASELINES[profile]["lang"] == "zh":
        mab = re.search(r"摘\s*要[:：](.*?)关\s*键\s*词", t, re.S)
        if mab: out["摘要汉字"] = han(mab.group(1))
    else:
        mab = re.search(r"\bA\s?B\s?S\s?T\s?R\s?A\s?C\s?T\b(.*?)(?=\bIntroduction\b|\bKeywords\b|\bMain\b)", t, re.I | re.S)
        if mab: out["abstract words"] = len(words(mab.group(1)))
    # figures/tables/refs
    out["图"] = max([int(x) for x in re.findall(r"图\s*(\d+)|Fig(?:ure|\.)\s*(\d+)", t) for x in x if x] or [0])
    out["表"] = max([int(x) for x in re.findall(r"表\s*(\d+)|Table\s*(\d+)", t) for x in x if x] or [0])
    refpos = max(t.find("参考文献"), t.rfind("References")) if ("参考文献" in t or "References" in t) else -1
    if refpos > 500:
        refs = t[refpos:]
        ydots = len(re.findall(r"\.\s*(?:19|20)\d{2}[a-e]?\s*\.", refs))
        inch = len(re.findall(r"in\s*Chinese", refs, re.I))
        out["参考文献"] = max(ydots - inch, 0) if inch else (ydots - inch if ydots else len(re.findall(r"\[\d{1,3}\]", refs)))
    return out, t

def compare(measured, profile):
    base = BASELINES[profile]
    print(f"\n=== 对照基线 [{profile}] ===")
    print(f"{'指标':<28}{'稿件':>10}{'基线':>10}  判定")
    def cmp(label, val, target, lo=0.5, hi=1.6):
        if not target or val is None: return
        r = val / target if target else 0
        flag = "✓" if lo <= r <= hi else "⚠"
        print(f"{label:<28}{val:>10}{target:>10}  {flag} ({r:.1f}x)")
    for k, v in measured.items():
        tgt = base.get(k)
        if isinstance(tgt, (int, float)) and v:
            cmp(k, v, tgt)
    for pat, tgt in base.get("dens", {}).items():
        val = measured.get(pat.split("|")[0])
        if val:
            cmp(f"密度 {pat.split('|')[0]}", val, tgt)
    # qualitative reminders
    notes = {
        "zh-research": ["材料与方法/结果与分析/讨论 三章齐全？", "结果小节标题即结论？", "基金/通信作者/收稿日期齐全？", "文献中英对照双列？"],
        "zh-review": ["'本文中系统综述'自指句？", "'以期为…提供理论参考'收束？", "展望章分点（1）（2）（3）？"],
        "en-research-hpj": ["编号章节（1. Materials and methods）？", "author-year 引用（Liu C 空格）？", "In conclusion 收尾？"],
        "en-review-hpj": ["'This review highlights…' 自指？", "Conclusions and perspectives 独立章？", "每 2–3 节一个 gap 句？"],
        "en-nature": ["'Here we show that…' 招牌句？", "无编号章节？", "图 ≥10 幅多面板？", "结尾不写长展望？", "引用上标数字？"],
    }
    print("\n定性检查项（人工确认）:")
    for nt in notes[profile]:
        print("  [ ] " + nt)

if __name__ == "__main__":
    args = sys.argv[1:]
    path = None; profile = None
    i = 0
    while i < len(args):
        if args[i] == "--profile": profile = args[i + 1]; i += 2
        elif args[i] == "--json": i += 1
        else: path = args[i]; i += 1
    if not path or not profile or profile not in BASELINES:
        print("用法: check.py <稿件路径> --profile <zh-research|zh-review|en-research-hpj|en-review-hpj|en-nature> [--json]")
        sys.exit(1)
    text = extract_text(path)
    measured, t = analyze(text, profile)
    print(f"稿件: {path} | profile: {profile}")
    for k, v in measured.items(): print(f"  {k}: {v}")
    compare(measured, profile)
