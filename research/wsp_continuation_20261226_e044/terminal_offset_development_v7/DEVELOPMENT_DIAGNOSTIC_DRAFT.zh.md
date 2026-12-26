# 已暴露 v6 世界的有界机制诊断协议草案

**状态：执行源码已实现并完成独立静审，尚未执行；最终冻结后仍须先由根代理发布、逐字回读和授权。** 不生成新public、seed、selection或test；不拟合、不修改checkpoint、不选新eta赢家。所有输出标为开发诊断，不作为新的泛化证据。JSON协议列全部输入SHA、48个旧world索引/基线action身份与六个固定分片。

## 1. 复用已有证据，精确说明缺失值

输入来自已完整核验的v6私有归档 `c6916ac216f01c4f2f41a3a7b2a0866e8fc3b34ba4f64565dab4222c18aea234`。只用原32TRAIN与16selection publics；所有这些数据已暴露。完整原E6执行参数由fit-only容器 `MODEL.private.json.gz`（5eb60cd9…）提供，它的完整原checkpoint来源为da7e7701…，此关系已在v6物化中核验。不会载入或使用independent law。

已有三个PMF文件保存每world原E6的完整payoff PMF、inclusive calls、augmented action字节长度与SHA。已有汇总给原TRAIN全局eta=86108824875323885/72057594037927936，原selection全局eta=1。没有保存逐physical-state的p_Belief/q，不能把PMF中真实law的终端概率当成网络概率。

因此只重建这些旧public的原有限图。调用冻结 `worlds.graph`，不调用sampler、prepare或encode。每physical state调用一次原Actor.predict，直接保存原p、六q词、state标识、mask和physical charges。offset程序全部复用这一次预测，无新增网络forward。每world立即要求原augmented动作SHA和完整E6 PMF逐Fraction与原回执相等，不等即停止；原始checkpoint输入前后hash不变。

## 2. 固定程序与风险角色

三程序eta现在固定为 `{0, 1, 原封存TRAIN pooled eta}`，同三个程序用于两个cohort，不能按split选择不同eta。原程序加三个offset程序全保留。

offset只按原p和physical F64 charges计算共同terminal偏移，三个continuation分数、原Belief、checkpoint均不变。每状态校验原decoder、m=0时全字一致、Call/Put内部次序以及有限值。它是结构程序诊断，不是原参数编辑或新训练。

**program eta**是固定策略的一部分；**certificate eta**用于支持函数/占用恒等式；**PMF最优eta**用于计算该固定策略的完整CVaR。这三个角色分开记录。每程序的J都从整个cohort混合PMF重新计算，不能平均per-world CVaR，也不能把其program eta对应的F当成J。

## 3. 需要的表、来源与边界

| 输出表 | 来源 | 解释边界 |
|---|---|---|
| 原p与STOP结构排除 | 原Actor的p/q词、原mask；列p=1/2、|p−1/2|>1/64、root与全部physical数量 | STOP不可达不等于STOP本应最优 |
| 真实终端utility与Belief代理 | 同一learned law的posterior、增强图exact fee、三个固定eta；与原网络p比较 | 这是terminal-only参照，未声称continuation不值得 |
| offset触达 | 全6动作转移计数、terminal三选一变化；分别统计全部状态、原策略正占用、候选正占用及root | 不把未访问状态变化当成根部收益 |
| continuation阻挡 | terminal均≤0但合法continuation仍>0的状态与占用 | 共同offset不保证STOP或调用减少 |
| 原目标质量 | 每程序完整payoff PMF与calls；每cohort独立pooled mean/CVaR/J、最优eta | 开发值；不做CI/泛化/市场收益推断 |
| eta门矩阵 | 每程序×三个certificate eta的F差、原baseline slack、候选eta gap、candidate自身占用优势和 | 不遗漏新eta的baseline slack；旧eta门充分而非必要 |
| fee语义差 | Fraction(physical F64 charges)与augmented exact fee | 不把评价增广信息私自输入程序 |
| 成本与身份 | 原始源/输入/runtime pin、每阶段CPU/wall、worker写收据时自身峰值RSS、协调器回收子进程后的累计子进程峰值RSS、Actor/图重建计数、输出字节 | 累计峰值不冒称某一阶段独立峰值；solver/metadata与完整原Actor成本分开 |

对每world、每certificate eta验证

\[
F_\eta(\pi)-F_\eta(\pi_0)=\sum_s d_\pi(s)A_{0,\eta}(s,\pi(s)).
\]

最终整组pooled PMF求J0，再验证下界 `support_gain−(J0−F_eta(pi0))`，并记录它与真实ΔJ的差恰为候选eta gap。baseline旧eta下同时列all-state与candidate-reachable unsafe，不能用旧占用替代新候选占用。

