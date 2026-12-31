"""Draw saved observations; no model, native call or new experiment."""
from pathlib import Path
import csv
import hashlib
import json
import os
os.environ.setdefault('MPLCONFIGDIR', '/tmp/hepta-wsp-9b72/matplotlib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path('/workspace/scratch/9b72e7570ca3')
DEST = Path('/tmp/hepta-wsp-9b72/deliverables')
DEST.mkdir(parents=True, exist_ok=True)
name = 'Hepta_WSP_Actual_Controls_20261230_9b72.png'
assert not (DEST / name).exists()
public_path = ROOT / 'literature/raw_v2/pilot_result.json'
quality_path = ROOT / 'speech_stage_d/D_QUALITY_12_ROWS.csv'
representation_path = ROOT / 'speech_representation/COMPLETED_RESULT_REVIEW.json'
public = json.loads(public_path.read_text())
quality = list(csv.DictReader(quality_path.open()))
representation = json.loads(representation_path.read_text())
conditions = ['base_zero_shot', 'base_16_shot', 'author_delta',
              'random_42', 'random_137', 'random_271', 'restored_zero_shot']
counts = []
for key in conditions:
    row = public['conditions'][key]
    assert row['n'] == 114
    counts.append([round(114 * row['accuracy']), sum(row['strict_correct'])])
assert counts == [[3,2],[110,110],[103,100],[3,2],[3,2],[3,2],[3,2]]
excess_direct = [100*(float(r['direct_B_mean_MSE'])/float(r['zero_endpoint_mean_MSE'])-1) for r in quality]
excess_pg = [100*(float(r['projected_gradient_512_mean_MSE'])/float(r['zero_endpoint_mean_MSE'])-1) for r in quality]
assert len(quality) == 12 and min(excess_direct) > 0 and min(excess_pg) > 0
methods = ['original_cached','zero_output','original_kernel_interface','zero_kernel_interface','identity_source']
ratios = [[r['mean_MSE'][m]/r['mean_MSE']['zero_output'] for m in methods] for r in representation['rows']]

plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,
    'axes.spines.top':False,'axes.spines.right':False,'axes.titleweight':'bold',
    'axes.labelcolor':'#26364A','text.color':'#172B4D','xtick.color':'#344054',
    'ytick.color':'#344054','axes.edgecolor':'#CBD2DC','savefig.facecolor':'white'})
fig, axs = plt.subplots(3,1,figsize=(13.2,11.9),gridspec_kw={'height_ratios':[1.0,1.05,1.08]})
fig.subplots_adjust(left=.075,right=.98,top=.91,bottom=.13,hspace=.69)
fig.suptitle('Weight-space edits: actual effects and strong controls',x=.075,ha='left',y=.974,fontsize=20,fontweight='bold')
fig.text(.075,.942,'Saved observations · 30 December 2026 · Native execution correctness is evaluated separately',fontsize=11,color='#586879')

ax=axs[0]; x=np.arange(7); width=.34
for i,(label,color) in enumerate([('Author prefix score','#667F9A'),('Strict first-line score','#137C87')]):
    ys=[row[i]/114*100 for row in counts]
    bars=ax.bar(x+(i-.5)*width,ys,width,color=color,label=label)
    for bar,row in zip(bars,counts):
        ax.text(bar.get_x()+bar.get_width()/2,bar.get_height()+2.4,str(row[i]),ha='center',va='bottom',fontsize=9)
ax.set_title('A  Public Qwen 0.5B replay: fixed delta improves the task; ICL remains stronger',loc='left',pad=13,fontsize=12)
ax.set_xticks(x,['Base\nzero-shot','Base\n16-shot ICL','Author\nfixed delta','Random\nseed 42','Random\nseed 137','Random\nseed 271','Restored\nzero-shot'])
ax.set_ylabel('Accuracy (%)');ax.set_ylim(0,115);ax.set_yticks([0,25,50,75,100]);ax.grid(axis='y',alpha=.18);ax.set_axisbelow(True)
ax.legend(loc='upper right',frameon=False,ncol=2,bbox_to_anchor=(1,1.02))
ax.text(1,-.29,'Numbers above bars: correct / 114. Seven frozen groups; 2,688 edited weights; no new editor search.',transform=ax.transAxes,ha='right',fontsize=9,color='#586879')

