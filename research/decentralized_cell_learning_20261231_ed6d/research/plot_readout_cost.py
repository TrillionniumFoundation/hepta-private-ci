"""Render retained observations without rerunning any learning experiment."""
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'frozen_readout_autodiff_cost' / 'SUMMARY.json'
EXPECTED = 'f8e903ffc3b93995a600edb7120495ee0c70f33c5b8479f328cc12a812527aa3'
assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == EXPECTED
data = json.loads(SOURCE.read_text())
methods = ['batch', 'rls', 'sgd', 'adam']
labels = ['Batch solve', 'RLS', 'Autograd SGD', 'Autograd Adam']
blue, teal, orange, ink = '#23466f', '#168b80', '#ce6736', '#22364a'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                     'axes.labelcolor': ink, 'text.color': ink,
                     'xtick.color': ink, 'ytick.color': ink,
                     'axes.spines.top': False, 'axes.spines.right': False,
                     'svg.fonttype': 'none'})
fig, axes = plt.subplots(1, 3, figsize=(16, 6), gridspec_kw={'width_ratios': [1.7, 1, 1.05]})
fig.subplots_adjust(left=.055, right=.985, bottom=.24, top=.74, wspace=.40)
fig.suptitle('Faster optimization did not improve task accuracy', x=.055, y=.96,
             ha='left', fontsize=22, fontweight='bold')
fig.text(.055, .885, '8 fixed features + bias → 10 outputs  |  CPU, float64, ridge λ = 1  |  3 new processes per method',
         ha='left', fontsize=11, color='#5c6c7a')
x = np.arange(4)
for shift, key, color, name in [(-.19, 'update_wall_seconds', teal, 'Update window'),
                                (.19, 'process_wall_seconds', blue, 'Complete new process')]:
    values = [np.array(data['methods'][m][key]) * 1000 for m in methods]
    assert all(len(v) == 3 for v in values)
    med = np.array([np.median(v) for v in values])
    err = np.array([[v - min(a) for v, a in zip(med, values)],
                    [max(a) - v for v, a in zip(med, values)]])
    axes[0].bar(x + shift, med, width=.34, color=color, label=name,
                yerr=err, error_kw={'elinewidth': 1, 'capsize': 3})
    for pos, value, array in zip(x + shift, med, values):
        axes[0].text(pos, max(array) * 1.17, f'{value:.3g}', ha='center', va='bottom', fontsize=9)
axes[0].set_yscale('log')
axes[0].set_ylim(.15, 6000)
axes[0].set_xticks(x, labels, rotation=16, ha='right')
axes[0].set_ylabel('Wall time (ms, logarithmic axis)')
axes[0].set_title('A  Measured time windows', loc='left', pad=16, fontweight='bold')
axes[0].legend(loc='upper left', frameon=False, fontsize=9)

batch = data['methods']['batch']
objective = [batch['baseline']['fit']['regularized_squared_objective'], batch['objective']]
axes[1].bar([0, 1], objective, color=[blue, teal], width=.56)
axes[1].set_yscale('log')
axes[1].set_ylim(100, 110000)
axes[1].set_xticks([0, 1], ['Parent', 'All four fits'])
axes[1].set_ylabel('Regularized sum of squared errors')
axes[1].set_title('B  Optimization objective', loc='left', pad=16, fontweight='bold')
for i, value in enumerate(objective):
    axes[1].text(i, value * 1.20, f'{value:,.2f}', ha='center', fontsize=11, fontweight='bold')
axes[1].text(.5, .04, 'Same reference optimum\nwithin numerical tolerance',
             ha='center', va='bottom', transform=axes[1].transAxes, fontsize=9, color='#5c6c7a',
             bbox={'facecolor': 'white', 'edgecolor': 'none', 'alpha': .97, 'pad': 4})

quality = [batch['baseline']['historical_development'], batch['development']]
accuracy = [100 * item['accuracy'] for item in quality]
axes[2].bar([0, 1], accuracy, color=[blue, orange], width=.56)
axes[2].set_ylim(0, 100)
axes[2].set_xticks([0, 1], ['Parent', 'All four fits'])
axes[2].set_ylabel('Historical development accuracy (%)')
axes[2].set_title('C  Task quality diagnostic', loc='left', pad=16, fontweight='bold')
for i, (value, item) in enumerate(zip(accuracy, quality)):
    axes[2].text(i, value + 3, f'{value:.2f}%\n{item["correct"]}/{item["rows"]}',
                 ha='center', fontsize=10, fontweight='bold')
axes[2].text(.5, .06, f'{accuracy[1]-accuracy[0]:.2f} percentage points',
             transform=axes[2].transAxes, ha='center', color=orange, fontweight='bold',
             bbox={'facecolor': 'white', 'edgecolor': 'none', 'alpha': .97, 'pad': 4})
for ax in axes:
    ax.set_axisbelow(True)
    ax.grid(axis='y', color='#dce3e9', linewidth=.7)
fig.text(.055, .075, 'All 12 original runs retained. Error bars show min–max, not confidence intervals. OS page cache was not cleared.',
         fontsize=10, color='#5c6c7a')
fig.text(.055, .035, 'The development set had been exposed previously. This fixed-readout experiment does not establish new holdout or end-to-end gains.',
         fontsize=10, color='#5c6c7a')
stem = ROOT / 'Hepta_Readout_Cost_and_Quality_20261231'
for extension in ['png', 'svg']:
    fig.savefig(stem.with_suffix('.' + extension), dpi=180, facecolor='white')
plt.close(fig)
print(json.dumps({'source_sha256': EXPECTED, 'outputs': [str(stem.with_suffix('.png')), str(stem.with_suffix('.svg'))]}))
