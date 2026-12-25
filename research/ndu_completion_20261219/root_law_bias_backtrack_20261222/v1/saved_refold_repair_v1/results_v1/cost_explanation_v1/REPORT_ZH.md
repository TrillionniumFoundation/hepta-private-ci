# 保存 MAC 增加的原因、单位及下一步约束

## 结论与数据范围

三个接受候选的 MAC_increases=512/512 指每个训练输入的 **q+ 所选路径的注册 Linear MAC 期望**严格增加。计数来自保存的完整端点概率表与 leaf_macs。它没有把两端点完整枚举、bias角色复制或包装计算计入单次推理成本。[1][2][5][7]
这次实验实际完整枚举端点，没有执行一条生产抽样轨迹。因此这里有完整保存数据支持的推理路径**期望**成本增加；不能声称已测得生产单次调用的墙钟/CPU增加。

同一次原件字节包装遍历了六次trial、3072个pair：每个trial的512行都严格满足下述成本恒等式，每个trial全部5120个 actor_2 的 T计数都增加；负/零变化及零权前缀均为0。该结果保存于 COST_IDENTITIES_SUMMARY.json 和全3072行的 ALL_PAIR_COST_IDENTITIES.jsonl.gz，未重跑模型、概率编译器、history_law、梯度或exp/log。

## 成因：I之后更常继续T

原模型除 image_refiner_2_bias 外的参数保持不变。图中 actor_2 接收完成 I 后的状态；这个状态随新 bias 改变，所以同一actor参数在新状态上产生不同决策概率。保存字值已逐行证明 physical_p0、actor_0、physical_pt、actor_1 没有改变；actor_2 的 T概率计数上升。[2][5][6]

|完成路径|注册Linear MAC|费用来源|
|---|---:|---|
|STOP|6080|初始编码/两个head及首次actor|
|T|9568|STOP基础 + text refiner 3200 + 后续actor 288|
|I|11296|STOP基础 + image refiner 4928 + 后续actor 288|
|TI|14496|T基础 + image refiner 4928|
|IT|14496|I基础 + text refiner 3200|

这些值来自冻结的 leaf_macs 语义和实际注册层工作量。[1][5][6][7]
完成I时，actor_2 的I槽已经屏蔽，仅在STOP和T间分配概率；继续T把路径成本从11296变为14496，增加3200。physical_pit只决定IT末端的token，所有该分支叶的MAC同为14496，因此归一化后它不改变该分支的总期望成本。[3][4]

令 Q=2^52，i为10个初始token，c_0、c_I、c_T为保存的整数q+计数。每个输入精确有：

\[
\Delta E[M\mid x]=\frac{3200}{Q^3}
\sum_{i=0}^{9}c_0(x,i)c_I(x,i)
\bigl(c_{T,\mathrm{candidate}}(x,i)-c_{T,\mathrm{baseline}}(x,i)\bigr).
\]

这是从保存计数得到的标量恒等式，不是重新构造320叶概率律。3072行逐一与保存的 paired.expected_deltas.macs 完全相等。每i贡献和零权情况均被保留，当前数据确实每项都正；这个事实来自数据，不是仅凭正的加权和推出来的。

## 增幅有多大

以下十进制为显示值；SELECTED_COST_VALUES.json 保存全部精确 Fraction，原始 before/after/delta 和完整source SHA同在其中。

|seed/接受k|baseline E[M]|candidate E[M]|ΔE[M]|ΔE[M]/baseline|
|---|---:|---:|---:|---:|
|7103/k0|7171.418417652329|7171.418939817790|5.221654606396e-4|7.281201991427e-8|
|8207/k0|7158.595388964291|7158.596062267596|6.733033037448e-4|9.405522552410e-8|
|9301/k3|7168.416573270922|7168.416625893118|5.262219658998e-5|7.340839647376e-9|

