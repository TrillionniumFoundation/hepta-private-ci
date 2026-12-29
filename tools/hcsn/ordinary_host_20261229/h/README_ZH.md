# H 候选的宿主与观察者边界

**INT-02 仍未闭合。** H 保留 G 的单段已登记用户文本、令牌单位、真实选择与独立观察者约束，增加宿主管理的消费任务。实际构建以 `26686f182825bc04f05d9030b76ac55ed90c1e3a` 为底。已通过生产库和测试目标的离线类型检查。实际 Agentd 包按精确全名选择 20 项，全部通过。用例来自 G，同一组复跑不累加。未执行常驻服务、实际请求或恢复演练。

## 代码与证据

- `runtime.py` 在 G 上再改 5 个文件。相对新主线共 14 改 6 增，20 份 UTF-8 Rust 源文件，435,760 字节。每个路径、原版和目标 Git blob、长度与新内容 SHA-256 均在 `branch.json`。只有新增文件没有原版 ID。合入内容无需替换任何 hepta-neuron 文件。
- `proof-*.tsv` 保留 486 项 Git 模式、对象及相对路径，未变子树按 Git 树 ID 折叠。`verify_h.py` 从这些条目重算两次原始 Rust 树、两次 G 和两次 H 的精确 ID。还原层只对 G 的实际隔离副本补齐新主线的 10 项 hepta-neuron 增量和 H 的 5 项变动。新主线增量已经存在于 26686f，不应计为 H 的贡献。
- 实测 `receipts.json` 指向新的 H 子树，列出构建日志摘要、通过的测试名称及对应的 3 个上层依赖。原 609a 的 G 结果在上一级目录。校验过程不传输任何请求原文、密钥、端点配置或设备日志。

| 基底 | 原始 Rust 树 | 加 G | 加 H |
|---|---|---|---|
| 609a | `943bbe1ad909bef56b2cd645e038f1c41473aeae` | `2acbf83bfe1fa85411c4beec2d569c2e0bc06804` | `14a67768def33f45685e19254ea33331bcd88757` |
| 26686f | `9ab4449f864a1980701a543d692f1061be63c013` | `ff3fa3bf248692d581fd44985faf6f33cb19e915` | `cdff6fc2262477eca6af8cb80e68d20421657ded` |

## 实际接口与调用顺序

`interfaces.json` 对应 13 组、85 个静态调用点。这里的调用关系只表示候选代码提供的组合方法。原 CLI 继续调用原有的 `run`，未自动启用新入口。

1. 部署宿主通过 `AgentdConfig::load` 或已有环境加载入口取得真实 Fleet、身份、代际及写者锁。按已有接口提供 AuthBus 信任、外部重放检查点与 Objective 准入配置。安装其他业务依赖沿用既有策略。不能从请求内容创建信任根、候选目录或权重使用权限。
2. 由已有所有者提供 `UnixFinalUseAuthorizer`，用 `AppServerModelDriver::new(...).with_turn_start_authorizer(...)` 绑定真实模型和宿主。另配置 `UnixNativeTerminalObserverV1`。独立观察者、模型效果和实际评价结果不由本版本生成。`DurableInferenceControl::open` 使用原持久日志的单一写者并在打开时恢复。
3. `OrdinaryNativeWorkerV1::bind` 装配真实业务所有者、模型元组、Replay 来源策略、校准与评价、共享学习运行时及真实策略账本。组合闭包必须使用传入的同一提供者。H 额外保留弱引用，避免消费者本身延长生产者寿命。
4. 对已绑定的同一实例调用 `serve`，传入配置、原 arg0 分派路径、控制日志和本地回报接收器。`run_ordinary_agentd_v1` 在启动前重验提供者身份与依赖。宿主沿用运行时的 `spawn_required`、子取消令牌和退出回收。每条消息记录真实运行 ID，保留完整执行与捕获结果或具体错误。回报接收器需要有界、非阻塞，不能默默吞掉报告。回报写入失败会使必需任务返回错误。已签署的前驱或报告均不能自行触发自动重发。
5. 真实调用者使用原 `AgentdClient::objective_start` 提交既有认证请求。该接口的返回值描述准入。既有客户端默认超时为 2 秒，超时本身不说明宿主已停止。执行者消耗精确交接，完成后由独立观察者评价。需要单独部署和核验实际参与方。

