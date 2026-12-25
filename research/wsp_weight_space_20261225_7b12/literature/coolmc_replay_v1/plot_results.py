"""Plot only completed replay aggregates; no model or solver execution."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parent
record = json.loads((ROOT / 'ANALYSIS.json').read_text())
case = next(r for r in record['retained_runs'] if r['run'] == 'rq3_transporter_safety_deepseek-v4-pro_s2')
plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.titleweight': 'bold', 'figure.facecolor': 'white', 'savefig.facecolor': 'white'})
fig, axes = plt.subplots(1, 3, figsize=(13.8, 4.3), constrained_layout=True)
x = np.arange(3)
axes[0].bar(x - .18, [s['dataset_accuracy_percent'] / 100 for s in case['stages']], .35,
            color='#4779b6', label='Imitation accuracy')
axes[0].bar(x + .18, [s['q'] for s in case['stages']], .35,
            color=['#37a18e', '#c94c4c', '#37a18e'], label='Safety probability')
axes[0].set(xticks=x, xticklabels=['step 1', 'step 2', 'saved best'], ylim=(0, 1.15),
            title='A. Accuracy does not preserve safety', ylabel='Fraction')
axes[0].legend(frameon=False, fontsize=8, loc='upper right')
axes[0].annotate('98.39% accuracy\n0 safety probability', xy=(1.18, .02), xytext=(.8, .38),
                 fontsize=8, arrowprops={'arrowstyle': '->', 'color': '#c94c4c'})
extra = record['additional_property_checks']
labels = ['3 jobs', 'fuel-4 safety', 'fuel-5 safety']
groups = [[s for s in extra if s['test'] == name] for name in ['three_jobs', 'safety4', 'safety5']]
matched = [sum(abs(s['q'] - s['MDP_optimum']) < 1e-10 for s in g) for g in groups]
axes[1].bar(x, matched, color=['#4779b6', '#4779b6', '#aaaeb5'])
axes[1].bar(x, [len(g) - m for g, m in zip(groups, matched)], bottom=matched, color='#c94c4c')
axes[1].set(xticks=x, xticklabels=labels, ylim=(0, 7.8), ylabel='Retained policies',
            title='B. Additional properties')
for i, (g, m) in enumerate(zip(groups, matched)):
    axes[1].text(i, len(g) + .15, f'{m}/{len(g)} match optimum', ha='center', fontsize=8)
axes[1].text(2, 2.2, 'Optimum = 0\nNot a weight defect', ha='center', fontsize=8)
p = record['precision_audit']
errors = [abs(p['default_float_MDP_minus_exact']['display']),
          max(abs(v['default_minus_exact']['display']) for v in p['unique_policy_results'])]
axes[2].bar([0, 1], errors, color=['#c94c4c', '#37a18e'])
axes[2].set(yscale='log', ylim=(1e-16, 1e-3), xticks=[0, 1],
            xticklabels=['Default MDP optimum', 'Frozen policy DTMC'], ylabel='Absolute error against exact PRISM',
            title='C. Solver precision can mimic a defect')
for i, value in enumerate(errors):
    axes[2].text(i, value * 2.1, f'{value:.3g}', ha='center', fontsize=9)
axes[2].text(.5, 1e-12, 'All five policies are exactly optimal', ha='center', fontsize=8)
fig.suptitle('COOL-MC retained-weight replay and independent numerical audit', fontsize=14)
fig.savefig(ROOT / 'COOLMC_Replay_And_Precision_20261225.png', dpi=190)
fig.savefig(ROOT / 'COOLMC_Replay_And_Precision_20261225.pdf')
