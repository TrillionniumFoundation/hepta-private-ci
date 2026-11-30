"""Show one fixed trace and the donor-paired voltage errors, including failures to predict spike times."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from model import ROOT,Native,filter_design,read_data

plt.rcParams.update({'font.family':'Noto Sans CJK JP','axes.unicode_minus':False,'axes.spines.top':False,'axes.spines.right':False,'font.size':10})
results=json.loads((ROOT/'external-evaluation.json').read_text());seal=json.loads((ROOT/'seal.json').read_text());d=read_data('external');p=seal['physical']['full']['params'];_,_,y,u=Native().compute(d,'full',p)
h=seal['controls']['history'];ctrl=filter_design(d,h['tau'])@np.array(h['coeff'])
# Earliest bound external participant and its first catalogued noise sweep, using a fixed epoch.
s=next(i for i,r in enumerate(d.sweeps) if r[3].startswith('Noise'));a,b=d.edges[s:s+2];segment=np.arange(200,min(500,b-a));t=segment*.005;sl=segment+a;base=d.baseline[s]
f=plt.figure(figsize=(12.6,5.5));gs=f.add_gridspec(2,2,width_ratios=(1.6,1),height_ratios=(2,1),hspace=.27,wspace=.31,left=.08,right=.96,top=.79,bottom=.14)
ax=f.add_subplot(gs[0,0]);ax.plot(t,d.response[sl]+base,color='#323e45',lw=1.15,label='实测');ax.plot(t,y[sl]+base,color='#087e72',lw=1.6,label='双价');ax.plot(t,ctrl[sl]+base,color='#b16a27',lw=1.2,label='七时标电流滤波');ax.set_ylabel('膜电位（mV）');ax.legend(ncol=3,loc='upper left',frameon=False,fontsize=9);ax.tick_params(labelbottom=False);ax.set_title('预定首位供者的首段噪声记录',loc='left',fontweight='bold')
ix=f.add_subplot(gs[1,0],sharex=ax);ix.plot(t,d.current[sl]*100,color='#586676',lw=1);ix.set_ylabel('电流（pA）');ix.set_xlabel('记录时间（秒）');ix.spines['top'].set_visible(False)
bx=f.add_subplot(gs[:,1]);models=results['models'];vs=lambda arm:np.array([v['subthreshold']['rmse'] for v in models[arm]['individual'].values()]);full=vs('full');groups=[('history','七时标滤波'),('generic','普通非线性'),('off_put','关闭看跌')];rng=np.random.default_rng(1)
for j,(arm,label) in enumerate(groups):
    diff=vs(arm)-full;bx.scatter(j+rng.uniform(-.09,.09,len(diff)),diff,s=22,alpha=.72,color='#087e72',edgecolors='none');avg=diff.mean();bx.plot([j-.22,j+.22],[avg,avg],color='#263237',lw=2.5)
bx.axhline(0,color='#657379',ls='--',lw=.9);bx.set_xlim(-.5,2.5);bx.set_xticks(range(3),[q[1] for q in groups]);bx.set_ylabel('参照减双价的阈下 RMSE（mV）');bx.set_title('每一点是一位留出供者',loc='left',fontweight='bold');bx.grid(axis='y',color='#dae1e3',lw=.5);bx.set_axisbelow(True)
f.text(.035,.963,'只给电流，预测整条膜电位',fontsize=19,weight='bold',va='top');f.text(.037,.877,'15 位供者 · 144 段记录 · 417,395 个阈下时间箱　｜　双价真实越壁 453 次，±10 ms 内匹配 8 次',color='#4e5e64',fontsize=10.5)
f.savefig(ROOT/'voltage.png',dpi=150);plt.close(f)
