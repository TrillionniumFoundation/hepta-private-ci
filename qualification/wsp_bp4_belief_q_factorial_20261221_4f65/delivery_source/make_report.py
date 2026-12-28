"""Render completed data; no model or DP execution."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,os,time
WS=Path('/workspace/scratch/4f65de059a71')
PREP=WS/'owner_inputs/bp4_belief_q_factorial_preparation';RUN=PREP/'execution_v1'
REV=WS/'pocket4_audit/bp4_factorial_protocol_review/postexecution_v1'
OUT=Path('/tmp/hepta-wsp4f65-bp4-factorial-delivery-20261221')
STEM='Hepta_BP4_Belief_Q_Factorial_20261221_4f65'
LAWS=['independent','learned'];MODES=['B1_C0','B0_C1','B1_C1']
LABELS={'B1_C0':'仅终端校准','B0_C1':'仅继续值校准','B1_C1':'联合校准'}
def pin(p):
 b=p.read_bytes();return dict(path=str(p),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def save(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def figure(s,cases):
 os.environ['MPLCONFIGDIR']=str(OUT/'plot_cache')
 import matplotlib
 matplotlib.use('Agg');import matplotlib.pyplot as plt
 plt.rcParams.update({'font.family':'DejaVu Sans','svg.fonttype':'none','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
 fig,ax=plt.subplots(2,2,figsize=(13.6,9.2));colors=['#2457A6','#087E78'];width=.34
 for li,law in enumerate(LAWS):
  rows=[s['comparisons_by_evaluation_law'][law][law+'__'+m] for m in MODES];xx=[i+(li-.5)*width for i in range(3)]
  bars=ax[0,0].bar(xx,[r['root_delta_mean_float_for_display'] for r in rows],width,color=colors[li],label=law)
  ax[0,0].bar_label(bars,fmt='%.4f',padding=3,fontsize=8)
  bars=ax[0,1].bar(xx,[r['root_sign_counts']['negative'] for r in rows],width,color=colors[li])
  ax[0,1].bar_label(bars,fmt='%d',padding=3)
 for a in ax[0]:a.set_xticks([0,1,2],['Terminal only','Continuation only','Joint']);a.grid(axis='y',alpha=.15);a.set_axisbelow(True)
 ax[0,0].set(title='A  Same-law mean root value change',ylabel='Fixed-task value units',ylim=(0,.078));ax[0,0].legend(frameon=False)
 ax[0,1].set(title='B  Same-law regressing roots',ylabel='Negative roots / 177',ylim=(0,24))
 matrix=[[s['comparisons_by_evaluation_law'][ev][cal+'__B1_C1']['all_state_sign_counts']['negative'] for ev in LAWS] for cal in LAWS]
 im=ax[1,0].imshow(matrix,cmap='Reds',vmin=0,vmax=max(max(x) for x in matrix),aspect='auto')
 for i,cal in enumerate(LAWS):
  for j,ev in enumerate(LAWS):
   r=s['comparisons_by_evaluation_law'][ev][cal+'__B1_C1'];n=matrix[i][j]
   ax[1,0].text(j,i,f'{n:,} negative states\n{r["root_sign_counts"]["negative"]} negative roots',ha='center',va='center',color='white' if n>800 else '#222222',fontsize=11)
 ax[1,0].set_xticks([0,1],LAWS);ax[1,0].set_yticks([0,1],LAWS)
 ax[1,0].set(title='C  Joint calibration across laws',xlabel='Evaluation law',ylabel='Calibration law')
 fig.colorbar(im,ax=ax[1,0],label='Negative states / 76,984',fraction=.045,pad=.04)
 for li,law in enumerate(LAWS):
  v=sorted(float(F(c['interactions'][law][law]['root_delta'])) for c in cases)
  ax[1,1].plot(range(1,178),v,color=colors[li],lw=1.8,label=f'{law}: {sum(x<0 for x in v)} negative worlds')
 ax[1,1].axhline(0,color='#555555',lw=.8);ax[1,1].grid(alpha=.15)
 ax[1,1].set(title='D  Per-world factorial interaction',xlabel='Sorted world rank (per law)',ylabel='V11 - V10 - V01 + V00',xlim=(1,177));ax[1,1].legend(frameon=False,fontsize=8)
 fig.suptitle('Joint Belief and continuation calibration on fixed177',fontsize=17,fontweight='bold',y=.99)
 fig.text(.5,.945,'Saved BP4 policy | 177 previously exposed worlds | two fixed laws | privileged score interventions',ha='center',fontsize=10,color='#555555')
 fig.tight_layout(rect=[0,.045,1,.925]);fig.text(.5,.012,'Same-law joint policy improvement; cross-law regressions retained. No new neural checkpoint.',ha='center',fontsize=9,color='#444444')
 fig.savefig(OUT/(STEM+'.svg'));fig.savefig(OUT/(STEM+'.png'),dpi=160);plt.close(fig)
def markdown(summary):
 s=summary['all_exposed_177']
 text='''# BP4 Belief × Continuation Q：完整因子消融

## 已完成的结果

在同一177世界、76,984状态和两条固定评价律上，只校准终端Belief或只校准Continuation Q都提高了平均根价值，但仍保留负根和负状态。联合校准在各自校准律下实现全部状态非下降，跨律使用则仍可能退化。下一步应把两类评分放在共同价值尺度上，并保留双律完整评价。

本轮为每个状态替换参考评分，是带额外信息的oracle诊断，没有生成新的神经权重或checkpoint。均值使用固定任务的价值单位。旧B49直接编辑与Adam末点的质量拒绝继续保留；全部世界均已曝光，Fresh6未读。科学执行自然结束，完整独立后验复核通过。

## 固定实验

Vℓ⁰为原BP4策略在律ℓ下的保存值。终止动作的参考Q取原奖励，继续动作为ΣP(Vℓ⁰(child)−fee)。概率行归一化、原费用、mask和图不变。参考是基线后继价值，不是最优后继价值。

| 因子 | 终端动作4、5 | 继续动作1、2、3 |
| --- | --- | --- |
| B0C0 | 原BP4 | 原BP4 |
| B1C0 | 该律原终端奖励 | 原BP4 |
| B0C1 | 原BP4 | 该律Qℓ⁰ |
| B1C1 | 该律原终端奖励 | 该律Qℓ⁰ |

STOP保持0。选择规则为合法分数的第一个最大值。两条校准律各产生三个动作表，六策略均在两条律交叉评价，基线直接复用保存值。

## 全177世界

下表均相对BP4，根负/零/正合计177，状态合计76,984。显示均值来自精确Fraction摘要，完整原值与失败位置保留。

| 校准律 | 评价律 | 配置 | 平均根变化 | 根负/零/正 | 状态负/零/正 |
| --- | --- | --- | ---: | ---: | ---: |
'''
 for cal in LAWS:
  for ev in LAWS:
   for mode in MODES:
    r=s['comparisons_by_evaluation_law'][ev][cal+'__'+mode];a=r['root_sign_counts'];b=r['all_state_sign_counts']
    text+=f'| {cal} | {ev} | {LABELS[mode]} | {r["root_delta_mean_float_for_display"]:+.12f} | {a["negative"]}/{a["zero"]}/{a["positive"]} | {b["negative"]}/{b["zero"]}/{b["positive"]} |\n'
 text+='''
同律联合组平均根改进约0.066172、0.060101。仅终端仍有18、17个负根，仅继续值各有19个。independent联合策略在learned律上有2个负根、1,307个负状态；反向虽无负根，仍有497个负状态。零负根不替代逐状态双律检查。

## 完整多步交互与解释

交互为I=V11−V10−V01+V00，是多步价值的非加性，不是单个神经元贡献。

| 校准律 | 评价律 | 平均根交互 | 根负/零/正 |
| --- | --- | ---: | ---: |
'''
 for cal in LAWS:
  for ev in LAWS:
   r=s['interactions'][ev][cal];a=r['root_sign_counts']
   text+=f'| {cal} | {ev} | {r["root_delta_mean_float_for_display"]:+.12f} | {a["negative"]}/{a["zero"]}/{a["positive"]} |\n'
 text+='''
同律平均交互为正，但分别有19、16个世界交互为负，不能扩大为逐世界互补。

逐状态恒等式ΔVℓ(s)=Aℓ⁰(s,π(s))+ΣPℓΔVℓ(child)全部核对。联合组在自身律上选完整Qℓ⁰最大值，包含原合法动作，所以选中优势非负；有限DAG反向归纳给出价值逐点非负。另一条律的参考Q不同，不能继承同样保证。误差传播、共享表示必要下界和单调非线性NDU条件见同包的理论文件与澄清附录。

## 七来源同律结果

分层沿用原合同，括号为负根数；全部来源均保留。

| 来源 | 律 | 世界/状态 | 仅终端均值（负根） | 仅继续值均值（负根） | 联合均值（负根） |
| --- | --- | ---: | ---: | ---: | ---: |
'''
 for group,g in summary.items():
  if group=='all_exposed_177':continue
  for law in LAWS:
   columns=[]
   for mode in MODES:
    r=g['comparisons_by_evaluation_law'][law][law+'__'+mode]
    columns.append(f'{r["root_delta_mean_float_for_display"]:+.9f} ({r["root_sign_counts"]["negative"]})')
   text+=f'| {group} | {law} | {g["worlds"]}/{g["states"]} | '+' | '.join(columns)+' |\n'
 text+='''
## 实际计算与独立核验

科学阶段生成578,332个合法参考Q/优势，进行2,124次新DP、923,808个状态更新、461,904次策略argmax、307,936行交互。所选未来差分用了306,028个边乘积。Actor、hidden/head、新模型解析、参数候选、solver、训练及HIA调用全部为0；这些零计数不等于没有新数值计算。

父CPU为0.745050456秒，wait4子CPU为30.013307秒，合计30.758357456秒；墙钟46.504712465秒。自然回收且无超时/TERM/KILL。内部worker时间已包含在子CPU中，不重复相加。

独立审查核对13源、736输入、101控制依赖、Python、4,436个执行文件及5,311个事件。它独立重建六策略选择、参考Q/优势，直接代入923,808个保存值的Bellman关系与差分恒等式，并核307,936交互和8摘要组，未生成新的DP或Actor。独审CPU60.089852765秒、墙钟65.734586967秒，验证成本单列。

首审发现入口的bool/float计数可以通过Python相等比较。冻结前只收紧双侧精确键集和普通整数类型，补1合法/7畸形终态检查；原手算DP未重复。旧源、旧协议、首审、差分及资格全部保留。工作区短暂离线后，冻结协议、父结果、worker结果与独审SHA均重新核对一致，没有重放科学key。

## 进入共享权重阶段的条件

逐状态参考表允许各行独立变化，共享权重必须同时解释全部状态。接续分析使用本次BP4同次H48，检查同输入的目标冲突和公开tick细分；不会借用R3表示。即使必要误差下界很小，也不证明Q147或联合196参数在原盒、完整R4和保护条件下可行。

后续候选应共同处理终端和继续评分，保留两律完整价值评价，并核实际浮点Actor。参数几何、拟合误差、固定图价值、一般NDU和实际交易行为分别需要对应证据。完整方法、理论推导与独审附在同一包中。

## 关键原件

唯一科学key：`wsp4f65-bp4-belief-continuation-factorial177-20261221-v1`。

'''
 for p in [PREP/'PROTOCOL_FROZEN.json',RUN/'PARENT_RESULT.json',RUN/'worker/RESULT.json',RUN/'worker/STRATIFIED_FACTORIAL_SUMMARY.json',REV/'INDEPENDENT_EXECUTION_REVIEW.json']:
  d=pin(p);text+=f'- `{p.relative_to(WS)}`：{d["bytes"]:,} B；SHA-256 `{d["sha256"]}`。\n'
 text+='\n完整私包包含输入、Q/优势、六动作表、十二值表、交互、分层摘要、源码、资格与所有独审原件。控制依赖保留身份清单，未把整个安装环境或操作系统打包。\n'
 return text
def main():
 start=time.process_time();OUT.mkdir(exist_ok=False)
 parent=json.loads((RUN/'PARENT_RESULT.json').read_text());review=json.loads((REV/'INDEPENDENT_EXECUTION_REVIEW.json').read_text())
 summary=json.loads((RUN/'worker/STRATIFIED_FACTORIAL_SUMMARY.json').read_text());cases=json.loads((RUN/'worker/ALL_CASE_COMPARISONS.json').read_text())
 assert parent['scientific_completed'] is True and len(cases)==177
 assert review['review_status']=='PASS_SAVED_FACTORIAL_SUBSTITUTION' and review['author_parent_sha256']==pin(RUN/'PARENT_RESULT.json')['sha256']
 facts=dict(source=pin(RUN/'worker/STRATIFIED_FACTORIAL_SUMMARY.json'),all_177=summary['all_exposed_177'],
  own_law_world_interactions={law:[c['interactions'][law][law]['root_delta'] for c in cases] for law in LAWS})
 save(OUT/'FIGURE_DATA.json',(json.dumps(facts,indent=2,sort_keys=True)+'\n').encode())
 figure(summary['all_exposed_177'],cases);save(OUT/(STEM+'_ZH.md'),markdown(summary).encode())
 result=dict(report=pin(OUT/(STEM+'_ZH.md')),png=pin(OUT/(STEM+'.png')),svg=pin(OUT/(STEM+'.svg')),
  data=pin(OUT/'FIGURE_DATA.json'),source=pin(Path(__file__)),formatting_CPU_seconds=time.process_time()-start,
  new_Actor_DP_model_or_parameter_calls=0)
 save(OUT/'REPORT_AND_FIGURE_RECEIPT.json',(json.dumps(result,indent=2)+'\n').encode());print(json.dumps(result,indent=2))
if __name__=='__main__':main()
