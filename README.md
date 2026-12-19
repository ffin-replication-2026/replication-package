# 重現資料包：AI 虛擬客戶的處分效果（研究一、研究二）

本包收錄兩個研究的原始模擬紀錄、分析程式、人工與 AI 理由編碼資料，以及事先登記文件。
不需重新呼叫任何語言模型，即可從原始紀錄重算報告中的所有統計結果。

## 結構

| 資料夾 | 內容 |
|---|---|
| `study1/code/` | 研究一模擬程式 `sim3.py`、主分析 `v3_verify.py`、補充分析 `extra_analysis.py` |
| `study1/runs/formal/` | 研究一正式紀錄：`main`（Haiku 記憶開／關）、`placebo`、`u10`、`wording`、`abl1`、`ablall`、`gpt`（GPT 原版，見下方說明） |
| `study1/runs/formal_clean/gpt/` | 研究一 GPT 乾淨重跑（取代 `formal/gpt` 進入正文） |
| `study2/` | 研究二模擬程式 `sim3_v4_study2.py`、模型清單 `models_s2.json`、模擬股價、主分析 `study2_analysis.py`、獨立驗算 `verify_s2_indep.py` |
| `study2/runs/s2formal/` | 研究二正式紀錄：`s2main__<模型>`、`s2nomem__haiku`（記憶關）、`s2price__haiku`（價格畫面） |
| `study2/runs/gemini_被拒_不納入分析/` | Gemini 呼叫被拒的錯誤摘要與低階格 91 個剔除檔，僅作佐證，分析程式不讀 |
| `coding/編碼手冊.md` | 理由文字編碼手冊，研究一、研究二共用 |
| `coding/study1/`、`coding/study2/` | 理由編碼：AI 編碼結果、人工抽查表（`交回/`）、對照鍵、分析程式 |
| `figures/` | 研究二結果總覽圖 `make_overview_fig.py` |
| `docs/` | 研究一事先登記、研究二實驗計畫、研究二事先登記補充版 |

## 環境

Python 3.13，numpy 2.2、scipy 1.17、matplotlib 3.9、pandas 2.2（作者重跑時的版本）。
總覽圖需要 Noto Sans CJK 字型，程式內寫的是 Linux 路徑 `/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc`；其他系統請改成本機字型路徑。

## 重跑

以下指令都在本包根目錄執行。所有分析都固定亂數種子，重跑結果應與包內檔案逐位元相同。

```bash
# 研究一
python3 study1/code/v3_verify.py study1/runs/formal            # → study1/runs/my_v3_results.json
python3 study1/code/extra_analysis.py study1/runs/formal       # → study1/runs/formal/extra_results.json

# 研究二（與研究一對照用的是 Haiku 主格＋GPT 乾淨版，先組一個資料夾）
mkdir -p /tmp/s1clean
ln -sfn "$PWD/study1/runs/formal/main" /tmp/s1clean/main
ln -sfn "$PWD/study1/runs/formal_clean/gpt" /tmp/s1clean/gpt
(cd study2 && python3 study2_analysis.py runs/s2formal --B 20000 --study1 /tmp/s1clean)
#   → study2/study2_results.json、study2/study2_table.csv
(cd study2 && python3 verify_s2_indep.py runs/s2formal ../study1/runs/formal/main ../study1/runs/formal/gpt ../study1/runs/formal_clean/gpt)
#   → study2/verify_indep.json

# 理由編碼
python3 coding/study1/coding_analysis.py                       # → coding/study1/coding_results.json
(cd coding/study1 && python3 kappa3_study1.py 交回/人工抽查表_A_成員A.csv 交回/人工抽查表_B_成員C.csv 人工抽查表_C_成員B_已填.csv AI編碼_抽查60則.csv kappa3_study1_results.json)
#   → 研究一三人一致性（Fleiss κ、多數決對 AI 的 κ）
python3 coding/study2/coding2_analysis.py                      # → coding/study2/coding2_results.json

# 圖
python3 figures/make_overview_fig.py                           # → figures/圖3_研究二結果總覽.png
```

驗證檔案完整性：

```bash
shasum -a 256 -c SHA256SUMS.txt
```

## 資料來源與欄位

真實股價的原始檔不收進本包：資料來源未授權我們再散布。重算報告中的統計結果不需要這些檔案；要重新執行模擬或重新產生模擬股價時，請依下表自行取得。

