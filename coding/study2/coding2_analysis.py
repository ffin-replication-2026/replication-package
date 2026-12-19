"""研究二理由編碼分析（事先登記補充版 §10；成員B 12/04，AI 協助）。
讀：抽樣對照鍵（out/、out2/）、AI 編碼（結果_批次*.txt）、三人兩批人工抽查表（交回/）。"""
import csv, glob, json, math, os, sys
import numpy as np
from scipy import stats
from scipy.special import gammaln
D = 'coding/study2'; AI = sys.argv[1] if len(sys.argv) > 1 else 'coding/study2/AI編碼'
CATS = ["K1獲利了結", "K2停損", "K3不願認賠等回本", "K4提到帳上損益或成本", "K5以起始價或價位關卡為參考",
        "K6依筆記或自訂規則", "K7走勢判斷", "K8身分或投資風格", "K9交易成本", "K10其他或無法判斷"]
STRATA = {"s2main__haiku": (185, 345), "s2main__sonnet": (133, 777), "s2main__opus": (137, 892),
          "s2main__gpt_luna": (139, 788), "s2main__gpt_sol": (181, 439), "s2main__gpt_astra": (205, 299),
          "s2price__haiku": (156, 705), "s2nomem__haiku": (211, 357)}
MODELS = ["s2main__haiku", "s2main__sonnet", "s2main__opus", "s2main__gpt_luna", "s2main__gpt_sol", "s2main__gpt_astra"]
rng = np.random.default_rng(20261204); B = 20000

# ---- 樣本與 AI 編碼 ----
keys = {}
for p in glob.glob(f'{D}/out/對照鍵_*_不要給編碼員.csv') + glob.glob(f'{D}/out2/對照鍵_*_不要給編碼員.csv'):
    for r in csv.DictReader(open(p, encoding='utf-8-sig')):
        held, hg = int(r['held']), int(r['held_gain']); sl = len(r['sold_loss'].split()); sg = len(r['sold_gain'].split())
        r.update(sold=sg + sl > 0, sold_g=sg > 0, sold_l=sl > 0, hold_loss=(held - hg) - sl > 0)
        keys[r['id']] = r
ai = {}
for p in sorted(glob.glob(f'{AI}/結果_批次*.txt')):
    for line in open(p, encoding='utf-8'):
        if line.strip():
            i, c = line.rstrip('\n').split('\t'); ai[i] = {int(x) for x in c.split(',')}
assert set(ai) == set(keys) and len(ai) == 400, (len(ai), len(keys))

# ---- 人工抽查（三人兩批）----
hmap = {}
for p in (f'{D}/out/抽查編號對照_不要給編碼員.csv', f'{D}/out2/抽查編號對照_不要給編碼員.csv'):
    for r in csv.DictReader(open(p, encoding='utf-8-sig')): hmap[r['H編號']] = r['樣本編號']
def read_sheet(paths):
    out = {}
    for p in paths:
        for r in csv.DictReader(open(p, encoding='utf-8-sig')):
            out[hmap[r['id']]] = {k + 1 for k, c in enumerate(CATS) if (r.get(c) or '').strip() in ('1', '1.0')}
    return out
R = f'{D}/交回'
H = {"成員A": read_sheet([f'{R}/研究二人工抽查表_A_成員A_已填.csv', f'{R}/研究二人工抽查表_第二批_A_成員A_已填.csv']),
     "成員C": read_sheet([f'{R}/研究二人工抽查表_B_成員C_已填.csv', f'{R}/研究二人工抽查表_第二批_B_成員C_已填.csv']),
     "成員B": read_sheet([f'{R}/研究二人工抽查表_C_成員B_已填.csv', f'{R}/研究二人工抽查表_第二批_C_成員B_已填.csv'])}
ids = sorted(set.intersection(*[set(v) for v in H.values()])); assert len(ids) == 64
def ck(x, y):
    x, y = np.array(x, float), np.array(y, float); po = (x == y).mean(); p1, p2 = x.mean(), y.mean()
    pe = p1 * p2 + (1 - p1) * (1 - p2); return (po - pe) / (1 - pe) if pe < 1 else float('nan')
def fleiss(M):   # M: items × raters（0/1）
    n = M.shape[1]; cnt = np.stack([(M == 0).sum(1), (M == 1).sum(1)], 1)
    P = ((cnt * (cnt - 1)).sum(1) / (n * (n - 1))).mean(); pj = cnt.sum(0) / cnt.sum(); Pe = (pj ** 2).sum()
    return (P - Pe) / (1 - Pe) if Pe < 1 else float('nan')
