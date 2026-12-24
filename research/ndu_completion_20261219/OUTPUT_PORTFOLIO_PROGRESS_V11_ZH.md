# Hepta NDU 联合输出控制：V11 实际字值、独立父端与剩余科学验证

**本轮新增实际通过 24 个混合 96 维候选字值的构造与独立检查、20 项数值边界、115 项基线复用组件资格；双参数真实端点的核心、准入、父端源码及独立审阅均已推送。96 维真实模型收益实验正在完成入口装配，尚未执行。** 原 USPS 三候选全部拒绝的结果维持；历史 staged TRACE 缺失作为独立问题保留。

本页接续[V10 历史进展](OUTPUT_PORTFOLIO_PROGRESS_V10_ZH.md)与[全仓审计](OUTPUT_PORTFOLIO_AUDIT_ZH.md)。用户日期为 2026-12-22，时区 America/New_York；运行主机时间不替代用户日期。研究分支 research/ndu-completion-control-20261219-ec2b，PR #8660 open、未合并。下文将实际运行、源码审阅、数学结论分别给出，所有计数均有固定来源。

## 1. 原目标成立的方式与当前实现位置

encoder 给出联合生成状态初值，动态策略选择模态、计算量、精修、继续或停止，NDU 对整条联合生成与完成轨迹评价。这可以构成基于 HeptaNeuron 的训练与推理框架。状态必须保留输入信息、各输出的完成义务、剩余预算、公开历史、偏好与模型版本，不能把四种模态压成四个无状态的可加比例。

\[
H_0^\theta=E_\theta(x,M_{\rm in},M_{\rm req},q,B_0),\qquad
dH_t=b_\theta(H_t,a_t)dt+\sigma_\theta(H_t,a_t)dW_t,
\]
\[
Y_t=G_\theta(H_T)+\int_t^T g(H_s,Y_s,Z_s,a_s)\,ds-\int_t^T Z_s\,dW_s.
\]

推理固定生成参数，求合法的反馈控制；训练改变 encoder、生成转移、控制器及相应近似器。外层输入揭示前的根评价须与训练损失、参考导数和验收目标一致。本轮固定 entropic 子族使用联合 moment 的根，而非条件 CE 的简单平均。[根聚合合同](ROOT_AGGREGATION_CONTRACT_ZH.md)

Merton 方法提供状态、控制、资源约束、终端条件与动态规划的结构。有限联合核、充分状态、可拼接策略和完整菜单下的 Bellman 最优性，与共享参数网络的非凸训练全局最优是不同命题。连续 NDU 还需适定性与动态一致性的条件。[连续模型](continuous_output_portfolio_20261222/v1/)

目前真实端点研究包含文字/图像相关的有限联合输出树、两处图像精修 bias 和路径成本，完整语音/视频 encoder、codec、同步与联合质量评价尚未接成一个完成的全模态模型。解析神经元正确、方向斜率为正、参数事务正确，各自解决不同环节。

## 2. 新增理论：哪些参数可以学，哪些必须保持目标含义

新增[训练目标参数推导](TRAINING_OBJECTIVE_PARAMETERS_ZH.md)，已通过[独立证明审阅](training_objective_parameters_review_v1/)。结论建立在有限、严格正支持分布和有限收益等文中条件下。

对固定风险偏好
\[
U_\eta(R)=-\eta^{-1}\log\sum_i p_i e^{-\eta R_i},\quad
w_i=\frac{p_i e^{-\eta R_i}}{\sum_jp_j e^{-\eta R_j}},
\]
有
\[
\partial_\eta U_\eta=-\frac{\operatorname{KL}(w\Vert p)}{\eta^2}\le0.
\]
把风险厌恶参数当成自由最大化变量会推动它向最小允许值；自由公共奖励偏置也会使目标失去可比意义。固定任务偏好与可学习的生成/控制参数必须分开。

