#!/usr/bin/env python3
"""事後分析（12/17 補做，未事先登記）。只讀原始紀錄與 study2_results.json，不重跑模型、不改任何事先登記的判定。

用法（在 study2/ 資料夾執行，須先跑過 study2_analysis.py 產生 study2_results.json）：
  python3 posthoc_1217.py runs/s2formal /tmp/s1/formal
輸出 posthoc_1217.json：
  A. 研究一 Haiku 記憶開（主實驗）對安慰劑格的直接比較，Welch t（報告 3.2）
  B. 研究二六個模型 TOST 的敏感度：界線 ±0.10、跨模型 Holm 校正（報告附錄 C／D）
  C. 研究二 randomization test 的敏感度：把「觀察到的硬幣算不出 DE、但其他硬幣配置算得出」的模擬也納入重抽，
     每次重抽套用同一條「算不出就不計」的規則（報告附錄 E）
DE 的定義與計算沿用鎖定的 study2_analysis.py（records、de_obs、tost、holm）。
"""
import json, os, sys
import numpy as np
from scipy import stats
sys.dont_write_bytecode = True
import study2_analysis as a

s2_dir, s1_dir = sys.argv[1:3]
PRIMARY = ["haiku", "sonnet", "opus", "gpt_luna", "gpt_sol", "gpt_astra"]


def de_list(cell_dir, mk="mem"):
    out = {}
    for res in a.load_cell(cell_dir)[0]:
        if res.get("dropped"):
            continue
        rec = a.records(res, mk)
        if rec is None or not len(rec["k"]):
            continue
        x = a.de_obs(rec)
        if not np.isnan(x):
            out[res["sim"]] = x
    return out


def r4(v):
    return None if v is None else round(float(v), 4)


# A. 研究一：記憶開 vs 安慰劑（兩組的視窗、客群、硬幣多半不同，故用獨立兩樣本 Welch）
main = de_list(os.path.join(s1_dir, "main"), "mem")
plac = de_list(os.path.join(s1_dir, "placebo"), "mem")
m, p = np.array(list(main.values())), np.array(list(plac.values()))
w = stats.ttest_ind(m, p, equal_var=False); ci = w.confidence_interval()
mres = {r["sim"]: r for r in a.load_cell(os.path.join(s1_dir, "main"))[0]}
pres = {r["sim"]: r for r in a.load_cell(os.path.join(s1_dir, "placebo"))[0]}
same = sum(1 for r in plac if r in mres and all(mres[r][k] == pres[r][k] for k in ("window", "persona", "coins")))
A = dict(note="事後補做、未事先登記", n_main=len(m), DE_main=r4(m.mean()), n_placebo=len(p), DE_placebo=r4(p.mean()),
         diff=r4(m.mean() - p.mean()), CI95=[r4(ci.low), r4(ci.high)], welch_df=round(float(w.df), 1),
         p_welch=round(float(w.pvalue), 5), placebo_sims_identical_design=f"{same}/{len(p)}")

# B. 研究二：TOST 敏感度
res2 = json.load(open("study2_results.json"))["models"]
rows = {}
for c in PRIMARY:
    x = np.array(list(de_list(os.path.join(s2_dir, f"s2main__{c}")).values()))
    mean, _, ci90 = a.t_ci(x, 0.90)
    rows[c] = dict(R=len(x), DE=r4(mean), CI90=[r4(ci90[0]), r4(ci90[1])],
                   min_margin_for_equivalence=r4(max(abs(ci90[0]), abs(ci90[1]))),
                   p_TOST_014=r4(a.tost(x, 0.14)), p_TOST_010=r4(a.tost(x, 0.10)),
                   p_holm_randomization=res2[c]["p_holm"], class_registered=res2[c]["class"])
holm6 = a.holm([rows[c]["p_TOST_014"] for c in PRIMARY])
ns = [c for c in PRIMARY if rows[c]["p_holm_randomization"] >= 0.05]
holm_ns = dict(zip(ns, a.holm([rows[c]["p_TOST_014"] for c in ns])))
for c, h in zip(PRIMARY, holm6):
    rows[c]["p_TOST_014_holm_m6"] = r4(h)
    rows[c]["p_TOST_014_holm_nonsig"] = r4(holm_ns.get(c))
B = dict(note="事後敏感度分析，不改變事先登記的判定（class_registered；其中「無處分效果型」即報告的「在預設界線內與零等價」）",
         nonsignificant_models=ns, models=rows)

# C. randomization test 納入「觀察到的硬幣算不出 DE」的模擬
import itertools
ALLC = np.array(list(itertools.product((-1, 1), repeat=4)))
rng = np.random.default_rng(20261220); NB = 20000
crow = {}
for c in PRIMARY:
    kept = [r for r in a.load_cell(os.path.join(s2_dir, f"s2main__{c}"))[0] if not r["dropped"]]
    recs = {r["sim"]: a.records(r) for r in kept}
    obs = {s_: a.de_obs(rec) for s_, rec in recs.items()}
    und = {s_: int((~np.isnan(a.de_under_coins(recs[s_], ALLC))).sum()) if len(recs[s_]["k"]) else 0
           for s_, v in obs.items() if np.isnan(v)}
    x = np.array([v for v in obs.values() if not np.isnan(v)])
    sims = list(obs)
    null = np.full((NB, len(sims)), np.nan)
    for j, s_ in enumerate(sims):
        null[:, j] = a.de_under_coins(recs[s_], rng.choice((-1, 1), size=(NB, 4)))
    cnt = (~np.isnan(null)).sum(1)
    tstar = np.where(cnt > 0, np.nansum(null, 1) / np.maximum(cnt, 1), np.nan); ok = ~np.isnan(tstar)
    p_all = float((1 + (np.abs(tstar[ok]) >= abs(x.mean()) - 1e-12).sum()) / (1 + ok.sum()))
    crow[c] = dict(undefined_sims_defined_configs_of_16={f"sim{k:03d}": v for k, v in und.items()},
                   p_randomization_all=round(p_all, 5), p_holm_registered=res2[c]["p_holm"])
hall = a.holm([crow[c]["p_randomization_all"] for c in PRIMARY])
for c, h in zip(PRIMARY, hall):
    crow[c]["p_holm_all"] = round(h, 5)
    crow[c]["class_all"] = a.classify(rows[c]["DE"], h, rows[c]["p_TOST_014"])
    crow[c]["class_registered"] = res2[c]["class"]
C = dict(note="事後補做，未事先登記；B = 20000，亂數種子 20261220", models=crow)

out = dict(A_placebo_vs_memory_on=A, B_tost_sensitivity=B, C_randomization_include_undefined=C)
json.dump(out, open("posthoc_1217.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False, indent=1))
