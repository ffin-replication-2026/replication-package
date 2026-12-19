#!/usr/bin/env python3
"""認股票測試的跑後檢查（成員B 12/04；27 號 §9 12/04 晚間列）。不改 study1_recognition_probe.py。

用法（放在 study1_recognition_probe.py 同一個資料夾）：
  python3 rec_check.py gpt_sol           # 只檢查，不動檔案
  python3 rec_check.py gpt_sol --split   # 把空白回覆移到 recognition/gpt_sol_空白_<時間>.jsonl（不刪），
                                         # 之後再跑同一行 run 指令就會補問這幾題
"""
import json, sys, collections, time
from pathlib import Path

model = sys.argv[1]
f = Path(__file__).resolve().parent / "recognition" / f"{model}.jsonl"
rows = [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
empty = [r for r in rows if not (r.get("raw") or "").strip()]
unparsed = [r for r in rows if (r.get("raw") or "").strip() and not r["company"]]
keys = collections.Counter((r["id"], r["rep"]) for r in rows)

print(f"檔案：{f.name}  共 {len(rows)} 列（應為 72）")
print(f"  真實 {sum(r['kind'] == 'real' for r in rows)}／模擬 {sum(r['kind'] == 'sim' for r in rows)}（應各 36）")
print(f"  空白回覆（基礎設施失敗）：{len(empty)}")
print(f"  有回覆但解析不到 company：{len(unparsed)}")
print(f"  重複的 (id, rep)：{sum(v > 1 for v in keys.values())}")
print(f"  model_reported：{dict(collections.Counter(r.get('model_reported') for r in rows))}")
print("  company 欄位的所有不同寫法（次數）：")
for c, n in collections.Counter(r["company"] for r in rows).most_common():
    print(f"    {n:3d}  {c[:60]!r}")
for r in unparsed:
    print("  [解析不到]", r["id"], r["rep"], repr(r["raw"][:200]))

if "--split" in sys.argv and empty:
    side = f.with_name(f"{model}_空白_{time.strftime('%m%d_%H%M')}.jsonl")
    side.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in empty))
    keep = [r for r in rows if (r.get("raw") or "").strip()]
    f.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in keep))
    print(f"已把 {len(empty)} 列空白回覆移到 {side.name}；請再跑一次 run 指令補問。")
