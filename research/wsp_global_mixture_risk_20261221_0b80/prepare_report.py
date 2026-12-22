"""Present the one completed saved-PMF audit; no model or PMF recomputation."""
from pathlib import Path
from fractions import Fraction as F
import csv, hashlib, io, json, os

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'downloaded_output'

def read(name,expected):
    raw=(OUT/name).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==expected
    return json.loads(raw)

comparisons=read('COMPARISONS.json','55993309648191a2be2d8523701c15b51eefaa45202b6198ea4b411ee7dc6ea3')
bounds=read('POOLED_BOUNDS.json','9f5cc539aaed68eeb92f96f42dac43394af8babf438e67aa858488b09fadf835')
end=read('END.json','fba961ca4937ab577946997af0c451ed11ea3b4ccc6b3861d922c464b08fed95')
status=json.loads((ROOT/'H_SCIENCE_STATUS_RAW.json').read_bytes())['value']
status=status.get('structuredContent') or json.loads(status['content'][0]['text'])
assert status['job_id']=='1a29c6b1d1d-d253-8456' and status['state']=='succeeded' and status['exit_code']==0
assert status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed']
assert not status['timed_out'] and not status['cancelled']
assert len(comparisons['records'])==18 and len(bounds['records'])==24 and end['complete']
records=[]
for r in comparisons['records']:
    mean=[F(x) for x in r['mean_delta_interval']]
    risk=[F(x) for x in r['cvar95_delta_interval']]
    row={k:r[k] for k in ('selection','law','baseline','mean_status','risk_status')}
    row.update(mean_delta_display=float(sum(mean)/2),cvar95_delta_display=float(sum(risk)/2),
               exact_mean_interval=r['mean_delta_interval'],exact_risk_interval=r['cvar95_delta_interval'],
               joint_global_nonregression_proved=r['joint_nonregression_proved'])
    if mean[1]<0 and risk[1]<0:
        # J gain = -a + kappa*b, a,b strictly positive. Directed ratio bounds.
        crossing=[(-mean[1])/(-risk[0]),(-mean[0])/(-risk[1])]
        assert crossing[0]<=crossing[1]
        row.update(kappa_crossover_interval=list(map(str,crossing)),
                   kappa_crossover_display=float(sum(crossing)/2))
    records.append(row)
summary={'schema':'wsp.pooled-risk.presentation.v1','event':end['event'],'records':records,
         'maximum_mean_bound_width':str(max(F(r['reward_mean_width']) for r in bounds['records'])),
         'maximum_risk_bound_width':str(max(F(r['cvar95_width']) for r in bounds['records'])),
         'original_comparisons_used_without_reselection':True,'new_PMF_evaluations':0,'new_model_forwards':0,
         'new_DP_LP_RNG_training':0,'interpretation':'Fixed uniform exposed-world benchmark; not production NDU pricing.'}
