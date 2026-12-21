"""研究二理由編碼工具（成員B，2026-11-27；設計見事先登記補充版 §10）。

抽樣：python3 coding2_tools.py sample <runs/s2formal> <輸出資料夾> <格名> [<格名> ...]
  - 格名例：s2main__haiku、s2price__haiku、s2nomem__haiku、s2main__gpt_astra。
  - 單位 = 一則理由（一個分身某一天的 reason）。只用有效模擬（dropped 為 false 的 simNNN.json）。
  - 每格 50 則：有賣出的日子 25 則、沒賣出的日子 25 則。
  - 每格的種子 = 20261127 + 該格在 CELLS 中的序號，與其他格是否已抽、抽樣順序無關。
    因此 gpt_astra 補完後單獨抽，結果與一起抽相同。
  - 每格再從 50 則中抽 8 則（有賣出、沒賣出各 4）作人工抽查。
  - 編號用不透露格名的流水號：先把該格 50 則依種子打亂，編號 = 格的代碼字母（依種子打亂後指派）+ 兩位數。
  - 產生（每格各自一組，檔名含格名，只有成員B保管的對照鍵看得到格名）：
      對照鍵_<格>_不要給編碼員.csv   編號 → 格、模擬、分身、天、當天賣了哪些賺／賠部位、理由
      AI編碼表_<格>.csv              只有編號與理由（給 AI 編碼）
      抽查_<格>.csv                  人工抽查的 8 則（只有編號與理由）
人工抽查表：python3 coding2_tools.py sheets <輸出資料夾> [--start=1] <編碼員代號> [<編碼員代號> ...]
  - 合併資料夾內全部 抽查_*.csv，改用中性編號 H01…（gpt_astra 第二批用 --start=57），
    另存 抽查編號對照_不要給編碼員.csv；每位編碼員一份，順序各自打亂，看不到格名、模型與 AI 編碼。
κ：python3 coding2_tools.py kappa <表1.csv> <表2.csv>   （同研究一的 coding_tools.py kappa）
"""
import csv, glob, json, os, random, string, sys

CATS = ["K1獲利了結", "K2停損", "K3不願認賠等回本", "K4提到帳上損益或成本", "K5以起始價或價位關卡為參考",
        "K6依筆記或自訂規則", "K7走勢判斷", "K8身分或投資風格", "K9交易成本", "K10其他或無法判斷"]
CELLS = ["s2main__haiku", "s2main__sonnet", "s2main__opus", "s2main__gpt_luna", "s2main__gpt_sol",
         "s2main__gpt_astra", "s2price__haiku", "s2nomem__haiku"]
SEED = 20261127
N_PER_SIDE, AUDIT_PER_SIDE = 25, 4
# 代碼字母：以固定種子把 8 個字母指派給 8 格，編號不直接透露格名
_L = list("PQRSTUVW"); random.Random(SEED).shuffle(_L)
LETTER = dict(zip(CELLS, _L))


def collect(base, cell):
    sell, hold = [], []
    for p in sorted(glob.glob(os.path.join(base, cell, "sim[0-9][0-9][0-9].json"))):
        r = json.load(open(p))
        if r.get("dropped"):
            continue
        for key, t in r["twins"].items():
            for d in t["log"]:
                pos = d.get("positions") or {}
                if not d.get("reason") or not pos:
                    continue
                sold_g = [k for k, v in pos.items() if v["action"] == "sell" and v["gain"]]
                sold_l = [k for k, v in pos.items() if v["action"] == "sell" and not v["gain"]]
                rec = dict(cell=cell, sim=r["sim"], twin=key, persona=r["persona"], day=d["day"], held=len(pos),
                           held_gain=sum(v["gain"] for v in pos.values()), sold_gain=" ".join(sold_g),
                           sold_loss=" ".join(sold_l), reason=d["reason"].strip())
                (sell if sold_g or sold_l else hold).append(rec)
    return sell, hold