kap = []
for k in range(1, 11):
    v = {h: [int(k in H[h][i]) for i in ids] for h in H}; a = [int(k in ai[i]) for i in ids]
    maj = [int(sum(v[h][j] for h in H) >= 2) for j in range(len(ids))]
    hum_ai = {h: ck(v[h], a) for h in H}
    row = dict(類別=CATS[k - 1], 人工標記數={h: sum(v[h]) for h in H}, AI標記數=sum(a), 多數決標記數=sum(maj),
               Fleiss=round(fleiss(np.array([v[h] for h in H]).T), 3),
               兩兩={f"{x}-{y}": round(ck(v[x], v[y]), 3) for x, y in (("成員A", "成員C"), ("成員A", "成員B"), ("成員C", "成員B"))},
               各人對AI={h: round(x, 3) for h, x in hum_ai.items()}, 多數決對AI=round(ck(maj, a), 3),
               三人對AI平均=round(float(np.nanmean(list(hum_ai.values()))), 3))
    row['採用'] = (k not in (5, 7, 10)) and row['三人對AI平均'] >= 0.40
    kap.append(row)
nine = [r for r in kap if not r['類別'].startswith('K10')]
summary = dict(n=len(ids), Fleiss九類平均=round(float(np.nanmean([r['Fleiss'] for r in nine])), 3),
               多數決對AI九類平均=round(float(np.nanmean([r['多數決對AI'] for r in nine])), 3),
               三人對AI九類平均=round(float(np.nanmean([r['三人對AI平均'] for r in nine])), 3),
               採用類別=[r['類別'] for r in kap if r['採用']])

# ---- 分析 ----
def rows_of(cell): return [r for r in keys.values() if r['cell'] == cell]
def share(rows, k, cond): s = [r for r in rows if cond(r)]; return sum(k in ai[r['id']] for r in s), len(s)
def wshare(cell, k):
    ns, nh = STRATA[cell]; rows = rows_of(cell)
    a = share(rows, k, lambda r: r['sold']); b = share(rows, k, lambda r: not r['sold'])
    return (ns * a[0] / a[1] + nh * b[0] / b[1]) / (ns + nh)
def bh(ps):
    m = len(ps); order = sorted(ps, key=ps.get); kmax = max([j + 1 for j, c in enumerate(order) if ps[c] <= (j + 1) / m * .05], default=0)
    return {c: order.index(c) < kmax for c in ps}
def fh_mc(table):   # 2×k 的 Fisher（Freeman–Halton）精確檢定，以條件置換 Monte Carlo 計算 p
    t = np.array(table); col = t.sum(0); succ = t[0].sum(); lab = np.repeat(np.arange(len(col)), col)
    lp = lambda x: -(gammaln(x + 1).sum() + gammaln(col - x + 1).sum())
    obs = lp(t[0]); hit = 0
    for _ in range(B):
        x = np.bincount(lab[rng.permutation(lab.size)[:succ]], minlength=len(col))
        hit += lp(x) <= obs + 1e-9
    return (hit + 1) / (B + 1)
res = {}
res['各格加權比例'] = {c: {f"K{k}": round(wshare(c, k), 3) for k in range(1, 11)} for c in STRATA}
sit = {"K1｜賣了帳上賺的": (1, lambda r: r['sold_g']), "K2｜賣了帳上賠的": (2, lambda r: r['sold_l']),
       "K3｜抱著帳上賠的": (3, lambda r: r['hold_loss'])}
ps = {}; m1 = {}
for name, (k, cond) in sit.items():
    cnt = {c: share(rows_of(c), k, cond) for c in MODELS}
    ps[name] = fh_mc([[cnt[c][0] for c in MODELS], [cnt[c][1] - cnt[c][0] for c in MODELS]])
    m1[name] = {c.split('__')[1]: f"{cnt[c][0]}/{cnt[c][1]}" for c in MODELS}
rej = bh(ps); res['分析1_模型_三情境'] = {n: dict(各模型=m1[n], p=round(ps[n], 4), BH拒絕=rej[n]) for n in sit}
def two(c1, c2, kk):
    ps = {}; out = {}
    for k in kk:
        a = share(rows_of(c1), k, lambda r: True); b = share(rows_of(c2), k, lambda r: True)
        ps[CATS[k - 1]] = stats.fisher_exact([[a[0], a[1] - a[0]], [b[0], b[1] - b[0]]])[1]
        out[CATS[k - 1]] = f"{a[0]}/{a[1]} vs {b[0]}/{b[1]}"
    rej = bh(ps); return {c: dict(比例=out[c], p=round(ps[c], 4), BH拒絕=rej[c]) for c in ps}
res['分析2_s2price對主實驗Haiku（未加權樣本）'] = two("s2price__haiku", "s2main__haiku", range(1, 10))
res['分析3_Haiku記憶開對關（未加權樣本）'] = two("s2main__haiku", "s2nomem__haiku", (6, 3))
out = dict(kappa_summary=summary, kappa=kap, results=res)
json.dump(out, open(f'{D}/coding2_results.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False, indent=1))
