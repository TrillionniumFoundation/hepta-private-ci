# Strict source-retention 独立只读审查

日期：2026-12-04。审查对象：本轮候选 `/tmp/hepta-work-53623e2a` 的 strict source-retention 改动。初始审查基准 HEAD 为 `5e462866fca29675b667cf670cad137d8807ad3f`；该 HEAD 后的六个 Rust 文件是本次被审 diff。它不是生产 main 的完成声明。

**审查方式：只读源码、测试内容和原执行记录检查，不修改实现，不执行或重复开发 agent 的 Rust/native suite。** 最终源码结论：在声明的有限分组保留、身份绑定、proposal/replay 范围内，未发现 functional blocker。已将下述审查绑定到最终六文件；其字节与开发 agent 原生成功测试输入一致，完整身份和证据边界见第7节。

## 1. 此改动实际增加的保证

新增独立 `cell-head-action-only-onehot-per-source-retention-update-v1` profile。它为 SourceSet 中每个**规范化后的声明来源 contribution** 绑定一个非空 paired holdout group，要求每组 action logits 对固定 one-hot targets 的平方误差和不增加，同时保留原来的 aggregate loss、每输出 delta、原正确 argmax 不变、冻结 value/uncertainty/abstain、冷解码和 exact-request replay。

旧 aggregate profile 的对外语义保持不变。新增 constructor 没有伪造 supervision、修改原 SourceSet 所有权声明，或把相同数值候选转成授权对象；候选和尝试 readback 仍为 DENY_ALL。

保证的精确定义为：给定本次已声明、不可变、有限的分组 \(R_s\)，

\[
\forall s:\quad
\sum_{r\in R_s}\|f_{candidate}(x_r)-y_r\|_2^2
\leq
\sum_{r\in R_s}\|f_{parent}(x_r)-y_r\|_2^2.
\]

比较对象是实际整数 head 输出与同一组固定 targets，未将 encoder、target law 或 source membership 在比较中重定义。

## 2. 内容与来源绑定复核

### 2.1 完整来源覆盖

`CellHeadSourceRetentionGroupV1` 的字段私有，只能由 `from_rows` 构造。group 保存原 statistics 的 context digest、**完整 statistics digest**，以及按照 row ID 规范化的 paired-row 内容承诺。

strict constructor 要求：

1. 传入 SourceSet 与实际 binding/parent/consumer scope/全部 training rows 精确一致。
2. group 数量等于 `sources.contributions().len()`；每个 group 的 context 必须存在于规范化 contributions 中，且不得重复。
3. group 的 statistics digest 必须等于该来源当前完整 contribution 的 digest；仅相同 context、换行、改标签或不完整 shard 不足以通过。
4. 每组非空，总 retention 行数至多256；各组 row IDs 不重复，总数等于实际 dataset retention 数。
5. 对实际 dataset 的每一行，从 group row map 中恰好移除同 ID，并重新计算 paired-row digest 验证。

在有限私有 constructor 不变量下，2—5 给出一一覆盖：没有漏来源、空来源组、跨组重复行、额外组行或未分配的 dataset 行。实际执行保存 `row_sources` 索引数组，索引来自规范化来源位置，不再依赖调用者之后保留或修改 group 对象。

### 2.2 paired-row 内容承诺

row digest 包含 row ID、source assertion digest、parent 与 candidate 两边各自的 encoder、generation、input digest、feature digest、完整 feature vector，以及全部 targets。

原 `build_bound` 继续验证两个真实 private batches 的 head/cell 接收资格、相邻 generation、共同 feature ABI、相等 input/features、one-hot target shape 和范围。group 本身不是 feature capability；它承诺的是这些数值内容，不能从 group bytes 重建有权执行的 batch。

所有 retention 输入仍被原 common path 对**整个 SourceSet 对应的全部 training** 排除。跨 group 的重复 input 也被 dataset 全集检查拒绝。即使调用者重新生成了“匹配污染数据”的 group，仍不能绕过共同的 train/retention 和 retention/retention input 检查。

