"""附加分析（成員B，2026-11-15）：方法文件 v0.3 步驟四 4-3、步驟六、步驟七。
不沿用 sim3.py 的分析函式；計數規則同 v3_verify.py（D2：有賣出且持股 ≥2 檔的日子）。

用法：python3 extra_analysis.py <runs/formal 資料夾> [B]
  - 有 main（必要）就做：4-3 合計 PGR/PLR、7-4 Odean 標準誤對照、S1 客群。
  - 有 u10 → S2；有 wording → S3；有 gpt → 7-3；有 abl1／ablall → 消融（P6）。
  - 缺的格自動跳過。S1–S3 都有時做 Holm（m = 3）；消融做 BH（m = 2）。
結果另存 <資料夾>/extra_results.json。
"""
import glob, json, math, os, sys
import numpy as np
from scipy import stats

STK = "ABCD"


def load(d):
    return [r for r in (json.load(open(p)) for p in sorted(glob.glob(os.path.join(d, "sim*.json")))
                        if "_drop" not in os.path.basename(p)) if not r["dropped"]]


def cost(r, c):
    u = r["u"]
    return 100 * math.exp(c * u) if r.get("cost_form") == "exp" else 100 * (1 + c * u)


def counts(r, mk, coins=None):
    """一次模擬、一個記憶條件的四格計數（兩分身合併）。coins 給了就用重抽的硬幣重判賺賠。"""
    c = dict(rg=0, pg=0, rl=0, pl=0)
    for tw, sg in (("A", 1), ("B", -1)):
        t = r["twins"].get(f"{tw}_{mk}")
        if t is None:
            return None
        for d in t["log"]:
            pos = d.get("positions") or {}
            if len(pos) < 2 or not any(p["action"] == "sell" for p in pos.values()):
                continue
            for k, p in pos.items():
                g = p["gain"] if coins is None else p["price"] > cost(r, sg * coins[k])
                c[("r" if p["action"] == "sell" else "p") + ("g" if g else "l")] += 1
    return c


def de(c):
    if c is None or c["rg"] + c["pg"] == 0 or c["rl"] + c["pl"] == 0:
        return None
    return c["rg"] / (c["rg"] + c["pg"]) - c["rl"] / (c["rl"] + c["pl"])


def tci(x, level=0.95):
    x = np.asarray(x, float); n = len(x); m = x.mean(); s = x.std(ddof=1)
    h = stats.t.ppf(0.5 + level / 2, n - 1) * s / math.sqrt(n)
    return dict(R=n, mean=round(m, 3), sd=round(s, 3), CI=(round(m - h, 3), round(m + h, 3)))


def rand_h1(rows, mk, B, rng):
    """H1 型隨機化檢定：決策固定、重丟硬幣。回傳觀察值、p、各次 DE。"""
    obs = [(r, de(counts(r, mk))) for r in rows]
    obs = [(r, v) for r, v in obs if v is not None]
    T = np.mean([v for _, v in obs]); hit = 0
    for _ in range(B):
        vals = []
        for r, _ in obs:
            v = de(counts(r, mk, {k: int(rng.choice((1, -1))) for k in STK}))
            if v is not None:
                vals.append(v)
        hit += abs(np.mean(vals)) >= abs(T) - 1e-12
    return [v for _, v in obs], (hit + 1) / (B + 1)


def pooled_de(r):
    a, b = de(counts(r, "mem")), de(counts(r, "nomem"))
    return None if a is None or b is None else (a + b) / 2


def perm_F(groups, B, rng):
    """單因子 F，p 值以重排組別標籤計算（步驟六）。"""
    allv = np.concatenate(groups); lab = np.concatenate([[i] * len(g) for i, g in enumerate(groups)])
    K, N = len(groups), len(allv)

    def F(v, l):
        gm = v.mean(); ss_b = ss_w = 0.0
        for i in range(K):
            x = v[l == i]; ss_b += len(x) * (x.mean() - gm) ** 2; ss_w += ((x - x.mean()) ** 2).sum()
        return (ss_b / (K - 1)) / (ss_w / (N - K))
    f0 = F(allv, lab); hit = sum(F(allv, rng.permutation(lab)) >= f0 - 1e-12 for _ in range(B))
    return f0, (hit + 1) / (B + 1)


def signflip(x, B, rng):
    x = np.asarray(x, float); s = rng.choice((-1, 1), size=(B, len(x)))
    return (int((np.abs((s * x).mean(1)) >= abs(x.mean()) - 1e-12).sum()) + 1) / (B + 1)


def holm(ps):
    order = sorted(ps, key=ps.get); m = len(ps); out = {}; stop = False
    for i, k in enumerate(order):
        thr = 0.05 / (m - i)
        stop = stop or ps[k] > thr
        out[k] = dict(p=round(ps[k], 4), threshold=round(thr, 4), reject=not stop)
    return out


def bh(ps):
    order = sorted(ps, key=ps.get); m = len(ps)
    kmax = max([i + 1 for i, k in enumerate(order) if ps[k] <= (i + 1) / m * 0.05], default=0)
    return {k: dict(p=round(ps[k], 4), threshold=round((i + 1) / m * 0.05, 4), reject=i < kmax)
            for i, k in enumerate(order)}


