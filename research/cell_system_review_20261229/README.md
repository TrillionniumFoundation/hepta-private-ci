# Hepta Cell 系统与 RSI：2026-12-29 源码审计及集成交付

## 2026-12-29 后续增量：当前源码、原生图与改进器入口

最新固定源码审计见 [CURRENT_SOURCE_AUDIT_ZH.md](CURRENT_SOURCE_AUDIT_ZH.md)，
本次实际代码、Colab 结果和剩余阻断见
[native_graph_integration/README.md](native_graph_integration/README.md)。
当前基线已具备泛型 typed update、完整精度 V2 split 和 durable parent fence；
下文早期阶段的 blocker 与测试数字保留其原执行身份，不能当成当前统一状态。
本次本地与 Colab 分别完成 32 组 HIA 数值图、53,760 次 native 调用，
32 条完整轨迹跨环境逐字一致；图目录 45 项测试通过。原四格改进器包保持
57 文件原字节整合，新入口 7 项测试通过并修复写盘失败时的截断结果问题。
Development 文档门在补齐 sparse checkout 的原文件后通过，未修改门规则。

七族后续机制与同预算实验设计见
[NEUROSCIENCE_RSI_DESIGN_ZH.md](NEUROSCIENCE_RSI_DESIGN_ZH.md)，
改进器统计与来源核验见
[IMPROVER_CONSUMER_REVIEW_ZH.md](IMPROVER_CONSUMER_REVIEW_ZH.md)。
这些新增结果未证明生产七族网络或一般 RSI 已经完成。

随后新增的 [HIA Q24 持久状态驱动](../../tools/hcsn/native_stem_20261229/README.md)
直接复用原 phase ELF，保存整数 x/v/b 与完整八字输出，提供检查点、恢复和分叉。
最终 12 项测试通过；26 个独立 worker 的 4,499 次真实 native 调用验证完整恢复
轨迹和最终检查点字节相等，SIGKILL 与真实受限写失败也通过。
发现并修复了损坏内存表须在首次 FFI 前及每次返回后拒绝的故障边界。
该结果关闭本地单 phase 的持久消费缺口，生产 Cell owner、完整 stem/role heads
及原 signed/borrowed-buffer/loop profile 的独立 refinement 继续开放。
原始记录与独立审阅见 [native_stem_integration](native_stem_integration/)。

主线新增 14 个 NDU 文件已另行语义审阅，见
[NDU_INCREMENT_REVIEW_ZH.md](NDU_INCREMENT_REVIEW_ZH.md)。其直接接线要求是：
先让模型内容进入联合后继、收益或成本，再讨论内容参数的 NDU 梯度；保留完整
策略 gap、条件采样前提和失败选择的错误预算。完成调度收益不能自动用作内容
学习或递归改进收益。32 组原生图的完整轨迹可视化见
[native_graph_bounds.png](native_graph_integration/figures/native_graph_bounds.png)。
该增量审阅随后追加至 `ef8be6ca` 的 9 个文件：encoder 精确/近似值保持、
联合后继误差传播和可部署信息边界已具备条件性理论；当前 encoder 的实际资格、
改变状态划分后的学习语义及更新后的重新验证继续需要执行证据。

## 结论

Hepta 已有构建有状态、可分化、可学习 Cell 系统的具体基础。本轮先交付历史 credit／readiness 修复，再整合 typed/mixed Cell、role 和 CJ03 owner，随后完成版本化 TemporalTrace V2、统一量化误差证明、真实持久恢复验证及 typed 历史读取。最新历史读取阶段的363项 neuron 测试全部通过、零跳过，三个直接消费者编译通过；HeptaRuntime 的 Colab 独立数值实验也已执行并完整取回。各阶段源码和通过数分别记录。当前架构方向是保留 V8 的所有权、持久恢复、Codex App Server 执行主干与 next-snapshot 学习机制，继续接通真实学习事务。现有证据尚不能证明一般 RSI，也不能证明全面超越现存 Agent。

干细胞建议采用一个共同生命周期接口、两类可学习候选内核和单独的精确记忆状态。保留 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN 七个功能族；不要把七族、11 roles、17 个允许绑定、模型参数量和实际语义能力混为一谈。完整论证与最新原始研究见 [ARCHITECTURE_AND_RSI.md](ARCHITECTURE_AND_RSI.md)，逐族源码矩阵见 [SEVEN_CELLS.md](SEVEN_CELLS.md)。

