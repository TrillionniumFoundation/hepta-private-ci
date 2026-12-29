# 去中心化 Cell 学习、Neural Circuit 与有用工作研究

日期：2026-12-28。本文固定审计源码、数学适用范围和实际运行结果；源码清单见 `inventory/`，详细推导见 [METHOD.md](METHOD.md)，机器可读状态见 [BLOCKERS.json](BLOCKERS.json)，已推送阶段与最终代码回读见 [DELIVERY.json](DELIVERY.json)。

## 1. 结论与本轮交付

**可以构造去中心化的、从可观察 Agent/MCP 轨迹学习的 Cell 系统。当前最有依据的路径，是共享语义坐标下的局部算子学习、稀疏 Circuit 组合和独立任务效用评价。** 固定特征下的一类二次目标可以直接求解，不需要 BP；其充分统计量可以精确分布式合并。用户数增加是否带来能力增加，取决于新增信息、技能互补性、有效反馈和调度成本，不能从注册用户数推出。

本轮在固定 main 上实现了真实 `codex-hepta-neuron` 的 Q24 anchored ridge 扩展，增加精确量化残差与编辑预算检查，运行真实 Rust 测试与数值 probe，并以独立有理数程序核验。相关研究分支早已有 f64 ridge-to-CellHead 编译器、来源账本和受控 owner 使用，本轮补充审查后按已有接口处理兼容，详见 [TOPIC_BRANCH_REVIEW.md](TOPIC_BRANCH_REVIEW.md)。还完成了 20 种子的固定特征实验、10 种子的 Cell 路由/增长实验，以及 Chain 侧的多强对照净效用计量补丁。后者在所用集成基线上因原有源码发布门槛未满足，作为完整未入库补丁交付；状态见第 8 节。

基础模型级表征学习、真实多用户持续能力增长、拓扑自发形成、公开 PoUW 结算仍是开放目标。这里的实验证据不支持宣称这些目标已经完成，也不支持整个模型的 BP 已被替代。

### 固定版本与审计覆盖

| 仓库/分支 | 固定提交 | 清单 | 实际语义审查范围 |
|---|---|---:|---|
| hepta-private-ci 初始测试基线 `main` | `6f9c1d5adba582098378573a56cee66a112c15ec` | 22,563 个树条目；6,063 个远端分支头 | Cell 类型、共享编码器、编辑、统计合并、数值路由、Circuit、bound training、相关最新研究 |
| hepta-private-ci 收尾主线 | `fd0b26709f6119c099601dc180fff146183c3639` | 相对初始基线 5 个提交、40 个变动文件 | HCSN 编辑准入修复、完整 HAR 对照、Colab 回收和当前 HIA 服务能力 |
| Trillionnium-Chain `main` | `660e56ddb933c9a30740599d86ea932d07dc6f5e` | 单独识别默认分支 | 与实际开发候选的区别 |
| Trillionnium-Chain `fix/chain-rust-consolidation-v6-20261226` | `1537e4bf38af4a87c8039b297b7e465dbbd2f37c` | 42,535 个树条目；509 个远端分支头 | PoN 模块成熟度、运行启用状态、贡献/评价/奖励接口、效用计量和源码发布流程 |

清单覆盖完整固定树的路径和 Git 对象身份；另对七个相关研究分支进行提交差异和关键源码/结果复核，固定身份与边界见 [分支补充审计](TOPIC_BRANCH_REVIEW.md)。不表示执行了每个文件、逐行审阅了全部历史分支，或通过了全仓发布门槛。庞大的分支数量本身不等于功能重复或可安全删除的证据，本轮没有批量删除分支。

收尾主线的 40 个路径与本轮修改无重叠，未改变 Rust crate、依赖、工具链或 AGENTS。已将这一快照合入研究分支，保留双方内容；没有将研究分支合入 main。最终被测 Rust 字节保持不变。最新增量与上游运行证据的审阅见 [LATEST_MAIN_REVIEW.md](LATEST_MAIN_REVIEW.md)，不重复计入本轮新实验。

## 2. 最新源码已具备什么

