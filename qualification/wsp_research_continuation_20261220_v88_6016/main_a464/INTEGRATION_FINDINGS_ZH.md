# 主分支 a464d36b：确认实验、STOP 包络与可实现性缺口

本次固定读取 `hepta-private-ci@a464d36b5caf5d6e3ac2f9697a2e714301f60ac4`。与此前固定674a版本之间58次提交，分六个不超过10提交的区间核对，取得500个不同变更路径；首次总比较只返回300路径的截断结果没有当作全量。14件重点原文／结果共300,917 B逐文件核Git blob与SHA，具体索引见[SOURCE_READBACK.json](SOURCE_READBACK.json)。这是完整变更路径盘点与重点科学结果整合，不是声称逐行审完全部500个文件，也没有重新执行这些主分支实验。

## 1. 1024世界确认已实际完成，平均收益优势未闭合

[固定确认报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a464d36b5caf5d6e3ac2f9697a2e714301f60ac4/research/wsp_root_policy_edit_20261222_a467/confirmation1024_v2/README.zh.md)采用预先冻结的直接编辑和1000步Adam端点，512 IID、512 OOD、两种转移规律，一次生成后不重采样、不按结果重选候选。该1024集合如今已经曝光，不能再用于下一候选的独立确认。

直接端点相对E6的平均收益点增量为0.0019092493／0.0019641282；预声明八项主比较中，平均收益相关的MC扩展区间均跨0，直接相对Adam的pooled CVaR差区间也跨0。唯一排除0的是相对Adam约减少0.034次调用。相对E6的pooled损失CVaR点差为+0.0028374850／+0.0029576910，方向变差。41／42个根状态退化；最坏同一IID世界下降约0.5514／0.5407，根动作相同而后续一次Continuation分岔。

E6/R3双父根不退化门仅890/1024通过。不能用总体小幅正点估计消除这批路径级反例。bootstrap20,000次的区间是经验分布条件下的近似推断，严格有界有限样本区间仍跨0。生产调用／风险价格未绑定，代入某个事后价格得到正值不构成部署证据。完整原统计见[STATISTICS_RESULT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a464d36b5caf5d6e3ac2f9697a2e714301f60ac4/research/wsp_root_policy_edit_20261222_a467/confirmation1024_v2/STATISTICS_RESULT.json)。

## 2. 高风险系数不是现有候选的救济办法

[STOP包络](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a464d36b5caf5d6e3ac2f9697a2e714301f60ac4/research/wsp_ndu_stop_envelope_20261222_0b80/publication/REPORT_ZH.md)在305个已曝光世界、两规律、all/IID/OOD六组中，对五个固定策略作精确分段比较。候选、E6、R3共18/18条曲线，在所有κ≥0都被max(C,STOP)支配；候选超过C的交点出现在两者都已低于STOP之后。该比较没有使用随机策略混合，也没有把CVaR错误地线性混合。

STOP在该原始任务的根处支付与损失为0；这不表示中途停止、已付费用或技术运行成本都为0。C使用其声明的模型规律与图信息，仍应区分部署可观测性和策略构造成本。结论限于这些固定策略和世界，不能称全策略全局最优；但足以否定“提高风险价格即可使此候选成为最佳”的旧推理。

## 3. 精确 pooled NDU oracle 已给出更具体的目标诊断

[两世界有限oracle](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a464d36b5caf5d6e3ac2f9697a2e714301f60ac4/research/wsp_exact_pooled_ndu_20261222_a467/README.zh.md)固定development_000/001、两规律、12组参数，累计费用增广状态后共用一个全局η。12次子任务全部实际完成，7448次DP、144次PMF，子CPU合计50.72142秒，wall50.91964秒；0模型、0梯度、0权重修改。这是有限策略oracle，不是训练收益。

无调用价格、κ=0时，最优均值0.3337226878／0.3489382905，对应E6为0.1623403382／0.1754814709，当前直接与Adam同为0.1560903382／0.1692314709。κ=1/4且c=0.01，或κ=1且c为0/0.01，立即STOP成为精确最优；其调用计数为1，所以c=0.01时J=−0.01，不能把它写成零计算成本。

这区分了两个问题：原目标本身偏好停止时，要先明确任务完成要求；目标允许更优策略时，要解决共享权重的表达与求解缺口。新增[带完成约束推导](../math/COVERAGE_CONSTRAINED_POOLED_NDU_ZH.md)作为参数化研究，未改变现有确认实验目标。

## 4. Belief 与 Continuation 的缺口已经可以量化区分

