# Stage12 R1：完整 Temporal cohort 当前切面只读聚合独立审查

## 结论和版本

固定基线：`bbe8fdf9236934a1c8a708f7db6d6cb7bb884acc`。审查 R0 后发现一项具体测试编译阻断，作者已在 R1 修正。本次逐字核验修正后，**未识别出新的必须修改的生产语义或 Rust 可见性问题，可进入实际编译、格式及测试门**。这不是 Rust 编译通过或六项测试执行通过。

- R1 transport：`be123ada59ec5613d15fca961e6e8b9bf4737a50`，169525 bytes，SHA-256 `01b3e4b12a4d097078a2bc9f1e1e1640721a5a78ccb848fe08fcb8178d85f2d7`。
- 生产：`887868084ffc416176848d6d31cc1dc41fed5618`，7510 bytes。
- R1 测试：`a8127b684c93fd40c998215db53539c41ccd4e82`，14279 bytes。
- R0 测试：`2cfe4a1741ac85ad9f7e7c27da87bc158b2f7732` 已被该修正取代，原件保留。
- 审查者没有修改候选源码，没有运行 rustfmt、Cargo、Bazel、git apply、模型或科学 worker，也没有更新 Git ref。

已独立读取六个候选 Git blob；四个原父文件和固定基线的 blob/内容均相同。四份 unified patch 的原始行号、hunk 长度、上下文均逐行解析核验，在内存应用后与对应候选完整一致。这是文本身份核验，不冒称执行过 git apply。固定根 AGENTS 已读取；codex-rs 和 hepta-neuron 目录没有额外 AGENTS 文件。

## 1. 已发现并修正的问题

R0 新测试文件使用了 `Ordering::SeqCst`，只导入 `AtomicUsize`，没有导入 `Ordering`。

实际模块链是：

`cell_journal::tests::temporal::v2::split::cohort_moments`

`cell_journal_tests.rs` 虽导入 Ordering，但下一层 `cell_temporal_journal_tests.rs` 只 `use super::Fixture`，没有 `use super::*`；此后 v2/split 的 glob 导入不会把缺失的祖先名字补回来，crate 根也没有该导入。因此不是一个“可能由 super 自动带入”的风格问题，而是明确缺少类型名字。

R1 唯一源码变化是新测试加入：

```rust
use std::sync::atomic::Ordering;
```

本次把 R0 字符串按这一处插入变换后，确认与 R1 测试完整逐字相等。生产和四父补丁未变。原 pretty_assertions 的显式 assert_eq 导入仍在，避免此前遇到的 glob 宏歧义。

## 2. 完整 cohort 映射

生产入口只接受 `expected_genesis` 和不可信查询键：scope、operation ID、semantic request digest。没有接收调用者裸 checkpoint 或统计量，也没有公开结果构造器。[生产候选](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/887868084ffc416176848d6d31cc1dc41fed5618)

首先通过原 journal 的 `split_genesis_receipt` 要求健康状态与当前独立 witness，且 expected genesis 非零并完全相等。普通 CJ03 journal 没有此 genesis，不能进入该路径。

查询数须在 2..=64 并等于原冻结 specs 数。随后按原 specs 顺序逐 scope 查找，要求恰好一个对应键。结合数量相等，这排除了遗漏、重复和混入外部 scope；查询顺序可以任意，但输出 members 始终保持原 admitted table 顺序。

这个集合完整性依赖的原 genesis 合同也已核对：每个 child 非空，局部索引个数等于该 child width，所有 source 坐标互斥且完整覆盖，source width 至多 256；scope、完整 definition、原 frontier/epoch 以及有序映射都在冻结 payload 中验证。Stage12 没有重新定义映射，没有把 public projection 列表当作已认证 genesis，也没有第二次打开活 writer。[原 split 验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe8fdf9236934a1c8a708f7db6d6cb7bb884acc/codex-rs/hepta-neuron/src/cell_split_typed.rs)、[原 genesis 打开与恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe8fdf9236934a1c8a708f7db6d6cb7bb884acc/codex-rs/hepta-neuron/src/cell_journal_genesis.rs)

对标量求和和计数，坐标排列本身不改变结果；原 genesis identity 仍保留了排列及成员来源。这个 API 没有输出重新拼接的全局向量，也没有声称恢复父 receipt 或父逻辑轮次。

## 3. receipt、checkpoint 与 prediction 的来源链

每个成员使用原 `witnessed_checkpoint`，不是调用者提供的 `CellWitnessedCheckpointV1`。已核对其原检查顺序：

1. 拒绝该 scope 的 pending inference。
2. 从原 owner 读取当前 snapshot，要求实际 checkpoint。
3. 按 operation ID 和 semantic digest 查询原 retained receipt。
4. 比对原 definition digest、scope、source frontier、bundle，以及 `receipt.checkpoint_after == current checkpoint.digest()`。
5. 读取当前 independent witness，要求等于原 shared head。

