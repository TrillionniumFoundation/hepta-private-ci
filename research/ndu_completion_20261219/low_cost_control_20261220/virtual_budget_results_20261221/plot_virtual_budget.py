"""Post-result visualization of retained budget metrics; no model or target inputs."""
import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
import numpy as np

BUDGETS = [5791, 5792, 6080, 7328, 8992, 9568, 10720, 11296,
           12064, 13792, 13920, 14496, 16992, 18000]
SEEDS, FEE = [1103, 2207, 3301], 5e-6
FEES = [0, 1e-6, 2.5e-6, 5e-6, 1e-5, 2.5e-5, 1e-4]
PINS = {
    'original/law_scores': '8e6964207be2b4453d3ddcc67cc4b4f5a4b19e69199de0428b8889bf678831ed',
    'original/analysis': 'f5b3fa91fbc00470f73a9a3d9cbe6de5920f31642266986aa128b643a95c8b74',
    'virtual/law_scores': 'bb338e80b92bff3c4412c06b796e0f0c8080016a41ca27a138a383c74b02a741',
    'virtual/analysis': 'd1ae49faee95a29184e614fe3c78bcb697a21ef7c89e2ac3a0c39b65399d2b19',
}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read(path):
    return json.loads(path.read_text())

def write(path, value):
    with path.open('x') as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write('\n')

def verify(root, label):
    for stage in ('law_scores', 'analysis'):
        directory = root / stage
        if sha(directory / 'manifest.json') != PINS[label + '/' + stage]:
            raise ValueError('Wrong retained stage identity')
        meta = read(directory / 'manifest.json')
        for name, expected in meta['files'].items():
            if Path(name).name != name or sha(directory / name) != expected:
                raise ValueError('Changed stage artifact: ' + name)

def collect(original, virtual):
    verify(original, 'original')
    verify(virtual, 'virtual')
    old = read(original / 'law_scores/summary.json')['rows']
    new = read(virtual / 'law_scores/summary.json')['rows']
    old_deltas = read(original / 'analysis/comparisons.json')['per_seed']
    new_deltas = read(virtual / 'analysis/comparisons.json')['input_mean_over_seeds']
    selection = read(original / 'law_scores/selection.json')['choices']
    if sha(original / 'law_scores/selection.json') != sha(virtual / 'law_scores/selection.json'):
        raise ValueError('Static comparator changed')
    series = {label: [] for label in ('physical', 'virtual', 'static')}
    for budget in BUDGETS:
        for label, rows in (('physical', old), ('virtual', new), ('static', old)):
            chosen = []
            for seed in SEEDS:
                choice = selection[str(budget)][str(seed)][str(FEE)]
                policy = (None if choice is None else choice['policy']) if label == 'static' else 'pre_confidence'
                if policy is None:
                    continue
                matches = [r for r in rows if r['split'] == 'validation' and r['seed'] == seed
                           and r['budget'] == budget and r['policy'] == policy]
                if len(matches) != 1:
                    raise ValueError('Incomplete fixed score row')
                if matches[0]['status'] == 'complete':
                    chosen.append(matches[0])
            if len(chosen) not in (0, 3):
                raise ValueError('Unexpected seed-dependent admission')
            series[label].append(dict(budget=budget, admitted=bool(chosen),
                G=float(np.mean([r['G'] for r in chosen])) if chosen else None,
                macs=float(np.mean([r['macs'] for r in chosen])) if chosen else None))
    advantage = {'physical': [], 'virtual': []}
    for budget in BUDGETS:
        rows = [r for r in old_deltas if r['split'] == 'validation' and r['budget'] == budget
                and r['policy'] == 'pre_confidence' and r['fee'] == FEE and r['status'] == 'complete']
        advantage['physical'].append(float(np.mean([r['delta_J']['mean'] for r in rows])) if rows else None)
        rows = [r for r in new_deltas if r['split'] == 'validation' and r['budget'] == budget
                and r['policy'] == 'pre_confidence' and r['fee'] == FEE and r['comparator'] == 'selected_static']
        if len(rows) > 1:
            raise ValueError('Repeated paired mean')
        advantage['virtual'].append(rows[0]['delta_J']['mean'] if rows else None)
    prices = []
    for fee in FEES:
        cells = []
        for budget in BUDGETS:
            rows = [r for r in new_deltas if r['split'] == 'validation' and r['budget'] == budget
                    and r['policy'] == 'pre_confidence' and r['fee'] == fee
                    and r['comparator'] == 'original_coordinate']
            if len(rows) > 1:
                raise ValueError('Repeated price comparison')
            cells.append(rows[0]['delta_J']['mean'] if rows else None)
        prices.append(cells)
    return dict(schema='hepta.virtual-budget.plot-values.v1', budgets=BUDGETS, seeds=SEEDS,
        primary_fee=FEE, fees=FEES, advantage_over_static=advantage, metrics=series,
        price_grid_virtual_minus_physical=prices, input_manifest_sha256=PINS,
        source_freeze_sha256='fa4c1a29743487ad4908821be8b48a3cea193c8a852b6abfd7f8baca46dcdb5e',
        raw_targets_or_models_read=False, derived_metric_files_read=True, post_result_plot=True,
        training_updates=0, reused_validation_inputs=359, new_samples=0, confidence_intervals=None)

