# HIA product / rewrite：固定提交的数值能力与调用链补充审计

## 结论及复核范围

**“当前 main 没有 hia 目录”不能推出“整个 Hepta 项目没有 HIA 原生学习或时序算子”。** HIA product 已有三因子可塑性、时序信用、稀疏神经状态转移及 Q12 两层记忆网络计算；rewrite 另有记忆候选准入、完整有界 NDU 偏好迭代及聚合。它们包含实际 HIA 算术程序和有条件编译的 Rust 调用路径，不宜统称为 typed wrapper。另一方面，源码存在、Cargo 路由成立、历史通过和当前安装产品验收是不同证据层次。

本次补充只读固定提交：

| 研究面 | 完整提交 | HIA 树条目 | 清单纯模块 | 清单角色 | 平台组件 |
|---|---|---:|---:|---|---:|
| product | `e20ab931d1ebe5c4facf218a1e08df998b90c58c` | 783 | 83 | 78 个 `current_opt_in_production`，5 个 `retained_oracle_only` | 1 个 `fd_transfer` |
| rewrite | `0f3d844e0a8caa475af0a57076681a194d5a02e7` | 685 | 79 | 76 个 `current_opt_in_production`，3 个 `retained_oracle_only` | 1 个 `fd_transfer` |

清单的角色名是作者声明的使用范围，不代表本复核新执行了这些当前生产模块测试。两份 README 均明确禁止将历史通过直接转移成当前树资格。[P0]、[P1]、[R0]、[R1]

具体复核包含：64 份选读源码、Cargo 文件、合同及文档的 Git blob / SHA-256 内容校验；两棵未截断 HIA 子树的元数据比对；162 条模块 blob 声明与树的逐项一致性；两个固定 head 的 README / 模块清单再次按 ref 读取；关键调用路径的人工阅读；7 个选读 HIA 程序的内部函数引用检查。**并未逐行读完两棵树所有文件、重编译整个分支、执行原生 ABI 矩阵或验证部署默认值。** 没有修改两个分支，没有新训练或确认样本，没有原生调用。

`SOURCE_VERIFICATION.json` 保存逐文件 pin、工具链、范围和唯一具体构建发现。`VERIFY_ATTEMPT_1.json` 保留本次只读检查命令及首次退出码 0；`verify_branch_sources.py` 只解析源码和清单，不导入目标项目代码。

## 两条分支不是简单的包含关系

两者共用 66 个模块名；product 独有 17 个，rewrite 独有 13 个。完整差异列于机器记录，关键差别如下：

| 差异 | product | rewrite |
|---|---|---|
| 可塑性与信用 | `neuron_plasticity`、`neuron_temporal_credit` | 本固定清单未包含这两个模块 |
| Q12 记忆计算 | 实际路径为 dot → clip → logits 三阶段；一调用版仅保留作 oracle | 实际路径仍使用一调用版 `memory_cell_q12` |
| 学习事件与生命周期 | 多个 learning-ledger、prompt / agent-run、artifact-registry 纯决策迁移 | 使用另一组 ledger / artifact / timestamp 等迁移 |
| 记忆检索 | 已有共同的 recall-rank 等模块 | 额外含 candidate-admission、legacy recall-decision、learned-order / revalidation |
| NDU | Pareto 与 scalarization；历史 `ndu_fixed` 仅 oracle，生产乘法走 `types_fixed` | 额外含完整 preference 迭代与 aggregation |

两份工具链也不同：product 固定 Hepta 编译器 `ef784f65c50bcc3c72ffffbb715caadcf0f96b44`、bootstrap SHA `8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a`；rewrite 固定 `dc7c2d68440cc030426054e19665b6f20a85290a`、bootstrap SHA `515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a`。两者支持的 native link 目标均声明为 Linux x86-64 GNU，borrowed buffer 上限均为 1 MiB。

本轮新 LMS / backward-Euler 研究内核采用的编译器和 bootstrap 与上述 product pin 相同。这证明工具来源可对齐，**不意味着各库的算法、ABI、舍入、状态或资格可以互换**。每个算子仍须绑定独立源码、二进制、数值 profile 和状态格式。

## 已有的真实数值能力