(ROOT/'PRESENTATION_SUMMARY.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
columns=['selection','law','baseline','mean_delta_display','cvar95_delta_display','kappa_crossover_display',
         'mean_status','risk_status','joint_global_nonregression_proved']
stream=io.StringIO();writer=csv.DictWriter(stream,fieldnames=columns,extrasaction='ignore');writer.writeheader();writer.writerows(records)
(ROOT/'POOLED_COMPARISONS.csv').write_text(stream.getvalue())

table=['| 集合 | law | 基线 | 收益增量 | CVaR95增量 | 对C的κ临界值 |',
       '|---|---|---|---:|---:|---:|']
for r in records:
    table.append('| '+r['selection']+' | '+r['law']+' | '+r['baseline']+' | '+
                 f"{r['mean_delta_display']:+.9f} | {r['cvar95_delta_display']:+.9f} | "+
                 (f"{r['kappa_crossover_display']:.9f}" if 'kappa_crossover_display' in r else '—')+' |')
report='''# Hepta 固定控制候选：305 世界全局混合风险结果

## 结果及其用途

完成一次保存支付分布的全局审计。固定候选相对 E6/R3，在 all、IID、OOD 三种世界集合、learned/independent 两种 law 下，12/12 项比较均严格提高平均收益、严格降低混合分布的 CVaR95。相对原 C，六项比较全部降低风险，同时降低平均收益。因此全局 NDU 的风险权重会改变候选与 C 的排序。

all 包含全部305世界，IID和OOD各136；其余33为old1、train16、validation16。原group轴为development177、previous_validation64、新confirmation64。全部世界此前已经曝光；这里没有新的holdout、市场回测或实盘盈利。单位沿用原有限世界的canonical净支付，不是百分比。

'''+ '\n'.join(table)+'''

表中小数只用于展示。原始判定完全使用有理数上下界，绝不依赖显示小数取符号。24个分布的最大收益均值区间宽度约3.79×10^-36，最大CVaR区间宽度约1.63×10^-35；配对差值区间稍宽，完整端点保留在原结果中。

## NDU 权重如何改变选择

仅考虑已经定义的 Jκ=E[R]−κCVaR95，候选相对C的增量为−a+κb，其中a、b严格为正。因此临界值a/b有严格区间。all的learned/independent临界值分别约1.36494和1.40197；IID约5.53821和5.48983；OOD约0.607736和0.615075。

冻结网格κ={0,1/4,1,4}的原结果为：相对E6/R3始终为正；相对C，all在κ≤1为负、κ=4为正，IID四个取值全负，OOD在κ≤1/4为负、κ≥1为正。跨越临界点代表不同风险偏好的排序改变，不能把事后挑选κ写成普适提升。

上述原支付已包含原canonical路径费用，但新增终端控制、随机源、编辑规划器和模型修改的生产价格仍未注册。候选不能凭此被称为已经实现了实盘NDU增益。真实到达世界的权重也未确定；统一世界混合是这个基准的固定统计合同。

## 为什么这补上了此前的全局风险缺口

逐世界CVaR不升并不推出世界混合后的CVaR不升。以前直接构造跨世界精确共同分母触及数值规模限制；本次为真实保存分布构造定向整数上下包络，而不舍弃任何世界、原子或原始有理数。

固定Q=2^128。原子质量p/n向下取整为z/Q，损失分别向下与向上量化到Q格点；剩余质量U/Q分别放在全支持最小和最大损失。通过共同耦合有L_lower≤L_actual≤L_upper。均值与CVaR单调性给出真实分布的严格界。尾质量1/20以20倍整数质量单位精确截取边界原子，最终分母仅需Q²。

先完成16个合成分布×4种尺度的64项资格，再读取实际保存PMF。6个坏输入均被拒绝。独立参照直接枚举有限损失支持上的exact hinge最小值，未复用整数tail-fill。反例同时满足某世界CVaR降低、另一世界不变，但全局CVaR增加2/25；这个反例保留在输出中。

实际固定24个混合分布、48个上下包络、18项比较，不依赖新的模型前向、DP、LP、RNG、训练或逐世界动力学PMF计算。三组、两law、四模型均绑定相同有序世界身份。

## 原逐世界失败仍然有效

原候选own质量门通过239/305，independent通过235/305，两者同时通过232/305。原66个own失败和70个independent失败不会因为总体均值改善而消失。原任意终端保留系数族中66根的不可行结论也保持：该结论只约束固定C停止/符号及原风险上界，不能扩张为所有权重编辑均不可能。

因此后续177世界的权重投影仍针对真实局部损失、父canonical价值和合法动作映射修复；这份全局结果负责总体目标的可核验评价，不代替局部约束。Q64向下量化已经另项核验，但本次使用原精确候选保存PMF，不能把这里的CVaR当作运行了实际u64随机源的实测。

## 执行和交付证据

唯一事件wsp0b80-fixedc305-pooled-directed-risk-once-v1；ROG原H为1a29c6b1d1d-d253-8456，durable succeeded、exit0、stdout415B、stderr0、完整终末确认。CPU含最终fsync后0.31762727秒，墙钟0.342816553秒，峰值RSS28,464KiB，输出406,010B。

固定读取60个原BATCH/PAYLOAD/AUDIT文件；三组共305个case身份与完整输入索引核SHA。CPU soft/hard90/91秒、512MiB AS、单核、内置120秒alarm、实际GNU timeout150秒及H180秒保持。没有重放原未知作业或修改原候选。

源提交e3301e0f52b50f24058601ab889b60bbb5e493f4；完整协议/独审冻结d636347fce6be76881ec890a65a1e9b12fea583e。冻结协议e0a08492be667dbffa7b6260092524e8dd514c3696ad327f052927b5cad97eaf；END为fba961ca4937ab577946997af0c451ed11ea3b4ccc6b3861d922c464b08fed95。原逐根结果在f4fb16611de99990cf888a1923732bbe90df6a39；Q64交付4fa2de552a6de6ee3e9d28a79b15efca9e990cfb。

全部六个原始输出文件已完整恢复并按原长度/SHA核验；图表和CSV只读取这些原始结果，没有重算PMF或选择候选。
'''
(ROOT/'Hepta_Global_Mixture_Risk_20261221_0b80_ZH.md').write_text(report)

# Figure generation is presentation only; exact fractions remain the authority.
os.environ.setdefault('MPLCONFIGDIR','/tmp/wsp0b80-pooled-matplotlib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(1,2,figsize=(10.8,5.1),sharex=True,sharey=True)
colors={'e6':'#007F86','r3':'#3667C4','C':'#B55321'};markers={'all':'o','iid':'^','ood':'s'}
for ax,law in zip(axes,['learned','independent']):
    ax.axvspan(0,.087,color='#E8F4EE',zorder=0)
    ax.axhline(0,color='#5F6B73',lw=.8);ax.axvline(0,color='#5F6B73',lw=.8)
    ax.plot([-.12,0],[.12,0],color='#8C9095',lw=.8,ls='--')
    ax.plot([-.12,0],[.03,0],color='#A7AAB0',lw=.8,ls=':')
    ax.text(-.118,.124,'equal gain at kappa=1',fontsize=8,color='#61666C')
    ax.text(-.118,.033,'kappa=4',fontsize=8,color='#737880')
    for r in records:
        if r['law']!=law:continue
        x,y=r['mean_delta_display'],-r['cvar95_delta_display']
        ax.scatter(x,y,c=colors[r['baseline']],marker=markers[r['selection']],s=62,edgecolors='white',linewidth=.7,zorder=3)
        if r['baseline']=='C':ax.annotate(r['selection'].upper(),(x,y),xytext=(7,2),textcoords='offset points',fontsize=8,color=colors['C'])
    ax.set_title(law.capitalize()+' law',loc='left',fontweight='bold',pad=10)
    ax.set_xlim(-.122,.084);ax.set_ylim(-.007,.181);ax.grid(alpha=.14)
    ax.set_xlabel('Mean payoff gain (candidate minus baseline)')
axes[0].set_ylabel('CVaR95 reduction (baseline minus candidate)')
legend=[Line2D([0],[0],marker='o',color='none',markerfacecolor=colors[k],markeredgecolor='none',label='vs '+k) for k in ('e6','r3','C')]
legend += [Line2D([0],[0],marker=markers[k],color='#5A6570',ls='none',label=k.upper()) for k in ('all','iid','ood')]
fig.legend(handles=legend,loc='upper center',bbox_to_anchor=(.51,.925),ncol=6,frameon=False,fontsize=9)
fig.suptitle('Global risk and payoff of the fixed-C retention controller',x=.07,ha='left',fontweight='bold',fontsize=15)
fig.text(.07,.045,'Uniform mixtures of exposed finite worlds: ALL 305, IID 136, OOD 136. Exact directed bounds; no new model calls.',fontsize=8.5,color='#515C65')
fig.subplots_adjust(left=.08,right=.985,top=.80,bottom=.17,wspace=.12)
for suffix in ('svg','png'):fig.savefig(ROOT/('Hepta_Global_Mixture_Risk_20261221_0b80.'+suffix),dpi=170)
plt.close(fig)
print(json.dumps({'reports_written':True,'comparisons':18,'new_PMF_evaluations':0,'new_model_forwards':0}))
