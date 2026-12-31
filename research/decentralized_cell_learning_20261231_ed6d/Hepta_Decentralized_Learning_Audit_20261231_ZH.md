# Hepta 去中心化轨迹学习、权重编辑与 Neural Circuit 审计

日期：2026-12-31，America/New_York。远端源码、历史结果、本轮执行、数学推导和待验收目标分别记录。附录包含两个仓库的逐模块审计与一手文献核查。

## 一、总体判断与本轮结果

**这条路线有可实现的系统结构，两个仓库也已有可复用的真实部件。最扎实的突破口是在明确共享的表示与目标下，并行产生可合并学习信息，直接更新小型可塑参数块，再由独立后续任务决定采用。**

尚无证据支持用户数增加就必然形成更强的模型、Cell 增加就必然产生有效组织，或直接权重编辑在一般表示学习、长期控制和推理上全面优于 BP。必须把这些目标转化为能被失败结果推翻的实验。

| 本轮工作 | 实际验证 | 关闭范围 |
| --- | --- | --- |
| HeadStatisticsV1 增加逐动作目标能量 | f7 定向 8/8（386 filtered）；f7 完整 crate 394/394；精确发布基线 cd0 完整 crate 400/400，后两者均 0 skipped；示例构建和格式化通过 | 完整平方目标缺失常数项 |
| Chain V2 真实 native 评价 | 原测试 21/21，原先跳过的 3 项全部执行 | 缺少真实执行器而未验证的路径 |
| checkpoint 外部长度检查 | 原失败复现 14/15；修复后 15/15，整个 crate 88/88，严格 Clippy 通过 | 外部配置错误分类与校验顺序 |
| 解析学习数学对照 | 64 组计算、7 项验收通过 | 合并、RLS 等价性、保护空间和表示边界 |
| 正文到候选再到原生消费 | 两次trainer产出同一候选；future 3/6→6/6，retention回退0，selected next-use 4/4 | 固定表示、同operator、合成样例的功能链路 |
| 同目标解析法与真实BP对照 | 12个新进程全部收敛；解析法更快，但四法均降低历史开发集准确率 | 固定读出成本与目标错配诊断 |

本地训练候选构建、同目标 BP 对照及远端提交的实际结果详见第十一节。

## 二、源码截面与当前进度

Hepta 重点语义审计固定 f7b7fde8da1ef3c96ef904e51eeef686faf538b6，读取并核对 58 份关键源文件的 Git blob。codex-rs 完整树为 11,713 entries / 10,506 blobs；tools 为 2,497 / 2,222；docs 为 309 / 244，并盘点 Cell、HCSN、WSP 研究子树。后续 main 增量到 cd0a961152013bdd93da42261c04750ce4fcb0ea 单独检查，目标能量所改两文件没有变化。

Chain 清点 553 分支，其中 67 个名称含 hia，深入学习、采用、来源分量、服务费用、持久恢复、分发和 CI。清点目录与历史文件不等于逐行审计全部源码。

| 角色 | 固定提交 |
| --- | --- |
| Hepta 语义审计及首轮 394 项补丁基线 | f7b7fde8da1ef3c96ef904e51eeef686faf538b6 |
| Hepta 最新已读增量及最终 400 项补丁基线 | cd0a961152013bdd93da42261c04750ce4fcb0ea |
| Hepta 真实 snapshot evaluator，PR #8823 | 9d03b7c178fcf250395dbb5757f7f0ed87511952 |
| Chain main | 660e56ddb933c9a30740599d86ea932d07dc6f5e |
| Chain 学习整合 PR #1120 | 8ec1f0edb1258f0a66386e58aba0ddc1a3df585c |
| Chain Native Head V2 | 264ee88493062598a507d50c68f8c590554a4cf8 |

发布整理期间，主线程另观察到 Chain C27 并发推进至 [789696240ca79e80c703f76a939fa8a83385c29a](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/789696240ca79e80c703f76a939fa8a83385c29a)。这是一项后续变更观察，未纳入本轮既有测试；原 checkpoint 修复与相关测试身份仍绑定 8ec1f0ed，原 V2 native 执行仍绑定 264ee884。后续整合的来源和验证另列。

### Hepta 已有的真实能力