## 观察者和正确性

`observer.py` 对应 `observer.json`。脚本复核源码并枚举必要条件，不执行被审计代码。4 类物理状态、3 个相关 Agentd 终态和 9 个二值条件组合成 6,144 个抽象输入，其中 3 种满足列出的必要条件。它们是 Completed/Succeeded、Failed/Failed 与 Interrupted/Cancelled，且九个条件都成立。该枚举没有模拟审签，也不主张三种状态都能到达。

- 观察者接收实际模型输出与精确绑定，传输层核验模型、线程、轮次、令牌数、关联和输出摘要等。原始签名请求与外部判定真值不会由物理完成自动产生。没有独立任务判据时，输出相同的执行不能据此推出同样的业务效用。观察者可签署 Pending、Censored 或 Terminal 语义结果。协议另有传输层 Pending 和 Refused，它们都可能表现为等待状态。
- 提交时重新核对真实 Decision、当前 Replay、运行绑定与账本。独立观察者的 Outcome 和关联证据需要由同一主体验证，控制人也须一致。这里证明的是两份材料的签署关联。观察者是否具备业务判据、能否与决策方保持独立，需要由现行信任配置和服务实测验证。
- `KnownCommit` 有两种账本恢复状态，包括已写入但见证尚未确认。即使内层是 `LedgerAcknowledged`，也可能是写入后来源复核失败，Agentd 返回 `AdmissionChanged` 后由 worker 保留的恢复凭据。正常确认和这条失败路径在原返回值中合并。故不能把该值作为现行准入、正确奖励、Credit、发布或采用资格。
- 历史查询只读原请求和存储的原响应，缺响应时 Query 不提交新任务。历史 Outcome 匹配不足以重新证明当前关联核准或当前可用性。一次查询未发现回执也不构成重新执行或重写账本的许可。

## 复算

在上一级目录运行。前四个参数沿用其 README 的固定检出，CURRENT 指向 26686f 的干净检出。以下命令只复算或生成文件，不启动任何业务服务。输出须使用独立的新路径。

```sh
python3 -B verify_all.py "$MAIN" "$ROBUST" "$RSI" "$LATEST"
python3 -B h/review.py "$MAIN" "$ROBUST" "$RSI" "$LATEST" "$CURRENT"
python3 -B h/runtime.py "$MAIN" "$ROBUST" "$RSI" "$LATEST" --diff "$H_DIFF"
git -C "$CURRENT" apply --check "$H_DIFF"
python3 -B h/branch.py "$MAIN" "$ROBUST" "$RSI" "$LATEST" "$CURRENT" "$H_FILES" "$H_INDEX"
```

从上级构建记录的 G 型隔离副本复现同一试验，须先完成上一轮所有构建，再复用该副本。运行如下命令。最后一行仅执行已列明的 20 项单元测试。输出中 `qualified=false` 持续表示真实闭环尚未取得资格。

```sh
python3 -B h/current.py "$MAIN" "$ROBUST" "$RSI" "$LATEST" "$CURRENT" "$H_JOB"
python3 -I -B "$H_JOB" apply "$NEW"
python3 -I -B "$H_JOB" check "$NEW"
python3 -I -B "$H_JOB" tests "$NEW"
python3 -I -B "$H_JOB" suite "$NEW"
```

## 未经验证的失效边界

绑定成功后仍需要由真实宿主实际调用 `serve`。控制服务先于最后的消费任务登记，启动中断和服务就绪之间的时序仍需实测。必需任务共用停机和回收策略，不能据此推断所有排队消息已落盘。原生预留之前发生进程退出、回报接收失败、观察者不可达、来源在写入后失效，均需实际恢复证明。当前试验没有闭合这些条件，也未证明新模型已在该路径执行。
