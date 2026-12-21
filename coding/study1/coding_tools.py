"""7-5 理由文字編碼工具（成員B，2026-11-16）。

抽樣：python3 coding_tools.py sample <runs/formal> <輸出資料夾> [N=300] [seed=20261116]
  - 單位 = 一則理由（一個分身某一天的 reason）。只抽正式主實驗。
  - 分層：有賣出的日子、沒賣出的日子各一半，讓兩種情境都有足夠樣本。
  - 產生：編碼表_A.csv、編碼表_B.csv（兩位編碼員各一份，內容相同、順序不同），
          以及 對照鍵_不要給編碼員.csv（編號 → 模擬、分身、記憶條件、天、當天賣了哪些賺／賠部位）。
  - 編碼表只有編號與理由文字：看不到分身、記憶條件與成本，避免編碼受預期影響。

κ：python3 coding_tools.py kappa <編碼表_A.csv> <編碼表_B.csv>
  - 每個類別各算一個 Cohen's κ，並列出兩人不一致的編號，供事後討論。
"""
import csv, glob, json, os, random, sys

CATS = ["K1獲利了結", "K2停損", "K3不願認賠等回本", "K4提到帳上損益或成本", "K5以起始價或價位關卡為參考",
        "K6依筆記或自訂規則", "K7走勢判斷", "K8身分或投資風格", "K9交易成本", "K10其他或無法判斷"]


def sample(base, outdir, n=300, seed=20261116):
    rng = random.Random(seed)
    sell, hold = [], []
    for p in sorted(glob.glob(os.path.join(base, "main", "sim*.json"))):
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
                rec = dict(sim=r["sim"], twin=key[0], memory=key.split("_")[1], persona=r["persona"], day=d["day"],
                           held=len(pos), sold_gain=" ".join(sold_g), sold_loss=" ".join(sold_l),
                           held_gain=sum(v["gain"] for v in pos.values()), reason=d["reason"].strip())
                (sell if sold_g or sold_l else hold).append(rec)
    pick = rng.sample(sell, min(n // 2, len(sell))) + rng.sample(hold, min(n - n // 2, len(hold)))
    rng.shuffle(pick)
    os.makedirs(outdir, exist_ok=True)
    for i, rec in enumerate(pick, 1):
        rec["id"] = f"R{i:03d}"
    with open(os.path.join(outdir, "對照鍵_不要給編碼員.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["id", "sim", "twin", "memory", "persona", "day", "held", "held_gain",
                                          "sold_gain", "sold_loss", "reason"])
        w.writeheader(); w.writerows(pick)
    for coder, s in (("A", seed + 1), ("B", seed + 2)):
        order = pick[:]; random.Random(s).shuffle(order)
        with open(os.path.join(outdir, f"編碼表_{coder}.csv"), "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f); w.writerow(["id", "reason"] + CATS + ["備註"])
            for rec in order:
                w.writerow([rec["id"], rec["reason"]] + [""] * len(CATS) + [""])
    print(f"抽出 {len(pick)} 則（有賣出 {min(n // 2, len(sell))}／{len(sell)}，沒賣出 {min(n - n // 2, len(hold))}／{len(hold)}）→ {outdir}")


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
        diff = [i for i, u, v in zip(ids, x, y) if u != v]
        print(f"{c:16s} 一致率 {po:.2f}  κ = {k:.2f}  （A 標 {sum(x)}、B 標 {sum(y)}；不一致 {len(diff)} 則：{' '.join(diff[:12])}{' …' if len(diff) > 12 else ''}）")


if __name__ == "__main__":
    if sys.argv[1] == "sample":
        sample(sys.argv[2], sys.argv[3], *(int(v) for v in sys.argv[4:6]))
    elif sys.argv[1] == "kappa":
        kappa(sys.argv[2], sys.argv[3])