| 能力 | HIA 实际执行内容 | 已核调用边界 | 尚不能据此推出 |
|---|---|---|---|
| 稀疏状态 | `neuron_sparse` 的抑制、时间递推、稳定 top-k、活动度、自适应阈值、eligibility 与 L1 投影 | `sparse_tick` 在 `hia-native` 下调用 `native::compute`；Agentd `collect_neural_signal` 实际调用 `sparse_tick` 并使用回执 | 该入口本身不是持久状态提交；原 owner / journal 责任不能从原生算子成功中推导 |
| 三因子可塑性 | eligibility 历史累积 / 均值、投影点积、两阶段 Q24 乘法、每组裁剪及全局 L1 投影 | `accumulate_plasticity` 调用 `plasticity_native`，后者真实调用 HIA bridge | 输出是充分统计量 / 参数组 delta，不读取或写入已选参数工件；不是自动完成评价、采纳或元改进 |
| 时序信用 | lag 衰减幂、四种信用 arm、Q24 反馈累积、最终组 / 全局投影 | `accumulate_temporal_credit_q24` 的 native accumulator；Agentd 有 `ObjectiveStart → objective_frozen_credit::propose` | Agentd 路径要求额外 `frozen-credit-preview`；默认拒绝提供的 preview batch；该预览不赋予 writer / adoption 权限 |
| 连续时钟信用工具 | 同模块内 Q48 衰减、全 i64 reward 加权、一次最终舍入的 blend、full-u64 到期比较 | 合同明确为公开 `real_time_credit` library / shadow 路径 | 合同声明没有其真实产品 caller；不能把 Agentd frozen preview 当成该实时 API 已部署 |
| 参数记忆前向 | int16/Q12 两层计算、hard-tanh、带符号 logits 和 bit readout | product 的 `MemoryCellModelPortV1::execute` 实际调用 dot / clip / logits；公开共享切片 `predict_q12` 另做必要输入复制 | `memory_model.rs` 明确无 forecasting head，prediction 为零；也没有由此证明在线训练、语义记忆巩固或遗忘解决 |
| 记忆候选准入 | 已有 Q32 候选集合的 score / OOD 纳入掩码 | rewrite `recall_with_engram → admit_entries → candidate_admission_native::admit` | scores、身份、排序、graph settling、观察和发布仍由宿主实现；不能把整个 engram 网络计为 HIA 原生 |
| NDU 决策 | product 的 Pareto frontier、weighted scalarization；rewrite 的有界 damped preference 迭代、投影、残差、收敛 / 耗尽和聚合 | 实际 `evaluate_candidates_with_policy` / `solve_preference_target` 条件路径及 native bridge 调用 | 确定性选择算术不是通用规划能力或递归智能提高的实验证明 |

关键源码与合同见 [P2]—[P7]、[R2]—[R4]。选读 HIA 程序中，实际整数运算和 buffer store 位于 HIA 内部，命名 call 都解析到同一 HIA 源文件内的函数；这与仅在 Rust / Python 中计算结果后传进一个包装层有实质区别。此检查是源码结构复核，不代替所选编译器的当前机器码资格。

三因子合同的主要边界是 Q24、history ≤ 1024、eligibility 维度 ≤ 256、modulator 维度 ≤ 8、组数 ≤ 256、eligibility L1 ≤ 4Q；合同给出最大中间量 `2^52`。其乘法采用 ties-to-even，均值及全局 L1 除法向零。时序信用还固定了 decay 的运算顺序及 full-width 整数实现。[P2]、[P3] 这些约定与本轮新 LMS / BE 的 half-ties-toward-positive 不能混写为一个“Q24 舍入规则”。

本次所核算子采用固定点与整数；这不是对整个 Hepta 语言是否支持浮点的全面断言。现有 Python FP64 MEM / GRU 研究模型若迁到 HIA，必须独立确定数值范围、量化、优化器及状态语义，不能仅因网络角色同名就认定已原生化。

另外，Agentd 的学习 producer / proposal owner 源码存在，但选读的 `generator_v3.rs` 仍在其自己的宿主算法中构造候选。**“Cargo 依赖转发到 HIA”不自动证明每条上层学习业务都实际调用 `neuron_plasticity`。** 本复核确认了该公开函数的 native 分支，以及上表两个具体 Agentd 神经 / frozen-credit 调用；没有宣称完成全仓每个调用者的运行时覆盖。

## 对“两个干细胞模板、七类角色”的修正映射

建议保留“公共 cell 契约 + 共享表征上的 head / adapter + 私有时间状态 kernel”作为第一批模板，不把 HIA 模块数量等同于细胞类型数量。现有 Rust 已提供 `SharedEncoderDriver`、一次 forward 共享特征、Q24 模态投影与缺失模态 mask；`continuous_time.rs` 则明确只是区间计划，不能把时钟协议误计为数值求解器。[P8]、[P10]、[P11]

| 角色 | 本补充发现的可复用基础 | 下一切片必须补的证据或接线 |
|---|---|---|
| PERC | SharedEncoder seam 与有界 Q24 模态 affine projector | 原始文本 / 图像 / 音频实际 encoder driver、预处理与下游任务；已编码向量投影不等于多模态感知完成 |
| MEM | 原生 Q12 参数记忆前向、检索 / 候选准入 / rank 模块 | 同一版本语义下的写入、巩固、检索、过期及旧任务保留；冻结 artifact 推理与可塑学习分别验收 |
| PRED | 原生 sparse 时序递推、HCSN 时间契约；本轮另有独立 BE 研究 profile | 针对明确预测目标的训练与确认；区分 sparse、实时 credit decay、BE 状态三个不同机制，补 Rust owner 的精确恢复与当前资格 |
| CTRL | 原生 Pareto、scalarization；rewrite preference / aggregation | 对真实候选与任务效用的规划质量、成本和错误决策评价；确定性内核继续复用 |
| VERIFY | 宿主 admission / identity / receipt / revision 契约及部分原生纯决策 | 独立评价数据、误接受 / 误拒绝与置信度表现；数值正确性不能替代语义判断质量 |
| ACT | `fd_transfer` 为有范围的真实平台组件；其他既有 effect owner | 工具或动作任务的效果回执与恢复；FD exact transfer 不代表完整执行系统已迁到 HIA |
| LEARN | native 三因子统计、时序信用算子，宿主候选及独立评价框架 | 将真实数据来源、共同训练目标、状态、预算、候选与采纳贯通；比较同预算 SGD / BPTT / replay，而非再宣布“还没有任何原生局部更新” |

