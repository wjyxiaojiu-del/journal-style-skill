# -*- coding: utf-8 -*-
"""英文风格指纹：三刊51篇研究论文(+1篇mango mini-review) vs 用户v10EN英文综述初稿。"""
import json, re, sys, os
import fitz
import zipfile
import xml.etree.ElementTree as ET
sys.stdout.reconfigure(encoding="utf-8")

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MANIFEST = "corpus-manifest.json"
DRAFT = sys.argv[1] if len(sys.argv) > 1 else "DRAFT.docx  # 用法: python check-en-research.py <你的稿件.docx>"

def words(s):
    return re.findall(r"[A-Za-z][A-Za-z'\-]*", s)

CONNECTIVES = ["However", "Therefore", "Thus", "Moreover", "Furthermore", "In addition", "Additionally",
               "Notably", "Importantly", "Overall", "Together", "Collectively", "Meanwhile", "Specifically",
               "In contrast", "By contrast", "Consistently", "Accordingly", "Hence", "Consequently",
               "Nevertheless", "Nonetheless", "Indeed", "In summary", "Taken together", "In conclusion",
               "Although", "While", "Despite", "Finally", "Similarly", "Likewise", "Conversely", "Here", "First", "Second", "Then"]
VERBS = ["demonstrated", "showed", "revealed", "indicated", "suggested", "confirmed", "found", "observed",
         "identified", "uncovered", "elucidated", "proposed", "established", "highlighted", "reported", "provided"]
HEDGE = ["may", "might", "could", "likely", "presumably", "possibly", "appears", "seems", "probably", "perhaps", "potentially", "suggesting", "indicating"]
FUTURE = ["future", "further studies", "further research", "remains to be", "warrant", "warrants", "needed to", "will help", "will be useful", "interesting to", "investigate", "explore"]

def fingerprint(text, label):
    t = re.sub(r"\s+", " ", text)
    ws = words(t)
    n = len(ws)
    fp = {"label": label, "words": n}
    low = " " + t.lower() + " "
    # sentence stats (split on . ! ? followed by space+capital or end)
    sents = re.split(r"(?<=[.!?])\s+(?=[A-Z(])", t)
    sents = [s for s in sents if len(words(s)) >= 5]
    lens = [len(words(s)) for s in sents]
    fp["n_sents"] = len(sents)
    fp["avg_sent_words"] = round(sum(lens) / max(len(lens), 1), 1)
    fp["long30_ratio"] = round(sum(1 for L in lens if L > 30) / max(len(lens), 1) * 100, 1)
    per10k = lambda c: round(c / n * 10000, 1)
    fp["conn"] = {c: per10k(low.count(" " + c.lower() + " ")) for c in CONNECTIVES}
    fp["verbs"] = {v: per10k(low.count(" " + v + " ")) for v in VERBS}
    fp["hedge"] = {h: per10k(low.count(" " + h + " ")) for h in HEDGE}
    fp["we_per10k"] = per10k(len(re.findall(r"\bwe\b", t, re.I)))
    fp["our_per10k"] = per10k(len(re.findall(r"\bour\b", t, re.I)))
    fp["passive_per10k"] = per10k(len(re.findall(r"\b(?:was|were|is|are|been)\s+\w+ed\b", t)))
    fp["cite_per10k"] = per10k(len(re.findall(r"[（(][A-Z][A-Za-z&\s,\.]+?,\s*(?:19|20)\d{2}[a-z]?[）)]", t)))
    # section headings
    heads = re.findall(r"(?m)^\s*(\d+(?:\.\d+)*)\.?\s+([A-Z][A-Za-z \-]{3,40})\s*$", t)
    fp["headings"] = [f"{a} {b.strip()}" for a, b in heads][:20]
    fp["has_materials_methods"] = bool(re.search(r"materials\s+and\s+methods", t, re.I))
    # n-grams
    def ngrams(k):
        from collections import Counter
        c = Counter(tuple(ws[i:i+k]) for i in range(len(ws) - k))
        return c
    return fp, sents, ws

def extract_pdf_texts():
    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    out = []
    for m in manifest:
        try:
            doc = fitz.open(m["path"])
            txt = "".join(p.get_text() for p in doc)
            doc.close()
            m2 = dict(m); m2["text"] = txt
            out.append(m2)
        except Exception as e:
            print("skip", m["title"][:40], e)
    return out

def extract_docx(path):
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("word/document.xml"))
    paras = []
    for p in root.iter(W + "p"):
        t = "".join(n.text or "" for n in p.iter(W + "t"))
        if t.strip(): paras.append(t.strip())
    return "\n".join(paras)

texts = extract_pdf_texts()
print("extracted:", len(texts))
results = []
for m in texts:
    fp, sents, ws = fingerprint(m["text"], f"{m['tag']}|{m['year']}|{(m['title'] or '')[:40]}")
    results.append(fp)
# aggregate per journal
from collections import defaultdict
agg = defaultdict(lambda: {"words": 0, "conn": defaultdict(float), "verbs": defaultdict(float), "hedge": defaultdict(float), "we": 0, "passive": 0, "cite": 0, "avg_sent": []})
for fp in results:
    tag = fp["label"].split("|")[0]
    a = agg[tag]
    a["words"] += fp["words"]
    a["avg_sent"].append(fp["avg_sent_words"])
    for k, v in fp["conn"].items(): a["conn"][k] += v * fp["words"] / 10000
    for k, v in fp["verbs"].items(): a["verbs"][k] += v * fp["words"] / 10000
    for k, v in fp["hedge"].items(): a["hedge"][k] += v * fp["words"] / 10000
    a["we"] += fp["we_per10k"] * fp["words"] / 10000
    a["passive"] += fp["passive_per10k"] * fp["words"] / 10000
    a["cite"] += fp["cite_per10k"] * fp["words"] / 10000
# user draft
draft_txt = extract_docx(DRAFT)
dfp, dsents, dws = fingerprint(draft_txt, "USER_v10EN")
print("\n== USER v10EN ==  words:", dfp["words"], "| avg_sent:", dfp["avg_sent_words"], "| long30:", dfp["long30_ratio"])
print("we/10k:", dfp["we_per10k"], "| passive/10k:", dfp["passive_per10k"], "| cite/10k:", dfp["cite_per10k"])
print("headings:", dfp["headings"][:12])

print("\n== 三刊聚合 (per 10k words) ==")
for tag, a in agg.items():
    n_docs = sum(1 for fp in results if fp["label"].startswith(tag + "|"))
    print(f"\n--- {tag} ({n_docs} docs, {a['words']} words, avg_sent {round(sum(a['avg_sent'])/len(a['avg_sent']),1)})")
    top_conn = sorted(a["conn"].items(), key=lambda x: -x[1])[:12]
    print("  conn:", ", ".join(f"{k}:{v:.1f}" for k, v in top_conn))
    top_verb = sorted(a["verbs"].items(), key=lambda x: -x[1])[:10]
    print("  verbs:", ", ".join(f"{k}:{v:.1f}" for k, v in top_verb))
    top_hedge = sorted(a["hedge"].items(), key=lambda x: -x[1])[:8]
    print("  hedge:", ", ".join(f"{k}:{v:.1f}" for k, v in top_hedge))
    print(f"  we:{a['we']:.1f} passive:{a['passive']:.1f} cite:{a['cite']:.1f}")

json.dump({"per_doc": results, "agg": {k: dict(v) for k, v in agg.items()}, "user": dfp},
          open("en-style-fingerprint.json", "w", encoding="utf-8"), ensure_ascii=False, default=str)
print("\nsaved en-style-fingerprint.json")
