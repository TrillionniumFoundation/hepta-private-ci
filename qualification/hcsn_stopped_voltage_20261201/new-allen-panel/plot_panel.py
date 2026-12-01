"""Two paired proper-score comparisons on genuinely unseen donors."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

root=Path(__file__).resolve().parent
r=json.loads((root/'results.json').read_bytes());p=r['twenty_ms_price_heads']['native_prices']['0.0']['donors'];h=r['twenty_ms_hazard']['donors'];age=r['ten_ms_conditional']['native_prices'];ids=sorted(p)
plots=[
    ('20 ms at stimulus onset','Native first passage − time-varying hazard','native_prices_0.0_minus_ph22_time',[p[d][1]-h[d]['time'] for d in ids]),
    ('10 ms remaining, midpoint voltage observed','Age-aware transport − fresh restart','native_prices_10ms_transport_minus_restart_time',[age['transport']['donors'][d][1]-age['restart']['donors'][d][1] for d in ids])
]
fig,axes=plt.subplots(1,2,figsize=(10,4.3))
for ax,(title,sub,key,raw) in zip(axes,plots):
    g=np.array(raw);v=r['paired_donor_contrasts'][key];mean=v['equal_donor_mean'];lo,hi=v['percentile95'];rng=np.random.default_rng(1775);jitter=rng.uniform(-.11,.11,len(g))
    ax.axvline(0,color='#61707c',lw=1.1,ls='--');ax.scatter(g,jitter,alpha=.68,s=37,facecolor='#62869a',edgecolor='white',linewidth=.6)
    ax.hlines(.24,lo,hi,color='#983d23',lw=2.8);ax.scatter([mean],[.24],marker='D',color='#983d23',s=43)
    ax.set_title(title,loc='left',fontweight='bold',fontsize=12,pad=24)
    ax.text(0,1.025,sub,transform=ax.transAxes,fontsize=10,color='#364656')
    ax.set_yticks([0,.24],['24 mice','Mean + 95% CI']);ax.set_ylim(-.20,.36);ax.set_xlabel('Paired time NLL difference (nats / window)')
    ax.spines[['top','right','left']].set_visible(False);ax.tick_params(axis='y',length=0);ax.grid(axis='x',alpha=.16)
fig.suptitle('Frozen models on 24 previously unused Allen mouse donors',x=.09,ha='left',weight='bold',fontsize=15,y=.99)
fig.text(.095,.035,'Each dot is one donor. Intervals resample complete donors. A negative difference favors the first named model.',fontsize=9,color='#374654')
fig.subplots_adjust(left=.12,right=.99,wspace=.43,bottom=.25,top=.73)
fig.savefig(root/'donor_time_scores.png',dpi=170,facecolor='white');plt.close(fig)