本目录是固定版本的研究与执行记录，不替代 `docs/DEVELOPMENT.md` 的唯一全局计划，也不建立新的 runtime owner、采用权限或全局状态源。

## 1. 审计覆盖范围

|对象|实际完成的工作|解释边界|
|---|---|---|
|固定主线 `b46b15eb8009597e4dda0f06fd6603537869bed5`|22,747 个 tracked entries 的全量路径、对象、大小与指纹清点；22,038 个不含 NUL、至多4 MiB的文本文件内容扫描，匹配2,777个相关文件。|709个二进制／大文件保留清单身份；文本检索不等于22,038份文件都经过人工式逐行语义审阅。|
|远端 heads|一次完整 `ls-remote` 返回6,112个 heads，保留压缩原件及摘要。|不是6,112个分支的全量语义审计，不以浮动分支名代替固定提交。|
|40个 canonical modules|将58个规范源码根与全量清单连接，映射2,037个文件。|文件数、测试文件名和根目录存在，不表示生产实现或执行通过。|
|七族核心及相关消费者|精读定义、kernel、role、checkpoint、journal、population、MEM/PRED学习、Agentd接线和已有训练入口。|明确区分 main、robust 与 RSI 分支，未把旧通过数移记到当前树。|
|robust `f564ad396e3142fa306b6a40305c6c24b33f539d`|检查 typed/mixed Cell、角色绑定、记忆信用、预测与REG系列研究；精确回移三份 ledger 生产文件。|全部分支变更没有整体合入。|
|RSI `4c70ce172c273b4acd582653c9253a76ae28609f`|检查原子 bootstrap、HIA 组件、记忆／活动界与改进器评价协议；精确回移七份 Agentd 文件。|真实 invocation provider 和七族完整学习闭环不能由 bootstrap 测试推定。|
|审计期间新增主线|补查 `26b5b860…` 的45份研究／证据改动、`130160620…` 新增四份 parameter-field 文件，及提交前 `b075c7ea…` 新增三份 QR readout 文件。|三次增量均未改变本轮 Rust 源码、scripts、docs、工作流和 justfile 对象；它们各自的历史测试没有转记为本轮执行。|
|阶段 B 后的并发研究|补审 `caa241… → 380dc7…` 九提交、71个 research/tools 文件，以及随后至 `cd7b07…` 的三个 NDU 提交、24个实验文件。|上游49项 Torch CPU资格、固定读出新留出选择、有限非线性 NDU 数值结果分别保留其原运行身份，不算成本 root 的新执行。|
|阶段 C 发布前的极性增量|复核 `ec5141…` 新增四文件的 Call/risk 反向极性实现、旧状态界条件、360组单步及20-token导数记录、源摘要。|只读核对已有结果；没有重跑矩阵指数、导数或训练，没有把新极性继承为旧读出资格。|

计数详情见 [inventory/SUMMARY.json](inventory/SUMMARY.json)、[inventory/MODULE_SURFACE.json](inventory/MODULE_SURFACE.json)。完整 tracked inventory 为同一 gzip 字节流的四个顺序分片，摘要和拼接说明见 [inventory/TRACKED_FILES.parts.json](inventory/TRACKED_FILES.parts.json)。分片仅用于遵守单个新 Git blob 的大小限制，没有删减清单行。

## 2. 项目发展方向与实际进度

现有40模块已将目标编译、NDU、神经元运行、认知存储、学习账本、评价、学习制品、可塑性、Agentd／Codex／推理与外部适配器分开。现有 CNS 就是 Nervous System；TaskFlow 到 Neural Circuit 的演进也已有规范归属。需要连通已有 owner，而不是再建立一个同时掌握执行、记忆、学习、权限与评价的总控制器。

