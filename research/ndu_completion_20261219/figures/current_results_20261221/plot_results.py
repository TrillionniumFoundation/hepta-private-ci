"""Plot saved public results only. No model import, evaluation, sampling or training."""
from pathlib import Path
import hashlib
import json
import platform

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCES = {
    'selected': 'selected_trajectory_evaluation_results_20261221/policy_summary.json',
    'retained': 'selected_trajectory_evaluation_results_20261221/retained_policy_summary.json',
    'wholepath': 'low_cost_control_20261220/raw_f64_wholepath_results_20261221/projection/RESULTS.json',
    'groups': 'low_cost_control_20261220/raw_f64_wholepath_results_20261221/projection/GROUPS_15.json',
    'paired': 'factorized_exact_paired_training_results_20261221/RESULTS.json',
}

def identity(path):
    b = path.read_bytes()
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

pins = {name: {'path': path, **identity(ROOT / path)} for name, path in SOURCES.items()}
records = {name: json.loads((ROOT / path).read_text()) for name, path in SOURCES.items()}
for suffix in ['png', 'svg', 'pdf']:
    assert not (HERE / ('Hepta_NDU_Current_Results_20261221.' + suffix)).exists(), 'output exists'
assert not (HERE / 'PLOT_DATA.json').exists(), 'plot data exists'

modes = ['stochastic', 'greedy', 'actual']
policies = ['path_zero', 'path_loo', 'event_bound_loo']
new = {(x['policy'], x['mode']): x['utility'] for x in records['selected'] if x['seed'] == 'pooled'}
old = {x['mode']: x['utility'] for x in records['retained'] if x['seed'] == 'pooled' and x['policy'] == 'joint'}
assert len(new) == 9 and len(old) == 3
deltas = [{'policy': p, 'mode': m, 'new_J': new[p, m], 'old_J': old[m],
           'delta_J': new[p, m] - old[m]} for p in policies for m in modes]
configs = ['static_T', 'legacy_F64_softmax', 'F64_direct_logits', 'guarded_NumPy', 'guarded_HIA_fused']
whole = records['wholepath']
assert whole['actual_counts']['completed_workers'] == 75 and len(records['groups']) == 15
count = whole['formal_request_identities']
assert count == 57345
latency = [{'config': k, 'mean_wall_us': whole['formal_totals'][k]['wall_ns'] / count / 1000,
            'formal_paths': count, 'formal_macs': whole['formal_totals'][k]['macs'],
            'group_means': [{'seed': g['seed'], 'round': g['round'],
                'mean_wall_us': g['formal_sums'][k]['wall_ns'] / g['counts']['formal_primary_pairs'] / 1000}
                for g in records['groups']]} for k in configs]
seeds = records['paired']['seeds']
assert [s['seed'] for s in seeds] == [1103, 2207, 3301]
ratios = []
for s in seeds:
    for phase, values in [('Forward', s['update_forward']), ('Backward', s['backward']), ('Whole fit', s['fit_timing'])]:
        dk, sk = ('dense_joint', 'shared_joint') if phase == 'Whole fit' else ('dense', 'shared')
        a, b = values[dk]['wall_seconds'], values[sk]['wall_seconds']
        ratios.append({'seed': s['seed'], 'phase': phase, 'dense_wall_seconds': a,
                       'shared_wall_seconds': b, 'shared_over_dense': b / a})

plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.titlesize': 12,
    'axes.labelsize': 10, 'axes.spines.top': False, 'axes.spines.right': False,
    'axes.spines.left': False, 'axes.edgecolor': '#a8b1ba', 'axes.labelcolor': '#273440',
    'xtick.color': '#40505e', 'ytick.color': '#273440', 'grid.color': '#dde3e8',
    'svg.fonttype': 'none', 'svg.hashsalt': 'ndu-current-results-20261221', 'pdf.fonttype': 42})
fig, axes = plt.subplots(3, 1, figsize=(10.5, 12.4), gridspec_kw={'height_ratios': [1, 1.28, 1.05]})
fig.subplots_adjust(top=.855, bottom=.14, left=.23, right=.94, hspace=.80)
fig.suptitle('NDU output control: quality and cost must both improve', fontsize=16, fontweight='bold', y=.975)
fig.text(.5, .943, 'Three separate saved experiments; all comparisons and negative results retained',
         ha='center', fontsize=10, color='#526272')

ax = axes[0]
colors = {'stochastic': '#246aa5', 'greedy': '#178678', 'actual': '#bd6a2b'}
labels = {'stochastic': 'Stochastic expectation', 'greedy': 'Greedy expectation', 'actual': 'Actual sampled path'}
for j, mode in enumerate(modes):
    y = [i + (j - 1) * .23 for i in range(3)]
    vals = [new[p, mode] - old[mode] for p in policies]
    ax.barh(y, vals, height=.20, color=colors[mode], label=labels[mode], zorder=3)
    for yi, value in zip(y, vals):
        ax.text(value + (.00007 if value >= 0 else -.00007), yi,
                f'{value * 1000:+.2f}', va='center', ha='left' if value >= 0 else 'right',
                fontsize=8.5, color='#273440')