### 2.3 排序与分片稳定性

SourceSet 的 contributions 原本按 context digest 规范化；同 context 的 shards 通过严格单来源 merge 合并，integer moments 和排序后的 row identities 不受 shard 顺序影响。

strict constructor 再按 context 排序 groups，组内 paired rows 按 row ID 排序。因此只改变 source/group 顺序、或以相同原始行重新分片，不改变 group context、proposal base 或 dataset identity。新测试保持实际 dataset 行序不变，直接覆盖该承诺。

这并不宣称任意排列原始 dataset vector 都产生相同 dataset digest：既有 raw dataset serialization 仍保留其行序。文档中的 order stability 应保持对 source/group 表示的限定。

### 2.4 撤回绑定

group 绑定 normalized contribution 的完整 digest，而不是仅绑定 source context。撤回一个训练 row 后，即使 source scope/context 未变，statistics digest 已变，旧 group 必须拒绝。重新用剩余完整 contribution 构造 group 后才允许新的 proposal。

完整撤回某 source 改变 contributions 数量/集合，也不能复用原 groups。把一个来源拆成多个 shard 不会增加独立阈值组；用 incomplete shard 创建的 group 与规范化完整贡献 digest 不同，constructor 拒绝。

## 3. 反例已转化为有意义的回归测试

此前精确反例不是任意制造 candidate：它由相同 ridge fitter 实际可达。其 action0 parent 为 \(-3x/4+3/4\)，\(\lambda=2\)，三个 \(x=-1/2\)、action1 targets 和三个 \(x=+1/2\)、action0 targets，得到 candidate \((9/16,7/16)\)。测试使用两维 feature 的第二维0承载同一构造，不改变一维正规方程。

| 保留行 | parent squared loss | candidate squared loss | 单组变化 |
| --- | ---: | ---: | ---: |
| A：\(x=0\)，action0 | \(1/8\) | \(49/128\) | 增加 \(33/128\) |
| B：\(x=1\)，action0 | \(2\) | \(49/128\) | 减少 \(207/128\) |

总损失下降且 A 原正确 argmax 不变，旧 aggregate profile 应放行；新 strict profile 应在完成两边真实保留评估后拒绝。测试还要求 failed attempt 原样 replay、无 candidate artifact，修改 request 的重试产生 CommitConflict。

新测试源码确实调用原 SourceSet fitter / `propose`，检查 Q24 精确输出和精确整数损失，而不是仅测试一个重写的独立判定函数。**本独立 reviewer 没有执行该 Rust 测试；运行结果必须由开发 agent 的原生记录提供。**

其余六组测试源码覆盖：正例冷输出与 replay；来源/组排序和 reshards；缺组/未知来源/重复来源/部分 shard/额外行拒绝；paired source/target/features/generation 变更；撤回 stale group；跨组/训练 input 污染；membership 改变身份；step/memory 一少即拒绝、精确预算接受。

## 4. 预算、算术与旧路径兼容性

新增计费模型为 \(2r+s\)：每个 retention row 把已有两个 row-loss 和加入其 source accumulator，每个 source 最多一次比较。它复用同一次 parent/candidate head 评估，没有为每组重新跑 head。`.any` 提前拒绝时可能少比较一些来源，计数仍是上界。

增加的 payload bound 为768 bytes：至多256个单字节 row→source indices，以及16组、每组两个 u128 accumulators（512 bytes）。context 排序、group hashing、临时序列化和借用数据在 constructor 外围成本中，和既有 profile 一样不在 proposal numerical meter 内。

`steps_bound` 是声明的 solver/inference/group-work 模型，**不是全部 CPU 指令或端到端计费**。初版注释一面说计 source comparison、一面排除 comparison overhead，已由开发 agent 修成排除 *other comparison overhead*，不再把明确计入的比较笼统排除。

