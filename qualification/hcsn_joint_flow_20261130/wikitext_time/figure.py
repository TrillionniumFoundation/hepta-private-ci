from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt,font_manager as fm
import numpy as np
root=Path(__file__).parent
font=fm.FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc');fm.fontManager.addfont(font.get_file())
plt.rcParams.update({'font.family':font.get_name(),'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
data=json.loads((root/'timing.json').read_text())['per_seed']
arms={'full':('完整 HCSN','#914212','o'), 'off':('去看跌 HCSN','#d17839','v'), 'hybrid':('先直接写入，再 BP','#8c5797','D'),
      'transformer':('Transformer','#0e6c69','s'), 'lif_residual':('LIF＋连续残差','#4172b0','^'), 'lif':('硬脉冲 LIF','#707781','x')}
fig,ax=plt.subplots(1,2,figsize=(11.1,4.65),gridspec_kw={'width_ratios':[1.3,1]})
fig.subplots_adjust(left=.070,right=.985,top=.72,bottom=.17,wspace=.25)
for key,(label,color,marker) in arms.items():
    records=data[key];times=np.array([[p['seconds'] for p in s['points']] for s in records]);ys=np.array([[p['validation'] for p in s['points']] for s in records]);x=times.mean(0);y=ys.mean(0)
    ax[0].plot(x,y,color=color,marker=marker,markersize=4,lw=1.5,label=label,ls='--' if key=='off' else '-')
    for s in records:ax[1].scatter(s['points'][-1]['seconds'],s['final_corpus']['bpb'],c=color,marker=marker,s=24,alpha=.83)
for a,title in zip(ax,['六个登记检查点的验证损失','最终权重在完整测试集上的结果']):
    a.set_title(title,loc='left',fontweight='bold',fontsize=12,pad=10);a.set_axisbelow(True);a.grid(True,alpha=.17,lw=.7)
    a.set_xlabel('模型拟合秒数');a.set_ylabel('比特／字节（越低越好）')
ax[0].set_xscale('log');ax[0].set_xlim(.07,1050);ax[0].set_xticks([.1,1,10,100,1000],labels=['0.1','1','10','100','1,000'])
ax[1].set_xlim(315,930);ax[1].set_xticks([400,500,600,700,800,900])
fig.text(.07,.975,'同一张 T4 上的 WikiText-2 字节预测',fontsize=17,fontweight='bold',va='top')
fig.legend(*ax[0].get_legend_handles_labels(),loc='upper left',bbox_to_anchor=(.059,.902),ncol=3,frameon=False,fontsize=9,columnspacing=1.85)
fig.text(.07,.035,'每个模型约 990 万参数，三个种子。左图取均值；右图每个点对应一个种子。平台启动与评估时间另计。',fontsize=9,color='#535b60')
fig.savefig(root/'wikitext_time.png',dpi=140,facecolor='white')
