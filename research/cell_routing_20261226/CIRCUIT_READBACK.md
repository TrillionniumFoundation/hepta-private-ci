# 电路稳定性、量化读出和宿主状态的独立复核

这轮核对的是 #8823 截至 `99fc46b4c86f8b54a8a38c4499aa857cda95df3c` 的证据。测试补丁另放在 [8949fb0b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8949fb0b0b62078bfbaa4d8356f3ecf66ac266ff)。原提交保留，现有结果不能据此结算或晋级。

## 对训练路线的约束

对同一条观测序列，事后固定锚点的最小二乘目标每次都改善，先预测再观测的实际平方损失反而高于零读出。这里的特征恒定，输入、隐藏和输出宽度都为 1。这个反例只排除了从前缀优化直接推断未来预测收益的做法。

令 Q = 4096，y 交替为 5120 和 −1024。第 t 步收到标签后比较整数偏置 w 的目标

$$J_t(w) = Q^2 w^2 + \sum_{i=1}^t(Qw-y_i)^2.$$

初始 w 为零，奇数次更新后为 1，偶数次回到 0。奇数步目标下降 8,388,608，偶数步下降 16,777,216。每步部署的预测都由上一步的参数决定，每步绝对误差恰为 5120。八次累计损失 209,715,200，零头损失 109,051,904，多出 100,663,296。原始和修复版两份运行逐项相符。这一结果不提供用权重编辑替代全网络反向传播的速度证据。

## 原始数据复核

|范围|核对内容|可得结论|
|---|---|---|
|有理数电路|73 个成员，7 个源文件，56 条日志|按输入时刻和参数版本核算 32 次异步更新、8 个块、8 次切换和 5 次新增节点。末块包络为 709/65536。|
|原生增益|两段合为 164 个成员。从 stderr 配对 78 条事件|12 个控制中创建参数组 17 次，接受 12 次。检查 22 次，接受 14 次。只对给定增益表成立。|
|P01|三段合为 1007 个成员，90 条事件，16 个 HMCELL3 文件|先预测后给标签。逐次核对连续性、原始输出、量化目标与损失。修复版另跑一次，67 个反例或不完整输入全部被拒。|
|反馈|本地原包 371 个成员，两个内包各 2953 和 436 个成员|首轮 L01 整套仍为失败。保留两段各 60 次转移及 240 次成对返回。L02 至 L04 后续控制另计。|

两张固定的矩阵各自平方为零，交替相乘在第二坐标上的增益却为 4。带截断的状态在两个端点间交替。只在单个连接表上验收不足以支持任意切换。采用同一组正权重并检查全部允许的连接表是可用的充分条件。加权行和限制没有度量答案的质量，也没有自动给出真实读出、选路和反馈组合后的增益。

### 反馈的提交边界

L02 第二个请求未进入，已有一次真实成对返回，未发布状态。L03 先发布后写返回记录失败，状态保留。L04 首次转移正常发布，撤回时观察到真实锁竞争，发布先于撤回返回，后续尝试没有触发新 Rust 子进程或配对调用。三项合计 6 个子进程，5 次配对返回，15 次风险快照，2 次状态发布，1 条成功发布返回。原始复核程序起初把发布返回数当成发布数，从而拒绝了汇总。核对失败事件的 state_already_published 字段后区分这两个量。协议必须能从持久状态恢复，遇到返回丢失时不能直接重试。训练更新、普通宿主执行和生产授权都没有因此增加。

完整反馈包来自原存储机，未从仓库或公开发布页取得。读取程序只校验指定原包，忽略索引中的外部路径。归档包不随复核程序二次发布。

## 工程复现

- [#8823](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8823) 原分支若不设置 P01 证据目录，单测在开始采证时失败。另有 Clippy 和 Bazel 输入重复问题。候选只在未指定目录时使用独占临时目录。指定目录时拒绝重复使用，重跑前后 17 个文件相同。保留 1.96.0 下的算术次序，补齐缓存接口和调试期尺寸检查，两条测试臂均改为装箱持有。历史计时不能转用于新的装箱版本。
- 在 GitHub 回读后的 `8949fb0b` 上，两个库严格 Clippy 通过。普通测试 480 通过，2 跳过。Agentd 整包 352 通过，6 跳过。Buildifier 通过。三处宏展开使用的 50 个输入已检查无重复。完整 Bazel 构建和 Windows 运行尚未据此确认。
- [#8835](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8835) 的独立修复 [2e83d2cc](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2e83d2cc660a8623145d4be406b53cc04109318b) 在 19:35:38 至 19:47:05 UTC 从远端对象复验。严格 Supervisor Clippy 通过。自动化和监督器 328 通过、1 跳过，Agentd 库 299 通过。调用参数改由 TaskFlowEffectCall 和 CircuitGraphV1 分组，外部 Rust 调用方需要相应迁移。
- 对照 [上一轮接入复核](SOURCE_REVIEW.md)，旧提交 `d90963a92223e9d52926c12f94dc81fcb3eb1a9d` 补齐匹配的 CLI 后，首机 333 通过、19 超时、6 跳过，原参数复跑 352 通过、6 跳过。另一台同所有者机器首跑 334 通过、11 失败、7 超时、6 跳过。未放宽超时。这些整包运行与不同提交的通过数不相加。

在相应的 codex-rs 目录执行命令。最后一个独占采证目录每次需新建。复核原始归档时 REPO 指向上文的 #8823 原始快照。

~~~sh
cargo clippy --locked --offline -p codex-hepta-neuron -p codex-hepta-infer-core --all-targets -- -D warnings
just test --locked --offline --lib -p codex-hepta-neuron -p codex-hepta-infer-core --retries 0
cargo build --locked --offline -p codex-cli --bin codex
just test --locked --offline -p codex-hepta-agentd --retries 0
HEPTA_PREQUENTIAL_EVIDENCE_ROOT="$FRESH" just test --locked --offline --lib -p codex-hepta-neuron -E 'test(p01_actual_prequential_quantization)' --retries 0
~~~

从本文件目录执行读取器，使用 Python 3.10 或更新版本。

~~~sh
python3 -B circuit_math.py "$REPO" | cmp - circuit_math.json
python3 -B circuit_replay_check.py "$REPO" "$FRESH/P01" | cmp - circuit_replay_check.json
python3 -B feedback_retained.py "$ORIGINAL_FEEDBACK_ZIP" | cmp - feedback_retained.json
~~~