七个 Cell family、11 个角色和 17 个合法绑定已有实现。propose_cell_update<K: CellKernelV1> 已泛化，TemporalTrace V2 的 typed split、genesis 和 reopen 已存在。旧文档里“update 非 generic”“typed split 缺失”已经过时。固定表示的精确统计合并、约束 QR 编辑、原生 router 与 typed graph 执行器也已经存在。

但现有 H7 trajectory store 是 qualification sink：它拒绝 Feedback、非零 reward_bps、propensity/support 和生产副作用。Agentd 的 intelligence_invocation_provider 默认是 None，只在显式安装 provider 时启用。不能把这些部件等同于任意外部 Agent/MCP 的默认在线训练入口。依据：[H7 store](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-memory/src/h7_trajectory_store.rs)、[Agentd config](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-agentd/src/config.rs)、[typed split](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-neuron/src/cell_split_typed.rs)。

研究目录包含真实自然 RGB 视频训练，使用 backward 与 AdamW。该面板 HCSN test MSE 约 0.00977754，MLP 约 0.00953669，HCSN 单次 update 时间约为 MLP 的 8.8–10.1 倍。直接构造的 0.1B/0.5B/1B 事件 stem 也是真实可执行参数对象；0.1B 已有 3+4 事件、三个独立 CPU 进程的逐字节状态续算。但规则构造的大参数数值系统、有限 probe 与功能续算，不等于训练出同规模通用语义模型。依据：[自然视频增量](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/research/cell_system_review_20261229/continuation_7ecbb/LATEST_INCREMENT.md)、[stem 功能复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/research/hcsn_foundation_20261227/direct_stem/INDEPENDENT_FUNCTIONAL_REVIEW.md)、[session v1.1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/research/hcsn_foundation_20261227/direct_stem/local_session_v1/README_v1_1.md)。

cd0 前后的 ProgramCell kernel/journal、controlled continuous-feedback 的 first-passage/reset resolvent 是需单列的后续增量。本轮最终 crate 回归覆盖了精确 cd0 补丁基线；新的连续反馈推导仍应按数学研究理解，不能转记为已经运行新的数值、训练或用户质量实验。docs/learning/ALGORITHM_STATUS 的 closure 也明确不等于实现、激活、因果效用、采用或发布。依据：[算法状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/docs/learning/ALGORITHM_STATUS.md)、[固定 cd0](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cd0a961152013bdd93da42261c04750ce4fcb0ea)。

### Chain 已有的真实能力

Chain 主干配置阶段为 invariant-driven-native-application-candidate；26 packages、39 procedures 和 M00–M17 已有目录与实现。runtime_implemented、work_profile_qualified、production_candidate、production_consensus_activation、public_testnet_ready、release_ready 均 false，active_consensus_implementation 为 null。开发 CLI、原生包与控制测试确实存在；仓库自己的产品整合与独立验收定义尚未满足。依据：[主干配置](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/consensus-mainline.json)、[实现目录](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/architecture/CURRENT_IMPLEMENTATION.md)。

最新学习分支已经把来源分量、配对 next-use、暴露与风险账本纳入实现。V2 还保留并绑定 training/calibration/future/retention/next_use 五份正文，空 calibration 也需承诺严格空正文；不同分区的来源与 feature 身份有明确隔离规则。不过，正文绑定本身不证明候选由该正文训练。原 V2 未包含 trainer receipt，training_lineage_verified 等权威 flags 保持 false；本轮后续 QR 桥接提供的是一个受控样例的实际生成链路。依据：[五分区](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/264ee88493062598a507d50c68f8c590554a4cf8/scripts/dev_native_head_partitions_v2.py)、[V2 执行与读回](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/264ee88493062598a507d50c68f8c590554a4cf8/scripts/dev_native_head_evaluation_v2.py)。

模型演化配置仍是有限规则：固定 base/router/三个 experts，最多 3 次操作、rank≤2、rank sum≤3、3-bit expert mask，arbitrary_topology=false。多来源组合配置限于 2–4 sources/components；同一 source 拆分不能成为独立来源，配置与 Rust 的不同 revision/profile 也不能混报为同一资格。依据：[演化配置](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/pon/model-evolution-v5.json)、[多源配置](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/pon/model-source-composition-v6.json)。

