"""Descriptive plots of the complete frozen second-confirmation family."""
from pathlib import Path
import hashlib
import json
import os
os.environ['MPLCONFIGDIR']='/tmp/hepta-a467-transport-plotcache'
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

HERE=Path(__file__).resolve().parent


def run():
    root=HERE/'fresh_evaluation';agg=json.loads((root/'AGGREGATES.json').read_text())['all']['arms']
    risk=json.loads((root/'pooled_risk/RESULT.json').read_text())['laws']
    teachers=[('adam_lr1e3_step1000','A1'),('adam_lr1e3_step5000','A2'),
        ('adam_lr3e4_step1000','B1'),('adam_lr3e4_step5000','B2')]
    arms=['utility_minimum_norm_read49','cost_minimum_norm_read49','r3']
    labels=['READ49 utility','READ49 utility + calls','Historical R3']
    colors=['#24776a','#24776a','#777777']
    palette=['#2b6cb0','#c05621','#805ad5','#27828e']
    for (teacher,short),color in zip(teachers,palette):
        arms.extend([teacher,'transport_'+teacher+'_ridge1e3','transport_'+teacher+'_ridge1e6'])
        labels.extend(['BP '+short,'Transport '+short+r' $\lambda=10^{-3}$','Transport '+short+r' $\lambda=10^{-6}$'])
        colors.extend([color]*3)
    y=np.arange(len(arms));fig,axes=plt.subplots(1,4,figsize=(13,8),sharey=True)
    for i,arm in enumerate(arms):
        indep=agg[arm]['independent'];learn=agg[arm]['learned'];color=colors[i]
        u=indep['mean_utility_gain']['display'];v=learn['mean_utility_gain']['display']
        axes[0].plot([u,v],[i,i],color=color,linewidth=.8)
        axes[0].scatter([u],[i],c=[color],s=28)
        axes[0].scatter([v],[i],facecolors='white',edgecolors=color,s=28)
        values=[indep['mean_inclusive_call_delta']['display'],indep['mean_per_world_CVaR95_delta']['display'],
            risk['independent'][arm]['pooled_CVaR95_loss_delta']['display']]
        for ax,value in zip(axes[1:],values):ax.scatter([value],[i],c=[color],s=28)
    titles=['Task utility gain\nfilled: independent; open: learned','Inclusive call change\nindependent law',
        'Mean per-world CVaR95 change\nindependent law','Pooled CVaR95 change\nindependent law']
    for ax,title in zip(axes,titles):
        ax.axvline(0,color='black',linewidth=.8);ax.grid(axis='x',alpha=.22);ax.set_title(title,fontsize=10)
        ax.spines[['top','right']].set_visible(False);ax.tick_params(labelsize=9)
    axes[0].set_yticks(y,labels,fontsize=9);axes[0].invert_yaxis()
    fig.suptitle('Second prospective batch: 64 worlds, 16 frozen models, changes versus E6',fontsize=14)
    fig.text(.02,.02,'A1/A2: Adam lr=1e-3 at 1000/5000 steps. B1/B2: lr=3e-4 at 1000/5000 steps.\n'
        'Descriptive results; all 44 simultaneous one-sided gain bounds allow zero. No model selected for adoption.',fontsize=9)
    fig.tight_layout(rect=(0,.06,1,.95));folder=HERE/'report_figures';folder.mkdir(exist_ok=True)
    for extension in ('png','svg'):fig.savefig(folder/('second64_complete_family.'+extension),dpi=180,bbox_inches='tight')
    plt.close(fig)
    receipt={p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in folder.iterdir() if p.suffix in ('.png','.svg')}
    (folder/'MANIFEST.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
    print(json.dumps(receipt),flush=True)


if __name__=='__main__':run()