|层次|已有基础|距离目标的主要缺口|
|---|---|---|
|执行与持久事实|single owner、journal/witness、操作去重、重开、真实多 Agent 生命周期与恢复测试。|完整 provider、独立 outcome 与学习 adapter 在普通宿主中的接线。|
|Cell 表征与运行|本轮已整合 sealed kernel、role seal、Sparse/Temporal mixed partitions 和 typed 历史读取；默认 Sparse 调用保持；共享特征域 HCSN 训练另有实际记录。|真实消费者安装 typed 策略、自然模态表示、所有被接纳 kernel 的学习／后继覆盖。|
|Cell 学习|Gram/RHS、eligibility、受约束 readout、局部编辑、MEM credit 和下一代候选机制。|深层局部信用与全局 NDU 在真实任务上的一致性，以及未来任务净收益。|
|递归改进|已有候选—评价—采用／保持的研究链和四格可识别评价协议。|继承改进器须实际改变决策，并在同父代、同信息、同预算的新 episode 上改善后代。|
|HIA|有原生数值组件及历史执行记录；本轮完整 V2 limb Core 已实际 admission、direct emit 和 encoding check。|本候选的 borrowed-buffer 入口／循环缺独立 native refinement，正常 evaluate 被拒；完整学习图、普通宿主 owner 接入和部署资格仍待完成。|
|性能|REG96 已记录端到端加速。|候选均值约9.318秒，原16路／4秒要求未过；REG130在所审HEAD仍是预注册方案。|

原始目标保留。实现路线按可验证依赖推进，不以减少任务、删除强对照、隐藏失败、改变四秒门或延长运行时长来宣告闭合。

最新 CTRL/NDU 研究已经提供限定一维周期模型、有限动作及单调准入内的非线性 U/Z 求解、全有限策略最优性的直接证明和根误差传播。源码及既有 ROG 产物已复核，详见 [NDU_MAIN_INCREMENT.md](validation/NDU_MAIN_INCREMENT.md)。它可作后续 Cell 控制器的数值参考；真实状态、预算／截止、外部动作和生产 owner 接线仍须实际交付。新的 HCSN 反向极性核复核见 [HCSN_OPPOSED_INCREMENT.md](validation/HCSN_OPPOSED_INCREMENT.md)。

## 3. 本轮实际源码改动

### 3.1 精确历史 credit 查询

已从 robust 固定提交回移 `causal_v2.rs`、`credit_canonical.rs` 和 `historical_append.rs`，补入七项独立 durable-file 回归。

原问题是：某次 credit 已持久写入，ACK 在通信中丢失，之后 allocator 过期或撤销；重做新写入的资格检查不能回答“原来到底写入了什么”。新历史查询只验证原始 batch、predecessor、原 evidence、守恒和当前已验证的历史边界，返回既有事实。它不再申请新写入，不修改 ledger/witness，不把未确认的提交升级为已确认，也不赋予新的权限。

回归覆盖过期后重开、原件不存在／错事件、规范顺序、身份／结构／守恒漂移、即使能重新签名也不允许替换原 evidence、未确认提交、撤销后读旧事实与拒绝新写入、损坏或倒退 witness。范围是既有账本的功能与互操作正确性。

### 3.2 Agentd 新工作统一完整 readiness

已从 RSI 固定提交回移七份文件。plasticity 与 RunStart／AttachContext／MarkDispatched 共用已有 `automation_admission_ready()`，将 critical stores、revocation、required ports、admission-open 等必要状态纳入新工作入口。旧实现只检查 Running／App Server／fence 等局部条件。

查询、取消和协调通路仍能在 admission 关闭后运行；测试使用真实认知存储和前置状态。该修复没有把尚未安装的 provider 当作已安装，没有改 authority、效果授权或目标阈值。

### 3.3 已有 module 的 Cargo 登记

为 `codex-rs/hepta-intuition/fuzz` 补上已有 `intuition.policy` 归属。包位于现有 exclusive root 下，manifest 和 fuzz targets 使用父包；这是登记缺失的修复，不是新增 module。

`hepta-compiled-use` 的 owner 仍未确定，严格 registry 保留失败。它目前是 proposal-only 的固定 ABI transport，尚无产品 caller；不能凭名字将其随意塞入 browser、automation 或 runtime。

### 3.4 类型化 Cell、七族角色和混合持久执行

