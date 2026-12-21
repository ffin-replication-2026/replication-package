# 重現資料包：AI 虛擬客戶的處分效果（研究一、研究二）

本包收錄研究二的完整模擬紀錄、研究一不含股價的逐日決策表、分析程式、理由編碼結果，以及事先登記文件。
不需重新呼叫任何語言模型，也不需要任何真實股價，即可重算報告中兩個研究的統計結果。

研究一使用第三方來源的股價，依主辦單位「對資料得否公開有疑義者，請勿納入」的說明，凡含有該股價或其換算值的紀錄都不收錄，細節見「資料來源與欄位」。

## 結構

| 資料夾 | 內容 |
|---|---|
| `study1/code/` | 研究一模擬程式 `sim3.py`、主分析 `v3_verify.py`、補充分析 `extra_analysis.py` |
| `study1/decisions/` | 研究一逐日決策表，不含股價：`sims.csv`（每次模擬的設定）、`decisions.csv`（每日每檔持股的賣出或續抱，以及賺賠） |
| `study1/code/rebuild_runs.py` | 把決策表還原成分析程式能讀的格式 |
| `study1/runs/` | 研究一的統計結果（彙總 JSON） |
| `study1/未收錄檔案清單.csv` | 因含第三方股價換算值而未收錄的檔案、sha256 與大小 |
| `study2/` | 研究二模擬程式 `sim3_v4_study2.py`、模型清單 `models_s2.json`、模擬股價、主分析 `study2_analysis.py`、獨立驗算 `verify_s2_indep.py` |
| `study2/runs/s2formal/` | 研究二正式紀錄：`s2main__<模型>`、`s2nomem__haiku`（記憶關）、`s2price__haiku`（價格畫面） |
| `study2/runs/gemini_被拒_不納入分析/` | Gemini 呼叫被拒的錯誤摘要與低階格 91 個剔除檔，僅作佐證，分析程式不讀 |
| `coding/編碼手冊.md` | 理由文字編碼手冊，研究一、研究二共用 |
| `coding/study1/`、`coding/study2/` | 理由編碼：AI 編碼結果、人工抽查表（`交回/`）、對照鍵、分析程式（研究一的理由文字未收錄，編碼代號完整保留） |
| `posthoc_day1/` | 首日交易影響與配對拆解（事後補做）：四支程式與輸出 |
| `figures/` | 研究二結果總覽圖 `make_overview_fig.py` |
| `docs/` | 研究一事先登記、研究二實驗計畫、研究二事先登記補充版 |

## 環境

Python 3.13，numpy 2.2、scipy 1.17、matplotlib 3.9、pandas 2.2（作者重跑時的版本）。
總覽圖需要 Noto Sans CJK 字型，程式內寫的是 Linux 路徑 `/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc`；其他系統請把程式內的字型路徑與下一行的字型名稱（`Noto Sans CJK JP`）一起改成本機字型。

## 重跑

以下指令都在本包根目錄執行。所有分析都固定亂數種子，重跑結果應與包內檔案逐位元相同。唯一的例外是 `coding/study1/coding_results.json` 中「不憑帳上損益／成本決定」句型的兩項計數（83/845、56/3362）：須讀研究一的理由原文，無法只靠本包重算，程式會保留包內原值並印出提示。

