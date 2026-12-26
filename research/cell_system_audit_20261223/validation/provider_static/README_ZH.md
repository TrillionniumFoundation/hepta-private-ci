# 默认 Agentd provider 与真实 Cell owner 启动接线：静态审阅

日期：2026-12-23。基线为已发布 P2 commit **81f3876a1720ca84ba42bc2e25d46923963f7607**，parent **0dda3165e9521e8198e5d3eb90fd42ddca2c6359**。本轮只读源码，没有修改 P2/MEM、重跑 Rust、读取 D/E、启动云计算或生产 daemon。15 个补充源文件共 240,371 bytes，逐字节身份见 SOURCE_MANIFEST.json；P2 文件身份沿用 owner-p2-validation/FINAL_SOURCE.json。原始只读检索见 READONLY_TOOL_RECEIPTS.json。

## 1. 结论与优先下一片

**P1/P2 已提供实际消费持久 Cell 结果、按所选候选获取评估材料的生产调用链；默认 codex-hepta-agentd 尚不能配置出一个具体可用的 invocation provider。** 缺口包括七-owner 输入组合、真实 SequenceReader 到同步 Cell stage 的适配、提交后 scorer 与独立证据 owner，以及产品 host 的进程装配。增加一个布尔配置开关不能补齐这些对象。

下一项最直接的产品切片是：在现有 worker-host → agentd 依赖方向上，实现**持有真实 SequenceReader owner 的 Agentd Cell stage**，由现有 runner 实际消费；同片抽取受检查的提交后完成阶段，保留不透明 completion 的约束。它可以验证固定模型、原持久 owner 与 Agentd 的互操作，不需要新增 holdout，也不能把 fixture scorer 宣称为生产资格。

一个可单独完成的小修复是：启动时拒绝显式开启但不完整的 canonical runner/provider 组合。这只解决半配置的早期诊断，不代表 Cell 已部署。

## 2. 当前启动链的准确事实

| 层 | 固定源码位置 | 行为与边界 |
|---|---|---|
| 进程入口 | hepta-agentd/src/main.rs，12–185 | 从环境创建 AgentdConfig；三个 intelligence-authority 参数只创建并安装 runner，然后调用 run。没有 provider 或 policy host 的安装调用。 |
| 评估信任 | intelligence_product_runner.rs，19–51、200–227 | runner.new 的 evaluation_trust 是 None；使用 selected/prebuilt evaluation 必须另调 with_evaluation_trust，main 当前未做。 |
| 配置 | config.rs，74–98、188–222、504–568 | policy host、runner、provider 为三个独立 Option，均默认 None。公开安装方法存在；provider setter 只拒绝重复安装。 |
| runtime 装配 | runtime.rs，80–120 | 分别将三个对象存入 State OnceLock，没有独立的 canonical 组合完备性预检。 |
| 普通 ObjectiveStart | state.rs，654–794 | 检查产品 host、当前 RunStart；provider.build → 固定 cell scope → cell_stage / selected_evaluation → runner → 使用返回的真实 request/product 做现有 V3 验证与 Decision 持久提交。 |
| 默认 profile | intuition_policy_serving.rs，36–63 | 未设置 HEPTA_INTUITION_PROFILE 即 Production；缺 product-ready host 时拒绝。Development 不会自动产生 provider。 |
| 冷恢复 | objective_runtime.rs，108–150；runtime.rs，457–472 | 当前历史 Compiled RunStart 也受同一 host gate 约束；有 canonical 组件时不直接进入兼容恢复，须等待原认证 ObjectiveStart 重试。 |

冷恢复须完整表述：reconcile 先检查 automation_admission_ready。runtime 初始调用通常提前返回；App Server ready 后 monitor_runtime 再次调用。只有当前 generation/fence、未到期、Compiled 且认证仍有效的记录才进入 host 检查。因此既不能写“只有新请求才发现缺配置”，也不能写“进程一开始总会拒绝”。准确结论是：没有统一静态装配预检；满足条件的恢复和实际请求都保持拒绝，不会绕过产品 host。

整体 daemon readiness 也不证明 canonical capability 可用：mark_runtime_prerequisites_ready 检查 cognitive store，mark_app_server_ready 检查对应 runtime 状态，二者不证明 provider 已安装。

## 3. 具体生产实现的检索结果

完整已物化 codex-rs 四个符号检索实际 exit 0，stdout 2,783 bytes，无 stderr：

- AgentdIntelligenceInvocationProviderV1 出现在 trait、配置、State 和 re-export，没有发现具体实现。
- AgentdCellScoringPortV1 的具体实现仅见 intelligence_cell_test_support.rs。
- AgentdSelectedEvaluationPortV1 的具体实现仅见 intelligence_selected_evaluation_tests.rs。
- AgentdCellPopulationStageV1 是正常生产类型，现有构造调用在测试支持代码。

