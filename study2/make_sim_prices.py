#!/usr/bin/env python3
"""模擬股價產生器（成員B，2026-11-17，研究二用）。
依指導老師 11/17 建議：不用真實歷史走勢，改用台股歷史日報酬產生「沒有發生過」的新價格路徑。

方法：同步 stationary block bootstrap（Politis & Romano, 1994），平均區塊長度 5 個交易日。
  - 重抽的是「日期區塊」，同一天 10 檔一起抽 → 保留各股的平均、波動、厚尾與跨股票相關。
  - 日報酬已還原現金股利與股票分割。
  - 輸出的是「指數」：每條路徑從 100 開始。這個 100 只在程式內部用來算帳，
    研究二的畫面只顯示報酬率，代理人看不到 100，也看不到任何價格。
  - 每條路徑必須留在 82.5–121.5 之間（兩個成本 81.87 與 122.14 之內），否則整個視窗重抽，
    這樣 u = 20% 時兩個分身才一定一賺一賠。

用法：
  python3 make_sim_prices.py --returns daily_returns.csv     # 由已整理好的日報酬重現（建議，結果與定案檔逐位元相同）
  python3 make_sim_prices.py --raw <5 分鐘 CSV 資料夾>        # 由原始檔重建日報酬後產生
選項：--windows 60 --seed 20261117
輸出：prices_sim.json（格式同 prices3.json：{視窗: {A..D: 21 個指數值}}）、sim_meta.json、moments_check.csv
"""
import argparse, json, hashlib
import numpy as np, pandas as pd

TICKERS = {'2330': '台積電', '2317': '鴻海', '2454': '聯發科', '2308': '台達電', '2882': '國泰金',
           '2881': '富邦金', '2603': '長榮', '1301': '台塑', '2412': '中華電', '2002': '中鋼'}
DAYS, BLOCK, LO, HI = 20, 5, 82.5, 121.5


def daily_returns_from_raw(src):
    def one(t):
        d = pd.read_csv(f'{src}/{t}.csv')
        d['dt'] = pd.to_datetime(d['Datetime'], utc=True).dt.tz_convert('Asia/Taipei')
        d = d.sort_values('dt'); d['day'] = d['dt'].dt.date
        g = d.groupby('day'); c = g['Close'].last()
        # 原始檔同一天的股利會重複或混入錯值，取當天最小的正值；分割取當天最大值
        div = g['Dividends'].apply(lambda v: v[v > 0].min() if (v > 0).any() else 0.0)
        sp = g['Stock Splits'].max().replace(0, 1.0)
        return np.log((c * sp + div) / c.shift(1)).dropna().rename(t)
    return pd.concat([one(t) for t in TICKERS], axis=1).dropna()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--raw'); ap.add_argument('--returns')
    ap.add_argument('--windows', type=int, default=60); ap.add_argument('--seed', type=int, default=20261117)
    a = ap.parse_args()
    if a.raw:
        daily_returns_from_raw(a.raw).to_csv('daily_returns.csv', float_format='%.17g')   # 17 位有效數字：讀回來完全相同
    R = pd.read_csv(a.returns or 'daily_returns.csv', index_col=0, float_precision='round_trip')   # 讀回來要和寫出去完全相同
    R.columns = [str(c) for c in R.columns]
    assert list(R.columns) == list(TICKERS), R.columns
    X = R.values; T, K = X.shape
    rng = np.random.default_rng(a.seed)

    def boot_idx(n):
        idx = np.empty(n, int); i = rng.integers(T)
        for j in range(n):
            if j and rng.random() < 1 / BLOCK:
                i = rng.integers(T)
            idx[j] = i; i = (i + 1) % T
        return idx

    def path(cols):
        r = X[boot_idx(DAYS)][:, cols]
        return np.vstack([np.full(len(cols), 100.0), 100 * np.exp(np.cumsum(r, axis=0))])

    out, meta, tries = {}, {}, 0
    order = [rng.permutation(K) for _ in range(a.windows)]
    for w in range(a.windows):
        cols = np.sort(order[w][:4])
        while True:
            tries += 1; p = path(cols)
            if p.min() > LO and p.max() < HI:
                break
        name = f'sim{w:02d}'
        out[name] = {code: [round(float(v), 2) for v in p[:, j]] for j, code in enumerate('ABCD')}
        meta[name] = {code: list(TICKERS)[c] for code, c in zip('ABCD', cols)}
    json.dump(out, open('prices_sim.json', 'w'), indent=1)

    # 動差檢查：真實 vs 模擬（另抽 5,000 條 20 日路徑，不做區間篩選）
    S = np.concatenate([X[boot_idx(DAYS)] for _ in range(5000)])
    def mom(v):
        s = pd.Series(v); return [s.mean() * 100, s.std() * 100, s.skew(), s.kurt(), s.abs().autocorr(1)]
    rows = []
    for j, (t, nm) in enumerate(TICKERS.items()):
        rows.append([t, nm, '真實'] + mom(X[:, j])); rows.append([t, nm, '模擬'] + mom(S[:, j]))
    chk = pd.DataFrame(rows, columns=['代號', '名稱', '來源', '日報酬平均%', '日報酬標準差%', '偏態', '超額峰度', '|r| 一階自我相關'])
    chk.to_csv('moments_check.csv', index=False, encoding='utf-8-sig', float_format='%.4f')
    iu = np.triu_indices(K, 1)
    info = dict(seed=a.seed,
                source='github.com/voidful/tw_stocker（Yahoo Finance 5 分鐘資料，彙整為日收盤；日報酬另存 daily_returns.csv）',
                period=[str(R.index[0]), str(R.index[-1])], n_days=T, block_mean=BLOCK, windows=a.windows,
                band=[LO, HI], accept_rate=round(a.windows / tries, 3),
                mean_pair_corr_real=round(float(np.corrcoef(X.T)[iu].mean()), 3),
                mean_pair_corr_sim=round(float(np.corrcoef(S.T)[iu].mean()), 3),
                max_dev=round(max(abs(v - 100) for d in out.values() for s in d.values() for v in s), 2),
                sha256_prices=hashlib.sha256(open('prices_sim.json', 'rb').read()).hexdigest(),
                sha256_returns=hashlib.sha256(open(a.returns or 'daily_returns.csv', 'rb').read()).hexdigest(),
                tickers=TICKERS, window_tickers=meta)
    json.dump(info, open('sim_meta.json', 'w'), ensure_ascii=False, indent=1)
    print({k: v for k, v in info.items() if k not in ('tickers', 'window_tickers')})
    print(chk.round(3).to_string(index=False))


if __name__ == '__main__':
    main()