因此种子、reset 后尚未 commit 的状态、被后来 commit 取代的旧 receipt 都不能充当当前成员。[原 export](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe8fdf9236934a1c8a708f7db6d6cb7bb884acc/codex-rs/hepta-neuron/src/cell_journal_export.rs)

数值配对另外有两条真实保障：

- **fresh commit**：`CellPartitionOwnerV1::check_commit` 要求 receipt 内 drive/prediction 与原 proposal tick 逐值相同；durable journal 用原 kernel 重新校验 checkpoint。
- **cold replay**：codec 直接从保存的原 tick 重建 receipt 的 `CellRepresentationV1`，再用同一 transition 校验 checkpoint。它没有从另一个公开数值容器恢复 prediction。[原 owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe8fdf9236934a1c8a708f7db6d6cb7bb884acc/codex-rs/hepta-neuron/src/cell_owner.rs)、[原 codec](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe8fdf9236934a1c8a708f7db6d6cb7bb884acc/codex-rs/hepta-neuron/src/cell_journal_codec.rs)、[原 transition](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe8fdf9236934a1c8a708f7db6d6cb7bb884acc/codex-rs/hepta-neuron/src/cell_journal_transition.rs)

还检查了“相同数值却属于旧 epoch”的边界：原 `operation_digest` 包含 writer_epoch、revision、operation ID 和原输入；Temporal checkpoint 又绑定该 operation digest、drive/prediction、序列、时钟等。所以“重置后 Q61 数值相同”不等于 checkpoint 身份相同，不会仅凭数值重用旧 receipt。[原 binding](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe8fdf9236934a1c8a708f7db6d6cb7bb884acc/codex-rs/hepta-neuron/src/cell_binding.rs)、[Temporal V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe8fdf9236934a1c8a708f7db6d6cb7bb884acc/codex-rs/hepta-neuron/src/temporal_trace_v2.rs)

## 4. 当前切面、独立 epoch 与 fenced 语义

在整个调用期间持 `&self`，合法 Rust 调用者不能同时通过同一个 owner 做 mutable journal 更新。每成员观察通过原 witness 检查，所有成员完成后还再次读取 witness，必须仍等于本次捕获的 shared head。最后一次独立 witness 读取是观察点；它返回之后外部 witness 仍可能推进，所以结果不提供持续 freshness。

不同 child 可以经过合法独立 reset，各自有不同 writer_epoch、frontier、sequence 和 monotonic clock。Stage12 保留这些原字段，没有要求所有 child epoch 相同，也没有因为一个合法 reset 就误拒整个 cohort。反过来，它要求每个 child 当前都有可配对的实际 decision，不能拿 seed 或 reset 空状态凑齐集合。

fenced 只读语义在源码上成立：`split_genesis_receipt` 和 `witnessed_checkpoint` 要求健康/当前 witness，而不调用 `require_writable`；原 fence 保留历史 receipt 和 checkpoint，写路径则继续受 `PartitionFenced` 限制。新入口没有发布、训练、动作或路由能力。[原 fence](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe8fdf9236934a1c8a708f7db6d6cb7bb884acc/codex-rs/hepta-neuron/src/cell_journal_fence.rs)、[原 owner 读写分界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe8fdf9236934a1c8a708f7db6d6cb7bb884acc/codex-rs/hepta-neuron/src/cell_owner.rs)

**覆盖边界：六个新测试没有实际创建并观察一个已 fenced 的 cohort child。** 本项目前是对原调用链的静态核验，不应在资格表里写成新聚合接口的 fenced 回归已执行。若后续要主张这一组合已实测，应增加一项原 fence 后 aggregate 可读、原写入口仍拒绝、文件/witness 不变的真实 fixture。

“完整当前切面”也不推出共同逻辑轮次、共同外部动作时钟、统一目标下的父策略结果，或 reset 后来源仍可用于新训练。这些声明在公开文档中没有被新增结果类型授予。

## 5. Q24 numerator、溢出和单次取整

这里解决的是原子标量被提前取整后不能再平均的问题。新的计算使用每个原 checkpoint 的 Q24 投影和其原 receipt 的 prediction：

```text
S = sum over all original coordinates abs(activation_q24 - prediction_q24)
D = total original coordinate count
P = number of projected Q24 activations greater than zero
mean = S / D
active_ppm = (P * 1_000_000) / D
```

没有读取已取整的 child mean，也不把 child active fraction 再平均。Q61 到 Q24 的既有向零投影仍逐坐标存在；“单次取整”指全 cohort 的 mean/fraction 除法，不表示修改原 Temporal 的 Q24 投影合同。

溢出范围可直接从固定源码核实：

