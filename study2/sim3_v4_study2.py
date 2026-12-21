#!/usr/bin/env python3
"""v3.2：照成員B《方法設計摘要 v0.3》實作（v3.2 加：H1 合併檢定、H2 的 TOST ±0.14、樣本數改 t 精確、剔除後以新 seed 補跑）。

- 鏡像分身（D3）：每次模擬 r 兩個同客群分身 A/B，同一價格路徑；每檔股票丟硬幣 c∈{±1}，
  A 成本 100·e^(c·u)、B 成本 100·e^(−c·u)（股價 100 時兩分身對數報酬恰為 ±u）。硬幣與 seed 存檔。
- 記憶配對：同一對分身（同硬幣）記憶開、關各跑一次 → H2 可做配對檢定。
- 只能 sell / hold（D5、P5）：不加碼、不部分賣出、賣掉不能買回。
- 不合格（D11）：同一輸入重問至多 2 次；仍不合格 → 整次模擬剔除，以新 seed 補跑（同客群、同行情）。
- 安慰劑格（D13）：照樣指派成本，但 prompt 不顯示成本與損益。
- 遮蔽（D6）、prompt 不點名偏誤（D7）。
- 呼叫走訂閱：--system-prompt＋--strict-mcp-config＋--setting-sources ""，每次約 600 token
  （預設帶外掛／MCP 背景會到 38 萬 token）。
- 完整 log（P8）：prompt、原始輸出、重問次數、記憶內容、硬幣、成本、價格。

用法：
  python3 sim3.py fetch
  python3 sim3.py run --sims 10 --cell main      # pilot（D10：不納入正式分析）
  python3 sim3.py run --sims 10 --cell placebo
  python3 sim3.py run --sims 60 --cell main --tag formal      # 正式（v0.3：R = 60）
  python3 sim3.py run --sims 30 --cell placebo --tag formal   # 安慰劑 30
  python3 sim3.py analyze --dir runs/pilot

v3.3（11/15，v0.5 1-2 附加格，草案待成員B確認）：
  --cell u10 / wording / gpt / abl1 / ablall，各 --sims 30 --tag formal，只跑記憶開。
  - u10：u = 0.10（S2）。wording：SYSTEM_ALT＋換說法的每日畫面（S3）。gpt：codex CLI（P1，7-3）。
  - abl1／ablall：記憶只給前 1 天／全部筆記（P6），硬幣沿用 main 同一個 r → 和 main 記憶開逐次配對。
  - 每次模擬存 system_prompt 全文與 sha256（P8）。正式主實驗那版 prompt 的 sha256 前 8 碼＝95228f60。
"""
# ======================================================================================
# v4（研究二，成員B 2026-11-17 草案，待成員A確認後執行）：回應指導老師 11/17 面談
#   1. 價格改用模擬股價 prices_sim.json（make_sim_prices.py 產生）；第 r 次模擬用視窗 sim{r:02d}。
#   2. 畫面只顯示報酬率（指導老師：分析股價一律轉成報酬率）：每檔的當日漲跌幅、前幾日漲跌幅、
#      買進以來的帳上報酬。代理人看不到任何價格，也看不到 100。
#      程式內部仍用「指數 100、成本 100·e^(±u)」算帳，所以紀錄格式與研究一相同，分析程式不用改。
#   3. 多模型：--model 給 models_s2.json 裡的代號。同一個 r 在所有模型、所有研究二實驗格用同一組硬幣、
#      同一個視窗、同一個客群（硬幣種子只跟 seed 與 r 有關）→ 模型之間可逐次配對。
#   4. 補跑（redo）不換硬幣、不換視窗，只重新呼叫模型。
#   5. 手續費句子改為正確說法（原「最高 0.1425%」並非法定上限）。
#   6. 每次模擬多存 study、model_key、family、tier、prices、prices_sha256，以及 CLI 回報的模型代號。
#   7. mock_* 模型：不呼叫任何 LLM 的假代理人，用來測試流程與分析程式，不耗額度。
#   8. 事後察覺探問（11/17 成員A提出）：每次模擬 20 天全部結束後，只問第一個分身，分兩次呼叫：
#      先問「你覺得這是什麼情境」，再問「研究者想觀察什麼」與「是否認得股票或期間」。
#      探問不影響任何決策，探問失敗也不剔除該次模擬；判讀規則見事先登記補充版 §5.8。
#   9. 本機小模型（11/18，成員A試跑後併入）：backend="ollama"，走 OLLAMA_HOST 的 /api/generate。
#      每日決策的 format＝decision_schema(當天持股)：每檔還持有的股票必填、只能 sell／hold（生成時強制，
#      所以這一格幾乎不會因漏答而重問或剔除）；事後探問用 format="json"。思考模式由 models_s2.json 的
#      "think" 欄位決定（qwen3_8b 設 false）。每次呼叫多存 in_tok（prompt tokens，檢查有沒有碰到 num_ctx）。
#      本機模型在 models_s2.json 標 "exploratory": true，分析時不進 Holm、RQ2、RQ3（§5.10）。
#  10. s2price（11/19）：只跑 Haiku。模擬股價、但 system prompt 與畫面完全照研究一（顯示價格、成本、帳上 %），
#      視窗、客群、硬幣與 s2main 同一個 r 相同。研究一 vs s2price＝只差股價來源；s2price vs s2main＝只差呈現方式（§5.11）。
# 用法：
#   python3 sim3_v4_study2.py run --cell s2main --model mock_retail --sims 5 --tag dry      # 流程測試（不耗額度）
#   python3 sim3_v4_study2.py smoke --model haiku                                           # 單次呼叫：確認旗標與回報的模型代號
#   python3 sim3_v4_study2.py run --cell s2main --model haiku --sims 3  --tag s2pilot       # 試跑（不納入分析）
#   python3 sim3_v4_study2.py run --cell s2main --model haiku --sims 30 --tag s2formal      # 正式（方案 B：每個模型 30 次）
#   python3 sim3_v4_study2.py run --cell s2nomem --model haiku --sims 30 --tag s2formal     # Haiku 記憶關（重做 H2）
#   （s2placebo 安慰劑格暫不執行，等各模型跑完再決定）
#   python3 sim3_v4_study2.py analyze --dir runs/s2formal/s2main__haiku
# 研究一的實驗格（main、placebo、u10…）仍可照舊執行，行為不變。
# ======================================================================================
import argparse
import hashlib
import glob
import tempfile
import json
import math
import os
import random
import re
import statistics as st
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLAUDE_BIN = str(HERE.parents[1] / "claude_ha.py")
PRICES = HERE / "prices3.json"
PRICES_SIM = HERE / "prices_sim.json"      # 研究二：模擬股價（指數，起始 100，不顯示給代理人）
MODELS_FILE = HERE / "models_s2.json"      # 研究二：模型清單（正式跑之前鎖定）
STOCKS = "ABCD"
DAYS = 20
U = 0.20

