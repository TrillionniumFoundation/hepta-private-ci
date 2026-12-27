"""Plot the original T6 summaries without modifying any scientific record."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def plot(summary, destination):
    budgets = [256, 2048, 8192, 32768]
    fig, axes = plt.subplots(1, 2, figsize=(10.8, 4.5), constrained_layout=True)
    colors = {'observed_unconstrained': '#206a9d', 'observed_guarded': '#d27619', 'oracle': '#527e54'}
    labels = {'observed_unconstrained': 'Observed, unconstrained', 'observed_guarded': 'Observed, guarded', 'oracle': 'True-model oracle'}
    for arm in colors:
        rows = [summary['gain_over_zero_by_budget_arm'][str(b)][arm] for b in budgets]
        axes[0].plot(budgets, [r['mean'] for r in rows], marker='o', color=colors[arm], label=labels[arm], linestyle='--' if arm == 'oracle' else '-')
    axes[0].set_ylabel('Mean expected NDU gain over zero policy')
    axes[0].set_title('Observed learning and acceptance')
    axes[0].legend(frameon=False, loc='lower right', fontsize=9)
    rows = [summary['guarded_minus_unconstrained_same_budget'][str(b)] for b in budgets]
    means = [r['mean'] for r in rows]
    lower = [m - r['paired_stratified_percentile_95'][0] for m, r in zip(means, rows)]
    upper = [r['paired_stratified_percentile_95'][1] - m for m, r in zip(means, rows)]
    axes[1].errorbar(budgets, means, yerr=[lower, upper], marker='o', capsize=4, color='#76558b')
    axes[1].axhline(0, color='#666666', linewidth=0.8)
    axes[1].set_ylabel('Guarded minus unconstrained NDU')
    axes[1].set_title('No additional gain from the guard here')
    for ax in axes:
        ax.set_xscale('log', base=2)
        ax.set_xticks(budgets, ['256', '2,048', '8,192', '32,768'])
        ax.set_xlabel('Observed episodes per family')
        ax.grid(axis='y', alpha=0.2)
        ax.spines[['top', 'right']].set_visible(False)
    fig.suptitle('T6: 24 prespecified two-state families', fontsize=14)
    fig.supxlabel('Same-world development assessment; right: 95% descriptive paired bootstrap intervals', fontsize=9)
    fig.savefig(destination, metadata={'Date': None})
    plt.close(fig)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('summary', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    plot(json.loads(args.summary.read_text()), args.destination)
