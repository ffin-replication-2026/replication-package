#!/bin/bash
# Codex 執行環境測試（27 號 §9 11/28 列；成員B 11/28 撰寫，AI 協助）
# 不是正式資料，不列入任何分析。測完把 codex_env_test_結果.txt 傳給成員B。
#
# 用法（在任何資料夾執行皆可）：
#   bash codex_env_test.sh test      # 三種狀態各呼叫 2 次，記錄 input_tokens；結束時自動把資料夾搬回原位
#   bash codex_env_test.sh move      # 成員B補記 §9 後，若判定要移開：兩個資料夾都搬到備份處
#   bash codex_env_test.sh check     # 開跑前、跑完後各執行一次：記錄版本、確認資料夾有沒有被自動裝回
#   bash codex_env_test.sh restore   # 全部跑完後，把備份搬回 ~/.codex-study2
set -euo pipefail

H="${HOME}/.codex-study2"
BK="${HOME}/codex-study2_移出備份_1128"
OUT="$(pwd)/codex_env_test_結果.txt"
SKILL="skills/.system"
PLUG="plugins/cache"
CODEX=$(ls /Applications/ChatGPT.app/Contents/Resources/codex-cli/*.app/Contents/MacOS/codex 2>/dev/null | head -1 || true)
CODEX="${CODEX:-codex}"
PROMPT="請只回覆 OK 兩個字，不要執行任何指令或工具。"

log() { echo "$*" | tee -a "$OUT"; }

state() {
  for d in "$SKILL" "$PLUG"; do
    if [ -e "$H/$d" ]; then log "  $d：存在（$(find "$H/$d" -type f | wc -l | tr -d ' ') 個檔）"; else log "  $d：不存在"; fi
  done
}

header() {
  log "===== $1　$(date '+%Y-%m-%d %H:%M:%S') ====="
  log "codex 路徑：$CODEX"
  log "codex --version：$("$CODEX" --version 2>&1 | head -1)"
  log "config.toml 最後修改：$(python3 -c 'import os,sys,time;print(time.strftime("%Y-%m-%d %H:%M:%S",time.localtime(os.path.getmtime(sys.argv[1]))))' "$H/config.toml" 2>/dev/null || echo '找不到')"
  log "config.toml sha256：$(shasum -a 256 "$H/config.toml" 2>/dev/null | cut -d' ' -f1)"
  state
}

move_out() {   # $1 = 相對路徑
  if [ -e "$H/$1" ]; then
    mkdir -p "$BK/$(dirname "$1")"
    [ -e "$BK/$1" ] && { echo "備份處已有 $BK/$1，為避免覆蓋先停止"; exit 1; }
    mv "$H/$1" "$BK/$1"
    log "  已搬出：$1 → $BK/$1"
  fi
}

move_back() {
  if [ -e "$BK/$1" ]; then
    if [ -e "$H/$1" ]; then
      log "  ⚠ $1 已被 Codex 自動裝回；備份保留在 $BK/$1，沒有覆蓋"
    else
      mkdir -p "$H/$(dirname "$1")"; mv "$BK/$1" "$H/$1"; log "  已搬回：$1"
    fi
  fi
}

call() {   # $1 = 狀態名稱，$2 = 第幾次
  local tmp empty
  tmp=$(mktemp -d); empty=$(mktemp -d)
  ( cd "$empty" && printf '%s' "$PROMPT" | CODEX_HOME="$H" "$CODEX" exec --skip-git-repo-check --ephemeral \
      -s read-only -m gpt-6-sol -c 'model_reasoning_effort="low"' --json - > "$tmp/out.jsonl" 2> "$tmp/err.txt" ) || true
  local tok
  tok=$(python3 - "$tmp/out.jsonl" <<'PY'
import json, sys
vals = []
def walk(x):
    if isinstance(x, dict):
        for k, v in x.items():
            if k in ("input_tokens", "cached_input_tokens"):
                vals.append(f"{k}={v}")
            walk(v)
    elif isinstance(x, list):
        for v in x: walk(v)
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    try: walk(json.loads(line))
    except Exception: pass
print("；".join(vals) if vals else "（輸出中找不到 input_tokens）")
PY
)
  log "  $1 第 $2 次：$tok"
  cp "$tmp/out.jsonl" "$(dirname "$OUT")/codex_env_test_raw_${1}_${2}.jsonl"
  rm -rf "$tmp" "$empty"
}

case "${1:-}" in
  test)
    [ -e "$BK/$SKILL" ] || [ -e "$BK/$PLUG" ] && { echo "備份處已有東西，請先確認或執行 restore"; exit 1; }
    trap 'log "（中斷，嘗試搬回）"; move_back "$SKILL"; move_back "$PLUG"' ERR INT
    header "測試開始"
    log "[狀態 1] 照現狀"
    call 1_照現狀 1; call 1_照現狀 2
    log "[狀態 2] 只移開 $SKILL"
    move_out "$SKILL"
    call 2_移開skill 1; call 2_移開skill 2
    log "  呼叫後檢查："; state
    log "[狀態 3] 兩個資料夾都移開"
    move_out "$PLUG"
    call 3_兩個都移開 1; call 3_兩個都移開 2
    log "  呼叫後檢查："; state
    log "[收尾] 搬回原位"
    move_back "$SKILL"; move_back "$PLUG"
    state
    log "測試結束。請把 $OUT 和同資料夾的 codex_env_test_raw_*.jsonl 傳給成員B。"
    ;;
  move)
    header "正式執行前搬開"
    move_out "$SKILL"; move_out "$PLUG"; state
    ;;
  check)
    header "檢查"
    ;;
  restore)
    header "全部跑完，搬回"
    move_back "$SKILL"; move_back "$PLUG"; state
    ;;
  *)
    echo "用法：bash codex_env_test.sh test|move|check|restore"; exit 1;;
esac
