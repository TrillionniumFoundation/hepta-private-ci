# natural400 objective 最小接线

源码准备，未import、AST或数值执行。两个新增/修订模块是natural400_objective.py和terminal r2。terminal v1的原5文件包3e7eb6301c7d1be64dc6ea5f6c0d410b64d1fb98保持原字。

## 实际图

先用core构造完整tree并逐真实调用保全；core.emit_all生成阶段不接targets。随后调用terminal.score_tree(tree,retained_emissions,targets)，再objective.evaluate_actual(tree,retained_scores,pinned_adapter,retain_c0=retainer)。

Objective.recursive_ndu和external_ce均为无扰动硬质量图。dynamic的C0 forward是10个batch，static是0；scalar数为batch×N。没有新head/codec/物理forward，但重算每叶一个exp并在metrics计数。外部CE用21终止路径log_reach+log_policy[Emit]及uniform context prior。

原adapter类/6659B文件c6d7769a和qvi/driver SHA在入口核验，不猜loader名。本交接对齐composed v3 core packet f7f2a0ffc2200f95d6ef98be2c5118af09bf9b99，profile=hepta.natural400.internal-innovation.cap52.composed.v3；其kernel/adjoint保持旧字，实际readout进入原字head算术，不套用旧外部feature-box交集。terminal r2把tree.identity加入原owner/input/node binding。

## proposal图

samples[path][row]是事前固定K个{pair,bars}的tuple。pair来自terminal.make_proposal_pair；每sign独立compose即时保全、评分，再由proposal_output_bars生成bars。r2仅补observation/fee/精确target probabilities/target IDs供下游核对。

evaluate_proposal要求全图同K、同四sigma词，每pair.mean逐F64字等于本node head row；每row所有路径/样本共用完整joint target law；fee对应正确row/path。相同public-state兄弟必须有同续值，故这些等价状态应共享proposal噪声/估计。这里平均原返回，不采样或重放codec。

cotangents(tree,obj,which="recursive_ndu"或"external_ce",retain_c0=retainer)返回head_bars、actor_logit_bars、signal_probability_bars、state_bars，直接交core generic proposal_pullback一次。bars以最大化效用为正；最小化loss应统一乘−1一次。proposal对象才组合Gaussian head bars；actual headbar为0，仅在payload不切换处陈述其局部光滑部分，切换处不宣称可微。

## 资格接口与边界

evaluate_independent_inputs(tree,gross,external_moments,adapter,retain_c0=retainer)是qualification-only入口。leaf G/M互相独立、连续且固定；不是hard-media结果，也无Gaussian bar。可检查C0/CE对G/M、actor、kernel、state的FD。完整physical/head VJP用冻结连续cotangents。固定epsilon的hard样本目标不能FD验证Gaussian score；后者需独立有界解析/密度参考或明确样本代数。原25/28矩阵不变，不重复旧资格。

leaf scalar bars不是硬head导数。C0 state bars保留局部偏好条；external没有这条。所有children的400 carry、encoder/held-input和唯一initial反向仍归core。有限MC经过C0/归一CE的plug-in偏差保持明确。

## 费用和原件

static根6、dynamic根7、每Emit9、每Continue18；setup/copy每row根扣一次。Continue严格按原adapter.current_fees在反解后扣18*price。external只扣累计费，不另扣平均work。声明tariff为Fraction1/2000；C0保存原core.PRICE乘整数的F64执行词，emit/refine以hex记账；normal F64不冒称outward区间。

record(obj)和cotangents返回可snapshot字典，不直接序列化含owner对象的Objective。terminal.retention_view处理Fraction/bytes/tuple-path；数组仍需typed snapshot，不能直接JSON event。三个evaluate入口和cotangents均要求显式retain_c0(record)。内部每个C0先保存request（含输入词/节点或objective身份），原adapter返回后立即保存完整returned字典，再做后续聚合/形状断言。retainer必须完整落盘；异常原样传播，不重试。仅检查callable不构成持久化证明：无操作callback不满足执行合同。terminal生成/评分返回仍由caller分别即时保存，不能等整个objective成功才留前缀。该模块不统计存储I/O，外层必须计入实际CPU/字节/失败。batch/scalar计数不等于完整CPU成本；core ledger只是已封存forward snapshot。

本片未新增sigma/K/seed数值、训练步数、自然数据、资源预算、执行器或首次资格。根端另固定整合矩阵、真实source closure和执行门后发布。