分片只累计固定eta的支持及完整PMF。最终聚合才计算全32/16的CVaR/J；不在8world片内重新选eta当作全域阈值。

## 4. 明确调用与资源上限

六片固定为TRAIN[0:8]、[8:16]、[16:24]、[24:32]和selection[0:8]、[8:16]。从旧action长度得到各片Actor硬上限4,622、2,890、3,570、5,139、3,690、6,054，合计25,965。旧记录physical合计24,760，因此预期恰24,760次原Actor.predict；上限用augmented节点数保守覆盖，每world只前向一次每physical state。48次是旧world图重建，**新增public抽样为0**，不能把重建成本记成0world工作。

每片45/46CPU秒、60wall、1GiB、单CPU、nice15；另一个同限额的0Actor汇总阶段，总科学阶段soft CPU上界315秒。协调器自身60/61CPU秒、600wall、1GiB、单CPU、nice15，实际affinity/优先级/限额写入收据；实际完成即退出，不人为拉长。输入解释、源加载、模型读取、图构造、原前向与精确算术都进入成本。

每片完成zip最多2MiB，完成结果的durable输出验收门为16MiB，单文件硬上限仍4MiB。16MiB由阶段前预留检查和阶段后审计执行，**不是所有失败文件的OS总配额**；stdout/stderr各自也可能到4MiB，失败文件合计可能超过阶段预留。输出包含全部physical原q/p词一次、所有PMF、完整计数、图/动作hash与固定最多20个按原索引排序的解释witness；witness截断只影响展示，不能截断统计、PMF、动作或原预测词。原图可从public+固定law重建，独立审计可复用保存q/p，不必再调用Actor。超出输出预算就失败，不临时删行补成完成。一般异常尝试保存完整失败收据；CPU/AS/FSIZE或外层wall硬失败可能仅留下partial文件，此时保留实际exit/现有字节，不宣称raw已完整。

只读检查已有输入的最大单个分子/分母十进制长度为720位，低于当前Python默认4300位限制；回执为`EXISTING_RATIONAL_LENGTHS.json`。该观察不界定新计算的最大长度。此次明确保持4300位转换限制，子进程启动环境固定该值并校验；超限按原失败合同停止，不在执行后调高、换精度或改表示。

## 5. 本地环境与跨环境拒绝

原ROG科学已结束，新诊断不沿旧科学key重派。计划唯一一次本地任务，解释器保留原venv入口。实际只读预检确认Python3.12.16、NumPy2.3.5、SciPy1.17.0、threadpoolctl3.6.0，两个OpenBLAS0.3.30库均1线程，affinity单核、nice15。它与原ROG3.14/OpenBLAS0.3.32有差异，绝不先假定数值相同。

每world的原action SHA与E6 exact PMF是跨环境硬门。若一个字节动作或Fraction概率不匹配，保留失败并停止，不宣布新环境才正确、不静默改law/容差、不自动重试ROG或换seed。新程序效果只在原baseline桥接通过后计算。

双桥相同也不证明原ROG逐状态p/q或未访问分支全部浮点值相同，旧证据未保存这些值。本次新保存的p/q属于本地环境实际输出；完整图hash也属于这次同源本地重建。不能把基线等价升级成全模型逐位跨平台复现。

首次本地预检的通用64MiB存储余量门失败，原回执 `LOCAL_PREFLIGHT_FAILURE_001.json` 保留。此后在任何执行前把输出布局具体限制为16MiB，加8MiB余量；新只读预检 `LOCAL_EXECUTION_PREFLIGHT.json`（9c7604d3…）实际有40,878,080 B可用并通过。启动及每片写入前仍需重新检查剩余预算/8MiB余量；RAM不是durable存储替代。

## 6. 诊断结论的分类

分别判断：只有分数字改变；仅未访问动作改变；原或新候选正占用动作改变；实际开发J改善。没有任何eta赢家、模型部署或新留出结论。只有存在实际正占用机制空间后，才考虑另行设计新的confirmatory WSP/训练比较；full4324拟合预算当前暂停。

worker、aggregator、单次执行协调器、共同helper与冻结器均已实现；17个源码pin包括10份已发表v6继承源和7份本次执行/冻结源。程序公式与完整执行信息流已获独立静审，纯数值资格没有被冒充已执行。`prepare_diagnostic_draft.py`和`prepare_frozen_diagnostic.py`仅校验旧文件/源字节并建立协议元数据，未解码模型、构图、调用Actor或运行质量算术。科学执行仍等待正式预注册发布、逐字回读与唯一key授权。