ax.axvline(0, color='#667481', lw=1)
ax.set_yticks(range(3), ['Zero baseline', 'LOO baseline', 'Event-bound LOO'])
ax.invert_yaxis()
ax.set_xlim(-.0046, .0028)
ax.xaxis.set_major_formatter(FuncFormatter(lambda x, pos: f'{x * 1000:.1f}'))
ax.grid(axis='x', zorder=0)
ax.set_xlabel('ΔJ vs original joint (×10⁻³); 359 reused development inputs')
ax.set_title('A   Selected-path training: expected utility remains lower', loc='left', pad=36)
ax.legend(loc='lower left', bbox_to_anchor=(0, 1.02), ncol=3, frameon=False,
          fontsize=8, columnspacing=1.0, handlelength=1.3)

ax = axes[1]
config_labels = ['Static T', 'Legacy F64 softmax', 'Direct F64 logits', 'Guarded NumPy', 'Guarded fused HIA']
config_colors = ['#a5afb8', '#6f8da5', '#327bb3', '#9b83b8', '#2c977d']
for i, entry in enumerate(latency):
    ax.barh(i, entry['mean_wall_us'], color=config_colors[i], height=.65, alpha=.82, zorder=2)
    for j, group in enumerate(entry['group_means']):
        ax.scatter(group['mean_wall_us'], i + ((j % 5) - 2) * .07,
                   s=12, color='#172e40', edgecolor='white', linewidth=.35, alpha=.72, zorder=4)
    ax.text(181, i, f"{entry['mean_wall_us']:.2f}", ha='right', va='center', fontsize=10, fontweight='bold')
ax.set_yticks(range(5), config_labels)
ax.invert_yaxis()
ax.set_xlim(0, 185)
ax.grid(axis='x', zorder=0)
ax.set_xlabel('Wall time per recorded full path (μs); 57,345 formal paths per configuration')
ax.set_title('B   HIA beats the matched guard, but not direct F64 or static T', loc='left', pad=19)
ax.text(0, 1.02, 'Bars: pooled means. Dots: all 15 seed × round means, not confidence intervals.',
        transform=ax.transAxes, fontsize=8.5, color='#526272')

ax = axes[2]
phase_names = ['Forward', 'Backward', 'Whole fit']
seed_colors = ['#246aa5', '#178678', '#bd6a2b']
ax.axhspan(.30, 1, color='#e8f3f0', zorder=0)
ax.axhspan(1, 1.43, color='#f8eeea', zorder=0)
for j, seed in enumerate([1103, 2207, 3301]):
    ys = [next(x['shared_over_dense'] for x in ratios if x['seed'] == seed and x['phase'] == p)
          for p in phase_names]
    xs = [i + (j - 1) * .11 for i in range(3)]
    ax.plot(xs, ys, marker='o', ms=6, linewidth=.9, alpha=.9, color=seed_colors[j], label=str(seed), zorder=3)
ax.axhline(1, color='#667481', linewidth=1, linestyle='--')
ax.set_xticks(range(3), phase_names)
ax.set_xlim(-.4, 2.4)
ax.set_ylim(.3, 1.43)
ax.set_ylabel('Shared / dense wall time')
ax.grid(axis='y', zorder=0)
ax.set_title('C   Shared graph: forward slower, backward and whole fit faster', loc='left', pad=16)
ax.legend(title='Fixed seed', loc='lower center', bbox_to_anchor=(.50, -.40), ncol=3,
          frameon=False, fontsize=9, title_fontsize=9)
ax.text(.98, .93, '> 1: slower', transform=ax.transAxes, ha='right', fontsize=9, color='#895642')
ax.text(.98, .08, '< 1: faster', transform=ax.transAxes, ha='right', fontsize=9, color='#276e5c')
fig.text(.04, .018, 'Saved results only • no new model execution • repeated inputs are not independent samples\n'
        'Recorded paths include state/check/logging work; whole-fit windows include sealing; only three training pairs.',
        fontsize=8.5, color='#526272', va='bottom')

prefix = HERE / 'Hepta_NDU_Current_Results_20261221'
fig.savefig(prefix.with_suffix('.png'), dpi=180, facecolor='white')
fig.savefig(prefix.with_suffix('.svg'), facecolor='white', metadata={'Date': None})
fig.savefig(prefix.with_suffix('.pdf'), facecolor='white', metadata={'CreationDate': None, 'ModDate': None})
plt.close(fig)
data = {'schema': 'hepta.ndu.saved-results-figure.v1', 'scientific_execution': False,
    'source_commit': 'c37101407e0c298bbbba8fed5abe74510eb90489',
    'inputs': pins, 'selected_deltas': deltas, 'wholepath_latency': latency, 'paired_wall_ratios': ratios,
    'runtime': {'python': platform.python_version(), 'matplotlib': matplotlib.__version__},
    'scope': ['No new inference, training, RNG draws, scoring or bootstrap',
              '359 development inputs and 3823 timing inputs are reused',
              'Fifteen timing groups are observations, not confidence intervals',
              'Three paired fits on a shared host; whole-fit timing includes sealing']}
(HERE / 'PLOT_DATA.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
for name, path in SOURCES.items():
    assert identity(ROOT / path) == {k: pins[name][k] for k in ['bytes', 'sha256']}, path
files = ['plot_results.py', 'PLOT_DATA.json'] + ['Hepta_NDU_Current_Results_20261221.' + x for x in ['png', 'svg', 'pdf']]
manifest = {'files': {p: identity(HERE / p) for p in files}, 'input_files_unchanged': True,
            'scientific_execution': False, 'plot_count': 3, 'panel_count': 3}
(HERE / 'MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n')
print(json.dumps(manifest))
