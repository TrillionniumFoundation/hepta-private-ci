# Hepta 从事件采集到 Cell 输出的源码路径

[固定主线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/da9e4800954dba524804a4e5ad93ca60c29af66e) · [字节、包和标识符记录](hepta_rust.json) · [复核代码](source_scan.py) · [Chain 对照](CHAIN_SOURCES.md)

**至少有三条可用路径，不能把各自的成功直接拼成一份在线训练证据。** 原生终局学习有同机调用链，路由执行有跨进程历史记录，模型发布有专用的最终使用验收。仍需要同一次外部任务中允许的示范、训练更新、受控新模型、独立评价与真实消费。

### 覆盖范围

| 文件 | 路径数 | 不同内容 | 物理行 |
|---|---:|---:|---:|
| Rust | 6,970 | 6,935 | 2,708,249 |
| HIA 后缀 .hia | 29 | 19 | 9,975 |
| Cargo.toml | 239 | 236 | 13,608 |
| 主工作区 Cargo.lock | 1 | 1 | 18,834 |

全部路径按主线 Git blob 核对。对完整 Rust 范围做精确词形检索，含注释、测试、演示和代码字符串。跨文件追踪限于下述接口。主工作区列出 190 个成员，其中根目录 hepta- 前缀的 49 包合计 1,542 份 Rust 文件、623,411 行，含测试等。对这 49 包内的 155 项普通依赖和 29 项开发依赖按包名并集与版本核对锁文件，未发现单边差异。另有三个嵌套的模糊测试清单，未计作三个新工作区成员。没有从这些数目推断其他 141 包、目标特性、构建宏或设备已通过验收。

| 重点包 | 包目录内 Rust 文件 | 行数 | 直接普通依赖中属于 49 包的数量 |
|---|---:|---:|---:|
| agentd | 165 | 69,711 | 28 |
| neuron | 108 | 34,227 | 2 |
| infer-worker-host | 64 | 24,116 | 6 |
| learning-artifacts | 63 | 22,813 | 1 |
| automation | 49 | 29,893 | 4 |
| intelligence | 44 | 16,966 | 14 |

### 三条不同的接入路径

**同机终局。** [推理宿主](../../codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs)有可选采集和冷恢复入口。先同步记录请求，再交观察者。恢复时只做核对。[Agentd 配置](../../codex-rs/hepta-agentd/src/config.rs)持有可选 bootstrap。[运行时](../../codex-rs/hepta-agentd/src/shared_terminal_runtime.rs)将训练、发布、装入、预测分别交给既有拥有者，队列与驻留模型上限各 64。[共享终局](../../codex-rs/hepta-agentd/src/shared_terminal_cell.rs)读取指定来源，核对账本、数据集和使用范围，使用表格算子。另有[笔迹阶段模型](../../codex-rs/hepta-agentd/src/hcsn_pen_model.rs)。在全部 Rust 文本中，对 run_intelligence_with_durable_learning( 与 SharedTerminalRuntimeBootstrapV1::new( 的具体调用形态，发现的调用位于 Agentd 测试和测试支持代码。运行时具备入口，未取得用户日常请求启用该入口的记录。

**数值路由。** [智能路由](../../codex-rs/hepta-intelligence/src/cell_circuit_route.rs)要求子头共享编码器、代次、输入宽度与输出宽度。动作次序仍须另用语义模式约束。evaluate_selected 命中三份 Rust 文件，分别为定义、[单元与集成对照](../../codex-rs/hepta-intelligence/tests/cell_circuit_route.rs)和[工作区外的原生驱动](../../qualification/cell_circuit_route_20261208/native_driver.rs)。驱动将路由器输出、选择和激活的持久化与子图运行接在一起。[独立检查历史存储](ARCHIVES.md)确证 102 次调用的状态与记录，含弃权和预期拒绝。这一条并不证明前述终局数据用于生成该路由器。

**候选发布和最终使用。** [独立验收调用者](../../qualification/head_learning_contract_20261208/native_owner_probe.rs)将数值头与语义契约分开绑定。它实际调用撤回头准入、发布、冷加载与注册表复验。[最终使用](../../qualification/head_learning_contract_20261208/final_use_forward.rs)另有受控回调。该目录[历史报告](../../qualification/head_learning_contract_20261208/README.md)记录 27 次进程调用，其中 16 次拒绝在编码前发生，成功冷加载产生两个完整输出。这是上游报告，未计作本机重跑。测试拥有者、独立的输入与样例授权不能转为消费者资格。

### 在已有实现上接什么

1. 只让外部宿主在许可范围内投递可见动作、必要状态和终局，使用原有采集与撤回拥有者，避免再造并行权限账本。同一任务重试保持同一来源关联。缺终局时不学习。
2. [固定读出](PATCH.md)先在端侧影子运行。将语义契约、父代、聚合策略、更新后的读出和旧任务保持绑在一起。需要能从原始拥有者重开同一份候选、查到当前撤回状态并在最终使用期间保持条件有效。
3. [回路](MATCH.md)可选择少量同功能专家，先把真实边成本与强规则比较。数值一致只支持运算复核。Chain 接收还要独立核对任务、导出、评估、资源和结果消费。[统一错误计价反例](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/889fbb363a0e00a3ade0179576394ed165eaaf72/qualification/cell-routing-20261226/PRICING.md)说明只凭平均准确率计酬会遗漏损失。

复算时 HEPTA 指向固定主线且保留 Git 元数据与原始换行。Rust 检索为固定拼写，不能排除别名、生成代码、非 Rust 或外部服务。没有将源文件存在视为真实调用。

~~~sh
python3 -B source_scan.py "$HEPTA" hepta rust | cmp - hepta_rust.json
~~~

## 加入全部 Python 与 Markdown

[扩展清单](hepta_sources.json)在同一固定提交上逐件核对六类文件共 11,275 个路径，134,279,403 字节，3,373,177 行。新增 Python 2,352 份，1,920 个不同对象，469,567 行。Markdown 1,684 份，1,641 个不同对象，152,944 行。原来的包表和 Rust、HIA 词形命中子集逐项相同。这里的全量只针对复算脚本选定的文件类别。没有逐行审阅全部代码，也没有将其余文件归类为已验收。

在 33 个预选标识符中，未在 Python 或 HIA 发现同名标识符。该结果不能排除进程调用、别名、绑定层或外部提供者。沿文档找到三处对上线有直接影响的约定。

- [Lane E 流程](../../docs/lane-e/END_TO_END_LEARNING_SEQUENCE.md)区分待定、截尾和终局。没有观测到终局时保留待定，以零代替会改变收益分布。采集端还需要保留选择概率和可选集合。
- [共享终局验收](../../qualification/shared-terminal-owner-20261129/INDEPENDENT_REVIEW.zh-CN.md)分离已发布操作的历史核对、当前来源许可与真实执行。恢复一份旧收据不授予重新使用的权限。
- [发布映射](../../codex-rs/hepta-learning-artifacts/NATIVE_MAPPING.md)将宿主和库的工作分开。每个实验应标明哪个进程保存真实快照，哪个组件能代表消费者重新打开同一版本。

~~~sh
python3 -B source_scan.py "$HEPTA" hepta full | cmp - hepta_sources.json
~~~
