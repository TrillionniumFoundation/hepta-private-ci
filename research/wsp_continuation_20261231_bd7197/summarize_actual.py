"""Regenerate descriptive tables/figures from the immutable actual experiment."""
import csv
import hashlib
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator

ROOT = Path(__file__).resolve().parent
raw = (ROOT / 'actual/RESULT.json').read_bytes()
assert hashlib.sha256(raw).hexdigest() == '64ab7e5fe220a1a56efbd821d42c9315f5b6ef558566513e61c4b75917fec360'
data = json.loads(raw)
fields = ['candidate', 'split', 'speech_mse', 'common_f', 'common_u', 'budget',
          'backward_passes', 'development_gate', 'beats_validation_silence', 'promotion']
rows = []
for name in ['no_edit', 'silence']:
    for split, result in data[name].items():
        rows.append(dict(candidate=name, split=split, speech_mse=result['speech_mse'],
                         common_f=result['common_f'], common_u=result['common_u'], budget=0,
                         backward_passes=0, development_gate='', beats_validation_silence='', promotion=False))
for candidate in data['candidates']:
    for split, result in candidate['splits'].items():
        rows.append(dict(candidate=candidate['name'], split=split, speech_mse=result['speech_mse'],
                         common_f=result['common_f'], common_u=result['common_u'],
                         budget=candidate['details'].get('relative_budget'),
                         backward_passes=candidate['details'].get('backward_passes', 0),
                         development_gate=candidate['development_nonregression_gate'],
                         beats_validation_silence=candidate['validation_beats_silence'],
                         promotion=candidate['promotion_permitted']))
with (ROOT / 'actual/ABLATION.csv').open('w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)

colors = ['#15617a', '#3a9b91', '#9ba5af', '#dd9439', '#875a9d'] * 2
labels = ['Direct', 'Bias', 'Random', 'Adam\n(surrogate)', 'Adam\n(F)'] * 2
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.spines.top': False,
                     'axes.spines.right': False, 'svg.fonttype': 'none'})
fig, axes = plt.subplots(1, 2, figsize=(15.6, 6), sharey=True)
for ax, split in zip(axes, ['validation', 'test']):
    values = [c['splits'][split]['speech_mse'] * 1e4 for c in data['candidates']]
    ax.bar(range(10), values, color=colors, width=.73, edgecolor='white', linewidth=.7, zorder=3)
    ax.axhline(data['no_edit'][split]['speech_mse'] * 1e4, color='#a74742', ls='--', lw=1.7, label='Original checkpoint')
    ax.axhline(data['silence'][split]['speech_mse'] * 1e4, color='#202c37', ls=':', lw=2, label='Silence control')
    ax.axvline(4.5, color='#b9c3cc', lw=1)
    ax.set_xticks(range(10), labels)
    ax.set_title(split.capitalize(), loc='left', fontweight='bold', fontsize=13)
    ax.set_ylim(0, 10.9); ax.set_xlim(-.65, 9.65)
    ax.yaxis.set_major_locator(MultipleLocator(2)); ax.grid(axis='y', alpha=.16, zorder=0)
    ax.text(2, 10.35, '1% norm budget', ha='center', color='#475569')
    ax.text(7, 10.35, '10% norm budget', ha='center', color='#475569')
    for x, y in enumerate(values):
        ax.text(x, y+.09, f'{y:.2f}', ha='center', va='bottom', fontsize=8)
axes[0].set_ylabel('Speech reconstruction MSE × 10⁴  (lower is better)')
axes[1].legend(loc='upper center', bbox_to_anchor=(.49, -.18), ncol=2, frameon=False)
fig.suptitle('Actual HCSN checkpoint: direct edits improve the parent, but all lose to silence',
             x=.06, ha='left', fontsize=15, fontweight='bold')
fig.text(.06, .04, '64 speech observations per split; fixed encoder and image model. These previously exposed splits are development evidence.\n'
         'Adam variants use 64 projected steps each. No candidate is approved for production.', fontsize=10, color='#475569')
fig.subplots_adjust(top=.84, bottom=.25, left=.06, right=.98, wspace=.11)
for suffix in ['png', 'svg']:
    fig.savefig(ROOT / ('actual/HCSN_Decoder_Ablation_20261231.' + suffix), dpi=170, facecolor='white')
print(json.dumps({'rows': len(rows), 'source_result_sha256': hashlib.sha256(raw).hexdigest(),
                  'new_model_forwards': 0, 'new_training_steps': 0}))
