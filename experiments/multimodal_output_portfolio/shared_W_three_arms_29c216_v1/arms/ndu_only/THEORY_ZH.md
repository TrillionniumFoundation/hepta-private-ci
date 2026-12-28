# 固定偏好下的 NDU-only 共享 W 单步

## 目标与条件伴随

本新臂最大化既有实际递归 NDU 的完整 raw-log 标量 J。固定原输入、目标、偏好函数及其权重、η、费用规则、其余生成/控制参数及预算，不通过训练效用自身来提高奖励。状态依赖 ρ/κ/A 仍由新实际状态按原函数重新计算；冻结偏好权重不等于冻结每节点系数值。

四个 H 是相同实际硬输出的 gross normalized CE，完整保留而不作本臂下限。equal-five/Jpriority 原 floor 臂原字保留。J 上升而 H 下降可代表固定偏好下的真实取舍，本身不否定 NDU 框架；是否需要质量下限由规范目标决定。

五列来自同一真实 N2、相同共享 W、两行真实 F 和十个真实 R。每列已含 context posterior，原两行 shared-W 梯度直接相加，不额外除二。原 hard terminal 词在该次反向中固定，故它们只是同点条件图的伴随，不是 changing-generator 硬 argmax/codec 导数，也不是全 IEEE 图导数。

## 唯一代理方向

把原有限 F64 的 J 列解释为精确词实数 g。若 g=0，保存 HOLD_ZERO_CONDITIONAL_J。否则令 M=max_i|g_i|>0，k=ceil(log2 M)，调用原同字整数核：

\[
p_i=\operatorname{round}_{\mathrm{ties\text{-}even}}(2^{20-k}g_i),\qquad d_i=2^{-20}p_i.
\]

它不需要构造可能溢出的浮点 2^k。原整数域保证 |p_i|≤2^20，所以 ||d||∞≤1，原显式 max(1,||d||∞) 归一因子恰为1。舍入不反转符号；达到 M 的至少一坐标有 |p_i|≥2^19，因而非零 g 满足精确词实数 g·d>0。此处仅是给定条件列的方向性质。

唯一更新使用原显式操作顺序 W_trial=F32(F64(W_before)+(1/16)d)。保全完整 F64 trial、实际 F32 W。无多步、回溯、精度搜索或按 H/after 结果选方向。有限域失败直接保全并停止。

## 实际词过滤

令 Δ 为实际两份 F32 词的差。原同字 exact_actual_slopes 对五列完整求 g_c·Δ。F64乘2^1074、F32乘2^149变为整数，公共分母2^1223；有限词/位宽/4096块和真实 durable ACK 门不变。

本臂只要求 Δ≠0 且 g_J·Δ>0。原返回中的 J_strict_H_weak 原字保留但不用于方向、过滤或接受，四 H 点积只是诊断。实际舍入可使 Δ=0，不能以理想 g·d>0 代替真实词门。

没有统一 Hessian/VJP 误差界时，词过滤不能预证有限步硬 J 改善。它仍允许提出一次候选并独立计算实际端点；这与事前上升保证、迭代收敛和全局最优不同。

## 全新端点

固定 tower 时，原 F 的完整 H/mask 不依赖本次唯一改动的末层共享 W。严格核原字来源与实现后，复用两份 H/mask，重新执行八 Linear 和八 pool，生成本新 profile 的缓存票据。旧 F ticket 不重发，不调用 foundation 或 autograd。

新两行 embedding 从根重新执行完整 N2 的 physical/raw/output/cache、节点偏好、事件 law、生成和控制。18 bundles/72 payload 完整 seal/readback 后才读三份已曝光旧终端导出，重新计算整个实际 J 与四硬 H；不复用旧孩子 payoff/native handle。

只有全部来源、normal、完整返回、资源、费用和目标门通过，且 J_trial_word>J_before_word，才选候选 W。两个有限 F64 词用 Fraction 精确比较，不声称实数全图包含。四 H 的全部差值和词报告，可下降。接受仅保存选择身份，不覆盖安装模型、不自动部署或执行第二步。

## 完整接口与来源

sw_contract 更换身份/语义；sw_proposal 仅 J 选方向；sw_accept 仅 J 门；sw_trial 的 selected_W 分支读取同一个 accepted_by_this_profile。最后一处必须同步，否则 comparator 接受却仍按旧四 H 条件选旧 W 会矛盾。

V5执行provider为08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a，prepared环境仍是V4 026960b99e20e2b119a199a05901fd688774eaf6765454339e42415f5801c145的真实成功来源。same_point58b6及全依赖、词核、完整forward/保全原字继承；失败旧V4 F不准入。

旧三词核实际资格只支持原有限整数接口，不扩为本臂已运行。两已曝光开发输入不是holdout，固定条件梯度不是完整encoder训练。本包只做源码、元数据和AST/compile；实际候选/新端点均null。
