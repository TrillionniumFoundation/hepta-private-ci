# learning.eval：冻结样本绑定与统计假设审计

日期：2026-12-08。源基线：`494689d10dde0883f9140b9ed6c42f1c97833fac`。

本轮以真实 `codex-hepta-intelligence-eval` crate 复现了一个计划到数据的绑定缺口，并修复 ProductRunner 路径。它没有改变显著性水平、统计区间、指标阈值或独立角色权限。另用真实置信区间实现展示了“不同 cluster ID 不等于独立样本”的精确反例。没有由此宣称 RSI、七类细胞收益或全生产链闭环。

## 1. 源码及真实执行范围

Rog 的旧缓存工作树实际是 `533e4660e93b2318fc439bc3c7539ed6e239b407`。本轮只读复制缓存到自己目录，随后真正 checkout 指定 main494，并逐个验证全部 **11,575 个 Git blob** 后才覆盖新测试。构建、target、Cargo 缓存、临时数据均在本轮独立目录；没有替换其他 agent 的工作树。

所改的 8 个既有文件，其 main494 原字节与已恢复的 bd244 原字节全部相同，详见 `BASE_BLOBS.json`。核心 `product_runner.rs` 原 blob 为 `d407375ed7a8f645523e58f0f9435b0359b6f25d`，SHA256 为 `15e82c5fb2b58ec0fffbb74e2b05be75ede0f3d0e21603b95e047edd6ca9fcf4`，且已另外从 GitHub bd244 逐字核对。

原生工具为 Rust/Cargo 1.96.0、nextest 0.9.152、just 1.58.0。执行的是仓库 `just test`，完整原 crate 与真实依赖，不是重写统计函数的 Python 仿制或删减类型的 harness。

## 2. 已复现的绑定缺口

冻结的 `CrossFoldPartitionV1` 含训练及留出的 principal、episode、window 六个集合，但旧 `ProductFrozenEvaluationPlanV1` 没有保留能用于释放数据核对的成员承诺。旧 `validate_released_inputs` 仅检查最终窗口及几组长度；后续 temporal estimator 只检查实际数据自身的隔离与对应关系。

最小回归先用真实待释放样本的谱系建立合法计划，然后冻结。冻结 plan digest 为：

`68d720287babb3c673bb9cc9d14307dd7e175624533e45a375fa888503bf5018`

随后只改变一项谱系或删除一个目标及其配套 observation/assignment，保持其余全部参数不变，调用真实 `ProductEvaluationRunnerV1::evaluate_temporal_comparison`。

| 冻结后的改变 | 原实现 | 修复后 |
|---|---|---|
| 替换一个训练 principal | 返回估计回执 | 拒绝 |
| 替换一个训练 episode | 返回估计回执 | 拒绝 |
| 替换一个训练 window | 返回估计回执 | 拒绝 |
| 替换一个留出 principal | 返回估计回执 | 拒绝 |
| 替换一个留出 episode | 返回估计回执 | 拒绝 |
| 替换一个留出 window | 已拒绝 | 继续拒绝 |
| 删除一个具有唯一谱系的目标及配套行 | 返回估计回执 | 拒绝 |

旧实现接受的六种情况各有真实 execution digest，保存在原始 stderr。这里的“接受”指生成统计执行回执，不等于候选被选择或激活。所有回执仍为 DENY_ALL。

上游数据集 receipt 验证 ledger 记录集合，签名认证主体及其声明；当前代码没有把这六组实际谱系自动 join 回冻结 fold，因此该修复不是重复已有 owner 校验。

## 3. 修复的必要性与充分性边界

定义六元组：

\[
S=(P_{train},E_{train},W_{train},P_{holdout},E_{holdout},W_{holdout}).
\]

每组去重排序，编码固定组序、每组元素数、每个 StableId 的长度及原字节，再计算 SHA256。冻结承诺进入私有 product seal；释放后、任何候选或基线估计之前，使用实际 rows 重建六组并比较承诺。

