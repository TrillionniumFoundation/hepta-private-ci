"""Plot retained author accounting, without running models or changing results."""
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
result = json.loads((ROOT / 'WEBENCH_ACCOUNTING_RESULT.json').read_text())
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                    'axes.spines.top': False, 'axes.spines.right': False,
                    'axes.spines.left': False, 'axes.spines.bottom': False})
fig, axes = plt.subplots(1, 2, figsize=(12.7, 5.8), gridspec_kw={'width_ratios': [1, 1.45]})
groups = [
    ('Weights alone', 'the weights alone'),
    ('Weights + stated model', 'the weights and a stated model'),
    ('Unseen data needed', 'data the solver cannot see'),
]
for axis, rows, title in [
    (axes[0], [(label, result['by_answer_dependency'][key]) for label, key in groups], 'What information determines the answer?'),
    (axes[1], [(key, value) for key, value in result['by_category'].items() if key != 'All'], 'Operation families'),
]:
    names = [row[0] for row in rows]
    rates = [100 * row[1]['passed'] / row[1]['counted'] for row in rows]
    positions = list(range(len(rows)))
    bars = axis.barh(positions, rates, color=['#23778B' if value >= 80 else '#C57E3F' for value in rates], height=0.62)
    axis.set_yticks(positions, names)
    axis.invert_yaxis()
    axis.set_xlim(0, 122)
    axis.set_xticks([0, 25, 50, 75, 100])
    axis.set_xlabel('Passed / counted retained instances (%)')
    axis.set_title(title, loc='left', fontsize=12, weight='bold', pad=15)
    axis.set_axisbelow(True)
    axis.grid(axis='x', color='#E2E6E9', linewidth=0.7)
    axis.tick_params(axis='both', length=0)
    for bar, (_, row), rate in zip(bars, rows, rates):
        axis.text(rate + 1.6, bar.get_y() + bar.get_height()/2,
                  str(row['passed']) + '/' + str(row['counted']), va='center', fontsize=9)
fig.suptitle('WEBench: independently verified accounting of retained author results',
             x=0.02, y=0.985, ha='left', fontsize=15, weight='bold')
fig.text(0.02, 0.035, '1,218 / 1,461 counted passes (83.37%). Including all 158 excluded benchmark failures: 1,218 / 1,619 (75.23%).', fontsize=10)
fig.text(0.02, 0.008, 'Source: WEBench @ 93c7c9ec800a; CC BY-SA 4.0. No new model runs. Selected heterogeneous instances; no IID intervals.', fontsize=9, color='#4B5563')
fig.tight_layout(rect=(0, 0.075, 1, 0.94), w_pad=3)
fig.savefig(ROOT / 'WEBENCH_ACCOUNTING.png', dpi=180)
fig.savefig(ROOT / 'WEBENCH_ACCOUNTING.pdf')
plt.close(fig)
