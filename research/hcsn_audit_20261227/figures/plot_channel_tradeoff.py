"""Plot retained feasible-target results without rerunning dynamics or training."""
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
HCSN = REPO / 'tools/hcsn'
PACKAGES = ('feasible_target_control_20261227', 'pareto_shared_control_20261227',
            'curvature_pareto_control_20261227')


def read_results():
    records, arrays, identities = [], [], {}
    for name in PACKAGES:
        folder = HCSN / name / 'results/prespecified'
        path = folder / 'QUALIFICATION.json'
        data = json.loads(path.read_text())
        assert data['passed'] is True and all(data['checks'].values())
        for source, expected in data['source_identities'].items():
            assert hashlib.sha256((HCSN / source).read_bytes()).hexdigest() == expected
        archive = folder / 'TRAJECTORIES.npz'
        assert hashlib.sha256(archive.read_bytes()).hexdigest() == data['artifacts']['trajectories_sha256']
        with np.load(archive, allow_pickle=False) as stored:
            sample = {key: stored[key].copy() for key in stored.files}
        before = np.sum((sample['initial_predictions'] - sample['goals']) ** 2, axis=0)
        after = np.sum((sample['final_predictions'] - sample['goals']) ** 2, axis=0)
        for channel, index in (('margin', 0), ('Risk', 1)):
            assert np.isclose(before[index], data['channel_losses'][channel]['before'], rtol=1e-13)
            assert np.isclose(after[index], data['channel_losses'][channel]['after'], rtol=1e-13)
        for source in (path, archive):
            identities[source.relative_to(REPO).as_posix()] = hashlib.sha256(source.read_bytes()).hexdigest()
        records.append(data)
        arrays.append(sample)
    for sample in arrays[1:]:
        for key in ('inputs', 'goals', 'initial_theta', 'initial_predictions'):
            assert np.array_equal(arrays[0][key], sample[key]), key
    source = Path(__file__).resolve()
    identities[source.relative_to(REPO).as_posix()] = hashlib.sha256(source.read_bytes()).hexdigest()
    return records, identities


def main():
    records, identities = read_results()
    colors = ['#687385', '#2474A6', '#C75D30', '#38936D']
    labels = ['Initial', 'Sum SSE\nGauss–Newton', 'Euclidean\nMGDA', 'Common metric\nMGDA']
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                         'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.titleweight': 'bold', 'svg.fonttype': 'none'})
    fig, axes = plt.subplots(1, 3, figsize=(15.4, 5.9))
    fig.patch.set_facecolor('#FAFAFC')
    saved = {}
    for ax, channel, title in zip(axes[:2], ('margin', 'Risk'), ('Margin squared error', 'Risk squared error')):
        values = [records[0]['channel_losses'][channel]['before'],
                  *[row['channel_losses'][channel]['after'] for row in records]]
        saved[channel] = values
        ax.bar(np.arange(4), values, color=colors, width=.64, zorder=3)
        ax.set_xticks(np.arange(4), labels, fontsize=9)
        ax.set_title(title, loc='left', pad=14)
        ax.set_ylabel('SSE across 64 time steps')
        ax.set_ylim(0, max(values) * 1.25)
        ax.grid(axis='y', alpha=.2, zorder=0)
        ax.set_facecolor('#FAFAFC')
        for i, value in enumerate(values):
            ax.text(i, value + max(values) * .035, f'{value:.6f}', ha='center', fontsize=10)
        relative = [100 * (value / values[0] - 1) for value in values[1:]]
        ax.text(.03, .97, f'GN: {relative[0]:+.3f}%   |   MGDA: {relative[1]:+.3f}%\nCommon metric: {relative[2]:+.3f}%',
                transform=ax.transAxes, va='top', fontsize=9)
    accepted = [r['accepted_updates'] for r in records]
    candidates = [sum(len(item['trials']) for item in r['training_history']) for r in records]
    rejected = [n - a for n, a in zip(candidates, accepted)]
    ax = axes[2]
    ax.set_facecolor('#FAFAFC')
    ax.bar([0, 1, 2], accepted, color='#38936D', width=.6, label='Accepted', zorder=3)
    ax.bar([0, 1, 2], rejected, bottom=accepted, color='#D5A275', width=.6, label='Rejected', zorder=3)
    ax.set_xticks([0, 1, 2], labels[1:], fontsize=9)
    ax.set_ylim(0, max(candidates) * 1.25)
    ax.set_ylabel('Full candidate rollouts during training')
    ax.set_title('Actual candidate work', loc='left', pad=14)
    ax.grid(axis='y', alpha=.2, zorder=0)
    ax.legend(loc='upper left', frameon=False, fontsize=9)
    for i, (total, bad) in enumerate(zip(candidates, rejected)):
        ax.text(i, total + 1.5, f'{total} total\n{bad} rejected', ha='center', fontsize=10)
    fig.suptitle('Same feasible trajectory: aggregate fitting and common descent make different trade-offs',
                 fontsize=15, fontweight='bold', x=.05, ha='left', y=.98)
    update_counts = '/'.join(str(value) for value in accepted)
    endpoint_only = all(row['coefficient'] == 0 for row in records[2]['training_history'])
    assert endpoint_only
    fig.text(.05, .11, f'64 time steps · 6 shared parameters, 4 free coordinates · accepted updates (GN / MGDA / metric): {update_counts} · identical saved task', fontsize=10)
    fig.text(.05, .07, 'The metric run selected the Risk-gradient endpoint at every update; Margin also improved. Its extra matrix solves remain part of the recorded cost.', fontsize=9, color='#515B6A')
    fig.text(.05, .03, 'Synthetic task; different objectives and optimizers. Counts include rejected candidates. This is not a matched training-speed benchmark.', fontsize=9, color='#515B6A')
    fig.subplots_adjust(left=.055, right=.98, bottom=.27, top=.8, wspace=.34)
    stem = HERE / 'feasible_channel_tradeoff'
    fig.savefig(stem.with_suffix('.png'), dpi=180, facecolor=fig.get_facecolor())
    fig.savefig(stem.with_suffix('.svg'), facecolor=fig.get_facecolor())
    plt.close(fig)
    metadata = {'schema': 'hepta.hcsn.saved-result-figure.v1', 'source_sha256': identities,
                'channel_values_initial_gn_mgda_metric': saved,
                'training_candidate_counts_gn_mgda_metric': candidates,
                'training_rejected_counts_gn_mgda_metric': rejected,
                'training_completed_steps_gn_mgda_metric': [r['training_work']['totals']['completed_steps'] for r in records],
                'training_successful_step_roots_gn_mgda_metric': [r['training_work']['totals']['successful_step_root_evaluations'] for r in records],
                'metric_run_selected_risk_endpoint_at_all_updates': endpoint_only,
                'metric_training_linear_algebra': records[2]['training_work']['metric_totals'],
                'scope': 'Reads frozen JSON/NPZ and verifies identities; no dynamics, optimization, target generation or timing rerun.'}
    output = HERE / 'feasible_channel_tradeoff_sources.json'
    output.write_text(json.dumps(metadata, indent=2, allow_nan=False) + '\n')
    print(json.dumps({'figure': str(stem.relative_to(REPO)), 'source_count': len(identities),
                      'candidates': candidates, 'rejected': rejected}))


if __name__ == '__main__':
    main()