def render(values, output):
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                         'axes.spines.top': False, 'axes.spines.right': False})
    fig, axes = plt.subplots(2, 2, figsize=(14.8, 10.6))
    x = np.arange(len(BUDGETS))
    colors = {'physical': '#64748b', 'virtual': '#2563eb', 'static': '#059669'}
    labels = {'physical': 'Physical budget feature', 'virtual': 'Fixed 18k feature + real mask',
              'static': 'Feasible static comparator'}
    styles = {'physical': '--', 'virtual': '-', 'static': ':'}
    def numeric(items):
        return np.asarray([np.nan if n is None else n for n in items], dtype=float)
    ax = axes[0, 0]
    for label in ('physical', 'virtual'):
        ax.plot(x, numeric(values['advantage_over_static'][label]), marker='o', ms=4,
                ls=styles[label], color=colors[label], label=labels[label])
    ax.axhline(0, color='#334155', lw=0.8)
    ax.set_title('A  Expected utility versus the feasible static choice', loc='left')
    ax.set_ylabel('Mean expected advantage, ΔJ')
    ax.legend(frameon=False, fontsize=8, loc='lower right')
    ax = axes[0, 1]
    matrix = np.array([[np.nan if n is None else n for n in row]
                       for row in values['price_grid_virtual_minus_physical']])
    limit = max(float(np.nanmax(np.abs(matrix))), 1e-12)
    cmap = plt.get_cmap('RdBu').copy()
    cmap.set_bad('#e2e8f0')
    heat = ax.imshow(np.ma.masked_invalid(matrix), aspect='auto', cmap=cmap,
                     norm=TwoSlopeNorm(vmin=-limit, vcenter=0, vmax=limit))
    ax.set_yticks(np.arange(len(FEES)), ['0', '1', '2.5', '5', '10', '25', '100'])
    ax.set_ylabel('MAC price λ × 10⁶')
    ax.set_title('B  Virtual minus physical: all seven prices', loc='left')
    for row, col in zip(*np.where(matrix < 0)):
        ax.text(col, row, '−', ha='center', va='center', fontsize=11, color='#7f1d1d')
    fig.colorbar(heat, ax=ax, fraction=0.045, pad=0.025, label='Mean expected ΔJ')
    for ax, field, title, ylabel in (
        (axes[1, 0], 'G', 'C  Terminal quality behind the utility difference', 'Expected joint quality G'),
        (axes[1, 1], 'macs', 'D  Complete expected neural cost', 'Expected dense Linear MAC')):
        for label in ('physical', 'virtual', 'static'):
            ax.plot(x, numeric([r[field] for r in values['metrics'][label]]), color=colors[label],
                    ls=styles[label], marker='o', ms=3.5, label=labels[label])
        ax.set_title(title, loc='left')
        ax.set_ylabel(ylabel)
        ax.legend(frameon=False, fontsize=8)
    for index, ax in enumerate(axes.flat):
        ax.set_xticks(x, BUDGETS, rotation=60)
        ax.set_xlabel('Physical budget B (categorical spacing)')
        if index != 1:
            ax.grid(axis='y', alpha=0.2)
    fig.suptitle('Preserving the actor coordinate repairs one source of tight-budget loss',
                 fontsize=16, weight='bold', y=0.995)
    fig.text(0.02, 0.012,
        'Preconditioned confidence; reused validation: 359 inputs × 3 fixed models; zero updates. '
        'A uses λ = 5 × 10⁻⁶ / MAC.\n'
        'Gaps / gray cells are inadmissible. B marks negative means with −; signs are not significance tests. '
        'Other arms, all losses and actual paths remain in the full results.\n'
        'Static paths are reused. MAC excludes Python dispatch, nonlinear work and IO. '
        'This figure adds no timing or generalization result.', fontsize=9)
    fig.tight_layout(rect=(0, 0.09, 1, 0.96), h_pad=2.4, w_pad=2.7)
    for ext in ('png', 'svg', 'pdf'):
        fig.savefig(output / ('Hepta_NDU_Virtual_Budget_20261221.' + ext), dpi=150, bbox_inches='tight')
    plt.close(fig)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('original', 'virtual', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    values = collect(args.original, args.virtual)
    args.output.mkdir(parents=True, exist_ok=False)
    write(args.output / 'PLOT_VALUES.json', values)
    render(values, args.output)
    verify(args.original, 'original')
    verify(args.virtual, 'virtual')
    write(args.output / 'PLOT_PROVENANCE.json', dict(
        plot_source_sha256=sha(Path(__file__)), protocol_sha256=sha(Path(__file__).with_name('PLOT_PROTOCOL.md')),
        input_manifest_sha256=PINS, values_sha256=sha(args.output / 'PLOT_VALUES.json'),
        numpy=np.__version__, matplotlib=matplotlib.__version__, post_result_plot=True,
        raw_targets_or_models_read=False, derived_metrics_read=True, training_updates=0,
        outputs={p.name: sha(p) for p in sorted(args.output.glob('Hepta_NDU_Virtual_Budget_20261221.*'))}))

if __name__ == '__main__':
    main()
