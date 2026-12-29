# 宿主主线差异及产品接收边界

**同一 Rust 源码，无须因本段主线漂移移植测试。** 本次读取 GitHub 主线时冻结 [1f512e1b](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1f512e1bb72564a37a508e0dd18b3516ef8dc5ef)，对照已执行试验的 [f49b329c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c)。[两端比较](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c...1f512e1bb72564a37a508e0dd18b3516ef8dc5ef) 前进 56 提交，落后 0，净变更 279 个文件，其中新增 270，修改 9，Rust 文件 0。两端完整 `codex-rs` 的 Git tree 都为 `0a492d6f3207afb37e70f2963dc75603cec70870`，与 [CPU 试验基线记录](../causal_native_20261229/TESTS.json) 一致。源码相同不保证外部编译环境、依赖缓存或生产状态一致。既有测试成绩保留原始提交和测试补丁身份；未重跑整条新主线 CI。

## 变更清单

| 目录 | 净变化文件 | 范围 |
|---|---:|---|
| .github | 1 | HCSN 数值资格工作流，补随机更新输入及前置回归 |
| experiments | 85 | 条件 NDU 控制 15、编码抽象 14、矩风险 4、单侧矩界 12、残差控制器 40 |
| research | 166 | Cell 审阅与资格证据 113、rollover 分析 16、自然输入与 NDU 审计 37 |
| tools | 27 | 正权重 Q48 6、CPU 资格 3、更新风险模型和分析 18 |