这项不存在结论限于该固定源码，不能据此断言外部自定义宿主也不存在。前两次缩小目录检索包含不存在的 hepta-cli 路径，不能作为全树不存在证明；本结论使用后续成功的完整 codex-rs 检索。原始失败仍保留。

## 4. 真实 native owner 与当前 adapter 的差距

### 4.1 已有真实能力

cell_sequence_reader_v1.rs 的 CellSequenceReaderV1 借用已准入的 SequenceReaderProviderV1，保留 sequence identity、source frontier、完整模型 runtime tuple 和 readout 身份。当前是声明的 scalar-axis / zero-prediction 模型，不能称为一般多坐标学习头或七族整体。

cell_sequence_input_v1.rs 的 encoder 对原 immutable sequence 的值、mask、coordinates、encoder digest、frontier 和边界逐项核对。它不是文本/图像/声音 Encoder，也不授予源使用权限。

SequenceReaderHostV2::dispatch_prepared_cell 接受同一个 CellPopulationRunV1、opaque prepared step、原 DurableInferenceControl、原 attempt file 与资源样本。它在 issuer 等待前写 Cell pending（queue age 未知），在真实 backend 边界采样，随后记录原样本。recover_cell_step 只读原 control/worker 事实后走原 Cell recover/commit；缺失或不确定结果不能重新 acquire/dispatch。

### 4.2 三个类型与生命周期边界

1. **执行形态不同。** AgentdCellStageV1::complete 是同步方法；runner 在有界 spawn_blocking 中执行 suspend_after_ndu(...).resume()，当前两步之间没有异步 host 接线。真实 SequenceReader dispatch 是 async。
2. **控制对象不同。** 当前 AgentdCellPopulationStageV1 要求同一个 C 同时实现 NeuronInferenceControlPort 和 CellInferenceReadbackPortV1。真实 CellSequenceReadbackV1 是 worker-host 内私有借用结构，只实现 readback；真实 dispatch 由 SequenceReaderHostV2 管理，不是现成的双 trait 控制器。
3. **所有权与完成证明不同。** provider 返回默认静态生命周期的 Box<dyn AgentdCellStageV1>，Reader 则借用 provider。应由长期拥有 provider/host/control/run 的 owner 在每次调用栈上创建借用 view，不能泄漏引用或伪造静态生命周期。外部 stage 也不能直接构造 completion 的私有字段；这个受检查边界应保留。

另外，P2 的 AgentdCellPopulationStageV1::new 只接受一个 slot。正在独立开发的异构 Sparse/MEM owner 不能被自动算作已接入这一消费者；本审阅未修改其源或扩大验证范围。

### 4.3 依赖方向

hepta-infer-worker-host/Cargo.toml 正常依赖 hepta-agentd；hepta-agentd/Cargo.toml 仅 dev-dependencies 依赖 worker-host。在当前 Agentd main 加 worker-host 正常依赖将形成环。实现位置应在外层 composition root，或有明确消费者的依赖下沉；AgentdConfig/run 仍可作为装配入口，不需要重写整个 framework。

## 5. 建议真实 consumer 切片

### 5.1 同片交付的实现

**worker-host 侧：**新增拥有完整 owner 的 stage，持有原 SequenceReaderProviderV1、SequenceReaderHostV2、DurableInferenceControl、独立打开的原 attempt file、Cell journal/witness/table/clock epoch，以及宿主 scorer。scope 在初始化后固定。收到实际 canonical input 后才构造绑定真正 NDU predecessor 的 step / operation ID，避免预先猜测 NDU 或重复 utility 运算。

**Agentd 侧：**抽取 intelligence_cell.rs 227–352 现有输入绑定与提交后检查，让新 stage 通过一个从真实 population owner 读取 committed receipt/checkpoint 的受检查完成路径返回；该接口必须在同片由新 stage 消费。保留 original template、immutable scope、operation/context/source、checkpoint/receipt、deadline、candidate identity、assignment distribution、feature digest 和 runtime commitment 的所有条件。不得提供接受任意 checkpoint/receipt 的 unchecked completion 构造器。

调度方式须实现前选定：当前 runner 已有独立 blocking worker，可由它向有界、已启动的 async owner 发请求，或使用明确受管理的既有 runtime handle 驱动该 owner。不能在 canonical async executor 线程任意嵌套 runtime，也不能把外层 timeout 当作底层计算已停止。既有 permit 要随真正 worker 结束释放；unknown/pending 的持久事实仍决定是否可重试。

优先复用 prepare_deferred_step → dispatch_prepared_cell → recover_cell_step，保持原 journal/witness/operation identity，不引入新事务 wire 格式。若实际适配证明需要改格式，应单列兼容迁移，不能把新含义写成旧记录。

### 5.2 具体功能验收

