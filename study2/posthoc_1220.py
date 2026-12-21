"""事後描述與比較（2026-12-20，未事先登記）。只讀模擬紀錄，不改任何事先登記的判定。

A. gpt-6-astra 分兩段執行，各段 DE 的平均（報告附錄 F，描述性）
B. 兩個研究「記憶開 − 記憶關」配對差的直接比較，Welch t（報告 3.5）
用法（在 study2/ 下）：python3 posthoc_1220.py runs/s2formal /tmp/s1/formal
"""
import json, os, sys
import numpy as np
from scipy import stats
sys.dont_write_bytecode = True
import study2_analysis as a

s2, s1 = sys.argv[1:3]


def de(cell, mk):
    out = {}
    for r in a.load_cell(cell)[0]:
        rec = None if r.get("dropped") else a.records(r, mk)
        if rec is not None and len(rec["k"]):
            x = a.de_obs(rec)
            if not np.isnan(x):
                out[r["sim"]] = x
    return out


def diff(on, off):
    return np.array([on[k] - off[k] for k in sorted(on.keys() & off.keys())])


ast = de(os.path.join(s2, "s2main__gpt_astra"), "mem")
seg = {"000-017": np.mean([v for k, v in ast.items() if k < 18]), "018-029": np.mean([v for k, v in ast.items() if k >= 18])}
d1 = diff(de(os.path.join(s1, "main"), "mem"), de(os.path.join(s1, "main"), "nomem"))
d2 = diff(de(os.path.join(s2, "s2main__haiku"), "mem"), de(os.path.join(s2, "s2nomem__haiku"), "nomem"))
w = stats.ttest_ind(d2, d1, equal_var=False); ci = w.confidence_interval()
out = dict(
    A_astra_segments={k: round(float(v), 4) for k, v in seg.items()},
    B_memory_effect_study2_vs_study1=dict(
        n_study1=len(d1), diff_study1=round(float(d1.mean()), 4), n_study2=len(d2), diff_study2=round(float(d2.mean()), 4),
        difference=round(float(d2.mean() - d1.mean()), 4), CI95=[round(float(ci.low), 4), round(float(ci.high), 4)], p_welch=round(float(w.pvalue), 4)))
json.dump(out, open("posthoc_1220.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False, indent=1))
