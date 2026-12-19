import json, numpy as np
from scipy import stats
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
fm.fontManager.addfont('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
plt.rcParams['font.family'] = 'Noto Sans CJK JP'
INK, INK2, GRID, MUTED, BLUE, SURF = '#0b0b0b', '#52514e', '#e4e3df', '#a8a69f', '#2a78d6', '#ffffff'
v = json.load(open('study2/verify_indep.json'))
def ci(m, sd, n): h = stats.t.ppf(.975, n - 1) * sd / np.sqrt(n); return m, m - h, m + h
s1 = json.load(open('study1/runs/my_v3_results.json'))
rows = [
 ('量尺', '研究一 Haiku（真實股價、價格畫面）', ci(s1['H1_mem']['mean'], s1['H1_mem']['sd'], s1['H1_mem']['R']), True),
 ('量尺', '研究一 安慰劑（不顯示成本）', ci(s1['placebo']['mean'], s1['placebo']['sd'], s1['placebo']['R']), False),
 ('股價與畫面', 's2price：模擬股價、價格畫面', (v['s2price_H1']['mean'], *v['s2price_H1']['CI95']), True),
 ('股價與畫面', '研究二 Haiku（低）：模擬股價、報酬率畫面', (v['haiku']['mean'], *v['haiku']['CI95']), True),
 ('記憶', '研究二 Haiku 記憶關', (v['H2_redo']['nomem_mean'], *json.load(open('study2/study2_results.json'))['H2_replication']['nomem']['CI95']), False),
 ('模型', 'Claude Sonnet（中）', (v['sonnet']['mean'], *v['sonnet']['CI95']), True),
 ('模型', 'Claude Opus（高）', (v['opus']['mean'], *v['opus']['CI95']), True),
 ('模型', 'GPT-6 Luna（低）', (v['gpt_luna']['mean'], *v['gpt_luna']['CI95']), True),
 ('模型', 'GPT-6 Sol（中）', (v['gpt_sol']['mean'], *v['gpt_sol']['CI95']), True),
 ('模型', 'GPT-6 Astra（高）', (v['gpt_astra']['mean'], *v['gpt_astra']['CI95']), True),
 ('模型', 'qwen2.5:3b（探索性）', (v['qwen3b']['mean'], *v['qwen3b']['CI95']), False),
 ('模型', 'qwen3:8b（探索性）', (v['qwen3_8b']['mean'], *v['qwen3_8b']['CI95']), False),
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
