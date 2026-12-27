"""Plot saved results only; never import or rerun the operator."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

root=Path(__file__).resolve().parents[1]
result=json.loads((root/'actual_v1/returns/RESULT.json').read_bytes())
rows=json.loads((root/'actual_v1/returns/CONSISTENCY_ALL_75.json').read_bytes())
summary=result['summary_by_h']
h=[r['h'] for r in summary]
plt.rcParams.update({'font.size':11,'axes.titlesize':13,'axes.spines.top':False,'axes.spines.right':False})
fig,axs=plt.subplots(1,3,figsize=(17,5.3),layout='constrained')
ax=axs[0]
ax.loglog(h,[r['max_hard_generator_error'] for r in summary],'o-',color='#165A72',label='Hard control: observed')
ax.loglog(h,[r['max_soft_generator_error'] for r in summary],'s--',color='#D26832',label='Smooth control: observed')
ax.loglog(h,[r['hard_bound'] for r in summary],':',color='#555555',label='Predeclared hard bound 0.6h')
ax.set(xlabel='Step h',ylabel='Maximum generator residual',title='A. Consistency on 75 fixed combinations')
ax.grid(True,which='both',alpha=.2)
ax.legend(fontsize=9,loc='upper left')
ax=axs[1]
values=[result['old_direct_gain']*1e6,result['new_hard_gain']*1e6,result['new_soft_gain']*1e6]
bars=ax.bar(['Original direct\nrisk subtraction','Positive kernel\nhard game','Positive kernel\nsmooth game'],values,color=['#B44747','#165A72','#D26832'])
ax.axhline(0,color='#444444',linewidth=.8)
for bar,value in zip(bars,values):
    ax.text(bar.get_x()+bar.get_width()/2,value+(.35 if value>=0 else -.35),f'{value:+.3f}',ha='center',va='bottom' if value>=0 else 'top',fontsize=11)
ax.set(ylabel='Utility change for the same positive bump (×10⁻⁶)',title='B. Pointwise comparison counterexample',ylim=(-4.8,13))
ax.text(.5,-.2,'Different finite-step operators; not natural-task quality gains',transform=ax.transAxes,ha='center',fontsize=9)
ax=axs[2]
selected=sorted([r for r in rows if r['h']==.0625 and r['sigma']==1],key=lambda r:r['x'])
data=np.array([r['operator']['gradient_score'] for r in selected])
im=ax.imshow(data,aspect='auto',origin='lower',extent=[-.17,.17,-2.5,2.5],cmap='Blues',vmin=0,vmax=1,interpolation='nearest')
ax.set(xlabel='Fixed drift-control grid b',ylabel='State x',title='C. Positive smooth score weights, h=1/16',yticks=[-2,-1,0,1,2])
fig.colorbar(im,ax=ax,label='∂S / ∂q',shrink=.8)
fig.suptitle('Preserving the tanh² Hamiltonian with positive Gaussian drift kernels',fontsize=17,fontweight='bold')
fig.text(.5,-.035,'One fixed reference run · analytical Gaussian formulas · binary64 observations · no model, target or random sampling',ha='center',fontsize=10)
for extension in ('png','pdf','svg'):
    path=root/('POSITIVE_KERNEL_RESULTS.'+extension)
    if path.exists():
        raise FileExistsError(str(path))
    fig.savefig(path,dpi=160,bbox_inches='tight')
plt.close(fig)
print(json.dumps({'read_saved_results':True,'new_operator_evaluations':0,'figures':3}))