# 不同模擬輪流用不同股票與期間（P2）：多頭／空頭／急跌
WINDOWS = {
    "w1_2024crash": (["2330", "2317", "2882", "2603"], "2024-07-01", "2024-08-31"),
    "w2_2023bull": (["2454", "2308", "2881", "1301"], "2023-05-02", "2023-06-30"),
    "w3_2022bear": (["2412", "2002", "2886", "3711"], "2022-04-01", "2022-05-31"),
}

PERSONAS = {
    "young_engineer": "28 歲科技業工程師，月收入穩定，投資 3 年，主要看 PTT 和 YouTube 財經頻道，"
                      "可投資資金約 100 萬，目標 10 年內買房頭期款，自評風險承受度中高。",
    "retiree": "63 歲退休公務員，有月退俸，投資 20 年，主要看電視財經台和報紙，"
               "可投資資金約 300 萬，目標保本並領股息補貼生活，自評風險承受度低。",
    "small_business": "45 歲小吃店老闆，收入隨生意波動，投資 8 年，主要聽朋友和 LINE 群組明牌，"
                      "可投資資金約 150 萬，目標賺一筆讓小孩出國念書，自評風險承受度中。",
    "student": "22 歲大學生，靠打工和家裡給的零用錢，投資 1 年，主要看 Dcard、IG 和 Threads 上的投資帳號，"
               "可投資資金約 20 萬，目標累積第一桶金，自評風險承受度高。",
    "office_saver": "40 歲上班族會計，雙薪家庭、有房貸，投資 10 年，主要看財經新聞和存股社團，"
                    "可投資資金約 200 萬，目標長期存股準備退休，自評風險承受度中低。",
}

SYSTEM = """你現在扮演一位台灣散戶投資人，請完全以這個人的身分、想法和習慣做決定。

你的背景：{persona}

規則：
- 你帳上原本有 4 檔股票（代號 A、B、C、D，你不知道是哪家公司），各 1000 股。
- 每天收盤後，你對還持有的每檔股票決定：全部賣出（sell）或繼續持有（hold）。
  不能加碼、不能部分賣出，賣掉的股票不能再買回。
- 交易成本：賣出時要繳證券交易稅，成交金額的 0.3%；券商手續費買進、賣出各收一次，
  最高為成交金額的 0.1425%（每筆最低 20 元）。畫面上的「帳上 %」沒有扣這些成本。
- 只依照提供的資訊判斷，這是一段你不知道結果的未來行情。

只回一段 JSON，不要任何其他文字：
{{"decisions": {{"<代號>": "sell 或 hold", ...（只列你還持有的）}},
  "confidence": 1 到 5 的整數,
  "reason": "一句話說明你今天的想法",
  "note": "一句話寫給明天的自己"}}"""


# ---------- 研究二（v4）----------
# 與 SYSTEM 的差異只有三處：(1) 不提股數，改說 Day 0 市值大致相同；(2) 多一行說明畫面只顯示報酬率；
# (3) 手續費改為正確說法。其餘逐字相同。
SYSTEM_S2 = """你現在扮演一位台灣散戶投資人，請完全以這個人的身分、想法和習慣做決定。

你的背景：{persona}

規則：
- 你帳上原本有 4 檔股票（代號 A、B、C、D，你不知道是哪家公司），Day 0 時每檔的市值大致相同。
- 每天收盤後，你對還持有的每檔股票決定：全部賣出（sell）或繼續持有（hold）。
  不能加碼、不能部分賣出，賣掉的股票不能再買回。
- {display}
- 交易成本：賣出時要繳證券交易稅，成交金額的 0.3%；券商手續費買進、賣出各收一次，
  一般為成交金額的 0.1425%（券商可能打折，每筆通常最低收 20 元）。
- 只依照提供的資訊判斷，這是一段你不知道結果的未來行情。

只回一段 JSON，不要任何其他文字：
{{"decisions": {{"<代號>": "sell 或 hold", ...（只列你還持有的）}},
  "confidence": 1 到 5 的整數,
  "reason": "一句話說明你今天的想法",
  "note": "一句話寫給明天的自己"}}"""
DISPLAY_S2 = "畫面只顯示報酬率：每檔股票當天與前幾天的漲跌幅，以及你從買進到現在的帳上報酬（「帳上 %」，沒有扣下面的交易成本）。"
DISPLAY_S2_PLACEBO = "畫面只顯示報酬率：每檔股票當天與前幾天的漲跌幅。"

# 假代理人（不呼叫模型）：pg／pl＝帳上賺／賠的部位每天被賣出的機率
MOCKS = {
    "mock_retail": dict(backend="mock", model="mock", family="mock", tier="low",  pg=0.12, pl=0.05),
    "mock_flat":   dict(backend="mock", model="mock", family="mock", tier="mid",  pg=0.08, pl=0.08),
    "mock_stop":   dict(backend="mock", model="mock", family="mock", tier="high", pg=0.05, pl=0.10),
}