原全局累积改为先累积每行 loss 再加到总 loss；在本 bounded integer domain 内加法等价，未改变旧 global threshold 的语义。每个有效 head 输出受 Q24 范围约束，有限行数/输出数的平方和远小于 u128 上限；本变化不引入溢出路径。

新 strict constructor 先完成共同 build，再增加其独立 steps/payload bound，最终 request preflight 使用增加后的值；新测试分别检查 one-less step、one-less memory 均不开始 attempt，精确预算可用。solver plan 中的 MAC 上限继续仅约束 solver，没有把组策略冒充另一种 ridge 目标。

## 5. 这个保证不等于哪些更强结论

### 5.1 平方误差、动作准确率与用户收益不同

新增条件约束 observed logits 对声明 targets 的平方误差和。原有逐行规则还保护已见且原正确的 canonical argmax。二者都不证明概率校准、任务成功率、长程工具效果或真实用户收益；这些需要相应真实 outcome 和独立评估。

严格约束也可能拒绝提高总体 accuracy 的候选：原错误行的 logits 平方损失增加，或其他已正确行的 margin 变小，都可能改变 squared loss 而不与 accuracy 同向。不能把本 API 命名/报告升级成“每个用户效果绝不退化”。

### 5.2 contexts 不等于 users 或 grants

group membership 是宿主声明，私有对象只是防止构造后悄悄改内容；`source_digest` 不等于 source context，更不自动等于真实 Memory support。API 可以在显式改 membership 后得到一个**身份不同的新 proposal**，它没有验证这项声明在现实中是否真实。

一个 source context 可以包含多个 Memory dependencies，同一 Memory grant 也可以被多个 context/run 引用。因此其完整覆盖不能替代真实 Memory owner、当前 Replay purpose、独立 ModelUpdate lease 或合法 row projection。新测试明确允许声明重新分配后生成新 identity，并拒绝复用旧 request；这种设计没有把身份承诺伪装成授权。

### 5.3 per-group 0 是显式严格策略

每组 loss increase 上限固定0是本 profile 的政策选择，不是数学定理要求所有训练系统必须如此。它可能降低接受率，尤其来源目标冲突或同一表示不能兼顾各组时。

不保证存在一个相对于 parent **所有组都有益**的 changed candidate。父模型本身满足 nonincrease，但特定 ridge objective 的唯一 proposal 可能不满足所有组约束，或唯一可接受解只是原模型。现实现只是在候选不满足时拒绝，不执行 Pareto 搜索、任务加权、分裂 cell 或路由重构。不得用不断延长实验时间保证会出现可接受的新模型。

另外，反复把同一 holdout 用作编辑选择会使它成为开发反馈；本地 group gate 不产生独立样本，也不证明未知任务/未来用户泛化。

## 6. 剩余事项

在本次 bounded profile 范围内没有发现尚需修复的功能性问题。原生执行结果和最终字节身份已完成只读核对；本 reviewer 没有重新跑测试。

真实 provenance/consent、durable admission、运行时 adoption、FinalUse、跨用户总体收益与计费归属仍独立未闭合，详见 `OWNER_SOURCESET_INTEGRATION.zh-CN.md`。当前 strict diff 没有新增这些权限，也没有破坏原 DENY_ALL 边界。

## 7. 最终字节身份与原执行记录

**状态：最终六文件绑定完成。** 本 reviewer 逐文件读取当前候选源码、计算 SHA256，并与原 `initial-format.json`、`test.json`、`fix.json`、`final-format.json` 的六项身份逐一核对，全部相同。相对初审只读快照，四文件逐字节不变；两个新文件只发生已逐段检查的 rustfmt 换行、尾逗号和等价 block 排版，没有行为变化。

表内路径相对于 `codex-rs/hepta-neuron/src/`。开发 agent 随后将相同六文件冻结为源码提交 `2baac158a934ca88402ce8e47ff9aaccc82f5289`，tree `ca5ac2fe4c41748c1d3f76c348ad86675af3faef`；本 reviewer 已只读核对该提交的六文件集合。审查以此固定提交和下列最终内容身份为准。

