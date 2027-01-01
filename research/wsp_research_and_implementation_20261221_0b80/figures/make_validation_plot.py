"""Render fixed result summaries only; no fitting, Actor, or DP."""
import json,hashlib
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
ROOT=Path(__file__).resolve().parent
D=json.loads((ROOT/'validation_plot_data.json').read_text())
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'savefig.facecolor':'white'})
fig,axs=plt.subplots(1,2,figsize=(13,5.7),gridspec_kw={'width_ratios':[1.15,1]})
colors={'independent':'#245c94','learned':'#d9822b'}
order=[('lp_linf','development177'),('bp_relu','development177'),('lp_linf','fresh64'),('bp_relu','fresh64')]
x=np.arange(4);w=.34
for j,law in enumerate(D['law_order']):
    y=[1000*D['validation'][law+'_'+a][b]['mean'] for a,b in order]
    bars=axs[0].bar(x+(j-.5)*w,y,w,color=colors[law],label=law.capitalize(),zorder=3)
    for b,v in zip(bars,y):axs[0].annotate(f'{v:+.3f}',(b.get_x()+b.get_width()/2,v),xytext=(0,5 if v>=0 else -6),textcoords='offset points',ha='center',va='bottom' if v>=0 else 'top',fontsize=8)
axs[0].axhline(0,lw=.8,color='#55616c');axs[0].axvline(1.5,lw=.8,ls='--',color='#aab2bc')
axs[0].set_xticks(x,['LP edit\n177 development','BP (both)\n177 development','LP edit\n64 validation','BP (both)\n64 validation'])
axs[0].set_ylim(-17.2,10.8);axs[0].set_ylabel('Mean root value change vs E6 (x 0.001)')
axs[0].set_title('A  Development gain did not transfer',loc='left',fontweight='bold')
axs[0].legend(frameon=False,loc='upper left',ncol=2,fontsize=9)
axs[0].text(2,-16.5,'2 regressed roots / law',ha='center',fontsize=8,color='#9e3940')
for law in D['law_order']:
    pts=[D['semantic'][law+'_'+a] for a in ('A_submit_label','B_terminal_Q')]
    xx=[p['mean']*1000 for p in pts];yy=[p['negative_roots'] for p in pts]
    axs[1].plot(xx,yy,color=colors[law],alpha=.4,lw=1.5,zorder=2)
    for k,(p,marker) in enumerate(zip(pts,['o','^'])):
        axs[1].scatter(xx[k],yy[k],s=95,marker=marker,color=colors[law],zorder=3)
        off={('learned',0):(7,8),('independent',0):(7,-25),('learned',1):(7,8),('independent',1):(-57,10)}[(law,k)]
        axs[1].annotate(('A' if k==0 else 'B')+f" / {p['positive_roots']} improved",(xx[k],yy[k]),xytext=off,textcoords='offset points',fontsize=9,color=colors[law])
axs[1].set_xlim(13.3,24.6);axs[1].set_ylim(-2,22)
axs[1].set_yticks([0,4,8,12,16,20]);axs[1].set_ylabel('Regressed roots / 177 development worlds')
axs[1].set_xlabel('Mean root value change vs E6 (x 0.001)')
axs[1].set_title('B  Positive means still hide regressions',loc='left',fontweight='bold')
for ax in axs:
    ax.grid(axis='y',color='#e0e5eb',lw=.65,zorder=0);ax.set_axisbelow(True);ax.tick_params(axis='x',length=0,pad=8)
fig.suptitle('Hepta weight/program edits: validation and semantic ablation',fontsize=15,fontweight='bold',y=.98)
fig.text(.065,.092,'A: relabel an existing submission. B: replace terminal Q and reselect the action. Both laws use the same fixed candidates.',fontsize=9,color='#455466')
fig.text(.065,.055,'Raw model-based task value; inference cost and production NDU are not priced. The two BP arms have identical policies here.',fontsize=9,color='#455466')
fig.text(.065,.018,'A same-environment replay of all 241 worlds reproduced every comparable historical word, action and exact value.',fontsize=9,color='#455466')
fig.subplots_adjust(left=.075,right=.98,bottom=.24,top=.84,wspace=.29)
stem='Hepta_WSP_Validation_and_Semantic_Ablation_20261221_0b80'
for ext in ('png','svg'):fig.savefig(ROOT/(stem+'.'+ext),dpi=220)
plt.close(fig)
record={'data_sha256':hashlib.sha256((ROOT/'validation_plot_data.json').read_bytes()).hexdigest(),'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'new_model_work':False}
(ROOT/'PLOT_RECEIPT.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({'stem':str(ROOT/stem),'record':record}))