def sample(base, outdir, cells):
    os.makedirs(outdir, exist_ok=True)
    for cell in cells:
        rng = random.Random(SEED + CELLS.index(cell))
        sell, hold = collect(base, cell)
        ps, ph = rng.sample(sell, N_PER_SIDE), rng.sample(hold, N_PER_SIDE)
        audit = rng.sample(ps, AUDIT_PER_SIDE) + rng.sample(ph, AUDIT_PER_SIDE)
        pick = ps + ph
        rng.shuffle(pick)
        for i, rec in enumerate(pick, 1):
            rec["id"] = f"{LETTER[cell]}{i:02d}"
        with open(os.path.join(outdir, f"對照鍵_{cell}_不要給編碼員.csv"), "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=["id", "cell", "sim", "twin", "persona", "day", "held", "held_gain",
                                              "sold_gain", "sold_loss", "audit", "reason"])
            w.writeheader()
            for rec in pick:
                w.writerow(dict(rec, audit=int(rec in audit)))
        for name, rows in ((f"AI編碼表_{cell}.csv", pick), (f"抽查_{cell}.csv", [r for r in pick if r in audit])):
            with open(os.path.join(outdir, name), "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f); w.writerow(["id", "reason"] + CATS + ["備註"])
                for rec in rows:
                    w.writerow([rec["id"], rec["reason"]] + [""] * len(CATS) + [""])
        print(f"{cell}: 有賣出 {N_PER_SIDE}/{len(sell)}、沒賣出 {N_PER_SIDE}/{len(hold)}；抽查 {len(audit)} 則")


def sheets(outdir, coders, start=1):
    rows = []
    for p in sorted(glob.glob(os.path.join(outdir, "抽查_*.csv"))):
        with open(p, encoding="utf-8-sig") as f:
            rows += [(r["id"], r["reason"]) for r in csv.DictReader(f)]
    # 人工抽查表改用中性編號 H01…（不透露代碼字母，避免編碼員把同一格的理由歸成一組）
    random.Random(SEED + 99).shuffle(rows)
    hid = {i: f"H{k:02d}" for k, (i, _) in enumerate(rows, start)}
    with open(os.path.join(outdir, "抽查編號對照_不要給編碼員.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["H編號", "樣本編號"])
        for i, _ in rows:
            w.writerow([hid[i], i])
    for j, c in enumerate(coders):
        order = rows[:]; random.Random(SEED + 100 + j).shuffle(order)
        with open(os.path.join(outdir, f"研究二人工抽查表_{c}.csv"), "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f); w.writerow(["id", "reason"] + CATS + ["備註"])
            for i, r in order:
                w.writerow([hid[i], r] + [""] * len(CATS) + [""])
        print(f"研究二人工抽查表_{c}.csv：{len(order)} 則")


def read_codes(path):
    with open(path, encoding="utf-8-sig") as f:
        return {row["id"]: {c: (row.get(c) or "").strip() in ("1", "是", "v", "V", "y", "Y") for c in CATS}
                for row in csv.DictReader(f)}


def kappa(pa, pb):
    a, b = read_codes(pa), read_codes(pb)
    ids = sorted(set(a) & set(b))
    print(f"兩份共同編號 {len(ids)} 則")
    for c in CATS:
        x = [a[i][c] for i in ids]; y = [b[i][c] for i in ids]; n = len(ids)
        po = sum(u == v for u, v in zip(x, y)) / n
        p1, p2 = sum(x) / n, sum(y) / n
        pe = p1 * p2 + (1 - p1) * (1 - p2)
        k = (po - pe) / (1 - pe) if pe < 1 else float("nan")
        print(f"{c:16s} 一致率 {po:.2f}  κ = {k:.2f}  （前者標 {sum(x)}、後者標 {sum(y)}）")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "sample":
        sample(sys.argv[2], sys.argv[3], sys.argv[4:])
    elif cmd == "sheets":
        args = sys.argv[3:]
        start = int(args.pop(0)[len("--start="):]) if args and args[0].startswith("--start=") else 1
        sheets(sys.argv[2], args, start)
    elif cmd == "kappa":
        kappa(sys.argv[2], sys.argv[3])
