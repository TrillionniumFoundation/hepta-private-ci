# HCSN 分化后由 Cell 消费者独立复算、选择和回退

这个离线用例把「构造改过的权重」与「另一个任务确实按选中的权重计算」分开检验。它覆盖 compact 的一次直接改头。测试只在上游工作区的临时副本中增加集成测试和数据文件，所有执行回执为 `DENY_ALL`，Cell 仅允许 `abstain`。既有三档稠密模型的数值交接证据见 [causal_handoff](../causal_handoff_20261229/README.md)，这里不将 compact 的选择与回退结果外推到稠密档。

## 实测

[RESULTS.json](RESULTS.json) 记录固定 Linux 离线宿主的 Rust 1.96.0 集成测试摘要。1 项通过，0 项失败，测试运行 3.16 秒，编译用时 4 分 05 秒。编译器提示复用的物理执行端口字段 `reads` 在本用例未读取。原样保留通过测试的源文件。两个独立探针共启动四个子进程。正向探针的 Rust 均值为 0.22595524 → 0.14554907，反向为 0.17447234 → 0.28939411。四个均值相对 Python 最大绝对差 4.17e-07。

测试实际走通一次条件接受、一次拒绝和一次新代回退。两次完成标记均来自离线测试的下一任务。没有外部签名，生产采纳数为零。合成探针只检验分支行为，不足以决定真实告警候选是否能部署。

## 核验了什么

1. 主进程从固定字节表重建 6 层、宽 192 的 HCSN，共 900,892 个 FP32 参数。复用 [causal_execute](../causal_execute_20261229/causal_execute.rs) 的标量计算函数和 [causal_handoff](../causal_handoff_20261229/causal_handoff.rs) 的状态封装。每个输出头有 28 × 193 个 FP32 参数，占 21,616 字节。候选只把从零计的第 8 行乘 0.75，随后偏置加 0.225。两个头各自写入新临时目录。两个子进程都读取实际文件，校对重建值、原始全量权重及候选读出头摘要。
2. 每种探针独立启动评估进程和消费进程。评估产物 `HCSNVAL1` 绑定探针定义、两份模型标识与两份整数误差和。消费进程独立重跑标量推理，要求文件逐字节一致才执行选择。每个子进程有 90 秒上限。它们运行同一份测试代码，进程边界提供计算分离，未建立独立签名信任域。
3. 以真实源 Cell 两步调用建立来源。其 HCSN 隐态快照包含 1,152 对 Q24 状态和 8 个上一时刻输出，合计 9,248 字节。快照摘要作为单行数据集标识，模型编辑规则预先固定，未从该行拟合。候选与源共享循环主干、克隆输入适配器，读出头以新制品登记。三者分别绑定实际内容摘要和字节数。`CellParameterBundleV1` 管不可变制品，`CellCompatibilityBundleV1` 管状态兼容。用例显式核对二者的代号、代数、三个内容摘要和状态模式，再将两类摘要及当前 CAS 日志头绑定到本地选择记录。
4. `FrozenLearningScopeV2` 限定为 `Cell`。合格候选由 `propose_cell_update` 生成有类型的提案，随后通过 `CellParameterBundleOwnerV1::append` 追加。兼容性计划采用 `Reset`，以冷启动的完整隐态摘要为目标。未合格候选走 `NoUpdate`，跳过提案，继续精确使用第一代。两个分支分别记录 7 条和 6 条迭代回执，均通过 `LearningIterationCoordinatorV1::from_snapshot` 重新核对冻结范围和 `UsedByNextTask` 终态。
5. 下一任务使用新分区、选定的权重和独立 Cell owner，依次进入、推理、决策、提交，重复请求须精确回放。首步用相同探针检查 28 个输出，采用时只允许第 8 项变化，保留时全部逐位相同。第二步核对读出值确实进入延迟预测通道。采用组再走 `rollback_to_old_bundle`，以第三代恢复第一代字节，第三个分区重新计算并逐位还原初始首步输出。第二代历史回执可以重放，不能重新充当当前头。

