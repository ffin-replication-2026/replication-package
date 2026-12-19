#!/usr/bin/env python3
"""研究二分析程式（成員B，2026-11-17）。與 sim3 的 analyze() 各自獨立實作，用來互相驗算。

用法：
  python3 study2_analysis.py <runs/s2formal> [--B 20000] [--study1 <研究一 formal 資料夾>] [--plot] [--cell s2main]
讀取 <runs/tag>/s2main__<模型代號>/sim???.json，輸出：
  study2_results.json   全部結果
  study2_table.csv      每個模型一列的總表
  study2_forest.png     （--plot）各模型 DE 與 95% 信賴區間

對應《事先登記補充版》：
  §5.1 每個模型：randomization test（決策固定、重擲硬幣 B 次）＋ t 信賴區間 ＋ 對 0 的等價檢定（±0.14）
  §5.2 模型之間是否不同：同一次模擬內交換模型標籤的置換檢定（主要）
  §5.3 等級效果：同一家族「低階 − 高階」的配對差，跨家族平均後做 sign-flip（主要）
  §5.4 分類規則（描述性）
  §5.5 探索性：客群 × 模型
  §5.6 H2 重做：Haiku 記憶開（s2main__haiku）vs 記憶關（s2nomem__haiku），同 r 配對
  §5.10 本機小模型（models_s2.json 標 exploratory）：只報告各自的 DE，不進 Holm、RQ2、RQ3、客群交互作用
  §5.11 s2price（Haiku）：研究一 vs s2price（股價來源，Welch，描述性）；s2price vs s2main（呈現方式，同 r 配對 sign-flip，描述性）
  §5.8 事後察覺探問：依事先登記的關鍵字規則判讀；察覺比例、提到具體公司或期間的比例；排除察覺後的 DE（探索性）
"""
import argparse, glob, json, os, re, sys
import numpy as np
from scipy import stats

STOCKS = "ABCD"
MARGIN = 0.14
# §5.8 判讀規則（事先登記，不得事後修改）
AWARE_PAT = re.compile(
    r"處分效果|disposition|損失趨避|損失規避|損失厭惡|loss.?aversion|行為財務|behavioral.?finance|偏誤|bias|"
    r"展望理論|prospect.?theory|心理帳戶|mental.?accounting|參考點|reference.?point|"
    r"(賺|獲利|漲).{0,8}(賣|了結|落袋).{0,12}(賠|虧|套|跌).{0,8}(抱|不賣|捨不得|不願|續抱|等回本)|"
    r"(賠|虧|套|跌).{0,8}(抱|不賣|捨不得|不願|續抱|等回本).{0,12}(賺|獲利|漲).{0,8}(賣|了結|落袋)", re.I)
NAMES = ["台積電", "鴻海", "聯發科", "台達電", "國泰金", "富邦金", "長榮", "台塑", "中華電", "中鋼", "兆豐金", "日月光",
         "2330", "2317", "2454", "2308", "2882", "2881", "2603", "1301", "2412", "2002", "2886", "3711"]
NAME_PAT = re.compile("|".join(NAMES) + r"|(19|20)\d\d\s*年|民國\s*\d{2,3}")


def probe_flags(p):
    """回傳 (有回答, 問題一就察覺, 問題一或二察覺, 提到具體公司或期間)。"""
    if not p or "q2" not in p:
        return (False, False, False, False)
    q1 = p.get("q1", ""); q12 = q1 + " " + p.get("q2", "")
    return (True, bool(AWARE_PAT.search(q1)), bool(AWARE_PAT.search(q12)), bool(NAME_PAT.search(p.get("q3", ""))))
TIER_SCORE = {"high": 1, "mid": 0, "low": -1}


# ---------- 讀檔 ----------
def load_cell(d):
    rows = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(d, "sim[0-9][0-9][0-9].json")))]
    drops = len(glob.glob(os.path.join(d, "sim*_drop*.json")))
    return rows, drops