| 部分 | 已有真实实现 | 对总体目标的含义 |
|---|---|---|
| Cell 角色 | `hepta-types/src/cell_role.rs` 有 11 个语义角色 | 七个功能族可以映射到这些类型；角色声明不等于成熟模型器官 |
| 公共坐标 | `shared_encoder.rs`、`cell_head.rs`：不可变共享特征与分离的 action/value/uncertainty heads | 为可合并局部学习提供固定坐标 |
| 数据语义 | `head_learning_contract.rs`：encoder/schema/normalization/target units/objective/prior/generation/action 绑定 | 同维数不能代替同语义；重复 sample ID 与不兼容坐标被拒绝，不保证识别重新命名的重复内容 |
| 直接权重编辑 | `weight_edit.rs`：两遍重正交 QR、最小范数 affine 编辑、冲突/秩/残差/预算检查 | 已有真实局部 BP-free 机制，本轮没有把它当作新发明 |
| 局部可塑性 | `plasticity.rs`：三因子局部 eligibility/modulator 与投影预算 | 局部学习机制；不是全模型梯度的无条件等价替代 |
| 数值 Circuit | `hepta-intelligence/src/cell_circuit_route.rs`：实际 Q24 router 与选中 child 运行 | 已有可执行组合、身份绑定和 abstention |
| 持久化 Circuit | `hepta-automation/src/circuit_v2.rs`：typed ports、顺序执行、延迟反馈、256 节点/1,024 边上限 | 已有图执行基础；拓扑怎样生长仍要学习和评估 |
| 轨迹派生训练 | `hepta-agentd/src/shared_terminal_bound_training.rs` 的真实 `train_bound → freeze → fit → revalidate → candidate` | 已实现固定终局值 profile 的训练；后续 publish/load/predict 同样有真实实现 |
| 跨 consumer 复用 | `cross_owner_terminal.rs` 保留 A 的训练来源，要求 B 的当前 Replay grant、独立评价与选择材料 | 已有不可变 Cell 的跨 consumer 使用；与多源分布式联合训练不同 |
| 候选边界 | `cell_update.rs`、`cell_split.rs` 约束版本、资源、来源和参数范围 | 候选、分裂投影、采用与奖励是不同动作 |
| PoN 组件 | M09/M10/M11/M12/M14/M16 等含 artifact、contribution、evaluation、quota/reward、consumption、training/abstain 组件 | 与去中心化学习目标有真实接口联系，但产品集成仍需贯通 |

Hepta 的 11 个角色为 Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication。此前“七类”作为 PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN 功能分组仍可使用，但不应覆盖当前类型定义。

现有 bound training 实际读取 `LedgerWriter` 与 `DatasetSnapshotReceiptV3`，验证逐 Decision/Replay 来源关系，在 freeze/fit 后重新检查当前来源，并产出真实 artifact。`hepta-bellman-operator/src/owner_terminal.rs` 的 profile 是单一 sensor、固定 action 表、同 objective/run snapshot 与经过认证的 terminal outcome，拟合每个表格单元的终局 target 均值。记录中的原始 Generator 可以不同，不能把它误说成只允许一个教师身份。现有训练、发布、加载、预测以及跨 consumer 复用是实质工程进展。

库级 `SharedTerminalRuntimeBootstrapV1` 和 typed runtime 已接通这些 owner 调用。当前 `hepta-agentd/src/main.rs` 没有装配 invocation provider、product intuition host 和 shared terminal runtime 的完整组合；受信任 Host 仍需显式提供。现有 native capture 记录 provider/model、请求/输出身份与物理完成状态，但独立 Observer 仍负责 outcome 认证。相关闭环测试使用 fixture identities/`mock-model`，本轮没有重跑这些测试；不能把这些连接测试解释成实网多教师能力增益。

Chain 的 `config/pon/module-maturity-v1.json` 记录 18 个模块、39 个 procedure；18 个模块的 `native_product_integrated` 和 `independent_accepted` 均为 false。`config/consensus-mainline.json` 的 runtime、work profile、testnet、production、release 状态也未启用。因此，组件执行证明不能替代“公开分布式训练网络已经运行”的证据。

已有 HCSN foundation 研究保存了约 0.1B、0.5B、1B 的直接赋值参数模型与数值运行记录。参数规模和有限输入的数值一致性有工程价值；它们不测量开放语言任务、多模态泛化或与现有基础模型相当的综合能力。对应源材料是 `research/hcsn_foundation_20261227/`。

main 之外的相关分支已经有四机统计合并、72 个受控 Agent 工具请求、208 次后续工具调用、来源撤回、ridge owner 冷加载和 HIA Circuit 研究，不能将这些已有结果说成尚不存在。更完整的公开工具请求复现中，成对直接解为 1,812/13,239，residual BP 为 2,845/13,239；两者目标和表示处理并非完全匹配，故不能归因于求解算法本身，但结果表明局部数值通过距完整任务能力仍有明显差距。这些是已保存分支结果的本轮审阅，不是本轮重跑的试次数。

