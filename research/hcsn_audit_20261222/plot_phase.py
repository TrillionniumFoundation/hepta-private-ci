"""Render the recorded fixed-B input-cycle evidence without rerunning dynamics."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]/'tools/hcsn'
sys.path.insert(0,str(BASE/'fixed_upper_phase_20261222'))
from phase import PhaseCell
SOURCE=BASE/'fixed_upper_phase_20261222'
report_path=SOURCE/'INPUT_QUALIFICATION.json'
tensor_path=SOURCE/'INPUT_QUALIFICATION.npz'
sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
report=json.loads(report_path.read_text())
assert report['status']=='passed' and sha(tensor_path)==report['tensor_artifact']['sha256']
cell=PhaseCell()
with np.load(tensor_path,allow_pickle=False) as data:
    time=data['orbit_time'].copy()
    state=data['orbit_state'].copy()
    channels=data['orbit_channels'].copy()
    below=data['below_2_state'].copy()
coordinate=np.linspace(cell.boundary-.05,cell.model.upper+.05,501)
fields=np.array([cell.channels(float(x))[:2] for x in coordinate])
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                     'svg.fonttype':'none','font.family':'DejaVu Sans'})
fig,axes=plt.subplots(1,3,figsize=(14.5,4.2),layout='constrained')
blue,orange,green='#0072B2','#D55E00','#009E73'
ax=axes[0]
ax.plot(coordinate,fields[:,0],color=blue,label='Call c(x)',lw=2)
ax.plot(coordinate,fields[:,1],color=orange,label='Risk p(x)',lw=2)
ax.axvline(cell.boundary,color='.4',ls='--',lw=1,label='Fixed boundary b')
ax.set(xlabel='Activation coordinate x',ylabel='Channel value',title='A  Smooth analytic channels')
ax.legend(frameon=False,loc='upper left')
ax=axes[1]
ax.plot(state[:,0],state[:,1],color=orange,lw=2,label='Above threshold: stable cycle')
ax.plot(below[:,0],below[:,1],color=blue,lw=1.5,label='Below threshold: contracting return')
ax.scatter([report['equilibria']['above']['equilibrium_x']],
           [report['equilibria']['above']['equilibrium_v']],s=20,color=orange,marker='x')
ax.set(xlabel='Activation x',ylabel='Recovery v',title='B  Fixed-weight input transition')
ax.legend(frameon=False,loc='upper left',fontsize=8)
ax=axes[2]
ax.plot(time,state[:,0]-cell.boundary,color=green,lw=2,label='Margin x-b')
ax.plot(time,channels[:,0],color=blue,lw=1.8,label='Call c')
ax.plot(time,channels[:,1],color=orange,lw=1.8,label='Risk p')
ax.set(xlabel='Model time',ylabel='Continuous output',title='C  One recorded stable period')
ax.legend(frameon=False,loc='center right',fontsize=8)
for ax in axes:ax.grid(alpha=.17)
fig.suptitle('Two-state phase model: analytic channels, input threshold and continuous outputs',fontsize=13)
outputs=[]
for ext in ('png','svg'):
    path=HERE/('phase_input_cycle.'+ext)
    fig.savefig(path,dpi=190)
    outputs.append(dict(file=path.name,sha256=sha(path),bytes=path.stat().st_size))
plt.close(fig)
manifest=dict(schema='hepta.hcsn.phase-input-cycle-figure.v1',
    inputs={str(p.relative_to(HERE.parents[1])):sha(p) for p in
            (report_path,tensor_path,SOURCE/'phase.py',BASE/'fixed_upper_cost_20261222/fixed_upper.py')},
    plot_source_sha256=sha(Path(__file__)),outputs=outputs,
    numerical_dynamics_rerun=False,scope='recorded numerical orbit; no reset or boundary crossing; model time is not runtime')
(HERE/'PHASE_FIGURE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(manifest))