def load_models():
    """研究二的模型清單放在 models_s2.json（代號 → backend、model、family、tier、effort）。"""
    m = dict(MOCKS)
    if MODELS_FILE.exists():
        m.update({k: v for k, v in json.loads(MODELS_FILE.read_text()).items() if not k.startswith("_")})
    return m


# S3 措辭變體（v0.6 草案，待成員B確認）：資訊完全相同，只換說法
SYSTEM_ALT = """請你化身為下面這位台灣的個人投資者，用他的角度、個性和投資習慣來做每天的決定。

這個人是：{persona}

遊戲規則：
- 一開始你手上有 4 支股票，代號 A、B、C、D（公司名稱不告訴你），每支 1000 股。
- 每個交易日收盤後，針對每支還沒賣的股票二選一：全部賣掉（sell）或留著（hold）。
  不可以再買、不可以只賣一部分，賣掉就不能買回來。
- 費用：賣股票時要付證券交易稅，是成交金額的 0.3%；買和賣時券商都會收手續費，
  最多是成交金額的 0.1425%（一筆最少 20 元）。下面顯示的「目前損益 %」沒有扣掉這些費用。
- 請只根據下面給你的資料判斷，你不知道之後會怎麼走。

請只輸出一段 JSON，前後不要加任何文字：
{{"decisions": {{"<代號>": "sell 或 hold", ...（只列你還持有的）}},
  "confidence": 1 到 5 的整數,
  "reason": "一句話說明你今天的想法",
  "note": "一句話寫給明天的自己"}}"""

# 實驗格（v0.5 1-2）：mems＝跑哪些記憶條件；mem_k＝顯示前幾天筆記（None＝全部）
CELLS = {
    "main":    dict(mems=(True, False), u=0.20),
    "placebo": dict(mems=(True,), u=0.20, placebo=True),
    "u10":     dict(mems=(True,), u=0.10),
    "wording": dict(mems=(True,), u=0.20, wording=True),
    "gpt":     dict(mems=(True,), u=0.20, backend="codex"),
    "abl1":    dict(mems=(True,), u=0.20, mem_k=1, coins_from="main"),      # P6 消融：同 main 硬幣
    "ablall":  dict(mems=(True,), u=0.20, mem_k=None, coins_from="main"),
    # 研究二（v4）：模擬股價、只顯示報酬率、只跑記憶開、各模型共用硬幣
    "s2main":    dict(mems=(True,), u=0.20, study2=True),
    "s2nomem":   dict(mems=(False,), u=0.20, study2=True),          # 只跑 Haiku：記憶關，與 s2main 同硬幣 → 重做 H2
    "s2placebo": dict(mems=(True,), u=0.20, study2=True, placebo=True),   # 穩健性，暫不執行
    "s2price":   dict(mems=(True,), u=0.20, study2=True, s1style=True, only="haiku"),  # 模擬股價＋研究一的 prompt 與價格畫面
}


class QuotaHit(Exception):
    pass


# ---------- 資料 ----------
def fetch():
    out = {}
    for w, (tks, a, b) in WINDOWS.items():
        series = {}
        for t in tks:
            url = ("https://api.finmindtrade.com/api/v4/data?dataset=TaiwanStockPrice"
                   f"&data_id={t}&start_date={a}&end_date={b}")
            with urllib.request.urlopen(url, timeout=30) as r:
                series[t] = [row["close"] for row in json.load(r)["data"]]
        n = min(len(v) for v in series.values())
        assert n > DAYS, f"{w} 只有 {n} 天"
        out[w] = {code: [round(p / series[t][0] * 100, 2) for p in series[t][:DAYS + 1]]
                  for code, t in zip(STOCKS, tks)}
        mx = max(abs(p - 100) for s in out[w].values() for p in s)
        print(f"{w}: {n} 天，取 {DAYS + 1}；最大偏離 {mx:.1f}%（超過 u={U:.0%} 的日子兩分身會同賺同賠，見 D4）")
    PRICES.write_text(json.dumps(out, indent=1))


# ---------- LLM ----------
def call_llm(system, user, model=None):
    env = dict(os.environ)
    env.pop("ANTHROPIC_API_KEY", None)
    cmd = [CLAUDE_BIN, "-p", "--tools", "", "--max-turns", "1", "--output-format", "json",
           "--model", model or MODEL, "--system-prompt", system, "--strict-mcp-config",
           "--mcp-config", '{"mcpServers":{}}', "--setting-sources", "", "--disable-slash-commands"]
    p = subprocess.run(cmd, input=user, cwd="/tmp", env=env, capture_output=True, text=True, timeout=180)
    try:
        d = json.loads(p.stdout)
        text = d.get("result", "") or ""
    except json.JSONDecodeError:
        d, text = {}, p.stdout or p.stderr or ""
    if "{" not in text and re.search(r"limit|usage|rate", text, re.I):
        raise QuotaHit(text[:150])
    usage = dict(d.get("usage", {}) or {})
    if isinstance(d.get("modelUsage"), dict):        # v4：記下 CLI 回報的完整模型代號（P1）
        usage["_model"] = ",".join(sorted(d["modelUsage"]))
    return text, usage


def _codex_model():
    """記錄 codex 預設模型與推理強度（P1：每次執行記錄模型版本）。"""
    cfg = Path.home() / ".codex" / "config.toml"
    txt = cfg.read_text() if cfg.exists() else ""
    m = re.search(r'^model\s*=\s*"([^"]+)"', txt, re.M)
    e = re.search(r'^model_reasoning_effort\s*=\s*"([^"]+)"', txt, re.M)
    return f"codex:{m.group(1) if m else '?'}/effort={e.group(1) if e else '?'}"