## 3. 从其他 Agent/MCP 轨迹学习的架构

建议先建立如下有明确数据所有者和运行边界的闭环：

```mermaid
flowchart TD
  H["用户授权的 Host / Agent 适配器"] --> T["版本化可观察轨迹"]
  T --> L["本地 Cell 学习与候选"]
  T --> F["共享冻结特征与语义合同"]
  F --> L
  L --> E["独立任务与强对照评价"]
  E --> C["有预算的 Circuit 采用"]
  C --> O["实际执行与任务结果"]
  O --> T
  E --> P["有用工作记录与结算接口"]
  P --> R["跨节点候选目录"]
  R --> C
```

这张图描述目标接口，不表示每条连线已在任意第三方 Host 上部署。

### 3.1 采集的最小对象

适配器应记录 episode、用户授权范围、Host/工具/模型版本、可观察输入、动作候选与实际动作、工具参数和返回值、错误/中止、实际任务结果、成本、时间顺序和父子关系。缺失的状态必须显式标为缺失。工具名称相同而 schema、单位或副作用不同，不能并成同一动作。

MCP 是互操作协议。MCP server 通常只看得到分配给它的调用，不自动获得其他 server 的事件、用户所有上下文或教师内部状态。需要 Host 插件、显式代理层或用户提供的导出轨迹才能扩大可观察范围。采用 2026-07-28 版能力发现与版本协商，而不是假设所有 Host 支持相同扩展。

本地轨迹不应把外部文本内容当成执行权限。训练 replay 记录有副作用的动作及结果；实际购买、发信、删除等执行仍由现有权限边界决定。原始用户轨迹默认留在本地；上传充分统计量也不能自动视为匿名或无泄漏，分享粒度和保留期限须由数据合同定义。

### 3.2 多教师如何互补

不把所有教师输出无条件平均为真值。保留 teacher/task/domain/version 身份，分别学习条件策略或技能 Cell；在新任务上评价完整系统的实际结果，学习路由或选择器。对相互矛盾的动作，可以分化 Cell、上下文选择或 abstain。教师多数同意不等于事实正确，也不等于执行成本可接受。

被动模仿仅覆盖教师访问的状态。学生采用后可能访问新的状态；需要在授权的评估环境中收集学生分布下的纠正、失败和 outcome。DAgger 支持这个方向，但其结论依赖专家反馈、损失和分布条件，不能直接作为本系统的保证。

### 3.3 Cell、Circuit、组织的可执行定义

Cell 是有输入/输出 schema、状态、算子、学习合同和成本预算的基本对象。Circuit 是有时序与端口合同的组合图。组织是提供稳定服务、能够做资源分配和生命周期管理的一组 Circuit。是否形成了新能力，应通过新任务结果和干预/消融来判断，不能只用图的节点或连边数量认定。

生长规则需要同时支持：已有 Cell 复用；新 Cell 候选；有联合效用的多 Cell 候选；split/merge/prune；低频探索；旧能力回归；故障/过期版本退役。只接受正单 Cell 边际收益的贪心规则会漏掉互补结构：四状态 XOR 例中，每个单独 Cell 的边际收益为 0，而两个组合的收益为 0.25。

### 3.4 用户和 Cell 增长何时才提高净效用

[CIRCUIT_GROWTH_THEOREMS.md](CIRCUIT_GROWTH_THEOREMS.md) 给出完整假设与证明。以同一任务分布为前提，将实际系统净损失分解为：

\[
\widehat J_S=A_S+G_S+F_S+\rho H_S.
\]

其中 `A` 是给定可观察信息的参考专家 oracle，`G>=0` 是路由 regret，`F` 是有符号的拟合/专家成本差，`H` 是未重复计入专家成本的目录与选路开销。扩展集合的净收益恰为 oracle 改善减去后面三项的增量。只有旧策略仍能以旧成本执行时，策略类嵌套才保证最优净效用不降；实际训练器不会自动达到这个最优值。

若实际专家的风险估计最大误差为 `eta`、router 距估计最优值不超过 `xi`，则对实际专家 oracle 的路由 regret 至多 `2 eta + xi`。有限上下文和冻结专家下的独立评估簇可给统一估计界；把同一来源的翻译、轨迹副本或多次重放当独立样本不满足前提。

