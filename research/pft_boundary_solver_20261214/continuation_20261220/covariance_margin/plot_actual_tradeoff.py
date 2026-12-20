"""Plot independently reviewed fixed-case covariance experiments."""
import argparse
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-prefix', type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    review = json.loads((source/'actual_readback_v1/INDEPENDENT_READBACK.json').read_text())
    assert review['passed'] and len(review['records']) == 9
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 12.5,
                         'axes.spines.top': False, 'axes.spines.right': False,
                         'svg.fonttype': 'none'})
    fig, axes = plt.subplots(1, 3, figsize=(16.8, 7), dpi=180)
    fig.set_facecolor('#fafbf8')
    fig.subplots_adjust(left=.065, right=.98, bottom=.24, top=.70, wspace=.37)
    fig.text(.065, .94, 'Reference covariance trades parameter size for smaller output drift',
             fontsize=22, weight='bold', color='#183b4b')
    fig.text(.065, .875, 'Pythia-14M  |  fixed readout, targets and hard protection  |  128 reference contexts',
             fontsize=13.5, color='#496674')
    colors = ['#355f7d', '#cf6b32', '#43856d']
    fields = ['euclidean_proposal_energy', 'actual_reference_mean_kl', 'actual_retention_nll_change']
    titles = ['Euclidean parameter energy', 'Actual reference KL divergence', 'New observation-panel NLL change']
    labels = ['Half squared update norm', 'Mean KL from parent (nats)', 'Mean change vs parent (nats/token)']
    for case, length, color in zip(['case_01', 'case_02', 'case_03'], [9, 17, 33], colors):
        rows = sorted([r for r in review['records'] if r['case'] == case], key=lambda r: r['penalty'])
        assert [r['penalty'] for r in rows] == [0., 1., 10.]
        for ax, field in zip(axes, fields):
            ax.plot(range(3), [r[field] for r in rows], marker='o', markersize=7,
                    color=color, linewidth=2.2, label=f'{length} target tokens incl. EOS')
    for ax, title, label in zip(axes, titles, labels):
        ax.set_facecolor('#fafbf8'); ax.set_title(title, loc='left', fontsize=13.4, weight='bold', pad=15)
        ax.set_xticks(range(3), ['0', '1', '10']); ax.set_xlabel('Covariance weight κ', labelpad=10)
        ax.set_ylabel(label); ax.grid(axis='y', alpha=.2); ax.set_axisbelow(True)
    axes[0].set_yscale('log'); axes[0].set_ylim(.014, 1.3)
    axes[1].set_yscale('log'); axes[1].set_ylim(.00018, .12)
    axes[2].axhline(0, color='#777777', linewidth=1)
    axes[2].set_ylim(-.035, .003)
    fig.legend(*axes[0].get_legend_handles_labels(), loc='upper center',
               bbox_to_anchor=(.52, .825), ncol=3, frameon=False, fontsize=12)
    fig.text(.065, .13, 'All 9 target sequences are correct. Joint target + protection passes: 8/9; the original 33-token κ=0 failure is retained.',
             fontsize=11.7, color='#496674')
    fig.text(.065, .08, 'The new 64-context observation panel excludes fitting and selection. Its NLL improves in all 9 arms; κ is not monotonically better.',
             fontsize=11.7, color='#496674')
    fig.text(.065, .03, 'This panel differs from the earlier panel that degraded. Results are kept separate; finite reference preservation does not establish generalization.',
             fontsize=11.7, color='#496674')
    args.output_prefix.parent.mkdir(parents=True, exist_ok=True)
    for extension in ['png', 'svg']:
        fig.savefig(args.output_prefix.with_suffix('.'+extension), facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == '__main__':
    main()