已保留的 SmolLM gen2/gen3 面板也有必须保留的负结果：64 次 forward 中，两边均为 16/32 正确、32/32 预测 no、0 个 yes。排序 AUC 和事后 offset 上界改善，不等于实际 action policy 已改善；32 个 next-task 仍只覆盖整数比较。不能把重复阅读这些已曝光结果当作新的多来源、跨任务确认。依据：[固定 SmolLM 结果](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8ec1f0edb1258f0a66386e58aba0ddc1a3df585c/docs/development/specs/pon/STRATIFIED_NET_USEFULNESS_V3.md)。

## 三、轨迹接入与系统分层

可实现的近期路径是：经授权捕获可观察输入、输出、工具调用与结果，形成版本化轨迹；将它们映射到固定表示和明确监督目标；在预算内产生 Cell 候选；独立验证未来任务和旧能力；由当前 owner 采用；记录真实后继使用。可见行为能监督工具选择、参数构造、局部预测和技能组合，不能假设有权读取其他 Agent 的隐藏推理，也不能凭有限轨迹唯一复制其内部权重。

推理、学习和发行应采用不同节奏。快路径执行 Agent 与私有状态更新；中路径做局部 Cell/organ 适配和候选评价；慢路径做 base release、版本资格与发布。每次 token 或工具动作等待链确认，会把通信与确认成本放在最敏感的交互路径上。Chain 的既有 operating boundaries 已区分这些节奏。依据：[执行与学习边界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/specs/pon/HEPTA_OPERATING_BOUNDARIES_V1.md)。

来自不同 teacher 的轨迹需要共同可观察目标、来源版本、任务上下文和真实 outcome。相同维度、相同模型名称或相同 action 标签，不能证明隐藏表示坐标兼容。初期应优先共享固定 encoder 与 feature contract，在小型可塑参数块上累积信息；异构表示适配、长期状态、策略目标变化和普通入口接线应分别验收。