物理平均成本约束是 \(C(\theta)=E_{P_\theta}c\le B\) 时，使用
\[
\max_\theta\inf_{\mu\ge0}
\{U_\eta(G_\theta)-\mu^\top(C(\theta)-B)\},
\quad
\mu^+=[\mu+\alpha(C-B)]_+.
\]
这是原约束的点态拉格朗日表示；一般非凸网络不据此获得强对偶。将 \(-\mu c\) 放进风险收益再取内层 inf，会变成对每个正概率支持点的成本约束。文中给出均值满足预算而支持点违反预算的严格反例。

若 \(P_\theta\) 也随参数改变，梯度还包含分布的 score 项；已边缘化的导数不能再重复计同一项。这些结果约束后继算法设计，没有更改当前实验的固定 \(\eta=5\)、候选规则或门槛。[效用与单位合同](UTILITY_UNIT_CONTRACT_ZH.md)

## 3. 24 个实际存储候选：本轮已运行通过

新增 32 维使用 image_refiner__0__bias，旧 64 维保持 image_refiner__2__bias。固定 \(\rho=r=1/16\)、三个 seed、\(t=2^{-k},k=0,\ldots,7\)，没有利用 USPS 结果重新选择参数。

旧 64 个候选字逐字保留；新 32 个字仅在四个稀疏位置做一次 round-to-nearest-even，必要时最多一次向内 nextafter。零方向保存原字值，包括负零。构造器和独立检查器均使用完整 96 维实际存储位移计算斜率；要求旧 root/quality/负 pixel/负 MAC 的半裕量与新增 root 的半存活门。Armijo 参考值是完整实际斜率的四分之一。

| 项目 | 实际结果 |
| --- | --- |
| H | 1a2a7d205c5-d253-1b859，actual exit 0 |
| 完成性 | complete、durable、terminal publication confirmed；stdout 20362 B、stderr 0 B，双 EOF |
| 固定候选 | 24 构造、24 独立检查，全部 qualified |
| 实际新字变化 | 每候选恰四字；需要向内修正的候选数按 seed 为 5 / 8 / 0 |
| 算术 | 69072 Fraction、109944 登记操作，最大位长 7520 |
| 输入 | 3 次原 NPZ 解码；6 次完整首末文件读取，2946100 B |
| 核心成本 | wall 0.935897069 s，CPU 0.718990945 s |
| 入口至 RESULT | wall 1.771877134 s，CPU 1.309769193 s |
| 新模型 / AD / LP / 真实端点 / 参数写入 | 全为 0 |
| 原件 | 56 件、2488324 B，Root 全量读回核 SHA 后发表 |

原始 4096 位与派生 32768 位门、每 API 10 秒及登记操作上限保持。此结果是实际 F64 字值上的代数可行性，不是非线性端点的收益结论。[全部实际结果](e96_reference_projection_20261222/mixed96_saved_actual_v1/) · [数值实现提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1101e7617b8356f53c51cea1b7b04cacde289327)

## 4. 20 项数值边界：本轮已运行通过

H 1a2a7e0539e-d253-1bb1c 实际 exit 0，完整持久终态及 1110/0 B 双 EOF 已核。固定 20 项全部按预期完成：9 项构造并独立核验，其中 5 项 qualified、4 项明确不合格；10 项在指定 API 边界拒绝，另 1 项在直接位长门拒绝。

范围包括正负零、精确零位移、奇偶半 ULP tie、单次向内修正、舍入破坏零空间的情况、最大有限字保持不变、k7、角色/字值/类型/步长篡改以及 4097/32769 位输入。最大有限字案例没有宣称覆盖“发生浮点溢出后的恢复”。

34 个源码与依赖的首末身份一致。0 新模型、AD、NPZ、LP、端点或秩搜索。核心 wall 0.071206209 s / CPU 0.071166727 s；入口至 RESULT wall 0.386431616 s / CPU 0.216334379 s。两份原件 870546 B 全量读回并发表。[20 项实际原件](e96_reference_projection_20261222/endpoint_boundary_actual_v1/)