[CI 输入核验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1f512e1bb72564a37a508e0dd18b3516ef8dc5ef/research/cell_system_review_20261229/ci_input_v2/README.md) 报告固定 39 个必需输入、8 个回归和单独更新风险 1,550/1,550。[Q48](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1f512e1bb72564a37a508e0dd18b3516ef8dc5ef/tools/hcsn/positive_weight_q48_20261229/README.md) 报告 151 个正权重的 Python 参考资格通过 195/195。两者都不提供新生产接收路径。[HIA 复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1f512e1bb72564a37a508e0dd18b3516ef8dc5ef/research/cell_system_review_20261229/validation/LATE_HIA_GUARD_INCREMENT.md) 限定在单函数、无借用、无环的无符号标量范围。另读 [Hepta 主线](https://github.com/TrillionniumFoundation/Hepta/tree/632c7a928a762b2de842fed56f4d658ad07ff675) 和 [hepta-runtime 主线](https://github.com/TrillionniumFoundation/hepta-runtime/tree/28bcc3cf2a51cd0614c21a414a2e81b784299f82) 均与各自原有检查点一致。

## 逐树覆盖

| 子树 | 文件 | 其中 Rust | Git tree 前 12 位 |
|---|---:|---:|---|
| hepta-neuron | 156 | 127 | 5d28d8759c02 |
| hepta-infer-core | 27 | 25 | 6212a73977f6 |
| hepta-types | 54 | 38 | a950cb0663a2 |
| hepta-agentd | 175 | 170 | adf289f05961 |
| hepta-infer-worker-host | 70 | 64 | e80614df78a1 |
| hepta-intelligence | 50 | 44 | ba688f3ad36f |
| hepta-learning-ledger | 56 | 46 | 998dbfce8ac3 |

对以上 7 个子树取非截断的递归 Git 元数据，逐层重建对象身份，合计 588 个文件，其中 514 个 Rust 源文件。另用原件复核 `hepta-neuron/Cargo.toml` 与 `Cargo.lock`。其全部直接依赖为表中的 infer-core 与 types，加上锁定的 serde 1.0.229、serde_json 1.0.157 和测试依赖 pretty_assertions 1.4.1。清单、工具链选择、workspace 配置、锁和本地路径依赖均在相同的上级树内。未下载外部 crate。

## 当前接口及仍缺的实证

1. [Agentd 配置](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1f512e1bb72564a37a508e0dd18b3516ef8dc5ef/codex-rs/hepta-agentd/src/config.rs#L549) 提供显式设置 provider 的入口，默认值为 None。[运行时](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1f512e1bb72564a37a508e0dd18b3516ef8dc5ef/codex-rs/hepta-agentd/src/state.rs#L658) 要求 runner 和 provider 同时存在，并核实实际 RunStart、调用 provider.build 和验证业务输入。未见本次改动增加生产接线。不能从声明了入口或测试夹具推断已部署。
2. [同步队列](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1f512e1bb72564a37a508e0dd18b3516ef8dc5ef/codex-rs/hepta-neuron/src/cell_inference.rs#L115) 先落准入、取得调度时间、调用端口，再记录等待时间。缺失计时在第 199 行阻止恢复。[分段接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1f512e1bb72564a37a508e0dd18b3516ef8dc5ef/codex-rs/hepta-neuron/src/cell_population_staged.rs#L132) 同时核对原准入时刻、完整请求和时间差。[真实 worker 桥](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1f512e1bb72564a37a508e0dd18b3516ef8dc5ef/codex-rs/hepta-infer-worker-host/src/cell_sequence_bridge_v1.rs#L66) 还要求已指派的普通请求、冻结计划、已选择来源和真实控制记录。取消后没有原计时的准入仍须保持未决。外部回执的成本字段本身不证明宿主时间。
3. [跨进程试验](../causal_reopen_20261229/README.md) 使用原日志和独立子进程，证明四个退出点按准入状态分别拒绝、恢复或重放。原始时钟夹具的扩展可测试 72 窗口，仍须绑定同一时钟代、同一操作和原准入时间。71 窗口缺少已发生调度的权威事实。真实接入还需独立观察者、签名终态、信用、保留或采纳决策和下一次真实消费。没有把进程退出扩展成断电或独立终端资格。
4. [泛型提案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1f512e1bb72564a37a508e0dd18b3516ef8dc5ef/codex-rs/hepta-neuron/src/cell_update.rs) 已覆盖 typed 内核。[366 项上游测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1f512e1bb72564a37a508e0dd18b3516ef8dc5ef/research/cell_system_review_20261229/typed_update/VALIDATION.md) 是已有源码上的独立执行记录，测试 learner 返回预设候选，后续格式化未再测。新主线没有增添生产替换和自动采用。[现有仿射编辑器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1f512e1bb72564a37a508e0dd18b3516ef8dc5ef/codex-rs/hepta-neuron/src/weight_edit.rs#L21) 限特征宽 256、输出 16。[研究型 V4 冻结投影](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1f512e1bb72564a37a508e0dd18b3516ef8dc5ef/codex-rs/hepta-infer-worker-host/src/model_worker_stem_v4.rs#L28) 及共享 Stem Q24 特征最多宽 512。三档新读出头均为 28 行，宽 1,026、2,050、2,562，不能整张直接交给这些接口。原测试的 36 项分数与延迟预测路径只能证明投影互操作。

## 复核方法

[SNAPSHOT.json](SNAPSHOT.json) 保存公开树条目、分组计数、路径状态串摘要和版本，不含提交人、设备、私有输入、日志正文或授权材料。[verify.py](verify.py) 用 Python 3.11+ 可直接离线重算两个根对象和共同 Rust 树，验证覆盖边界。提供 `--source` 再验基线依赖，提供带完整历史的本地 `--repo` 可独立比较祖先关系、全部变更路径和各子树。后者禁用惰性获取，使用只读 Git 对象命令，无须切换工作树。

```bash
python3 -B verify.py
python3 -B verify.py --source "$ORIGINAL_HOST"
python3 -B verify.py --repo "$FULL_LOCAL_CHECKOUT"
```

[RESULT.json](RESULT.json) 是带 `--source` 的实际结果。提交与根树对应关系、本次祖先关系以及变更路径来自 GitHub 只读 API；本地没有该仓完整 Git 对象库，未执行 `--repo`。只读快照模式本身不能独立认证上游提交或证明下游已安装。