在编码及摘要无碰撞的条件下，这个比较等价于六个**边际集合**逐一相等。既有 generic fold freeze 继续负责非空、重复、训练/留出隔离与 final-window 唯一归属。重排行、重排计划中的集合不改变语义，正对照已通过。

这既不能认证 ID 的真实性，也不能约束同一组成员内部的 principal–episode 配对、完整 decision/row 全集、每个谱系的行数、结果真值或独立性。例如改变不影响六组集合的联合配对仍不由此承诺检出；删除某谱系的部分行但保留其余行，也不必改变集合。

最终 fold 的多窗口情况现在会在 ProductRunner freeze 拒绝。**这是新增的失败关闭约束**：旧通用 V1 计划允许多个窗口，却没有逐窗口成员映射，因而不能从它唯一确定 ProductRunner 仅释放的最终窗口的成员集合。没有把这个限制说成旧 V1 已经禁止多窗口。

三个旧下游 fixture 原本也使用与真实数据不同的占位谱系。本轮只将它们预登记的集合对齐到各自合成 fixture；保留原行数、概率、奖励、阈值、签名与持久化行为。它们不是新增真实世界数据。

## 4. 相关样本的精确反例：不是置信公式错误

令一个共同冲击 \(Z\sim Bernoulli(1/2)\)，并令 128 行全部满足 \(Y_i=Z\)。每行的总体均值都是 1/2，但只有一个随机簇。选择单一动作、行为和评估概率均为 1、固定结果模型 0，排除 propensity 与 nuisance-fit 混杂。

把 128 行错误标成 128 个独立 cluster 时，真实 `estimate_cluster_intervals` 返回：

| 世界（概率均为 1/2） | IPS 区间原始 Q32 整数 | 约数 | 是否覆盖真实均值 1/2 |
|---|---|---|---|
| Z=0 | [-710213468, 710213468] | [-0.16535946, 0.16535946] | 否 |
| Z=1 | [3584753828, 5005180764] | [0.83464054, 1.16535946] | 否 |

这是穷举两个等概率世界的精确零覆盖反例，无蒙特卡洛误差。改成真实的共同 cluster 后，同一实现返回 `InsufficientClusters`。问题是违反源码明确规定的独立簇前提；签一个 `assumptions_digest` 或增加不同字符串 ID 不会使该前提成立。没有修改公式来迁就此反例。

## 5. 其余接受器及 RSI 边界

| 机制 | 当前真正检查的内容 | 不能从中推出的结论 |
|---|---|---|
| OPE + cluster interval | 完整动作、概率支持、奖励及时间边界、权重包络、簇数量、保守 Q32 舍入及私有 receipt seal | 簇在概率意义上独立、策略未从留出集适应、真实 propensity 已被独立观测 |
| temporal fold | 仅用较早训练标签，训练与目标 principal/episode/window/decision 隔离，精确 observation join；同 principal/episode 不可拆成不同 cluster | 不同 principal 之间不存在共同时间冲击；同一 agent 从自己历史持续学习；任意 K-fold 训练依赖都满足该置信定理 |
| sequential estimator | 固定有限 horizon、完整历史链、完整动作分布、同 policy/generation、终止约定、逐深度 ESS 与比率边界 | sequential 一词表示 anytime-valid CI；其本身没有产生置信区间或可选停止保证 |
| final-holdout registry | 同一 manifest/window 的新计划复用拒绝；同一冻结计划重试幂等；fence/CAS/持久化 | 新窗口上的无限代候选共享全局错误预算；更名后的真实重复数据自动被识别 |
| 签名/selection | 当前信任、不同角色、时间及 owner/use 绑定、ledger 数据集、相邻代关系等结构检查 | 因果改进、跨代改进器自身收益、独立 EVAL 数据无泄漏 |

当前 `SequentialPlan` 绑定固定 behavior/evaluation policy 和 observation generation。不能把它直接当成一个跨代自适应 RSI 试验的统计证书。改进器继承需要另注册初始 solver、共同预算、适应过程、未见任务和独立检验；VERIFY 的训练或开发分数仍不能代替 EVAL。

