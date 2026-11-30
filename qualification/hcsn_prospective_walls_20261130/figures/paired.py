"""Plot prespecified held comparisons with matched individuals or matched images."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.font_manager import FontProperties,findfont
ROOT=Path(__file__).resolve().parent.parent
plt.rcParams.update({'font.family':'Noto Sans CJK JP','font.size':10,'axes.unicode_minus':False,'axes.spines.right':False,'axes.spines.top':False,'svg.fonttype':'none'})
ph=json.loads((ROOT/'allen_endpoint/new_sweeps.json').read_text())['physical_minus_control']
co=json.loads((ROOT/'coco_pairs/wallonly/results.json').read_text())['paired']['third']
fig,(a,b)=plt.subplots(1,2,figsize=(12.6,4.55))
fig.subplots_adjust(left=.112,right=.985,bottom=.185,top=.727,wspace=.51)
fig.text(.025,.96,'在新记录上对照双价 HCSN',fontsize=20,weight='bold',va='top')
fig.text(.026,.872,'两个横轴均以正值表示完整 HCSN 占优。每个面板使用各自的配对统计单位。',color='#45565b',fontsize=10.5)
left=[('no_put_force','关闭看跌反馈'),('tanh','同尺寸 tanh'),('glm','13 系数 GLM'),('history','21 系数历史 GLM')]
for i,(key,label) in enumerate(left):
    yy=len(left)-1-i;dv=-np.array(ph[key]['nll']['difference'])
    yj=np.linspace(-.13,.13,len(dv))[np.random.default_rng(17+i).permutation(len(dv))]
    a.scatter(dv,yy+yj,s=23,c='#579c93',alpha=.69,edgecolor='white',linewidth=.4,zorder=3)
    a.scatter([dv.mean()],[yy],s=56,c='#18333b',marker='D',edgecolor='white',linewidth=.72,zorder=4)
a.set_yticks(range(len(left)),[v for _,v in left][::-1]);a.set_ylim(-.55,3.55);a.set_xlim(-.134,.307)
a.set_xlabel('对照 NLL − HCSN NLL（nats / 200 ms 窗）');a.set_title('人体首次放电预测',loc='left',weight='bold',fontsize=13,pad=22)
a.text(0,1.035,'15 位供者 · 110 段新刺激 · 圆点为供者，菱形为均值',transform=a.transAxes,fontsize=8.7,color='#526369')
right=[('no_put','关闭看跌反馈'),('constant','固定双价'),('legacy-lif','硬脉冲 LIF'),('legacy-transformer','Transformer'),('cca','直接 CCA')]
for i,(key,label) in enumerate(right):
    y=len(right)-1-i;m=100*co[key]['mean'][1];lo,hi=np.array(co[key]['interval'][1])*100
    b.errorbar(m,y,xerr=[[m-lo],[hi-m]],fmt='D',markersize=5.5,linewidth=1.9,capsize=3.2,color='#984b32' if key=='cca' else '#27786f',zorder=4)
b.set_yticks(range(len(right)),[v for _,v in right][::-1]);b.set_ylim(-.6,4.6);b.set_xlim(-3.78,1.62)
b.set_xlabel('HCSN R@5 − 对照 R@5（百分点）');b.set_title('双层纯边界图文检索',loc='left',weight='bold',fontsize=13,pad=22)
b.text(0,1.035,'512 张新图片 · 3 个种子 · 线段为按图配对的 95% 区间',transform=b.transAxes,fontsize=8.7,color='#526369')
for ax in (a,b):
    ax.axvline(0,color='#263b43',lw=.95,zorder=1)
    ax.grid(axis='x',color='#d5dde0',linewidth=.65);ax.set_axisbelow(True);ax.spines['left'].set_visible(False)
    ax.spines['bottom'].set_color('#acb8bb');ax.tick_params(axis='y',length=0,pad=5);ax.tick_params(axis='x',colors='#405158',labelsize=9)
fig.text(.026,.045,'数据源：Allen Cell Types Database 与 COCO 2017。左图按供者等权；右图为双向、图像等权的同实例检索。',fontsize=9,color='#526369')
fig.savefig(ROOT/'figures/paired.png',dpi=180,facecolor='white');plt.close(fig)
