#!/usr/bin/env python3
"""After-only regeneration from saved outputs; no target calls."""
import argparse,hashlib,json,os
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
p=argparse.ArgumentParser();p.add_argument('--audit',required=True);p.add_argument('--out',required=True);a=p.parse_args();b=Path(a.audit).read_bytes()
assert hashlib.sha256(b).hexdigest()=='2bb226368830086211f3ed822421a725b9f9fbb1f6943e32d4f7ba801f5f1dc5'
r=json.loads(b);assert r['audit_passed'] and not r['candidate_quality_passed'];out=Path(a.out);out.mkdir(exist_ok=False)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none'})
formats=['train','qa','arrow','word_answer'];colors=['#375A7F','#D87936'];x=np.arange(4);width=.34
fig,axes=plt.subplots(2,2,figsize=(11.6,7.7),layout='constrained')
for ax,title,group,key in [(axes[0,0],'Primary author alias/prefix score','primary_scores','correct'),(axes[0,1],'Strict normalized first line','strict_secondary_scores','strict_firstline_exact'),(axes[1,0],'Strict normalized whole generation','strict_secondary_scores','strict_fullgeneration_exact')]:
    for shift,c,color in [(-width/2,'baseline',colors[0]),(width/2,'candidate',colors[1])]:
        values=[r[group][c+'/'+f][key] for f in formats];bars=ax.bar(x+shift,values,width,color=color,label='Original' if c=='baseline' else 'Fresh GPT edit',zorder=3);ax.bar_label(bars,padding=3,fontsize=9)
    ax.set_title(title,loc='left',fontweight='bold',fontsize=11);ax.set_xticks(x,formats);ax.set_ylim(0,120);ax.set_yticks([0,28.5,57,85.5,114],['0','25%','50%','75%','100%']);ax.set_ylabel('Correct / 114');ax.grid(axis='y',color='#E5E9EE',zorder=0);ax.set_axisbelow(True)
axes[0,0].legend(loc='upper right',frameon=False,fontsize=9)
axes[0,0].annotate('4 → 2: fixed no-regression gate fails',xy=(2,6),xytext=(.55,32),color='#A33932',fontsize=9,arrowprops={'arrowstyle':'->','color':'#A33932','lw':1})
ax=axes[1,1];values=[r['saved_loss_aggregation'][c]['perplexity'] for c in ('baseline','candidate')];bars=ax.bar([0,1],values,width=.52,color=colors,zorder=3);ax.bar_label(bars,labels=[f'{v:.6f}' for v in values],padding=5,fontsize=10)
ax.set_xticks([0,1],['Original','Fresh GPT edit']);ax.set_ylim(0,21);ax.set_ylabel('Perplexity (lower is better)');ax.grid(axis='y',color='#E5E9EE',zorder=0);ax.set_axisbelow(True);ax.set_title('Same 24 frozen WikiText windows',loc='left',fontweight='bold',fontsize=11)
ax.text(.5,5,f'Candidate / original = {r["PPL_ratio"]:.6f}\nWithin fixed ≤ 1.02 limit',ha='center',va='center',fontsize=10)
fig.suptitle('One fresh GPT edit: strong format dependence; overall gate rejected',fontsize=14,fontweight='bold')
fig.supxlabel('Known layer 14 / unit 4234; 2,688 F32 words; previously exposed 114 examples. Original weights restored.\nSaved-artifact recomputation only; no new model calls. Strict metrics are secondary, not selection rules.',fontsize=9)
files=[]
for ext in ('png','svg'):
    dest=out/('B_Fresh_GPT_Validation.'+ext);fig.savefig(dest,dpi=180,metadata={'Description':'Frozen B saved results; no new model calls'} if ext=='png' else {'Date':None,'Description':'Frozen B saved results; no new model calls'});bb=dest.read_bytes();files.append({'name':dest.name,'bytes':len(bb),'sha256':hashlib.sha256(bb).hexdigest()})
plt.close(fig)
with (out/'FIGURE_MANIFEST.json').open('x') as f:json.dump({'after_only_regeneration':True,'original_ephemeral_files_lost':True,'new_model_calls':0,'files':files},f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
print(json.dumps(files))
