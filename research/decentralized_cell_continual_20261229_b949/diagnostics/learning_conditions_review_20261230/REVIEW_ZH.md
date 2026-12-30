# 权重编辑与有用学习条件：独立审查

审查对象：[0ef2e00b 的学习文档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0ef2e00b45df0cd9b7393c04b044a4c398791554/research/decentralized_cell_continual_20261229_b949/hia_cell_kernel/WEIGHT_EDITING_AND_USEFUL_LEARNING_ZH.md)。同时完整读了 learning_algebra_controls.py 和既有结果；脚本的实际 SHA256 与已记录的 0881337a6af43634473bcd6cd6930312be2994acd7c42289c84cf601e7d17dfc 一致。没有重跑原 54 组代数或 384 个 mixture 前缀，也没有新模型训练。

结论：未发现固定表示风险分解、固定锚点 primal/dual 解、完整反馈混合恒等式或所写 Hoeffding 常数的数学错误。下面是把这些结论用于真实并发系统时必须保留的条件；多数已经由原文条件式限制，建议将容易误读的对应关系写得更明确。

## 1. 新鲜评价、条件独立与并发记账

X_i∈[−1,1] 的取值区间长为 2，单侧 Hoeffding 半径 sqrt(2 log(1/alpha)/n) 正确。候选和基线的完整版本、评价规则、n、成本口径及阈值都应在结果揭示前确定。当前“候选冻结”的句子建议明确包括基线 a；实际 owner 的中途采用或 baseline 选择不能改变本次比较对象。

准确的数据条件是：给定本次冻结前历史，评价差值 X_i 条件独立且具有所声明的共同均值。若 u(c,T_i) 含工具随机性、重试、共享环境或用户状态，T_i 必须涵盖这些随机因素，或者对它们另作条件化和独立性论证。任务 ID 不同、来源 ID 不同或训练窗口互不重叠，均不自动证明这些条件。每个成对比较内部可以相关，跨评价单位的依赖需要另行处理。

alpha_t=alpha/[t(t+1)] 的无限联合界正确，且不要求轮间独立。并发实现须在结果揭示前分配全局唯一的预算索引，或采用总额受控的等价分配；不能在每个 Cell、用户、重启或新 campaign 中各自从 t=1 重新花同一份 alpha，随后仍声称系统整体错误率不超过 alpha。所有实际触发的候选检验和重复评价都要纳入相应账本。

“fresh”是相对候选选择及此前揭示的信息而言。原四种子书内 validation 已被历史实验与诊断使用，仍只能按冻结协议作探索性比较，不能借本节公式变成新的盲测或确证性 p 值。原文已经禁止复用 holdout 后继续套用该固定 n 推导，应维持此边界。

## 2. 完整反馈 mixture 的真实比较对象

累乘恒等式及 log K 比较界是逐路径代数事实，不需要结果 IID。每轮专家预测和 mixture 权重必须在该轮结果揭示前确定；更新至少需要所有比较专家对同一个已观察结果的概率。分母 q_t(y_t)>0 必须成立；某个专家概率为 0 可以用扩展实数 log loss 处理，但不能在 mixture 分母为 0 时继续归一化。

“专家可依此前历史调整”应明确指同一实际观测历史及各自预先定义的适应规则。该比较不是让每个专家独立控制环境后的反事实任务回报，也不覆盖缺失的未执行动作结果。稀疏路由的成本优势与完整反馈保证必须分开评价，原文对此的限制正确。

固定 K/先验及所写 Bayes 权重递推也是前提。新增、退出、重置或截断专家权重后，不能未经新证明继续引用原来的 log K 界。一个符号算例即可说明重置的影响：两个专家对同一结果的概率为 9/10 和 1/10，初始权重各 1/2，连续观察两次该结果。正确 mixture 序列概率为 41/100；每轮重置均匀权重则为 1/4，而最优专家带先验的序列概率为 81/200。后者已经超过 1/4，原比较界不再成立。此处是用于解释前提的精确算例，没有计作新执行控制。

当前 raw Q24 action logits 不是完整概率分布。若将该保证接到实际 Cell，还需要明确的合法概率输出、同一目标空间、冻结版本和完整反馈接口；不能直接把未归一化 logits、value 或行动回报放进该乘法更新。

## 3. 分布式固定锚点与真实统计合同

原命题采用未归一化 sum-loss：G_i=Z_i^T Z_i、B_i=Z_i^T Y_i，合并后只加入一次 lambda 及原始 W0。若发送的是各分区均值统计，须连同样本数正确加权；不能直接相加均值。mean-loss 与 sum-loss 的 lambda 约定也必须一致，不能因都写同一个数值 lambda 就宣称是同一目标。

同一 encoder、特征顺序和单位还应具体落实为同一归一化变换、bias 增广、目标编码、objective 与 prior。已回读 [1472be79 的 HeadLearningContract/HeadStatistics](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1472be79d84864694a09e8ced43bf28812fc508c/codex-rs/hepta-neuron/src/head_learning_contract.rs)：它固定 normalization 等摘要、unit weight、末尾 Q24(1) bias；使用有界 i128 Q48 统计，累计上界为 2^70，merge_exact 检查完整合同和样本身份。这里的精确合并结合/交换性有具体整数实现支撑，不能泛化为任意浮点归约的逐位顺序无关。

[实际 anchored solver](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1472be79d84864694a09e8ced43bf28812fc508c/codex-rs/hepta-neuron/src/anchored_head_ridge.rs) 对全部增广坐标（包括 bias）施加一次原始锚点正则；这与自然文本诊断的 mean-loss、未惩罚 label-mean bias 是不同声明。两个目标各自成立，统计和 lambda 不能混用。

“与合并顺序无关”应限定为同一保留样本集合下的精确统计及相同数值目标。它不意味着相同 head/campaign 身份、Generation、权限、成本或接受路径。例如一次加入两个 partition 只推进一次 revision；分两次加入则推进两次。参数可相同，但实际 head/campaign digest 不同；逐步预算也可能使某一路径拒绝。不可把数学交换性用于绕过现有 CAS/epoch。

撤回的代数表述是从总统计中减去已登记分区的贡献；[当前窗口 API](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1472be79d84864694a09e8ced43bf28812fc508c/codex-rs/hepta-neuron/src/head_statistics_window.rs) 实际检查 partition ID/digest 后重建保留集合，没有接受任意调用方提供的负统计量。[campaign](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1472be79d84864694a09e8ced43bf28812fc508c/codex-rs/hepta-neuron/src/anchored_head_campaign.rs) 始终克隆原始 prior，当前 head 不成为下一次 prior。删除窗口贡献只改变该 head 的读出目标，不自动删除 encoder 或原始 anchor 已包含的信息。

## 4. 范围结论

上述澄清不会把局部闭式最优、有限代数控制、真实 publication/readback 或合法 source grant 等同于部署质量提升。当前数学结论可作为独立训练/评价/采用流程的条件依据，完整有用工作证据还需要真实新鲜评价、全部成本、实际活动模型 owner 及其切换记录。该审查没有新增采集、奖励授权或原生执行成绩。

附带代码风格观察：已审脚本有未使用的 from __future__ import annotations，而仓库根 AGENTS.md 的 Python 规则要求不用 __future__。这是独立的规范问题，不影响这里的数学判断；若修改源码，应保留已执行旧源码及其摘要的历史关系。
