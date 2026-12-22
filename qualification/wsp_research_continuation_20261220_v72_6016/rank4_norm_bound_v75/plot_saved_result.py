"""Render only saved aggregate results; no model, solver, or witness generation."""
from pathlib import Path
import hashlib
import json
import math
import os

os.environ.setdefault('MPLCONFIGDIR', '/tmp/wsp601614-norm-v75-mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parent
source = root / 'actual/RESULT.json'
raw = source.read_bytes()
assert hashlib.sha256(raw).hexdigest() == 'ab5f53fa21f7356342d23eeddbba44f55abdf4cf34b1395a50e2c7c64759537d'
result = json.loads(raw)
out = root / 'figures'
out.mkdir(exist_ok=True)
paths = [out/'Pocket4_Fixed_Contract_Norm_Budget.png', out/'Pocket4_Fixed_Contract_Norm_Budget.svg']
assert all(not p.exists() for p in paths)
values = [
    math.sqrt(result['global_budget_squared']['display']),
    math.sqrt(result['layer_budget_squared']['display']),
    result['approximate_contract_lower_bound']['display'],
    result['exact_dual_lower_bound_display'],
    math.sqrt(result['numpy_CPU_effective_delta_squared']['display']),
]
labels = [
    'Allowed global norm', 'Allowed layer norm',
    'Required norm: response error <= 0.001',
    'Required norm: exact responses', 'Saved candidate: CPU F32 effective norm',
]
colors = ['#356d9b', '#356d9b', '#c57622', '#bc4f34', '#683b82']
plt.rcParams.update({'font.family':'DejaVu Sans', 'font.size':10, 'svg.fonttype':'none'})
fig, ax = plt.subplots(figsize=(10.5, 4.4), layout='constrained')
for y, (value, color) in enumerate(zip(values, colors)):
    ax.plot(value, y, marker='o', markersize=9, color=color)
    ax.annotate(f'{value:.6g}', (value, y), xytext=(8, 0), textcoords='offset points',
                ha='left', va='center', color=color, weight='bold')
ax.axvline(values[1], color='#356d9b', linestyle='--', alpha=.55)
ax.set_xscale('log')
ax.set_xlim(.025, 90)
ax.set_ylim(4.7, -.7)
ax.set_yticks(range(5), labels)
ax.set_xlabel('Frobenius norm relative to the actual stored parent (log scale)')
ax.set_title('Pocket4: fixed response targets exceed the existing weight budget', loc='left', weight='bold', pad=14)
ax.grid(axis='x', color='#d9dfe5', linewidth=.7, alpha=.8)
ax.set_axisbelow(True)
for side in ('top', 'right', 'left'):
    ax.spines[side].set_visible(False)
ax.tick_params(axis='y', length=0, pad=10)
fig.text(.01, -.025,
         '72 frozen inputs / 504 activation columns. Bounds use saved exact integers. '
         'This rejects the fixed response contract; it is not a bound on all task improvements.',
         fontsize=8.3, color='#4f5965')
fig.savefig(paths[0], dpi=200, bbox_inches='tight')
fig.savefig(paths[1], bbox_inches='tight', metadata={'Date':None})
plt.close(fig)
record = {'schema':'wsp-saved-norm-figure-v1', 'input_sha256':hashlib.sha256(raw).hexdigest(),
          'new_scientific_executions':0, 'values_are_display_approximations':True,
          'exact_acceptance_uses_original_rationals_not_plot_values':True,
          'plot_values':dict(zip(labels, values)),
          'outputs':[{'path':p.name,'bytes':p.stat().st_size,
                      'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths]}
with (out/'FIGURE_PROVENANCE.json').open('x') as stream:
    json.dump(record, stream, indent=2, sort_keys=True)
    stream.write('\n')
print(json.dumps(record))