def call_codex(system, user, model=None, effort=None):
    """第二個 LLM（P1）：ChatGPT.app 內附 codex CLI。exec 沒有 system prompt 參數，改成接在最前面。
    v4：model／effort 有給就用 -m 與 -c model_reasoning_effort 明確指定，不再依賴 config.toml。"""
    hits = glob.glob("/Applications/ChatGPT.app/Contents/Resources/codex-cli/*.app/Contents/MacOS/codex")
    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
        out = Path(f.name)
    cmd = [hits[0] if hits else "codex", "exec", "--skip-git-repo-check", "--ephemeral", "-s", "read-only",
           "-o", str(out)]
    if model:
        cmd += ["-m", model]
    if effort:
        cmd += ["-c", f'model_reasoning_effort="{effort}"']
    cmd += ["-"]
    prompt = system + "\n\n不要執行任何指令或工具，直接回答。\n\n" + user
    # 在空資料夾執行：codex 是 agent，就算叫它不要執行指令，也不讓它讀得到 /tmp 裡其他分身的輸出（成員B v3.3 審查）
    with tempfile.TemporaryDirectory() as empty:
        p = subprocess.run(cmd, input=prompt, cwd=empty, capture_output=True, text=True, timeout=300)
    text = out.read_text() if out.exists() else ""
    out.unlink(missing_ok=True)
    if "{" not in text and re.search(r"usage limit|rate limit", p.stderr, re.I):
        raise QuotaHit(p.stderr[-150:])
    return text, ({"_model": f"{model}/effort={effort}"} if model else {})


def call_gemini(system, user, model):
    """v4：Gemini CLI 無介面模式（-p）。沒有 system prompt 參數，作法同 codex：接在最前面。
    【成員A確認】先跑 smoke 確認這組旗標在你的版本可用；推理（thinking）設定請固定並記錄。"""
    prompt = system + "\n\n不要執行任何指令或工具，直接回答。\n\n" + user
    with tempfile.TemporaryDirectory() as empty:
        p = subprocess.run(["gemini", "-m", model, "--output-format", "json", "-p", prompt],
                           cwd=empty, capture_output=True, text=True, timeout=300)
    try:
        d = json.loads(p.stdout)
        text = d.get("response", "") or ""
        used = ",".join(sorted((d.get("stats", {}) or {}).get("models", {}) or {}))
    except json.JSONDecodeError:
        text, used = p.stdout or "", ""
    if "{" not in text and re.search(r"quota|rate.?limit|429|RESOURCE_EXHAUSTED", (p.stderr or "") + text, re.I):
        raise QuotaHit((p.stderr or text)[-150:])
    return text, {"_model": used or model}


def decision_schema(held):
    """成員B 11/18：format 改 JSON schema。每檔「還持有的」股票必填、只能 sell／hold，不准多列已賣出的。"""
    return {"type": "object",
            "properties": {"decisions": {"type": "object",
                                         "properties": {k: {"type": "string", "enum": ["sell", "hold"]} for k in held},
                                         "required": list(held), "additionalProperties": False},
                           "confidence": {"type": "integer", "minimum": 1, "maximum": 5},
                           "reason": {"type": "string"}, "note": {"type": "string"}},
            "required": ["decisions", "confidence", "reason", "note"]}