ax=axs[1];x=np.arange(12)
ax.bar(x,excess_direct,.56,color='#D37B46',alpha=.88,label='Direct scalar edit')
ax.scatter(x,excess_pg,s=29,marker='x',color='#183C59',linewidths=1.3,label='Matched PG512',zorder=4)
ax.axhline(0,color='#137C87',lw=1.5,label='Zero-output baseline')
ax.set_title('B  Actual Hepta checkpoints: all 12 extended-data comparisons lose to zero output',loc='left',pad=13,fontsize=12)
ax.set_ylabel('Excess MSE over zero (%)\nPositive = worse than zero')
ax.set_ylim(-.04,max(excess_direct)*1.28)
ax.set_xticks(x,[{'validation':'Val','test':'Test','lineage_unseen':'Lineage'}[r['split']] for r in quality],fontsize=9)
for start,label in [(0,'original_mean'),(3,'original_ndu'),(6,'context_mean'),(9,'context_ndu')]:
    ax.text(start+1,-.23,label,ha='center',transform=ax.get_xaxis_transform(),fontsize=10)
for cut in [2.5,5.5,8.5]:ax.axvline(cut,color='#CBD2DC',lw=.8,ls=':')
ax.grid(axis='y',alpha=.18);ax.set_axisbelow(True)
ax.legend(loc='upper right',frameon=False,ncol=3,fontsize=9)
ax.text(1,-.40,'64 rows per split. Prior exposure is retained; “Lineage” is not a pristine project-wide holdout.',transform=ax.transAxes,ha='right',fontsize=9,color='#586879')

ax=axs[2];x=np.arange(4);width=.15
labels=['Original','Zero','Original + nullspace interface','Zero + nullspace interface','Identity input']
colors=['#667F9A','#AAB4C0','#137C87','#63A89D','#C4AB74']
for i,(label,color) in enumerate(zip(labels,colors)):
    vals=[r[i] for r in ratios]
    ax.bar(x+(i-2)*width,vals,width,color=color,label=label)
    if i==4:
        ax.scatter(x+(i-2)*width,vals,s=24,color=color,marker='D',zorder=4)
ax.axhline(1,color='#68798A',lw=.8,ls='--')
ax.set_xticks(x,[r['arm'] for r in representation['rows']])
ax.set_ylim(-.055,1.52);ax.set_ylabel('MSE / zero-output MSE')
ax.set_title('C  Representation controls: input reuse lowers exposed self-reconstruction error',loc='left',pad=13,fontsize=12)
ax.grid(axis='y',alpha=.18);ax.set_axisbelow(True)
ax.legend(loc='upper left',frameon=False,ncol=3,fontsize=8.7)
ax.text(1,-.25,'Same 64 exposed TRAIN rows, source = target. Identity is exactly zero MSE by task construction.',transform=ax.transAxes,ha='right',fontsize=9,color='#586879')
fig.text(.075,.025,'Sources: fixed public pilot_result.json; Stage D 12-row quality table; completed five-control representation audit.\nNo new model forward, gradient, native call or sample selection was performed to draw this figure.',fontsize=9,color='#586879',linespacing=1.6)
fig.savefig(DEST/name,dpi=180)
plt.close(fig)
values={'schema':'hepta.wsp.actual-controls-figure.v1','public_counts':dict(zip(conditions,counts)),
        'D_direct_excess_MSE_percent':excess_direct,'D_PG_excess_MSE_percent':excess_pg,
        'representation_methods':methods,'representation_MSE_over_zero':ratios,
        'sources':[{'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in [public_path,quality_path,representation_path]],
        'new_scientific_execution':False,'figure':name,'figure_sha256':hashlib.sha256((DEST/name).read_bytes()).hexdigest()}
(DEST/'FIGURE_VALUES.json').write_text(json.dumps(values,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
print(json.dumps({'figure':str(DEST/name),'bytes':(DEST/name).stat().st_size,'sha256':values['figure_sha256']}))