在已发布阶段 A `4da9b93f48fae5ded3c5ff7b4f44aa4b63fca3a5` 之上，实际整合25份 neuron 源文件。`K::Checkpoint` 贯穿编码、admission、proposal、owner 与重放；新增 sealed kernel、17个允许的 family-role 绑定、TemporalTrace 及按分区固定的 Sparse/Temporal mixed dispatch。原 CJ03 生命周期保持，在线提交在 append 前重算并比较完整 checkpoint，冷恢复使用同一纯转换。

来源选择、七个依赖裁剪文件和阶段体量见 [CANDIDATE.md](typed_integration/CANDIDATE.md) 与 [SOURCE_SELECTION.json](typed_integration/SOURCE_SELECTION.json)。验证以 [TEST_RESULT.json](typed_integration/TEST_RESULT.json) 为准；最终集合及格式化差异见 [FIX_FMT_RESULT.json](typed_integration/FIX_FMT_RESULT.json)。默认 Sparse 的合法历史兼容性、mixed 状态边界与本轮新发现的 V1 量化停滞反例见 [ARGUMENTS.md](typed_integration/ARGUMENTS.md)。

这次没有整体合并 robust 分支：MEM 专用 owner、split/CJ04/profile、decision-input、Agentd typed 策略接线不在该25文件集合中；历史查询和通用更新入口也未全部泛型化。七族身份与恢复测试通过，不等于七族已经拥有自然任务能力。

### 3.5 TemporalTrace V2、数值证明与独立 Colab 实验

V1 在长 tau／短 dt 下既可能永远不能从零积累，也可能过快衰减。新增 V2 把完整状态保存为 Q61 i128，通过不溢出的带符号分式重排计算隐式欧拉步；输出 Q24 只作投影。相同初态、输入和时钟下，内部量化误差至多0.629个Q24最小单位，投影后严格小于1.629个。完整16字节坐标参与状态摘要；typed、role 和 Sparse/V1/V2 mixed owner 的真实重开均通过。

独立 Colab 实验检查53822个整数案例、64组精确有理数序列和上升／衰减各百万步轨迹；源码和全部结果已收集。Rust 首次测试构建的宏导入错误保留，修正后361项通过；随后必需 fix/fmt 的差异单独核对。见 [数值定义与完整证明](temporal_v2/NUMERICS.md)、[执行与源码身份](temporal_v2/VALIDATION.md)、[独立审阅](temporal_v2/REVIEW.md)。V1不被静默重写，V2也不声称严格收缩、消除所有dead zone或证明RSI。

### 3.6 保留原类型和完整精度的历史 checkpoint 查询

历史返回对象与 `witnessed_history` 已改为现有 `K: CellKernelV1` 泛型，保留 Sparse 默认 API。完整 CJ03 扫描、最终 witness、材料上限和健康 fencing 保持；Temporal V2 低位和 Mixed variant 不被转换。新增两项真实文件／重开回归，本阶段363项全部通过，三个直接消费者编译及 fix/fmt 均成功。具体证据见 [typed_history/VALIDATION.md](typed_history/VALIDATION.md)。关闭范围是 typed 历史读取，通用参数更新与真实下一代采用仍归 LEARN／INT 的后续工作。

### 3.7 HIA 完整数值核与实际执行阻断

已实现完整单坐标 V2 limb Core：1函数、7基本块、421个静态操作，102轮除法；保留输入范围、完整 Q61 状态与向零舍入。实际 HIA 工具链完成 Core 准入、直接机器码 emit 及编码检查；构建得到30112字节的 shared ELF，使用链接器，没有使用 C/Rust/LLVM codegen 或外部汇编器。

`behavior_equivalence` 的 proved 只表示相同 canonical Core 的自反性。`lowering_refinement` 返回 unsupported，具体原因是当前 Agent 验证只接纳 scalar entry；本例是 borrowed-byte entry。冻结 objective 保留四项 required claims，因此首批 evaluate 在 verification 阶段返回 `E_HIA_CLAIM_REQUIRED`。512条向量已准备，**0条 native workload case 已执行**。完整来源、请求、实际回执和后续验证器需求见 [hia/EXECUTION.md](temporal_v2/hia/EXECUTION.md)，独立源级复核见 [HIA_TEMPORAL_REVIEW.md](validation/HIA_TEMPORAL_REVIEW.md)。

## 4. 本轮实际验证