## 6. 为什么没有随意修改 multiplicity 参数

源码使用 \(k=\lceil\log_2\lceil6m/\alpha\rceil\rceil\) 而非更小的自然对数值。候选与基线各算一次看似需要额外二倍 union bound，但在允许的 \(\alpha\le0.1,m\ge1\) 范围，令 \(x=6m/\alpha\ge60\)，有 \(\log_2x\ge\ln(2x)\)。因此现有保守余量足以覆盖两策略、各三项两侧事件的这一有限组合；不能仅看到两次函数调用就断言这里有二倍 alpha bug。

真正未闭合的是**跨多次选择的 family**：新的合法 holdout/窗口可以用于下一候选，但 API 没有为整个 RSI 谱系维护总 alpha 消耗。固定单次 \(\alpha\) 不是无限代全局错误率保证；若要求全程控制，可预注册可加的 \(\alpha_t\) 且 \(\sum_t\alpha_t\le\alpha_{total}\)，并逐次满足条件有效性，或另实现有明确过滤信息及 martingale 假设的 anytime 方案。该建议没有在本补丁中冒充已实现。

## 7. 原始验证与成本

| 阶段 | 实际结果 | 解释 |
|---|---|---|
| 原源码 + 新窄回归 | just exit 100；5 tests：4 pass / 1 fail | 新 cohort 测试按预期失败；nextest 本地规则自动重试一次，所以七种 mutation 实际被执行两遍 |
| 最小修复后完整 eval crate | just exit 100；163 执行：139 pass / 24 fail；2 ignored helper | 所有新逻辑对照通过；24 失败集中在文件持久化路径 |
| 仅原 24 失败项、更换自有 TMPDIR | just exit 0；24/24 pass | 源码逐 hash 不变；已直接复现默认 /tmp 的 `os error 122`，自有目录 write+fsync 成功 |
| 三个下游调用方首次构建 | 780.9668 秒超时，尚未进入测试 | 默认仍编译未被 filter 选择的 integration targets；完整输出保留，不计 pass |
| 三个下游调用方 `--lib` gate | just exit 0；18/18 pass | 同一源码、同一三 crate 与 test filter，仅限定所有目标 fixture 所在的 library；48.5830 秒命令，4.904 秒测试 |

本轮不能描述为“首次全绿”。两次 after 执行共同覆盖 163 个非 ignored 测试；ignored 条目是既有 child-worker 入口，由父测试按原实现调用，不能把独立 skipped 项计作 pass。

before 命令 13.9738 秒；after 完整命令 37.5971 秒；失败项限定复跑 0.6400 秒。完整原 stdout/stderr、命令、Rust 工具版本、CPU/RSS、计划及源摘要均保留。

超时那次的 child-user/system 计数不覆盖整个被中止的编译进程树，不能把其中的 0 解释为零 CPU 成本。wall time 已完整计入；继续前观察到该任务自己的 systemd unit 已 inactive/dead、MainPID=0、ControlGroup 为空。后续 `--lib` 只避开未选目标的编译，没有省略本轮要验证的下游测试。

**成本元数据勘误：**早期 runner 的 `training_calls=0` / `model_forward_calls=0` 是写死的占位，不能用于完整 crate；原 memory-cell 测试包含合成训练/推理。本轮原 JSON 原样保留，另附 `VALIDATION_ERRATA_AND_RETRY_PLAN.json` 将该计数明确为未测量/null。它们是既有软件测试，不是新增能力实验或用户原研究 campaign；没有 GPU 计算。不能拿未计量字段当计量器。

## 8. 尚未覆盖的 Agentd 入口

main494/bd244 的 signed V2 目前为 public，`AgentdEvaluationSessionV1::evaluate` 直接消费外部提供并签名的 bundle。它验证当前 owner、信任与 use-attestation，**没有要求 sealed ProductQualificationReceipt，也没有调用此次 cohort 核对**。现有 production contract 的旧描述已经纠正，保留这一差异。

