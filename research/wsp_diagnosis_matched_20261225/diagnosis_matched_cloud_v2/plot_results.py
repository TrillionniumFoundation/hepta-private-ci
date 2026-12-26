"""Plot existing aggregate numbers; no model calls or optimization."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

p = Path(__file__).resolve().parent
s = json.loads((p / 'SUMMARY.json').read_text())
cases = ['MNIST_7_1001', 'FashionMNIST_9_1001', 'FashionMNIST_2_1001']
families = ['full_direct', 'full_Adam', 'row_direct', 'row_Adam']
labels = ['All head\nDirect', 'All head\nProjected Adam', 'One row\nDirect', 'One row\nProjected Adam']
fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.7), layout='constrained')
for ax, split, title in zip(axes, ['validation', 'exposed_test_repeat'], ['Fixed validation choices', 'Previously exposed test repeat']):
    rows = [[next(x for x in s['cases'] if x['case'] == case and x['family'] == family) for family in families] for case in cases]
    values = np.asarray([[x[split]['selected_gain_pp'] for x in row] for row in rows])
    image = ax.imshow(values, cmap='RdBu', vmin=-.6, vmax=.6)
    ax.set_xticks(range(4), labels, fontsize=9); ax.set_yticks(range(3), ['MNIST / row 7','Fashion / row 9','Fashion / row 2'], fontsize=10)
    for i in range(3):
        for j in range(4):
            cell = rows[i][j]; lost = cell[split]['selected_paired']['source_correct_lost']
            suffix = '\nsource fallback' if not cell['accepted'] else '\nlost ' + str(lost)
            ax.text(j, i, f'{values[i,j]:+.3f} pp' + suffix, ha='center', va='center', fontsize=9,
                    color='white' if abs(values[i,j]) > .4 else 'black')
    ax.set_title(title, fontsize=12)
fig.colorbar(image, ax=axes, shrink=.8, label='Balanced-accuracy gain (percentage points)')
fig.suptitle('Fixed features, target, radius and source/final menu\nCell lost = formerly correct examples now wrong; tests are already exposed', fontsize=12)
fig.savefig(p / 'MATCHED_QUALITY.png', dpi=200)
fig.savefig(p / 'MATCHED_QUALITY.pdf')
plt.close(fig)
