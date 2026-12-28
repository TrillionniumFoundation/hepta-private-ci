"""Render existing exact endpoint metrics; no model, fitting, or policy search."""
from pathlib import Path
from fractions import Fraction
import hashlib
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE / 'actual_v1/EXACT_RESULTS.json'
raw = SOURCE.read_bytes()
assert hashlib.sha256(raw).hexdigest() == '40aa8538279841da730c99ae144c40a6236088dd43bd9bd0e58431809f08adac'
saved = json.loads(raw)
A = 'target012_quantization_guard_RN32'
B = 'adam_anchor_occupancy_r0.0001_lr0.001_s1000_a0.25'
out = HERE / 'figures'
out.mkdir(exist_ok=True)
coefficients = {}
for law, metrics in saved['endpoint_metrics'].items():
    def value(arm, name):
        return Fraction(metrics[arm][name]['exact'])
    mean = value(A, 'mean') - value(B, 'mean')
    risk = value(B, 'pooled_CVaR95_loss') - value(A, 'pooled_CVaR95_loss')
    calls = value(B, 'calls') - value(A, 'calls')
    assert mean < 0 and risk > 0 and calls > 0
    coefficients[law] = {'delta_mean': str(mean), 'risk_gain': str(risk),
                         'call_gain': str(calls), 'intercept': str(-mean/calls),
                         'slope': str(-risk/calls),
                         'display': dict(delta_mean=float(mean), risk_gain=float(risk),
                                         call_gain=float(calls), intercept=float(-mean/calls),
                                         slope=float(-risk/calls))}
kappa = np.linspace(0, .5, 601)
curves = {law: v['display']['intercept'] + v['display']['slope'] * kappa
          for law, v in coefficients.items()}
low = np.maximum(0, np.minimum(curves['learned'], curves['independent']))
high = np.maximum(0, np.maximum(curves['learned'], curves['independent']))
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11,
                     'axes.spines.top': False, 'axes.spines.right': False,
                     'svg.fonttype': 'none', 'savefig.facecolor': 'white'})
fig, ax = plt.subplots(figsize=(9.2, 6.1), constrained_layout=True)
ax.fill_between(kappa, high, .025, color='#d9ece8', label='Direct edit wins under both laws')
ax.fill_between(kappa, low, high, color='#f5e3c0', label='Ranking depends on the law')
ax.fill_between(kappa, 0, low, color='#e9eaf0', label='Adam wins under both laws')
ax.plot(kappa, curves['learned'], color='#175b5a', lw=2.2, label='Learned-law equality')
ax.plot(kappa, curves['independent'], color='#ba6b21', lw=2.0, ls='--', label='Independent-law equality')
ax.set(xlim=(0,.5), ylim=(0,.025), xlabel='Tail-risk penalty κ', ylabel='Cost per call c')
ax.set_title('Two fixed endpoints have different NDU tradeoffs', loc='left', fontsize=17, pad=40)
ax.text(0,1.055,'NDU = mean reward − κ × CVaR95(loss) − c × expected calls',
        transform=ax.transAxes, fontsize=11, color='#3d4650')
ax.text(.31,.017,'Lower tail risk and fewer calls\ncan outweigh the mean-reward gap',
        color='#175b5a', fontsize=11, ha='center')
ax.text(.105,.0033,'Higher mean reward\nfavors Adam here',color='#444658',ha='center')
ax.grid(alpha=.15)
ax.legend(loc='upper right',fontsize=8.5,frameon=False)
fig.supxlabel('177 exposed development worlds · frozen endpoints · saved exact distributions\n'
              'Display conversion only; no new target, gradient, rollout, or endpoint selection.',
              fontsize=9,color='#59626b')
paths = []
for suffix in ('svg','png'):
    path = out / ('NDU_Edit_Adam_Frontier.'+suffix)
    fig.savefig(path,dpi=180,metadata={'Creator':'Hepta WSP saved-result visualization'} if suffix=='svg' else None)
    data=path.read_bytes();paths.append({'name':path.name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
plt.close(fig)
receipt={'schema':'saved-NDU-frontier-visualization-v1','source_sha256':hashlib.sha256(raw).hexdigest(),
         'coefficients':coefficients,'new_model_gradient_rollout_or_candidate_calls':0,
         'scope':'Display of previous fixed exposed-development endpoint metrics; no new quality evidence',
         'files':paths}
(out/'FIGURE_PROVENANCE.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print(json.dumps({'files':paths,'display_coefficients':{k:v['display'] for k,v in coefficients.items()}}))