串联算子误差由每条下游 Lipschitz 增益累乘；反馈图可用非负比较矩阵 `A` 和正权重 `w` 的 `Aw <= q w, q<1` 作充分收缩条件。各 Cell 单独稳定不保证耦合后稳定，且 `q` 随规模趋近 1 时不能宣称尺度一致的鲁棒性。精确反例和 16 张损失表、64 个 selector 的枚举均实际通过，记录在 `results/growth_exact_checks.json`。

## 4. 本轮实现：充分统计量到实际权重

对共享冻结编码器输出的 augmented feature `z`（最后一维是 bias 1），目标为：

\[
F(W)=\sum_i\|Wz_i-y_i\|_2^2+\lambda\|W-W_0\|_F^2,
\quad \lambda>0.
\]

定义：

\[
S=\lambda I+\sum_i z_i z_i^\top,
\qquad T=\lambda W_0+\sum_i y_i z_i^\top.
\]

唯一最优解满足 `W*S=T`。每个 worker 上传无正则矩与样本身份，合并后加一次全局 prior，结果与同一数据的集中求解完全相同；数据无需 IID 才能成立这个代数结论。样本真实性、标签质量、任务泛化和奖励资格不由这个等式推出。

**不能用各 worker 已拟合权重的简单平均代替矩合并。** 例如包含 bias 的 `z1=(1,1), y1=1` 与 `z2=(3,1), y2=0`，`lambda=1, W0=(0,0)`：局部权重平均为 `(1/6,1/6)`，正确全局解为 `(-1/17,7/17)`；把 prior 加两次则得到 `(0,1/4)`。

新增 `src/anchored_head_ridge.rs` 使用已有真实 `HeadStatisticsV1`，没有创建影子测试类型。它绑定实际 anchor 和 objective，Cholesky 求解后进行浮点残差检查，量化到 Q24，再检查参数范围、精确整数编辑半径，并输出精确 Q72 正规方程残差。对半径外候选执行拒绝；它不是半径约束最优解求解器。

`src/cell_head_ridge.rs` 进一步从真实 source `CellHeadV1` 提取 action 权重与 bias 作为 prior，核对完整 source digest、宿主语义声明与统计合同，构造 generation+1 的不可变候选。它保留 value、uncertainty、threshold、encoder 和 cell identity，并通过真实 `SharedEncoderOwnerV1`/`CellHeadV1::evaluate` 的显式 fixture driver 测试。候选字段私有、只读、权限为 `DENY_ALL`；语义 owner digest 是声明引用，本模块不代替实际记录认证、当前性复核或采用流程。保留 uncertainty/value 字节也不证明它们对新策略仍然校准。

这是已有 native 分支上的 f64 compiler 之外的 Q24 扩展。二者 prior/objective/舍入语义明确分离；统计摘要复用该分支已有的 streaming 规范。最终源码提交为 `2d9c9f8659001c07c3b4538998d1f1f508f8db82`，兼容与适配边界见 [validation_v2/BRIDGE_NOTES.md](validation_v2/BRIDGE_NOTES.md)。

固定矩阵 `S` 下，量化候选的精确残差 `R=Wq*S-T` 给出：

\[
F(W_q)-F(W_*)=\operatorname{tr}(RS^{-1}R^\top)
\le \|R\|_F^2/\lambda.
\]

实际 Rust probe 的独立有理数审查得到：

\[
445/26599385299156992
\le 19/140737488355328,
\]

即目标差距约 `1.673e-14`，上界约 `1.350e-13`。这是该四行输入、六个参数的指定二次目标结果。浮点 backward residual 小不单独保证病态系统的参数误差；精确残差和 lambda 才能用于上述显式界。

### 实际验证

| 检查 | 真实结果 |
|---|---|
| 真实 `codex-hepta-neuron` 最终定向 nextest | 17 passed，298 skipped；6 项 anchored solver、6 项真实 CellHead 桥接、5 项已有统计合同测试 |
| `head_ridge_probe`，真实 crate 与正常依赖 | exit 0 |
| `just fmt`、最终 `just fmt --check` | exit 0 |
| 指定 crate 的 strict Clippy / `just fix` | exit 0 |
| `git diff --check` | exit 0 |
| 独立 Fraction/Gauss–Jordan oracle | 六个 Q24 参数、Q48 矩、Q72 残差、精确编辑平方范数一致 |

Rust 测试在 HeptaRuntime desktop 的冻结隔离 checkout 运行。最终记录 `validation_v2/validation.json` 的 tested、final、desktop 与本地源码字节全部一致。V2 probe 的数值与 V1 全部相同，只有对齐既有统计摘要规范产生的 statistics/candidate digest 改变；独立有理数复核再次通过，见 `results/rust_rational_review_v2.json`。

