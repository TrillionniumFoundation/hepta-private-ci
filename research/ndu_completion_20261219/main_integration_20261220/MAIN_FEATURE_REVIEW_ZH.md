# 主线新增入口与 NDU 多模态研究的连接审阅

审阅日期：2026-12-20。固定主线为 `e833fb60650dc4c79dd7c9b68e11ccc27fa62494`，共同基线为 `47601b765ac1f6831bb0403a64cb42200729850b`。本文件补充这 13 项主线提交与研究目标的关系；最终合并父提交、改动范围和运行结果分别以本目录的 `MERGE_SCOPE.json`、`INTEGRATION_ZH.md` 及后续原件为准。

这是源码审阅及运行门规划。审阅时核对了下列 Cell population、metrics、Reader、feature control/acquisition 的 12 个主要源码或说明文件，其工作区字节均与上述固定主线一致；另读了相关测试和 Cargo/just 构建入口。未把此项静态检查写成新增原生测试通过。旧研究源的 285 项通过、1 项跳过保持其原有范围，不覆盖此次主线合并。

## 一、主线补上了什么

| 入口 | 已实现的实际行为 | 对研究和训练入口的帮助 | 尚未提供的部分 |
|---|---|---|---|
| `CellPopulationRunV1` | 同一 agent/principal/run 固定一张完整 Cell definition 表，保存语义版本；逐 Cell 使用既有 encode → inference.control → decide → commit；重开要求原表，完成重试返回原 receipt，未决推理走原 request readback。 | 可以把一次已评审参数更新作为完整 cohort 交给新 run，避免一个 run 混用旧、新 Cell 参数。状态、原始版本和费用回读边界可作为训练样本的身份。 | 此 owner 不选择模型、不训练、不晋升参数，也不构造具体 control port 或启动普通 Agentd。 |
| `hepta-cell-population` CLI | 有界 Q24 affine reference heads；显式 identity encoder；原子安装完整表、固定 request 版本、跨进程重开。其本地 journal 以文件锁串行化。 | 为完整参数表选择与新旧 request 的版本隔离提供可直接运行的参考消费者。 | CLI 的 `mem/pred/...` 名称本身不增加记忆、时序或学习能力；本地 journal 也不替代独立 witness。它不是前述 `CellPopulationRunV1` 的普通产品装配。 |
| `SequenceReaderProviderV1` | 一次读取固定 head artifact，绑定 immutable feature sequence、encoder/tokenizer/normalizer/preprocessor/adapter 身份、mask/顺序对应的来源 commitment、实际进程映像和 CPU profile；通过 feature V2 执行既有 Q24 数值 Reader。 | 把真实序列 reader 数值及其输入/模型身份接到持久 receipt，可供后续 critic 或 controller 使用并审计。输入序列顺序仍有含义。 | 输入必须已经是 feature sequence；这里没有调用 encoder。当前输出为一个 `score_q24`，`prediction_q24` 为零向量占位；这是 score-only CPU 路径，不生成文字、图像、音频或视频。 |
| Feature V2 control + metrics recovery | 固定完整 request/runtime 绑定，先写 dispatch intent，记录数值 receipt，再写 worker terminal metric；恢复同时匹配 control receipt 与 worker execution digest，并要求实际 intent 前驱。 | 可以区分已经观察到的数值、尚未完成的请求、缺少配对 journal 的记录；训练/评估不必用新的推理冒充原样本回读。 | receipt 本身不代表质量合格，不建立原始输入来源的当前有效性，不完成普通 token reservation 的结算。 |
| `acquire_neuron_feature_v2` | 从独立 Unix issuer 请求完整 V2 plan 的 grant，返回尚未 claim 的值；既有 worker 保留唯一 claim/执行边界；既有持久 nonce 与 revocation owner 不被重建。 | 提供消费者与独立 issuer 之间的类型化接口，允许将来把受控 Reader 请求接入真实 host。 | 实际 issuer 部署、source/reservation/Cell/Circuit owner 的真实 admission、host 配置及普通消费者仍需接线。测试里的 issuer fixture 不建立这些部署事实。 |

上述 Reader 对 feature wire 保留 **512 个 Q24 值**的上限，head artifact 上限 64 KiB，attention pair 上限 2,000,000；不能为了接更大的真实 encoder 输出而默默截断或池化。需要显式选择满足边界的表示，或者另做具有版本、形状和成本语义的新接口。其已记录 RSS 是进程瞬时观测，不能改称模型独占显存、峰值分配或端到端费用。

源码依据：[Cell population owner][population]、[CLI 与运行范围][cli]、[identity encoder 与 affine heads][models]、[CLI journal owner][store]、[Reader provider][reader]、[artifact loader][artifact]、[runtime profile][runtime]、[feature control/readback][feature-control]、[metrics][metrics]、[metrics recovery tests][metrics-tests]、[typed acquisition][acquisition]、[部署边界说明][grant-doc]。

## 二、怎样承接已有四模态研究

项目已经有 S32 微型四模态重建实训：`verification.json` 记录 **827,123 个 F32 trainable parameters**；已训练 adapter/flow/policy 与文本、RGB、PCM、视频四头。不能把剩余工作写成“从未有四模态训练”。当前未闭合的是 **质量合格的多模态共享状态生成，以及原始递归 NDU 的联合参数训练和真实产品装配**。原 S32 的内容退化和量化后策略退化不能由主线入口数量或新的持久化测试消除。[S32 原件](../verification.json)

