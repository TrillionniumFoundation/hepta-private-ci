import argparse
import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def identity(path):
    payload = path.read_bytes()
    return dict(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--primary-table', type=Path, required=True)
    parser.add_argument('--bp-result', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=True)
    with options.primary_table.open(newline='') as stream:
        reader = csv.DictReader(stream)
        fieldnames = reader.fieldnames
        records = list(reader)
    bp_result = json.loads(options.bp_result.read_text())
    assert bp_result['completed'] and bp_result['counts']['action_mismatches'] == 0
    for cohort in ('pooled', 'iid', 'ood'):
        source = bp_result['statistics']['cohorts']['confirmation_' + cohort]
        for law, metrics in source['candidate_metrics'].items():
            record = dict(cohort=cohort, worlds=source['worlds'], law=law,
                          label='full_bp_4287_adam4096')
            for metric in ('mean', 'pooled_CVaR95', 'calls', 'J'):
                record[metric] = metrics[metric]['display']
                record[metric + '_identity'] = metrics[metric]['exact_rational_identity_sha256']
            for parent in ('e6', 'zero159'):
                record['empirical_all_budgets_' + parent] = source['all_four_gates'][law][parent]
            records.append(record)
    assert len(records) == 96
    table_path = options.output / 'Hepta_WSP_With_Full_BP_20261225.csv'
    with table_path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)
    lookup = {(record['cohort'], record['law'], record['label']): record for record in records}
    labels = ('original_support_direct__budget_bias', 'original_support_adam__budget_bias',
              'teacher_occupancy_direct__budget_bias', 'teacher_occupancy_adam__budget_bias',
              'full_bp_4287_adam4096')
    short_labels = ('Support\ndirect', 'Support\nAdam', 'Occupancy\ndirect',
                    'Occupancy\nAdam', 'Full BP\n4,287 words')
    colors = ('#6686a5', '#bc9e81', '#136b86', '#b96b3d', '#5a5d68')
    metrics = ('mean', 'pooled_CVaR95', 'calls', 'J')
    titles = ('Mean improvement', 'CVaR95 reduction', 'Calls reduction', 'J improvement')
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                         'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.titleweight': 'bold', 'savefig.facecolor': '#f8fafb'})
    figure, axes = plt.subplots(2, 4, figsize=(15.5, 8.5), facecolor='#f8fafb')
    for row_index, cohort in enumerate(('pooled', 'ood')):
        parent = lookup[(cohort, 'learned', 'zero159')]
        for column_index, metric in enumerate(metrics):
            axis = axes[row_index, column_index]
            direction = -1 if metric in ('pooled_CVaR95', 'calls') else 1
            values = [direction * (float(lookup[(cohort, 'learned', label)][metric])
                      - float(parent[metric])) for label in labels]
            bars = axis.bar(np.arange(len(labels)), values, color=colors, width=0.7)
            axis.axhline(0, color='#343c44', linewidth=0.9)
            axis.set_xticks(np.arange(len(labels)), short_labels, fontsize=8)
            axis.set_title(titles[column_index], loc='left', fontsize=11)
            axis.set_facecolor('#f8fafb')
            axis.grid(axis='y', alpha=0.18)
            axis.set_axisbelow(True)
            axis.margins(y=0.3)
            for bar, value in zip(bars, values, strict=True):
                axis.annotate(f'{value:+.3f}', (bar.get_x() + bar.get_width() / 2, value),
                              xytext=(0, 4 if value >= 0 else -4), textcoords='offset points',
                              ha='center', va='bottom' if value >= 0 else 'top', fontsize=8)
            if column_index == 0:
                axis.set_ylabel('Pooled 512 worlds' if cohort == 'pooled' else 'OOD 256 worlds',
                                fontsize=12, labelpad=12)
    figure.suptitle('Direct weight programs and full backpropagation on the same frozen worlds',
                   x=0.065, ha='left', fontsize=18, fontweight='bold', y=0.97)
    figure.text(0.065, 0.92, 'Learned law; differences from zero159. Positive bars indicate improvement. All five methods are shown without reselection.',
                fontsize=10.5, color='#46505b')
    figure.text(0.065, 0.075, 'OOD gate vs both E6 and zero159: occupancy direct+bias and occupancy Adam+bias pass; full BP exceeds the E6 calls budget.',
                fontsize=10, color='#243743')
    figure.text(0.065, 0.047, 'Finite-model empirical results. Primary family: 0/96 positive Hoeffding bounds. Full BP is a separate, pre-outcome-frozen secondary comparison.',
                fontsize=9.5, color='#56616a')
    figure.subplots_adjust(left=0.065, right=0.985, top=0.855, bottom=0.16, wspace=0.31, hspace=0.46)
    stem = options.output / 'Hepta_WSP_Full_BP_Comparison_20261225'
    figure.savefig(stem.with_suffix('.png'), dpi=180)
    figure.savefig(stem.with_suffix('.pdf'))
    plt.close(figure)
    artifacts = (table_path, stem.with_suffix('.png'), stem.with_suffix('.pdf'))
    provenance = dict(schema='hepta.wsp.bp-comparison-figure.v1',
                      inputs={'primary_table': identity(options.primary_table),
                              'bp_result': identity(options.bp_result)},
                      source=identity(Path(__file__)), rows=len(records),
                      new_experiments=False, artifacts={path.name: identity(path) for path in artifacts})
    (options.output / 'Hepta_WSP_BP_Figure_Provenance_20261225.json').write_text(
        json.dumps(provenance, indent=2, sort_keys=True) + '\n')
    print(json.dumps(provenance, sort_keys=True))


if __name__ == '__main__':
    main()
