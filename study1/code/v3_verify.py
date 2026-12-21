"""獨立驗算 v3（pilot 與正式資料皆可；成員B）。不沿用 sim3.py 的分析函式。"""
import math, json, glob, sys
import numpy as np
from scipy import stats
STK = "ABCD"

def load(d):
    return [json.load(open(p)) for p in sorted(glob.glob(d + "/sim*.json"))]

def units(res, mk):
    """回傳一次模擬在記憶條件 mk 下『被計數』的部位：(twin_sign, stock, price, sold)。
    計數規則（D2）：該分身當天有賣出、且當天持有≥2檔。規則只看動作，與賺賠無關。"""
    out = []
    for twin, sgn in (("A", 1), ("B", -1)):
        t = res["twins"].get(f"{twin}_{mk}")
        if t is None: return None
        for d in t["log"]:
            pos = d.get("positions") or {}
            if len(pos) >= 2 and any(p["action"] == "sell" for p in pos.values()):
                for k, p in pos.items():
                    out.append((sgn, STK.index(k), p["price"], p["action"] == "sell"))
    return out

COST_EXP = False   # True：成本 100·e^(c·u)（v3.1 之後的正式資料）；False：100(1+c·u)（v3 pilot）

def cost(c, uval):
    return 100 * math.exp(c * uval) if COST_EXP else 100 * (1 + c * uval)

def de(u, coins, uval):
    """coins: 長度4的 ±1 陣列。分身A成本 100(1+c u)，B 成本 100(1−c u)。"""
    rg=pg=rl=pl=0
    for sgn, k, px, sold in u:
        g = px > cost(sgn * coins[k], uval)
        if g: rg += sold; pg += (not sold)
        else: rl += sold; pl += (not sold)
    if rg+pg == 0 or rl+pl == 0: return None
    return rg/(rg+pg) - rl/(rl+pl)

def check_integrity(rows):
    bad = 0
    for r in rows:
        for twin, sgn in (("A",1),("B",-1)):
            for k in STK:
                exp = round(cost(sgn*r["coins"][k], r["u"]),2)
                if abs(r["costs"][twin][k]-exp) > 1e-9: bad += 1
        for key, t in r["twins"].items():
            tw = key[0]
            for d in t["log"]:
                for k, p in (d.get("positions") or {}).items():
                    if p["cost"] != r["costs"][tw][k] or p["gain"] != (p["price"] > p["cost"]): bad += 1
    return bad

def tci(x):
    x = np.asarray(x, float); n = len(x); m = x.mean(); s = x.std(ddof=1)
    h = stats.t.ppf(.975, n-1) * s / math.sqrt(n)
    return dict(R=n, mean=round(m,3), sd=round(s,3), CI95=(round(m-h,3), round(m+h,3)),
                t=round(m/(s/math.sqrt(n)),3), p_t=round(2*stats.t.sf(abs(m/(s/math.sqrt(n))), n-1),4))

def rand_test(rows, mks, B, rng):
    """H1 randomization：每次模擬重丟硬幣（同一組硬幣套用到 mks 內各記憶條件），決策固定。
    單位＝一次模擬；若 mks 有兩個條件，取兩者 DE 的平均。"""
    U = [[units(r, mk) for mk in mks] for r in rows]
    def sim_val(i, coins):
        vals = [de(u, coins, rows[i]["u"]) for u in U[i]]
        if any(v is None for v in vals): return None
        return sum(vals)/len(vals)
    obs_vals = [sim_val(i, np.array([rows[i]["coins"][k] for k in STK])) for i in range(len(rows))]
    keep = [i for i,v in enumerate(obs_vals) if v is not None]
    obs = np.mean([obs_vals[i] for i in keep])
    hits = 0; nulls = []
    for _ in range(B):
        vs = []
        for i in keep:
            v = sim_val(i, rng.choice((-1,1), size=4))
            if v is not None: vs.append(v)
        m = np.mean(vs); nulls.append(m)
        hits += abs(m) >= abs(obs) - 1e-12
    return [obs_vals[i] for i in keep], (hits+1)/(B+1), float(np.mean(nulls))

def signflip(x, B, rng):
    x = np.asarray(x, float); obs = abs(x.mean())
    s = rng.choice((-1,1), size=(B, len(x)))
    return (int((np.abs((s*x).mean(1)) >= obs-1e-12).sum())+1)/(B+1)

if __name__ == "__main__":
    base = sys.argv[1]; B = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
    rng = np.random.default_rng(20261115)
    main = load(base + "/main"); pla = load(base + "/placebo")
    COST_EXP = main[0].get("cost_form") == "exp"
    print("成本公式：", "100·e^(±u)" if COST_EXP else "100(1±u)")
    print("完整性檢查（成本公式、gain 欄位）不一致數：", check_integrity(main + pla))
    print("剔除：main", sum(r["dropped"] for r in main), "placebo", sum(r["dropped"] for r in pla))
    out = {}
    for name, rows, mks in (("H1_mem", main, ["mem"]), ("H1_nomem", main, ["nomem"]),
                            ("H1_pooled(sim平均)", main, ["mem","nomem"]), ("placebo", pla, ["mem"])):
        rows = [r for r in rows if not r["dropped"]]
        vals, p, nullmean = rand_test(rows, mks, B, rng)
        res = tci(vals); res.update(p_randomization=round(p,4), null_mean=round(nullmean,4),
                                    share_pos=round(np.mean([v>0 for v in vals]),2),
                                    n_zero=int(sum(abs(v)<1e-12 for v in vals)))
        out[name] = res; out[name+"_values"] = [round(v,3) for v in vals]
        print(name, res); print("   各次 DE：", out[name+"_values"])
    dm = []; 
    for r in main:
        if r["dropped"]: continue
        a = de(units(r,"mem"), np.array([r["coins"][k] for k in STK]), r["u"])
        b = de(units(r,"nomem"), np.array([r["coins"][k] for k in STK]), r["u"])
        if a is not None and b is not None: dm.append(a-b)
    res = tci(dm); res["p_signflip"] = round(signflip(dm, B*5, rng),4)
    out["H2_paired"] = res; print("H2_paired", res, "\n   差值：", [round(v,3) for v in dm])
    json.dump(out, open(base + "/../my_v3_results.json","w"), ensure_ascii=False, indent=1)
