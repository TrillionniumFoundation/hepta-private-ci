"""Plot retained conditional certificates only; performs no model evaluation."""
from fractions import Fraction
import json
from pathlib import Path
import struct
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def fraction(x):return Fraction(int(x['numerator']),int(x['denominator']))
def alpha(k):return struct.unpack('<d',struct.pack('<Q',k))[0]

def main():
    root,prior,output=map(Path,sys.argv[1:]);output.mkdir(exist_ok=True)
    r=json.loads((root/'COMPLETE_READBACK.json').read_bytes())
    p=json.loads((prior/'PAIRWISE_COMPOSED_READBACK.json').read_bytes())
    original=float(fraction(p['original_upper']));earlier=float(fraction(p['prior_upper']));joint=float(fraction(p['new_upper']));best=float(fraction(r['old_witness']))
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'svg.hashsalt':'hepta-wsp-four-ray-20261130'})
    fig,axes=plt.subplots(1,2,figsize=(13.5,5),gridspec_kw={'width_ratios':[1,1.65]},constrained_layout=True)
    ax=axes[0];names=['Independent\nscore boxes','Shared alpha\nwithin a score','Shared alpha\nacross rivals','All states\nfinite event sweep'];values=[original,earlier,joint,best]
    colors=['#a8b2c3','#5f87b5','#2c70a5','#137b67']
    ax.vlines(range(4),best,values,colors=colors,linewidth=18,alpha=.75)
    ax.scatter(range(4),values,c=colors,s=45,zorder=3)
    for i,v in enumerate(values):ax.text(i,v+.0015,f'{v:.6f}',ha='center',va='bottom',fontsize=9)
    ax.axhline(best,color='#b14a5b',linestyle='--',linewidth=1.5,label='Attained original witness')
    ax.set_xticks(range(4),names,fontsize=9);ax.set_xlim(-.5,3.5);ax.set_ylim(.21,.316);ax.set_ylabel('Mean NDU objective (32 original worlds)');ax.set_title('The bound gap closes exactly');ax.legend(frameon=False,fontsize=8,loc='upper right')
    ax=axes[1];labels=['RAW_DIRECT','RAW_GD128','ALIGNED_DIRECT','ALIGNED_GD128'];palette=['#137b67','#d08a32','#6963ad','#4389ad']
    for ray in range(4):
        rows=[]
        for q in p['intervals']:
            if q['ray']!=ray:continue
            if q['dominated']:rows.append((q['lo'],q['hi'],float(fraction(q['upper']))))
            else:
                cells=json.loads((root/'jobs'/f'ray_{ray}/owner/science/CELL_SUMMARIES.json').read_bytes())
                rows.extend((c['lo'],c['hi'],float(fraction(c['effective_upper']))) for c in cells)
        xs=[];ys=[]
        for lo,hi,v in sorted(rows):xs.extend([alpha(lo),alpha(hi)]);ys.extend([v,v])
        ax.plot(xs,ys,label=labels[ray],color=palette[ray],linewidth=1.35)
    ax.axhline(best,color='#b14a5b',linestyle='--',linewidth=1.3)
    ax.scatter([.125],[best],marker='*',s=135,color='#b14a5b',zorder=10,label='Existing direct edit, alpha=1/8')
    ax.set_xlabel('Binary64 interpolation parameter alpha');ax.set_ylabel('Conditional upper bound');ax.set_xlim(0,1);ax.set_title('Complete four-ray cover');ax.legend(frameon=False,fontsize=8,loc='lower left',ncol=2)
    fig.suptitle('Hepta Neuron: 2579 event cells + 16 retained parent bounds',fontsize=14,fontweight='bold')
    for ext in ('svg','png'):
        fig.savefig(output/f'four_ray_certificate.{ext}',dpi=170,metadata={'Date':None} if ext=='svg' else None)
    plt.close(fig)

if __name__=='__main__':main()