这使架构判断更具体：基础并非从零开始，也不支持为了仿生外观而全面重写。优先为现有数值 profile 建立统一但不丢语义的 registry：计算模板、功能角色、定点格式 / 舍入、clock、训练规则、状态版本、实现与二进制身份分别登记。稳定 owner / journal 保留职责；候选必须通过当前独立评价才进入部署版本。

七类职责不要求七套互不相关的基础模型；同一种学习模板可以实例化多个角色，一个角色也可能组合多个确定性服务。已有 native 算子显著缩短实现距离，但没有提供“自动分化优于普通条件模型”或“真正 RSI 已成立”的新质量证据。

## 一个具体且范围有限的构建发现

product 的 `codex-rs/utils/hia-native/Cargo.toml` 定义 `neuron-temporal-credit = ["hia-native"]`；同目录 `src/neuron_temporal_credit.rs` 使用 `crate::borrowed`。但是 `src/lib.rs` 中控制 `mod borrowed` 的 `cfg(any(...))` 列表遗漏 `neuron-temporal-credit`。[P9]

按源码计算，单独启用该 bridge feature 的闭包只有 `neuron-temporal-credit` 与 `hia-native`，均不满足 borrowed 的 cfg；时间信用模块却会被启用并引用它。这是**隔离 feature 组合的编译依赖遗漏**。本轮没有执行该 Cargo 组合构建，结论明确限定为静态条件编译分析。

正常 `codex-hepta-neuron/hia-native` 同时启用 sparse、plasticity 和 memory 等其他 feature，能使 borrowed 被编译，因此这个发现没有证明正常组合路线损坏。最小修复应是另立 reviewable 变更补齐 borrowed 的 cfg 项，然后用源 pin 一致的已建库检验单 feature 构建与现有 Neuron 组合构建。本复核按指令保持两个 HIA head 不变，没有把待修项标为已关闭。

## 应继续关闭的边界

1. 先选定 product / rewrite 的实际集成基线，逐项合并需要的 module / caller / feature / compiler 契约；不要将两个清单相加当作同一已安装产品。
2. 为选中的调用链运行当前编译器、ABI、当前 Rust consumer、状态恢复及部署资格，分别记录；历史 test 源和 README 数字不计当前新通过。
3. 将本轮研究中的 Python owner 功能证据与 Rust 产品 owner 的证据分开。已有 Rust cell / journal / proposal 代码不应被忽略，也不能由一个 Python 冷恢复夹具自动证明它们已完成相同接线。
4. LEARN 的首要方法问题已从“有没有整数可塑性”变成“这些更新是否对应所声明目标、在延迟反馈与新任务上产生可复现净提升、并能在精确版本和成本下采纳”。这需要正式数据和公平基线，不能从生物学名称或算子数量得到答案。

## 固定提交源码链接

[P0]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/hia/README.md
[P1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/hia/joint_module_roles.json
[R0]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0f3d844e0a8caa475af0a57076681a194d5a02e7/hia/README.md
[R1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0f3d844e0a8caa475af0a57076681a194d5a02e7/hia/joint_module_roles.json
[P2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/hia/neuron_plasticity.contract.json
[P3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/hia/neuron_temporal_credit.contract.json
[P4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/codex-rs/hepta-agentd/src/intelligence_product.rs
[P5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/codex-rs/hepta-neuron/src/memory_model_native.rs
[P6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/codex-rs/hepta-agentd/src/objective_runtime.rs
[P7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/codex-rs/hepta-neuron/src/plasticity_native.rs
[R2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0f3d844e0a8caa475af0a57076681a194d5a02e7/codex-rs/hepta-memory-retrieval/src/engram.rs
[R3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0f3d844e0a8caa475af0a57076681a194d5a02e7/codex-rs/hepta-ndu/src/preference_native.rs
[R4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0f3d844e0a8caa475af0a57076681a194d5a02e7/codex-rs/hepta-memory-retrieval/src/candidate_admission_native.rs
[P8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/codex-rs/hepta-neuron/src/shared_encoder.rs
[P9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/codex-rs/utils/hia-native/src/lib.rs
[P10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/codex-rs/hepta-neuron/src/multimodal_stem.rs
[P11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e20ab931d1ebe5c4facf218a1e08df998b90c58c/codex-rs/hepta-neuron/src/continuous_time.rs

所有链接都绑定完整提交；逐文件的完整 blob / SHA-256 和本地副本可见 `SOURCE_VERIFICATION.json` 及 `source/`。
