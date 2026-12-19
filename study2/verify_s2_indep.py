"""研究二獨立驗算（成員B 12/04，AI 協助）：不 import 鎖定的 study2_analysis.py，從原始紀錄重算。
用法：python3 verify_s2_indep.py <s2formal 資料夾> <研究一 main> <研究一 gpt 原版> <研究一 gpt 乾淨版>"""
import glob, itertools, json, math, os, sys
import numpy as np
from scipy import stats
S = "ABCD"; B = 20000; rng = np.random.default_rng(1204)
COMBOS = list(itertools.product((1, -1), repeat=4))

def load(d):
    out = {}
    for p in sorted(glob.glob(os.path.join(d, "sim[0-9][0-9][0-9].json"))):
        r = json.load(open(p))
        if not r.get("dropped"): out[r["sim"]] = r
    return out

def table(res, twins=None):
    """16 種硬幣組合下的 DE；兩分身合併，只計「有賣出且持股 ≥ 2」的日子。"""
    keys = twins or list(res["twins"])
    recs = []
    for k in keys:
        s = 1 if k.startswith("A") else -1
        for d in res["twins"][k]["log"]:
            pos = d.get("positions") or {}
            if len(pos) >= 2 and any(p["action"] == "sell" for p in pos.values()):
                for st, p in pos.items():
                    recs.append((s, S.index(st), p["price"], p["action"] == "sell", p["gain"]))
    u = res["u"]; out = []
    for cs in COMBOS:
        c = [0, 0, 0, 0]   # rg pg rl pl
        for s, i, px, sell, _ in recs:
            g = px > 100 * math.exp(s * cs[i] * u)
            c[(0 if sell else 1) + (0 if g else 2)] += 1
        out.append(np.nan if c[0] + c[1] == 0 or c[2] + c[3] == 0 else c[0] / (c[0] + c[1]) - c[2] / (c[2] + c[3]))
    act = tuple(res["coins"][k] for k in S)
    for s, i, px, sell, g in recs:
        assert g == (px > 100 * math.exp(s * act[i] * u))
    return np.array(out), COMBOS.index(act)

def de_map(runs, twins=None):
    t = {r: table(runs[r], twins) for r in runs}
    return {r: v[0][v[1]] for r, v in t.items() if not np.isnan(v[0][v[1]])}, t

def tci(x, lv=0.95):
    x = np.asarray(x, float); m = x.mean(); se = x.std(ddof=1) / np.sqrt(len(x))
    h = stats.t.ppf(0.5 + lv / 2, len(x) - 1) * se
    return m, se, (m - h, m + h)

def h1(dm, tab):
    ok = sorted(dm); M = np.array([tab[r][0] for r in ok]); obs = np.mean([dm[r] for r in ok])
    vals = M[np.arange(len(ok)), rng.integers(0, 16, (B, len(ok)))]
    p = (1 + np.sum(np.abs(np.nanmean(vals, 1)) >= abs(obs) - 1e-12)) / (1 + B)
    m, se, ci = tci([dm[r] for r in ok]); n = len(ok)
    p_tost = max(stats.t.sf((m + 0.14) / se, n - 1), stats.t.sf((0.14 - m) / se, n - 1))
    return dict(R=n, mean=round(m, 4), CI95=[round(v, 4) for v in ci], p=round(float(p), 5), p_TOST=round(float(p_tost), 5))

def signflip(d):
    d = np.asarray(d, float); obs = d.mean()
    f = rng.choice((1, -1), (B, len(d)))
    p = (1 + np.sum(np.abs((f * d).mean(1)) >= abs(obs) - 1e-12)) / (1 + B)
    m, se, ci = tci(d)
    return dict(n=len(d), mean=round(m, 4), CI95=[round(v, 4) for v in ci], p=round(float(p), 5))

def holm(ps):
    k = sorted(ps, key=ps.get); m = len(k); out = {}; run = 0
    for i, key in enumerate(k):
        run = max(run, min(1, (m - i) * ps[key])); out[key] = round(run, 5)
    return out

