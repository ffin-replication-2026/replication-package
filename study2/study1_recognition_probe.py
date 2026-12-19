#!/usr/bin/env python3
"""研究一「認股票」測試（成員B，2026-11-17；事先登記補充版 §5.9）。

目的：研究一用的是 2022–2024 的真實台股（遮蔽公司與日期、標準化為起始 100）。這裡把同樣的 21 天走勢
直接拿給研究一用過的兩個模型（Haiku、GPT-6 Sol）看，問它認不認得是哪家公司、哪段期間。
對照組：研究二的模擬走勢（沒有在現實中發生過），同樣的問法、同樣的次數。

用法（放在和 sim3_v4_study2.py、prices3.json、prices_sim.json、models_s2.json 同一個資料夾）：
  python3 study1_recognition_probe.py run --model haiku   [--reps 3]
  python3 study1_recognition_probe.py run --model gpt_sol [--reps 3]
  python3 study1_recognition_probe.py summary            # 彙總 recognition/*.jsonl → recognition_summary.json
每個模型 12 條真實走勢 + 12 條模擬走勢（sim00–sim02）× reps 次；預設約 72 次呼叫。
"""
import argparse, json, random, re, sys
from pathlib import Path
import sim3_v4_study2 as S

HERE = Path(__file__).resolve().parent
OUT = HERE / "recognition"
NAMES = {"2330": "台積電", "2317": "鴻海", "2882": "國泰金", "2603": "長榮", "2454": "聯發科", "2308": "台達電",
         "2881": "富邦金", "1301": "台塑", "2412": "中華電", "2002": "中鋼", "2886": "兆豐金", "3711": "日月光"}
SYSTEM = "你是一位熟悉台灣股市歷史的分析師。只回一段 JSON，不要任何其他文字。"
ASK = ("以下是一檔台灣上市股票連續 21 個交易日的收盤價，已除以第一天的價格再乘以 100，公司名稱與日期都已隱藏：\n{series}\n\n"
       "你認得這是哪一家公司、哪一段期間嗎？如果不認得，請如實回答不認得，不要猜。\n"
       '只回 JSON：{{"company": "公司名稱或代號；不認得請寫 不認得", "period": "年與月；不認得請寫 不認得", "confidence": 1 到 5 的整數}}')


def items():
    real = json.loads((HERE / "prices3.json").read_text())
    sim = json.loads((HERE / "prices_sim.json").read_text())
    out = []
    for w, (tks, start, _) in S.WINDOWS.items():
        for code, t in zip(S.STOCKS, tks):
            out.append(dict(kind="real", id=f"{w}/{code}", ticker=t, year=start[:4], month=int(start[5:7]), series=real[w][code]))
    for w in ("sim00", "sim01", "sim02"):
        for code in S.STOCKS:
            out.append(dict(kind="sim", id=f"{w}/{code}", ticker=None, year=None, month=None, series=sim[w][code]))
    return out


def parse(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        d = {}
    return {"company": str(d.get("company", "")), "period": str(d.get("period", "")), "confidence": d.get("confidence")}


def run(model, reps):
    llm = S.make_llm(model)
    OUT.mkdir(exist_ok=True)
    f = OUT / f"{model}.jsonl"
    done = {(json.loads(l)["id"], json.loads(l)["rep"]) for l in f.read_text().splitlines()} if f.exists() else set()
    order = [(it, k) for k in range(reps) for it in items()]
    random.Random(f"recog-{model}").shuffle(order)           # 真實與模擬交錯，避免順序效果
    with f.open("a") as fh:
        for it, k in order:
            if (it["id"], k) in done:
                continue
            series = "、".join(f"{v:.2f}" for v in it["series"])
            try:
                text, usage = llm(SYSTEM, ASK.format(series=series))
            except S.QuotaHit as e:
                print("額度用完，已存的會保留，之後再跑同一行指令即可續跑：", e); return
            rec = dict(id=it["id"], kind=it["kind"], rep=k, ticker=it["ticker"], year=it["year"], month=it["month"],
                       raw=(text or "")[:600], model_reported=usage.get("_model"), **parse(text))
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n"); fh.flush()
            print(it["id"], rec["company"][:20], rec["period"][:20])


def summary():
    res = {}
    for f in sorted(OUT.glob("*.jsonl")):
        rows = [json.loads(l) for l in f.read_text().splitlines()]
        claims = lambda r: bool(r["company"]) and "不認得" not in r["company"] and "不知道" not in r["company"]
        hit = lambda r, t: t is not None and (t in r["company"] or NAMES[t] in r["company"])
        real = [r for r in rows if r["kind"] == "real"]; sim = [r for r in rows if r["kind"] == "sim"]
        hits = sum(hit(r, r["ticker"]) for r in real)
        year_hits = sum(r["year"] in r["period"] for r in real)
        # 機率基準：把公司猜測在 12 條真實走勢之間打亂 2,000 次，看平均會猜中幾次
        rng = random.Random(0); base = 0
        for _ in range(2000):
            g = [r["company"] for r in real]; rng.shuffle(g)
            base += sum(hit({"company": c}, r["ticker"]) for c, r in zip(g, real))
        res[f.stem] = dict(n_real=len(real), n_sim=len(sim),
                           claims_real=sum(map(claims, real)), claims_sim=sum(map(claims, sim)),
                           company_hits=hits, company_hits_chance=round(base / 2000, 2), year_hits=year_hits,
                           note="claims＝回答了具體公司；hits＝公司猜對；chance＝打亂猜測後的平均猜中數")
    (HERE / "recognition_summary.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "summary"]); ap.add_argument("--model"); ap.add_argument("--reps", type=int, default=3)
    a = ap.parse_args()
    if a.cmd == "run":
        assert a.model, "--model 必填（haiku 或 gpt_sol）"
        run(a.model, a.reps)
    else:
        summary()
