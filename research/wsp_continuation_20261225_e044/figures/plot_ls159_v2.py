"""Render frozen v2 primary contrasts; no fitting or candidate selection."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
stats = json.loads((HERE.parent / 'ls159_v2/results/STATISTICS.json').read_text())
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                    'axes.spines.top': False, 'axes.spines.right': False,
                    'axes.spines.left': False, 'svg.fonttype': 'none'})
fig, axes = plt.subplots(1, 3, figsize=(12, 4.5), gridspec_kw={'wspace': .34})
for ax, metric, title, label in zip(axes, ['mean', 'J', 'calls'],
        ['Mean payoff', 'Risk-adjusted objective', 'Inclusive calls'],
        ['Difference in mean', 'Difference in J', 'Difference in calls']):
    ax.axvline(0, color='#6d7783', lw=1, linestyle='--')
    for y, (law, color) in enumerate([('learned', '#1767a3'), ('independent', '#b04a31')]):
        item = stats['laws'][law]['contrasts']['selected_direct minus noprice_direct'][metric]
        point = item['point']; lo, hi = item['pointwise_percentile95']
        ax.errorbar(point, y, xerr=[[point-lo], [hi-point]], fmt='o',
                    color=color, markersize=7, capsize=5, elinewidth=2)
    ax.set_yticks([0, 1], ['Learned law', 'Independent law'] if ax is axes[0] else [])
    ax.set_ylim(1.5, -.5)
    ax.tick_params(axis='y', length=0, pad=8)
    ax.set_title(title, loc='left', fontsize=12, fontweight='bold', pad=14)
    ax.set_xlabel(label, labelpad=10)
    ax.grid(axis='x', color='#e8edf2', linewidth=.7)
    ax.set_axisbelow(True)
axes[0].set_xlim(-.15, .06)
axes[1].set_xlim(-.09, .11)
axes[2].set_xlim(-2.7, .15)
fig.suptitle('LS159 v2: fewer calls, but no independent mean-payoff gain',
             x=.045, y=.97, ha='left', fontsize=15, fontweight='bold', color='#182b40')
fig.text(.045, .89, 'Primary contrast: selected direct edit minus no-price selection (E6) · 64 new test worlds',
         fontsize=10.5, color='#4e6072')
fig.text(.045, .065,
         'Bars: 4,000 paired whole-world bootstrap resamples; pointwise 95% intervals, conditional on frozen candidates.\n'
         'Direct and Adam selections have identical test PMFs. Both fail the finite-test mean budget in both laws.\n'
         'Controlled model-law results, not observed market returns. All raw candidates and failed gates are retained.',
         fontsize=8.5, color='#526273', va='bottom', linespacing=1.5)
fig.subplots_adjust(left=.135, right=.98, top=.77, bottom=.29)
for ext in ['png', 'svg']:
    fig.savefig(HERE / ('Hepta_WSP_LS159_V2_Price_Comparison_20261225.' + ext), dpi=220, facecolor='white')
plt.close(fig)
