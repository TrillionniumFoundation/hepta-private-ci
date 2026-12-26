"""Publication figures drawn only from the completed, audited C82 evidence."""
from pathlib import Path
import csv
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path('/tmp/wsp601614_C82_control')
P=ROOT/'all_retained/wsp601614-matched-budget-adam32-20261220-v82'
O=ROOT/'figures'
O.mkdir(exist_ok=True)
R=json.loads((P/'RESULT.json').read_text())
T=list(csv.DictReader((ROOT/'independent_audit_v1/TRAINING_TRAJECTORY.csv').open()))
plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False,
                     'savefig.facecolor':'white','svg.fonttype':'none'})
fig,axs=plt.subplots(2,2,figsize=(13,9),constrained_layout=True)
names=['train','qa','arrow','word_answer']
labels=['Main format','Q / A','Arrow','Word / answer']
x=list(range(4));w=.34
base=[R['primary_scores']['baseline/'+k]['correct'] for k in names]
cand=[R['primary_scores']['candidate/'+k]['correct'] for k in names]
ax=axs[0,0]
a=ax.bar([i-w/2 for i in x],base,w,color='#9ca3af',label='Baseline')
b=ax.bar([i+w/2 for i in x],cand,w,color='#0c6b8a',label='Projected Adam32')
ax.bar_label(a,padding=3);ax.bar_label(b,padding=3)
ax.set(xticks=x,xticklabels=labels,ylim=(0,114),ylabel='Correct / 114',title='A  Fixed author scoring rule')
ax.legend(frameon=False,loc='upper right');ax.grid(axis='y',alpha=.18);ax.set_axisbelow(True)
ax=axs[0,1];w=.24
strict=[R['strict_secondary_scores']['candidate/'+k]['strict_firstline_exact'] for k in names]
full=[R['strict_secondary_scores']['candidate/'+k]['strict_fullgeneration_exact'] for k in names]
for offset,vals,color,label in [(-w,cand,'#0c6b8a','Author rule'),(0,strict,'#b85c26','Exact first line'),(w,full,'#7862a4','Exact full output')]:
 bars=ax.bar([i+offset for i in x],vals,w,color=color,label=label);ax.bar_label(bars,padding=2,fontsize=9)
ax.set(xticks=x,xticklabels=labels,ylim=(0,114),ylabel='Correct / 114',title='B  Output criteria change the assessment')
ax.legend(frameon=False,fontsize=9,loc='upper right');ax.grid(axis='y',alpha=.18);ax.set_axisbelow(True)
ax=axs[1,0]
steps=[int(t['step'])-1 for t in T]+[32]
losses=[float(t['loss_before_update']) for t in T]+[R['teacher_losses']['candidate']['loss']]
ax.plot(steps,losses,color='#0c6b8a',lw=2,marker='o',ms=3)
ax.set(xlabel='Completed updates',ylabel='Canonical-answer cross-entropy',
       title='C  Train16 loss, fixed endpoint',xlim=(0,32),yscale='log')
ax.grid(alpha=.18,which='both')
ax.annotate(f"{losses[-1]:.4f}",xy=(32,losses[-1]),xytext=(23,losses[-1]*1.7),arrowprops={'arrowstyle':'-','color':'#444'})
ax=axs[1,1]
ax.plot([0]+[int(t['step']) for t in T],[0]+[float(t['actual_l2']) for t in T],color='#0c6b8a',lw=2,marker='o',ms=3,label='Actual stored F32 update')
ax.axhline(2,color='#b85c26',ls='--',lw=1.5,label='Common L2 limit = 2')
ax.set(xlabel='Completed updates',ylabel='L2 distance from original weights',title='D  One parent-relative budget at every step',xlim=(0,32),ylim=(0,2.2))
ax.legend(frameon=False,fontsize=9,loc='lower right');ax.grid(alpha=.18)
fig.suptitle('Qwen2.5-0.5B: 2,688 fixed coordinates, 32 projected Adam updates',fontsize=15)
fig.supxlabel('114 previously exposed evaluation examples; one fixed endpoint; no blind-generalization claim',fontsize=10)
fig.savefig(O/'C82_Quality_Training_Budget.png',dpi=220)
fig.savefig(O/'C82_Quality_Training_Budget.svg')
plt.close(fig)
print(json.dumps({'outputs':[str(O/'C82_Quality_Training_Budget.png'),str(O/'C82_Quality_Training_Budget.svg')],'new_model_calls':0}))
