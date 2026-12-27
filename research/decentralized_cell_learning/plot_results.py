"""Render measured public-panel results; no extrapolated foundation-model curves."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
r = json.loads((ROOT / 'results/results.json').read_text())
first = json.loads((ROOT / 'results/reference/results.json').read_text())
circuit = json.loads((ROOT / 'results/circuit_growth.json').read_text())
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                     'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.titleweight': 'bold', 'axes.titlelocation': 'left'})
fig, axes = plt.subplots(1, 3, figsize=(16.4, 5.8), gridspec_kw={'width_ratios': [1.08, 1, 1.12]})
fig.patch.set_facecolor('#f8fafc')
for ax in axes:
    ax.set_facecolor('#f8fafc')
    ax.grid(axis='y', color='#dce3eb', linewidth=.7)
    ax.set_axisbelow(True)
keys = ['centralized_ridge', 'sharded_ridge', 'gd', 'adam', 'local_weighted_average', 'local_weighted_average_split_prior']
labels = ['Pooled ridge', 'Merged moments', 'GD', 'Adam', 'Average local heads', 'Average / split prior']
values = [r['methods'][k]['metrics']['test']['correct'] for k in keys]
a = axes[0]
a.barh(np.arange(len(keys)), values, color=['#167d9a'] * 4 + ['#b87336'] * 2, height=.63)
a.invert_yaxis()
a.set_yticks(np.arange(len(keys)), labels)
a.set_xlim(0, 620)
a.set_xlabel('Correct test instances (out of 2,318)')
a.set_title('A  Exact merge preserves the solution', pad=16)
for j, value in enumerate(values):
    a.text(value + 7, j, str(value), va='center', fontsize=10, weight='bold')
b = axes[1]
points = [('base','Base','#788491'), ('growth','Selected edge','#167d9a'),
          ('random_edges','Fixed random graph','#b87336'), ('dense_budget','Dense, max 2 messages','#8d609c'),
          ('growth_shuffled_messages','Selected / shuffled','#b2bcc8')]
for key,label,color in points:
    row = circuit['test'][key]
    b.scatter([row['mean_messages']], [row['correct']], s=85, color=color, zorder=4)
    shift = {'random_edges': (-100, -18), 'dense_budget': (-100, 8)}.get(key, (5, 8))
    b.annotate(label, (row['mean_messages'], row['correct']), xytext=shift,
               textcoords='offset points', fontsize=9, color='#263747')
b.set_xlim(-.12, 2.05)
b.set_ylim(526, 549)
b.set_xlabel('Mean logical messages per query')
b.set_ylabel('Correct test instances')
b.set_title('B  Sparse growth does not beat random', pad=16)
c = axes[2]
methods = ['centralized_ridge','sharded_ridge','gd','adam']
for offset, obj, color, name in [(-.15,first,'#6eabc0','Reference run'),(.15,r,'#284f79','Native-qualification run')]:
    for j,key in enumerate(methods):
        measured = np.array(obj['timings']['fitting_from_fixture_repeats_ns'][key]) / 1e6
        xx = j + offset + np.linspace(-.045, .045, len(measured))
        c.scatter(xx, measured, color=color, s=19, alpha=.65, label=name if j == 0 else None)
        c.plot([j+offset-.1,j+offset+.1], [np.median(measured)]*2, color=color, linewidth=3)
c.set_xticks(range(4), ['Ridge','Sharded','GD','Adam'])
c.set_ylabel('Complete fixed-feature fitting time (ms)')
c.set_title('C  Shared costs reduce kernel speedups', pad=16)
c.legend(frameon=False, fontsize=8, loc='upper left')
c.set_ylim(0, 315)
fig.suptitle('Cell learning: native numerical equivalence, bounded circuit gains, measured costs',
             x=.03, y=.97, ha='left', fontsize=16, weight='bold', color='#182a3a')
fig.text(.03,.905,'114 admitted demonstrations  |  63 frozen features  |  60 intents  |  Historical public MASSIVE panel',
         fontsize=11, color='#506474')
fig.text(.03,.055,'A: same frozen features and targets; local averaging is a negative control.  B: logical messages; all four senders are computed.\n'
         'C: points are seven actual repetitions, bars are medians; includes loading, quantization and moments, excludes historical encoder / teacher work.\n'
         'No fresh hidden evaluation, independent-user scale law, physical network gain or foundation-model training speedup is established.',
         fontsize=9, color='#506474', linespacing=1.5)
fig.subplots_adjust(left=.155, right=.98, top=.81, bottom=.25, wspace=.43)
out = ROOT / 'figures'
out.mkdir(exist_ok=True)
fig.savefig(out / 'cell_learning_results.png', dpi=190)
fig.savefig(out / 'cell_learning_results.svg')
svg = out / 'cell_learning_results.svg'
svg.write_text('\n'.join(line.rstrip() for line in svg.read_text().splitlines()) + '\n')
print(out / 'cell_learning_results.png')
