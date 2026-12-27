"""Plot retained trajectories only; this script does not rerun the experiment."""
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
RESULTS = REPO / 'tools/hcsn/scaled_cascade_20261227/results/local'


def main():
    report_path = RESULTS / 'QUALIFICATION.json'
    trace_path = RESULTS / 'TRAJECTORIES.npz'
    report = json.loads(report_path.read_text())
    if report['passed'] is not True or not all(report['checks'].values()):
        raise ValueError('a passing retained qualification is required')
    with np.load(trace_path, allow_pickle=False) as trace:
        weighted = trace['weighted_distances'].copy()
        original = trace['original_distances'].copy()
    if (weighted.shape != original.shape or weighted.ndim != 1
            or not np.all(np.isfinite(weighted)) or not np.all(np.isfinite(original))
            or np.any(weighted <= 0) or np.any(original <= 0)):
        raise ValueError('positive finite paired distance vectors required')
    weighted = weighted / weighted[0]
    original = original / original[0]
    factor = report['bound']['factor']['value']
    condition = report['bound']['condition']['value']
    steps = np.arange(len(weighted))
    peak = int(np.argmax(original))
    if not np.isclose(original[peak], report['actual']['original_maximum_amplification']):
        raise ValueError('retained trajectory and report disagree')
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                         'axes.spines.top': False, 'axes.spines.right': False,
                         'svg.fonttype': 'none', 'savefig.facecolor': 'white'})
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 5.5))
    fig.subplots_adjust(left=.075, right=.975, bottom=.23, top=.75, wspace=.27)
    fig.suptitle('Contraction and transient growth in a four-layer HCSN',
                 x=.075, y=.965, ha='left', fontsize=17, fontweight='bold', color='#20344B')
    fig.text(.075, .895, 'The same two nonlinear trajectories, measured in two declared norms',
             fontsize=11, color='#536473')
    fig.text(.075, .835, f'Proved weighted factor Q = {factor:.7f}     |     '
             f'Norm-conversion condition = {condition:.4e}', fontsize=11, color='#20344B')
    a, b = axes
    a.plot(steps, factor**steps, color='#20344B', linestyle='--', linewidth=2,
           label=r'Proved weighted bound $Q^n$')
    a.plot(steps, weighted, color='#087F8C', linewidth=2.8, label='Actual weighted distance')
    a.set(title='A  Weighted distance contracts', xlabel='Macrostep',
          ylabel='Distance / initial distance', xlim=(0, 64), ylim=(.25, 1.045))
    a.legend(loc='lower left', frameon=False, fontsize=9)
    b.semilogy(steps, original, color='#BD6B18', linewidth=2.8,
                label='Actual original-norm distance')
    b.axhline(1, color='#87939D', linewidth=1, linestyle=':')
    b.scatter([peak], [original[peak]], s=36, color='#BD6B18', zorder=4)
    b.annotate(f'{original[peak]:,.0f} times at step {peak}',
               xy=(peak, original[peak]), xytext=(16, 68000),
               arrowprops={'arrowstyle': '-', 'color': '#BD6B18'},
               color='#9B510D', fontsize=10)
    b.set(title='B  Original coordinates show a large transient', xlabel='Macrostep',
          ylabel='Distance / initial distance (log scale)', xlim=(0, 64), ylim=(.75, 2e5))
    b.legend(loc='lower right', frameon=False, fontsize=9)
    for ax in axes:
        ax.grid(axis='y', alpha=.18)
        ax.tick_params(colors='#435462')
        ax.title.set_fontsize(11)
        ax.title.set_color('#20344B')
        ax.title.set_position((.5, 1.04))
    fig.text(.075, .115, 'Fixed weights; one cell per layer; common zero input; '
             'a 1e-6 displacement in the first layer.', color='#536473', fontsize=9)
    fig.text(.075, .07, 'Synthetic stability qualification. The original-norm bound includes '
             'the large conversion condition. No model training or speed comparison.',
             color='#536473', fontsize=9)
    for suffix in ('png', 'svg'):
        fig.savefig(HERE / ('scaled_cascade_transient.' + suffix), dpi=180)
    plt.close(fig)
    sources = {str(path.relative_to(REPO)): hashlib.sha256(path.read_bytes()).hexdigest()
               for path in (report_path, trace_path, Path(__file__).resolve())}
    data = dict(schema='hepta.hcsn.scaled-cascade.figure-data.v1', source_sha256=sources,
                figure='scaled_cascade_transient', factor=factor, norm_condition=condition,
                steps=steps.tolist(), weighted_ratio=weighted.tolist(),
                original_ratio=original.tolist(), mathematical_weighted_bound=(factor**steps).tolist(),
                peak_step=peak, maximum_original_ratio=float(original[peak]),
                scope='Visualization of retained synthetic trajectories; no scientific rerun')
    (HERE / 'scaled_cascade_transient_sources.json').write_text(
        json.dumps(data, indent=2, allow_nan=False) + '\n')
    print(json.dumps(dict(figure='scaled_cascade_transient', points=len(steps),
                          maximum_original_ratio=float(original[peak]))))


if __name__ == '__main__':
    main()