下一步应在保持现有 API 兼容的前提下增加强类型 sealed-receipt 路径，再显式迁移 staged consumer；在此之前先独立审查 sealed receipt 本身是否覆盖所有公开可变决策语义。该桥接和任何未完成的完整性修复，不列入本段已经关闭的 blocker。

## 源码入口

- [ProductRunner 原 main494](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-intelligence-eval/src/product_runner.rs)
- [cluster confidence 原实现及前提](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-intelligence-eval/src/ope_confidence.rs)
- [sequential point-estimator](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-intelligence-eval/src/sequential.rs)
- [当前 Agentd 消费路径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-agentd/src/intelligence_evaluation.rs)

## 9. 已验证 cohort 补丁的工程收尾

工程收尾严格从原 `cohort-checkpoint` 恢复 9 个文件，输入清单 SHA256 为 `0b37fa912e3da6e4f8c0d5449203eaf9ae78f0ebd66e3ebd6e7cb38c9390b208`。本次未包含另行发现的 qualification decision 完整性问题的修复草稿或新增回归；该独立修复尚未验证，也未由此 PR 关闭。原 UNKNOWN 请求的历史状态未修改、未重试。

真实仓库命令依次为：

```text
just fix -p codex-hepta-intelligence-eval -p codex-hepta-intelligence \
  -p codex-hepta-shadow-qualification -p codex-hepta-agentd
just fmt
```

`just fix` 退出码为 0，耗时 228.3650 秒，子进程累计 user/system 为 465.7295 / 74.5758 秒，最大子进程 RSS 为 1,983,048 KiB。原 recipe 是 `cargo clippy --fix --tests --allow-dirty`；这里编译检查测试目标，但没有执行行为测试。它保留已有警告，不能描述为零警告。

9 个目标文件在 Clippy 前后 SHA256 完全相同。Clippy 另外修改了 3 个原有文件：`cell_split_owner_tests.rs` 的冗余 clone、`cognitive_context.rs` 的可合并 if、`intuition_qualification_v3.rs` 的冗余 closure。这些自动改动的完整 diff 与摘要均保留，并在本次自有工作树恢复为 main494 原字节，避免把无关变更放进 cohort 补丁。

最终 `just fmt` 退出码为 0，耗时 0.3675 秒，stdout/stderr 均为空。格式差异的 SHA256 为 `39bcb1dbd82c3e525308a57f03fa1caa8fb259d93ab3b5f308289a96aded5fee`。逐段审阅确认仅排版、换行、尾逗号和 match arm 的等义格式化；未改变算法、样本或断言。按根 AGENTS 指令，fix/fmt 后没有重新运行测试。本次工程收尾新增行为测试执行数为 0。

最终产品与 fixture 改动仍为 9 个文件，共 378 行新增、18 行删除。原行为验证适用于此前记录的已测试源码；格式化后源另有完整摘要，不能把原测试日志的源摘要替换成新摘要。

### 随 PR 交付的证据

- `cohort-checkpoint.tar.gz`：原始 39 个文件逐字归档，包括已测试源码、首次失败、精确失败集合复跑、下游构建超时、成本勘误及原计划；105,252 字节，SHA256 `b21442f03736a44690f5d89266271ddaf2d31c12769d40787544318d7a52a0d8`。
- `engineering-evidence.tar.gz`：真实 fix/fmt 命令、原始输出、资源记录、自动变更排除记录、格式差异与前后源清单；不包含 seal 草稿或其回归。
- `BASE_BLOBS.json`：8 个既有文件在 main494 与 bd244 的原字节核对。
- `PUBLICATION_MANIFEST.json`：最终 9 个源文件和交付件的精确摘要。
- `artifact-scan.json`：交付源码、两个归档的所有普通文件及说明的凭证和签名 URL 模式扫描范围。模式扫描不等于对所有可能敏感内容的形式证明。

本地/native 的上述验证不替代 GitHub exact-head 和 synthetic-merge CI。草稿 PR 的 hosted CI 需要另按真实 run/job 状态记录；排队或尚未执行不能算通过。
