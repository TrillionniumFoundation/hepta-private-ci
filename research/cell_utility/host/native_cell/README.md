# 离线 Runner 的同一终态写入宿主和原生 Cell

**通过。** 两个合成来源在真实 openai-agents 0.28.0 Runner 上各完成一次主学习，贡献六个助手轮。只有原宿主和新增原生计算都成功才提交。在另一进程已读出、尚未交付时，撤回读取审批或删除一个学习来源都能阻止旧结果交付。只撤第二个来源的原生审批后，五个 Q24 值逐个恢复到第一个来源单独学习时的结果。

[计划](PLAN.md) · [事务接入](owner.py) · [Rust 计算](native.rs) · [独立读取进程](consumer.py) · [离线试验](exercise.py) · [核对](test_native.py) · [匿名结果](result.json)

## 接入范围

[既有适配器](../adapter/LIVE.md)能检查可见项目及整个 SDK 终态。[双用途会话](../../neuro_joint/student_teacher_dual/session.py)已有结构通道 Tap。此处直接复用上述两者以及 [Endpoint](../adapter/receiver.py) 和 [Controller](../controller.py) 的许可、时钟、去重、贡献和事务。没有启用额外的位置建议或用户线索。原[收件箱](../INBOX.md)在同进程线程工作，这次由全新的 Python 进程重新打开同一个临时数据库，调用另一个原生子进程进行只读比较。

另核对了[原生导入示例](../import_owner/README.md)以及它使用的 [ExternalSessionObservationOwner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bb826a44b29a15edfb3edafcae25be5f0c24461/codex-rs/app-server/src/external_agent_migration/session_observation.rs)。该观察器限定在已经选定的导入请求与修订上，观察批准本身没有学习授权。本次输入来自本机 Runner，未构造导入请求、读取历史文件或注册全局观察器。原生入口直接使用现有 Rust 数值接口。未改动 AppServer、SDK 或产品工作区。

[锁定预案](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bc440127c94e99b2b7ba1d23ce951916ad8613f9)后接入。[核心实现](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/87f7016d74cc5216e6d21765ddf6d6c9a3bc3f53)另行固定后复验。全部数据由本试验脚本生成，函数只返回固定合成标记。没有外部推理、真实人员资料或业务工具调用。

## 许可与写入

1. 宿主为每个来源分别明确批准适配器的 LEARN 或 SHADOW 租约。在同一租约上再明确批准本研究的原生用途。普通宿主租约、另一来源、另一用途、另一工具映射或另一原生程序不能替代本次批准。读取和学习分开。每个研究库绑定一个映射、关闭词项的设置、程序摘要和数值接口版本。
2. 一次流式运行只有一个事件消费循环。VisibleRun 检查同一 Agent、函数批次及每笔结果，还会对照最终完整项目和逐轮模型输出。宿主独立确认终态成功。结构通道验收后，扩展 Tap 只在内存记录每个助手轮的一项类别，普通答复、单调用或多调用。原生子进程没有权限凭证、用户文本、调用 ID、函数名称、参数或结果。
3. 仅对批准成功的终态，在本连接临时安装去重表插入触发器。Controller 完成终态检查并写入新单元时，在同一事务重新核验原生许可，再启动本机 Rust 数值程序。逐整数复核通过后才写入该单元的五行两列计数。原宿主继续写入自身结构统计。Rust 调用出错、SQLite 后续写入出错或宿主租约在操作期间到期都会阻止整个新单元提交。没有第二个数据库或异步待对账的模型副本。
4. 重放原单元不会再次插入，失败终态仅留下原宿主去重记录。撤回原生批准会删除对应计数并推进代次。由其他 Controller 连接撤回底层租约时，数据库中的常驻删除触发器也执行同样清理。只撤原生用途不会更改原宿主模型，重新批准也不能让已去重的旧单元自动补训。
5. 只读进程从私有管道接收本地测试授权，独立核对来源、用途、映射、程序及代次，汇总仍有效的计数。在事务外计算后，通过第二次事务重新核验，再交付五个数。两个屏障试验停在数值计算和第二次核验之间。一个撤销读者批准，另一个保留读者权利但撤掉一个提供者，两次均只返回拒绝。

## 实际原生计算

每个助手轮以此前历史决定五维独热输入。新轨迹从第一维开始。真实 sparse_tick 使用 Q24、宽度 5、top-k 为 1，衰减与抑制为零，检查前序和新检查点、当前序号、待校准及无执行权标志。历史状态由前缀显式编码，这里没有把仅激活一个坐标等同于学会了更复杂的时间记忆。

