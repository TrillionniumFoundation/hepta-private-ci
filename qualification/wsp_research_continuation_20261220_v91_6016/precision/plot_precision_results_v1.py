"""Plot only fixed completed results; no statistical resampling or model calls."""
from pathlib import Path
from fractions import Fraction
import gzip
import hashlib
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
raw = (ROOT / 'actual/outputs/RESULT.json').read_bytes()
result = json.loads(raw)
analysis_raw = (ROOT / 'SAVED_CAUSAL_AND_NDU_ANALYSIS.json').read_bytes()
analysis = json.loads(analysis_raw)
row_raw = (ROOT / 'causal_actual/outputs/ALL45_ACTUAL_MARGIN_AND_WEIGHT_CONTRIBUTIONS.json.gz').read_bytes()
rows = json.loads(gzip.decompress(row_raw))
OUT = ROOT / 'figures'
OUT.mkdir(exist_ok=True)
plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                     'svg.fonttype': 'none', 'savefig.dpi': 180})
fig, axes = plt.subplots(2, 2, figsize=(12, 8), constrained_layout=True)
colors = {'learned': '#007C91', 'independent': '#D05A38'}
endpoints = ['e6', 'target012_original_f64', 'target012_q147_RN32_read_f64']
names = ['E6 parent', 'Q edit: F64', 'Q edit: RN32 storage']
for ax, metric, title, ylabel in [
    (axes[0, 0], 'mean', '(a) Mean return', 'Mean return; higher is better'),
    (axes[0, 1], 'pooled_CVaR95_loss', '(b) Pooled loss CVaR95', 'Loss CVaR95; lower is better')]:
    for law in colors:
        y = [result['comparisons_display'][law][name][metric] for name in endpoints]
        ax.plot(range(3), y, marker='o', linewidth=2, color=colors[law], label=law + ' law')
    ax.set_xticks(range(3), names, rotation=10)
    ax.set_title(title, loc='left', fontweight='bold')
    ax.set_ylabel(ylabel)
    ax.grid(axis='y', alpha=.2)
axes[0, 0].legend(frameon=False)
order = sorted(analysis['causal']['learned']['negative_roots'], key=lambda x: x['root_difference']['display'])
world_names = [r['world'] for r in order]
for index, law in enumerate(colors):
    mapping = {x['world']: x['root_difference']['display'] for x in analysis['causal'][law]['negative_roots']}
    axes[1, 0].barh(np.arange(8) + (index - .5) * .35, [mapping[n] for n in world_names],
                   height=.33, color=colors[law], label=law + ' law')
axes[1, 0].set_yticks(range(8), [x.replace('development_', '') for x in world_names])
axes[1, 0].invert_yaxis()
axes[1, 0].set_xlabel('Root return change: RN32 minus original F64')
axes[1, 0].set_ylabel('Development world')
axes[1, 0].set_title('(c) All eight affected roots', loc='left', fontweight='bold')
axes[1, 0].grid(axis='x', alpha=.2)
axes[1, 1].scatter([1e9 * float(Fraction(x['old_score_gap_exact'])) for x in rows],
                   [1e9 * float(Fraction(x['new_score_gap_exact'])) for x in rows],
                   color='#5D4E9A', alpha=.65, s=32, edgecolors='white', linewidths=.4)
axes[1, 1].axhline(0, color='#555555', linewidth=1)
axes[1, 1].set_xlabel('Original chosen-vs-new action gap (1e-9)')
axes[1, 1].set_ylabel('After storage rounding: same score gap (1e-9)')
axes[1, 1].set_title('(d) All 45 action flips', loc='left', fontweight='bold')
axes[1, 1].grid(alpha=.15)
fig.suptitle('Storage precision can erase a successful weight edit', fontsize=16, fontweight='bold')
fig.supxlabel('177 fixed development worlds; original F64 Actor arithmetic. Full-network RN32 has identical root metrics.', fontsize=9)
for suffix in ('png', 'svg', 'pdf'):
    fig.savefig(OUT / ('target012_storage_precision.' + suffix))
plt.close(fig)
receipt = {'schema': 'fixed-precision-figure-provenance-v1', 'new_model_calls': 0,
           'no_confidence_interval_or_new_sample_claimed': True,
           'inputs': {name: {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
                      for name, data in [('RESULT.json', raw), ('SAVED_CAUSAL_AND_NDU_ANALYSIS.json', analysis_raw),
                                         ('ALL45_ACTUAL_MARGIN_AND_WEIGHT_CONTRIBUTIONS.json.gz', row_raw)]},
           'outputs': {p.name: {'bytes': p.stat().st_size, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                       for p in OUT.glob('target012_storage_precision.*')}}
(OUT / 'FIGURE_PROVENANCE.json').write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
print(json.dumps(receipt['outputs'], sort_keys=True))
