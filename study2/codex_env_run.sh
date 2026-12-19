#!/bin/bash
# Codex 正式執行前後的環境處理（27 號 §9 11/30 列；成員B 11/30 撰寫，AI 協助）
# 取代 codex_env_test.sh 的 move／check／restore；變數一律加大括號，macOS 內建 bash 3.2 不必設 LC_ALL=C。
#
#   bash codex_env_run.sh check       # 每次開跑前、跑完後各一次：版本、config.toml、auth.json 時間、兩個資料夾的檔數與指紋
#   bash codex_env_run.sh plugins18   # 把正式資料夾的 plugins/cache 換回 11/28 備份的 18 個外掛（原本那份搬到 _被換下 資料夾，不刪）
set -euo pipefail

H="${HOME}/.codex-study2"
BK18="${HOME}/codex-study2_移出備份_1128/plugins/cache"
OUT="$(pwd)/codex_env_run_紀錄.txt"
CODEX=$(ls /Applications/ChatGPT.app/Contents/Resources/codex-cli/*.app/Contents/MacOS/codex 2>/dev/null | head -1 || true)
CODEX="${CODEX:-codex}"

log() { echo "$*" | tee -a "${OUT}"; }

mtime() { python3 -c 'import os,sys,time;print(time.strftime("%Y-%m-%d %H:%M:%S",time.localtime(os.path.getmtime(sys.argv[1]))))' "$1" 2>/dev/null || echo "找不到"; }

# 資料夾指紋：所有檔案的「相對路徑＋大小＋內容 sha256」排序後再取 sha256；內容一變，指紋就變
fingerprint() {
  python3 - "$1" <<'PY'
import hashlib, os, sys
root = sys.argv[1]
if not os.path.isdir(root):
    print("不存在"); sys.exit()
rows = []
for d, _, fs in os.walk(root):
    for f in fs:
        p = os.path.join(d, f)
        try:
            h = hashlib.sha256(open(p, "rb").read()).hexdigest()
            rows.append(f"{os.path.relpath(p, root)}\t{os.path.getsize(p)}\t{h}")
        except OSError:
            rows.append(f"{os.path.relpath(p, root)}\t?\t?")
rows.sort()
subs = sorted({r.split(os.sep)[0] for r in rows})
print(f"{len(rows)} 個檔；第一層 {len(subs)} 項；指紋 {hashlib.sha256(chr(10).join(rows).encode()).hexdigest()[:16]}")
PY
}

check() {
  log "===== ${1}　$(date '+%Y-%m-%d %H:%M:%S') ====="
  log "codex 路徑：${CODEX}"
  log "codex --version：$("${CODEX}" --version 2>&1 | head -1)"
  log "config.toml 最後修改：$(mtime "${H}/config.toml")；sha256：$(shasum -a 256 "${H}/config.toml" 2>/dev/null | cut -d' ' -f1)"
  log "auth.json 最後修改：$(mtime "${H}/auth.json")（只記時間，不讀內容）"
  log "plugins/cache：$(fingerprint "${H}/plugins/cache")"
  log "plugins/cache/openai-curated-remote 底下的外掛：$(ls "${H}/plugins/cache/openai-curated-remote" 2>/dev/null | wc -l | tr -d ' ') 個"
  log "skills/.system：$(fingerprint "${H}/skills/.system")"
}

case "${1:-}" in
  check)
    check "檢查"
    ;;
  plugins18)
    [ -d "${BK18}" ] || { echo "找不到 18 個外掛的備份：${BK18}"; exit 1; }
    check "換回前"
    log "11/28 備份：$(fingerprint "${BK18}")"
    if [ -e "${H}/plugins/cache" ]; then
      DEST="${HOME}/codex-study2_被換下_$(date '+%m%d_%H%M')"
      [ -e "${DEST}" ] && { echo "${DEST} 已存在，為避免覆蓋先停止"; exit 1; }
      mkdir -p "${DEST}/plugins"
      mv "${H}/plugins/cache" "${DEST}/plugins/cache"
      log "原本的 plugins/cache 已搬到 ${DEST}/plugins/cache（沒有刪除）"
    fi
    mkdir -p "${H}/plugins"
    cp -Rp "${BK18}" "${H}/plugins/cache"      # 複製，不搬：備份保留給研究一 GPT 重跑前再用一次
    check "換回後"
    log "換回後的指紋應與上面「11/28 備份」那行相同"
    ;;
  *)
    echo "用法：bash codex_env_run.sh check|plugins18"; exit 1;;
esac
