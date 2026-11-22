# -*- coding: utf-8 -*-
"""综述专用文体指纹 v2：45篇英文综述（HPJ/HR/PBT）+ 用户v10EN对比。"""
import json, re, sys, os, statistics as st
import fitz
import zipfile
import xml.etree.ElementTree as ET
sys.stdout.reconfigure(encoding="utf-8")
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
BASE = r"<corpus-dir>/英文综述风格语料"
DRAFT = sys.argv[1] if len(sys.argv) > 1 else "DRAFT.docx  # 用法: python check-en-research.py <你的稿件.docx>"

def words(s): return re.findall(r"[A-Za-z][A-Za-z'\-]*", s)

def metrics(txt):
    t = re.sub(r"\s+", " ", txt)
    ws = words(t); n = len(ws)
    low = " " + t.lower() + " "
    per = lambda c: round(c / max(n, 1) * 10000, 1)
    sents = [s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z(])", t) if len(words(s)) >= 5]
    lens = [len(words(s)) for s in sents]
    # abstract text between Abstract and (Keywords|1 Introduction|Introduction)
    mab = re.search(r"\bA\s?B\s?S\s?T\s?R\s?A\s?C\s?T\b(.*?)(?=\bK\s?e\s?y\s?w\s?o\s?r\s?d\s?s?\b|\b1\s+Introduction\b|\bIntroduction\b)", t, re.I | re.S)
    ab = mab.group(1) if mab else ""
    ab_words = len(words(ab))
    # headings
    heads = re.findall(r"(?m)^\s*(\d+(?:\.\d+)*)\.?\s+([A-Z][A-Za-z \-&,]{3,60})\s*$", t)
    ref_count = len(re.findall(r"\[\d{1,3}\]|\(?[A-Z][A-Za-z.\-]+(?:\s+et al\.?)?,?\s*(?:19|20)\d{2}[a-z]?\)?", t.split("References")[-1])) if "References" in t else 0
    return {
        "words": n,
        "avg_sent": round(sum(lens) / max(len(lens), 1), 1) if lens else 0,
        "long30": round(sum(1 for L in lens if L > 30) / max(len(lens), 1) * 100, 1) if lens else 0,
        "we": per(len(re.findall(r"\bwe\b", t, re.I))),
        "passive": per(len(re.findall(r"\b(?:was|were|is|are|been)\s+\w{3,}ed\b", t))),
        "cite_ay": per(len(re.findall(r"\([A-Z][A-Za-z.&\s'’-]{2,40},\s*(?:19|20)\d{2}[a-z]?\)", t))),
        "cite_num": per(len(re.findall(r"\[\d{1,3}\]", t))),
        "here_we": per(len(re.findall(r"\b(?:here,?\s+we|in this review,?\s+we|in this (article|paper),?\s+we)\b", t, re.I))),
        "this_review": per(len(re.findall(r"\bthis review\b|\bthis article reviews\b|\bwe review\b|\bwe summarize\b|\bwe survey\b|\bwe discuss\b", t, re.I))),
        "review_noun": per(len(re.findall(r"\breviews?\b", t, re.I))),
        "perspectives_section": int(bool(re.search(r"(?m)^\s*\d*\.?\s*(conclusions? (and|&)? ?(perspectives|future|outlook|remarks)|perspectives|future (directions|perspectives|prospects|challenges|trends)|outlook|summary and (outlook|perspectives)|open questions|remaining (challenges|questions)|knowledge gaps)", t, re.I))),
        "taken_together": per(len(re.findall(r"\btaken together\b|\bin conclusion\b|\bin summary\b|\bcollectively\b|\boverall,\b", t, re.I))),
        "future_gap": per(len(re.findall(r"\bremains? (?:to be|unclear|elusive|unknown|poorly understood)\b|\bwarrant|\bfurther (?:studies|research|investigation|exploration)\b|\bfuture (?:studies|research|work|directions)\b|\bopen questions?\b|\bknowledge gaps?\b", t, re.I))),
        "notably": per(len(re.findall(r"\bnotably\b|\binterestingly\b|\bimportantly\b|\bstrikingly\b", t, re.I))),
        "however": per(len(re.findall(r"\bhowever\b", t, re.I))),
        "moreover": per(len(re.findall(r"\bmoreover\b|\bfurthermore\b|\bin addition\b|\badditionally\b", t, re.I))),
        "therefore": per(len(re.findall(r"\btherefore\b|\bthus\b|\bhence\b|\bconsequently\b", t, re.I))),
        "figures": max([int(x) for x in re.findall(r"\bFig(?:ure|\.)\s*(\d+)", t)] or [0]),
        "tables": max([int(x) for x in re.findall(r"\bTable\s*(\d+)", t)] or [0]),
        "ab_words": ab_words,
        "heads": [f"{a} {b.strip()}" for a, b in heads][:14],
        "head_n": len(heads),
    }

