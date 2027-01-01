"""Plot the qualified constant-clock state law without fitting parameters."""
import hashlib
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from transient_reference import ConstantClockModel, TransientLaw

root = Path(__file__).resolve().parent
model = ConstantClockModel(1,.5,1.5,.5,.25)
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,axes = plt.subplots(2,2,figsize=(12,7.2),layout='constrained')
x,z = np.linspace(0,2,400),np.linspace(0,.25,350,endpoint=False)
colors = ['#245c85','#c56b28','#38805d']
for t,color in zip([.125,.5,1.25],colors):
    law = TransientLaw(model,'active',.4,t)
    axes[0,0].plot(x,[law.active_density(y) for y in x],color=color,label=f't = {t:g}')
    axes[0,1].plot(z,[law.age_density(a) for a in z],color=color,label=f't = {t:g}')
axes[0,0].set(title='Active-state density',xlabel='Distance from threshold',ylabel='Probability density')
axes[0,1].set(title='Refractory-age density',xlabel='Physical age',ylabel='Probability density')
for ax in axes[0]:
    ax.legend(frameon=False)
times = np.linspace(0,1.5,300)
mixture,collapsed = [],[]
for t in times:
    mixture.append(sum(TransientLaw(model,'active',q,float(t)).count_moments()['mean']/2 for q in (.4,.8)))
    collapsed.append(TransientLaw(model,'active',.6,float(t)).count_moments()['mean'])
axes[1,0].plot(times,mixture,label='Initial mixture: 0.4 / 0.8',color=colors[0])
axes[1,0].plot(times,collapsed,label='Initial mean only: 0.6',color=colors[1],ls='--')
axes[1,0].fill_between(times,mixture,collapsed,color=colors[1],alpha=.15)
axes[1,0].set(title='Equal means do not preserve future events',xlabel='Physical time',ylabel='Expected event count')
exit_time = .25-.0625
before = np.linspace(0,exit_time,120,endpoint=False)
after = np.linspace(exit_time,.6,180)
axes[1,1].plot(before,np.zeros_like(before),color=colors[0])
axes[1,1].plot(after,[TransientLaw(model,'refractory',.0625,float(t)).active_mass() for t in after],color=colors[0],label='Retain age 0.0625')
axes[1,1].plot(after[0],1,'o',color=colors[0],ms=4)
axes[1,1].plot(np.r_[before,after],[TransientLaw(model,'active',.5,float(t)).active_mass() for t in np.r_[before,after]],color=colors[1],ls='--',label='Reset immediately (negative control)')
axes[1,1].axvline(exit_time,color='#777777',lw=.8,ls=':')
axes[1,1].set(title='Existing age preserves deterministic exit',xlabel='Physical time',ylabel='Active probability',ylim=(-.03,1.05))
for ax in axes[1]:
    ax.legend(frameon=False,fontsize=8)
fig.suptitle('HCSN R19: full-state propagation under a fixed physical clock',fontsize=15)
for suffix in ['png','svg']:
    fig.savefig(root/f'TRANSIENT_VALIDATION.{suffix}',dpi=180)
manifest={'schema':'hepta.r19.transient-plot.v1','model':vars(model),'source_sha256':hashlib.sha256((root/'transient_reference.py').read_bytes()).hexdigest(),'plot_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'purpose':'Illustration of the qualified fixed model; not a task-performance experiment.'}
(root/'TRANSIENT_PLOT_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
