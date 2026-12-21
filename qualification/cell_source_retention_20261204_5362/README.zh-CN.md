# 逐来源数值保留：独立 profile 资格说明（2026-12-04）

## 本轮实际关闭的缺口

原 source-set proposal 只要求全部声明保留行的总 action squared loss 不增加。某来源的 loss 增加可被另一来源的改善掩盖，即便原本正确的 argmax 均仍正确。新增 `cell-head-action-only-onehot-per-source-retention-update-v1` 独立 profile 要求**每个规范化原 contribution 的声明保留组均 loss 不增加**，同时保留原 aggregate、逐行正确 action、output-delta 和冻结读出限制。

旧 `new_for_action_only_source_set` 与单源/raw API 不改为此新语义；原资格说明“没有逐来源保证”仍准确。新 profile 不以 arbitrary group label 当真实授权：`CellHeadSourceRetentionGroupV1` 私有保存原 source context、完整统计 digest、每条 paired row 的完整内容承诺；宿主仍必须独立验证声明的行归属、用户身份、授权、独立性和外推效果。

本轮只补内存内 content binding 与严格逐来源数值 gate。新 API 不提供来源授权、durable admission、ModelUpdate lease、跨用户泛化或 Adopt/FinalUse 权限；candidate 和 attempt receipt 仍为 DENY_ALL。

## 身份与覆盖

新构造器 `CellHeadUpdateLearnerV1::new_for_action_only_source_retention` 只接受已经由 SourceSet 规范归并的原 contribution。组的 context 必须存在，statistics digest 必须与当前完整 contribution 完全相等。每一来源恰有一个非空组，每一声明 retention 行恰归一个组；未知源、重复源、空组、缺源、缺行、多行或重复 row ID 均拒绝。

- 同 source 的输入 shards 先经既有 strict merge 规范化。组以归并后 contribution 绑定，同源重新分片不能增减阈值或绕开检查。
- 来源与组输入顺序经规范排序；相同内容的等价重新分片保留 dataset/proposal 身份。
- 组内每条内容包括 row ID、声明 source digest、两代 encoder/generation/input/feature digests、真实 owner 构造的两个 feature vectors 和 target 内容。paired batch 不靠重新标记 generation 伪造。
- 原全 union 训练/保留 overlap 校验继续适用。跨组相同 input 也保守拒绝；同一 input 不允许作为两个独立来源的保留样本重复使用。
- 数值撤回改变 contribution digest；旧组不能复用于撤回后的集合。允许新组重新承诺当前剩余内容，不表示 prior/encoder 已完成 unlearning。
- 调换行归属是一个新的声明，必须改变 dataset 和 proposal base；API 不能判定新的声明是否真实，宿主不能把哈希一致性升级为权限认证。

## 可达反例与关闭条件

使用当前真实 ridge fitter、私有 SharedEncoderOwner 构造的 paired feature batches 和原冷 artifact 解码路径。二维 fixture 的第二维固定为零；第一维设父 action0 为 f0(x)=−3x/4+3/4，action1=1−f0。λ=2，训练集含三条 x=−1/2,label1 和三条 x=+1/2,label0（不同 row IDs）。正规方程得到 candidate 恒为 (9/16,7/16)，Q24 精确可表示。

| 声明保留来源 | x | label | 父 loss | 候选 loss | 变化 |
| --- | --- | --- | --- | --- | --- |
| A | 0 | action0 | 1/8 | 49/128 | +33/128 |
| B | 1 | action0 | 2 | 49/128 | −207/128 |

总 loss 从 17/8 降至 49/64，A 原正确 argmax 仍正确，最大输出变化为 9/16。旧 aggregate API 放行；新 profile 必须拒绝且不保留 candidate artifact。相同请求重放同一失败 receipt，不再拟合或评估；改变 budget 的冲突请求也不能复用第一次 admission。

这证明代码对**声明样本组**的 gate 已关闭该数值反例；不证明该组代表真实来源的总体分布，也不证明未知任务均不退化。

## 成本与资源口径

每条 retention 行仍只真实调用 parent/candidate 各一次；计算每行原本已有的 action squared loss 后，把两个行 loss 各累加到对应 source 的桶。没有按 source 重新训练、重启拟合或重复 head inference。

对 r 条保留行和 s 个规范来源，新 profile 在原 step bound 上增加 2r+s（两次组累加/行，一次比较/source），固定工作空间上界增加 768 bytes（至多 256 个一字节组索引与 16 对 u128 loss）。这仍是声明的算法项计数，不是物理 CPU 指令或付款 meter。构造/验证/哈希、原始数据与 source moments 的产生和持有均发生于 proposal timing 之前，宿主必须另行计费。

原 SourceSet 上界保持 16 sources、256 training rows、64 nonbias features；retention 至多 256 行。候选参数 mask 上限仍为 1024 个标量。此改动没有引入长期实验或扩大训练任务。

## 有界原生证据

