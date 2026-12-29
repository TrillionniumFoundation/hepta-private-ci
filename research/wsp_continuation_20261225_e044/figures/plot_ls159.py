"""Plot the prespecified independent-law paired comparisons, without refitting."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
statistics = json.loads((HERE.parent / 'ls159/results/STATISTICS.json').read_text())
contrasts = statistics['laws']['independent']['contrasts']
rows = [('direct_raw minus adam_raw', 'Direct − Adam'),
        ('direct_raw minus e6', 'Direct − E6'),
        ('adam_raw minus e6', 'Adam − E6')]
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                     'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.spines.left': False, 'axes.edgecolor': '#ccd5df',
                     'svg.fonttype': 'none'})
fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), gridspec_kw={'wspace': .38})
fig.patch.set_facecolor('white')
for ax, metric, color, title, xlabel in zip(
        axes, ['J', 'calls'], ['#1767a3', '#ba561e'],
        ['Risk-adjusted objective', 'Inclusive calls'],
        ['Difference in J  ·  higher is better', 'Difference in calls  ·  lower is better']):
    ax.axvline(0, color='#6d7783', lw=1, linestyle='--')
    for y, (key, label) in enumerate(rows):
        item = contrasts[key][metric]
        point = item['point']
        lo, hi = item['pointwise_percentile95']
        ax.errorbar(point, y, xerr=[[point-lo], [hi-point]], fmt='o',
                    color=color, markersize=7, capsize=5, elinewidth=2)
    ax.set_yticks(range(len(rows)), [row[1] for row in rows])
    ax.invert_yaxis()
    ax.set_ylim(2.6, -.6)
    ax.tick_params(axis='y', length=0, pad=8)
    ax.set_title(title, loc='left', fontsize=12, fontweight='bold', pad=14)
    ax.set_xlabel(xlabel, labelpad=10)
    ax.grid(axis='x', color='#e8edf2', linewidth=.7)
    ax.set_axisbelow(True)
axes[0].set_xlim(-.095, .037)
axes[1].set_xlim(-.15, 3.0)
fig.suptitle('LS159: precise surrogate fitting did not pass the policy budget',
             x=.055, y=.97, ha='left', fontsize=15, fontweight='bold', color='#182b40')
fig.text(.055, .89, 'Real E6 checkpoint · 64 new test worlds · independent model law',
         fontsize=10.5, color='#4e6072')
fig.text(.055, .065,
         'Points: exact pooled-distribution differences. Bars: paired whole-world 95% percentile bootstrap (4,000 resamples).\n'
         'Intervals are pointwise, conditional on frozen candidates; no simultaneous inference. Both selected policies reverted to E6.\n'
         'Controlled finite-world experiment; these values are not observed market returns.',
         fontsize=8.5, color='#526273', va='bottom', linespacing=1.5)
fig.subplots_adjust(left=.15, right=.97, top=.77, bottom=.29)
for extension in ['png', 'svg']:
    fig.savefig(HERE / ('Hepta_WSP_LS159_Paired_Comparisons_20261225.' + extension),
                dpi=220, facecolor='white')
plt.close(fig)
