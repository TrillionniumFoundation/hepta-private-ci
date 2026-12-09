from fractions import Fraction as F
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

here=Path(__file__).resolve().parent
data=json.loads((here/'RESULT.json').read_text())
fig,axes=plt.subplots(1,2,figsize=(9.4,3.9),sharey=True,constrained_layout=True)
styles=[('#126782','-',2.9),('#c84d31','--',1.8)]
for ax,key,title in zip(axes,('calibration','previous_confirmation'),('Development · 16 cases','Previously used confirmation · 32 cases')):
    panel=data[key]
    base=panel['base']
    for name,style in zip(('outer_only','joint'),styles):
        color,ls,width=style
        for row in panel[name]:
            w=row['winner']
            def gain(x):return float(F(base['M'])-F(w['M'])+x*(F(base['W'])-F(w['W'])))
            if row['type']=='open':
                lo=F(row['lo']);hi=min(F(25,10_000_000),F(row['hi'])) if row['hi'] else F(25,10_000_000)
                if hi>lo:ax.plot([float(lo)*1e6,float(hi)*1e6],[gain(lo),gain(hi)],color=color,ls=ls,lw=width)
            elif name=='joint':
                q=F(row['price'])
                if q<=F(25,10_000_000):ax.plot(float(q)*1e6,gain(q),marker='.',color=color,ms=2)
    br=float(F(panel['outer_only_break_even']))*1e6
    ax.axvline(1,color='#444',ls=':',lw=1)
    ax.plot(br,0,'o',color='#253c49',ms=4)
    ax.annotate(f'{br:.3f}×',(br,0),xytext=(-6,8),textcoords='offset points',ha='right',fontsize=9)
    ax.set(title=title,xlabel='Resource price / original price',xlim=(-.03,2.52),ylim=(-.002,.062))
    ax.grid(axis='y',alpha=.2)
    ax.spines[['top','right']].set_visible(False)
axes[0].set_ylabel('Best expected gain over direct no-edit')
axes[0].legend([Line2D([],[],color=c,ls=s,lw=w) for c,s,w in styles],['Frozen acceptance','Repriced acceptance'],loc='upper right',frameon=False,fontsize=9)
fig.savefig(here/'frontiers.png',dpi=160)
