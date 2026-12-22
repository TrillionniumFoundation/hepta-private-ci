import json,hashlib
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
r=Path(__file__).resolve().parent
d=json.loads((r/'Six_Arm_Development_Confirmation_Data.json').read_text())
labels=['Point A','Robust A','Terminal B','Joint Q']
arms=['point_A','robust_A','terminal_B','joint_C']
datasets=['Fixed 241 (development)','New 64 (confirmation)']
colors={'learned':'#244F78','independent':'#C46A36'}
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.titlesize':14,'axes.labelsize':11,'axes.spines.top':False,'axes.spines.right':False,'figure.facecolor':'#FCFCFA','axes.facecolor':'#FCFCFA','savefig.facecolor':'#FCFCFA','svg.fonttype':'none'})
fig,ax=plt.subplots(3,2,figsize=(13.4,10.2),sharex='col')
x=np.arange(4);width=.34
for col,ds in enumerate(datasets):
 for law,shift in [('learned',-.17),('independent',.17)]:
  rr=[next(v for v in d['rows'] if v['dataset']==ds and v['law']==law and v['arm']==a) for a in arms]
  series=[[v['mean_gain'] for v in rr],[100*v['negative_roots']/v['worlds'] for v in rr],[100*v['cvar_worse']/v['worlds'] for v in rr]]
  for row,ys in enumerate(series):
   bars=ax[row,col].bar(x+shift,ys,width,color=colors[law],label=law.capitalize()+' law',zorder=3)
   text=[f'{v:.3f}' for v in ys] if row==0 else [f"{v['negative_roots'] if row==1 else v['cvar_worse']}/{v['worlds']}" for v in rr]
   for bar,st in zip(bars,text):ax[row,col].annotate(st,(bar.get_x()+bar.get_width()/2,bar.get_height()),xytext=(0,4 if law=='learned' else 13),textcoords='offset points',ha='center',va='bottom',fontsize=8.2,color=colors[law],fontweight='bold')
 for row in range(3):
  ax[row,col].grid(axis='y',color='#D8DEE3',linewidth=.6,zorder=0)
  ax[row,col].set_axisbelow(True)
  ax[row,col].set_xticks(x,labels)
  ax[row,col].tick_params(axis='x',length=0)
  ax[row,col].set_xlim(-.6,3.6)
 ax[0,col].set_title(ds,pad=15,fontweight='bold')
 ax[0,col].set_ylim(0,.151)
 ax[1,col].set_ylim(0,20)
 ax[2,col].set_ylim(0,40)
 ax[0,col].set_yticks([0,.05,.1,.15])
 ax[1,col].set_yticks([0,5,10,15,20])
 ax[2,col].set_yticks([0,10,20,30,40])
ax[0,0].set_ylabel('Mean root gain over E6')
ax[1,0].set_ylabel('Roots below E6 (%)')
ax[2,0].set_ylabel('CVaR95 loss worse than E6 (%)')
handles,labs=ax[0,0].get_legend_handles_labels()
fig.legend(handles,labs,loc='upper center',bbox_to_anchor=(.5,.936),ncol=2,frameon=False,fontsize=11)
fig.suptitle('Continuation planning improves the mean; risk and transfer still constrain adoption',fontsize=17,fontweight='bold',x=.5,y=.985)
fig.text(.5,.025,'Exact finite-graph task values; added computation is unpriced. Bar labels show means or affected roots / worlds.\nThe 64 confirmation worlds were sampled once after protocol freeze; all four candidates failed the full frozen gate.',ha='center',va='bottom',fontsize=10,color='#485563')
fig.subplots_adjust(left=.09,right=.98,bottom=.12,top=.86,hspace=.32,wspace=.18)
for ext in ['png','svg']:fig.savefig(r/f'Hepta_Six_Arm_Development_Confirmation_20261221_0b80.{ext}',dpi=190,bbox_inches='tight')
print(json.dumps({p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in r.glob('Hepta_Six_Arm_Development_Confirmation_20261221_0b80.*')},sort_keys=True))
