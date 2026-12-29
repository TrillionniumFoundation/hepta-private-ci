"""Plot frozen original-head147 test contrasts; no fit or candidate selection."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
stats = json.loads((HERE.parent / 'head147_v3/results/STATISTICS.json').read_text())
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                    'axes.spines.top': False, 'axes.spines.right': False,
                    'axes.spines.left': False, 'svg.fonttype': 'none'})
fig, axes = plt.subplots(1, 3, figsize=(13, 5), gridspec_kw={'wspace': .34})
contrasts = [('selected_direct minus selected_adam', 'Direct vs Adam (primary)', '#2463a3'),
             ('selected_direct minus e6', 'Direct vs original E6', '#b84d36'),
             ('selected_adam minus e6', 'Adam vs original E6', '#7c658d')]
for ax, metric, title, label in zip(axes, ['J', 'pooled_CVaR95', 'calls'],
        ['Risk-adjusted objective', 'Tail loss', 'Inclusive calls'],
        ['Difference in J · higher is better', 'Difference in CVaR95 · lower is better',
         'Difference in calls · lower is better']):
    ax.axvline(0, color='#738191', lw=1, linestyle='--')
    for y, (key, _, color) in enumerate(contrasts):
        item = stats['laws']['independent']['contrasts'][key][metric]
        point = item['point']; lo, hi = item['pointwise_percentile95']
        ax.errorbar(point, y, xerr=[[point-lo], [hi-point]], fmt='o',
                    color=color, markersize=7, capsize=5, elinewidth=2)
    ax.set_yticks(range(3), [row[1] for row in contrasts] if ax is axes[0] else [])
    ax.set_ylim(2.65, -.65)
    ax.tick_params(axis='y', length=0, pad=10)
    ax.set_title(title, loc='left', fontsize=12, fontweight='bold', pad=14)
    ax.set_xlabel(label, labelpad=10)
    ax.grid(axis='x', color='#e6edf4', linewidth=.7)
    ax.set_axisbelow(True)
axes[0].set_xlim(-.06, .025)
axes[1].set_xlim(-.04, .105)
axes[2].set_xlim(-.25, 1.4)
fig.suptitle('Original 147-parameter edits: both methods fail the test quality gates',
             x=.045, y=.965, ha='left', fontsize=15, fontweight='bold', color='#182b40')
fig.text(.045, .885, 'Independent model law · 64 new test worlds · actual saved E6 weights and original Actor',
         fontsize=10.5, color='#4e6072')
fig.text(.045, .055,
         'Bars: 4,000 paired whole-world bootstrap resamples; pointwise 95% intervals, conditional on frozen candidates.\n'
         'The primary Direct−Adam interval includes zero. Both methods increase tail loss and calls relative to E6.\n'
         'Both research staging checkpoints were restored byte for byte. These are model-law results, not market returns.',
         fontsize=9, color='#526273', va='bottom', linespacing=1.5)
fig.subplots_adjust(left=.195, right=.98, top=.76, bottom=.285)
for ext in ['png', 'svg']:
    fig.savefig(HERE / ('Hepta_WSP_Head147_V3_Comparison_20261225.' + ext), dpi=220, facecolor='white')
plt.close(fig)
