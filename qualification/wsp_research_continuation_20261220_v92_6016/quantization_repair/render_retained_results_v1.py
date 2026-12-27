"""Render already frozen results; no model, solver, DP, or new worlds."""
from pathlib import Path
from fractions import Fraction
import hashlib
import json
import time

B = Path(__file__).resolve().parent
t, c = time.perf_counter(), time.process_time()
pins = {
    'solve_actual/RESULT.json': '54347f7bba436dd07616dd7c5b786dfc31c32d32a7b315fb1e5593e2c1401e04',
    'evaluation_actual/RESULT.json': '6607110bbf714987fd85b20c8e0aa851a0f612ecd1a45c9a1c69825c13494c36',
    'posthoc_actual/RESULT.json': '9d7bb3bcc6dd738f8753993468c56bf54e9b603120eee2191ae27945f17bd25e',
    'posthoc_actual/NDU_FRONTIERS.json': '9d0c0f348d5c595a5abf933fb7835a403964e8d7b79eaf5bfa6ee63ba0f841aa',
    'posthoc_actual/PER_WORLD_COMPARISON.json': 'cb1d4731b8fc2e14ec2506b6ab18acb27eceff37b6364b5b74f5d946e0d1ec3a',
}
d, inputs = {}, {}
for name, sha in pins.items():
    raw = (B/name).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == sha, name
    d[name] = json.loads(raw)
    inputs[name] = {'bytes': len(raw), 'sha256': sha}
s, e, p, f, w = (d[name] for name in pins)
assert e['classification'] == 'DEVELOPMENT_QUALITY_PASSED'
assert len(w) == 177 and sum(x['states'] for x in w) == 76984
assert sum(x['action_differences_vs_old_F64'] for x in w) == 1
assert all(x['laws'][law]['PMF_exactly_equal_old_F64'] and x['laws'][law]['calls_exactly_equal_old_F64'] for x in w for law in f)
assert Fraction(s['endpoint']['actual_parent_center_norm_squared_exact']) <= Fraction(s['endpoint']['radius_squared_exact'])
ADAM = 'adam_anchor_occupancy_r0.0001_lr0.001_s1000_a0.25'
methods = [
    ('E6 父模型', 'E6 parent', 'e6', '#64748b'),
    ('旧 F64 成功候选', 'Old F64', 'target_012', '#2563eb'),
    ('旧候选直接 RN32', 'Naive RN32', 'target012_q147_RN32_read_f64', '#ea580c'),
    ('本轮余量修复 RN32', 'Guarded RN32', 'target012_quantization_guard_RN32', '#059669'),
    ('既有 Adam 端点', 'Retained Adam', ADAM, '#7c3aed'),
]
table = ['| 法则 | 端点 | 根收益均值 ↑ | pooled CVaR95 损失 ↓ | 期望调用数 ↓ |', '|---|---|---:|---:|---:|']
for law in ('learned', 'independent'):
    for label, _, key, _ in methods:
        r = p['aggregate_rounded_display'][law][key]
        table.append(f"| {law} | {label} | {r['mean']:.12f} | {r['pooled_CVaR95_loss']:.12f} | {r['calls']:.12f} |")
(B/'QUALITY_TABLE.md').write_text('\n'.join(table)+'\n')
regressions = [{'world': x['name'], 'law': law, 'CVaR95_increase': x['laws'][law]['CVaR95_delta_vs_E6']}
               for x in w for law in f if Fraction(x['laws'][law]['CVaR95_delta_vs_E6']['exact']) > 0]
assert len(regressions) == 4
summary = {'schema': 'wsp-v92-publication-summary-v1', 'source_results': inputs,
           'scope': '177 exposed development worlds; RN32 Q147 storage read by unchanged F64 Actor',
           'actual_gate': e['actual_gate'], 'quality_by_law': e['quality_by_law'],
           'aggregate': p['aggregate_rounded_display'], 'policy_comparison': p['policy_comparison'],
           'per_world_CVaR_regressions': regressions, 'marginal_actual_costs': p['marginal_actual_costs'],
           'minimum_norm_optimality_proved': False, 'independent_confirmation': False,
           'production_adoption': False, 'new_science_in_this_publisher': 0}
