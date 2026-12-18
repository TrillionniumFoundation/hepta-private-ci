"""Plot the complete fixed-cohort means from the executed independent reader."""
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
data = (ROOT/'independent_review/results_v1/RESULT.json').read_bytes()
if hashlib.sha256(data).hexdigest() != '8294e47bc6e3b3c963d1ac2f24dd6823ef34f1a3592d8721ba95e89d66bd77d2':
    raise ValueError('The independently checked results changed')
result = json.loads(data)
rows = {r['method']: r for r in result['groups'] if r['context'] == 'matched' and r['posterior'] == 'both'}
fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), constrained_layout=False)
colors = {'complete': '#1764AB', 'finish': '#C45922'}
for ax, metric, title in zip(axes, ('mse', 'cosine'), ('Feature MSE (lower is better)', 'Target cosine (higher is better)'), strict=True):
    for family, steps, label, marker in (('complete', (1, 7, 25), 'Complete uniform Euler grid', 'o'), ('finish', (0, 1, 7, 25), 'Fixed 25-grid prefix + Euler FINISH', 'D')):
        selected = [rows[family+'_'+str(k)] for k in steps]
        ax.plot([r['batch_nfe_per_path'] for r in selected], [r[metric] for r in selected], marker=marker,
                color=colors[family], label=label, linewidth=1.8, markersize=5,
                linestyle='-' if family == 'complete' else '--')
    baseline = result['baselines']['zero_standardized']['standardized_mse' if metric == 'mse' else 'raw_target_cosine_valid_mean']
    ax.axhline(baseline, color='#777777', linestyle=':', linewidth=1.2, label='Zero standardized-vector baseline')
    ax.set_title(title, fontsize=11)
    ax.set_xlabel('Decoder batch NFE per delivered path')
    ax.set_xlim(0, 53)
    ax.set_xticks((2, 4, 14, 16, 25, 50), ('2', '4', '14', '16', '25', '50'))
    ax.tick_params(axis='x', labelsize=8)
    ax.grid(axis='y', alpha=.18)
    ax.spines[['top', 'right']].set_visible(False)
axes[0].set_ylim(0, 8.6)
axes[1].set_ylim(.70, .91)
axes[0].annotate('Complete 7: 1.068', (14, rows['complete_7']['mse']), xytext=(18, 2.8), fontsize=9,
                 arrowprops={'arrowstyle': '-', 'color': colors['complete']}, color=colors['complete'])
axes[0].annotate('Prefix 7 + FINISH: 1.500', (16, rows['finish_7']['mse']), xytext=(23, 4.0), fontsize=9,
                 arrowprops={'arrowstyle': '-', 'color': colors['finish']}, color=colors['finish'])
fig.suptitle('Frozen image-feature reconstruction: actual decoder-call costs', fontsize=13, y=.98)
fig.legend(*axes[0].get_legend_handles_labels(), loc='lower center', bbox_to_anchor=(.5, .10), ncol=3, frameon=False, fontsize=8)
fig.text(.5, .035, 'Means of 3 fixed noise seeds × mean/sampled posterior; all reuse the same 8 images. No content-generalization estimate.\nIdentity input has MSE 0 and cosine ≈1; see the report. Costs exclude encoder, CLIP and service overhead.', ha='center', fontsize=8, color='#444444')
fig.subplots_adjust(top=.86, bottom=.27, wspace=.24, left=.06, right=.985)
for suffix in ('png', 'svg'):
    fig.savefig(ROOT/('QUALITY_VS_NFE.'+suffix), dpi=180, facecolor='white')
plt.close(fig)
print(json.dumps({'source_result_sha256': hashlib.sha256(data).hexdigest(), 'figures': ['QUALITY_VS_NFE.png', 'QUALITY_VS_NFE.svg']}))
