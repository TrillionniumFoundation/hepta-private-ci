"""Render public aggregate tables from the sealed read-only SUMMARY, without solving."""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path

SUMMARY_SHA = '68f2d83fbbb1920bffadc61fb1142f1195c4d95349e00e16d621a3b39e94f325'
MAP_SHA = '3a343f3f6253aa47d0406dd402931cf95adda7ca5c83c32a2245ef6335f0e815'


def frac(v):
    return F(int(v[0]), int(v[1]))


def words(v):
    return [str(v.numerator), str(v.denominator)]


def pretty(v, places=12):
    q=frac(v)
    with localcontext() as ctx:
        ctx.prec=110
        return format(Decimal(q.numerator)/Decimal(q.denominator),'.'+str(places)+'f')


def scientific(v):
    q=frac(v)
    with localcontext() as ctx:
        ctx.prec=110
        return format(Decimal(q.numerator)/Decimal(q.denominator),'.5E')


def outward(v, upper, places=12):
    q=frac(v); scale=10**places
    integer=-((-q.numerator*scale)//q.denominator) if upper else q.numerator*scale//q.denominator
    sign='-' if integer<0 else ''
    integer=abs(integer)
    return sign+str(integer//scale)+'.'+str(integer%scale).zfill(places)


def interval(v):
    return '['+outward(v[0],False)+', '+outward(v[1],True)+']'


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--input',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args()
    raw=(a.input/'SUMMARY.json').read_bytes(); mapping_raw=(a.input/'SOURCE_MAP.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==SUMMARY_SHA and hashlib.sha256(mapping_raw).hexdigest()==MAP_SHA
    summary=json.loads(raw); rows=summary['graphs']
    assert len(rows)==15 and not a.output.exists()
    assert all(summary['facts'].values())
    assert all(r['free']['exact_policy_optimality_reported'] is True
        and r['free']['continuous_floor_same_optimum_reported'] is True
        and r['free']['policy_count_histogram']==[{'counts':[1,1,1,1,12],'public_states':64}]
        and r['hard_zero']['minimum_failure']==['1','1'] for r in rows)
    decompositions=[]
    for row in rows:
        d=row['free_minus_baseline']
        mean=frac(d['metrics']['reward'])
        c=d['ce_interval']
        decompositions.append(dict(arm=row['arm'],checkpoint_index=row['checkpoint_index'],
            delta_joint_quality=d['metrics']['joint_quality'],fee_saved=words(-frac(d['metrics']['fee'])),
            delta_mean_reward=words(mean),delta_CE_interval=c,
            decrease_in_risk_premium_interval=[words(frac(c[0])-mean),words(frac(c[1])-mean)],
            identity='delta CE = delta E[G] + fee saved + decrease in (E[r] minus CE)'))
    lines=[
'# 旧三臂固定生成树：全部 15 图的输出组合求解',
'',
'日期：2026-12-23。本文只读汇总三个已完成原始训练任务的五个固定训练检查点，共 15 图、30 个固定请求。每个初始模型和四个原提案都保留，包括被原训练门拒绝的提案；没有选取最佳图，也没有重新运行神经网络、codec 或求解器来生成本报告。',
'',
'**所有 FREE 策略都提高了训练图上的 CE，但文本质量仍精确为零，失败概率仍为 1；零失败约束在全部 15 图都不可行。** FREE 的共同动作计数为文字、图像、音频、视频各 1，STOP 为 12，总数 16。目标值提升主要来自提前停止后的费用下降；这不等于文本生成能力恢复或全模态任务完成。[完整有理数原件汇总](SUMMARY.json)保留全部图，[来源映射](SOURCE_MAP.json)保留每份原包、检查点和结果成员的身份。',
'',
'## 1. 固定问题和适用范围',
'',
'每图使用原八个训练 context 的均匀先验，以及完整公开历史构造的 64 个决策状态、320 个条件动作律、648 个条件原子和 584 个终端来源。584 条终端记录是有限模型律的组成部分，不是 584 个独立样本。两个评价批次只接受原件完整性检查，没有参与本次优化。',
'',
'动作集合为 text、image、audio、video、STOP；最多两次 refine。所有动作概率都有 1/16 下限，整数 count 总数为 16。FREE 表示没有新增的完成或模态质量约束，仍扣原费用。终端联合质量与净奖励为',
'',
'$$G=\\frac{g_T+g_I+g_A+g_V}{8}+\\frac{\\min(g_T,g_I,g_A,g_V)}2,\\qquad r=G-f_d,$$',
'',
'$$f_0=10/64,\\quad f_1=15/64,\\quad f_2=19/64,\\qquad C(r)=-\\log\\mathbb E[e^{-r}].$$',
'',
'这里先逐终端算 min，再求期望；没有将 min 的期望换成四个均值的 min。新增 phase 计算没有计入旧 fee。完成谓词仅要求四模态原 decoder 都有效，且文本序列化字节非空，并不代表语义任务完成。定义见[冻结求解器设计](../ndu_natural_portfolio_solver_20261223/DESIGN_ZH.md)、[适配器](../ndu_natural_portfolio_solver_20261223/solver_adapter.py)和[原件执行协议](../ndu_natural_portfolio_driver_20261223/PROTOCOL.json)。',
'',
'本次产生的是冻结训练图上的公开历史查表策略。actor 输入不含 target/context/sign 私有标签，但优化过程使用训练终端质量。没有证明该查表策略可由原共享神经 actor 实现，没有部署，也没有评估它在新输入上的表现。',
'',
'## 2. 全部 15 图的 CE 与最优间隙',
'',
'以下区间端点按 12 位小数向外舍入。gap 列为保存的上界的近似显示；精确分子、分母及原全部区间保存在 SUMMARY.json。gap 是固定有限求解问题的算术界，不是统计置信区间。每图的既定 gap 门为 2^-32；冻结求解器还记录了当前策略的精确无约束最优性证明及连续正下限策略类与 count16 类的同值关系。这些是该实现所保存的证明记录，不是另一实现重新求解后的结论。',
'',
'| 臂 | 检查点 | 原 actor CE 区间 | FREE CE 区间 | FREE−原 actor 区间 | 最优 gap 上界（约） | hard-zero |',
'|---|---:|---|---|---|---:|---|']
    for r in rows:
        lines.append('| '+r['arm']+' | '+str(r['checkpoint_index'])+' | '+interval(r['baseline']['ce_interval'])+' | '+
            interval(r['free']['ce_interval'])+' | '+interval(r['free_minus_baseline']['ce_interval'])+' | '+
            scientific(r['free']['optimum_gap_upper'])+' | 不可行 |')
    lines += ['',
'所有图原 actor 的 584 项终端投影都严格等于原保存律，且重建 posterior 的完整字节与原 59df 输出相同。FREE 的已保存 gap 上界均低于既定 gap 门。所有 hard-zero 结果的最小失败概率均精确为 1，并报告对连续概率下限类与 count16 类都不可行；不能将“没有可行候选”与这一精确支持内结论混同。',
'',
'## 3. 四模态、联合质量与均值奖励',
'',
'下表保留每图的 baseline 与 FREE。T 精确为 0；其余数字为展示用舍入值，完整精确有理数在 SUMMARY.json。图像、音频、视频是原归一化重构指标，不能据高分直接断言通用语义能力。',
'',
'| 臂 | 检查点 | 策略 | 文本 T | 图像 I | 音频 A | 视频 V | E[G] | E[r] |',
'|---|---:|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        for role in ('baseline','free'):
            m=r[role]['metrics']
            fields=[pretty(x) for x in m['modal_means']]+[pretty(m['joint_quality']),pretty(m['reward'])]
            lines.append('| '+r['arm']+' | '+str(r['checkpoint_index'])+' | '+role+' | '+' | '.join(fields)+' |')
    lines += ['',
'## 4. 费用、停止和深度分布',
'',
'这些分布在三臂对应组别中完全相同：',
'',
'| 组别 | E[fee] | P(depth=0) | P(depth=1) | P(depth=2) | 显式 STOP 总质量 | 失败概率 |',
'|---|---:|---:|---:|---:|---:|---:|',
'| 三臂 baseline 检查点 0 | 1069/4096 | 3/16 | 39/256 | 169/256 | 87/256 | 1 |',
'| 三臂 baseline 检查点 1–4 | 1/4 | 1/4 | 3/16 | 9/16 | 7/16 | 1 |',
'| 三臂 FREE 检查点 0–4 | 23/128 | 3/4 | 3/16 | 1/16 | 15/16 | 1 |',
'',
'每个图的 64 个公开状态都选择同一个 count 向量 (1,1,1,1,12)。FREE 因下限约束仍给四个 refine 动作各 1/16，并非允许确定性停止后得到的结果。这里观察到的是此固定费用和支持下的边界策略，不是发现了可泛化的输入自适应收益。',
'',
'均值奖励有精确恒等式 ΔE[r]=ΔE[G]−ΔE[fee]。全部 15 图的 ΔE[G] 仅约 4.16689×10^-7 至 4.73860×10^-7；initial 的费用节省精确为 333/4096=0.081298828125，其余 proposal 为 9/128=0.0703125。',
'',
'CE 不能通过直接减去平均费用来计算，因为随机路径费用必须位于指数内部。为保持区分，下面同时列出内容均值变化、费用节省及风险溢价降低区间。定义 RP=E[r]−C(r)，则 ΔC=ΔE[G]+费用节省+(RP_baseline−RP_FREE)。[DECOMPOSITION.json](DECOMPOSITION.json)保存每个项的精确值和区间，不作经验百分比归因。',
'',
'| 臂 | 检查点 | ΔE[G] | 费用节省 | ΔE[r] | 风险溢价降低区间 |',
'|---|---:|---:|---:|---:|---|']
    for d in decompositions:
        lines.append('| '+d['arm']+' | '+str(d['checkpoint_index'])+' | '+pretty(d['delta_joint_quality'])+
          ' | '+pretty(d['fee_saved'])+' | '+pretty(d['delta_mean_reward'])+' | '+interval(d['decrease_in_risk_premium_interval'])+' |')
    lines += ['',
'## 5. 未量化奖励与 native Q32 的比较边界',
'',
'本求解器使用原终端质量和一次完整费用形成的未量化有理数 r。旧 native 训练 CE 使用 Q32 奖励。对于同一个固定策略和同一概率律，若每终端最近舍入误差不超过 δ=2^-33，熵确定性等价的平移等变和 sup 范数 1-Lipschitz 性给出',
'',
'$$|C(r)-C(Q32(r))|\\le 2^{-33}.$$', '',
'因此，将本表某一策略的 CE 区间与原 native Q32 值对照时，要保留两侧 ±2^-33 的奖励量化余量；比较两个策略的增益时，最多要保留 ±2^-32。原区间数值算法还各有其已保存的包络。不能要求两种表示的区间端点逐字相同，也不能将量化误差当作统计不确定性。[既有接受门语义](../ndu_natural_phase_20261223/ACCEPTANCE_SEMANTICS_ZH.md)给出同一舍入界的推导。',
'',
'## 6. 执行、来源和保留范围',
'',
'三臂按 plain→phase_fixed→phase_trainable 各执行一次，每次 driver 后运行完整 gate；driver、gate 和外层进程均 exit 0。完整源、输入与控制字节的前后检查通过。每臂原包包含 296 个成员，原始 stdout/stderr、实际退出记录和失败覆盖门单独保留。',
'',
'| 臂 | driver 秒 | gate 秒 | 外层秒 | 完整 ZIP 字节 | 完整 ZIP SHA-256 |',
'|---|---:|---:|---:|---:|---|']
    mapping=json.loads(mapping_raw)
    for arm in ('plain','phase_fixed','phase_trainable'):
        item=mapping['arms'][arm]
        t=item['process_times_nanoseconds']; z=item['complete_original_archive']
        lines.append('| '+arm+' | '+format(t['driver_wall_nanoseconds']/1e9,'.6f')+' | '+format(t['gate_wall_nanoseconds']/1e9,'.6f')+
           ' | '+format(t['outer_wall_nanoseconds']/1e9,'.6f')+' | '+str(z['bytes'])+' | '+z['sha256']+' |')
    lines += ['',
'这些时间包括原件准入、数学求解与保存等该进程工作，不能当作神经生成吞吐或加速结论。此次摘要没有重跑模型、codec、求解器或独立路径 reader。冻结 56f8 gate 检查完整身份、保存的物理指标和区间运算，不是独立优化器实现。独立公开路径 reader 的实际运行结果应另行追加；当前报告不预先声称该步骤完成。',
'',
'公开文件只含聚合指标和不可变来源身份；没有公开媒体、embedding、逐 context 记录、actor 观察或查表策略。完整私有原包仍是复核条件。原三臂的初始生成规律控制项曾未通过，此历史仍见[正式三臂结果](../ndu_natural_phase_20261223/FORMAL_THREE_ARM_RESULTS_ZH.md)，本报告没有通过重新求解恢复跨臂因果资格。',
'',
'## 7. 对原研究目标的具体含义',
'',
'本次把真实冻结生成树、公开历史后验、终端联合质量与费用，以及有正概率下限的 portfolio choice 接通，并留下全部检查点结果和可行性判别。它明确显示：当现有生成支持没有完成文本的终端时，改变路由概率能够节费，却不能创造缺失的输出支持。',
'',
'因此，本结果支持继续分别处理生成器能力、任务效用定义和可部署策略类。新的训练阶段及其 a16 原件需要独立适配；不能把这里的旧 b86/59df 图直接当作新阶段的证明。高重构分也需要内容依赖检验和有意义的语义指标，参见[常量文本负控](../ndu_natural_proposal_20261223/CONSTANT_TEXT_NEGATIVE_CONTROL_ZH.md)与[输入依赖诊断定义](../ndu_natural_proposal_20261223/INPUT_DEPENDENCE_DIAGNOSTIC_ZH.md)。',
'',
'固定有限图的优化结果、基于 initial 的 phase 接线资格和全模态大模型的训练方法是不同层次的证据。本次仍没有证明总体泛化、动态递归 NDU 的全部形式、连续携带神经状态的控制收益、全成本优势或全模型 HIA 原生执行。',
'']
    text='\n'.join(lines).rstrip()+'\n'
    decomposition=dict(schema='all-original-portfolio-risk-decomposition-v1',summary_sha256=SUMMARY_SHA,
        exact_identity='delta CE = delta expected content + expected fee saving + decrease in risk premium',
        risk_premium='E[r] - CE(r)',all_fifteen_fixed_graphs=True,optimizer_executed=False,graphs=decompositions)
    outputs={'RESULTS_ZH.md':text.encode(),'DECOMPOSITION.json':(json.dumps(decomposition,sort_keys=True,indent=2)+'\n').encode()}
    a.output.mkdir(mode=0o700,parents=True,exist_ok=False)
    result={}
    for name,word in outputs.items():
        assert b'/mnt/' not in word and b'/workspace/' not in word and b'/home/' not in word
        with (a.output/name).open('xb') as f:f.write(word);f.flush();os.fsync(f.fileno())
        result[name]={'bytes':len(word),'sha256':hashlib.sha256(word).hexdigest()}
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    main()
