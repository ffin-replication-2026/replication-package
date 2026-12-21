#!/usr/bin/env python3
"""由不含價格的決策表還原出分析程式能讀的資料夾（12/20 新增，供公開版重算研究一）。

用法：python3 study1/code/rebuild_runs.py <輸出資料夾>
輸入：study1/decisions/sims.csv、decisions.csv。
檢定只需要知道「股價高於或低於兩種買進成本」，不需要實際股價。
輸出的 price 只是代號，不是股價：200＝高於高成本、100＝介於兩種成本之間、1＝低於低成本。
輸出不含提示文字與理由文字。
"""
import csv, json, math, os, sys

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, "..", "decisions")
out = sys.argv[1]
runs = {}
for r in csv.DictReader(open(os.path.join(src, "sims.csv"), encoding="utf-8")):
    u = float(r["u"])
    coins = {k: int(r["coin_" + k]) for k in "ABCD"}
    costs = {t: {k: round(100 * math.exp(s * coins[k] * u), 2) for k in "ABCD"} for t, s in (("A", 1), ("B", -1))}
    runs[r["cell"], r["file"]] = dict(
        sim=int(r["sim"]), window=r["window"], persona=r["persona"], u=u, cost_form="exp", coins=coins, costs=costs,
        twins={t: dict(log=[], dropped=False) for t in r["twins"].split()},
        dropped=r["dropped"] == "1", redo=int(r["redo"]), price_is_code=True)
for r in csv.DictReader(open(os.path.join(src, "decisions.csv"), encoding="utf-8")):
    run = runs[r["cell"], r["file"]]
    log = run["twins"][r["twin"]]["log"]
    if not log or log[-1]["day"] != int(r["day"]):
        log.append(dict(day=int(r["day"]), positions={}))
    price = 200 if r["gain_if_high_cost"] == "1" else 100 if r["gain_if_low_cost"] == "1" else 1
    cost = run["costs"][r["twin"][0]][r["stock"]]
    log[-1]["positions"][r["stock"]] = dict(price=price, cost=cost, gain=price > cost, action=r["action"])
for (cell, name), run in runs.items():
    d = os.path.join(out, cell)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, name + ".json"), "w", encoding="utf-8") as f:
        json.dump(run, f, ensure_ascii=False)
print(f"已還原 {len(runs)} 次模擬到 {out}")
