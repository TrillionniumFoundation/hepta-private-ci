"""Plot only the saved, independently read-back manufactured-study returns."""
from pathlib import Path
import csv
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import NullFormatter

B=Path(__file__).resolve().parent
R=B/'root_ndu_multinoise_numeric_actual_v2'
data=json.loads((R/'RESULT.json').read_bytes())
assert json.loads((R/'ROOT_ACTUAL_REVIEW.json').read_bytes())['passed']
out=R/'figures'
out.mkdir(exist_ok=True)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(1,2,figsize=(10.8,4.4))
styles={'component':{'color':'#2155a3','marker':'o','linestyle':'-'},
        'radial':{'color':'#cc6418','marker':'^','linestyle':'--','markerfacecolor':'white'}}
for kind in ('component','radial'):
    g=[r for r in data['global'] if r['kind']==kind]
    local=data['local'][kind]
    axes[0].loglog([r['h'] for r in g],[r['linf_error'] for r in g],label=kind.capitalize(),linewidth=1.7,markersize=6,**styles[kind])
    axes[1].loglog([r['h'] for r in local],[r['linf_one_step_error'] for r in local],label=kind.capitalize(),linewidth=1.7,markersize=6,**styles[kind])
g=[r for r in data['global'] if r['kind']=='component']
l=data['local']['component']
axes[0].loglog([r['h'] for r in g],[g[0]['linf_error']*r['h']/g[0]['h'] for r in g],':',color='#6a7075',label='Slope 1 reference')
axes[1].loglog([r['h'] for r in l],[l[0]['linf_one_step_error']*(r['h']/l[0]['h'])**2 for r in l],':',color='#6a7075',label='Slope 2 reference')
for ax in axes:
    ax.invert_xaxis()
    ax.set_xlabel('Time step h (decreasing to the right)')
    ax.grid(True,which='both',alpha=.2)
    ax.legend(frameon=False,fontsize=9)
for ax,ns in zip(axes,((8,16,32,64),(8,16,32,64,128))):
    ax.set_xticks([1/n for n in ns])
    ax.set_xticklabels([f'1/{n}' for n in ns])
    ax.xaxis.set_minor_formatter(NullFormatter())
axes[0].set_title('Global value error; grid side = 4 / h',fontsize=11)
axes[1].set_title('Local defect; exact child values',fontsize=11)
axes[0].set_ylabel('Maximum absolute error')
axes[1].set_ylabel('Maximum one-step error')
fig.suptitle('Manufactured two-noise NDU–HJB: fixed first run',fontsize=14,x=.51,y=.99)
fig.text(.5,.012,'Separate forcings. Global space and time are refined together. F64 observations, not interval bounds.',ha='center',fontsize=8.5,color='#464b52')
fig.tight_layout(rect=(0,.05,1,.93))
fig.savefig(out/'multinoise_convergence.png',dpi=180)
fig.savefig(out/'multinoise_convergence.svg')
with (out/'global_errors.csv').open('w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=['kind','n','grid_side','h','linf_error','rms_error','root_residual_max','seconds'])
    writer.writeheader()
    writer.writerows({k:r[k] for k in writer.fieldnames} for r in data['global'])
print(json.dumps({'saved':[p.name for p in sorted(out.iterdir())],'new_experiment_runs':0}))