历史 `validation/validation.json` 保留第一阶段 11 项测试与当时 tested/final source hashes，其中一次等价 Clippy 排序改写发生在测试后。该旧执行不改写为最终源码执行；最终 17 项也不与旧 11 项相加。两阶段均遵循仓库要求，未在 fix/fmt 后重复测试。

## 5. 实验结果与成本

### 5.1 固定特征、分布式合并、在线更新

20 个种子；每个种子 192 条训练数据、8 个 worker、5 个 feature、3 个 action，另有 1,024 条测试数据。数据和 teacher affine mapping 为合成数据。

| 方法 | 平均测试 MSE | 可核验差异 |
|---|---:|---|
| 全局一次 prior + 合并矩直接求解 | 0.0000237834 | 20/20 的整数矩合并与集中计算完全相同 |
| 同目标在线 RLS | 0.0000237834 | 与 batch 解的最大参数差 `6.661e-16` |
| worker 已拟合权重的平均 | 0.0002190223 | 最大参数差约 0.0197433 |
| 同一小型二次目标的 full-batch gradient descent | 0.0000237834 | 达到预设残差需 32–47 次迭代 |

直接求解与独立有理数最优解量化后的最大 Q24 word 差为 0。这里比较的是同一个小型固定特征二次目标；它不测量 transformer 全模型 BP，也没有 HIA 或实际网络吞吐测量。详见 `results/fixed_feature_study.json`。

### 5.2 稀疏 Circuit 与能力增长

10 个种子，每个种子 640 条训练、320 条验证、2,048 条测试请求。四个领域，每个领域两个阶段，共八个 Cell。局部算子和 router 通过 ridge 学习；**拓扑由实验给定**。训练可使用中间状态和领域标签，推理只使用含噪可观察上下文。

| 方法 | MSE，越小越好 | 阈值成功率 | Cell 调用/请求 | 建模字节/请求 |
|---|---:|---:|---:|---:|
| learned top-2 path | 0.366582 | 82.9492% | 2 | 312 |
| random top-2 path | 1.563074 | 27.8857% | 2 | 312 |
| best fixed top-2 path | 1.197465 | 29.0186% | 2 | 312 |
| validation-selected best single Cell | 0.418587 | 25.7666% | 1 | 176 |
| dense all-eight soft mixture | 0.269466 | 65.5420% | 8 | 1,248 |

MSE 是主要指标。成功率使用预设单请求 RMSE <= 0.25 阈值，属于合成任务的单位；均值误差与阈值成功率有不同排序，均完整报告。

稀疏 learned path 比 dense 少 75% 的 Cell 调用和建模字节，同时在 **10/10 种子中 MSE 更差**。配对差为 `+0.097116`，描述性 seed-wise 95% t 区间 `[+0.065784,+0.128448]`。它在 9/10 种子中优于 best single，但参数预算不相同：single 为 70 参数；Cell 加 router 为 120+28 参数。

新增不同领域路径时，在每请求仍只激活两个 Cell 的预算下，MSE 随 1/2/3/4 条可用路径为 `1.558800 / 1.151286 / 0.708667 / 0.366582`。这支持该构造环境中的技能覆盖收益。复制相同 Cell 为 8/16/32 个注册实例，预测完全不变，朴素 router MACs 却从 28 增到 56、112。均匀复制轨迹两倍、四倍，在归一化 ridge 目标下的预测变化最多 `3.55e-14`，独立信息没有增加。

![合成工作流的质量、调用成本和技能多样性](results/circuit_tradeoffs.png)

本实验计入 router 计算：learned path 为 30 Cell MACs + 28 router MACs；dense 为 120 Cell MACs + 36 routing/mixing MACs，另计 exp/比较/标量运算。通信量采用每请求/响应 64 字节 framing、每标量 4 字节；这是成本模型，代码运算为 float64，未测 float32 传输量化、实网 TLS、重试、能耗或设备延迟。完整计数与独立进程复现结果见 [circuit/README.md](circuit/README.md)。

### 5.3 最新主线的真实 HAR 对照

收尾主线回收了 pocket4 上已经完成的七臂、共 21 次拟合，并独立检查保存文件。它提供了比纯合成线性任务更直接的质量/成本对照：

| 方法 | 平均测试准确率 | 完整拟合中位耗时 |
|---|---:|---:|
| HCSN 全模型 BP | 87.6485% | 112.9600 s |
| GRU | 87.7616% | 39.6110 s |
| Transformer | 86.5400% | 36.8572 s |
| HCSN 冻结主体 + ridge | 84.3909% | 6.6309 s |
| HCSN 冻结主体 + AdamW head | 73.5098% | 8.6859 s |