MAC期望可以有非整数、远小于1的增量；单条具体路径的计费仍是表中的整数。它表示概率分配向较贵路径移动，没有表示每个输入必定实际多执行一个MAC。

## root CE采用相同成本，但不是线性均值目标

row_metrics.score_row 对每个叶实际计算
R64 = float64(float64(G64) − float64(5e−6) × float64(leaf_macs))。
endpoint_metrics 的 expected.macs 使用同一整数leaf_macs和同一q+叶概率；root_acceptance 使用同一reward构造各输入的指数矩，然后按512输入的均匀混合求root CE。[1][2][8]

\[
\mathrm{CE}_{root}=-\frac15\log\left[
\frac1{512}\sum_x\sum_\omega q^+(\omega\mid x)\exp(-5R_{64}(x,\omega))
\right].
\]

因此费用与MAC变化是同一条目标推理路径、同一注册MAC单位。η=5是风险参数，λ=保存的binary64(5e−6)是每MAC费用，二者作用不同。root CE是非线性的联合目标，不能把 λΔE[M]直接称作root CE的费用损失。

实际F64乘减存在舍入。我们保留每角色、每行的精确余项
ε = E[R64]−E[G64]+λ64 E[M]，
所以精确均值差应写成 ΔE[R]=ΔE[G]−λ64ΔE[M]+Δε。

|seed/接受k|ΔE[G]|λ64ΔE[M]|ΔE[R]|Δε约值|
|---|---:|---:|---:|---:|
|7103/k0|1.148155512696e-7|2.610827303198e-9|1.122047239664e-7|2.150027102494e-24|
|8207/k0|1.652220722900e-7|3.366516518724e-9|1.618555557713e-7|2.868408485382e-24|
|9301/k3|1.246247320573e-8|2.631109829499e-10|1.219936222278e-8|2.229211902819e-25|

这些候选在已经扣除原费用的root CE上仍通过严格提升门，也通过quality/pixel和1/4参考Armijo门。当前协议没有“MAC不增加”的硬约束，因此接受带有这类微小期望成本增量的候选符合原冻结规则。

## 与真实实验开销的分层

每个完整端点固定384次Dense调用、646432注册MAC，其中generator 611872、actor 34560。每pair评估baseline/candidate两端，计1292864注册MAC；每个trial的1024端点为661946368注册MAC，另有十个witness共111872注册MAC。六次完整trial总注册forward MAC为3972349440。它们属于枚举评价计算，不是一次输出的E[M]。[5][7]
每trial的2069次角色赋值/恢复单列MODEL_ROLES；F64/区间/IO/复制/运行器的CPU和墙钟也单列。注册Linear MAC没有声称覆盖所有硬件指令、激活、数据移动或墙钟费用。原science CPU414.231736728秒、原collector闭合CPU20.474627182秒、新保存结果检查CPU18.469315715秒、此次包装CPU20.450602979秒均分开保存，范围不能相互替换。

## 下一轮可操作的改进

1. 保留原λ和root CE定义以便可比，并新增明确的实际期望MAC上限/增量门；若要求相对baseline严格不增加，当前三接受候选都会不满足该新增条件。这是新目标约束，不改写本次已通过的冻结实验。
2. 为新方向加入成本参考梯度/线性约束，再用真实保存q+端点的MAC门裁决。现有 g0是风险敏感root目标梯度，不能由g0、quality梯度简单相减恢复期望MAC梯度。新的梯度/执行预算和有限回溯协议必须另行冻结，并保留原4608次reverse API来源。
3. 已有actor权重本来就未更新；仅“冻结actor权重”不会固定它对新I状态的反应。若要固定路由成本，需要约束actor_2输出或设计不受该编辑影响的决策特征。保留状态反馈并加明确预算门通常更贴合原动态组合控制目标；冻结路由可作为独立消融。
4. 若目标是部署效率，再以固定输出语义验证实际推理墙钟、内存及执行成本模型。当前证据足以定位期望注册MAC的变化，不能代替生产性能测量。
5. 不以提高λ掩盖成本增长。若经济偏好确实要改λ，应冻结新契约、重算可比较baseline，并分别报告root收益、质量、pixel、期望路径成本与实际实验开销。