def main():
    base = sys.argv[1]; B = int(sys.argv[2]) if len(sys.argv) > 2 else 10000
    rng = np.random.default_rng(20261115); out = {}
    cells = {c: load(os.path.join(base, c)) for c in ("main", "placebo", "u10", "wording", "gpt", "abl1", "ablall")
             if os.path.isdir(os.path.join(base, c))}
    main_rows = cells["main"]
    print("找到的格：", {c: len(v) for c, v in cells.items()})

    # 4-3 合計版（與 Odean 原文對照，不做檢定）＋ 7-4 Odean 標準誤 vs 以模擬為單位的標準誤
    for mk in ("mem", "nomem"):
        tot = dict(rg=0, pg=0, rl=0, pl=0)
        for r in main_rows:
            for k, v in counts(r, mk).items():
                tot[k] += v
        pgr = tot["rg"] / (tot["rg"] + tot["pg"]); plr = tot["rl"] / (tot["rl"] + tot["pl"])
        se_o = math.sqrt(pgr * (1 - pgr) / (tot["rg"] + tot["pg"]) + plr * (1 - plr) / (tot["rl"] + tot["pl"]))
        sims = [v for v in (de(counts(r, mk)) for r in main_rows) if v is not None]
        se_c = np.std(sims, ddof=1) / math.sqrt(len(sims))
        out[f"4-3_aggregate_{mk}"] = dict(**tot, PGR=round(pgr, 3), PLR=round(plr, 3), DE=round(pgr - plr, 3),
                                          SE_Odean=round(se_o, 4), SE_by_sim=round(se_c, 4),
                                          ratio=round(se_c / se_o, 2))
        print(f"[4-3／7-4 {mk}]", out[f"4-3_aggregate_{mk}"])

    # S1：各客群的 DE(r)（主實驗、記憶開關合併）是否相等
    by = {}
    for r in main_rows:
        v = pooled_de(r)
        if v is not None:
            by.setdefault(r["persona"], []).append(v)
    groups = [np.array(v) for v in by.values()]
    f0, pF = perm_F(groups, B, rng)
    out["S1"] = dict(F=round(f0, 3), p_perm=round(pF, 4),
                     groups={k: tci(v) for k, v in by.items()})
    print("[S1 客群]", out["S1"])
    ps = {"S1": pF}
    mem_main = {r["sim"]: de(counts(r, "mem")) for r in main_rows}
    mem_vals = [v for v in mem_main.values() if v is not None]

    # 附加格的 H1（描述用）
    for c in ("u10", "wording", "gpt", "abl1", "ablall", "placebo"):
        if c in cells:
            vals, p = rand_h1(cells[c], "mem", B, rng)
            out[f"H1_{c}"] = dict(**tci(vals), p_randomization=round(p, 4),
                                  share_pos=round(float(np.mean([v > 0 for v in vals])), 2))
            print(f"[{c} 的 H1]", out[f"H1_{c}"])

    # S2：u = 10% vs 主實驗記憶開，Welch t（預先登記）
    if "u10" in cells:
        x = [v for v in (de(counts(r, "mem")) for r in cells["u10"]) if v is not None]
        t = stats.ttest_ind(x, mem_vals, equal_var=False)
        out["S2"] = dict(diff=round(np.mean(x) - np.mean(mem_vals), 3), t=round(t.statistic, 3), p=round(t.pvalue, 4))
        ps["S2"] = t.pvalue; print("[S2 u10 − main]", out["S2"])

    # S3：措辭變體 vs 主實驗記憶開，F（兩組時 = 合併變異數 t²），p 以置換法
    if "wording" in cells:
        x = np.array([v for v in (de(counts(r, "mem")) for r in cells["wording"]) if v is not None])
        f0, pF = perm_F([x, np.array(mem_vals)], B, rng)
        out["S3"] = dict(diff=round(x.mean() - np.mean(mem_vals), 3), F=round(f0, 3), p_perm=round(pF, 4))
        ps["S3"] = pF; print("[S3 wording − main]", out["S3"])

    if len(ps) == 3:
        out["Holm_S1_S3"] = holm(ps); print("[Holm m=3]", out["Holm_S1_S3"])
    else:
        print(f"Holm 等 S1–S3 都有再做（目前 {list(ps)}）")

    # 7-3：第二個 LLM 與主實驗記憶開的方向、大小比較（描述 + Welch 差異）
    if "gpt" in cells:
        x = [v for v in (de(counts(r, "mem")) for r in cells["gpt"]) if v is not None]
        t = stats.ttest_ind(x, mem_vals, equal_var=False)
        out["7-3_gpt_vs_haiku"] = dict(diff=round(np.mean(x) - np.mean(mem_vals), 3), p_welch=round(t.pvalue, 4),
                                       same_direction=bool(np.sign(np.mean(x)) == np.sign(np.mean(mem_vals))))
        print("[7-3 GPT − Haiku]", out["7-3_gpt_vs_haiku"])

    # 消融（P6，探索性）：同一個 r 的硬幣 → 和主實驗記憶開（5 天）逐次配對，BH m = 2
    pa = {}
    for c in ("abl1", "ablall"):
        if c not in cells:
            continue
        d = []
        for r in cells[c]:
            a, b = de(counts(r, "mem")), mem_main.get(r["sim"])
            if a is not None and b is not None:
                assert r["coins"] == next(m for m in main_rows if m["sim"] == r["sim"])["coins"], f"{c} sim{r['sim']} 硬幣和 main 不同，不能配對"
                d.append(a - b)
        p = signflip(d, B, rng)
        out[f"ablation_{c}_minus_mem5"] = dict(**tci(d), p_signflip=round(p, 4)); pa[c] = p
        print(f"[消融 {c} − 記憶 5 天]", out[f"ablation_{c}_minus_mem5"])
    if pa:
        out["BH_ablation"] = bh(pa); print("[BH 消融]", out["BH_ablation"])

    json.dump(out, open(os.path.join(base, "extra_results.json"), "w"), ensure_ascii=False, indent=1, default=str)


if __name__ == "__main__":
    main()