本轮源码 commit：`2baac158a934ca88402ce8e47ff9aaccc82f5289`。精确 base `5e462866fca29675b667cf670cad137d8807ad3f`，完整 base tree `209000a94424fc1a79267d76efbc30bf0e2da0e8` 在远端重建核验通过；其后只叠加本次六个 Rust 文件。所有版本与命令结果锁定在相邻 JSON receipt，未修改 Cargo graph/lock 或 blob allowlist。

| 阶段 | 结果 | 实际命令墙钟 | 子进程 CPU |
| --- | --- | ---: | ---: |
| 原 Neuron package gate | **395 passed, 0 failed, 0 skipped**（含七个新增严格测试） | 58.544568 s | 42.468189 s |
| scoped `just fix -p codex-hepta-neuron --locked --offline` | exit0；11721项 source entries 未改 | 31.983832 s | 20.620631 s |
| 最后 `just fmt --base HEAD` | exit0；六源码字节与测试完全一致 | 0.761871 s | 0.459140 s |

测试 recipe 为 `just test -p codex-hepta-neuron --locked --offline --test-threads 2`，实际测试执行18.210秒；上表第一行包含编译。使用独立普通文件 cache copy，原 cargo lock 下取得，1 CPU / 4 GiB / 128 tasks，无 GPU、无 teacher API 调用。prepare的完整树复制/核验92.272秒单独保留，不算训练加速。

测试前后与 scoped fix 后三份完整11721项内容清单已取回并逐项比较相等。最终格式阶段只对六源码内容 SHA256 与完整 Git base-relative diff/untracked 路径集合做核验，确认没有额外改变原 tracked 路径；没有再声称重复读取最后一份全树内容清单。最终本地源码与真实 test、fix、fmt 三次记录的六个 SHA256 一致。没有在 fix/fmt 后重测。

原 finish wrapper 的180秒期限在 scoped fix 已成功之后、最后格式命令尚未开始时触发，发生于最后阶段前的冗余全树读取；`finish` 终态保留为 timed_out，不记成功。确认其终止且 `final-format` receipt/stdout/stderr均不存在后，仅补最后格式与范围验证。一次传输写失败导致独立补全 runner 不存在，Python入口exit2且没有执行格式；确认文件不存在与该入口终止后才上传并完成最后一步。以上失败/超时与成功 job 身份在 `receipt.json` 和 archive 中逐项保留；测试与 fix 均未重复。

原日志中的既有 imbl unused-patch 与 metadata/cache warning保留原文，未通过改依赖或跳测试处理。395通过只限定此精确源码和原包范围，不代表整工作区或 agentd/Memory/FinalUse 集成通过。

## 证据重建与边界

相邻 `archive_parts.json` 给出每片与完整 archive 的长度和 SHA256；各片≤256KiB，未触碰原默认512000字节 blob门限。完整 archive 含原生测试/修正日志、阶段receipt与失败终态、三份完整输入清单、实际上传packet与runner、六个被测试最终源码及成员hash MANIFEST。

```sh
python qualification/cell_source_retention_20261204_5362/rebuild_evidence.py --output /tmp/strict-source-retention-native.tar.xz
```

命令以 create-only 模式写文件，先验证所有片与完整archive；请使用不存在的输出路径。封存前已打开archive核验每个成员的完整字节及清单。

七条新增测试依次覆盖：真实可达aggregate反例与失败重放；规范排序/等价分片、冷artifact及成功重放；漏源/未知源/重复源/不完整shard/漏行；paired features/targets/source assertion变更；撤回旧组与跨组/训练输入污染；调换归属改变身份；精确额外预算与一次真实head评估计数。它们是可复现的受控数值输入，不构成真实用户训练效果或未知任务保持证据。

## Local recovery of retained evidence

The original archive manifest and every part's identity remain unchanged.
If every part is present beside this script, the existing command still works
without Git. A corrupt existing part is an error; recovery never replaces it.

For a genuinely missing part, the script can read its original bytes from the
local Git commit pinned in `retained_git.json`.
It verifies the original manifest, exact tree path and Git object, length and
SHA256 for each part, then the existing ordered whole-archive check before the
exclusive output creation. It does not fetch objects or execute archive members.

A shallow clone, partial clone without the retained objects, or source ZIP may
not have that history. They are not automatically equivalent to a complete
checkout. Supply one of these explicit local inputs:

```text
python rebuild_evidence.py --output /tmp/restored-evidence.tar.xz --source-repository /path/to/complete/local/repository
python rebuild_evidence.py --output /tmp/restored-evidence.tar.xz --parts-dir /path/to/original/verified/parts
```

The source repository may be bare. It must already contain the pinned commit
and original objects; no remote access is attempted. The part directory must
contain every part missing locally, with exactly the original names and bytes.
`--parts-dir` also works without Git. The local Git path requires a Git version
supporting `--no-lazy-fetch`; an older Git fails rather than fetching implicitly.
Missing history, incomplete parts, wrong bytes and an existing output all fail.
The original successful and failed run evidence is recovered unchanged; this
storage change is not a new test result or a rerun of the native qualification.
