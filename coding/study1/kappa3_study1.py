"""研究一三人抽查的一致性（重建 2026-11-25 的計算；成員B 12/12 補寫，AI 協助）。
用法：python3 kappa3_study1.py <A 表> <B 表> <C 表> <AI 抽查 60 則> [輸出 json]
輸出每類（rows 欄位順序）：類別；A、B、C、AI 的標記數；A-B、A-C、B-C 的 Cohen's κ；三人 Fleiss κ；
三人多數決對 AI 的 κ；A、B、C 各自對 AI 的 κ。另輸出 K1–K9 的平均（K10 幾乎無人使用，不計）。
"""
import csv, json, math, sys
CATS = ["K1獲利了結", "K2停損", "K3不願認賠等回本", "K4提到帳上損益或成本", "K5以起始價或價位關卡為參考",
        "K6依筆記或自訂規則", "K7走勢判斷", "K8身分或投資風格", "K9交易成本", "K10其他或無法判斷"]
def read(p):
    with open(p, encoding="utf-8-sig") as f:
        return {r["id"]: {c: (r.get(c) or "").strip() in ("1", "是", "v", "V", "y", "Y") for c in CATS} for r in csv.DictReader(f)}
def ck(x, y):
    n = len(x); po = sum(u == v for u, v in zip(x, y)) / n
    p1, p2 = sum(x) / n, sum(y) / n; pe = p1 * p2 + (1 - p1) * (1 - p2)
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")
def fleiss(cols):
    n, m = len(cols[0]), len(cols)
    cnt = [sum(c[i] for c in cols) for i in range(n)]
    P = sum((k * k + (m - k) ** 2 - m) / (m * (m - 1)) for k in cnt) / n
    p = sum(cnt) / (n * m); Pe = p * p + (1 - p) ** 2
    return (P - Pe) / (1 - Pe) if Pe < 1 else float("nan")
A, B, C, AI = (read(p) for p in sys.argv[1:5])
ids = sorted(set(A) & set(B) & set(C) & set(AI))
rows = []
for c in CATS:
    a, b, cc, ai = ([d[i][c] for i in ids] for d in (A, B, C, AI))
    maj = [u + v + w >= 2 for u, v, w in zip(a, b, cc)]
    r = [c, sum(a), sum(b), sum(cc), sum(ai), ck(a, b), ck(a, cc), ck(b, cc), fleiss([a, b, cc]),
         ck(maj, ai), ck(a, ai), ck(b, ai), ck(cc, ai)]
    rows.append([v if isinstance(v, (str, int)) else round(v, 3) for v in r])
out = {"n": len(ids), "rows": rows}
k9 = rows[:9]
mean = lambda j: round(sum(r[j] for r in k9) / 9, 3)
summary = {"Fleiss_K1toK9": mean(8), "majority_vs_AI_K1toK9": mean(9)}
print(json.dumps(out, ensure_ascii=False, indent=1)); print(summary)
if len(sys.argv) > 5: json.dump(out, open(sys.argv[5], "w"), ensure_ascii=False)
