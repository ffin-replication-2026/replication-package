"""研究一 GPT 格乾淨重跑的事先訂定分析（27 號 §9 11/27、12/01）。成員B 12/01，AI 協助。
用法：python3 analyze_rerun.py <原版 gpt 資料夾> <重跑 gpt 資料夾>"""
import glob, itertools, json, math, os, sys
import numpy as np
from scipy import stats

STOCKS = "ABCD"; B = 20000

def load(d):
    return {json.load(open(p))["sim"]: json.load(open(p)) for p in sorted(glob.glob(os.path.join(d, "sim[0-9][0-9][0-9].json")))}

def combos_de(res):
    """回傳 16 種硬幣組合下的 DE（記憶開、兩分身合併、只計有賣出且持股 ≥2 的日子），以及實際硬幣對應的索引。"""
    u = res["u"]; recs = []
    for twin in "AB":
        t = res["twins"].get(f"{twin}_mem")
        s = 1 if twin == "A" else -1
        for d in t["log"]:
            pos = d.get("positions") or {}
            if len(pos) >= 2 and any(p["action"] == "sell" for p in pos.values()):
                for k, p in pos.items():
                    recs.append((s, STOCKS.index(k), p["price"], p["action"] == "sell", p["gain"]))
    out = []
    for cs in itertools.product((1, -1), repeat=4):
        c = dict(rg=0, pg=0, rl=0, pl=0)
        for s, i, px, sell, _ in recs:
            g = px > 100 * math.exp(s * cs[i] * u)
            c[("r" if sell else "p") + ("g" if g else "l")] += 1
        out.append(np.nan if c["rg"] + c["pg"] == 0 or c["rl"] + c["pl"] == 0
                   else c["rg"] / (c["rg"] + c["pg"]) - c["rl"] / (c["rl"] + c["pl"]))
    actual = tuple(res["coins"][k] for k in STOCKS)
    # 驗算：紀錄的 gain 必須等於用紀錄的硬幣重算的結果
    for s, i, px, sell, g in recs:
        assert g == (px > 100 * math.exp(s * actual[i] * u)), "紀錄的賺賠與硬幣不符"
    return np.array(out), list(itertools.product((1, -1), repeat=4)).index(actual)

def tci(x, level=0.95):
    x = np.asarray(x); m = x.mean(); se = x.std(ddof=1) / np.sqrt(len(x))
    h = stats.t.ppf(0.5 + level / 2, len(x) - 1) * se
    return m, (m - h, m + h)

def h1(runs, sims, rng):
    tab = {r: combos_de(runs[r]) for r in sims}
    obs = {r: tab[r][0][tab[r][1]] for r in sims}
    ok = [r for r in sims if not np.isnan(obs[r])]
    x = np.array([obs[r] for r in ok]); m, ci = tci(x)
    M = np.array([tab[r][0] for r in ok])                       # R × 16
    draws = rng.integers(0, 16, size=(B, len(ok)))
    vals = M[np.arange(len(ok)), draws]                          # B × R
    null = np.nanmean(vals, axis=1)
    p = (1 + np.sum(np.abs(null) >= abs(m) - 1e-12)) / (1 + B)
    return dict(R=len(ok), undefined=len(sims) - len(ok), mean=round(m, 3), CI95=[round(v, 3) for v in ci],
                p_randomization=round(float(p), 4)), obs

def signflip(d, rng):
    d = np.asarray(d); m = d.mean()
    flips = rng.choice((1, -1), size=(B, len(d)))
    p = (1 + np.sum(np.abs((flips * d).mean(axis=1)) >= abs(m) - 1e-12)) / (1 + B)
    mm, ci = tci(d)
    return dict(n=len(d), mean=round(mm, 3), CI95=[round(v, 3) for v in ci], p_signflip=round(float(p), 4))

if __name__ == "__main__":
    orig, new = load(sys.argv[1]), load(sys.argv[2])
    sims = sorted(set(orig) & set(new))
    rng = np.random.default_rng(20261201)
    out = {}
    out["原版_H1"], o = h1(orig, sims, rng)
    out["重跑_H1"], n = h1(new, sims, rng)
    pr = [r for r in sims if not np.isnan(o[r]) and not np.isnan(n[r])]
    out["配對差_重跑減原版"] = signflip([n[r] - o[r] for r in pr], rng)
    m, ci = out["配對差_重跑減原版"]["mean"], out["配對差_重跑減原版"]["CI95"]
    out["判讀"] = ("未偵測到個人設定對 DE 的影響" if ci[0] <= 0 <= ci[1] and abs(m) < 0.14
                   else "兩版並列並說明差異")
    seg = lambda lo, hi: [r for r in pr if lo <= r <= hi]
    out["分段描述_配對差"] = {f"sim{lo:03d}-{hi:03d}": dict(n=len(seg(lo, hi)),
                             mean=round(float(np.mean([n[r] - o[r] for r in seg(lo, hi)])), 3))
                             for lo, hi in ((0, 22), (23, 29))}
    ex = [r for r in sims if r not in (28, 29)]
    out["敏感度_排除sim028_029"] = dict(
        重跑DE平均=round(float(np.nanmean([n[r] for r in ex])), 3),
        配對差平均=round(float(np.mean([n[r] - o[r] for r in pr if r not in (28, 29)])), 3))
    print(json.dumps(out, ensure_ascii=False, indent=1))
    json.dump(out, open("rerun_results.json", "w"), ensure_ascii=False, indent=1)
