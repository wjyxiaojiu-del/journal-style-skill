# -*- coding: utf-8 -*-
"""园艺学报110篇研究型论文文体蒸馏。"""
import fitz, os, re, sys, json, statistics as st
sys.stdout.reconfigure(encoding="utf-8")
DEST = r"<corpus-dir>/园艺学报研究论文"
OUTJ = r"<analysis-dir>/yyxb-research-style.json"

def han(s): return sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")

SECTION_PATS = [
    ("材料与方法", r"材料与方法|材料和方法"),
    ("结果与分析", r"结果与分析|结果与分析"),
    ("结果与讨论", r"结果与讨论"),
    ("讨\s*论", r"讨\s*论"),
    ("结\s*论", r"结\s*论"),
    ("结果", r"^结果"),
    ("讨论", r"^讨论"),
]

docs = []
files = sorted(f for f in os.listdir(DEST) if f.endswith(".pdf"))
for f in files:
    path = os.path.join(DEST, f)
    try:
        doc = fitz.open(path)
        full = "".join(p.get_text() for p in doc)
        doc.close()
    except Exception:
        continue
    t = re.sub(r"\s+", "", full)
    m = re.match(r"园艺学报(\d+\(\d+\))_(\d+)\.pdf", f)
    issue, aid = (m.group(1), m.group(2)) if m else ("", "")
    # split 参考文献
    refpos = t.find("参考文献")
    body = t[:refpos] if refpos > 500 else t
    refs = t[refpos:] if refpos > 500 else ""
    # 摘要
    mab = re.search(r"摘\s*要[:：](.*?)关\s*键\s*词", body, re.S)
    ab = mab.group(1) if mab else ""
    kw = re.search(r"关\s*键\s*词[:：]([^\n]{4,120})", full)
    kw_n = len(re.split(r"[；;]", kw.group(1))) if kw else 0
    # dates on page 1
    dates = re.search(r"收稿日期[:：]([\d–\-]+)[；;]修回日期[:：]([\d–\-]+)", body)
    def d2n(s):
        m = re.match(r"(\d{4})[–\-](\d{2})[–\-](\d{2})", s)
        return (int(m.group(1)) * 372 + int(m.group(2)) * 31 + int(m.group(3))) if m else None
    gap = (d2n(dates.group(2)) - d2n(dates.group(1))) if dates else None
    fund = int(bool(re.search(r"基金项目", body)))
    # sections
    sec = {name: int(bool(re.search(pat, body))) for name, pat in SECTION_PATS}
    # refs count: entries like 作者. 年份 or [1]
    # 园艺学报著者-年份制：中文文献 = 英文对照行 + 中文行，(in Chinese) 标记中文语种文献
    ydots = len(re.findall(r"\.(?:19|20)\d{2}[a-e]?\.", refs))
    inchinese = len(re.findall(r"inChinese|in Chinese", refs))
    ref_n = max(ydots - inchinese, 0)
    cn_refs = len(re.findall(r"[\u4e00-\u9fff]{2,12}[，,]\s*\d{4}", refs))
    figs = max([int(x) for x in re.findall(r"图(\d+)", body)] or [0])
    tabs = max([int(x) for x in re.findall(r"表(\d+)", body)] or [0])
    per = lambda c: round(c / max(han(body), 1) * 10000, 1)
    sents = [s for s in re.split(r"[。！？]", body) if han(s) >= 10]
    docs.append({
        "file": f, "issue": issue, "articleId": aid,
        "han_body": han(body), "han_abs": han(ab),
        "kw_n": kw_n, "avg_sent": round(sum(han(s) for s in sents) / max(len(sents), 1), 1),
        "weyan": per(len(re.findall(r"本研究|本文|本研究中", body))),
        "biaoming": per(len(re.findall(r"表明", body))),
        "jieguo": per(len(re.findall(r"结果显示|结果表明|结果表明，|结果显示，", body))),
        "weile": per(len(re.findall(r"为了|为探究|为明确|为研究|旨在", body))),
        "future": per(len(re.findall(r"有待|亟待|仍需|进一步研究|为.{2}提供(参考|依据)", body))),
        "however": per(len(re.findall(r"然而|但|却", body))),
        "moreover": per(len(re.findall(r"同时|此外|另外|而且", body))),
        "figs": figs, "tabs": tabs, "ref_n": ref_n, "cn_refs": cn_refs,
        "fund": fund, "review_days": gap,
        **sec,
    })

n = len(docs)
print("docs:", n)
def med(k):
    vals = [d[k] for d in docs if d[k] not in (None, 0)] or [0]
    vals2 = [d[k] for d in docs]
    return st.median(vals)
KEYS = ["han_body", "han_abs", "kw_n", "avg_sent", "weyan", "biaoming", "jieguo", "weile", "future", "however", "moreover", "figs", "tabs", "ref_n", "cn_refs", "review_days"]
for k in KEYS:
    print(f"  {k:>12}: 中位 {med(k)} | 均值 {round(st.mean([d[k] for d in docs if d[k] is not None]),1)}")
for name, _ in SECTION_PATS:
    cnt = sum(1 for d in docs if d.get(name))
    print(f"  含[{name}]: {cnt}/{n} ({cnt*100//n}%)")
print(f"  有基金项目: {sum(d['fund'] for d in docs)}/{n}")
json.dump(docs, open(OUTJ, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("saved", OUTJ)