|检查|结果|记录|
|---|---|---|
|Workspace manifest 检查|209个本地 manifests，0 errors。|[STATIC_GATES.json](validation/STATIC_GATES.json)，早期阶段快照。|
|Module 派生投影检查|通过，无生成差异。|同上。|
|严格 module registry|补 fuzz binding 前51/53，补后52/53；仅 compiled-use 未登记。|[MODULE_REGISTRY_AFTER_BINDING.json](validation/MODULE_REGISTRY_AFTER_BINDING.json)。|
|Development 文档检查|失败：既有 `QUALIFICATION_STATUS.json` 路径与禁止历史状态路径规则冲突。|原日志保留；详见 GOV-02。|
|首次两个 Rust crate 回归|469通过、3失败、7跳过。三项均在寻找缺失的 `target/debug/codex` 时退出。|[RUST_TEST_INITIAL.json](validation/RUST_TEST_INITIAL.json)。|
|同源码构建 CLI 后重跑|**472通过、0失败、7跳过**，24个测试二进制；新增七项 credit 回归全部通过。|[RUST_TEST_PASSED.json](validation/RUST_TEST_PASSED.json)。|
|目标 crate Clippy 修复与格式化|`just fix -p codex-hepta-learning-ledger -p codex-hepta-agentd --locked` 和 `just fmt` 均 exit 0；已有警告保留。|[RUST_FIX_FMT.json](validation/RUST_FIX_FMT.json)。|
|阶段 B 新 typed/mixed Cell 回归|**348通过、0失败、0跳过**；包括冻结 Sparse 字节、17个绑定、真实文件/witness、Temporal 和 mixed 重开。|[TEST_RESULT.json](typed_integration/TEST_RESULT.json)。|
|阶段 B 直接消费者编译|`cargo check` Agentd、infer-worker-host、intelligence 的 `--all-targets --locked`，exit 0。|同上；是编译，不是再运行阶段 A 的测试。|
|阶段 B fix/fmt|`just fix -p codex-hepta-neuron --locked`、`just fmt` 均 exit 0；24文件逐字节不变，只有 journal 泛型函数签名换行。|[FIX_FMT_RESULT.json](typed_integration/FIX_FMT_RESULT.json)。|
|阶段 C 初次构建|新增测试宏导入歧义导致 E0659；测试未运行。同批消费者编译通过。|[FIRST_ATTEMPT.json](temporal_v2/FIRST_ATTEMPT.json)。|
|阶段 C 修正后回归|**361通过、0失败、0跳过**，7个二进制；仅补三处显式测试宏导入。|[TEST_RESULT.json](temporal_v2/TEST_RESULT.json)。|
|阶段 C fix/fmt|两个命令退出0；最终八文件身份、六文件限定差异已核对，无额外 Rust 文件改动。|[VALIDATION.md](temporal_v2/VALIDATION.md)。|
|阶段 C Colab 数值实验|53822个整数案例、64组有理数序列全部通过，两条百万步轨迹已保存；这是独立数值方法检查。|[reference_result.json](temporal_v2/reference_result.json)、[COLAB_EXECUTION.json](temporal_v2/COLAB_EXECUTION.json)。|

Rust 执行在 HeptaRuntime 管理的 ROG 独立工作目录中进行，基准 Git tree 与本地固定主线一致，12份候选源码在运行前逐项验证 SHA-256。命令为 `just test -p codex-hepta-learning-ledger -p codex-hepta-agentd --locked --retries 0`；缺失的 CLI 使用同源码 `cargo build -p codex-cli --bin codex --locked` 构建。没有运行整个 workspace 测试。

两个测试进程的 stdout/stderr 均按字节偏移完整回收，重叠部分一致性检查通过。发布日志仅替换远端临时目录／HOME 前缀，保存原始与发布版摘要；初次失败没有被后次通过覆盖。测试前源码指纹见 [TESTED_SOURCE_BEFORE.json](validation/TESTED_SOURCE_BEFORE.json)，精确 backport 原件见 [BACKPORT_SOURCES.json](validation/BACKPORT_SOURCES.json)。最终12份源码中11份与测试时逐字节相同；新增测试文件仅有格式化和一次末次使用时冗余 clone 的移除，断言与生产行为不变。十份 backport 原件仍完全相同。Clippy 对无关 compaction 文件的两处闭包简化没有纳入交付，保留原测试基线。遵循仓库要求，fix／fmt 后不重跑这批测试。