| 最终文件 | Bytes | SHA256 |
| --- | ---: | --- |
| `cell_head_update.rs` | 18340 | `6de22e28ac91fd4006677e080d40ac8f419188251356f00c641421a8166723b5` |
| `cell_head_update_data.rs` | 11062 | `278a931e0a86fc16ed5ad0adeaf6fe96c2f0487859ce8d705e69721abc02a28f` |
| `cell_head_update_source_set_tests.rs` | 12190 | `b28d83554a63e15136f7ddc6ae5a2e8660d40e4ebdecf4ade93beaa6e5961cc8` |
| `lib.rs` | 21397 | `7c50f6cd427ce44fa860b5e39ec13ae2036c3bd87edd5b41cc9fbf6a1b09af2d` |
| `cell_head_update_source_retention.rs` | 8163 | `850569e77c93ba2f95b790355033b2a190cb8b9e456c61b57d01c184cfd057a4` |
| `cell_head_update_source_retention_tests.rs` | 14037 | `059cbe5252b139f4aa644db324c038d3f32258819378d15217126caab8a2d168` |

原执行记录位于 `/tmp/hepta-source-retention-53623e2a/`。本 reviewer 只读核对到的结果：

- 原任务 `1a2431dfb71-e37d-b983` 的 `test-terminal.json` 为 succeeded、exit 0、output complete/durable。原命令为 `just test -p codex-hepta-neuron --locked --offline --test-threads 2`，命令 wall 58.544568秒；原 `test.stderr` 显示 **395 tests run，395 passed，0 skipped**。该输出 SHA256 为 `65b329b78817160eef51dfd0111b9a6cd19400e6beea945e4f7dc1b9cb94537c`。这不是模型效果或生产授权评估。
- 独立读取并解压原 `test.before.json.gz` 和 `test.after.json.gz`：两份完整记录均为11721项，内容完全相等；原 `test.json` 的六文件 SHA 与上表相等。
- 原 `fix.json` 记录 `just fix -p codex-hepta-neuron --locked --offline` exit 0、wall 31.983832秒、changed为空、11721项 source unchanged；其六文件 SHA 与上表相等。
- 原 finishing 任务 `1a24321138f-e37d-b9d2` **确实 timed_out，exit 124**。该失败记录保留，不能写成全流程一次成功。开发 agent 的恢复记录说明它在 final-format 之前的完整清单扫描超时，final fmt 输出文件尚不存在；之后只补执行该未完成的 final fmt，没有重复 test/fix。
- `final-format.json` 记录 `just fmt --base HEAD` exit 0、wall 0.761871秒；六文件与已测试字节相等，Git changed/untracked 路径集合恰为这六文件，`git diff --check` exit 0。最后一步用六文件 hash 加精确 Git 差异集合核验；它**没有宣称又完成了一份11721项全量 final manifest**。该 JSON SHA256 为 `bdf612ebc711e7bf32c4d843a1bed982983cc061431b0d4585dea12ee36a42d2`。

上述 native receipts 记录逻辑 base `5e462866fca29675b667cf670cad137d8807ad3f`、base tree `209000a94424fc1a79267d76efbc30bf0e2da0e8`，原完整输入的 `replay_parent` 为 `5a8aed26cdc7ccb720f7dd92c5cd54f808e2278a`；不把其中任一个名称冒充生产 main 或新的运行时部署。

初审快照元数据仍保留于 `/workspace/scratch/53623e2abe11/research-notes/strict-source-retention-reviewed/REVIEWED_IDENTITIES.json`。最终独立审查结论只覆盖本报告限定的数学/内容绑定行为；没有继承旧 owner checkpoint 的资格，也没有新增真实 source permission、durable integration 或 FinalUse 的完成声明。