(B/'SUMMARY.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2)+'\n')

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, FormatStrFormatter
import numpy as np
plt.rcParams.update({'font.size': 10, 'axes.titlesize': 11, 'figure.dpi': 140,
                     'savefig.dpi': 180, 'axes.spines.top': False,
                     'axes.spines.right': False, 'svg.fonttype': 'none'})
out = B/'figures'
out.mkdir(exist_ok=True)
fig, axes = plt.subplots(2, 3, figsize=(12.4, 6.5), layout='constrained')
metrics = [('mean', 'Expected payoff (higher is better)'),
           ('pooled_CVaR95_loss', 'Pooled CVaR95 loss (lower is better)'),
           ('calls', 'Expected calls (lower is better)')]
for i, law in enumerate(('learned', 'independent')):
    for col, (metric, title) in enumerate(metrics):
        ax = axes[i, col]
        for y, (_, _, key, color) in enumerate(methods):
            ax.scatter(p['aggregate_rounded_display'][law][key][metric], y, s=68,
                       color=color, edgecolors='white', linewidths=.8, zorder=3)
        ax.set_yticks(range(5), [m[1] for m in methods] if col == 0 else ['']*5)
        ax.set_ylim(4.7, -.7)
        ax.grid(axis='x', color='#e2e8f0', linewidth=.7)
        ax.set_title(title)
        ax.ticklabel_format(axis='x', style='plain', useOffset=False)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
        ax.xaxis.set_major_formatter(FormatStrFormatter('%.2f' if metric == 'calls' else '%.3f'))
        if col == 0: ax.set_ylabel(law.capitalize(), fontweight='bold')
fig.suptitle('Storage-aware Q147 repair recovers the F64 endpoint', fontsize=16, fontweight='bold')
fig.supxlabel('177 exposed development worlds; RN32 parameter storage, original F64 Actor. Old F64 and repaired distributions are exactly equal.', fontsize=9)
for ext in ('png', 'svg'):
    fig.savefig(out/f'endpoint_quality.{ext}', metadata={'Date': None} if ext == 'svg' else {})
plt.close(fig)

fig, ax = plt.subplots(figsize=(8.6, 5.4), layout='constrained')
kappa = np.linspace(0, .6, 301)
thresholds = []
for law, color in (('learned', '#2563eb'), ('independent', '#7c3aed')):
    q = f[law][ADAM]['c_threshold_at_given_kappa']
    threshold = q['intercept']['display']+q['slope']['display']*kappa
    thresholds.append(threshold)
    ax.plot(kappa, threshold, color=color, linewidth=2.2, label=f'{law}: equal utility')
joint = np.maximum.reduce([*thresholds, np.zeros_like(kappa)])
ax.fill_between(kappa, joint, .025, color='#a7f3d0', alpha=.58)
ax.text(.27, .0205, 'Repair has at least Adam utility\nunder both laws', color='#065f46', fontsize=11)
ax.text(.025, .0017, 'Adam has higher mean at zero risk / call penalty', color='#475569', fontsize=9)
ax.set(xlim=(0, .6), ylim=(0, .025), xlabel=r'Risk weight $\kappa$', ylabel='Additional cost per call c')
ax.grid(color='#e2e8f0', linewidth=.7)
ax.legend(frameon=False, loc='upper right')
ax.set_title('The edit / training comparison depends on the global objective', fontsize=13, fontweight='bold', pad=13)
fig.supxlabel('Exact retained-PMF comparison on 177 exposed worlds; different discovery information and compute. No generalization claim.', fontsize=8)
for ext in ('png', 'svg'):
    fig.savefig(out/f'ndu_adam_frontier.{ext}', metadata={'Date': None} if ext == 'svg' else {})
plt.close(fig)
outputs = {}
for path in [B/'QUALITY_TABLE.md', B/'SUMMARY.json', *sorted(out.iterdir())]:
    raw = path.read_bytes()
    outputs[str(path.relative_to(B))] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
receipt = {'schema': 'wsp-v92-retained-render-v1', 'inputs': inputs, 'outputs': outputs,
           'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           'new_model_or_solver_or_DP_calls': 0, 'new_worlds': 0,
           'CPU_seconds_before_receipt': time.process_time()-c,
           'wall_seconds_before_receipt': time.perf_counter()-t}
(B/'REPORT_RENDER_RECEIPT.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+'\n')
print(json.dumps({'outputs': outputs, 'CPU': receipt['CPU_seconds_before_receipt'], 'wall': receipt['wall_seconds_before_receipt']}))