- 原 Temporal 私有 checkpoint 有 `|trace_q61| <= 2^64`，除以 `2^37` 得 `|activation_q24| <= 2^27`。
- `CellRepresentationV1::validate` 要求 `|prediction_q24| <= 8*2^24 = 2^27`。
- 每坐标绝对误差至多 `2^28`，全 cohort 维度至多 256，故 `S <= 2^36`，严格落在 i64 范围。
- `P <= 256`，`P*1_000_000 <= 256000000`；即使 32 位 usize 也不会越界。
- 实现仍使用 checked subtraction、abs、sum、dimension addition、division 和最终 u32 转换。零维度被原定义/非空 genesis 排除，checked_div 另外避免零分母。[数值源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe8fdf9236934a1c8a708f7db6d6cb7bb884acc/codex-rs/hepta-neuron/src/temporal_trace_v2.rs)、[representation 范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe8fdf9236934a1c8a708f7db6d6cb7bb884acc/codex-rs/hepta-neuron/src/cell_types.rs)、[冷 seed 边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbe8fdf9236934a1c8a708f7db6d6cb7bb884acc/codex-rs/hepta-neuron/src/temporal_trace_v2_codec.rs)

六个新测试中，误差为 1、0、3、0 的例子使用**实际非零 prediction**，期待全局 4/4 = 1；若平均原 child 0 和 1 就会得到错误的 0。另一个例子使用 1+3 的不等宽 children，验证全局 8/4 = 2 和 1/4 = 250000 ppm。这两项是有意义的回归断言；目前仍只是已编写、未执行。

## 6. Rust 接口、借用与测试编译链

- 新生产模块是 `cell_journal` 的私有 child；访问父模块的私有 specs/head/header/witness 属于合法模块可见性。外部只显式导出两个类型及原 owner 上的方法。
- 结果字段私有，getter 返回值或共享切片；没有新增 public constructor、反序列化器或可写成员访问。内部成员可以被复制为公开观察数据，但不能由此构造完整原结果或更新 owner。
- 每循环对 observed checkpoint/representation 的借用在最后使用后结束，再把 observed 移入 members；没有跨可变 owner 调用或异步借用。
- population 方法只委托其自身已有 journal，没有新 writer，也未复用无关 snapshot。
- 新测试独立 sibling 文件，以显式 path 接入原 split 测试模块；R1 已补 Ordering。该链没有新增 Linux-only cfg，六项是普通 crate unit-test 路径。
- 原 BUILD.bazel 未指定 crate_srcs，根 `defs.bzl` 默认包含 `src/**/*.rs`。Stage12 没有新增 include_bytes/include_str，因此没有额外 compile_data 漏项。这里仅确认源发现规则，没有执行 Bazel。
- 生产主文件 188 行；没有依赖或 persistent codec 变更。四父修改应保持最小 patch 合并，不能把完整旧父候选覆盖到已包含 Stage11 或其他主线改动的文件。

## 7. 六项测试的实际断言范围

| 已编写测试 | 核对到的实质断言 | 当前资格 |
| --- | --- | --- |
| 原 prediction 余数与冷配对 | 非零 prediction 得正确原 numerator；members 与原 export 全等；反转查询顺序不改输出；close/reopen 后结果及文件/witness bytes 相同 | 未编译、未执行 |
| 缺失/重复/外来查询 | 空/缺/重复/额外/外 principal/错 semantic/未存在 operation、错 genesis、普通 source journal 均拒绝；bytes 不变 | 未编译、未执行 |
| 当前 decision 与独立 reset epoch | seed 拒绝、同 partition 旧 receipt 拒绝、reset 尚无 commit 拒绝；相同 Q61 数值的新 checkpoint 身份不同；合法 epoch 3/1 保留 | 未编译、未执行 |
| pending child | 原 receipt 存在也因 pending 拒绝；cold reopen 后仍拒绝，不清 pending、不补造 queue 时间；bytes 不变 | 未编译、未执行 |
| 不等宽权重 | 1+3 children、不同合法 frontier epoch，直接聚合原 activation 得正确 numerator/mean/active fraction | 未编译、未执行 |
| 最终 witness 改变 | genesis 和两个成员各自观察成功，专门使最后 witness 读不同；拒绝返回缓存结果，恢复 witness 后原完整结果一致；bytes 不变 | 未编译、未执行 |

测试使用原 FileAnchorWitnessStore、真实文件 journal 和实际 prepare/infer/decide/commit 路径；模型端口是受控测试 double `Predicted`，不是原 provider/native 性能证明。cold case 是同进程真实 owner close/reopen，不是 OS 进程重启。没有宣称这些 fixture 替代端到端 Agentd、HIA 或 native gate。

## 8. 后续门与保留限制

R1 的显式 Ordering 修正已关闭本次发现的具体源码阻断。仍需对最终集成字节执行项目规定的格式、构建和 `just test -p codex-hepta-neuron` 门；本报告不把此状态改为通过。

原子全局 round、父策略或 NDU 行为等价、活路由迁移、真实 effectclock、学习授权、任务收益和持续 RSI 都不由该 scalar observation API 建立。最大维度/极值的新 aggregate 测试与 fenced 新入口组合不在这六项中；前者已有源码算术界，后者已有原读写分离依据，应按真实后续执行状态登记。

机器可核对的源身份、四 hunk 核验、六项 authored 测试和零执行声明见同目录 `STAGE12_R1_INDEPENDENT_REVIEW.json`。本报告未修改 R1 候选或任何运行中的构建输入。