- 固定真实 SequenceReader 模型的结果进入原 Cell commit，再进入现有 calibrated decision；验证分数/候选确实依赖该 checkpoint。
- 完成态 exact retry 和冷恢复不增加 issuer/backend 次数；pending/unknown 不生成替代请求、不补零 queue age、不换 clock epoch。
- scope/source/model/attempt-file/operation/context/template 替换拒绝；使用真实 NDU predecessor。
- issuer 等待取消、派发后回执不确定取消均保留原恢复语义；Agentd timeout 不释放仍运行的 slot。
- Cell 改变候选后，P2 selected-evaluation 消费该候选实际 context 的 use attestation，不开展重复 qualification/holdout。
- fixture scorer/trust 必须明确标为测试材料。该片证明功能接线和持久语义，不能把测试签名升级为生产 scorer/profile 资格。

## 6. 完整 process bootstrap 仍需的 owner

| 需求 | 已有入口 | 缺口与待核合同 |
|---|---|---|
| objective 来源 | provider.build 得到经过当前信任重查的 durable RunStartRecordV1；可选 AgentdObjectiveInputOwnerV1::get 提供 typed observation | observation 是编译后 objective bytes、DENY_ALL，不是 Encoder/FinalUse/训练许可；内存 cache 不是冷恢复主存。 |
| 七-owner 输入 | AgentdIntelligenceOwnerInputsV1 的 Objective/NDU/prompt/intuition/context/evaluation 字段 | 缺具体组合实现；须逐项绑定权威 artifact/current owner。build/cell_stage/selected_evaluation 必须属于同一 RunStart 和固定材料。 |
| 产品 host | AgentdIntuitionPolicyHostV1::new_product | 需要完整 V2 policy/model/scorer/calibration/OOD/risk pins，以及同 trust snapshot 的 verifier 和唯一 LedgerWriter sink；历史 new 并非 product-ready。 |
| 提交后评分 | AgentdCellScoringPortV1::score_committed | 无生产实现；需要实际 feature digest 下的评分。score 变化涉及 Generator completeness 和 Observer runtime evidence，不能复用旧签名材料。 |
| 选后评估 | AgentdSelectedEvaluationPortV1::material_for_use | 无生产实现；需要独立合格候选材料和本次 candidate/context 的 use attestation；显式安装 activated evaluator trust，维持 current owner/epoch/expiry 检查。 |
| native/Cell 重开 | CellPopulationRunV1、SequenceReader Host V2 | 缺原 journal、独立 witness、固定 table、source/model/readout、control/worker/attempt-file 和 clock epoch 的 process loader；不得 reopen 失败后新建替代历史。 |
| 外层进程 | AgentdConfig 三个安装方法 + run | 缺符合 crate 依赖方向的具体 compositor；当前 main 无可由一个参数直接选择的 provider 类型。 |

load_plasticity_process_bootstrap_v1 的“host-selected path + expected descriptor digest + native owner reopen + identity/generation + 独立 witness + 无 fresh fallback”流程可复用设计原则。它实际返回 plasticity runtime，不提供 Cell scorer 或 canonical invocation provider，现有 CLI flags 不能被当成 Cell 启动已完成的证据。

## 7. 较小的伴随修复：半配置启动预检

建议落点为 config.rs 与 runtime.rs 的装配区：只要显式装 runner/provider 之一，即要求两者都有；启用当前 Cell canonical 路径还需要 product-ready policy host。检查在 socket、后台任务和首次 owner 工作之前，给出具体缺失组件错误。

**不能一律拒绝 host-only。** 既有 shared-terminal 等用途独立使用 policy host；with_shared_terminal_runtime 就要求它。也不要强制完全未选择 canonical capability 的基础 daemon 伪造 provider。该预检拒绝的是显式半配置。

验收覆盖 runner-only、provider-only、两者齐但无 product host、完整配置，以及无 canonical 配置与 host-only 的既有用途。可验证 run 的失败发生在 socket/任务启动前。evaluation trust 仍由 runner 在对应材料使用时检查；若新的完整 bootstrap 合同要求 selected evaluation，再在 loader 提前验证，不能随意改变其他兼容模式。

本轮未实施代码：root 要求只读定位下一片，P2/MEM 正由不同 owner 封存和验证。上面已列出真实调用者、必须同时加入的实现、验收条件和未闭合的外部合同。

## 8. 证据范围

P2 原始包 owner-p2-validation/owner-p2-evidence.tar.gz 为 330,755 bytes，SHA-256 **0f3112bb5da23bf3853a797eb26a8db4ea796f13938de36b5570f9d537a6262d**，82 members / 81 manifest entries 已全部核对；最终 14 源与交付一致。16 定向测试是 Agentd 337 个执行测试的子集；全 crate 337/337 PASS、6 skipped，fmt 后未重测。12 个实际变更路径已发布，两个未变文件未覆盖。

本报告是静态审阅，不替代新 adapter/loader 的编译、恢复和生产资格。默认 provider 已部署、默认 binary 已启用、完整 RSI 均未据此宣称闭合。
