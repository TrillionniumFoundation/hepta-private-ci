"""Plot the actual ray verification's retained same-cohort comparisons."""
from pathlib import Path
import hashlib
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FormatStrFormatter

source = Path('/tmp/wsp601614-ray-machine-actual-v97-v1/full/RESULT.json')
raw = source.read_bytes()
assert hashlib.sha256(raw).hexdigest() == '797917df81ea833707743533e903ce62f58b696d519bda6b125253a34f8d1bb2'
result = json.loads(raw)
assert result['completed'] and result['quality_pass'] and result['changed_actions_vs_retained']['b'] == 0
out = Path(__file__).parent/'figures'
out.mkdir(exist_ok=False)
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11,
                     'axes.spines.top': False, 'axes.spines.right': False,
                     'svg.fonttype': 'none'})
fig, axes = plt.subplots(1, 2, figsize=(12.4, 5.3), sharey=True)
colors = {'q': '#2563eb', 'b': '#0d9488', 'qb': '#7c3aed', 'adam': '#d97706'}
labels = {'q': 'Q147', 'b': 'B49 = ray policy', 'qb': 'Q147 + B49', 'adam': 'Adam'}
records = {}
for ax, law in zip(axes, ('learned', 'independent')):
    values = result['comparison_display'][law]
    parent = values['parent']
    assert values['ray'] == values['b']
    ax.axhline(0, color='#9ca3af', linewidth=.9)
    ax.axvline(0, color='#9ca3af', linewidth=.9)
    ax.grid(alpha=.16)
    ax.scatter([0], [0], color='#334155', marker='x', s=65, zorder=4)
    ax.annotate('Parent', (0, 0), xytext=(5, 7), textcoords='offset points', color='#334155')
    records[law] = {}
    for model in ('q', 'b', 'qb', 'adam'):
        v = values[model]
        dx = v['mean'] - parent['mean']
        dy = parent['pooled_CVaR95_loss'] - v['pooled_CVaR95_loss']
        fewer_calls = parent['calls'] - v['calls']
        records[law][model] = {'mean_gain': dx, 'CVaR95_loss_reduction': dy,
                              'expected_call_reduction': fewer_calls}
        ax.scatter([dx], [dy], s=95, color=colors[model], edgecolor='white', linewidth=.8, zorder=5)
        ax.annotate(labels[model], (dx, dy), xytext=(7, 7), textcoords='offset points', color=colors[model])
    ax.set_title('Learned law' if law == 'learned' else 'Independent law', loc='left', fontweight='bold')
    ax.set_xlabel('Mean return gain relative to parent')
    ax.xaxis.set_major_formatter(FormatStrFormatter('%.3f'))
    ax.yaxis.set_major_formatter(FormatStrFormatter('%.3f'))
    ax.set_xlim(-.0008, .019)
    ax.set_ylim(-.0012, .0070)
axes[0].set_ylabel('Pooled CVaR95 loss reduction relative to parent')
fig.suptitle('The ray repairs joint regressions by recovering the B-only policy',
             x=.075, ha='left', fontsize=15, fontweight='bold')
fig.text(.075, .015, 'Same 177 development worlds; two fixed transition laws. Parent and ray freshly evaluated.\n'
         'Q, B, Q+B and Adam are retained complete comparisons. Up/right indicate finite-cohort gains; no population claim.',
         fontsize=9, color='#475569')
fig.subplots_adjust(left=.075, right=.985, bottom=.21, top=.82, wspace=.12)
fig.savefig(out/'RAY_AND_FACTORS_MEAN_RISK.svg', metadata={'Date': None})
fig.savefig(out/'RAY_AND_FACTORS_MEAN_RISK.png', dpi=180, metadata={'Software': 'matplotlib'})
(out/'PLOTTED_VALUES.json').write_text(json.dumps({'source_sha256': hashlib.sha256(raw).hexdigest(),
    'source_values_are_display_binary64': True, 'plot_only_no_new_model_calls': True,
    'values': records}, sort_keys=True, indent=2)+'\n')
print(json.dumps({'created': [str(p) for p in sorted(out.iterdir())], 'new_model_calls': 0}))