最直接的连接顺序是：保留实际输入和 encoder 版本，导出明确形状及量化方案的不可变表示；以固定训练产物构造完整 Cell cohort；由真实 source/lease/reservation owners 准入后通过 control 执行；将实际 observed candidate、Reader 数值、时延及费用写成有原身份的样本；controller 再按相同研究定义选择继续、分配资源或提交当前候选。只有合格的新 cohort 才供新 run 采用，旧 run 保留旧参数表及原始 witness。这里是实现建议，不是已接通的调用链或新数学定理。

若将 F32 训练产物导向当前 Q24 Reader/head，必须对实际导出参数及输入执行有界性、数值误差和任务质量复核。Q24 kernel 算术与先前 M16 的 policy probability grid 是不同环节，不能用一个通过来替代另一个。这个 Reader 的单标量 score 也不能代替四种媒体 decoder；实际生成 backend、共享状态和原始递归 NDU 的参数梯度仍须保留各自定义。

HIA 可承载已经定义清楚的 controller/choice 与状态版本检查，但本批主线没有把 HIA 接成新的训练或媒体模型执行入口。既有 HIA 数值资格、原生 journal 资格、S32 四模态训练和质量证据需要分别保留，不能相互充当替代证据。

## 三、普通产品入口仍缺哪一段

对 `codex-rs/**/*.rs` 的调用点搜索中，`CellPopulationRunV1`、`SequenceReaderProviderV1` 与 `acquire_neuron_feature_v2` 出现在实现、导出与相关测试内；在 `hepta-agentd`、`hepta-intelligence`、`hepta-inferd`、`cli`、`app-server` 的 Rust 源码中未找到它们的调用。这是对上述命名入口的静态检索结果，不声称覆盖所有间接调用或仓外部署。

因此仍需由产品 host 把真实输入当前性、具体 encoder、完整 cohort 的选择、Cell/Circuit lease、预算 reservation、独立 issuer、实际生成 backend 与最终候选 commit 接成同一个 run。现有参考 CLI 和 fixture 已证明的只是各自范围内的构造与恢复行为。最终候选的 emit 还必须指向该 run 已观察并结算的候选，不能在提交阶段重新生成一个随机结果。

## 四、本轮静态发现及最终执行门

固定主线的 Python CLI fixture 按 `perc, mem, pred, ctrl, verify, act, learn` 提供 heads，但 `Population::validate` 要求 `cell_id` 严格递增。这是本轮通过源代码发现的 fixture 与合法输入契约不一致，**未实际运行原脚本，也未观察到原脚本子进程失败**。整合代理已在独立合并树将 fixture 改为 `sorted` 原有七个名称；生产校验、四个用例和断言保持不变，已做 AST 与构造结果静态检查。最终是否通过应由下面的真实子进程执行记录确定。[原 fixture][cli-test]、[排序契约][models]

最终固定合并 SHA 发布后，使用独立 checkout；原已测 checkout 保留。需要的 gate 为：

1. 精确核验新 checkout 的固定 SHA、source manifest、Cargo.lock 和工具链，复用已有 target 目录只作为构建缓存，不复用旧测试结果。
2. 从仓库根目录运行 `just test -p codex-hepta-infer-core -p codex-hepta-infer-worker-host -p codex-hepta-neuron --test-threads 1 --retries 0`，包括三类 journal 预留的组合回归和新 Cell population/metrics/Reader 测试。保留仓库现有 nextest watchdog 与所有断言。
3. 从 `codex-rs` 运行 `cargo build --locked -p codex-hepta-neuron --bin hepta-cell-population`，再向 `python3 scripts/test_hepta_cell_population.py` 传入本次构建的正常 CLI 二进制绝对路径，实际执行 **4 个 Python 子进程测试**。不能将 nextest 自动构建的 bin test harness 当成正常 CLI，也不能省略二进制参数、把 skip 计作通过。
4. 保存请求、终态、完整 stdout/stderr、执行前后源码身份；若远端响应未知，按同一 job/operation identity 回读，不改 key 重发。

三包 gate 不自动涵盖独立 Python 脚本。新的 Rust 测试、CLI gate、clippy/fmt 与最终源码身份应分别记载；本说明不提前宣布任一新 gate 通过。

缓存可行性：本轮只读健康查询确认既有 Linux 执行端仍可认证访问；旧 checkout 的 Cargo.lock SHA256 仍为 `6b84e0ff635464845fe5ce1fd95cedc72f3837bfbc3cd98c2210b3a706392997`。此前已成功使用 Rust 1.96.0、nextest 0.9.137 与 target cache 完成研究源 scoped suite，且这 13 项主线 diff 未改 Cargo.toml/Cargo.lock，因此复用依赖缓存有实际依据。新路径/源码仍可能使项目包重新编译；本次尚未启动新合并测试，不能据此保证耗时或结果。

[population]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-neuron/src/cell_population.rs
[cli]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-neuron/src/bin/hepta-cell-population/main.rs
[models]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs
[store]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-neuron/src/bin/hepta-cell-population/store.rs
[reader]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-infer-worker-host/src/sequence_reader_provider_v1.rs
[artifact]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-infer-worker-host/src/sequence_reader_artifact_v1.rs
[runtime]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-infer-worker-host/src/sequence_reader_runtime_v1.rs
[feature-control]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-infer-worker-host/src/neuron_feature_control_v2.rs
[metrics]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-neuron/src/metrics.rs
[metrics-tests]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-neuron/src/metrics_recovery_tests.rs
[acquisition]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-infer-worker-host/src/final_use_feature_grant_v2.rs
[grant-doc]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/codex-rs/hepta-infer-worker-host/NEURON_FEATURE_GRANT_V2.md
[cli-test]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e833fb60650dc4c79dd7c9b68e11ccc27fa62494/scripts/test_hepta_cell_population.py
