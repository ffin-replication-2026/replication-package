# 平均與信賴區間一律由模擬紀錄直接計算，不讀四捨五入過的結果檔。在本包根目錄執行。
import os, subprocess, sys, tempfile, numpy as np
from scipy import stats
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
fm.fontManager.addfont('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
plt.rcParams['font.family'] = 'Noto Sans CJK JP'
INK, INK2, GRID, MUTED, BLUE, SURF = '#0b0b0b', '#52514e', '#e4e3df', '#a8a69f', '#2a78d6', '#ffffff'
sys.dont_write_bytecode = True; sys.path.insert(0, 'study2')
from verify_s2_indep import load, de_map
def ci(folder, twins=None):
    x = np.array(list(de_map(load(folder), twins)[0].values())); n = len(x); m = x.mean()
    h = stats.t.ppf(.975, n - 1) * x.std(ddof=1) / np.sqrt(n); return m, m - h, m + h
tmp = tempfile.TemporaryDirectory()
subprocess.run([sys.executable, 'study1/code/rebuild_runs.py', tmp.name], check=True, stdout=subprocess.DEVNULL)
S1, S2 = tmp.name + '/formal/', 'study2/runs/s2formal/'
rows = [
 ('量尺', '研究一 Haiku（真實股價、價格畫面）', ci(S1 + 'main', ['A_mem', 'B_mem']), True),
 ('量尺', '研究一 安慰劑（不顯示成本）', ci(S1 + 'placebo'), False),
 ('股價與畫面', 's2price：模擬股價、價格畫面', ci(S2 + 's2price__haiku'), True),
 ('股價與畫面', '研究二 Haiku（低）：模擬股價、報酬率畫面', ci(S2 + 's2main__haiku'), True),
 ('記憶', '研究二 Haiku 記憶關', ci(S2 + 's2nomem__haiku'), False),
 ('模型', 'Claude Sonnet（中）', ci(S2 + 's2main__sonnet'), True),
 ('模型', 'Claude Opus（高）', ci(S2 + 's2main__opus'), True),
 ('模型', 'GPT-6 Luna（低）', ci(S2 + 's2main__gpt_luna'), True),
 ('模型', 'GPT-6 Sol（中）', ci(S2 + 's2main__gpt_sol'), True),
 ('模型', 'GPT-6 Astra（高）', ci(S2 + 's2main__gpt_astra'), True),
 ('模型', 'qwen2.5:3b（探索性）', ci(S2 + 's2main__qwen3b'), False),
 ('模型', 'qwen3:8b（探索性）', ci(S2 + 's2main__qwen3_8b'), False),
]
fig, ax = plt.subplots(figsize=(9, 6.4), dpi=200)
n = len(rows); y = n - 1; prev = None; ys = []
for g, lab, (m, lo, hi), main in rows:
    if prev and g != prev: y -= 0.6
    c = BLUE if main else MUTED
    ax.plot([lo, hi], [y, y], color=c, lw=2, solid_capstyle='round', zorder=3)
    ax.scatter([m], [y], s=46, color=c, edgecolor=SURF, linewidth=1.5, zorder=4)
    ax.text(-0.82, y, lab, ha='right', va='center', fontsize=9.5, color=INK)
    ax.text(0.52, y, f'{m:+.3f} [{lo:+.3f}, {hi:+.3f}]', va='center', fontsize=8.5, color=INK2)
    if g != prev: ax.text(-0.82, y + 0.62, f'〔{g}〕', ha='right', fontsize=9, color=INK2, fontweight='bold')
    prev = g; ys.append(y); y -= 1
ax.axvline(0, color=INK2, lw=0.8, zorder=1)
ax.set_xlim(-0.8, 0.5); ax.set_ylim(min(ys) - 0.8, n + 0.2); ax.set_yticks([])
ax.set_xticks([-0.6, -0.4, -0.2, 0, 0.2, 0.4]); ax.tick_params(axis='x', colors=INK2, labelsize=8.5, length=0)
ax.grid(axis='x', color=GRID, lw=0.6); [s.set_visible(False) for s in ax.spines.values()]
ax.set_xlabel('處分效果 DE = PGR − PLR（每次模擬一筆，平均與 95% 信賴區間；> 0 為處分效果，< 0 為反向）', fontsize=8.5, color=INK2)
ax.text(0.52, n - 0.1, '平均 [95% CI]', fontsize=8.5, color=INK2)
fig.subplots_adjust(left=0.40, right=0.82, top=0.96, bottom=0.1)
fig.savefig('figures/圖3_研究二結果總覽.png'); print('ok')
