#!/usr/bin/env python3
"""Analytic illustration of the declared scalar controller, not a training experiment."""
from pathlib import Path
import json
import hashlib
import numpy as np
from scipy.special import lambertw
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'boundary_feedback_figures_v1'
OUT.mkdir(exist_ok=False)
z=np.linspace(0.0,6.0,1801)
gains=np.array([2.0,np.e,4.5])
risks=(1+z)*np.exp(-z)
H=z[None,:]+gains[:,None]*risks[None,:]
derivative=1-gains[:,None]*z[None,:]*np.exp(-z)[None,:]
high=4.5
fold_z=np.array([-lambertw(-1/high,0).real,-lambertw(-1/high,-1).real])
fold_v=fold_z+high*(1+fold_z)*np.exp(-fold_z)
fold_b=high*(1+fold_z)*np.exp(-fold_z)
data=OUT/'boundary_feedback_plot_data.npz'
np.savez_compressed(data,z=z,gains=gains,risk=risks,H=H,derivative=derivative,
                    fold_z=fold_z,fold_v=fold_v,fold_b=fold_b)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,
                     'axes.spines.top':False,'axes.spines.right':False,
                     'axes.grid':True,'grid.alpha':.18,'svg.fonttype':'none'})
fig,axes=plt.subplots(1,2,figsize=(12.4,5.6),layout='constrained')
colors=['#246A94','#D89C25','#9B4E75']
labels=[r'$a=2$',r'$a=e$',r'$a=4.5$']
for i in range(3):
    axes[0].plot(z,H[i],color=colors[i],lw=2.2,label=labels[i])
axes[0].scatter([1],[3],color=colors[1],s=35,zorder=5)
axes[0].annotate('Critical point\nCubic inverse response',(1,3),xytext=(1.8,1.25),
                 arrowprops={'arrowstyle':'->','color':'#60666E'},fontsize=9)
axes[0].set(xlim=(0,5.8),ylim=(.8,6.3),xlabel=r'Margin coordinate $z$',
            ylabel=r'Input $v=H_a(z)$',title='A  Smooth risk creates nonmonotone feedback')
axes[0].legend(loc='upper left',frameon=False)

v=H[2];boundary=high*risks
stable=derivative[2]>=0
axes[1].plot(np.where(stable,v,np.nan),np.where(stable,boundary,np.nan),
             color='#246A94',lw=2.5,label='Stable active equilibrium')
axes[1].plot(np.where(~stable,v,np.nan),np.where(~stable,boundary,np.nan),
             color='#B55D3A',lw=2.1,ls='--',label='Unstable active equilibrium')
axes[1].plot([3.45,high],[high,high],color='#52616B',lw=2,
             label='Stable default equilibrium')
axes[1].scatter(fold_v,fold_b,color='#B55D3A',s=30,zorder=5)
for x in fold_v:
    axes[1].axvline(x,color='#8C939A',ls=':',lw=1)
axes[1].axvspan(max(high,float(fold_v[1])),float(fold_v[0]),
                color='#D8C4DC',alpha=.4,label='Three active equilibria')
axes[1].set(xlim=(3.45,5.35),ylim=(0,4.9),xlabel=r'Input $v$',
            ylabel=r'Boundary $\lambda(b-\beta)$',title=r'B  Equilibrium branches at $a=4.5$')
handles,legend_labels=axes[1].get_legend_handles_labels()
fig.legend(handles,legend_labels,loc='outside lower center',ncol=2,fontsize=9,frameon=False)
fig.suptitle('Continuous boundary feedback with smooth risk\nAnalytic equilibria; no training or time integration',fontsize=14,fontweight='bold')
for ext in ('png','svg','pdf'):
    fig.savefig(OUT/f'HCSN_Boundary_Feedback.{ext}',dpi=180,
                metadata={'Creator':'HCSN analytic illustration'} if ext!='png' else {})
plt.close(fig)
files=[]
for p in sorted(OUT.iterdir()):
    d=p.read_bytes();files.append({'file':p.name,'bytes':len(d),'sha256':hashlib.sha256(d).hexdigest()})
record={'schema':'hcsn.scalar-boundary.analytic-illustration.v1','training_runs':0,
        'time_integrations':0,'controller':'b=beta+g*P(V-b), P(s)=(1+lambda*s)*exp(-lambda*s) for s>0; P=1 otherwise',
        'fixed_dimensionless_gains':gains.tolist(),'plot_points':len(z),
        'fold_z':fold_z.tolist(),'fold_input':fold_v.tolist(),
        'fold_dimensionless_boundary':fold_b.tolist(),
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'numpy':np.__version__,'matplotlib':matplotlib.__version__,'files':files,
        'scope':'Analytic controller illustration, separate from the optimal reset-QVI family and numerical qualifications.'}
(OUT/'FIGURE_IDENTITY.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record,indent=2))