[冻结Belief上界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a464d36b5caf5d6e3ac2f9697a2e714301f60ac4/research/wsp_frozen_belief_ceiling_20261222_a467/RESULT.zh.md)在177个已曝光世界固定终端排序，放宽三个Continuation动作至任意逐状态控制。E6到完全策略oracle的均值缺口为0.1164993622／0.1224851362；冻结终端排序仍不可跨越的部分为0.0068612246／0.0076298816，占5.8895%／6.2292%。剩余0.1096381376／0.1148552546是该放宽策略族的Continuation空间。

因此只改Q不能消除全部缺口，但把多数缺口归因于Belief也不符合此实验。27／26个根有正Belief缺口、126／129个根有Continuation空间；状态误排序计数不能当作根错误率。该上界不保证147维共享读出能实现剩余逐状态动作。

[全局hinge动作门](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a464d36b5caf5d6e3ac2f9697a2e714301f60ac4/research/wsp_global_hinge_action_gate_20261221_0b80/actual_development177/REPORT_ZH.md)检查76,984状态、289,166合法动作：均值门允许109,276，联合尾部门允许106,996，2280个均值安全动作被尾部约束排除；父动作全部保持，仍有30,012个非父动作可行。实际用了177次固定策略PMF DP，不是零DP。这个动作空间为后续编辑提供精确目标，但还不是已找到可实现权重。

[方向安全区间资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a464d36b5caf5d6e3ac2f9697a2e714301f60ac4/research/wsp_risk_safe_ray_20261222_0b80/QUALIFICATION_RESULT_ZH.md)已完成合成精确分段、边界和无效输入检查；当前固定提交中实际177世界提案仍是冻结态。仿射score代理的安全区间必须经F64/F32/GEMM与真实特征误差包络核对，不能仅由符号区间宣布实际Actor安全。

## 5. 最新工具研究可复用，但应按实际层次记账

[WSP Toolkit机制复现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a464d36b5caf5d6e3ac2f9697a2e714301f60ac4/research/wsp_toolkit_mechanisms_20261222_a467/README.zh.md)已固定官方源码，执行两项官方小夹具、9个CLI和9个MCP接口、4种子120行消融。保护空间内闭式解在植入教师任务上有效；反向补丁也能过保护门却显著损害目标。普通罚项梯度与投影梯度的差别表明，可行域与目标结构本身贡献很大，不能都归因于“不用梯度”。真实SwiGLU输出与平均门代理存在明显差异；Pocket的GELU结构不能直接使用SwiGLU专属补丁。

该复现没有重跑论文全部222项实验，也没有运行Pocket私有权重。本轮独立打开了[论文原始摘要](https://arxiv.org/abs/2612.22773v1)，将原论文主张与本仓实际资格分别记录。

[WSP对GRPO公开汇总审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a464d36b5caf5d6e3ac2f9697a2e714301f60ac4/research/wsp_grpo_fcs_public_aggregate_20261221_0b80/publication/REPORT_ZH.md)保留全部20设置、40比较和空编辑。公开边际支持整数与流量紧界核验，不能复原缺失的逐题配对预测或重算原配对p值。原解析子集上的改善远少于总严格正确率改善，提示要分开格式／停止修复与任务能力。对本轮E3也应同时报作者评分、首答案严格评分、全文严格评分、跨格式和PPL，而不能单看102/114。

## 6. 当前性与实现接合

主分支[较早Pocket状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a464d36b5caf5d6e3ac2f9697a2e714301f60ac4/research/wsp_pocket4_currentness_20261222_0b80/CURRENTNESS_RESULT_ZH.md)与本轮[新读回](../pocket4_readonly_v88/READONLY_FINDINGS_ZH.md)保持同一9,988 B adapter完整SHA；本轮可用内存已超过8 GiB，但内存压力仍阻止准入。旧controller登记不覆盖另行封存的WATCH226 cohort，不能将其future_observations=0扩展为全项目没有后续观察。

主分支的[私有T4六前向](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a464d36b5caf5d6e3ac2f9697a2e714301f60ac4/research/wsp_private_gpu_sixff_preparation_20261222_0b80/SIXFF_PLAN_RESULT_ZH.md)只完成正常staging，plan被AUTH_KEYRING_LOCKED/NO_READY_ACCOUNT挡住，科学计算为0。它不是模型失败。本轮D8也继续使用正常发布的云入口，入口版本变化单独验证。

HIA方面已有原字scalar/page核与整写集owner机制，应复用已存在实现。当前独立Rust版本完成18项测试，后续正常authority接合与完整safetensors容器仍分别验收；构建通过、字节逆恢复、完整模型质量和生产自动回滚是不同层次，任何一层不得代替下一层。

这些更新已经消除了“1024确认尚未运行”“高κ可直接挽救现有候选”“Belief解释全部收益缺口”等过时判断；原始负结果与失败均保留，尚不能宣布所有blocker闭合。
