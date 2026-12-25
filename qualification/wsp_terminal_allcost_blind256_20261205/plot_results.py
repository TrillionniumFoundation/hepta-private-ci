"""Plot the complete finite means; population intervals remain in SUMMARY."""
from pathlib import Path
import hashlib
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parent
raw = (root / 'SUMMARY.json').read_bytes()
data = json.loads(raw)['statistics']['domains']
labels = ['terminal_q61', 'joint_q91', 'terminal_fista', 'terminal_adam']
names = ['Terminal Q61', 'Joint Q91', 'Terminal FISTA', 'Terminal Adam']
fig, axes = plt.subplots(1, 2, figsize=(11.2, 5.1), sharey=True)
colors = {'iid': '#2166ac', 'ood': '#b2182b'}
for ax, objective, title in zip(axes, ('linear', 'ndu'), ('Linear utility', 'NDU at extra cost C = 0')):
    for domain, shift in [('iid', -0.18), ('ood', 0.18)]:
        records = data[domain]['objectives'][objective]['contrasts']
        means = {v['candidate']: sum(v['finite_mean_gain']['display']) / 2 for v in records if v['baseline'] == 'original'}
        ys = [means[label] for label in labels]
        bars = ax.bar([i+shift for i in range(4)], ys, width=0.34, label=domain.upper(), color=colors[domain])
        for bar, y in zip(bars, ys):
            ax.text(bar.get_x()+bar.get_width()/2, y+(0.00035 if y>=0 else -0.00035), f'{y:+.4f}', ha='center', va='bottom' if y>=0 else 'top', fontsize=8, rotation=0)
    ax.axhline(0, color='#333333', linewidth=0.8)
    ax.set_xticks(range(4), names, rotation=18, ha='right')
    ax.set_title(title)
    ax.set_ylim(-0.0155, 0.016)
    ax.grid(axis='y', alpha=0.2)
    ax.set_axisbelow(True)
    ax.legend(frameon=False)
axes[0].set_ylabel('Finite cohort mean gain versus original')
fig.suptitle('All-cost study: 128 IID + 128 OOD new worlds', fontsize=14)
fig.text(0.5, 0.035, 'All four fail state retention; NDU checked for all C >= 0. All 28 simultaneous 95% population intervals include zero.', ha='center', fontsize=9)
fig.subplots_adjust(top=0.83, bottom=0.23, left=0.09, right=0.98, wspace=0.14)
fig.savefig(root / 'COMPARISON.png', dpi=160)
fig.savefig(root / 'COMPARISON.svg')
(root / 'PLOT_PROVENANCE.json').write_text(json.dumps({'input_sha256':hashlib.sha256(raw).hexdigest(),'input':'SUMMARY.json','plotted':'Finite cohort means; no population inference from bar height','source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},sort_keys=True,indent=2)+'\n')
