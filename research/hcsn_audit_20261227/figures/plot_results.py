"""Plot saved synthetic evidence; never import or execute HCSN experiments."""
import argparse
import hashlib
import json
from pathlib import Path
import platform

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


STEM = 'synthetic_qualification_results'
CELL_DIR = Path('tools/hcsn/moving_contraction_20261227/results/final_verified')
TASK_REPORT = Path('tools/hcsn/supervised_target_edit_20261227/QUALIFICATION_current.json')


def source_record(root, path):
    return {'path': path.as_posix(),
            'sha256': hashlib.sha256((root / path).read_bytes()).hexdigest()}


def plot_results(root, output):
    """Read three retained artifacts and return the plotted-data provenance."""
    cell = json.loads((root / CELL_DIR / 'QUALIFICATION.json').read_text())
    task = json.loads((root / TASK_REPORT).read_text())
    if not cell['passed'] or not task['passed'] or not task['admission']['accepted']:
        raise ValueError('the saved qualifications must have passed and the edit been accepted')
    if task['scope']['real_dataset_examples'] != 0:
        raise ValueError('this figure is scoped to the saved synthetic qualification')
    with np.load(root / CELL_DIR / 'TRAJECTORIES.npz', allow_pickle=False) as archive:
        distances = archive['distances'].copy()
    if distances.shape != (129,) or not np.all(np.isfinite(distances)) or np.any(distances <= 0):
        raise ValueError('expected 129 positive finite saved distances for 128 macrosteps')
    factor = float(cell['stable']['cell_factor']['value'])
    if not 0 < factor < 1 or not cell['stable']['full_cell_pass']:
        raise ValueError('expected a proved contraction factor between zero and one')
    steps = np.arange(distances.size)
    normalized = distances / distances[0]
    bound = factor ** steps
    metrics = task['admission']['metrics']
    losses = np.asarray([metrics['loss_before'], metrics['loss_after']], dtype=float)
    if not np.all(np.isfinite(losses)) or np.any(losses < 0):
        raise ValueError('saved actual squared losses must be finite and nonnegative')

    plt.rcParams.update({
        'font.family': 'DejaVu Sans', 'font.size': 10,
        'axes.titlesize': 12, 'axes.titleweight': 'bold',
        'axes.spines.top': False, 'axes.spines.right': False,
        'axes.labelcolor': '#334155', 'text.color': '#172033',
        'xtick.color': '#475569', 'ytick.color': '#475569',
        'svg.hashsalt': 'hcsn-synthetic-qualification-20261227',
        'savefig.facecolor': 'white',
    })
    figure, axes = plt.subplots(1, 2, figsize=(13.2, 6.3))
    figure.subplots_adjust(left=.075, right=.965, bottom=.29, top=.78, wspace=.30)
    figure.suptitle('HCSN: saved synthetic qualification evidence', y=.962,
                   fontsize=17, fontweight='bold', ha='center')
    figure.text(.5, .895,
        'Synthetic / no real dataset  |  Fixed configurations  |  No speed or task-quality comparison',
        ha='center', fontsize=10.5, color='#475569')

    ax = axes[0]
    ax.semilogy(steps, normalized, color='#2563EB', lw=2.4, label='Saved trajectory-pair distance')
    ax.semilogy(steps, bound, color='#C77713', lw=2, linestyle='--',
                label=r'Proved upper bound $q_{\mathrm{cell}}^{n}$')
    ax.set(title='A  |  Incremental stability over 128 steps',
           xlabel='Macrostep n', ylabel='Weighted distance / initial distance',
           xlim=(0, 128), ylim=(min(normalized.min(), bound.min()) * .75, 1.35))
    ax.set_xticks([0, 32, 64, 96, 128])
    ax.grid(axis='y', which='both', alpha=.18)
    ax.legend(loc='lower left', frameon=False, fontsize=9)
    ax.text(.98, .96, r'$q_{\mathrm{cell}} = ' + f'{factor:.6f}$' + '\n'
            + r'$\Delta t = ' + f"{cell['model']['dt']:g}$; {cell['model']['substeps']} RK4 substeps",
            transform=ax.transAxes, ha='right', va='top', fontsize=9,
            bbox={'facecolor': 'white', 'edgecolor': 'none', 'alpha': .85})

    ax = axes[1]
    bars = ax.bar(['Before edit', 'After accepted edit'], losses, width=.56,
                  color=['#94A3B8', '#2563EB'])
    ax.set(title='B  |  Supervised edit on two synthetic samples',
           ylabel='Actual summed squared loss', ylim=(0, float(losses.max()) * 1.32))
    ax.grid(axis='y', alpha=.18)
    ax.set_axisbelow(True)
    for bar, loss in zip(bars, losses):
        ax.text(bar.get_x() + bar.get_width() / 2,
                bar.get_height() + float(losses.max()) * .035,
                f'{loss:.10f}', ha='center', va='bottom', fontsize=10)
    ax.text(.5, .95, f"Cells: {task['scope']['cell_count']}; body steps: {task['scope']['body_steps']}; fixed output head",
            transform=ax.transAxes, ha='center', va='top', fontsize=9, color='#475569')

    figure.text(.075, .195,
        'A: Same saved drive and boundary-target sequence; different initial states; stated weighted cell norm.',
        fontsize=9, color='#475569')
    figure.text(.075, .154,
        'B: Recorded actual forward/replay loss, summed over both samples and output coordinates; not the ideal target loss.',
        fontsize=9, color='#475569')
    figure.text(.075, .113,
        'These local checks do not measure generalization, multimodal pretraining, or training-time superiority.',
        fontsize=9, color='#475569')
    figure.text(.075, .060,
        f'Source paths, SHA-256 identities, plotted values and formulas: {STEM}_sources.json',
        fontsize=8, color='#64748B')
    output.mkdir(parents=True, exist_ok=True)
    figure.savefig(output / f'{STEM}.png', dpi=220)
    figure.savefig(output / f'{STEM}.svg', metadata={'Date': None, 'Creator': 'HCSN saved-evidence plot'})
    plt.close(figure)

    provenance = {
        'schema': 'hepta.hcsn.saved-evidence-figure.v1',
        'scope': 'synthetic / no real dataset; saved evidence only; no new experiment',
        'plot_script': {
            'path': 'research/hcsn_audit_20261227/figures/plot_results.py',
            'sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        },
        'environment': {'python': platform.python_version(), 'numpy': np.__version__,
                        'matplotlib': matplotlib.__version__},
        'panel_a': {
            'sources': [source_record(root, CELL_DIR / 'TRAJECTORIES.npz'),
                        source_record(root, CELL_DIR / 'QUALIFICATION.json')],
            'saved_array': 'distances',
            'normalization': 'distances[n] / distances[0]',
            'distance_norm': 'sqrt(delta_(x,v).T M delta_(x,v)) + s * abs(delta_b)',
            'metric_M': cell['stable']['metric'],
            'boundary_weight_s': cell['stable']['boundary_weight'],
            'bound_formula': 'q_cell ** n',
            'q_cell': cell['stable']['cell_factor'],
            'same_input_different_initial_states': True,
            'macrosteps': steps.tolist(),
            'normalized_distance': normalized.tolist(),
            'proved_upper_bound': bound.tolist(),
        },
        'panel_b': {
            'sources': [source_record(root, TASK_REPORT)],
            'fields': ['admission.metrics.loss_before', 'admission.metrics.loss_after'],
            'loss_definition': 'sum over two samples and all outputs of (prediction - goal)^2',
            'values': losses.tolist(),
            'source_scope': task['scope'],
            'uses_ideal_loss_after': False,
        },
        'excluded_claims': ['speed advantage', 'generalization advantage',
                            'comparison against SNN or Transformer', 'multimodal model quality'],
    }
    (output / f'{STEM}_sources.json').write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
    return provenance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo-root', type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument('--output-dir', type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    result = plot_results(args.repo_root.resolve(), args.output_dir.resolve())
    print(json.dumps({'output_dir': str(args.output_dir.resolve()),
                      'points_panel_a': len(result['panel_a']['macrosteps']),
                      'actual_losses_panel_b': result['panel_b']['values']}))


if __name__ == '__main__':
    main()