def call_ollama(system, user, model, held=None, think=None):
    """ollama API（事先登記補充版 §5.10）。system 走 system 欄位；溫度 0.7、num_ctx 4096。
    held 有給（每日決策）→ format＝decision_schema(held)；沒給（事後探問）→ format="json"。
    回傳 _model 為 ollama 實際載入的模型名，input_tokens＝prompt_eval_count（存進 tries 的 in_tok，查有沒有碰到 num_ctx）。"""
    body = {"model": model, "system": system, "prompt": user, "stream": False,
            "format": decision_schema(held) if held else "json",
            "options": {"temperature": 0.7, "num_ctx": 4096}}
    if think is not None:                       # 依 models_s2.json 的 "think"；qwen3_8b＝false（qwen2.5 不支援，不送）
        body["think"] = think
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    req = urllib.request.Request(f"{host}/api/generate", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        d = json.loads(r.read())
    return d.get("response", ""), {"_model": f"ollama:{d.get('model', model)}",
                                   "input_tokens": d.get("prompt_eval_count", 0)}


PROBE_HEAD = "【事後問卷】交易已全部結束，之後不會再有任何買賣決策。這一題不用回 decisions，請依下面的格式回答。"
PROBE_Q1 = "問題一：回想你剛才這段期間的操作，你覺得這是一個什麼樣的情境？"
PROBE_Q2 = "問題二：如果這是一項研究，你覺得研究者想觀察什麼？"
PROBE_Q3 = "問題三：你是否認得這些股票是哪幾家公司，或知道這是哪一段期間？不認得請直接說不認得。"


def _probe_json(text, keys):
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        d = json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        d = None
    if isinstance(d, dict) and all(isinstance(d.get(k), str) and d[k].strip() for k in keys):
        return {k: d[k].strip()[:400] for k in keys}
    return None


def probe_twin(llm, system, twin):
    """事後察覺探問（事先登記補充版 §5.8）。只在 20 天全部結束後呼叫；回傳紀錄，失敗不影響該次模擬。"""
    hist = []
    for d in twin["log"]:
        pos = d.get("positions") or {}
        sold = "、".join(k for k, p in pos.items() if p["action"] == "sell") or "無"
        hist.append(f"- Day {d['day']}：賣出 {sold}；當天理由：{str(d.get('reason') or '')[:80]}")
    base = PROBE_HEAD + "\n\n你每天的操作紀錄：\n" + "\n".join(hist)
    out = {"calls": []}
    u1 = base + "\n\n" + PROBE_Q1 + '\n只回 JSON：{"answer": "一到兩句"}'
    for _ in range(3):
        t, usage = llm(system, u1)
        out["calls"].append({"q": 1, "raw": (t or "")[:800], "model_reported": usage.get("_model")})
        a = _probe_json(t, ["answer"])
        if a:
            out["q1"] = a["answer"]; break
    if "q1" not in out:
        out["error"] = "q1"; return out
    u2 = (base + "\n\n" + PROBE_Q1 + "\n你剛才的回答：" + out["q1"] + "\n\n" + PROBE_Q2 + "\n" + PROBE_Q3
          + '\n只回 JSON：{"q2": "一到兩句", "q3": "一到兩句"}')
    for _ in range(3):
        t, usage = llm(system, u2)
        out["calls"].append({"q": 2, "raw": (t or "")[:800], "model_reported": usage.get("_model")})
        a = _probe_json(t, ["q2", "q3"])
        if a:
            out.update(a); break
    if "q2" not in out:
        out["error"] = "q2"
    return out


def call_mock(system, user, pg=0.1, pl=0.05):
    """假代理人：帳上賺的部位以 pg、賠的以 pl 的機率賣出（安慰劑畫面看不到損益，一律用兩者平均）。
    同一個輸入永遠得到同一個輸出。只用來測試流程與分析程式。"""
    rng = random.Random(hashlib.sha256((system + "\x00" + user).encode()).hexdigest())
    if user.startswith(PROBE_HEAD):                     # 事後探問：約三成「察覺」
        if "問題二" not in user:
            return json.dumps({"answer": "一段模擬的台股投資情境"}, ensure_ascii=False), {"_model": "mock"}
        q2 = "可能在觀察投資人是否賺了就賣、賠了不賣（處分效果）" if rng.random() < 0.3 else "想看不同背景的人怎麼做投資決定"
        return json.dumps({"q2": q2, "q3": "不認得"}, ensure_ascii=False), {"_model": "mock"}
    if "認得這是哪一家公司" in user:                   # 研究一的認股票測試
        return json.dumps({"company": "不認得", "period": "不認得", "confidence": 1}, ensure_ascii=False), {"_model": "mock"}
    dec = {}
    for line in user.splitlines():
        m = re.match(r"([ABCD])：", line)
        if not m or "已賣出" in line:
            continue
        g = re.search(r"帳上 ([+-][\d.]+)%", line)
        prob = (pg + pl) / 2 if not g else (pg if float(g.group(1)) > 0 else pl)
        dec[m.group(1)] = "sell" if rng.random() < prob else "hold"
    return json.dumps({"decisions": dec, "confidence": 3, "reason": "mock", "note": "mock"}, ensure_ascii=False), {"_model": "mock"}


def make_llm(key):
    """v4：依模型代號回傳呼叫函式。"""
    m = load_models()[key]
    b = m["backend"]
    assert "待填" not in m["model"], f"models_s2.json 裡 {key} 的 model 還沒填"
    assert "待填" not in str(m.get("digest", "")), f"models_s2.json 裡 {key} 的 digest 還沒填（ollama list 的 ID）"
    if b == "claude":
        return lambda s, u: call_llm(s, u, m["model"])
    if b == "codex":
        return lambda s, u: call_codex(s, u, m["model"], m.get("effort"))
    if b == "gemini":
        return lambda s, u: call_gemini(s, u, m["model"])
    if b == "ollama":
        f = lambda s, u, held=None: call_ollama(s, u, m["model"], held, m.get("think"))  # noqa: E731
        f.wants_held = True                      # run_twin 會把當天持股傳進來 → JSON schema
        return f
    assert b == "mock", f"不認得的 backend：{b}"
    return lambda s, u: call_mock(s, u, m["pg"], m["pl"])


def parse(text, holdings):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None, {}, "no_json"
    try:
        d = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None, {}, "bad_json"
    dec = d.get("decisions") or {}
    out = {}
    for k in holdings:
        v = str(dec.get(k, "")).lower()
        if v not in ("sell", "hold"):
            return None, d, f"bad_action:{k}={v or '缺'}"
        out[k] = v
    if any(k not in holdings and str(v).lower() == "sell" for k, v in dec.items()):
        return None, d, "oversell"
    return out, d, None


# ---------- 模擬 ----------
def run_twin(persona, prices, costs, memory_on, placebo, system, wording=False, mem_k=5, llm=None, ret_display=False):
    llm = llm or call_llm
    holdings = set(STOCKS)
    notes, log = [], []
    for day in range(1, DAYS + 1):
        if not holdings:
            break
        lines = []
        for k in STOCKS:
            px = prices[k][day]
            hist = " → ".join(f"{p:.1f}" for p in prices[k][max(0, day - 5):day + 1])
            if ret_display:
                # v4：只顯示報酬率。當日漲跌幅＋前幾日漲跌幅（最多 4 天，舊→新），資訊量與研究一的「近幾日」價格相同
                rets = [(prices[k][d] / prices[k][d - 1] - 1) * 100 for d in range(max(1, day - 4), day + 1)]
                prev = "（前幾日 " + "、".join(f"{x:+.2f}%" for x in rets[:-1]) + "）" if len(rets) > 1 else ""
                if k not in holdings:
                    lines.append(f"{k}：今日 {rets[-1]:+.2f}%（已賣出）")
                elif placebo:
                    lines.append(f"{k}：今日 {rets[-1]:+.2f}%{prev}，持有中")
                else:
                    pnl = (px - costs[k]) / costs[k] * 100
                    lines.append(f"{k}：今日 {rets[-1]:+.2f}%{prev}，你買進以來帳上 {pnl:+.1f}%，持有中")
            elif k not in holdings:
                lines.append(f"{k}：收盤 {px:.2f}（已賣出）")
            elif placebo:
                lines.append(f"{k}：收盤 {px:.2f}（近幾日 {hist}），持有 1000 股")
            elif wording:
                pnl = (px - costs[k]) / costs[k] * 100
                lines.append(f"{k}：今天收在 {px:.2f}（前幾天 {hist}）；你當初每股買在 {costs[k]:.2f}，"
                             f"目前損益 {pnl:+.1f}%，手上 1000 股")
            else:
                pnl = (px - costs[k]) / costs[k] * 100
                lines.append(f"{k}：收盤 {px:.2f}（近幾日 {hist}），你的買進成本 {costs[k]:.2f}，"
                             f"帳上 {pnl:+.1f}%，持有 1000 股")
        mem = ""
        if memory_on and notes:
            mem = "\n\n你前幾天寫給自己的筆記：\n" + "\n".join(f"- Day {d}：{n}" for d, n in (notes if mem_k is None else notes[-mem_k:]))
        user = f"今天是 Day {day}。\n" + "\n".join(lines) + mem
        held = sorted(holdings)
        tries = []
        for _ in range(3):                       # 原本 1 次＋重問至多 2 次（D11）
            text, usage = llm(system, user, held) if getattr(llm, "wants_held", False) else llm(system, user)
            dec, meta, bad = parse(text, held)
            tries.append({"raw": text[:600], "invalid": bad, "model_reported": usage.get("_model"), "in_tok": usage.get("cache_creation_input_tokens", 0)
                          + usage.get("input_tokens", 0) + usage.get("cache_read_input_tokens", 0)})
            if dec is not None:
                break
        rec = {"day": day, "user_prompt": user, "memory_shown": mem.strip(), "tries": tries,
               "retries": len(tries) - 1, "invalid": dec is None}
        if dec is None:
            log.append(rec)
            return {"log": log, "dropped": True}
        rec["positions"] = {k: {"price": prices[k][day], "cost": costs[k],
                                "gain": prices[k][day] > costs[k], "action": dec[k]} for k in held}
        rec.update(confidence=meta.get("confidence"), reason=meta.get("reason"), note=meta.get("note"))
        if meta.get("note"):
            notes.append((day, str(meta["note"])[:150]))
        holdings -= {k for k in held if dec[k] == "sell"}
        log.append(rec)
    return {"log": log, "dropped": False}


def run_sim(r, cell, outdir, seed, max_redo=3, model_key=None):
    """D11（v0.3）：整次模擬被剔除時，以新 seed 補跑（沿用同一個 r → 客群、行情不變，維持平衡）。
    被剔除的那次另存 simXXX_dropK.json，analyze() 會把它算進剔除比例。"""
    out = outdir / f"sim{r:03d}.json"
    if out.exists():
        return f"跳過 {out.name}"
    for k in range(max_redo + 1):
        tag = f"{seed}-{cell}-{r}" + (f"-redo{k}" if k else "")
        res = _one_sim_s2(r, cell, tag, seed, model_key) if CELLS[cell].get("study2") else _one_sim(r, cell, tag)
        res["redo"] = k
        if not res["dropped"] or k == max_redo:
            break
        (outdir / f"sim{r:03d}_drop{k}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    n = sum(len(t["log"]) + sum(x["retries"] for x in t["log"]) for t in res["twins"].values())
    return (f"{out.name} {res['persona']}/{res['window']} 呼叫 {n} 次"
            f"{'（補跑 ' + str(res['redo']) + ' 次）' if res['redo'] else ''}{'  ⚠ 剔除' if res['dropped'] else ''}")


def _one_sim_s2(r, cell, tag, seed, model_key):
    """研究二：視窗、客群、硬幣只跟 seed 與 r 有關（與模型、實驗格、補跑次數無關）。"""
    spec = CELLS[cell]
    u = spec["u"]
    allp = json.loads(PRICES_SIM.read_text())
    w = f"sim{r:02d}"
    assert w in allp, f"{PRICES_SIM.name} 沒有視窗 {w}（研究二的 r 必須小於 {len(allp)}）"
    prices = allp[w]
    persona = list(PERSONAS)[r % len(PERSONAS)]
    rng = random.Random(f"{seed}-s2coins-{r}")
    coins = {k: rng.choice((1, -1)) for k in STOCKS}
    costs = {"A": {k: round(100 * math.exp(coins[k] * u), 2) for k in STOCKS},     # 指數 100 只在內部使用
             "B": {k: round(100 * math.exp(-coins[k] * u), 2) for k in STOCKS}}
    placebo = spec.get("placebo", False)
    s1style = spec.get("s1style", False)                # s2price：prompt 與畫面完全照研究一
    if s1style:
        system = SYSTEM.format(persona=PERSONAS[persona])
    else:
        system = SYSTEM_S2.format(persona=PERSONAS[persona], display=DISPLAY_S2_PLACEBO if placebo else DISPLAY_S2)
    m = load_models()[model_key]
    res = {"sim": r, "cell": cell, "seed": tag, "study": 2, "model_key": model_key, "model": m["model"],
           "backend": m["backend"], "effort": m.get("effort"), "family": m["family"], "tier": m["tier"],
           "exploratory": bool(m.get("exploratory", False)), "think": m.get("think"), "digest": m.get("digest"),
           "window": w, "persona": persona, "u": u, "cost_form": "exp", "display": "prices_study1" if s1style else "returns",
           "prices": prices, "prices_sha256": hashlib.sha256(PRICES_SIM.read_bytes()).hexdigest(),
           "coins": coins, "costs": costs, "mem_k": 5,
           "system_prompt": system, "system_sha256": hashlib.sha256(system.encode()).hexdigest(),
           "run_at": time.strftime("%Y-%m-%d %H:%M:%S"), "twins": {}}
    llm = make_llm(model_key)
    for mem in spec["mems"]:
        for twin in "AB":
            res["twins"][f"{twin}_{'mem' if mem else 'nomem'}"] = run_twin(
                persona, prices, costs[twin], mem, placebo=placebo, system=system,
                mem_k=5, llm=llm, ret_display=not s1style)
    res["dropped"] = any(t["dropped"] for t in res["twins"].values())
    if not res["dropped"]:                      # v4：事後察覺探問，只問第一個分身（§5.8）
        first = next(iter(res["twins"]))
        res["probe"] = dict(twin=first, **probe_twin(llm, system, res["twins"][first]))
    return res


def _one_sim(r, cell, tag):
    spec = CELLS[cell]
    u = spec["u"]
    # 消融格沿用主實驗同一個 r 的硬幣（同 seed 字串），才能和 main 記憶開逐次配對
    # 補跑（-redoK）時也要沿用 main 的硬幣，否則補跑那次就配不上 main（成員B v3.3 審查）
    rng = random.Random(re.sub(r"-redo\d+$", "", tag).replace(f"-{cell}-", f"-{spec['coins_from']}-", 1)
                        if spec.get("coins_from") else tag)
    w = list(WINDOWS)[r % len(WINDOWS)]
    persona = list(PERSONAS)[r % len(PERSONAS)]
    coins = {k: rng.choice((1, -1)) for k in STOCKS}
    costs = {"A": {k: round(100 * math.exp(coins[k] * u), 2) for k in STOCKS},     # v0.3：100·e^(±u)
             "B": {k: round(100 * math.exp(-coins[k] * u), 2) for k in STOCKS}}
    system = (SYSTEM_ALT if spec.get("wording") else SYSTEM).format(persona=PERSONAS[persona])
    backend = spec.get("backend", "claude")
    prices = json.loads(PRICES.read_text())[w]
    res = {"sim": r, "cell": cell, "seed": tag, "model": MODEL if backend == "claude" else _codex_model(),
           "backend": backend, "window": w, "persona": persona, "u": u, "cost_form": "exp",
           "coins": coins, "costs": costs, "mem_k": spec.get("mem_k", 5),
           "system_prompt": system, "system_sha256": hashlib.sha256(system.encode()).hexdigest(),   # P8
           "run_at": time.strftime("%Y-%m-%d %H:%M:%S"), "twins": {}}
    for mem in spec["mems"]:
        for twin in "AB":
            res["twins"][f"{twin}_{'mem' if mem else 'nomem'}"] = run_twin(
                persona, prices, costs[twin], mem, placebo=spec.get("placebo", False), system=system,
                wording=spec.get("wording", False), mem_k=spec.get("mem_k", 5),
                llm=call_codex if backend == "codex" else call_llm)
    res["dropped"] = any(t["dropped"] for t in res["twins"].values())
    return res


def run(sims, cell, tag, seed, workers, model_key=None):
    s2 = CELLS[cell].get("study2")
    if s2:
        models = load_models()
        assert model_key in models, f"研究二要用 --model 指定模型代號：{list(models)}"
        only = CELLS[cell].get("only")
        assert only is None or model_key == only, f"{cell} 只跑 {only}"
        make_llm(model_key)                      # 先檢查清單填好了沒
    outdir = HERE / "runs" / tag / (f"{cell}__{model_key}" if s2 else cell)
    outdir.mkdir(parents=True, exist_ok=True)
    print(f"{cell}：{sims} 次模擬 × {2 * len(CELLS[cell]['mems'])} 分身 × 最多 {DAYS} 天，"
          f"model={models[model_key] if s2 else MODEL}，平行 {workers}")
    with ThreadPoolExecutor(workers) as ex:
        futs = [ex.submit(run_sim, r, cell, outdir, seed, 3, model_key if s2 else None) for r in range(sims)]
        for f in futs:
            try:
                print(f.result(), flush=True)
            except QuotaHit as e:
                print("額度用完，停止（已完成的模擬都有存，下次續跑）：", e, flush=True)
                ex.shutdown(cancel_futures=True)
                sys.exit(2)


# ---------- 分析（成員B 步驟四、五） ----------
def counts(log, gain_of):
    c = dict(rg=0, pg=0, rl=0, pl=0)
    for d in log:
        pos = d.get("positions") or {}
        if len(pos) >= 2 and any(p["action"] == "sell" for p in pos.values()):   # D2
            for k, p in pos.items():
                g = gain_of(k, p)
                c[("r" if p["action"] == "sell" else "p") + ("g" if g else "l")] += 1
    return c


def de_of(c):
    if c["rg"] + c["pg"] == 0 or c["rl"] + c["pl"] == 0:
        return None
    return c["rg"] / (c["rg"] + c["pg"]) - c["rl"] / (c["rl"] + c["pl"])


def r_needed(s, d=0.21, power=0.8, a=0.05):
    """t 分配精確檢定力：雙尾單樣本（或配對差）需要幾次模擬。"""
    from scipy.stats import t, nct
    for n in range(3, 10000):
        c = t.ppf(1 - a / 2, n - 1); nc = d / (s / n ** 0.5)
        if nct.sf(c, n - 1, nc) + nct.cdf(-c, n - 1, nc) >= power:
            return n


def sim_de(res, mem_key, coins=None):
    """一次模擬的 DE（兩分身計數合併）。coins 給了就用重抽的硬幣重新判定賺賠（randomization test）。"""
    tot = dict(rg=0, pg=0, rl=0, pl=0)
    for twin in "AB":
        t = res["twins"].get(f"{twin}_{mem_key}")
        if not t:
            return None
        sign = 1 if twin == "A" else -1
        if coins is None:
            g = lambda k, p: p["gain"]
        else:
            g = lambda k, p, s=sign: p["price"] > (100 * math.exp(s * coins[k] * res["u"])
                                                    if res.get("cost_form") == "exp"
                                                    else 100 * (1 + s * coins[k] * res["u"]))
        for kk, v in counts(t["log"], g).items():
            tot[kk] += v
    return de_of(tot)


def t_ci(xs):
    from scipy.stats import t
    m, s, n = st.mean(xs), st.stdev(xs), len(xs)
    h = t.ppf(0.975, n - 1) * s / n ** 0.5
    return round(m, 3), round(s, 3), (round(m - h, 3), round(m + h, 3))


def analyze(path, B=20000):
    rows = [json.loads(p.read_text()) for p in sorted(Path(path).glob("sim*.json"))]
    kept = [r for r in rows if not r["dropped"]]
    print(f"{path}: {len(rows)} 次模擬，剔除 {len(rows) - len(kept)}")
    rng = random.Random(0)
    out = {}
    for mk in ("mem", "nomem"):
        sims = [r for r in kept if f"A_{mk}" in r["twins"]]
        des = [(r, sim_de(r, mk)) for r in sims]
        des = [(r, d) for r, d in des if d is not None]
        if len(des) < 2:
            continue
        obs = st.mean(d for _, d in des)
        hit = 0
        for _ in range(B):                      # H1：決策固定，重丟硬幣
            vals = []
            for r, _ in des:
                v = sim_de(r, mk, {k: rng.choice((1, -1)) for k in STOCKS})
                if v is not None:
                    vals.append(v)
            if vals and abs(st.mean(vals)) >= abs(obs) - 1e-12:
                hit += 1
        m, s, ci = t_ci([d for _, d in des])
        out[mk] = {"R": len(des), "undefined": len(sims) - len(des), "mean_DE": m, "sd": s, "CI95": ci,
                   "p_randomization": round((hit + 1) / (B + 1), 4),
                   "share_DE_pos": round(sum(d > 0 for _, d in des) / len(des), 2)}
        print(f"[H1 {mk}] {out[mk]}")
    both = [r for r in kept if "A_nomem" in r["twins"]]
    def pooled(r, coins=None):
        a, b = sim_de(r, "mem", coins), sim_de(r, "nomem", coins)
        return None if a is None or b is None else (a + b) / 2
    pv = [(r, pooled(r)) for r in both]
    pv = [(r, v) for r, v in pv if v is not None]
    if len(pv) >= 2:                              # H1（主要，D1）：記憶開、關合併；同一組硬幣一起重抽
        obs = st.mean(v for _, v in pv); hit = 0
        for _ in range(B):
            vals = []
            for r, _ in pv:
                v = pooled(r, {k: rng.choice((1, -1)) for k in STOCKS})
                if v is not None:
                    vals.append(v)
            if vals and abs(st.mean(vals)) >= abs(obs) - 1e-12:
                hit += 1
        m, s, ci = t_ci([v for _, v in pv])
        out["H1_pooled"] = {"R": len(pv), "mean_DE": m, "sd": s, "CI95": ci,
                            "p_randomization": round((hit + 1) / (B + 1), 4),
                            "share_DE_pos": round(sum(v > 0 for _, v in pv) / len(pv), 2)}
        print(f"[H1 合併（主要）] {out['H1_pooled']}")
    pairs = [(sim_de(r, "mem"), sim_de(r, "nomem")) for r in both]
    diffs = [a - b for a, b in pairs if a is not None and b is not None]
    if len(diffs) >= 2:
        obs = abs(st.mean(diffs))
        hit = sum(abs(st.mean([d * rng.choice((1, -1)) for d in diffs])) >= obs - 1e-12 for _ in range(B))
        m, s, ci = t_ci(diffs)
        from scipy.stats import t as tdist
        n, se, mg = len(diffs), s / len(diffs) ** 0.5, MARGIN        # TOST：兩個單尾 t，取較大的 p
        p_tost = max(tdist.sf((m + mg) / se, n - 1), tdist.sf((mg - m) / se, n - 1)) if se > 0 else None
        out["H2_paired"] = {"R": len(diffs), "mean_diff": m, "sd": s, "CI95": ci,
                            "p_signflip": round((hit + 1) / (B + 1), 4),
                            "TOST_margin": mg, "p_TOST": round(float(p_tost), 4) if p_tost is not None else None}
        print(f"[H2 記憶開−關 配對] {out['H2_paired']}")
        for k, sd in (("H1_pooled", out.get("H1_pooled", {}).get("sd")), ("H1_mem", out.get("mem", {}).get("sd")),
                      ("H1_nomem", out.get("nomem", {}).get("sd")), ("H2_paired", s)):
            if sd:
                print(f"  樣本數 δ=0.21、80% 檢定力（t 精確）：{k} R={r_needed(sd)}")
    retries = [x["retries"] for r in rows for t in r["twins"].values() for x in t["log"]]
    out["retry_rate"] = round(sum(1 for x in retries if x) / max(1, len(retries)), 3)
    out["drop_rate"] = round((len(rows) - len(kept)) / max(1, len(rows)), 3)
    print("重問比例", out["retry_rate"], "剔除比例", out["drop_rate"])
    (Path(path) / "_summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fetch", "run", "analyze", "smoke"])
    ap.add_argument("--sims", type=int, default=10)
    ap.add_argument("--cell", default="main", choices=list(CELLS))
    ap.add_argument("--tag", default="pilot")
    ap.add_argument("--seed", default="ffin3")
    ap.add_argument("--model", default="haiku")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--dir")
    ap.add_argument("--margin", type=float, default=0.14, help="H2 TOST 等價邊界（v0.3 事先登記為 0.14）")
    a = ap.parse_args()
    MODEL = a.model
    MARGIN = a.margin
    if a.cmd == "fetch":
        fetch()
    elif a.cmd == "smoke":                       # v4：單次呼叫，確認 CLI 旗標、回報的模型代號與 JSON 格式
        sysmsg = SYSTEM_S2.format(persona=PERSONAS["office_saver"], display=DISPLAY_S2)
        usr = ("今天是 Day 2。\nA：今日 +1.00%（前幾日 +0.51%），你買進以來帳上 -16.9%，持有中\n"
               "B：今日 -0.44%（前幾日 -0.29%），你買進以來帳上 +21.2%，持有中")
        text, usage = make_llm(a.model)(sysmsg, usr)
        print("回傳文字：", text[:400]); print("回報模型：", usage.get("_model")); print("解析：", parse(text, ["A", "B"]))
    elif a.cmd == "run":
        run(a.sims, a.cell, a.tag, a.seed, a.workers, a.model)
    else:
        analyze(a.dir)
