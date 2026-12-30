"""Plot retained actual measurements; no model, optimization or native calls."""
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
import numpy as np

ROOT = Path('/tmp/hepta-wsp-9b72')
OUT = ROOT / 'deliverables'
G = ROOT / 'head_refit/evaluation/RESULT.original.json'
S = ROOT / 'head_refit/SOLVE_RESULT.original.json'
graw, sraw = G.read_bytes(), S.read_bytes()
assert hashlib.sha256(graw).hexdigest() == 'fe9c362d7ce9aac42d822ff25aeaf1be4a2c4de0a11f07a964c87c853e4fd75a'
assert hashlib.sha256(sraw).hexdigest() == '1e25fc9cc84bbb20cbbf05f16cbfa22c8ac60737bf69013e1038377b61661377'
g, s = json.loads(graw), json.loads(sraw)
arms = ['original_mean', 'original_ndu', 'context_mean', 'context_ndu']
splits = ['train', 'validation', 'test', 'lineage_unseen', 'external']
rowlabels = ['Original / mean', 'Original / NDU', 'Context / mean', 'Context / NDU']
collabels = ['TRAIN', 'Validation', 'Test', 'Lineage', 'External']
assert [a['arm'] for a in g['arms']] == arms == [a['arm'] for a in s['arms']]
rows = []
zero, constant = [], []
for arm in g['arms']:
    zrow, crow = [], []
    for split in splits:
        methods = {m['method']: m for m in arm['splits'][split]['methods']}
        means = {m: v['mean_MSE'] for m, v in methods.items()}
        z = 100 * (means['direct'] / means['zero'] - 1)
        c = 100 * (means['direct'] / means['constant'] - 1)
        zrow.append(z); crow.append(c)
        rows.append({'arm': arm['arm'], 'split': split, 'all_seven_mean_MSE': means,
                     'direct_excess_MSE_percent_vs_zero': z, 'direct_excess_MSE_percent_vs_constant': c})
    zero.append(zrow); constant.append(crow)
costs = [{'arm': a['arm'], 'direct_grid_CPU_seconds': a['direct_grid_and_preparation_CPU_seconds'],
          'additional_GD512_CPU_seconds': a['GD_CPU_seconds']} for a in s['arms']]
assert sum(r['all_seven_mean_MSE']['direct'] < r['all_seven_mean_MSE']['unchanged'] for r in rows) == 20
assert all(r['direct_excess_MSE_percent_vs_zero'] > 0 and r['direct_excess_MSE_percent_vs_constant'] > 0
           for r in rows if r['split'] != 'train')

plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.spines.top': False,
                    'axes.spines.right': False, 'savefig.facecolor': '#f7f8fa'})
fig = plt.figure(figsize=(14, 9.2), facecolor='#f7f8fa')
grid = fig.add_gridspec(2, 2, left=.115, right=.94, top=.80, bottom=.15, hspace=.55,
                       wspace=.30, height_ratios=[1, .82])
norm = TwoSlopeNorm(vmin=-5, vcenter=0, vmax=250)
for i, (matrix, title) in enumerate(((zero, 'A   Direct edit versus zero output'),
                                   (constant, 'B   Direct edit versus constant output'))):
    ax = fig.add_subplot(grid[0, i])
    values = np.asarray(matrix)
    im = ax.imshow(values, cmap='RdBu_r', norm=norm, aspect='auto')
    ax.set_xticks(range(5), collabels, fontsize=10)
    ax.set_yticks(range(4), rowlabels if i == 0 else [''] * 4, fontsize=10)
    ax.tick_params(length=0, pad=8)
    ax.set_title(title, loc='left', fontweight='bold', pad=15, fontsize=12)
    for r in range(4):
        for c in range(5):
            ax.text(c, r, f'{values[r,c]:+.1f}%', ha='center', va='center', fontsize=11,
                    color='white' if values[r,c] > 150 else '#182536', fontweight='bold')
    for spine in ax.spines.values(): spine.set_visible(False)
    ax.set_xticks(np.arange(-.5, 5, 1), minor=True)
    ax.set_yticks(np.arange(-.5, 4, 1), minor=True)
    ax.grid(which='minor', color='#f7f8fa', linewidth=3)
    ax.tick_params(which='minor', length=0)

ax = fig.add_subplot(grid[1, :])
x = np.arange(4); width = .31
direct = [a['direct_grid_CPU_seconds'] for a in costs]
gd = [a['additional_GD512_CPU_seconds'] for a in costs]
b1 = ax.bar(x-width/2, direct, width, color='#137b80', label='Direct: all six regularizers + conditional LOO')
b2 = ax.bar(x+width/2, gd, width, color='#6d6794', label='GD512: additional update time after shared selection')
ax.bar_label(b1, labels=[f'{v:.3f}' for v in direct], padding=4, fontsize=10)
ax.bar_label(b2, labels=[f'{v:.3f}' for v in gd], padding=4, fontsize=10)
ax.set_xticks(x, rowlabels)
ax.set_ylabel('Observed CPU seconds')
ax.set_ylim(0, 4.1)
ax.set_axisbelow(True); ax.grid(axis='y', color='#dde1e7')
ax.set_title('C   Frozen-head solve cost on one bounded CPU run', loc='left', fontweight='bold', fontsize=12, pad=16)
ax.legend(loc='upper center', ncol=2, frameon=False, fontsize=10)
ax.set_facecolor('#f7f8fa')

fig.text(.065, .952, 'Direct weight editing solves the head, but does not repair held-out content',
         fontsize=18, weight='bold', color='#17283a')
fig.text(.065, .908, 'Four actual checkpoints  |  Seven methods  |  Five splits of 64 clips  |  All 24 candidate edits restored',
         fontsize=11.5, color='#48586a')
fig.text(.065, .862, 'Heatmaps: excess mean MSE; positive is worse. All 16 non-TRAIN groups lose to both simple baselines.',
         fontsize=11.5, color='#9b303a')
fig.text(.065, .085, 'GD512 reaches essentially the same fixed-head solution. It shares the selected regularizer; these are not equal-total-budget or full-backbone BP trials.',
         fontsize=9.2, color='#48586a')
fig.text(.065, .058, 'Validation/test were previously exposed development data; lineage is current-checkpoint unseen; external is a fixed 64-clip, single-speaker LibriSpeech sample.',
         fontsize=9.2, color='#48586a')
fig.text(.065, .031, 'Actual G result: fe9c362d7ce9...fd75a   |   Actual solve: 1e25fc9cc84b...61377   |   Host numeric solver; no production adoption',
         fontsize=9.2, color='#48586a')
OUT.mkdir(exist_ok=True)
png = OUT/'Hepta_WSP_Head_Refit_20261230_9b72.png'
assert not png.exists()
fig.savefig(png, dpi=170)
plt.close(fig)
values = {'schema':'hepta.wsp.head-refit.figure.v1',
          'sources':{'G':{'bytes':len(graw),'sha256':hashlib.sha256(graw).hexdigest()},
                     'solve':{'bytes':len(sraw),'sha256':hashlib.sha256(sraw).hexdigest()}},
          'matrix':rows, 'CPU_cost':costs, 'new_model_calls':0, 'new_native_calls':0,
          'chart_sha256':hashlib.sha256(png.read_bytes()).hexdigest()}
with (OUT/'HEAD_REFIT_FIGURE_VALUES.json').open('x') as f: json.dump(values,f,indent=2)
print(json.dumps({'figure':str(png),'bytes':png.stat().st_size,'sha256':values['chart_sha256']}))