## 原件与代码引用

数据文件：TRIAL_METRICS.json（290621 B，SHA c21358ad6d01f692948e3df21f6131cf61a98fe116e9d4a45dba6707e35a71b0）；COST_IDENTITIES_SUMMARY.json（1545 B，SHA 55f434c6c020fec2f98455fd27d75935d9f08e19c80236e21fbd894f01aef06a）；ALL_PAIR_COST_IDENTITIES.jsonl.gz（2599988 B，SHA 8ac76c3de66eb3a2aafdafb394200113e4bce2844d658c4c50e405c194bcca22）。全部3072行保留，原716760290 B完整文件有独立260件manifest，私有核心不是全量副本。
新运行使用0b00a529245f3cefab71d53eb7c23c57f6401ffe对应的74件冻结源；以下成本核心沿用已逐字核过的8b38f606字节，SOURCE_BINDINGS.json列完整SHA。

[1] [source/row_metrics.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8b38f606ac57d838c4e7658a47cf0aa11fe87aab/research/ndu_completion_20261219/image_refiner_bias_proposal_20261222/v1/source/row_metrics.py)，SHA b986c5004ce9a4f37f55785273538dc9c0a38d4c23a7b9c43820c65ea5dfc0af。

[2] [source/endpoint_metrics.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8b38f606ac57d838c4e7658a47cf0aa11fe87aab/research/ndu_completion_20261219/image_refiner_bias_proposal_20261222/v1/source/endpoint_metrics.py)，SHA 6014097a2f2d36071ac10ad180ae1d40cd4c382bf9618418f496208831eb3231。

[3] [source/exact_law.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8b38f606ac57d838c4e7658a47cf0aa11fe87aab/research/ndu_completion_20261219/image_refiner_bias_proposal_20261222/v1/source/exact_law.py)，SHA 7d55d8a2905880359ae0d736a65183cb523162fd457b22ea8fe03d79cd3fe436。

[4] [source/endpoint_law.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8b38f606ac57d838c4e7658a47cf0aa11fe87aab/research/ndu_completion_20261219/image_refiner_bias_proposal_20261222/v1/source/endpoint_law.py)，SHA 8a6003079e24018f610ed6b4ecb720f79c81a760c05b645ceee9b04d42073714。

[5] [source/endpoint_row.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8b38f606ac57d838c4e7658a47cf0aa11fe87aab/research/ndu_completion_20261219/image_refiner_bias_proposal_20261222/v1/source/endpoint_row.py)，SHA 80d8bcd749dec4f9d00137339f8d71e1086be5df0b05046e3ae6b93ba5304552。

[6] [source/row_ops.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8b38f606ac57d838c4e7658a47cf0aa11fe87aab/research/ndu_completion_20261219/image_refiner_bias_proposal_20261222/v1/source/row_ops.py)，SHA 6d0366f9cd3adb29f8a3c8ae14870c8bd1b054a25cd90608f4860bb1be42a5d2。

[7] [source/forward_ledger.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8b38f606ac57d838c4e7658a47cf0aa11fe87aab/research/ndu_completion_20261219/image_refiner_bias_proposal_20261222/v1/source/forward_ledger.py)，SHA 21fa6d9968ade5f5a2681100a4d4a879f69a41ac276e7a5eb167a6fe15b8797c。

[8] [source/root_acceptance.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8b38f606ac57d838c4e7658a47cf0aa11fe87aab/research/ndu_completion_20261219/root_law_bias_proposal_20261222/v1/source_v1/root_acceptance.py)，SHA d1997458f262c1da4e1314486cdcf2037c0da1b433e5cd13c8dada594756dc06。