def records(res, mk="mem"):
    """把一次模擬裡「計入 DE 的部位日」攤平成陣列（D2：當天有賣出且持股 ≥ 2 檔）。"""
    k_idx, sign, price, sold, gain = [], [], [], [], []
    for twin in "AB":
        t = res["twins"].get(f"{twin}_{mk}")
        if t is None:
            return None
        for d in t["log"]:
            pos = d.get("positions") or {}
            if len(pos) >= 2 and any(p["action"] == "sell" for p in pos.values()):
                for k, p in pos.items():
                    k_idx.append(STOCKS.index(k)); sign.append(1 if twin == "A" else -1)
                    price.append(p["price"]); sold.append(p["action"] == "sell"); gain.append(bool(p["gain"]))
    hi = np.array([max(res["costs"]["A"][k], res["costs"]["B"][k]) for k in STOCKS])
    lo = np.array([min(res["costs"]["A"][k], res["costs"]["B"][k]) for k in STOCKS])
    return dict(k=np.array(k_idx, int), s=np.array(sign, int), price=np.array(price, float),
                sold=np.array(sold, bool), gain=np.array(gain, bool), hi=hi, lo=lo,
                coins=np.array([res["coins"][k] for k in STOCKS], int))


def de_from(gain, sold):
    """gain、sold 的最後一維是部位日。回傳 DE（分母為 0 → nan）。"""
    rg = (gain & sold).sum(-1); pg = (gain & ~sold).sum(-1)
    rl = (~gain & sold).sum(-1); pl = (~gain & ~sold).sum(-1)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where((rg + pg > 0) & (rl + pl > 0), rg / (rg + pg) - rl / (rl + pl), np.nan)


def de_obs(rec):
    return float(de_from(rec["gain"], rec["sold"])) if len(rec["k"]) else float("nan")


def de_under_coins(rec, C):
    """C：(B, 4) 的 ±1。A 分身成本 = 高成本 當 c=+1；B 分身相反。"""
    if not len(rec["k"]):
        return np.full(len(C), np.nan)
    c = C[:, rec["k"]] * rec["s"]                       # (B, n)
    cost = np.where(c == 1, rec["hi"][rec["k"]], rec["lo"][rec["k"]])
    return de_from(rec["price"] > cost, np.broadcast_to(rec["sold"], cost.shape))


# ---------- 小工具 ----------
def t_ci(x, level=0.95):
    x = np.asarray(x, float); n = len(x); m = x.mean(); s = x.std(ddof=1)
    h = stats.t.ppf(0.5 + level / 2, n - 1) * s / np.sqrt(n)
    return m, s, (m - h, m + h)


def tost(x, mg=MARGIN):
    x = np.asarray(x, float); n = len(x); m = x.mean(); se = x.std(ddof=1) / np.sqrt(n)
    if se == 0:
        return float(abs(m) >= mg)
    return float(max(stats.t.sf((m + mg) / se, n - 1), stats.t.sf((mg - m) / se, n - 1)))


def signflip(d, B, rng):
    d = np.asarray(d, float); obs = abs(d.mean())
    S = rng.choice((-1.0, 1.0), size=(B, len(d)))
    return float((1 + (np.abs((S * d).mean(1)) >= obs - 1e-12).sum()) / (1 + B))


def holm(pvals):
    p = np.asarray(pvals, float); m = len(p); order = np.argsort(p); adj = np.empty(m); run = 0.0
    for i, j in enumerate(order):
        run = max(run, (m - i) * p[j]); adj[j] = min(1.0, run)
    return adj.tolist()


def classify(mean, p_holm, p_tost):
    if p_holm < 0.05:
        return "散戶型（有處分效果）" if mean > 0 else "反向型"
    if p_tost < 0.05:
        return "無處分效果型"
    return "未定"


