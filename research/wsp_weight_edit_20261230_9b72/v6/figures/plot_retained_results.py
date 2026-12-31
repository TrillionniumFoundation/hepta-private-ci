"""Publication figures from retained results; zero model calls."""
import hashlib,json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
ROOT=Path(__file__).resolve().parent;base=ROOT.parent.parent/'neuron'
sources={'evaluation':base/'pen_experiment/eval_v1/RESULT.private.json','ablation':base/'pen_ablation/run_v1/RESULT.private.json'}
pins={k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in sources.items()}
assert pins['evaluation']=='2a5a073bf459484863f15c6d5939dd90d01aea005dd8ea97e1d03e7ec249b89b'
assert pins['ablation']=='98ec3aed297a147800bfb71ace1c642ab26ace7f66478a6cf7a562fc4af04722'
data=json.loads(sources['evaluation'].read_text())['methods'];groups=json.loads(sources['ablation'].read_text())['groups']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,
 'axes.titleweight':'bold','figure.dpi':130,'savefig.dpi':250,'svg.fonttype':'none','pdf.fonttype':42})
heads=['unchanged','direct','CE','NDU'];labels=['Parent','Direct ridge','CE gradient','NDU gradient']
colors=['#687785','#d9822b','#2679b5','#268771'];rows={}
for h in heads:
 q=data[h];loss=-np.asarray(q['terminal_log_score'],dtype=float)
 assert len(loss)==3498 and np.isfinite(loss).all()
 rows[h]={'accuracy_percent':100*q['accuracy'],'mean_CE':float(loss.mean()),'worst35_CE':float(np.sort(loss)[-35:].mean()),'maximum_CE':float(loss.max())}
 assert abs(rows[h]['mean_CE']-q['mean_CE'])<1e-12
fig,ax=plt.subplots(1,3,figsize=(13.5,4.5),gridspec_kw={'width_ratios':[1,1,1.25]})
for i,(metric,title) in enumerate([('accuracy_percent','Correct classification (%)'),('mean_CE','Mean CE (lower is better)')]):
 vals=[rows[h][metric] for h in heads];ax[i].bar(np.arange(4),vals,color=colors,width=.68)
 ax[i].set_xticks(np.arange(4),labels,rotation=18,ha='right');ax[i].set_title(title,fontsize=10)
 ax[i].set_ylim(0,105 if i==0 else .69);ax[i].grid(axis='y',alpha=.18);ax[i].set_axisbelow(True)
 for j,v in enumerate(vals):ax[i].text(j,v+(1.2 if i==0 else .012),f'{v:.2f}' if i==0 else f'{v:.3f}',ha='center',fontsize=9)
for j,h in enumerate(heads):
 ax[2].scatter(rows[h]['worst35_CE'],rows[h]['maximum_CE'],s=85,color=colors[j])
 ax[2].annotate(labels[j],(rows[h]['worst35_CE'],rows[h]['maximum_CE']),xytext=(5,7 if j!=2 else -15),textcoords='offset points',fontsize=8)
ax[2].set(xlabel='Mean CE of worst 35 examples',ylabel='Maximum single-example CE',xlim=(4,12),ylim=(6,36))
ax[2].set_title('Tail tradeoff (lower / left is better)',fontsize=10);ax[2].grid(alpha=.18)
fig.suptitle('Actual HCSN checkpoint: accuracy, calibration and tail losses',fontsize=14,x=.05,ha='left')
fig.text(.05,.025,'3,498 previously exposed official test examples; frozen candidates, one replay. Tail summaries are descriptive. No confidence interval or profit claim.',fontsize=8,color='#46515b')
fig.tight_layout(rect=(.02,.09,.99,.93))
for ext in ('png','svg','pdf'):fig.savefig(ROOT/f'Hepta_WSP_Quality_Tradeoffs_20261230.{ext}',bbox_inches='tight')
plt.close(fig)
variants=['baseline','impute_z','impute_a','impute_b','memoryless','no_replenishment','collapse_opposition','constant_firstpass_drive']
names=['Baseline','Mean-impute z [weights]','Mean-impute a [weights]','Mean-impute b [weights]',
 'Reset each frame [source]','Remove replenishment [source]','Merge opposed drives [source]','Constant passage drive [source]']
accuracy=np.array([[100*groups[h+'/'+v]['quality']['correct']/3498 for h in heads] for v in variants]);delta=accuracy-accuracy[0]
fig,axs=plt.subplots(1,2,figsize=(13,6),gridspec_kw={'width_ratios':[1.3,1]})
img=axs[0].imshow(accuracy,cmap='viridis',vmin=0,vmax=100,aspect='auto')
axs[0].set_yticks(np.arange(8),names);axs[0].set_xticks(np.arange(4),labels,rotation=15,ha='right');axs[0].set_title('Observed accuracy (%)',fontsize=11)
for i in range(8):
 for j in range(4):axs[0].text(j,i,f'{accuracy[i,j]:.1f}',ha='center',va='center',color='black' if accuracy[i,j]>70 else 'white',fontsize=10)
fig.colorbar(img,ax=axs[0],shrink=.78,pad=.02)
img2=axs[1].imshow(delta,cmap='RdBu',norm=TwoSlopeNorm(vmin=-90,vcenter=0,vmax=4),aspect='auto')
axs[1].set_yticks(np.arange(8),['']*8);axs[1].set_xticks(np.arange(4),labels,rotation=15,ha='right')
axs[1].set_title('Change from each head (percentage points)',fontsize=10)
for i in range(8):
 for j in range(4):axs[1].text(j,i,'base' if i==0 else f'{delta[i,j]:+.1f}',ha='center',va='center',color='white' if delta[i,j]<-50 else 'black',fontsize=10)
fig.colorbar(img2,ax=axs[1],shrink=.78,pad=.02,ticks=[-80,-60,-40,-20,0,2,4])
fig.suptitle('Readout / state alignment: all predeclared ablations',fontsize=14,x=.03,ha='left')
fig.text(.03,.02,'32 groups; 60 full readouts + 12 partial reference products; 28 full restores. Diagnostic interventions, no refitting, selection or adoption.',fontsize=8,color='#46515b')
fig.tight_layout(rect=(0,.07,1,.93))
for ext in ('png','svg','pdf'):fig.savefig(ROOT/f'Hepta_WSP_State_Ablations_20261230.{ext}',bbox_inches='tight')
plt.close(fig)
assert pins=={k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in sources.items()}
manifest={'schema':'hepta.wsp.retained-result-figures.v2','source_result_sha256':pins,
 'visual_revision':'Align baseline and intervention rows between both heatmaps; inputs and scientific results unchanged','plot_source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'model_calls':0,
 'quality_rows':rows,'ablation_accuracy_percent':accuracy.tolist(),
 'figures':[{'file':p.name,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(ROOT.glob('Hepta_WSP_*'))]}
with (ROOT/'FIGURE_MANIFEST.json').open('x') as f:json.dump(manifest,f,indent=2,allow_nan=False);f.write('\n')
print(json.dumps({'figures':len(manifest['figures']),'model_calls':0,'input_hashes_unchanged':True}))
