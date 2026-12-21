#!/bin/bash
# 逾時中斷後自動重開（27 號 §9 11/30 晚間列；成員B 11/30 撰寫，AI 協助）。不改任何實驗程式。
#
# 用法：bash run_retry.sh <最多重開幾次> <指令…>
#   例：bash run_retry.sh 8 python3 sim3_v4_study2.py run --cell s2main --model gpt_astra --sims 30 --tag s2formal --workers 1
#
# 規則：
#   - 結束碼 0：全部跑完，停止。
#   - 結束碼 2：程式偵測到額度用完（QuotaHit），停止，不重開。
#   - 其他結束碼（例如 Codex 呼叫 300 秒逾時、程式沒攔而中止）：等 120 秒後用同一行指令重開；
#     已存檔的模擬會被程式略過，未存檔的那次以同一個 r、同一組硬幣重跑。
#   - 重開次數用完就停止，等成員B判斷。
#   - 每次開始、結束、結束碼都記在 run_retry_紀錄.txt；程式本身的輸出另存 run_retry_第N次.log。
set -u
MAX="$1"; shift
LOG="$(pwd)/run_retry_紀錄.txt"
n=0
while :; do
  n=$((n + 1))
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] 第 ${n} 次開始：$*" | tee -a "${LOG}"
  "$@" 2>&1 | tee "run_retry_第${n}次.log"
  rc=${PIPESTATUS[0]}
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] 第 ${n} 次結束，結束碼 ${rc}" | tee -a "${LOG}"
  if grep -q "TimeoutExpired" "run_retry_第${n}次.log"; then
    echo "  原因：Codex 呼叫逾時（TimeoutExpired）" | tee -a "${LOG}"
  fi
  if [ "${rc}" -eq 0 ]; then echo "全部完成" | tee -a "${LOG}"; break; fi
  if [ "${rc}" -eq 2 ]; then echo "額度用完，停止（不重開）" | tee -a "${LOG}"; break; fi
  if [ "${n}" -gt "${MAX}" ]; then echo "已重開 ${MAX} 次仍未完成，停止，請通知成員B" | tee -a "${LOG}"; break; fi
  sleep 120
done