数据是 UCI HAR 原始惯性窗口，训练/验证/测试 subject 分离；硬件是 AMD Radeon 890M。冻结 ridge 更快，但比全模型 HCSN 低 3.2576 个百分点；全模型 HCSN 的拟合耗时约为 GRU 的 2.85 倍、Transformer 的 3.06 倍。ridge 与梯度臂使用不同损失，确定性 ridge 重复不增加独立表示样本量，时间也不是同质量 time-to-target。本轮审阅这些上游记录，没有重新训练或将其算入本轮执行次数。全部七臂、限定条件与固定源码链接见 [LATEST_MAIN_REVIEW.md](LATEST_MAIN_REVIEW.md)。

## 6. 如何建立高效的 Neural Circuit；HIA 的作用

先使用版本化的 typed ports 和共享表征族，避免每条边都发送完整 prompt 或原始多模态输入。把频繁通信的 Cell 放在同一设备或同一局部组，把远程调用留给较大的技能边界。目录按任务/语义/区域分层，先选局部候选，再做稀疏激活；必须把候选检索、router、状态同步、失败重试算入成本。

最大出度 k 时，存储边数可为 O(Nk)，但扫描所有 N 个 Cell 的 router 仍然是 O(N)。本轮副本实验正好展示这一点。需要分层检索、路由缓存、版本稳定期和局部目录，才能让增长后的执行成本受控。合并/剪枝也要由全任务结果评价，避免只优化局部预测损失。

HIA 适合表达和验证固定算子、定点/浮点语义、能力边界、状态迁移、typed port ABI、批处理和机器计划；适合把已经验证的 hot path 下沉到 CPU/GPU/NPU。训练研究上有帮助的接口包括 `encode`、`collect_stats`、`merge_stats`、`solve`、`evaluate`、`propose` 与 `run_circuit`，每一步携带明确的版本和资源约束。

HIA 不会自动提供新的统计信息、好的表示空间或更优拓扑。新增 solver 本轮是 Rust 实现，未宣称其为 HIA native。HIA 后端的下一项验收应是相同输入/合同下跨后端 Q24 候选和 exact residual 一致，再做含路由与通信的完整任务成本比较。把这段小矩阵运算换成 HIA 本身不能证明基础模型训练更快。

收尾主线的服务发现进一步固定了执行范围：`hepta.hia.program.direct-linux-x86_64.v1` 当前发布整数、布尔、缓冲区及所有权操作，没有发布浮点算术、exp/log/erf 或矩阵指令。这只约束已观察服务 profile，不能扩展成对其他后端的否定。Colab 实际通过 ROG 的 `hepta-compute` 路由，最新上游已成功回收一次 CPU oracle 任务；未出现在 SSH host 列表并不等于云端不可用。细节与本轮本地/desktop 实验的来源区分见 [LATEST_MAIN_REVIEW.md](LATEST_MAIN_REVIEW.md)。

## 7. 最新权重编辑能否替代 BP

| 研究 | 对本项目有用的机制 | 需要保留的边界 |
|---|---|---|
| EMMET，Findings EMNLP 2024 | preservation/memorization 统一表述，批量约束编辑 | 编辑目标和键值表示仍需获取与验证 |
| AlphaEdit，ICLR 2025 | 在保护键的零空间内编辑，降低旧知识干扰 | 固定保护空间有容量；不是整个网络无条件保持不变 |
| StableEdit，ICML 2026 | whitening、ridge 与连续编辑稳定性 | 其构造使用 value gradients；“闭式更新”不等于整个算法无梯度 |
| RLSEdit，IJCAI 2026 | 用递归最小二乘增量吸收编辑 | 局部线性层更新与整个模型表征学习是不同问题 |
| Test-Time Training，ICML 2025 | 把快速适应放进可学习的 test-time 状态 | 外层模型学习和训练成本仍在 |
| FactoredGossipDiLoCo，ICML 2026 | 低带宽分布式优化中的局部工作与参数交流 | 支持通信设计，不证明 BP-free 或有用工作结算 |

**建议替代局部明确目标的更新，而不是预先宣布取消整个模型的 BP。** 在固定 feature 的读出、路由、部分 value/continuation 近似和线性 memory 中，直接求解、RLS、投影编辑可消除反向传播步骤，并提供可组合的精确统计语义。优势要按质量、retention、局部更新成本和真实传输成本共同衡量。