阶段 A 的472项和阶段 B 的348项属于不同固定源码阶段，不能相加宣称同一个最终树跑过820项。阶段 B 的25文件运行前独立核对，完整日志、原始／发布版摘要和命令时间均在 typed_integration 中；其独立审查没有确认的 P0/P1/P2 缺陷。fix/fmt 后没有重跑同一批测试。上述通过数支持目标 crate 的工程回归；不等于新训练、HIA kernel 执行、七族学习闭环或 RSI 目标通过。

## 5. 云端与 HIA 实际观测

早期 HeptaRuntime 原生资源查询中，Colab 两个账户返回 CPU 可运行条件和绑定准备通过；一个账户已有 runtime，要求显式绑定。这次早期查询没有申请 runtime。阶段 C 随后通过同一路由实际完成 Colab CPU 的 plan、allocate、bind、execute 和 collect，完整结果已在本目录；两次观察必须分开。Kaggle 三个账户仍返回 `HTTP_ERROR`，查询过程 exit 0 仅表示评估命令正常返回。[早期云端记录](validation/cloud_evaluate_existing_82bfb0d6061d/COLLECTION_RECEIPT.json)；[本次实际 Colab 执行](temporal_v2/COLAB_EXECUTION.json)。

随后只读定位到 Kaggle router 的诊断丢失：provider 的 HTTP 错误保留了安全的 `http_status` 字段，而 router 仅传递另一类错误的嵌套 `failure_diagnostic`。原回执里的 `authenticated:false` 是探测失败后留下的默认值，不能据此判定凭据失效。本轮没有取得三个上游 HTTP 状态，也没有刷新凭据、改账号或修改已安装 runtime。[源码摘录与诊断边界](validation/CLOUD_DIAGNOSTIC.md)。

live HIA manifest 声明 compiler owner 为 `hosted-python`，`whole_worker_self_hosted=false`、`whole_native_delivery_qualified=false`，同时提供有界 x86-64 backend/profile。该记录是能力发现，不是本轮加载或执行了某个新 HIA kernel。[HIA_MANIFEST_OBSERVATION.json](validation/HIA_MANIFEST_OBSERVATION.json)。

## 6. 仍需闭合的实质问题

完整明细与逐项完成标准见 [BLOCKERS.md](BLOCKERS.md)，真实 provider／执行交接的源码断点见 [INTEGRATION_PATH.md](INTEGRATION_PATH.md)。当前关键依赖顺序是：

1. typed/mixed kernel、role 与 journal 的共同树整合及首次测试已完成；下一依赖是实际消费者安装与完整学习覆盖，而不是重复跑旧计数。
2. 接通真实 invocation provider、独立 outcome 和学习 adapter，完成普通入口到后继消费与冷恢复。
3. 将专用 MEM/PRED 学习和通用 next-snapshot 合同接起来，明确每种内核的覆盖范围。
4. 基于已经能改变拟合和动作的受限学习程序，证明独立未来任务与强同信息对照上的改进器贡献。REG125 的不变性不能外推整个后续分支；GROW 的开发改变、预冻结检验失败和揭示后 RESERVE 必须分开，见 [后续研究复核](validation/RESEARCH_BRANCH_UPDATE.md)。
5. 完整计入学习、评价、持久化、云端排队和恢复成本，按原性能要求验收。
6. 在这些语义边界内逐核推进 HIA，并对完整组合验证误差与真实任务效果。

GOV-02 的原始 job 回执被纯路径规则误当作历史开发状态文稿，现行 gate 仍失败。后续应按实现契约保护要求修正通用分类，或显式迁移证据解析；两条路线均须保留原始字节、执行身份和旧验证的适用范围。不能仅改名、改 pin 或增加路径白名单来宣称关闭。

本轮未创建任何按小时续研任务，没有用长计算作业充当连续研究，没有将旧实验改标为新增实验，也没有声明20小时工作时长或所有 RSI blocker 已闭合。当前消息／提交不建立无人值守后续运行的承诺。
