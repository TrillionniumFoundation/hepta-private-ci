"""Plot preserved qualification results; no algorithm execution or seed search."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parent
source = root / 'results_colab.json'
if not source.exists():
    source = root / 'results_local.json'
data = json.loads(source.read_text())
plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False})
fig, axes = plt.subplots(2, 2, figsize=(12, 8.6), constrained_layout=True)
teal, rust, navy = '#087f8c', '#c45831', '#263858'

h64 = next(x for x in data['ratio_conditions'] if x['horizon'] == 64)
rows = h64['sample_size_conditions']
ax = axes[0, 0]
ax.errorbar([x['batch'] for x in rows], [x['root_gradient']['mean'] for x in rows],
            yerr=[1.96*x['root_gradient']['standard_error'] for x in rows],
            marker='o', color=teal, capsize=3, label='Sample mean +/- 1.96 MC SE')
ax.axhline(h64['oracle']['root_gradient'], color=navy, linestyle='--', label='Exact root gradient')
ax.scatter([1, 2], [h64['exact_n1_gradient_expectation'], h64['exact_n2_gradient_expectation']],
           marker='D', color=rust, zorder=4, label='Exact estimator expectation, n=1/2')
ax.set(xscale='log', xlabel='Fresh iid batch size n', ylabel='Gradient',
       title='A  Finite-batch normalization bias (H=64)')
ax.legend(fontsize=8, loc='lower right')

ax = axes[0, 1]
at4096 = [next(s for s in x['sample_size_conditions'] if s['batch'] == 4096)
          for x in data['ratio_conditions']]
positions = np.arange(3)
ax.plot(positions, [x['root_gradient']['rmse'] for x in at4096], 'o-', color=teal, label='Observed RMSE')
ax.plot(positions, [x['finite_bound']['mean'] for x in at4096], 's--', color=rust, label='Mean conditional error bound')
ax.set(yscale='log', xticks=positions, xticklabels=['4', '64', '256'], xlabel='Horizon H',
       ylabel='Gradient error (log scale)', title='B  Variance and conservative bounds (n=4096)')
ax.legend(fontsize=8)

ax = axes[1, 0]
rr = data['roulette']['conditions']
ax.errorbar(positions-.05, [x['gradient']['mean'] for x in rr],
            yerr=[1.96*x['gradient']['standard_error'] for x in rr],
            fmt='o', color=teal, capsize=4, label='Sample mean +/- 1.96 MC SE')
ax.scatter(positions+.05, [x['expected_gradient'] for x in rr], marker='D', color=rust,
           label='Exact estimator expectation')
ax.axhline(data['roulette']['root_gradient'], color=navy, linestyle='--', label='Exact root gradient')
labels=['m=1; no hard cap', 'm=8; no hard cap', 'm=8; hard cap K=2']
ax.set(xticks=positions, xticklabels=labels, ylabel='Gradient', title='C  Reciprocal estimates: variance and hard cap')
for i, x in enumerate(rr):
    ax.text((i+.5)/3, .06, 'Mean work %.2f' % x['trajectory_draws']['mean'],
            transform=ax.transAxes, ha='center', fontsize=8)
ax.set_ylim(-.06, .11)
ax.legend(fontsize=8, loc='upper right')

ax = axes[1, 1]
used = set()
for run in data['training']['runs']:
    full = run['mode'] == 'full_score_and_pathwise'
    label = 'Score + pathwise (4 seeds)' if full else 'Omit score (4 seeds)'
    ax.plot(run['exact_loss_trace'], color=teal if full else rust, alpha=.65,
            label=label if label not in used else None)
    used.add(label)
ax.set(xlabel='Update', ylabel='Exact root risk cost', title='D  Toy optimization; all updates retained')
ax.legend(fontsize=8)

fig.suptitle('Bounded root-risk sampling qualification', fontsize=16)
fig.supxlabel('Synthetic two-context model; sufficient-statistic sampling; fixed seeds. Source: '+source.name,
              fontsize=9)
for extension in ('png', 'svg'):
    fig.savefig(root/('sampling_qualification.'+extension), dpi=180, facecolor='white')
plt.close(fig)
print('sampling_qualification.png / sampling_qualification.svg')
