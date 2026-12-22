"""Render saved aggregate CSVs only; never run a policy or scientific target."""
from pathlib import Path
import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent / 'result_delivery'
with (ROOT / 'All_21_Comparisons.csv').open() as handle:
    rows = list(csv.DictReader(handle))
arms = list(dict.fromkeys(row['arm'] for row in rows))
lookup = {(row['arm'], row['comparison']): row for row in rows}
labels = ['Direct Q147', 'Direct Belief49', 'Direct Joint196',
          'PGD 20', 'PGD 100', 'PGD 500', 'PGD 2000']
fig, axes = plt.subplots(1, 2, figsize=(11.7, 5.7), sharey=True)
for ax, metric, title in zip(axes, ('mean', 'cvar95'),
        ('Expected task payoff gain', 'Pooled CVaR95 of loss change')):
    for shift, relation, color, name in ((-.18, 'old_vs_parent', '#a44a3f', 'Saved old policy'),
            (.18, 'filtered_vs_parent', '#207567', 'Joint-safe action filter')):
        values = [float(lookup[(arm, relation)][metric + '_delta_display']) for arm in arms]
        ax.barh([i + shift for i in range(7)], values, height=.33, color=color, label=name)
        for i, value in enumerate(values):
            offset = .002 if metric == 'mean' else .004
            ax.text(value + (offset if value >= 0 else -offset), i + shift,
                f'{value:+.4f}', ha='left' if value >= 0 else 'right', va='center', fontsize=8)
    ax.axvline(0, color='#333333', linewidth=.8)
    ax.set_title(title, fontsize=12)
    ax.grid(axis='x', alpha=.2)
    ax.set_axisbelow(True)
    ax.set_xlabel('Change relative to E6 parent')
axes[0].set_yticks(range(7), labels)
axes[0].invert_yaxis()
axes[0].set_xlim(-.085, .052)
axes[1].set_xlim(-.052, .208)
axes[1].text(.99, .02, 'Lower CVaR is better', transform=axes[1].transAxes,
    ha='right', va='bottom', fontsize=9)
fig.suptitle('Seven saved directions contain useful actions after a joint-safe filter', fontsize=14)
handles, legend_labels = axes[0].get_legend_handles_labels()
fig.legend(handles, legend_labels, loc='lower center', ncol=2, bbox_to_anchor=(.5, .06))
fig.text(.5, .02, '177 exposed own-law worlds; explicit state-action controllers. No new weights or independent validation.',
    ha='center', fontsize=9)
fig.tight_layout(rect=(0, .13, 1, .94))
fig.savefig(ROOT / 'Seven_Arm_Saved_Result_Comparison.svg')
fig.savefig(ROOT / 'Seven_Arm_Saved_Result_Comparison.png', dpi=150)
plt.close(fig)
