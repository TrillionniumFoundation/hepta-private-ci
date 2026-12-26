from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

R=Path('/tmp/wsp25_weightcode_scan_run_7b12')
O=Path(__file__).resolve().parent
j=json.loads((R/'RESULT.json').read_text())
names=['Parent','Full program','Embedding only','Head only']
keys=['full','embedding_only','head_only']
new=[0]+[100*j['variants'][k]['new']['em_child'] for k in keys]
old=[99.6]+[100*j['variants'][k]['old']['em_child'] for k in keys]
changed=[0]+[j['variants'][k]['changed_total'] for k in keys]
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False})
fig,(ax,bx)=plt.subplots(1,2,figsize=(12,4.8),gridspec_kw={'width_ratios':[1.8,1]})
x=np.arange(4);w=.36
a=ax.bar(x-w/2,new,w,label='New commands (n=2,568)',color='#276b9b')
b=ax.bar(x+w/2,old,w,label='Old commands (n=1,000)',color='#81b29a')
ax.bar_label(a,labels=[f'{v:.2f}%' for v in new],padding=4,fontsize=10)
ax.bar_label(b,labels=[f'{v:.1f}%' for v in old],padding=4,fontsize=9)
ax.set_ylim(0,114);ax.set_xticks(x,names);ax.set_ylabel('Sequence exact match (%)');ax.legend(loc='lower center',bbox_to_anchor=(.5,1.02),ncol=1,frameon=False)
c=bx.barh(names,changed,color=['#a0a0a0','#276b9b','#d6a75c','#8a6cad'])
bx.bar_label(c,padding=4);bx.invert_yaxis();bx.set_xlim(0,295);bx.set_xlabel('Changed F32 parameters');bx.grid(axis='x',alpha=.15);bx.set_axisbelow(True)
fig.suptitle('WeightCode: one frozen-program replay and two fixed ablations',fontsize=15,y=1.02)
fig.text(.02,-.02,'Complete model matches published SHA256. No gradient updates or LLM calls in this replay.\nSingle public checkpoint; these results do not measure Pocket4 quality or a training speedup.',fontsize=10,color='#555555')
fig.tight_layout()
fig.savefig(O/'WeightCode_SCAN_Ablation_20261225_7b12.png',dpi=180,bbox_inches='tight')
fig.savefig(O/'WeightCode_SCAN_Ablation_20261225_7b12.svg',bbox_inches='tight')
print('saved PNG and SVG from existing aggregate results; 0 model calls')