| 未收錄的檔案 | 來源 | 欄位與格式 | 取得方式 |
|---|---|---|---|
| `prices3.json`（研究一股價） | FinMind 開放資料平台 `TaiwanStockPrice`（原始來源為臺灣證券交易所），取欄位 `close`（每日收盤價） | `{視窗: {A–D: 21 個數值}}`；三個視窗，每檔以第一天為 100 換算成指數 | `study1/code/sim3.py` 的 `fetch()`；股票代號與起訖日在同檔的 `WINDOWS`。研究一放 `study1/code/`，研究二的認股票測試放 `study2/`。2026-12-19 重新抓取，與本研究所用檔案逐位元相同（sha256 `8b595a7b3eaf288a0ade4ca72f7ed4f81b104e13dc4c17c94500a810a38d8faa`） |
| `daily_returns.csv`（研究二產生模擬股價用） | GitHub 資料庫 voidful/tw_stocker（Yahoo Finance 5 分鐘資料），使用欄位 `Datetime`、`Close`、`Dividends`、`Stock Splits` | 每列一個交易日（2024-02-16 至 2026-04-01，共 514 日），每欄一檔股票（10 檔，代號見 `study2/sim_meta.json`），數值為還原股利與分割後的對數日報酬 | 下載原始 CSV 後執行 `python3 make_sim_prices.py --raw <資料夾>`；本研究所用檔案的 sha256 見 `sim_meta.json` 的 `sha256_returns` |

本包收錄的相關檔案：

- `study2/prices_sim.json`：研究二用的模擬股價，`{視窗: {A–D: 21 個指數值}}`，起點 100，不是任何股票的真實走勢。
- `study2/moments_check.csv`：10 檔股票日報酬的摘要統計（平均、標準差、偏態、峰度、自我相關），真實與模擬對照。
- `study1/runs/` 的模擬紀錄含有當時顯示給 AI 的價格（以起點 100 換算的指數，股票以 A–D 代稱）。這是實驗刺激與重算結果所需的紀錄，因此保留。

模擬紀錄 `simNNN.json` 的主要欄位：`window`（行情視窗）、`persona`（客群）、`coins`（硬幣，決定兩分身的成本高低）、`costs`（兩分身的買進成本）、`twins.<分身>_<記憶條件>.log[]`（逐日紀錄：`user_prompt` 畫面文字、`positions` 各持股的 `price`／`cost`／`gain`／`action`、`confidence` 信心、`reason` 理由、`note` 筆記）。

## 說明

- **研究一 GPT 有兩版。** `formal/gpt` 是原版，`formal_clean/gpt` 是乾淨重跑，正文採用乾淨版。原版保留是因為 `extra_analysis.py` 與 `verify_s2_indep.py` 有用到它做對照；`extra_analysis.py` 各檢定共用同一個亂數序列，少了這個資料夾，其他檢定的 p 值也會跟著變。
- **重新呼叫模型不會得到相同紀錄。** `sim3.py`、`sim3_v4_study2.py` 會呼叫語言模型 CLI，模型輸出本身無法逐位元重現；本包的重現範圍是「從原始紀錄到統計結果」。
- **Gemini** 在研究二的呼叫被拒，未納入分析。經過與剔除檔見 `study2/runs/gemini_被拒_不納入分析/`。
- **研究一三人一致性**於 11/25 以臨時指令計算，12/12 補寫為 `coding/study1/kappa3_study1.py`，輸出與當時的 `kappa_results_1125.json` 逐值相同。
- **人工抽查表的字母**（A／B／C）是表單版本，與成員代號無關：B 表由成員C 填、C 表由成員B 填，以檔名為準。
- **研究一事先登記**（`docs/研究一事先登記.md`）：本文件為研究一的事先登記，正式實驗後的補充均於文中標註日期；鎖定當下的版本未另行存檔。

## 遮蔽

為保護研究團隊成員個資，公開前做了以下處理，皆不影響任何數值：

- 人名換成 `成員A`、`成員B`、`成員C`，指導老師換成 `指導老師`，email、學校與本機路徑換成 `[已遮蔽]`、`[學校]`、`<HOME>`。檔名中的人名同步替換，程式內的檔名字串也一起換，因此程式可直接執行。
- 原本寫死的暫存路徑（如 `/tmp/work/...`）改成本包內的相對路徑。
- 每個檔案都經檢查：JSON 的鍵、數值與型別不變；`.py` 的語法樹除字串常數外不變；文字檔行數不變，且每一處改動都落在上述代號上。
- `遮蔽對照.csv` 列出每個檔案遮蔽前後的 sha256 與各類替換次數；`coding/檔案sha256.txt` 是編碼資料遮蔽前的雜湊，路徑與內容已與本包不同，僅供對照。
