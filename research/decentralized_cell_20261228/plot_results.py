#!/usr/bin/env python3
"""Plot synthetic observations; modeled communication is not network traffic."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parent
data = json.loads((root/'circuit/results/summary.json').read_text())
labels = {'learned_top2_path':'Learned sparse', 'random_top2_path':'Random sparse',
          'best_fixed_top2_path':'Fixed sparse', 'best_single_cell':'Best single',
          'dense_all8_soft_mixture':'Dense mixture'}
colors = {'learned_top2_path':'#006f9b', 'random_top2_path':'#b4572e',
          'best_fixed_top2_path':'#b49b6d', 'best_single_cell':'#636678',
          'dense_all8_soft_mixture':'#218b67'}
plt.rcParams.update({'font.size':10, 'axes.spines.top':False,
                     'axes.spines.right':False, 'figure.facecolor':'white'})
fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), layout='constrained')
for name, record in data['method_summary'].items():
    x, m = record['cell_calls_per_example']['mean'], record['mse']
    axes[0].errorbar(x, m['mean'], yerr=[[m['mean']-m['ci95_low']],
                       [m['ci95_high']-m['mean']]], color=colors[name], marker='o',
                       capsize=3, markersize=7, linewidth=1.5)
    axes[0].annotate(labels[name], (x, m['mean']), xytext=(8, 8),
                     textcoords='offset points', fontsize=9, color=colors[name])
axes[0].set(xlabel='Logical Cell calls / request', ylabel='Held-out MSE (lower is better)',
            title='Accuracy and activation cost', xlim=(.5, 10), ylim=(0, 2))
axes[0].set_xticks([1,2,4,6,8])
g = data['growth_summary']
axes[1].plot([2,4,6,8], [g[f'diverse_paths_{n}']['mse']['mean'] for n in range(1,5)],
             '-o', color='#006f9b', label='Add distinct skills')
axes[1].plot([8,16,32], [g[f'redundant_cell_copies_{n}']['mse']['mean'] for n in [1,2,4]],
             '--s', color='#b4572e', label='Replicate the same skills')
axes[1].set(xlabel='Registered Cells', ylabel='Held-out MSE (lower is better)',
            title='Growth at two active Cells / request', xticks=[2,8,16,32])
axes[1].legend(frameon=False, loc='upper right')
for ax in axes:
    ax.grid(axis='y', alpha=.18)
fig.suptitle('Synthetic typed workflows: quality, cost, and useful diversity', fontsize=14)
fig.text(.5, -.045, '10 generated worlds; topology supplied; descriptive seed-wise 95% t intervals. No real-network measurement.',
         ha='center', fontsize=9, color='#545964')
fig.savefig(root/'results/circuit_tradeoffs.png', dpi=170, bbox_inches='tight')
fig.savefig(root/'results/circuit_tradeoffs.svg', bbox_inches='tight')
