"""Plot archived results only; this script never trains or fits a model.

Default:
    python3 figures/plot_scientific_results.py

An additional, already completed central BLAS-1 measurement can be included:
    python3 figures/plot_scientific_results.py --blas1-results RESULT.json \
        --blas1-wall-path central_arm.whole_arm_wall_seconds

The optional JSON must describe the completed, comparable whole-arm BLAS-1
measurement. The dotted field path is explicit so wrapper or kernel timing is
not silently substituted. No missing result is inferred or forecast.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import LogLocator, NullFormatter
import numpy as np


BASE = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path):
    return json.loads(path.read_text())


def positive(value, label):
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f'{label} must be finite and positive')
    return value


def dotted_value(document, path):
    value = document
    for key in path.split('.'):
        value = value[key]
    return value


def read_trace(path):
    trace = load_json(path)
    steps = [row['step'] for row in trace]
    if steps != list(range(201)):
        raise ValueError('The fixed experiment requires all saved steps 0..200')
    norms = [positive(row['gradient_l2'], 'saved gradient norm') for row in trace]
    return np.array(steps), np.array(norms)


def source_row(path):
    try:
        name = str(path.resolve().relative_to(BASE))
    except ValueError:
        name = path.name
    return {'path': name, 'bytes': path.stat().st_size, 'sha256': digest(path)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--blas1-results', type=Path)
    parser.add_argument('--blas1-wall-path', default='central_arm.whole_arm_wall_seconds')
    args = parser.parse_args()

    nonlinear_path = BASE / 'nonlinear/NONLINEAR_RESULTS.json'
    results_path = BASE / 'peer_owned/execution/outputs/RESULTS.json'
    central_path = BASE / 'peer_owned/execution/outputs/central/TRACE.json'
    peer_path = BASE / 'peer_owned/execution/outputs/peer_0/TRACE.json'
    peer_other_path = BASE / 'peer_owned/execution/outputs/peer_1/TRACE.json'
    sources = [nonlinear_path, results_path, central_path, peer_path, peer_other_path]
    nonlinear = load_json(nonlinear_path)
    result = load_json(results_path)
    steps, central = read_trace(central_path)
    peer_steps, peer = read_trace(peer_path)
    other_steps, peer_other = read_trace(peer_other_path)
    if not np.array_equal(steps, peer_steps) or not np.array_equal(steps, other_steps):
        raise ValueError('Trace steps do not align')
    if not np.array_equal(peer, peer_other):
        raise ValueError('The two owners report different saved global residuals')
    if result['physical_training_hosts'] != 1:
        raise ValueError('The current timing caption is specific to one physical host')

    labels = ['Central\n2 BLAS threads', 'Two peers\n1 thread each']
    times = [positive(result['central_arm']['whole_arm_wall_seconds'], 'central whole-arm wall'),
             positive(result['peer_arm']['whole_arm_wall_seconds'], 'peer whole-arm wall')]
    bar_colors = ['#355C7D', '#D55E00']
    optional = None
    if args.blas1_results:
        additional = load_json(args.blas1_results)
        extra_time = positive(dotted_value(additional, args.blas1_wall_path), 'BLAS-1 whole-arm wall')
        labels.insert(1, 'Central\n1 BLAS thread')
        times.insert(1, extra_time)
        bar_colors.insert(1, '#829AB1')
        sources.append(args.blas1_results)
        optional = {'source': source_row(args.blas1_results),
                    'wall_time_field': args.blas1_wall_path, 'wall_seconds': extra_time,
                    'scope': 'Additional completed local configuration; not an independent repeat.'}

    matplotlib.rcParams.update({
        'font.family': 'DejaVu Sans', 'font.size': 10,
        'axes.titlesize': 11.5, 'axes.labelsize': 10.5,
        'xtick.labelsize': 9, 'ytick.labelsize': 9,
        'legend.fontsize': 8.7, 'axes.linewidth': 0.7,
        'axes.spines.top': False, 'axes.spines.right': False,
        'svg.fonttype': 'none', 'svg.hashsalt': 'hepta-pft-results-20261227',
        'savefig.facecolor': 'white', 'figure.facecolor': 'white',
    })
    fig, axes = plt.subplots(1, 3, figsize=(15.6, 5.6),
                             gridspec_kw={'width_ratios': [1.05, 1.28, 0.95]})
    fig.subplots_adjust(left=0.062, right=0.98, top=0.81, bottom=0.24, wspace=0.48)
    fig.suptitle('Parameter-field results from frozen experiments',
                 x=0.062, y=0.96, ha='left', fontsize=16, fontweight='semibold')

    colors = ['#0072B2', '#D55E00', '#009E73']
    markers = ['o', 's', '^']
    points = []
    ax = axes[0]
    for case, color, marker in zip(nonlinear['cases'], colors, markers):
        if case['parameter_count'] != 27 or case['basis_columns'] not in (2, 3, 4):
            raise ValueError('Unexpected nonlinear tensor or intervention dimension')
        iterations = case['iterations']
        if [row['step'] for row in iterations] != list(range(len(iterations))):
            raise ValueError('Missing nonlinear iterates must not be interpolated')
        x = [0] + [row['step'] + 1 for row in iterations]
        y = [positive(iterations[0]['residual_before'], 'initial nonlinear residual')]
        y += [positive(row['residual_after'], 'nonlinear residual') for row in iterations]
        if y[-1] != case['final_target_residual']:
            raise ValueError('Nonlinear final residual does not match the saved endpoint')
        ax.plot(x, y, color=color, marker=marker, linewidth=1.7,
                markersize=6, markeredgecolor='white', markeredgewidth=0.6,
                label=f"{case['basis_columns']} intervention coordinates")
        points.append({'seed': case['seed'], 'stored_parameters': 27,
                       'intervention_coordinates': case['basis_columns'],
                       'steps': x, 'residuals': y})
    ax.set_yscale('log')
    ax.set_xlim(-0.10, 3.15)
    ax.set_ylim(1e-16, 1e-3)
    ax.set_xticks([0, 1, 2, 3])
    ax.yaxis.set_major_locator(LogLocator(base=10, numticks=6))
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel('Completed boundary updates')
    ax.set_ylabel('True nonlinear residual, L2')
    ax.set_title('A  Nonlinear boundary solve\n27 stored parameters', loc='left', pad=13)
    ax.grid(axis='y', color='#D9E0E5', linewidth=0.6)
    ax.legend(loc='upper right', frameon=True, facecolor='white', framealpha=0.95,
              edgecolor='#D9E0E5', handlelength=1.8)

    ax = axes[1]
    ax.plot(steps, central, color='#355C7D', linewidth=2.3,
            label='Central (2 BLAS threads)', zorder=2)
    ax.plot(peer_steps, peer, color='#D55E00', linewidth=1.5,
            linestyle=(0, (5, 3)), marker='o', markevery=25, markersize=4,
            markerfacecolor='white', markeredgewidth=0.9,
            label='Two peers (1 thread each)', zorder=3)
    ax.axhline(1e-6, color='#727C86', linestyle=':', linewidth=1.2,
               label=r'Acceptance threshold $10^{-6}$', zorder=1)
    ax.set_yscale('log')
    ax.set_xlim(-3, 205)
    ax.set_ylim(1.5e-10, 0.35)
    ax.set_xticks([0, 50, 100, 150, 200])
    ax.yaxis.set_major_locator(LogLocator(base=10, numticks=6))
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel('Completed gradient updates')
    ax.set_ylabel('Saved full gradient norm, L2')
    ax.set_title('B  Shared readout optimization\n50,304 x 9 coefficients; 200 updates', loc='left', pad=13)
    ax.grid(axis='y', color='#D9E0E5', linewidth=0.6)
    ax.legend(loc='upper right', frameon=True, facecolor='white', framealpha=0.95,
              edgecolor='#D9E0E5', handlelength=2.2)
    gap = float(np.max(np.abs(central - peer)))
    note = 'Saved traces coincide' if gap == 0 else f'Maximum trace gap: {gap:.2e}'
    ax.text(0.035, 0.055, note + f'\nFinal saved norm: {central[-1]:.3e}',
            transform=ax.transAxes, ha='left', va='bottom', fontsize=9,
            bbox={'boxstyle': 'round,pad=0.35', 'facecolor': 'white',
                  'edgecolor': '#D9E0E5', 'alpha': 0.95})

    ax = axes[2]
    positions = np.arange(len(times))
    ax.barh(positions, times, color=bar_colors, height=0.50, zorder=3)
    ax.set_yticks(positions, labels)
    ax.invert_yaxis()
    ax.set_xlim(0, max(times) * 1.28)
    ax.set_ylim(len(times) - 0.45, -0.6)
    for position, seconds in zip(positions, times):
        ax.text(seconds + max(times) * 0.03, position, f'{seconds:.3f}',
                va='center', ha='left', fontsize=10, fontweight='medium')
    ax.grid(axis='x', color='#D9E0E5', linewidth=0.6, zorder=0)
    ax.set_xlabel('Whole-arm wall time (seconds)')
    ax.set_title('C  Observed wall time\nSingle sequential local comparison', loc='left', pad=13)
    ax.spines['left'].set_visible(False)
    ax.tick_params(axis='y', length=0, pad=8)

    fig.text(0.062, 0.115,
             'Nonlinear: 27 stored parameters; 2 / 3 / 4 intervention coordinates. Only recorded iterates are plotted.',
             ha='left', fontsize=9.3, color='#3E4C59')
    fig.text(0.062, 0.067,
             'Readout: fixed cached features; no new held-out data. Timing: one sequential comparison on one nonexclusive host.',
             ha='left', fontsize=9.3, color='#3E4C59')

    png = OUT / 'parameter_field_results.png'
    svg = OUT / 'parameter_field_results.svg'
    fig.savefig(png, dpi=260, metadata={'Title': 'Frozen parameter-field scientific results'})
    fig.savefig(svg, metadata={'Title': 'Frozen parameter-field scientific results',
                              'Description': 'Observed nonlinear residuals, saved training traces, and a single local wall-time comparison.',
                              'Date': None})
    plt.close(fig)
    manifest = {
        'schema': 'hepta.pft.scientific-figure.v1',
        'source_commit': result['source_commit'],
        'sources': [source_row(path) for path in sources],
        'nonlinear_points': points,
        'training_trace_points_per_arm': len(steps),
        'maximum_saved_gradient_trace_gap': gap,
        'saved_final_gradient_l2': float(central[-1]),
        'independent_final_gradient_l2': result['independent']['central']['gradient_l2'],
        'wall_time_labels': labels, 'wall_time_seconds': times,
        'optional_blas1': optional,
        'scope': 'Archived data only; no training, fitting, held-out access, interpolation of missing points, or speedup generalization.',
        'outputs': [source_row(png), source_row(svg)],
        'script_sha256': digest(Path(__file__).resolve()),
        'matplotlib_version': matplotlib.__version__,
    }
    (OUT / 'FIGURE_SOURCES.json').write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'outputs': manifest['outputs'], 'sources': len(sources),
                      'training_trace_points': len(steps), 'trace_gap': gap,
                      'optional_blas1_included': optional is not None}, indent=2))


if __name__ == '__main__':
    main()