相关一手先例包括[Agent Lightning](https://arxiv.org/abs/2608.17528)的harness/训练分离与[Fed-SE](https://arxiv.org/abs/2512.08870)的异构Agent轨迹学习。这些机制为接入架构提供参考；其中使用梯度训练的收益仍应按其实际方法记账。

## 四、固定表示下为什么可以无 BP 学习

令固定特征含 bias 为 x_i∈R^d，目标为 y_i∈R^p，读出矩阵 W∈R^{p×d}，先验 W₀ 固定。一个具体目标为

\[
J(W)=\sum_i\|Wx_i-y_i\|_2^2+\lambda\|W-W_0\|_F^2,\qquad\lambda>0.
\]

定义 S=Σ_i x_ix_iᵀ，T=Σ_i y_ix_iᵀ，则

\[
W^\star=(T+\lambda W_0)(S+\lambda I)^{-1}.
\]

同一个表示、目标、单位、先验和版本合同下，不相交分片的 S/T 直接相加等于集中统计，正则先验只加入一次。现有 HeadLearningContractV1 已绑定 encoder、feature schema、normalization、target units、objective、prior、generation 和 action IDs；精确去重与明确 action permutation 也已有接口。不同合同不能静默合并。依据：[native 合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-neuron/src/head_learning_contract.rs)、[既有 QR 摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/tools/parameter_field/MERGEABLE_READOUT.md)。

实际应解线性系统或使用 QR/SVD。标准 RLS 在固定目标下与批量解等价，不需反向穿过 encoder。直接平均本地权重一般错误：两个标量样本 (1,1)、(10,0)，λ=1、先验0，本地解1/2和0，平均1/4，正确全局解1/102；重复先验则错成1/103。

完整数据损失还需要逐动作常数项 c_a=Σ_i y_{i,a}²：

\[
L(W)=\operatorname{tr}(WSW^\top)-2\operatorname{tr}(WT^\top)+\sum_a c_a.
\]

原始特征为零、增广偏置坐标恒为1的两个样本，目标(+1,−1)与(0,0)的 Gram/RHS 相同，最小残差却为2与0。本轮 native 补丁补齐这项；Q24 单位权重、最多2¹⁶行、每目标绝对值≤8×2²⁴时，每动作能量≤2⁷⁰，i128足够累积。它不是所有后续权重乘法的自动溢出证明。

保护旧 key K₀ 时，令 N 为 K₀ᵀ 零空间正交基，将编辑限制为 Δ=ZNᵀ，即 ΔK₀=0。当旧 key 满行秩，可塑空间耗尽，完全保留要求下只能零修改。表示缺失也无法靠 readout 补足。encoder 变化后，旧 key 保护范围和统计量含义都要重建；只有明确线性传输等特殊结构能直接搬运旧摘要。

Q、reset 或 NDU 的目标依赖策略时，上式只求一个固定快照的回归子问题，不等于整个策略迭代已经收敛。完整公式、RLS 推导和反例见 [权重编辑研究附件](appendices/weight_editing_review.md)。

### 固定策略的无 BP critic：进一步明确了可用合同

经典 LSTD 提供另一条具体路径。对固定策略转移 P、0≤γ<1、stationary 分布 d、D=diag(d) 和 C=ΦᵀDΦ≻0，定义 A=ΦᵀD(I−γP)Φ。Jensen 与 stationarity 给出 ||Px||D≤||x||D，进而

\[
\frac{A+A^T}{2}\succeq(1-\gamma)C\succ0.
\]

因此固定策略的投影 Bellman 方程可直接求解。分片统计为 Σφ(φ−γφ′)ᵀ 和 Σφr；它们可以相加，但前者一般不对称，不能静默复用现有监督 Gram，亦不同于普通 Bellman-residual least squares。

本轮精确核对一个 off-policy 反例：P=[[0,1],[0,1]]，D=diag(0.99,0.01)，Φ=(1,2)ᵀ，γ=0.9，投影迭代增益909/515>1。该 D 非 stationary，所以不满足定理；其直接线性方程仍有唯一解。这个反例只否定“γ<1就自动收缩”，不否定所有 off-policy 解。

固定 f7/cd0 的 codex-rs 源码中，Bellman train 目前是 target builder/兼容别名，另有 tabular target 均值和完整状态 moment-NDU backup；未发现明确的 LSTD 接口。以上合同也不自动适用于非线性 NDU、actor、混合用户策略或变化 encoder。完整源码核查与推导见 [固定策略审查](research/lstd_review/fixed_policy_review.md)；经典来源为 [Bradtke 与 Barto，Machine Learning 1996](https://all.cs.umass.edu/pubs/1995_96/bradtke_b_ML96.pdf)。

## 五、最新权重编辑成果如何解释

官方实现确认 ROME 的 compute_v、MEMIT 和 AlphaEdit 的 compute_z 在目标向量构造中使用 Adam/backward。最终权重写入的闭式解不代表整条编辑流程没有 BP。MALMEN、GRACE、WISE 也有各自训练或梯度步骤，完整成本应计入。已核一手实现与引用见 [文献审查](appendices/weight_editing_review.md)。

| 一手来源 | 核对结果 | 对 Hepta 的意义 |
| --- | --- | --- |
| [Sparks of WSP](https://rikiyat.github.io/blog/weight-space-programming/) | 某 Qwen 小模型通过少量权重修改大幅改善循环；Gemma 小模型对照改善很小 | 优势依赖模型与故障，必须加生成修复对照 |
| [WeightCode](https://arxiv.org/abs/2611.25476) | 从规则/少量演示生成可复用权重程序，安装新计算 | 不能断言 WSP 只能修旧能力；结构化计算安装值得推进 |
| [SELFWRITE](https://arxiv.org/abs/2611.29513) | 五代自写低秩编辑有有限测试改进 | 支持有限递归编辑探索，不证明无限 RSI |
| [ALTER](https://arxiv.org/abs/2612.16706) | 先梯度 LoRA 学新任务，再无梯度编辑缓解遗忘 | 表示学习与编辑可以互补 |
| [When Agents Can Rewrite Model Weights，v2](https://arxiv.org/abs/2612.44245) | 48个匹配会话；重试截断响应可解释部分既有提升 | 同预算比较解码、重试和 harness 修复 |
| [MapWSP](https://arxiv.org/abs/2612.45923) | 困惑度改善未可靠迁移，四个编辑中三个准确率下降 | 代理分数改善不能替代跨任务效果 |

近期条目按作者报告处理，本轮没有独立复现这些完整大模型实验。Hepta 应分别测量解析估计、程序安装/修复、一般表示学习和长期控制，不用一种任务的结果为其他类别关单。

普通 RLS 每样本一般需要 O(d²+pd) 工作和存储；线性层 SGD 每样本可为 O(pd)。解析解可能减少迭代与反向存储，但单步并不自动更便宜。encoder 前向、编辑规划、保护空间维护和全部失败尝试同样要计成本。

## 六、本轮64组数学控制

两种分布各32种子，6客户端、24维特征、3输出、672条训练记录、2,048条合成评估输入。第二分布特意让各客户端仅观察不同特征子块，是异质性反例，不是对所有联邦学习方法的排名。

| 指标 | 实际结果 |
| --- | ---: |
| 合并统计与集中批量解最大差 | 1.5543e−15 |
| 在线 RLS 与批量解最大差 | 1.4433e−15 |
| 给定保护 key 最大变化 | 4.164e−16 |
| 16维全部保护后 | 编辑为0，相对新编辑残差1 |
| 仿射特征拟合 XOR-sign | MSE 1.0 |
| 加乘积特征后的同一问题 | MSE 6.25e−18 |

| 分布 | 合并统计求解平均测试 MSE | 本地权重平均 | 按样本数平均权重 |
| --- | ---: | ---: | ---: |
| IID | 4.0239e−6 | 4.0918e−5 | 9.4012e−6 |
| 分离特征支撑 | 4.0288e−5 | 0.69380 | 0.71085 |

这是标准 NumPy float64 数学 oracle，不是新算法。native Q24 由独立 Rust 测试验证。本节没有运行 BP、网络或真实用户训练。全部种子与验收条件保存在 JSON 中，移除不符合仓库风格的 future import 后根线程重新运行，7项验收仍全部通过。

![固定特征合并与保护空间](research/Hepta_Cell_Editing_Controls_20261231.svg)

## 七、高效 Neural Circuit 与组织形成

每条边需要明确表示版本、端口维度/单位、事件时序、reset 规则、可用状态、拒答语义、成本与副作用权限。向量长度相等不能代表语义一致。

已有原生 router 与 typed graph 可以作为执行层。高频耦合边优先本地，远程边使用稀疏事件或批量统计；路由器应能拒答、回退和记录因果引用。专家划分与新边应由实际任务误差和成本决定，不能以增加 Cell 数或连接数本身当作进步。依据：[CellCircuitRoutePolicyV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-intelligence/src/cell_circuit_route.rs)、[typed circuit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-automation/src/circuit_v2.rs)。

循环连接需要额外稳定性条件。若非负影响界 G(t) 对所有允许图都满足同一个正权重向量 v 与常数 q<1：

\[
G(t)v\le qv,\qquad v>0,
\]

则相应加权无穷范数给出共同收缩界。仓库既有 gain_bounds 进一步要求有界延迟 D、滑动窗口 B 内每坐标更新，以及有界扰动 R，得到以 B+D 分块收缩至 R/(1−q) 的包络。各图单独谱半径<1 不足以保证任意切换稳定；已有测试保留反例。本轮 11/11 单元测试通过，未重新执行完整 qualify panel。条件稳定也不等于任务正确。依据：[gain_bounds](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/tools/hcsn/cell_graph_20261229/gain_bounds.py)。

这些增益界必须覆盖真实Cell的允许状态。reset阈值可能不连续；有限样本上的经验增益不能自动成为全域上界。

组织形成应具体化为可撤销的建边、分裂、重复子图提取、低贡献边移除与保性能压缩。持续的误差集中且已有专家无法低成本覆盖，可以触发一个 Cell 拆分候选；独立任务确认新增效用和旧能力保留之后，再由 owner 更新路由。固定图、随机图、学习图需要在相同任务和总预算下比较，记录真实时延、通信和失败成本。

共享表示下的可加统计可以支持并发学习；不同策略、异构 encoder、不同单位和不同目标的统计不能直接混在一起。来源增加只有带来新的可靠信息且系统能表示和利用它时，才可能形成质量增长。

### 复用七族，按任务决定可塑结构

| 族 | 主要任务 | 优先更新对象 | 验证重点 |
| --- | --- | --- | --- |
| Perception | 多模态与工具状态表示 | adapter、schema projection、必要时stem | 区分度、漂移与下游迁移 |
| Memory | 检索/写入/遗忘 | key/value、索引和写门 | 冲突、过期、回放、权限 |
| Prediction | 状态/失败/首达预测 | 解析状态参数与局部读出 | 校准、时间和reset语义 |
| Control | continuation value、NDU与预算 | 固定目标epoch下的Q/value模块 | 长期结果、目标变化、费用 |
| Action | 工具选择/参数/技能 | 策略head和程序块 | 真实协议与环境成功 |
| Verification | outcome和保留评价 | 校准器与评价规则 | 与编辑器隔离、泄漏与去重 |
| Learning | 编辑、分化与压缩 | 结构化编辑程序和资源分配 | 独立验收和失败回滚 |

不必预先固定一个永久最优的细胞种数。共同stem按版本稳定，局部plastic blocks可并发学习，再经较慢的压缩或表示迁移吸收知识。旧统计在新表示中的含义必须重新建立。HCSN的状态/首达/reset归纳偏置适合哪些具体任务，由实际比较决定。

## 八、Proof-of-Useful-Work 与规模收益

服务完成、能力改进和工作资格是不同判断。按合同完成评估的 NoUpdate 也可能获得基础服务费；额外改进奖励必须依赖冻结的未来对照、旧能力保护和成本。执行算子正确、生成新权重、退出码为零或重复投票，都不足以直接证明新增有用能力。Chain 原始学习 join 对完整 PoN-funded evolution cycle 仍记录 HOLD_NO_GO；采用与结算必须由各自当前 owner 确认。依据：[学习 join](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/specs/pon/CELL_LEARNING_ITERATION_JOIN_V2.md)。

可以把配对净收益写成

\[
D_j=U_j(candidate)-U_j(baseline)-\beta\Delta C_j.
\]

当 D 在 [a,b] 中且独立性等前提成立，针对固定采样分布平均期望净收益，一次确认的一侧 Hoeffding 下界为

\[
\bar D-(b-a)\sqrt{\log(1/\alpha)/(2n)}.
\]

反复自适应尝试、重复看同一保留集、复制轨迹时，不能照用同一 n 和 alpha。持续风险账本应保存暴露、来源分量、依赖、失败和预算。不同 ID 不证明独立用户；记录摘要不能证明老师标签真实。

完整成本包含 teacher/工具结果、encoder 前向、编辑规划、失败候选、统计/子空间维护、验证、CPU/GPU、存储、网络、部署和后继服务。只测冷进程 CPU 不足以证明净收益。现有 Chain 已区分这些对象，但本地账本和有限 source 配置尚无真正多 operator 全生命周期证据。依据：[工作边界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/specs/pon/HEPTA_OPERATING_BOUNDARIES_V1.md)、[来源与效用](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8ec1f0edb1258f0a66386e58aba0ddc1a3df585c/scripts/dev_clustered_usefulness.py)。

更多用户可能增加独立经验，也会增加重复、相关性、冲突与验证成本。HeadLearningContractV1/HeadStatisticsV1 最大64维输入、16动作的 Gram/RHS 为84,240字节，目标能量最多加256字节；65,536个 Digest32 裸 ID 另需2MiB，集合和来源元数据还有开销。既有宽词表 QR 摘要约51.6MB。应实测网络和有效覆盖，不能声称摘要所有部分均与样本数无关。

轨迹学习应获取可观察功能和技能，而非假设唯一还原老师权重。可逆 A 给出 Wφ(x)=(WA⁻¹)(Aφ(x))，内部坐标不唯一；有限轨迹以外更有未识别行为。缺失知识、隐藏状态和反事实动作效果需要额外覆盖。

新的 foundation model 需要在断开原老师的推理中处理跨来源、跨工具族、跨时间和未见组合任务，保留旧能力，学习新表示，并具有扣除通信/验证/路由成本后的规模收益。专家并列和教师蒸馏可以是中间形态，最终称谓由能力证据决定。

## 九、HIA 的作用与实现优先级

HIA 适合统一端口 ABI、确定性数值、资源预算、机器身份、版本切换和回滚。优先对象是矩统计、稳定 QR/Cholesky、低秩投影、范围/范数检查、候选编码、状态迁移及路由核。解析结构使这些对象更容易检查与编译，但不会自行产生监督信号或解决表示缺失。

当前不能把所有 HIA 能力一概记为未执行。新 fixed-gain CMOV 已有 scalar refinement 与冻结 workload 的真实 native 调用：798次返回和226次 abort probes。它也明确 adopted=false、outcome=unchanged、net_optimization_benefit_proved=false。Q24 field/phase、borrowed-buffer 与该 scalar 候选的资格范围不同。

本轮目标能量补丁属于现有 Rust 模块，不冒称 HIA 重写完成。迁移应保留同语义参考和失败门，测完整消费者路径，再决定采用；单算术核速度不足以推断训练框架整体优势。依据：[HIA CMOV 原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/research/cell_system_review_20261229/continuation_7ecbb/graph_gain/hia_fixed_gain_cmov/README.md)。

## 十、剩余 blocker 与关闭条件

| 优先级 | 项目 | 当前状态 | 验收出口 |
| --- | --- | --- | --- |
| P0 | 绝对目标常数项 | 已修复，native验证通过 | 下游需要时版本化导出 |
| P0 | V2 native未执行 | 本轮21/21、0skip | 固定双仓来源与完整原件；原路径绑定的独立读回通过 |
| P0 | checkpoint错误分类 | 原失败复现，修复后88/88 | 最终集成提交通过必需CI |
| P0 | 最新能力散落分支 | 仍存在 | 明确依赖、保护规则和必需CI下整合 |
| P1 | 正文到候选生成 | 原V2未自带trainer；本轮受控QR正文→求解→candidate→重跑与冷评价接线已完成 | 普通入口、真实用户轨迹及owner采用仍需独立接入验收 |
| P1 | 外部Agent/MCP adapter | qualification sink不能承担 | 真实授权任务、outcome、分区、普通入口 |
| P1 | 多用户/多operator | 同机冷进程不能代替 | 当前权限、独立保管、撤销、采用、后继使用 |
| P1 | 跨来源/类别净效用 | 原SmolLM面板无动作提升 | 冻结校准、未来交叉任务、保留、全成本 |
| P1 | Circuit自组织质量 | 执行器与条件稳定界已有 | 固定图/随机图/学习图同预算与真实时延 |
| P2 | 全面替代BP | 尚无充分证据 | 同数据/表示/容量/质量和全部成本多类比较 |
| P2 | 新foundation能力 | 尚未成立 | 教师断开、跨域泛化、长期保留、有效规模曲线 |

每行需要不同证据。算子正确、文件读回成功、模型更有用、参与者独立和实际结算完成，不能彼此替代。

## 十一、本轮追加实验与发布

### 本地解析训练候选

新增162行研究桥接，复用既有 mergeable_readout.leaf/recover，冻结 rcond=1e−12、centered one-hot 目标；该 solver 没有 ridge 参数，action-common 和不可观测特征分量保留父 prior。目标是明确的监督分数，不是 teacher logits。

仅将8行 training、parent 和 spec 传入 trainer。实际 QR/SVD 求解后，以 nearest-even 转 Q24，越界拒绝；更新 action 权重及其 bias，保留 value/uncertainty 两行及各自 bias、abstain threshold。两个独立进程产生相同 candidate 及数值映射字节，源码与冻结输入前后 hash 一致。另一个真实求解样例在系数范围门被拒绝，没有发布 candidate。

原 V2 随后完成三个冷进程和独立读回：future 父模型3/6→候选6/6，retention 回退0，Selection 后 next-use4/4。parent-next-use 本轮未另执行，保留 null。候选 SHA256 为 88d614e71455946a9a57286d303b15d2a15c6773f125f348ec4b0fc0ef6111af。

这是合成两类、固定特征、同 operator 的功能链路。原 training_lineage_verified、独立用户、当前采用权限、奖励与生产 flags 仍 false。evaluation_partitions_read=false 描述此次固定程序和输入范围，不是任意第三方 trainer 权限隔离或完整历史证明。

完整共同原件 ZIP：107项、738,852字节，SHA256 b847d875b21a946101ea78ed5631919aa10efe9b1f229fe5dc15ece201c2dfb5；包括两次 trainer、真实越界失败、五分区、ELF 与三冷执行。源码和参数说明见 [训练桥接](research/trainer_bridge/README.md)。

### 同目标 BP 成本对照

直接复用仓库既有 frozen_readout_rls_20261222/run.py 和原始归档，原归档 SHA256 为 68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f。256行、8个固定特征加 bias、10输出，float64、λ=1、原90参数 prior、bias 也正则。原 one-hot sum-SSE 目标保持不变，没有与 centered-score 桥接目标混用。

新增 HIPS Autograd 1.8.0 的真实 reverse-mode 梯度和库 SGD/Adam；SGD 步长由训练 Gram 最大特征值确定，成本计入；Adam 预定步长0.01。四方法各运行3个新Python进程，轮换次序，BLAS/OpenMP线程环境变量设为1，不清空操作系统页缓存，全部12次保留。SGD/Adam 按预定归一化正规方程残差阈值1e−8停止；Batch/RLS 是直接求解与单遍更新，保留原协议的1e−10最终验收阈值，不能说四方法使用相同停止规则。没有超参数搜索。SGD 为4050次更新/4054次梯度，Adam 为8625/8629，四者最终目标都接近共同参考 J*=741.8556895744197。

| 方法 | 更新窗口wall中位数 | 完整新进程wall中位数 |
| --- | ---: | ---: |
| 原batch least squares | 0.461 ms | 142.9 ms |
| 原在线RLS | 1.972 ms | 134.4 ms |
| Autograd SGD | 424.670 ms | 573.6 ms |
| Autograd Adam | 941.716 ms | 1089.1 ms |

**四方法都降低了同一平方目标，也都降低了任务质量。** J 从34976.64降到741.86，历史开发集准确率从1135/1495=75.92%降为1019/1495=68.16%，CE 从0.88316升到1.84629。这个已经曝光的历史开发集只在拟合结束后作诊断，不是新的独立泛化证据。

因此，这个小型固定表示问题支持解析求解的成本优势，同时暴露局部平方目标与实际有用能力的分离。不能据此奖励 PoUW，也不能外推到表示训练、GPU、端到端 Agent 或 foundation model。完整进程 wall 包含导入、归档读取、最终验证与诊断；没有测完整子进程 CPU，已有 worker CPU 与更新窗口另记。Batch 最终验证复用自身解，其他方法额外调用参考解，成本单列并包含在完整进程 wall 中。共享 CPU 及3次重复也限制性能估计精度。

![同目标成本与任务质量](research/Hepta_Readout_Cost_and_Quality_20261231.svg)

完整协议、所有原始运行和实现见 [成本对照报告](research/frozen_readout_autodiff_cost/AUTODIFF_COST_REVIEW.md)。

### GitHub 发布回执

<!-- PUBLICATION_RECEIPTS_BEGIN -->

以下Hepta提交均由ProfHepta正常发布，并回读远端分支确认。分支为feature/hepta-decentral-learning-20261231-ed6d。

| 内容 | 已确认提交 |
| --- | --- |
| 原生目标能量修复 | [65e8aea640f2a9ea0a8ed3cc47fe1255e8dd7804](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/65e8aea640f2a9ea0a8ed3cc47fe1255e8dd7804) |
| 数学推导、64组控制及400项回归证据 | [c11e5a31c51f688de59a91bc46a6e7c8e63283ce](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c11e5a31c51f688de59a91bc46a6e7c8e63283ce) |
| 正文到QR候选再到原生消费 | [ea8dfede54de185a02de4a142547855f3b6158b3](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ea8dfede54de185a02de4a142547855f3b6158b3) |
| 真实Autograd同目标成本与退化结果 | [9d0f386f4cfa63ba74c176f9fefca8fb11240162](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9d0f386f4cfa63ba74c176f9fefca8fb11240162) |

当前整理截面：Chain checkpoint补丁正在以C27为父进行合规来源延续，尚未将该后继提交记为已发布；原8ec基线的88项回归与当前整合分别记账。首轮Chain发布因分支已前进而在写对象前停止。另两次网络/配额失败也保留原回执，没有改记成功。

<!-- PUBLICATION_RECEIPTS_END -->

### 原件与复现

原综合报告所在临时目录在环境恢复后丢失。本稿根据前次已读取的正文、存续附录和原始结果整理恢复，并纳入最终核对；不声称与旧报告逐字或同SHA256。原实验没有因此重跑，原始证据以冻结输入、源码身份、日志及回执为准。恢复及后继修订分别记录。

三项 native 原测试启用原有保留目录选项，留存请求、真实 ELF、source manifest、owned wait4、COMPLETION 和读回。原件 ZIP 为194项、2,066,026字节，SHA256 326fa40807168faaee1d4aa309f307f25087fec0e486d34519a2f3cef4351b9f；18项非 native 小测试按原实现清理临时目录。V2 读回绑定原输出目录，归档解压到任意新目录不意味着直接可读回；重定位必须处理原目录布局和路径绑定。原失败和未采用结果与成功回执同时保留。

附录：

- [Hepta逐模块审计](appendices/hepta_audit.md)
- [Chain逐模块审计](appendices/chain_audit.md)
- [文献、解析推导与数学对照](appendices/weight_editing_review.md)

本报告不把测试时长、等待配额时间或长计算任务记作完成20小时持续研究，不声明全部科研和产品 blocker 已关闭。
