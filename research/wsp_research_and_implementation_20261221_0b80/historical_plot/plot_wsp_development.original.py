"""Plot saved results only; no model, optimizer, or DP execution."""
import hashlib
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
OUT = Path('/tmp/wsp0b80-root-delivery')
OUT.mkdir(exist_ok=True)
paths = [ROOT/'residual_all177/RESULT.json', ROOT/'root_aware_edit/EVALUATION_RESULT.json']
old, new = [json.loads(p.read_bytes()) for p in paths]
assert old['completed'] and new['completed']
arms = ['old_local', 'lp_linf', 'bp_relu', 'bp_linear']
laws = ['independent', 'learned']
data = {}
for law in laws:
    rows = [old['aggregate'][law]['e6']] + [new['aggregate'][arm]['laws'][law]['e6'] for arm in arms[1:]]
    data[law] = [{'mean': r.get('mean_root_delta_display', r.get('uniform177_root_mean_delta_display')),
        'positive': r['positive_roots'], 'negative': r['negative_roots'], 'zero': r['zero_roots']} for r in rows]
    assert all(r['positive']+r['negative']+r['zero'] == 177 for r in data[law])
assert [(r['positive'],r['negative'],r['zero']) for r in data['independent']] == [(r['positive'],r['negative'],r['zero']) for r in data['learned']]
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.titlesize':13,
    'axes.labelsize':11,'axes.spines.top':False,'axes.spines.right':False,'savefig.facecolor':'white'})
fig, axes = plt.subplots(1,2,figsize=(12.5,5.4),gridspec_kw={'width_ratios':[1.15,1]})
x = np.arange(4); width=.35
labels = ['Original local\nresidual','Root-aware\nLP edit','Gradient\nReLU loss','Gradient\nlinear loss']
for j,(law,color) in enumerate(zip(laws,['#245c94','#e58b3c'])):
    y=[1000*r['mean'] for r in data[law]]
    bars=axes[0].bar(x+(j-.5)*width,y,width,color=color,label=law.capitalize(),zorder=3)
    for b,v in zip(bars,y):
        axes[0].annotate(f'{v:+.3f}',(b.get_x()+b.get_width()/2,v),xytext=(0,4 if v>=0 else -4),
            textcoords='offset points',ha='center',va='bottom' if v>=0 else 'top',fontsize=8)
axes[0].axhline(0,color='#5b6570',lw=.8)
axes[0].set_ylabel('Mean root value change vs E6 (x 0.001)')
axes[0].set_title('A  Expected task value',loc='left',fontweight='bold')
axes[0].set_ylim(-10.6,8.7)
axes[0].legend(frameon=False,loc='upper left',fontsize=9)
rows=data['independent']
for j,(field,label,color) in enumerate([('positive','Improved','#16816a'),('negative','Regressed','#b94747')]):
    vals=[r[field] for r in rows]
    bars=axes[1].bar(x+(j-.5)*width,vals,width,color=color,label=label,zorder=3)
    axes[1].bar_label(bars,padding=4,fontsize=10)
axes[1].set_title('B  Roots affected (both laws agree)',loc='left',fontweight='bold')
axes[1].set_ylabel('Number of worlds / 177')
axes[1].set_ylim(0,15.5)
axes[1].set_yticks([0,3,6,9,12,15])
axes[1].legend(frameon=False,loc='upper right',fontsize=9)
for ax in axes:
    ax.set_xticks(x,labels)
    ax.grid(axis='y',color='#dfe4e9',linewidth=.6,zorder=0)
    ax.set_axisbelow(True)
    ax.tick_params(axis='x',length=0,pad=9)
fig.suptitle('Hepta residual editing: local repair versus protected root improvement',
    fontsize=15,fontweight='bold',y=.98)
fig.text(.06,.075,'177 reused development worlds; parent Actor outputs cached. Raw task value, not trading PnL or priced NDU.',fontsize=9,color='#455466')
fig.text(.06,.037,'LP and gradient objectives differ. The two gradient arms produce identical policies here. Unchanged roots: 164 / 173 / 176 / 176.',fontsize=9,color='#455466')
fig.subplots_adjust(top=.84,bottom=.23,left=.075,right=.98,wspace=.27)
stem='Hepta_WSP_Development_Comparison_20261221_0b80'
for ext in ['png','svg']: fig.savefig(OUT/(stem+'.'+ext),dpi=220)
plt.close(fig)
record={'inputs':[{'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths],
    'data':data,'no_new_science':True,'figure_source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
(OUT/(stem+'.json')).write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({'outputs':[str(OUT/(stem+'.'+x)) for x in ['png','svg','json']]}))