## 正反对照

下一事件的第零通道正负号给出二元目标。每条轨迹恰有四个预测点。令 `Q = 2^24`，把第 8 项概率四舍五入为 Q24 整数，累计四个整数平方误差，除以 `4 × Q²` 得 Brier 均值。只有原始均值减候选均值严格大于 0.01 才接受。两条轨迹刻意让同一个编辑分别获益和受损，目的是检验消费逻辑和错误方向的否决能力，无法由此推断泛化。

| 合成轨迹 | Python 原始均值 | Python 候选均值 | 选择 | CAS 记录数 |
| --- | ---: | ---: | --- | ---: |
| 下一值始终正 | 0.22595523 | 0.14554892 | 二代 Reset，随后三代回退 | 3 |
| 下一值始终负 | 0.17447276 | 0.28939395 | 保留一代 | 1 |

[LOCAL.json](LOCAL.json) 是 NumPy 从已登记 compact 模型复算的单独对照。Rust 逐项累加与 NumPy 的底层浮点运算顺序可以不同，跨实现要求每个均值绝对差不超过 0.0002，且选择一致。Rust 子进程之间须逐字节一致。

## 拒绝条件与上游边界

- 两组均对换头候选尝试 `Preserve`，必须得到 `IncompatiblePreservedState`。日志中的 `preserve_rejected=2` 只计这两个候选。三代回退还会重做一次同样的拒绝断言。上游 [cell_bundle.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-learning-artifacts/src/cell_bundle.rs#L247-L259) 比较完整组件。即使主干、状态维度和状态语义相同，换头也不允许原样保留。先前的编辑后保留隐态只支持数值层探索。若要迁移，需要独立合格的 `Migrate` 转换及检查点证明。
- [参数 owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs#L66-L179) 拒绝伪克隆、过时前驱及过时回退。发布和回退的相同操作精确重放。计划回读拒绝错检查点。[迭代协调器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs#L166-L271) 拒绝重复角色、错误责任人、同一次任务充当下一次使用、越界换主干、否决后强行选择新头。
- [Cell 更新](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-neuron/src/cell_update.rs#L59-L81) 只返回提案。测试中角色 ID 互异，选择与回读证明由同机测试构造，参数 owner 的日志在消费进程内存，临时文件会清理。未测试跨机器提交、持久化参数日志、外部认证、生产发布或部署。资源预算、校准、耗时及信用字段是接口占位值。
- [独立签名选择](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-learning-artifacts/src/selection.rs#L1-L7) 要求外部签名和已认证的当前注册表。[Agentd 同机共享 Replay](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-agentd/src/shared_terminal_cell.rs#L1-L7) 的基线是表格算子。这里没有启用这两个路径，也没有调用真实 provider 或授予任何外部动作权。

## 复核

[SOURCES.json](SOURCES.json) 列出 29 个上游 Git blob 与 9 组子树。固定宿主为 `f49b329c`。复查的主线快照为 `f8348ee4`，八个相关子树完全一致，另列的 `hepta-bellman-operator` 已变化。运行器锁定固定宿主全部 10,449 个普通文件。使用全新、已审阅且离线依赖齐备的 `codex-rs` 工作区，Rust 1.96.0 和 Python 3.10 以上版本。NumPy 和同级模型目录只用于重算数值对照。

```sh
sha256sum --quiet -c SHA256SUMS
python -B build.py
python -B run_consumer.py --check
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B numeric.py | cmp - LOCAL.json
python -B run_consumer.py "$PRISTINE_CODEX_RS" "$NEW_DIRECTORY" "$TOOLCHAIN_BIN"
```

前三条只核验本地文件。最后一条在全新目录复制校验过的源码，只追加 `hepta-intelligence/tests/causal_consumer.rs` 与 `compact.hex`，调用 `cargo test --offline --locked -p codex-hepta-intelligence --test causal_consumer` 的精确测试入口，不改生产清单和锁文件。完整参数见 [run_consumer.py](run_consumer.py)。