docs = []
for tag in ["HPJ", "HR", "PBT"]:
    d = os.path.join(BASE, tag)
    if not os.path.isdir(d): continue
    for f in sorted(os.listdir(d)):
        if not f.endswith(".pdf"): continue
        try:
            doc = fitz.open(os.path.join(d, f))
            txt = "".join(p.get_text() for p in doc)
            npg = doc.page_count
            doc.close()
        except Exception:
            continue
        m = metrics(txt)
        m.update({"tag": tag, "file": f, "pages": npg})
        docs.append(m)
print("docs:", len(docs))

with zipfile.ZipFile(DRAFT) as z:
    root = ET.fromstring(z.read("word/document.xml"))
draft = "\n".join("".join(n.text or "" for n in p.iter(W + "t")).strip() for p in root.iter(W + "p") if "".join(n.text or "" for n in p.iter(W + "t")).strip())
um = metrics(draft)
um["tag"] = "USER"

print(f"\n{'指标(/万词)':<24}{'HPJ(20)':>10}{'HR(22)':>10}{'PBT(3)':>10}{'v10EN':>10}")
KEYS = ["avg_sent","long30","we","passive","cite_ay","cite_num","here_we","this_review","taken_together","future_gap","notably","however","moreover","therefore","figures","ab_words"]
out = {}
for k in KEYS:
    row = []
    for tag in ["HPJ", "HR", "PBT"]:
        vals = [d[k] for d in docs if d["tag"] == tag]
        row.append(sorted(vals)[len(vals) // 2] if vals else 0)
    print(f"{k:<24}{row[0]:>10}{row[1]:>10}{row[2]:>10}{um[k]:>10}")
    out[k] = row
out["user"] = {k: um[k] for k in KEYS}
out["per_doc"] = [{k: d[k] for k in ["tag", "file", "words", "avg_sent", "we", "passive", "cite_ay", "cite_num", "this_review", "perspectives_section", "head_n", "figures", "ab_words"]} for d in docs]
# perspectives section share
for tag in ["HPJ", "HR", "PBT"]:
    ds = [d for d in docs if d["tag"] == tag]
    print(f"{tag} 含展望章节比例: {sum(d['perspectives_section'] for d in ds)}/{len(ds)}")
# sample review self-reference sentences
print("\n== 综述自指句采样 ==")
n = 0
for d in docs:
    if n >= 5: break
    doc = fitz.open(os.path.join(BASE, d["tag"], d["file"]))
    t = re.sub(r"\s+", " ", "".join(p.get_text() for p in doc))
    doc.close()
    m = re.search(r"(In this review[^.]{5,120}\.|This review[^.]{5,120}\.|Here, we review[^.]{5,120}\.|We summarize[^.]{5,120}\.)", t)
    if m:
        print(f"  [{d['tag']}] {m.group(0)[:110]}")
        n += 1
json.dump({"agg": out, "user": um}, open("review-style-v2.json", "w", encoding="utf-8"), ensure_ascii=False, default=str)
print("\nsaved review-style-v2.json")