```bash
# 研究一：先由決策表還原資料夾，再分析（兩支程式各約 4–12 分鐘）
python3 study1/code/rebuild_runs.py /tmp/s1
python3 study1/code/v3_verify.py /tmp/s1/formal                # → /tmp/s1/my_v3_results.json，與 study1/runs/my_v3_results.json 相同
python3 study1/code/extra_analysis.py /tmp/s1/formal 20000     # 重抽 20,000 次（不給第二個參數時為 10,000 次）→ /tmp/s1/formal/extra_results.json，與 study1/runs/formal/extra_results.json 相同

# 研究二（與研究一對照用的是 Haiku 主格＋GPT 乾淨版，先組一個資料夾）
mkdir -p /tmp/s1clean
ln -sfn /tmp/s1/formal/main /tmp/s1clean/main
ln -sfn /tmp/s1/formal_clean/gpt /tmp/s1clean/gpt
(cd study2 && python3 study2_analysis.py runs/s2formal --B 20000 --study1 /tmp/s1clean)
#   → study2/study2_results.json、study2/study2_table.csv
(cd study2 && python3 verify_s2_indep.py runs/s2formal /tmp/s1/formal/main /tmp/s1/formal/gpt /tmp/s1/formal_clean/gpt)
#   → study2/verify_indep.json
(cd study2 && python3 posthoc_1217.py runs/s2formal /tmp/s1/formal)
#   → study2/posthoc_1217.json（事後分析，須先跑 study2_analysis.py）
#   第 A 部分（報告 3.2 的 +0.169）讀取的 /tmp/s1/formal 由上方 rebuild_runs.py 從決策表還原，不需要研究一原始紀錄
(cd study2 && python3 posthoc_1220.py runs/s2formal /tmp/s1/formal)
#   → study2/posthoc_1220.json（事後描述與比較）
(cd study2 && python3 analyze_rerun.py /tmp/s1/formal/gpt /tmp/s1/formal_clean/gpt)
#   → study2/rerun_results.json（研究一 GPT 原版與乾淨重跑的比較；包內已附原結果）

# 首日交易的影響（事後補做；只讀決策表與模擬紀錄，不需先還原資料夾）
python3 posthoc_day1/day1_sensitivity.py . > posthoc_day1/day1_sensitivity.txt   # （逐一排除每一天後重算研究一主檢定）
python3 posthoc_day1/day1_by_cell.py . > posthoc_day1/day1_by_cell.txt   # （各實驗格：全部／第一天／第二天起）
python3 posthoc_day1/day1_price_vs_return.py . > posthoc_day1/day1_price_vs_return.txt
python3 posthoc_day1/pairs_breakdown.py . > posthoc_day1/pairs_breakdown.txt   # （2,442 組配對的其他持股是否相同）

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

- `study2/prices_sim.json`：研究二用的模擬股價，`{視窗: {A–D: 21 個指數值}}`，起點 100。每條路徑由歷史日報酬的片段接成，可能保留一段連續的歷史走勢：60 個視窗中 `sim58` 的四檔股票為一段完整連續的歷史走勢，未用於正式實驗；正式使用的前 30 個視窗都不是完整連續的歷史走勢，最長的連續片段為 19 天（`sim07`、`sim08`、`sim14` 分別為 16、15、19 天）。
- `study2/moments_check.csv`：10 檔股票日報酬的摘要統計（平均、標準差、偏態、峰度、自我相關），真實與模擬對照。

研究一未收錄的內容與替代方式：

- **未收錄**：研究一的原始模擬紀錄（`simNNN.json`，含正式、乾淨重跑與試跑，共 290 檔）。紀錄內的畫面文字、理由、筆記與持股欄位都帶有由真實股價換算的數值（起點 100）。`coding/study1/` 各表的理由文字同樣會引用這些數值，因此 `reason` 欄一律改為「（未收錄）」，`編碼手冊.md` 的兩個例句也隱去價格。
- **替代**：`study1/decisions/` 保留檢定所需的全部資訊。處分效果的計算只需要知道每檔持股當天是賺是賠，隨機化檢定也只需要知道股價高於或低於兩種可能的買進成本，因此以 `gain_if_high_cost`、`gain_if_low_cost` 兩個 0/1 欄位取代股價。`rebuild_runs.py` 還原檔中的 `price`（200、100、1）只是這兩欄的代號，不是股價。
- **核對**：2026-12-20 以還原檔重跑上述全部分析，輸出與用原始紀錄算出的結果檔逐位元相同；例外為上述須讀理由原文的兩項計數。
- **無法只靠本包做到的事**：重新閱讀研究一的理由文字，或重新抽樣編碼。未收錄檔案的 sha256 見 `study1/未收錄檔案清單.csv`；評審如需查核原檔，可透過主辦單位向團隊索取。

`study1/decisions/decisions.csv` 欄位：`cell`（實驗格）、`file`（模擬編號）、`twin`（分身_記憶條件）、`day`、`stock`、`action`（sell／hold）、`gain_if_high_cost`（成本為 100·e^u 時是否獲利）、`gain_if_low_cost`（成本為 100·e^−u 時是否獲利）。

研究二模擬紀錄 `simNNN.json` 的主要欄位：`window`（行情視窗）、`persona`（客群）、`coins`（硬幣，決定兩分身的成本高低）、`costs`（兩分身的買進成本）、`twins.<分身>_<記憶條件>.log[]`（逐日紀錄：`user_prompt` 畫面文字、`positions` 各持股的 `price`／`cost`／`gain`／`action`、`confidence` 信心、`reason` 理由、`note` 筆記）。模型的原始回覆每則最多存前 600 字，探問的回覆最多存 800 字；決策、理由與筆記在截短前已解析完成，不受影響。

## 說明

- **事後分析（12/17 補做，未事先登記）。** `study2/posthoc_1217.py` 計算研究一 Haiku 記憶開對安慰劑格的直接比較（Welch t），研究二六個模型 TOST 的敏感度（界線 ±0.10、跨模型 Holm 校正），以及把觀察到的硬幣算不出 DE 的模擬納入重抽後的 randomization test（Holm 校正後六個模型的分類不變）。只讀模擬紀錄與 `study2_results.json`，不改變任何事先登記的判定。
- **事後描述與比較（12/20 補做，未事先登記）。** `study2/posthoc_1220.py` 計算兩個研究記憶效果（開 − 關的配對差）的直接比較（Welch t），以及 gpt-6-astra 兩段執行的 DE 平均。
- **首日交易的影響（12/20 補做，未事先登記）。** `posthoc_day1/` 把 DE 拆成第一天與第二天起，並核對配對的其他持股是否相同。只排除計數，保留其後實際發生的交易；不改變任何事先登記的判定。同名 `.txt` 是輸出。
- **安慰劑格的 p 值有兩個。** `v3_verify.py` 為 0.0866，`extra_analysis.py` 為 0.0842；兩支程式都重抽 20,000 次，差異來自亂數序列不同。報告採用後者。
- **研究一 GPT 有兩版。** `formal/gpt` 是原版，`formal_clean/gpt` 是乾淨重跑，正文採用乾淨版。原版保留是因為 `extra_analysis.py` 與 `verify_s2_indep.py` 有用到它做對照；`extra_analysis.py` 各檢定共用同一個亂數序列，少了這個資料夾，其他檢定的 p 值也會跟著變。
- **重新呼叫模型不會得到相同紀錄。** `sim3.py`、`sim3_v4_study2.py` 會呼叫語言模型 CLI，模型輸出本身無法逐位元重現；本包的重現範圍是「從模擬紀錄（研究一為決策表）到統計結果」。
- **Gemini** 在研究二的呼叫被拒，未納入分析。經過與剔除檔見 `study2/runs/gemini_被拒_不納入分析/`。
- **研究一三人一致性**於 11/25 以臨時指令計算，12/12 補寫為 `coding/study1/kappa3_study1.py`，輸出與當時的 `kappa_results_1125.json` 逐值相同。
- **JSON 中的 `NaN`。** `coding/study2/coding2_results.json`、`coding/study1/kappa3_study1_results.json`、`coding/study1/kappa_results_1125.json` 有幾個 `NaN`，表示該類別的 κ 無法計算。Python 可直接讀取，嚴格的 JSON 解析器可能拒收。
- **人工抽查表的字母**（A／B／C）是表單版本，與成員代號無關：B 表由成員C 填、C 表由成員B 填，以檔名為準。
- **研究一事先登記**（`docs/研究一事先登記.md`）：本文件為研究一的事先登記，正式實驗後的補充均於文中標註日期；鎖定當下的版本未另行存檔。
- **歷史登記文件的兩處更正。** `docs/` 的文件保留當時文字，不回頭修改。(1) 研究二實驗計畫稱模擬視窗「沒有在現實中發生過」，較精確的說法見上方 `prices_sim.json` 的說明；(2) 研究二事先登記補充版記 Opus 有 4 次模擬在回覆中提到執行帳號 email，重新核對後為 5 次，報告採用 5 次。

## 遮蔽

為保護研究團隊成員個資，公開前做了以下處理，皆不影響任何數值（研究一股價相關內容的移除另見「資料來源與欄位」）：

- 人名換成 `成員A`、`成員B`、`成員C`，指導老師換成 `指導老師`，email、學校與本機路徑換成 `[已遮蔽]`、`[學校]`、`<HOME>`；環境測試紀錄中的對話識別碼也換成 `[已遮蔽]`。檔名中的人名同步替換，程式內的檔名字串也一起換，因此程式可直接執行。
- 原本寫死的暫存路徑（如 `/tmp/work/...`）改成本包內的相對路徑。
- 每個檔案都經檢查：就遮蔽個資這一步而言，JSON 的鍵、數值與型別不變；`.py` 的語法樹除字串常數外不變（`coding/study1/coding_analysis.py` 與 `figures/make_overview_fig.py` 於 12/21 另行修正，前者處理理由原文未收錄的情形，後者改由模擬紀錄直接計算，均不改變報告數字）；文字檔行數不變，且每一處改動都落在上述代號上。
- `遮蔽對照.csv` 列出本包每個檔案遮蔽前後的 sha256 與各類替換次數，「其他處理」欄標出移除理由文字或價格的檔案；`coding/檔案sha256.txt` 是編碼資料遮蔽前的雜湊，路徑與內容已與本包不同，僅供對照。