## 5. 115 项基线复用资格：本轮已运行通过

H 1a2a7dcba1d-d253-1ba48 实际 exit 0，完整持久终态及 125/0 B 双 EOF 已核。固定 62 legacy、8 mapping、18 staged、27 cache 合计 115 项按原计划顺序全部通过；CPU 3.568106542 s / wall 3.596987942 s 至 RESULT。

组合来源包含 95 个 payload 和一份 manifest，共 96 文件、731056 B；68 件既有来源与普通 Git ref 全文逐字相同，28 件新来源已发布。revision02 保存主错误，并独立尝试关闭资源与保存结果。

本次没有模型、AD、LP、NPZ 解码、原科学输入或端点调用。115 项仅覆盖对应固定组件和 fixture；后继修改过的 mixed96 执行器不能继承一个未经检验的“115 项已经覆盖”标签。完整源码映射、实际结果和审阅附于[资格发表目录](baseline_forward_reuse_20261222/candidate_publication_v1/)。

## 6. 96 维真实端点：实现已发表，最后装配仍在推进

| 部分 | 已完成的具体内容 | 状态 |
| --- | --- | --- |
| 参数修改核心 | 固定 CPU F64 双 bias、21 角色、逐次 copy、失败后禁止继续 candidate、恢复与完整斜率 | 源码与独审已发表 |
| 准入 | 104 个保存 JSON、24 个固定槽、原 STEP600/21 角色/字值、父子独立消费 | 源码与独审已发表 |
| 科学执行 | 保持原 k-major、首个五门通过即停止、cheap 后 CE、同运行完整 baseline origin 复用 | 源码已发表，尚未真实运行 |
| 父端 | 双 NPZ、完整角色事件、512 行指标与负项、完整 96 维 p/4、独立成本折叠 | 源码与独审已发表 |
| 最后入口 | 新保存输入体积与 GitHub 接口回执的明确合同 | 作者正在修订 |
| 实际端点收益 | 新 96 维候选实际模型计算及五门 | 尚未运行 |

源码位置：[core v2](e96_reference_projection_20261222/endpoint_runtime_core_v2/)、[admission](e96_reference_projection_20261222/endpoint_admission_v1/)、[parent](e96_reference_projection_20261222/endpoint_parent_v1/)、[父端独立审阅](e96_reference_projection_20261222/endpoint_parent_independent_v1/)。

双 bias 每个 origin trial 是 2069 次角色操作、4138 次参数 copy；hit 是 1045 / 2090。每次两块合计 768 B。参数 copy、物理路径 MAC、全叶审计 forward、保存数据核验分别计量。其余 19 个角色保持身份，整个 96 字位移决定 Armijo，不能只用旧 64 维斜率。

最后装配已发现两个具体问题：104 个保存 JSON 为 6116642 B，超出继承装配的旧 4 MiB 来源半帽，必须给出新的有限来源/元数据/回读预算；GitHub 接口提交没有进程 exit_code，入口不能伪造 0 来满足旧 Git 进程回执条件。四个入口的 bootstrap SHA 与字节上限须同步更新。

这些改动不放宽科学任务的 3000 秒、2 GiB、CPU 200%、4 GiB 输出和最多 24 trial。原 512 次/32 MiB 读取预约也要纳入新装配的明确算账。已运行的 24 字值检查和 20 边界结果作为各自真实回执绑定。

## 7. 历史 TRACE 缺失与新的保存值诊断

前序 staged 科学 H 1a2a70903b1-d253-199f6 在运行时实际成功，原 16 trial、3 个选点、8192 cheap 对和 1536 CE 对的比较事实保留。CE/exp 调用减少 81.25%，forward MAC 不变；一次 wall 观测约减少 8.39%，仍不称重复基准的稳定加速。