对于 hard preservation，若 `DeltaW*K0=0` 且保护键张成全部 d 维输入空间，则 `DeltaW=0`。可自由编辑的维度最多为 `d-rank(K0)`。因此持续追加编辑需要软保护、分化新 Cell、检索记忆或合并巩固，不能宣称无限编辑容量。HCSN 的 reset/first-passage 和 encoder 更新会改变特征分布及非线性行为，不能直接套用固定线性算子的全局等价结论。

长期可研究局部解析算子 + 稀疏路由 + 慢表征巩固的多时间尺度系统。慢表征阶段可比较 BP、局部预测学习、合成目标和其他学习方式；只有同数据、同总成本、同长期能力基准通过，才能声称某条路线整体优于 BP。

## 8. 有用工作：多强对照补丁与发布状态

计算被执行、数据被提交、参数发生变化，分别都不足以证明带来任务效用。评价对象应是**完整系统**，包括 router、编码器、失败、重试和成本，而不是只比较被挑出来的单个 Cell。

本轮 Chain 补丁在现有 V2 clustered usefulness ledger 上加入 2–16 个事先固定的完整系统对照。每个 cluster 的净增益为：

\[
\Delta_j=L(\mathrm{control}_j)-L(\mathrm{candidate})
-\rho(C_{\mathrm{candidate}}-C_{\mathrm{control}_j}).
\]

固定有界 loss/cost、聚类、alpha 预算、可预测投注与候选身份，SQLite 原子事务同时提交所有 comparator 状态。只有所有对照在同一观察时点都越过阈值才生成条件性通过记录。若至少一个固定对照满足逐 cluster 的条件零假设，联合越界事件包含于该零假设对照的越界事件，因此错误通过概率 <= alpha；不能把此结论理解为对任意趋势或选择后的数据自动成立。多个候选的预算仍需跨 ledger 的真实所有者维护。

真实 SQLite 合成研究结果：

| 场景 | 结果 |
|---|---|
| 只超过弱 parent、差于强对照 | parent-only 在第 26 cluster 通过；多对照到 160 仍不通过 |
| 候选优于全部对照 | 第 20 cluster 通过 |
| 加入完整成本后优势消失 | 到 160 不通过 |
| 两个对照互补、候选总体较好 | 第 62 cluster 通过；没有拿事后逐行最优 oracle 代替可执行对照 |
| 12 步精确枚举复合零假设 | 4,096 条路径，误越界概率 25/2048，低于该独立检查的 alpha=1/5 |

本轮 13 项新测试 + 27 项已有 clustered 测试 + 43 项源码完整性测试 + 55 项 project boundary 测试，共 138 项通过。所有观察均为合成；model fits、真实独立用户、模型 forward 均为 0。`adoption_authorized`、`settlement_authorized` 仍为 false。这是计量逻辑证据，不是 PoUW 网络部署。

### Chain 发布阻塞

在未改基线和含补丁 index 上，`scripts/project-preflight.sh --staged` 都拒绝：

```text
project boundary failed: PQ source preflight: current metadata commit is not direct reviewed source child
```

这是仓库已有的源提交/审查继承要求。现有审查固定 source commit `a8562799d45864ad623a170c8d6890438207179b` 与 tree `f7feb5bba8f3102b92bf93596a29cfa088e8c1e7`；当前开发候选没有满足其直接继承条件。执行者没有修改 gate、伪造审查身份或绕过 hook。

完整 14 文件补丁保存在 [chain_review/trillionnium_chain_multicontrol.patch.gz](chain_review/trillionnium_chain_multicontrol.patch.gz)，可在准确基线独立 `git apply --cached --check`。它**未提交或推送到 Trillionnium-Chain**。把审阅补丁放在本研究目录不改变 Chain 的运行、发布或结算状态。修复该继承链并完成真实审查是后续入库的前置条件。

## 9. 剩余工作与验收顺序

