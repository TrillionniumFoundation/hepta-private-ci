"""Descriptive views of a completed frozen study; no fitting or selection."""
import hashlib
import json
import math
from pathlib import Path
import statistics

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

root = Path(__file__).resolve().parent
source = root / 'colab_v2/study_run_v2/RESULTS.json'
result = json.loads(source.read_text())
evaluation = result['evaluations']
out = root / 'figures'
out.mkdir(exist_ok=True)
rows = evaluation[result['selection']['shared']]['test']['task_rows']
deltas = sorted(row['delta_nll'] for row in rows)
comparison = result['same_objective_comparison']
summary = {
    'schema': 'pft.shared-field.posthoc-descriptive.20261222.v1',
    'input_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
    'selection_changed': False, 'model_calls': 0, 'fitting_calls': 0,
    'test_tasks_improved': sum(x < 0 for x in deltas),
    'test_tasks_worsened': sum(x > 0 for x in deltas),
    'test_median_delta_nll': statistics.median(deltas),
    'test_best_delta_nll': min(deltas), 'test_worst_delta_nll': max(deltas),
    'test_worst_quartile_mean_delta_nll': statistics.mean(deltas[-8:]),
    'test_parent_perplexity': math.exp(evaluation['parent']['test']['nll']),
    'test_selected_shared_perplexity': math.exp(evaluation[result['selection']['shared']]['test']['nll']),
    'analytic_to_autodiff_full_call_wall_ratio': comparison['direct_full_call_seconds'] / comparison['autodiff_full_call_seconds'],
    'scope': 'Posthoc descriptive arithmetic from saved outcomes, no new confidence interval or selection.'}
(out / 'DESCRIPTIVE_STATISTICS.json').write_text(json.dumps(summary, indent=2) + '\n')
plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.titleweight': 'bold', 'figure.facecolor': 'white'})
fig, axes = plt.subplots(2, 2, figsize=(13.6, 9.4), layout='constrained')
mus = [.01, .1, 1.]
for family, color, marker in [('shared', '#14648f', 'o'), ('bias', '#aa5d22', 's')]:
    keys = [family + '_mu_' + s for s in ('0.01', '0.1', '1')]
    axes[0, 0].plot(mus, [evaluation[k]['test']['delta_nll'] for k in keys], marker=marker,
                    color=color, label=family, linewidth=2)
    axes[0, 1].plot(mus, [evaluation[k]['test']['kl'] for k in keys], marker=marker,
                    color=color, label=family, linewidth=2)
for ax in axes[0]:
    ax.set_xscale('log'); ax.set_xticks(mus, ['0.01', '0.1', '1']); ax.set_xlabel('Regularization mu')
    ax.grid(alpha=.18); ax.legend(frameon=False)
axes[0, 0].axhline(-.01, color='#555555', linestyle='--', label='Primary threshold')
axes[0, 0].set(ylabel='Test mean NLL change (nats)', title='A   Prespecified candidates; selection used development only')
axes[0, 0].annotate('Selected mu = 0.1', xy=(.1, evaluation['shared_mu_0.1']['test']['delta_nll']),
                    xytext=(.14, -.022), arrowprops={'arrowstyle': '->', 'color': '#555555'})
axes[0, 1].axhline(.01, color='#555555', linestyle='--')
axes[0, 1].set(ylabel='Test mean KL(parent || edited)', title='B   KL constraint retained')
axes[0, 1].text(.012, .0109, 'Threshold 0.01', color='#555555')
colors = ['#287d69' if x < 0 else '#b94f49' for x in deltas]
axes[1, 0].bar(np.arange(len(deltas)) + 1, deltas, color=colors, width=.8)
axes[1, 0].axhline(0, color='#333333', linewidth=.8)
axes[1, 0].axhline(statistics.mean(deltas), color='#14648f', linestyle='--', label='Mean change')
axes[1, 0].set(xlabel='Test article rank by observed change', ylabel='Per-article NLL change (nats)',
               title='C   Selected shared field: 15 improve, 17 worsen')
axes[1, 0].legend(frameon=False); axes[1, 0].grid(axis='y', alpha=.18)
times = [comparison['direct_full_call_seconds'], comparison['autodiff_full_call_seconds']]
bars = axes[1, 1].bar(['Analytic / SciPy', 'Autodiff / Torch'], times, color=['#14648f', '#6f5595'], width=.5)
for bar, value in zip(bars, times):
    axes[1, 1].text(bar.get_x() + bar.get_width()/2, value + .08, f'{value:.3f} s', ha='center')
axes[1, 1].set(ylabel='Complete fit call wall time (seconds)', ylim=(0, 5.5),
               title='D   Same objective; both residuals qualified')
axes[1, 1].grid(axis='y', alpha=.18)
axes[1, 1].text(.5, .89, 'Different optimizer implementations; one CPU run', transform=axes[1, 1].transAxes,
                ha='center', fontsize=9, color='#555555')
fig.suptitle('Fixed-backbone shared field on pinned Pythia-14M\nActual Colab outcomes; all negative gates retained', fontsize=16)
fig.savefig(out / 'shared_field_results.png', dpi=180)
fig.savefig(out / 'shared_field_results.pdf')
plt.close(fig)
print(json.dumps(summary, indent=2))
