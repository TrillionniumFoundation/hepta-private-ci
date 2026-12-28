"""Read saved evidence only; never import or execute the neuron model."""
import hashlib
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
DATA = HERE/'results'
receipt = DATA/'QUALIFICATION.json'
trajectory = DATA/'TRAJECTORIES.npz'
digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
record = json.loads(receipt.read_text())
if digest(trajectory) != record['trajectory_sha256']:
    raise ValueError('saved trajectory identity mismatch')
arrays = np.load(trajectory, allow_pickle=False)
cycle, phase = record['refinements'][-1], record['phase']
path = arrays['cycle_2_augmented']
boundary = record['parameters'][2]
ks = np.arange(1, 9)
analytic = -arrays['event_covectors'][:, 1]
fd = np.asarray(record['finite_k_kicks'][-1]['fd'])
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                     'axes.spines.top': False, 'axes.spines.right': False})
fig, axes = plt.subplots(1, 2, figsize=(10.8, 4.1))
ax = axes[0]
ax.plot(path[:, 0], path[:, 1], color='#176c8c', lw=2)
ax.axvline(boundary, color='#b64b28', lw=1.3, ls='--', label='Held boundary b')
ax.scatter([boundary], [cycle['q']], color='#b64b28', s=38, zorder=5,
           label='Positive-x section crossing')
ax.set(xlabel='Physical state x', ylabel='Recovery v', title='A. Existing autonomous oscillator')
ax.text(.55, .78, f"T = {cycle['period']:.8f}\nTransverse multiplier = {cycle['P_q']:.6f}",
        transform=ax.transAxes, ha='center', va='top', fontsize=9)
ax.legend(loc='center', bbox_to_anchor=(.57, .31), frameon=False, fontsize=8)
ax.grid(alpha=.16)
ax = axes[1]
ax.plot(ks, analytic, color='#176c8c', lw=1.8, label='Event-corrected linear response')
ax.scatter(ks, fd, marker='x', s=45, color='#b64b28', lw=1.3,
           label='Independent physical kick replay')
ax.axhline(-phase['Z0'][1], color='#59646b', ls='--', lw=1.2,
           label='Asymptotic phase limit')
ax.set(xlabel='Future boundary crossing k', ylabel=r'$\partial t_k / \partial v_0$',
       title='B. Event timing approaches phase response', xticks=ks)
ax.legend(loc='lower right', frameon=False, fontsize=8)
ax.grid(alpha=.16)
fig.suptitle('Call/Risk flow: orbit continuation and phase sensitivity', fontsize=13, y=.99)
fig.text(.5, .02, 'Synthetic numerical model · held controls · no dataset or training\n'
         'Source: oscillation/results/QUALIFICATION.json + TRAJECTORIES.npz; numeric evidence, conditional theory',
         ha='center', fontsize=8, color='#4a5156')
fig.tight_layout(rect=(0, .095, 1, .94))
png, svg = HERE/'ORBIT_PHASE.png', HERE/'ORBIT_PHASE.svg'
fig.savefig(png, dpi=180)
fig.savefig(svg)
plt.close(fig)
metadata = dict(receipt_sha256=digest(receipt), trajectory_sha256=digest(trajectory),
    plot_script_sha256=digest(Path(__file__)), png_sha256=digest(png), svg_sha256=digest(svg),
    source_paths=['results/QUALIFICATION.json', 'results/TRAJECTORIES.npz'],
    panel_a_keys=['cycle_2_augmented', 'refinements[-1]', 'parameters'],
    panel_b_keys=['event_covectors', 'finite_k_kicks[-1].fd', 'phase.Z0'],
    model_calls=0, scientific_experiments=0, figure_is_existence_proof=False)
(HERE/'FIGURE_SOURCES.json').write_text(json.dumps(metadata, indent=2)+'\n')
print(json.dumps(metadata, indent=2))