if __name__ == "__main__":
    base, s1main, s1gpt, s1clean = sys.argv[1:5]
    api = ["haiku", "sonnet", "opus", "gpt_luna", "gpt_sol", "gpt_astra"]
    res = {}; DM = {}
    for m in api + ["qwen3b", "qwen3_8b"]:
        runs = load(os.path.join(base, f"s2main__{m}")); dm, tab = de_map(runs); DM[m] = dm
        res[m] = h1(dm, tab)
    hp = holm({m: res[m]["p"] for m in api})
    for m in api:
        r = res[m]; r["Holm"] = hp[m]
        r["class"] = ("散戶型" if hp[m] < .05 and r["mean"] > 0 else "反向型" if hp[m] < .05 else
                      "無處分效果型" if r["p_TOST"] < .05 else "未定")
    # RQ2：同 r 內交換模型標籤；統計量＝各模型平均的變異（complete case）
    comp = sorted(set.intersection(*[set(DM[m]) for m in api]))
    X = np.array([[DM[m][r] for m in api] for r in comp])
    stat = lambda Y: np.var(Y.mean(0))
    obs = stat(X); perm = np.empty(B)
    for b in range(B):
        perm[b] = stat(np.array([row[rng.permutation(len(api))] for row in X]))
    res["RQ2"] = dict(n_complete=len(comp), model_means={m: round(float(v), 4) for m, v in zip(api, X.mean(0))},
                      p_perm=round(float((1 + np.sum(perm >= obs - 1e-12)) / (1 + B)), 5))
    # RQ3：同家族 低階 − 高階，同 r 配對；兩家族平均後 sign-flip
    fam = {"claude": ("haiku", "opus"), "openai": ("gpt_luna", "gpt_astra")}
    for f, (lo, hi) in fam.items():
        rr = sorted(set(DM[lo]) & set(DM[hi])); res[f"RQ3_{f}"] = signflip([DM[lo][r] - DM[hi][r] for r in rr])
    rr = sorted(set.intersection(*[set(DM[x]) for p in fam.values() for x in p]))
    res["RQ3_pooled"] = signflip([np.mean([DM[lo][r] - DM[hi][r] for lo, hi in fam.values()]) for r in rr])
    # H2 重做：Haiku 記憶開 − 記憶關
    nom, _ = de_map(load(os.path.join(base, "s2nomem__haiku")))
    rr = sorted(set(nom) & set(DM["haiku"])); d = [DM["haiku"][r] - nom[r] for r in rr]
    sf = signflip(d); m, se, ci90 = tci(d, 0.90); n = len(d)
    sf["CI90"] = [round(v, 4) for v in ci90]
    sf["p_TOST"] = round(float(max(stats.t.sf((m + .14) / se, n - 1), stats.t.sf((.14 - m) / se, n - 1))), 5)
    sf["nomem_mean"] = round(float(np.mean(list(nom.values()))), 4); res["H2_redo"] = sf
    # s2price
    pr_runs = load(os.path.join(base, "s2price__haiku")); prm, prt = de_map(pr_runs)
    res["s2price_H1"] = h1(prm, prt)
    rr = sorted(set(prm) & set(DM["haiku"])); res["display_effect"] = signflip([prm[r] - DM["haiku"][r] for r in rr])
    # RQ5／股價來源：Welch
    s1 = load(s1main); s1m, _ = de_map(s1, ["A_mem", "B_mem"])
    w = lambda a, b: dict(a_mean=round(float(np.mean(a)), 4), b_mean=round(float(np.mean(b)), 4),
                          diff=round(float(np.mean(b) - np.mean(a)), 4),
                          p_welch=round(float(stats.ttest_ind(b, a, equal_var=False).pvalue), 5))
    res["RQ5_haiku"] = w(list(s1m.values()), list(DM["haiku"].values()))
    res["price_source"] = w(list(s1m.values()), list(prm.values()))
    for tag, d1 in (("orig", s1gpt), ("clean", s1clean)):
        g, _ = de_map(load(d1)); res[f"RQ5_gpt_sol_{tag}"] = w(list(g.values()), list(DM["gpt_sol"].values()))
    print(json.dumps(res, ensure_ascii=False, indent=1))
    json.dump(res, open("verify_indep.json", "w"), ensure_ascii=False, indent=1)