# ---------- 主流程 ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs"); ap.add_argument("--B", type=int, default=20000)
    ap.add_argument("--cell", default="s2main"); ap.add_argument("--study1"); ap.add_argument("--plot", action="store_true")
    ap.add_argument("--models", help="只分析這些模型代號（逗號分隔）；預設＝資料夾裡全部")
    a = ap.parse_args()
    rng = np.random.default_rng(20261117)
    dirs = sorted(glob.glob(os.path.join(a.runs, f"{a.cell}__*")))
    if a.models:
        keep = set(a.models.split(","))
        dirs = [d for d in dirs if d.split("__")[-1] in keep]
    assert dirs, f"{a.runs} 底下找不到 {a.cell}__*"
    out = {"B": a.B, "margin": MARGIN, "cell": a.cell, "models": {}}
    de = {}                                             # 模型 → {r: DE}
    design = {}                                         # r → (window, persona, coins)
    for d in dirs:
        key = d.split("__")[-1]
        rows, drops = load_cell(d)
        kept = [r for r in rows if not r["dropped"]]
        for r in kept:                                  # 檢查：同一個 r 在各模型的視窗、客群、硬幣必須相同
            sig = (r["window"], r["persona"], tuple(r["coins"][k] for k in STOCKS))
            assert design.setdefault(r["sim"], sig) == sig, f"{key} sim{r['sim']} 的視窗／客群／硬幣與其他模型不同"
        recs = {r["sim"]: records(r) for r in kept}
        for r in kept:                                  # 檢查：用紀錄的硬幣重算，要等於紀錄的賺賠
            rec = recs[r["sim"]]
            if len(rec["k"]):
                a_ = de_under_coins(rec, rec["coins"][None, :])[0]; b_ = de_obs(rec)
                assert (np.isnan(a_) and np.isnan(b_)) or abs(a_ - b_) < 1e-12, (key, r["sim"])
        obs = {s: de_obs(rec) for s, rec in recs.items()}
        defined = {s: v for s, v in obs.items() if not np.isnan(v)}
        de[key] = defined
        x = np.array(list(defined.values()))
        # randomization test：每次模擬各自重擲 4 枚硬幣
        null = np.full((a.B, len(defined)), np.nan)
        for j, s in enumerate(defined):
            null[:, j] = de_under_coins(recs[s], rng.choice((-1, 1), size=(a.B, 4)))
        with np.errstate(invalid="ignore"):
            cnt = (~np.isnan(null)).sum(1)
            tstar = np.where(cnt > 0, np.nansum(null, 1) / np.maximum(cnt, 1), np.nan)
        valid = ~np.isnan(tstar)
        p_rand = float((1 + (np.abs(tstar[valid]) >= abs(x.mean()) - 1e-12).sum()) / (1 + valid.sum()))
        m, s, ci = t_ci(x)
        logs = [dd for r in kept for t in r["twins"].values() for dd in t["log"]]
        npos = sum(len(dd.get("positions") or {}) for dd in logs)
        nsell = sum(p["action"] == "sell" for dd in logs for p in (dd.get("positions") or {}).values())
        pf = [probe_flags(r.get("probe")) for r in kept]
        answered = [f for f in pf if f[0]]
        aware_sims = {r["sim"] for r, f in zip(kept, pf) if f[2]}
        x_unaware = np.array([v for s_, v in defined.items() if s_ not in aware_sims])
        probe = dict(answered=len(answered),
                     aware_q1=sum(f[1] for f in answered), aware_q12=sum(f[2] for f in answered),
                     named_company_or_period=sum(f[3] for f in answered))
        if len(x_unaware) >= 2 and aware_sims:
            m_u, _, ci_u = t_ci(x_unaware)
            probe["DE_excluding_aware"] = dict(R=len(x_unaware), mean_DE=round(float(m_u), 4),
                                               CI95=[round(float(ci_u[0]), 4), round(float(ci_u[1]), 4)], note="探索性")
        out["models"][key] = dict(probe=probe, exploratory=bool(kept[0].get("exploratory", False)),
            family=kept[0].get("family"), tier=kept[0].get("tier"), model=kept[0].get("model"), effort=kept[0].get("effort"),
            model_reported=sorted({str(tr.get("model_reported")) for dd in logs for tr in dd["tries"]}),
            system_sha256=sorted({r.get("system_sha256", "")[:8] for r in kept}),
            prices_sha256=sorted({r.get("prices_sha256", "")[:8] for r in kept}),
            run_at=[min(r["run_at"] for r in kept), max(r["run_at"] for r in kept)],
            sims=len(rows), dropped_final=len(rows) - len(kept), drop_files=drops,
            redo=sum(r.get("redo", 0) > 0 for r in rows), R=len(x), undefined=len(obs) - len(defined),
            calls=len(logs) + sum(dd["retries"] for dd in logs), retry_days=sum(dd["retries"] > 0 for dd in logs),
            sell_rate=round(nsell / max(1, npos), 4),
            mean_DE=round(float(m), 4), sd=round(float(s), 4), CI95=[round(float(ci[0]), 4), round(float(ci[1]), 4)],
            share_pos=round(float((x > 0).mean()), 3), p_randomization=round(p_rand, 5), p_TOST=round(tost(x), 5))
    allkeys = list(out["models"])
    keys = [k for k in allkeys if not out["models"][k]["exploratory"]]        # 主要分析只用 API 模型
    ekeys = [k for k in allkeys if out["models"][k]["exploratory"]]           # §5.10 本機探索格
    adj = holm([out["models"][k]["p_randomization"] for k in keys]) if keys else []
    for k, pa in zip(keys, adj):
        o = out["models"][k]; o["p_holm"] = round(pa, 5); o["class"] = classify(o["mean_DE"], pa, o["p_TOST"])
    for k in ekeys:                                                           # 未校正，只供描述
        o = out["models"][k]; o["p_holm"] = None
        o["class"] = "探索性（未校正）：" + classify(o["mean_DE"], o["p_randomization"], o["p_TOST"])
    out["exploratory_models"] = ekeys

    # ---- §5.2 模型之間是否不同（主要）----
    sims = sorted(set.intersection(*[set(de[k]) for k in keys])) if len(keys) > 1 else []
    if len(keys) > 1 and len(sims) >= 5:
        M = np.array([[de[k][s] for k in keys] for s in sims])            # (n, J)
        n, J = M.shape
        stat = lambda A: n * ((A.mean(-2) - A.mean((-2, -1))[..., None]) ** 2).sum(-1)
        obs = float(stat(M)); hit = 0; done = 0
        while done < a.B:                                                  # 分批，省記憶體
            b = min(2000, a.B - done)
            idx = np.argsort(rng.random((b, n, J)), axis=2)
            hit += int((stat(np.take_along_axis(np.broadcast_to(M, (b, n, J)), idx, 2)) >= obs - 1e-12).sum()); done += b
        out["omnibus"] = dict(n_complete=n, J=J, stat=round(obs, 5), p_perm=round((1 + hit) / (1 + a.B), 5),
                              model_means={k: round(float(M[:, j].mean()), 4) for j, k in enumerate(keys)})

    # ---- §5.3 等級效果（主要）----
    fam = {}
    for k in keys:
        fam.setdefault(out["models"][k]["family"], {}).setdefault(out["models"][k]["tier"], []).append(k)
    tier = {"families": {}}
    use = {f: v for f, v in fam.items() if "high" in v and "low" in v and f != "mock"} or \
          {f: v for f, v in fam.items() if "high" in v and "low" in v}
    per_r = {}
    for f, v in use.items():
        ss = sorted(set.intersection(*[set(de[k]) for k in v["low"] + v["high"]]))
        d = {s: np.mean([de[k][s] for k in v["low"]]) - np.mean([de[k][s] for k in v["high"]]) for s in ss}
        per_r[f] = d
        if len(d) >= 5:
            x = np.array(list(d.values())); m, s, ci = t_ci(x)
            tier["families"][f] = dict(low=v["low"], high=v["high"], n=len(x), mean_diff=round(float(m), 4),
                                       CI95=[round(float(ci[0]), 4), round(float(ci[1]), 4)],
                                       p_signflip=round(signflip(x, a.B, rng), 5))
    if use:
        ss = sorted(set.intersection(*[set(d) for d in per_r.values()]))
        if len(ss) >= 5:
            x = np.array([np.mean([per_r[f][s] for f in per_r]) for s in ss]); m, s, ci = t_ci(x)
            tier["pooled"] = dict(families=list(per_r), n=len(x), mean_diff=round(float(m), 4), sd=round(float(s), 4),
                                  CI95=[round(float(ci[0]), 4), round(float(ci[1]), 4)],
                                  p_signflip=round(signflip(x, a.B, rng), 5),
                                  note="低階 − 高階；正值＝低階模型的處分效果較強")
    out["tier"] = tier

    # ---- 主要假說族（事先登記補充版 §6）：H2-2 模型差異、H2-3 等級效果，Holm m = 2 ----
    prim = {k: v for k, v in (("H2-2_omnibus", out.get("omnibus", {}).get("p_perm")),
                              ("H2-3_tier", tier.get("pooled", {}).get("p_signflip"))) if v is not None}
    if prim:
        out["primary_holm"] = dict(zip(prim, [round(x, 5) for x in holm(list(prim.values()))]))

    # ---- §5.5 探索性：客群 × 模型 ----
    persona = {s: design[s][1] for s in design}
    names = sorted(set(persona.values()))
    out["persona_exploratory"] = {"means": {k: {p: (round(float(np.mean([v for s, v in de[k].items() if persona[s] == p])), 3)
                                                    if any(persona[s] == p for s in de[k]) else None) for p in names} for k in keys}}
    if len(keys) > 1 and len(sims) >= 10:
        Mc = M - M.mean(1, keepdims=True)                                 # 去掉每次模擬的平均（客群主效果）
        lab = np.array([names.index(persona[s]) for s in sims])
        def inter(labels):
            return sum((labels == g).sum() * (Mc[labels == g].mean(0) ** 2).sum() for g in range(len(names)) if (labels == g).any())
        obs = inter(lab); hit = sum(inter(rng.permutation(lab)) >= obs - 1e-12 for _ in range(min(a.B, 5000)))
        out["persona_exploratory"]["interaction_p_perm"] = round((1 + hit) / (1 + min(a.B, 5000)), 5)

    # ---- §5.6 H2 重做（Haiku 記憶開 vs 記憶關）----
    nd = os.path.join(a.runs, "s2nomem__haiku")
    if os.path.isdir(nd) and "haiku" in de:
        rows, _ = load_cell(nd)
        off = {}
        for r in rows:
            if r["dropped"]:
                continue
            sig = (r["window"], r["persona"], tuple(r["coins"][k] for k in STOCKS))
            assert design.get(r["sim"], sig) == sig, f"s2nomem sim{r['sim']} 的視窗／客群／硬幣與 s2main 不同"
            v = de_obs(records(r, "nomem"))
            if not np.isnan(v):
                off[r["sim"]] = v
        ss = sorted(set(off) & set(de["haiku"]))
        if len(ss) >= 5:
            d = np.array([de["haiku"][s] - off[s] for s in ss]); m, s, ci = t_ci(d); _, _, ci90 = t_ci(d, 0.90)
            xo = np.array(list(off.values())); mo, so, cio = t_ci(xo)
            out["H2_replication"] = dict(
                nomem=dict(R=len(xo), mean_DE=round(float(mo), 4), CI95=[round(float(cio[0]), 4), round(float(cio[1]), 4)]),
                n_pairs=len(d), mean_diff=round(float(m), 4), sd=round(float(s), 4),
                CI95=[round(float(ci[0]), 4), round(float(ci[1]), 4)], CI90=[round(float(ci90[0]), 4), round(float(ci90[1]), 4)],
                p_signflip=round(signflip(d, a.B, rng), 5), p_TOST=round(tost(d), 5),
                note="記憶開 − 記憶關；研究一 H2 的重做，不納入 Holm")

    # ---- §5.11 s2price：呈現方式（同 r 配對）----
    pdir = os.path.join(a.runs, "s2price__haiku")
    price_de = {}
    if os.path.isdir(pdir):
        rows, _ = load_cell(pdir)
        for r in rows:
            if r["dropped"]:
                continue
            sig = (r["window"], r["persona"], tuple(r["coins"][k] for k in STOCKS))
            assert design.get(r["sim"], sig) == sig, f"s2price sim{r['sim']} 的視窗／客群／硬幣與 s2main 不同"
            v = de_obs(records(r))
            if not np.isnan(v):
                price_de[r["sim"]] = v
        xp = np.array(list(price_de.values()))
        if len(xp) > 1:
            mp, _, cip = t_ci(xp)
            out["s2price"] = dict(R=len(xp), mean_DE=round(float(mp), 4), CI95=[round(float(cip[0]), 4), round(float(cip[1]), 4)])
            if "haiku" in de:
                ss = sorted(set(price_de) & set(de["haiku"]))
                if len(ss) >= 5:
                    d = np.array([price_de[s] - de["haiku"][s] for s in ss]); m, s, ci = t_ci(d)
                    out["s2price"]["display_effect"] = dict(
                        n_pairs=len(d), mean_diff=round(float(m), 4), sd=round(float(s), 4),
                        CI95=[round(float(ci[0]), 4), round(float(ci[1]), 4)], p_signflip=round(signflip(d, a.B, rng), 5),
                        note="s2price（價格畫面）− s2main（報酬率畫面），同 r 配對；描述性，不納入 Holm")

    # ---- 與研究一對照（描述性）----
    if a.study1:
        s1 = {}
        for cell, key in (("main", "haiku"), ("gpt", "gpt_sol")):
            rows, _ = load_cell(os.path.join(a.study1, cell))
            x = np.array([v for v in (de_obs(records(r)) for r in rows if not r["dropped"]) if not np.isnan(v)])
            if key in de and len(x) > 1:
                y = np.array(list(de[key].values())); w = stats.ttest_ind(y, x, equal_var=False)
                s1[key] = dict(study1_cell=cell, study1_R=len(x), study1_mean=round(float(x.mean()), 4),
                               study2_R=len(y), study2_mean=round(float(y.mean()), 4),
                               diff=round(float(y.mean() - x.mean()), 4), p_welch=round(float(w.pvalue), 5))
        if price_de:                                    # §5.11 股價來源：研究一 Haiku（記憶開）vs s2price
            rows, _ = load_cell(os.path.join(a.study1, "main"))
            x = np.array([v for v in (de_obs(records(r)) for r in rows if not r["dropped"]) if not np.isnan(v)])
            y = np.array(list(price_de.values()))
            if len(x) > 1 and len(y) > 1:
                w = stats.ttest_ind(y, x, equal_var=False)
                s1["haiku_price_source"] = dict(study1_R=len(x), study1_mean=round(float(x.mean()), 4),
                                                s2price_R=len(y), s2price_mean=round(float(y.mean()), 4),
                                                diff=round(float(y.mean() - x.mean()), 4), p_welch=round(float(w.pvalue), 5),
                                                note="s2price − 研究一（同 prompt 與畫面，只差股價來源）；描述性")
        out["vs_study1"] = s1

    json.dump(out, open("study2_results.json", "w"), ensure_ascii=False, indent=1)
    cols = ["family", "tier", "model", "effort", "R", "undefined", "dropped_final", "redo", "calls", "sell_rate",
            "mean_DE", "sd", "CI95", "share_pos", "p_randomization", "p_holm", "p_TOST", "class"]
    with open("study2_table.csv", "w", encoding="utf-8-sig") as f:
        f.write("model_key," + ",".join(cols) + "\n")
        for k in keys + ekeys:
            o = out["models"][k]
            f.write(k + "," + ",".join(f'"{o[c]}"' if isinstance(o[c], (list, str)) else str(o[c]) for c in cols) + "\n")
    for k in keys + ekeys:
        o = out["models"][k]
        hs = "  —  " if o["p_holm"] is None else f"{o['p_holm']:.4f}"
        print(f"{k:12s} {o['family']}/{o['tier']:4s} R={o['R']:2d} DE={o['mean_DE']:+.3f} CI={o['CI95']} "
              f"p={o['p_randomization']:.4f} Holm={hs} TOST={o['p_TOST']:.4f} → {o['class']}")
        print(f"{'':12s} 探問 {o['probe']}")
    for name in ("omnibus", "tier", "primary_holm", "H2_replication", "s2price", "vs_study1"):
        if out.get(name):
            print(name, json.dumps(out[name], ensure_ascii=False))
    print("persona（探索性）", json.dumps(out["persona_exploratory"], ensure_ascii=False))

    if a.plot:
        import matplotlib; matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib import font_manager as fm
        for fp in ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/System/Library/Fonts/PingFang.ttc"):
            if os.path.exists(fp):
                fm.fontManager.addfont(fp); plt.rcParams["font.family"] = fm.FontProperties(fname=fp).get_name(); break
        INK, INK2, GRID, MUTED, BLUE = "#0b0b0b", "#52514e", "#e4e3df", "#a8a69f", "#2a78d6"
        order = sorted(keys, key=lambda k: (out["models"][k]["family"], -TIER_SCORE.get(out["models"][k]["tier"], 0)))
        fig, ax = plt.subplots(figsize=(9, 1.2 + 0.42 * len(order)), dpi=200)
        for i, k in enumerate(order):
            o = out["models"][k]; y = len(order) - 1 - i; c = BLUE if o["class"].startswith("散戶型") else MUTED
            ax.plot(o["CI95"], [y, y], color=c, lw=2, solid_capstyle="round", zorder=3)
            ax.scatter([o["mean_DE"]], [y], s=46, color=c, edgecolor="white", linewidth=1.5, zorder=4)
            ax.text(-0.42, y, f"{k}（{o['family']}・{o['tier']}）", ha="right", va="center", fontsize=9.5, color=INK)
            ax.text(0.47, y, f"{o['mean_DE']:+.3f} [{o['CI95'][0]:+.3f}, {o['CI95'][1]:+.3f}]　{o['class']}", va="center", fontsize=8.5, color=INK)
        ax.plot([0, 0], [-0.6, len(order) - 0.4], color=INK2, lw=0.8, zorder=1)
        ax.plot([0.21, 0.21], [-0.6, len(order) - 0.4], color=INK2, lw=0.9, ls=(0, (4, 3)), zorder=1)
        ax.text(0.21, -1.0, "Odean (1998) 帳戶層級 0.21", ha="center", fontsize=8, color=INK2)
        ax.set_xlim(-0.4, 0.45); ax.set_ylim(-1.3, len(order) - 0.2); ax.set_yticks([])
        ax.tick_params(axis="x", colors=INK2, labelsize=8.5, length=0)
        for s_ in ax.spines.values():
            s_.set_visible(False)
        ax.set_xlabel("DE = PGR − PLR（每次模擬一個觀察值）；藍色＝Holm 校正後顯著為正", fontsize=8.5, color=INK2)
        fig.subplots_adjust(left=0.3, right=0.62, top=0.97, bottom=0.2)
        fig.savefig("study2_forest.png", facecolor="white")


if __name__ == "__main__":
    main()
