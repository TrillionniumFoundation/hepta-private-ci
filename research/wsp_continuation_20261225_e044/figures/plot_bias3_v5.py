"""Plot all prespecified v5 gamma contrasts; selection remains frozen."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'bias3_v5/results/STATISTICS.json'
data=json.loads(SOURCE.read_text())['laws']['independent']['contrasts']
gamma=['1/1024','1/256','1/64','1/16','1/4']
panels=[('J','Change in J','Higher is better'),('mean','Change in mean return','Higher is better'),
        ('calls','Change in inclusive calls','Lower is better'),('pooled_CVaR95','Change in pooled CVaR95 loss','Lower is better')]
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.titlesize':12,
                     'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,
                     'svg.fonttype':'none','savefig.facecolor':'white'})
fig,axes=plt.subplots(2,2,figsize=(12,7.2))
for ax,(metric,title,direction) in zip(axes.flat,panels):
    ax.axvline(0,color='#7c8798',linewidth=1,linestyle='--',zorder=1)
    for i,g in enumerate(gamma):
        row=data[f'bias_g{i} minus e6'][metric];lo,hi=row['pointwise_percentile95'];point=row['point']
        selected=i==2;color='#7041ad' if selected else '#657b91'
        if selected:ax.axhspan(i-.35,i+.35,color='#f0e9f8',zorder=0)
        ax.hlines(i,lo,hi,color=color,linewidth=2 if selected else 1.6,zorder=2)
        ax.scatter([point],[i],color=color,s=50 if selected else 28,marker='D' if selected else 'o',zorder=3)
    ax.set_yticks(range(5),[f'gamma {g}'+('  [selected]' if i==2 else '') for i,g in enumerate(gamma)])
    ax.invert_yaxis();ax.tick_params(axis='y',length=0,pad=6)
    ax.xaxis.set_major_locator(MaxNLocator(5));ax.grid(axis='x',color='#e4e9ef',linewidth=.7)
    ax.set_title(title,loc='left',fontweight='bold',pad=10);ax.set_xlabel(direction)
fig.suptitle('Two selection rules: the same five weight programs',x=.075,y=.98,ha='left',fontweight='bold',fontsize=18)
fig.text(.075,.923,'Independent model law  |  64 new test worlds  |  Both rules selected 1/64 and rejected it after test',ha='left',fontsize=11,color='#445366')
fig.text(.075,.025,'Points and paired 95% pointwise intervals. Five gamma comparisons were declared in advance; both rules selected only 1/64 before test.\nThe other programs remain exploratory. Complete payoff distributions were re-pooled for each CVaR bootstrap replicate.',ha='left',fontsize=9,color='#526174')
fig.subplots_adjust(left=.20,right=.98,top=.855,bottom=.13,wspace=.62,hspace=.55)
target=ROOT/'figures/Hepta_WSP_Bias3_V5_Comparison_20261225'
fig.savefig(target.with_suffix('.png'),dpi=190)
fig.savefig(target.with_suffix('.svg'))
plt.close(fig)
print(target.with_suffix('.png'))
