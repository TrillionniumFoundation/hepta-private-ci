"""Plot the retained fixed-dimensional training run without executing a model."""
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
RESULTS = REPO / 'tools/hcsn/forward_tangent_edit_20261227/results/final_verified'
STEM = 'fixed_dimension_trajectory_learning'


def main():
    report_path, trace_path = RESULTS / 'QUALIFICATION.json', RESULTS / 'TRAJECTORIES.npz'
    report = json.loads(report_path.read_text())
    if report['passed'] is not True or not all(report['checks'].values()):
        raise ValueError('a passing retained qualification is required')
    scope = report['scope']
    if (scope['real_dataset_examples'] != 0 or scope['time_steps'] != 64
            or scope['fixed_input_dimensions'] != 2 or scope['parameter_coordinates'] != 6):
        raise ValueError('expected the fixed-dimensional synthetic protocol')
    with np.load(trace_path, allow_pickle=False) as trace:
        goals = trace['goals'].copy()
        initial = trace['initial_predictions'].copy()
        final = trace['final_predictions'].copy()
    for value in (goals, initial, final):
        if value.shape != (64, 2) or not np.isfinite(value).all():
            raise ValueError('expected finite saved 64-by-2 output arrays')
    measured_losses = [float(np.sum((value - goals)**2)) for value in (initial, final)]
    channel_before = np.sum((initial-goals)**2, axis=0)
    channel_after = np.sum((final-goals)**2, axis=0)
    diagnostic_path = HERE.parent / 'FIXED_TARGET_DIAGNOSTICS.json'
    diagnostic = json.loads(diagnostic_path.read_text())
    if (not np.allclose(channel_before, diagnostic['channel_sse_before'])
            or not np.allclose(channel_after, diagnostic['channel_sse_after'])):
        raise ValueError('saved channel diagnostic and trajectories disagree')
    recorded_losses = [report['actual']['loss_before'], report['actual']['loss_after']]
    if not np.allclose(measured_losses, recorded_losses, rtol=1e-12, atol=1e-14):
        raise ValueError('saved predictions and recorded actual loss disagree')
    accepted = [row for row in report['history'] if row['accepted']]
    losses = np.array([recorded_losses[0], *[row['loss_after'] for row in accepted]])
    if not np.all(np.diff(losses) < 0) or not np.isclose(losses[-1], recorded_losses[-1]):
        raise ValueError('the retained accepted update sequence must decrease actual loss')
    steps = np.arange(1, 65)
    reduction = 100 * (1 - losses[-1] / losses[0])
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                         'axes.spines.top': False, 'axes.spines.right': False,
                         'svg.fonttype': 'none', 'savefig.facecolor': 'white'})
    figure, axes = plt.subplots(1, 3, figsize=(14.4, 6.2))
    figure.subplots_adjust(left=.065, right=.975, bottom=.255, top=.75, wspace=.30)
    figure.suptitle('Learning a 64-step trajectory with six shared control parameters',
                   x=.065, y=.96, ha='left', fontsize=17, fontweight='bold', color='#20344B')
    figure.text(.065, .895,
        'Two input coordinates  |  Four free directions after retention  |  Fixed head and physical coefficients',
        fontsize=11, color='#536473')
    figure.text(.065, .835,
        f'Actual summed squared loss: {losses[0]:.6f} to {losses[-1]:.6f} '
        f'({reduction:.1f}% decrease on this synthetic task)', fontsize=11, color='#20344B')
    axes[0].plot(np.arange(len(losses)), losses, '-o', color='#087F8C', linewidth=2.5,
                 markersize=4.5)
    axes[0].set(title='A  Accepted Gauss-Newton updates', xlabel='Accepted update',
                ylabel='Actual free-run summed squared loss', ylim=(0, losses[0]*1.09))
    axes[0].set_xticks(np.arange(len(losses)))
    for index, (title, label) in enumerate((('B  Margin output', 'Margin'),
                                          ('C  Risk output', 'Risk field'))):
        ax = axes[index+1]
        ax.plot(steps, initial[:, index], color='#94A3B8', linewidth=1.8, label='Initial free run')
        ax.plot(steps, goals[:, index], color='#20344B', linewidth=1.8, linestyle='--',
                label='External numerical goal')
        ax.plot(steps, final[:, index], color='#087F8C', linewidth=2.3, label='Final free run')
        ax.set(title=title, xlabel='Time step', ylabel=label, xlim=(1, 64))
        ax.set_xticks([1, 16, 32, 48, 64])
    axes[2].legend(loc='best', frameon=False, fontsize=8)
    for ax in axes:
        ax.grid(axis='y', alpha=.18)
        ax.tick_params(colors='#435462')
        ax.title.set_fontsize(11)
        ax.title.set_color('#20344B')
        ax.title.set_position((.5, 1.035))
    figure.text(.065, .155,
        f'Margin SSE: {channel_before[0]:.5f} to {channel_after[0]:.5f}; '
        f'Risk SSE: {channel_before[1]:.5f} to {channel_after[1]:.5f} (increases).',
        color='#536473', fontsize=10)
    figure.text(.065, .105,
        f"Geometry diagnostics flag {diagnostic['pointwise']['outside_count']}/64 target pairs outside the declared image. "
        'No speed or real-data generalization comparison.',
        color='#536473', fontsize=9)
    figure.text(.065, .055,
        'Read directly from the retained final qualification. Exact values and source identities: '
        + STEM + '_sources.json', color='#64748B', fontsize=8)
    for suffix in ('png', 'svg'):
        figure.savefig(HERE / (STEM + '.' + suffix), dpi=180)
    plt.close(figure)
    paths = (report_path, trace_path, diagnostic_path, Path(__file__).resolve())
    data = dict(schema='hepta.hcsn.forward-tangent.figure-data.v1',
        source_sha256={str(path.relative_to(REPO)): hashlib.sha256(path.read_bytes()).hexdigest()
                       for path in paths},
        steps=steps.tolist(), goals=goals.tolist(), initial_predictions=initial.tolist(),
        final_predictions=final.tolist(), accepted_update_losses=losses.tolist(),
        channel_sse_before=channel_before.tolist(), channel_sse_after=channel_after.tolist(),
        scope='Saved fixed-dimensional synthetic training evidence; no new experiment or speed claim')
    (HERE / (STEM + '_sources.json')).write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')
    print(json.dumps(dict(figure=STEM, steps=len(steps), accepted_updates=len(accepted),
                          actual_losses=recorded_losses)))


if __name__ == '__main__':
    main()
