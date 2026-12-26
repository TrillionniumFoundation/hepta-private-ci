# Agentd 原 Neuron owner 的显式安装候选

状态：仅源码。未编译、运行测试或模型；0 H、宿主写入、ref mutation。Root 负责合流与执行。

## 已证断边与最小修复

父 research ab0e5f0b1184fed10df2858c9070d4396510317c 的 codex-rs tree 为 3e70d91482da8ebefe6caf4b76e50629636523c0，与已审生产树相同。四个旧文件全文核同，三个新路径在该树不存在；main e97eadd75d6da5222614c97b18b021cb025544c8 不改。

原 AgentdNeuronOwner 已共同持有 NeuronRuntime 与 NeuronInferenceControlPort，tick 委托原 InferenceControlModelPort。原 AgentdConfig/run 没有安装这个 owner，因此构造它不会进入 daemon 启动。

本候选增加显式 bootstrap，经原 Config 一次转移，装入原 required RuntimeTasks。四个父文件仅 +49/-0；新 task 204 行。生产总 +253/-0；真实 owner fixture +390；八例 +200。三个 patch 分组都 <=499 变更行且正反逐字重构。

| 文件 | 新增职责 |
|---|---|
| config.rs | Option bootstrap，默认 None；完整 identity 和重复安装检查；take 一次 |
| runtime.rs | 在原 run 启动事务中取出并调用同一 spawn_neuron_runtime；原失败 shutdown |
| neuron_runtime.rs | 附着 task/导出；原 tick、rollover、recover 原字保留 |
| lib.rs | 三个显式接口导出 |
| neuron_runtime_task.rs | 有界输入队列，原 owner 执行与原生命周期连接 |

## 必须由宿主提供的真实输入

Bootstrap::new 要求原已构造或恢复的 AgentdNeuronOwner、完整 AgentdIdentity 和容量 1..64；owner 仍要求原 runtime 与真实 inference-control port。没有模型/权重、校准、journal/witness、issuer、grant 或资源常量的自动创建。

嵌入者保留返回的 handle，把 bootstrap 交 with_neuron_runtime_bootstrap，再调用原 run。默认 CLI/env 路径仍 None，也不会产生 handle。这里闭合显式嵌入启动口，不宣称 CLI 已能自行找到部署模型。

完整 identity 包含 agent、spawn generation、Fleet/workspace/resources 和路径。Neuron body/model generation 继续保留原义，不等同于 Agentd 启动 generation。测试特意 body=7、spawn/model=1。原 subject/objective/NDU/body/frontier 与模型来源继续由原 runtime/port 验证，不从 UUID 或字段存在推定授权。

## 执行与失败语义

handle 先调用原 semantic_digest（原 feature 数量、Q24 值域、digest 门），再 try_send；队列满即 Busy，不自动重试。

task 在 tick 前后调用原 cancellation/automation_admission_ready。后者刷新真实 Fleet generation、workspace、registered resources，要求 Running、App Server/critical stores/required ports 就绪且 admission 未关闭。

数值、FinalUse、worker/control journals、Neuron journal 与 witness 仍由原 owner.tick 执行。原 runtime error 作为 Tick 保留；特别是 WitnessAfterCommit 不会改写成“未运行”。只有原输入的显式重试可走原 pending witness reconciliation，不再次推理。

若 tick 成功后 admission 已关闭，返回 AdmissionChanged，保留原 completed 历史结果；不把它当作当前 grant。响应 channel 丢失返回 CompletionUnknown，不能据此断言没有发生 tick。丢失接收者从不触发重放。全部 handle 消失时 required task 等原 cancellation，不提前成功退出。

原 tick 是同步的。这里只能前后观察取消，不能抢占同步后端；原 RuntimeTasks grace 不是模型的强制停止保证。本包装的排队/调度/内存费用不被记为零，也不把原 receipt 的计量范围虚构扩大到这些开销。真实 port 仍须满足原执行和资源合同。

## 八项真实 owner 行为测试源码

TEST_PLAN 固定八个完整名；目标为 codex-hepta-agentd lib、Unix cfg。必须真实编译并先列全八项；空 filter、旧 tests 或只编译均非通过。

成功链使用：
AgentdConfig → 与 run 同一 spawn helper → 原 RuntimeTasks → 原 AgentdNeuronOwner → 原 InferenceControlModelPort → 原 DurableInferenceControl / NeuronMicrobatchWorkerV1::run_authorized_feature_v2 → 原 FinalUse → 实际有限矩阵计算 → 原 feature receipt 和 worker WAL → 原 NeuronRuntime journal → 原 FileAnchorWitnessStore。

关闭后重新打开这些真实 journals/witness，并用原 recover_neuron_feature_v2 和 NeuronRuntime::recover 核同一结果。没有人工构造成功 receipt 绕过 owner。

测试矩阵为 5×2 Q24，固定输入 [Q,-Q/2]、精确 drive [3Q/4,-3Q/4,0,0,0]，保留原 sparse width>=5/top_k=1。测试签名、权重和校准均非部署输入。CPU/RSS 观测仍 None；已知内存数明确是 fixture payload，不称 RSS。

覆盖默认关闭、identity/capacity/duplicate；一次成功提交和重复拒绝；未就绪/错误 feature digest/真实 Fleet drain；原 FinalUse 签名拒绝；日志提交后 witness 一次失败及原输入仅恢复；执行中 drain 后保留历史完成结果；队列 Busy、无隐性重试和原 shutdown join。

App Server readiness 通过原 state hook 设置，不是实际 CLI handshake。本验收目标是安装 helper 与真实 tick/control/journal 行为，不推广为真实 encoder、部署权重、四模态生成或完整 NDU 控制已完成。

## 仍未闭合的生产输入

真实 encoder/model loader、权重与校准来源、可运行 inference-control port、当前任务输入及独立授权配置仍须由宿主显式提供。本层不能诚实推导它们，因此未加配置默认值。

本安装也不自动把 Neuron signal 转为完整未来 law、continuation g/c 或 decoder action；仍需各既有显式接口及单独验收。原 calibration/OOD/resource、selected tuple、subject/body/checkpoint、FinalUse/control reservation/worker WAL/witness 门保持原义；main/HIA/Native/研究实验不改。

## 验证状态

已完成精确父/当前 tree、全 immutable 文件回读、七目标正反 patch、三个 <=499 分组、八测试名与必要原 API 源码核对。未做 Rust parsing/rustfmt/Cargo/tests/H/model。实际结果为空。

SOURCE_EVIDENCE 分开文件字节与相关函数语义覆盖；不声称全仓语义审阅完成。
