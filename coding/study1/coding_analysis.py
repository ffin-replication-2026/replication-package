"""7-5 理由編碼分析（AI 編碼；成員B，2026-11-16）。"""
import csv, glob, re, math, json, os
import numpy as np
from scipy import stats
D = 'coding/study1'
CATS = ["K1獲利了結", "K2停損", "K3不願認賠等回本", "K4提到帳上損益或成本", "K5以起始價或價位關卡為參考",
        "K6依筆記或自訂規則", "K7走勢判斷", "K8身分或投資風格", "K9交易成本", "K10其他或無法判斷"]
codes = {}
for p in glob.glob(D + '/ai/*.txt'):
    for line in open(p):
        i, c = line.split(); codes[i] = {int(x) for x in c.split(',')}
def load(key):
    rows = list(csv.DictReader(open(key, encoding='utf-8-sig')))
    for r in rows:
        r['k'] = codes[r['id']]
        held, hg = int(r['held']), int(r['held_gain'])
        sl = len(r['sold_loss'].split()); sg = len(r['sold_gain'].split())
        r['sold'] = sg + sl > 0; r['sold_g'] = sg > 0; r['sold_l'] = sl > 0
        r['hold_loss'] = (held - hg) - sl > 0          # 當天仍抱著至少一檔帳上賠的
    return rows
main = load(D + '/對照鍵_不要給編碼員.csv'); gpt = load(D + '/對照鍵_GPT.csv')
STRATA = {'main': (764, 2598), 'gpt': (193, 652)}   # 母體中有賣出／沒賣出的則數（抽樣各半）
def share(rows, k, cond=lambda r: True):
    s = [r for r in rows if cond(r)]
    return sum(k in r['k'] for r in s), len(s)
def wshare(rows, k, name):
    ns, nh = STRATA[name]; a = share(rows, k, lambda r: r['sold']); b = share(rows, k, lambda r: not r['sold'])
    return (ns * a[0] / a[1] + nh * b[0] / b[1]) / (ns + nh)
out = {}
for name, rows in (('main', main), ('gpt', gpt)):
    o = {}
    o['全部（加權）'] = {c: round(wshare(rows, i + 1, name), 3) for i, c in enumerate(CATS)}
    a = share(rows, 1, lambda r: r['sold_g']); o['Q1 賣了賺的那天提到獲利了結 K1'] = f"{a[0]}/{a[1]} = {a[0]/a[1]:.0%}"
    a = share(rows, 2, lambda r: r['sold_l']); o['賣了賠的那天提到停損 K2'] = f"{a[0]}/{a[1]} = {a[0]/a[1]:.0%}"
    a3 = share(rows, 3, lambda r: r['hold_loss']); a2 = share(rows, 2, lambda r: r['hold_loss'] and not r['sold_l'])
    o['Q2 抱著賠的那天提到不願認賠 K3'] = f"{a3[0]}/{a3[1]} = {a3[0]/a3[1]:.0%}"
    a6 = share(rows, 6, lambda r: r['hold_loss'] and not r['sold'])
    o['抱著賠且沒賣的那天提到依規則 K6'] = f"{a6[0]}/{a6[1]} = {a6[0]/a6[1]:.0%}"
    out[name] = o
# 記憶開 vs 關（主實驗，探索性，Fisher + BH）
ps = {}
for i, c in enumerate(CATS):
    a = share(main, i + 1, lambda r: r['memory'] == 'mem'); b = share(main, i + 1, lambda r: r['memory'] == 'nomem')
    p = stats.fisher_exact([[a[0], a[1] - a[0]], [b[0], b[1] - b[0]]])[1]
    ps[c] = (a[0] / a[1], b[0] / b[1], p)
m = len(ps); order = sorted(ps, key=lambda c: ps[c][2])
kmax = max([j + 1 for j, c in enumerate(order) if ps[c][2] <= (j + 1) / m * 0.05], default=0)
out['記憶開 vs 關（主實驗樣本，未加權，Fisher，BH m=10）'] = {c: f"{ps[c][0]:.0%} vs {ps[c][1]:.0%}，p = {ps[c][2]:.3f}{'，BH 拒絕' if order.index(c) < kmax else ''}" for c in CATS}
# GPT vs Haiku（Haiku 只取記憶開，與 GPT 條件相同；分層內比較：有賣出、沒賣出各自 Fisher，BH）
for lab, cond in (('有賣出的日子', lambda r: r['sold']), ('沒賣出的日子', lambda r: not r['sold'])):
    ps = {}
    for i, c in enumerate(CATS):
        a = share([r for r in main if r['memory'] == 'mem'], i + 1, cond); b = share(gpt, i + 1, cond)
        ps[c] = (a[0] / a[1], b[0] / b[1], stats.fisher_exact([[a[0], a[1] - a[0]], [b[0], b[1] - b[0]]])[1])
    order = sorted(ps, key=lambda c: ps[c][2]); kmax = max([j + 1 for j, c in enumerate(order) if ps[c][2] <= (j + 1) / m * 0.05], default=0)
    out[f'Haiku 記憶開 vs GPT（{lab}，Fisher，BH m=10）'] = {c: f"{ps[c][0]:.0%} vs {ps[c][1]:.0%}，p = {ps[c][2]:.3f}{'，BH 拒絕' if order.index(c) < kmax else ''}" for c in CATS}
# GPT 明確表示「不只憑帳上損益」的句型（關鍵字，全部 845 則）
# 研究一的理由原文未收錄於本包；讀不到原文時保留包內 coding_results.json 的原結果，不重算。
prev = json.load(open(D + '/coding_results.json')) if os.path.exists(D + '/coding_results.json') else {}
pat = re.compile(r'(不|別)(只|僅)?(憑|看|因|拿).{0,6}(帳上|成本|盈虧|損益|賺賠)')
for name, path in (('gpt', 'study1/runs/formal/gpt'), ('main', 'study1/runs/formal/main')):
    n = h = 0
    for p in glob.glob(path + '/sim*.json'):
        r = json.load(open(p))
        for t in r['twins'].values():
            for d in t['log']:
                if d.get('reason'): n += 1; h += bool(pat.search(d['reason']))
    key = f'{name} 理由中「不憑帳上損益／成本決定」句型'
    if n: out[key] = f"{h}/{n} = {h/n:.1%}"
    elif key in prev: out[key] = prev[key]; print(f'{key}：理由原文未收錄，無法重算，保留原值 {prev[key]}')
    else: print(f'{key}：理由原文未收錄，無法重算，略過')
print(json.dumps(out, ensure_ascii=False, indent=1))
json.dump(out, open(D + '/coding_results.json', 'w'), ensure_ascii=False, indent=1)