后续保存数据诊断 H 1a2a7c878c5-d253-1b687 实际 exit 1，首个缺失文件是 7103/k4/TRACE_000.jsonl.gz，原预期 5334237 B、SHA256 1288b884d094e9eee0388ece71616e38450ae8fda19307f778f08f7c609fdcd5。诊断没有完成任何行或 seed；失败原件已经发表。[实际失败](finite_context_robust_root_20261222/saved_diagnostic_actual_v1/)

对绑定 staged 根的完整限定文件名查询得到 575 个条目，其中 272 个 NPZ、0 个数值 TRACE；已查的已知备份清单也未找到对应字节。这不是对所有设备或所有备份的不存在证明。V10 中“728 原件仍在主机保存”的当前可用性表述在本页撤回；原历史 H 与当时库存不改写。

NPZ 保留了可用于新计算的物理数组、q+ 整数 count words、reward/quality/pixel/整数 MAC。新的最小诊断固定三个已接受 trial、每个 512 输入，先核保存值；需要区间 CE 时明确计为新 exp/log 计算。它不会重建原 gzip、原时序、observer 或 Dense 调用，也不替代原历史 TRACE 比较。[保留输入设计及固定清单](retained_staged_input_design_20261222/)

## 8. 跨域负结果、HIA 与云资源

USPS 固定三候选的 6021 对实际评测和根后处理均已完成。三组根 CE 区间上端严格为负，quality 下降、pixel 变差，只有平均路径 MAC 门通过；近似根增量为 −2.779466179e−10、−3.672242290e−10、−6.159856265e−10。这些负结果完整保留，USPS 已是暴露的开发证据；不以它调整本轮 \(\rho,t\) 后再称新保留集。[根后处理](strict_usps_retest_20261222/root_postanalysis_actual_v2/)

HIA R3 已在真实模型副本的旧 64 字块上完成 128 次正逆更新和两个准入操作，21 个角色全部恢复，436 原件已发表。HIA 适合表达状态、效果、预算、双参数事务和部署接口；完整 F64 模型计算仍须实现。当前代理准备从 R3 到 96 字的最小来源扩展，尚无新的 Native/SMT 运行；不改旧 64 字 ABI 或 Final Native V3。[现有 R3](hia_real_model_snapshot_20261222/revision_03/)

计算仍优先考虑 HeptaRuntime 的 Colab/Kaggle。原 Colab 5e92790d-ceae-4cf4-b47e-47f96a344d76 为 UNKNOWN，现有 status 路由可能重放持久化取消意图；Kaggle OAuth 效果也未知。保持原任务身份，未重放、换 key、换账号、取消或清理未知任务。已绑定 ROG 承担当前可执行的有限工作；pocket4 训练保持原状。

## 9. 当前仓库边界与下一项实际验收

最新直接读取 main ref 为 c85ff8b89a7111f5deb37e0c42434ab78dac2026。相对前次 fd736034 是一项隐私删除/脱敏提交、80 路径变化，无本 NDU 目录或运行语言源码变化；隐私撤回资料不从历史重新发布。PR 保存的 base SHA 与当前 main ref 不能混同。各科学来源继续按原冻结身份绑定，Final Native V3 ca4bf923d0be4ce3679f4a067134b1d0a81513c3 不变。

下一项验收是完整装配后 96 维实际模型实验的五门、完整恢复、成本与真实 H 终态。其次是保留 NPZ 的新诊断、双角色 HIA 96 字实现、未曝光跨域确认、完整四模态计算和同任务总训练成本比较。所有实际负结果和技术失败继续保留；当前没有“全部 blocker 已闭合”或“无需 BP 的完整大模型训练已被证明”的结论。

证明、源码、原始结果和独立审阅随完成随推；每个本任务提交的实际变更文本行数严格少于 500，并完成普通 ref 的全文/blob 回读。连续推进通过具体推导与实际有限实验完成，不设置每小时续研任务。