当前轮的答复或调用为二元独热目标。HeadStatisticsV1 在声明的 HeadLearningContractV1 下构造带偏置的 Q48 矩。某上下文的 Gram 对角元素除以 $2^{48}$ 得观测数 n，调用对应交叉矩除以同样因子得调用数 m。两类各加一，取 $(m+1)/(n+2)$ 乘 $2^{24}$ 后最近舍入，正中间向上。按五个输入方向写入 CellHeadV1 的调用行，另一行为互补值。SharedEncoderOwnerV1 绑定已经形成的独热特征，CellHeadV1.evaluate 独立核对每个结果。跨单元持久化的只有可加计数，读取时重建读出。Rust 的样本号仅在单次构造中唯一，跨单元的去重由宿主处理。

| 本步之前的上下文 | 首来源 Q24 | 两来源 Q24 | 只撤第二来源后 Q24 |
|---|---:|---:|---:|
| 开始 | 11,184,811 | 12,582,912 | 11,184,811 |
| 仅一轮，单调用 | 8,388,608 | 11,184,811 | 8,388,608 |
| 仅一轮，多调用 | 11,184,811 | 11,184,811 | 11,184,811 |
| 已有至少两轮，上轮单调用 | 5,592,405 | 5,592,405 | 5,592,405 |
| 已有至少两轮，上轮多调用 | 8,388,608 | 5,592,405 | 8,388,608 |

前一来源先并行、后单调用，另一来源顺序相反。每次均以答复结束。首来源尚未覆盖的上下文给出平滑初值 0.5。全部来源撤回后，即使仍有读取审批也拒绝给出分数。

## 验收结果和限制

- 七次独立读取有三次正常返回。学习用途试读、两次交付前撤回、全部贡献归零后试读均被拒绝。另用新合成来源把时钟推至租约外，交付复核拒绝，原生和原宿主统计都归零。
- 真实 Rust 子进程收到为故障试验专设的不完整数值序列时退出失败。另在原生贡献已写、原宿主统计最后更新时触发一次回滚。两次核对宿主版本、原生代次、贡献及去重数都回到操作前。同单元再次完整提交成功。中途停采、失败反馈和完整重复均未增加模型样本。
- 63 个短序列逐个核对学习与重建，另拒绝七种无效数值请求。两次独立完整重放的匿名结果逐字节一致。包含既有适配器、宿主和双用途会话的 52 项测试全部通过。核对 SQLite 逻辑转储未含预置原文标记及抽查的原始许可。未声称数据库页或内存物理覆写。
- 边界是同一受信任本机的专用数据库和管道。终态写锁涵盖一次 Rust 子进程，可能阻塞其他写者。读者的交付决策以第二个事务为准，不能追回此后已经释放的结果。撤回不终止正在运行的独立运算。当前对所有原生批准的删除均推进同一代次，因此也可能保守地拒绝无关的并发读取。没有持久化运行时神经元日志、模型发布、用户认证或部署性能保证。当前数值检查不衡量额外预测的实际价值。

## 本机复算

在 research/cell_utility 下运行。使用 Rust 1.96.0、Python 3.12、openai-agents 0.28.0 与 NumPy 2.3.5。DEPS 指向以[既有清单和锁](../../native/Cargo.toml)生成的 release/deps 目录，该目录中 codex_hepta_neuron、codex_hepta_types、serde、serde_json 各有一份匹配的 rlib。SDK_TREE 是[静态布局](../adapter/layout.py)指定的本地 SDK 源目录。复用已编译依赖，只链接本实验约 635 KiB 的可执行文件。运行使用临时私有目录，无需外部连接。

~~~bash
set -eo pipefail
w="$(mktemp -d)"
p=host/native_cell
python3 -B "$p/build.py" "$DEPS" "$w/worker"
export OPENAI_AGENTS_DISABLE_TRACING=1 OPENBLAS_NUM_THREADS=1
export HEPTA_CELL_BIN="$w/worker" TEST_LOCAL_AGENT_TYPES=1 AGENTS_SDK_TREE="$SDK_TREE"
python3 -B -m host.native_cell.exercise "$w/worker" | cmp - "$p/result.json"
python3 -B -m unittest host.native_cell.test_native host.adapter.test_adapter \
  host.adapter.test_live host.adapter.test_live_sdk host.adapter.test_offline_runner \
  host.test_controller host.test_ties neuro_joint.student_teacher_dual.test_session \
  neuro_joint.student_teacher_dual.test_sdk
~~~