| 优先级 | 未闭合目标 | 可以判断完成的验收标准 |
|---|---|---|
| P0 | 任意 Agent/MCP 多教师适配 | 至少两种真实 Host、两个独立教师的版本化观测轨迹；缺失数据、错误和副作用记录正确；授权 replay 可复现 |
| P0 | solver 到真实训练/采用路径 | 本轮已绑定真实 source head 并生成 successor；仍须实际 owner 认证 action/数据语义，经独立 evaluate、revalidate、采用与冷启动/失败恢复 |
| P0 | 独立效用与成本所有者 | 未参与训练的任务/cluster；固定强对照；成本来源可核验；跨候选预算和旧 ledger 恢复一致 |
| P0 | Chain 正确源码继承和发布 | 合法 reviewed source + metadata child；preflight/required checks 通过后再提交 Chain 补丁 |
| P1 | 真正去中心化执行 | 异构设备、掉线/重连/重复贡献/延迟的端到端运行；实际吞吐、网络字节、尾延迟、成本与质量 |
| P1 | Circuit 结构学习 | 自动提出、联合评价、采用和剪枝拓扑；与固定图/强单模型/稠密图比较；多个种子与长期 retention |
| P1 | HIA 数值后端 | 相同合同下跨后端候选与 exact residual 一致；完整任务质量/成本，而非孤立 kernel 时间 |
| P2 | 基础模型级综合能力 | 语言/多模态/工具任务的新分布与长期基准；与各教师及强组合对照匹配数据、算力和总成本 |
| P2 | 整体 BP-free 优势 | 包括表征、路由、目标构造和巩固的完整训练成本；公平 baseline、消融和失败结果；不能只统计闭式最后一步 |

在当前可用访问与运行条件下，本轮已经完成可复核的算法、代码和实验增量。上述尚需真实数据、部署集成或审查所有者的条目保持 open；没有将一项长期研究假装为已经全部闭合。

## 10. 复现与交付目录

```bash
# 在 repository/codex-rs；需要仓库既定工具链与依赖
just test --locked --offline --lib -p codex-hepta-neuron \
  -E 'test(head_ridge) | test(head_learning_contract)'
cargo run --locked --offline --example head_ridge_probe -p codex-hepta-neuron

# 在本研究目录；新 output 路径，避免覆盖已保存的运行结果
OPENBLAS_NUM_THREADS=1 python numerical_reference.py \
  --seeds 20 --output /tmp/hepta-fixed-feature-fresh.json
OPENBLAS_NUM_THREADS=1 python numerical_reference.py \
  --probe results/rust_probe_v2.json --output /tmp/hepta-rational-fresh.json
OPENBLAS_NUM_THREADS=1 python circuit/circuit_experiment.py \
  --seeds 10 --train 640 --validation 320 --test 2048 \
  --output /tmp/hepta-circuit-fresh
```

| 路径 | 内容 |
|---|---|
| `METHOD.md` | 充分统计量等价、RLS、编辑容量、量化误差、Circuit 与效用计量推导 |
| `CIRCUIT_GROWTH_THEOREMS.md` | 多教师风险分解、净效用增长条件、路由界、组合误差与完整对照 |
| `TOPIC_BRANCH_REVIEW.md` | 七个相关研究分支的固定身份、既有实现、质量结果和兼容性修正 |
| `LATEST_MAIN_REVIEW.md` | 收尾主线 5 个提交的审阅、完整 HAR 质量/成本、Colab 和当前 HIA 服务能力 |
| `numerical_reference.py`、`results/` | 独立数值程序、真实 Rust 输出、固定特征研究与图 |
| `circuit/` | 可运行 Cell/路由实验、全种子 CSV、预算与失败结果 |
| `validation/` | 真实 crate 测试、Clippy、格式检查与 tested/final hashes |
| `validation_v2/` | 最终 17 项测试、真实 source-head 桥接、规范摘要兼容与逐字节一致性 |
| `inventory/` | 两个固定树与远端分支身份清单 |
| `chain_review/` | 未入 Chain 的完整补丁、测试记录、运行结果和发布拒绝证据 |
| `BLOCKERS.json` | 本轮关闭项和剩余验收边界 |

## 11. 一手文献与协议

1. [DAgger, AISTATS 2011](https://proceedings.mlr.press/v15/ross11a.html).
2. [EMMET, Findings EMNLP 2024](https://aclanthology.org/2024.findings-emnlp.903/).
3. [AlphaEdit, ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html).
4. [Learning to (Learn at Test Time), ICML 2025](https://proceedings.mlr.press/v267/sun25h.html).
5. [StableEdit, ICML 2026](https://proceedings.mlr.press/v306/ma26f.html).
6. [RLSEdit, IJCAI 2026](https://ijcai.org/proceedings/2026/265).
7. [FactoredGossipDiLoCo, ICML 2026](https://proceedings.mlr.press/v306/hewa-koneputugodage26a.html).
8. [MCP protocol overview, 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/basic).

文献支持局部机制和条件结论；本轮系统设计、推导及新增实验的适用范围由各节单独给定。
