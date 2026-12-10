# ec884 神经 owner 分支：版本边界、真实提交路径和终态反馈缺口

## 1. 核验结论

`feat/direct-neuron-research-delivery-20261209-043f` 的固定提交 `ec8844c4a4e7ad89dd8b26ecf22407c174db07db` 已包含一个应当复用的 **NeuronRuntime 准备／提交桥**。实际模型适配器先在原 owner 内产生不可复制、不可反序列化的准备对象；普通 `AgentdState::start_canonical_intelligence` 的 Ready 分支随后重新核验 RunStart、完整 snapshot 和期限，再把同一个准备对象提交到原 SparseJournal 和外部 witness。不能继续把 3ade 上“只有纯 sparse 计算、没有原 owner 提交消费者”的结论泛化到这条分支。

同时，这条分支仍未把普通 terminal Outcome 接到 CreditBatch、实时 NDU 调制、action-specific eligibility 和 PlasticityRuntime 参数提案。它有真实的 owner 提交消费者，但生产源码中的 `Owned` builder 注册点仍未落地：全 `codex-rs` 搜索中，`build_neural_plan` 的 `Owned` override 和 `into_canonical` 调用只出现在明确的测试 fixture。默认 trait 实现仍返回 `Numerical`。因此，准确状态是 **普通 Ready 已具备可接入的真实 owner 提交能力，已有协议集成实测；默认启动和真实外部 worker 的 enrollment 仍需接线**。

本次仅阅读 Git 对象、校验归档和解析历史日志；没有执行 Rust 测试、模型、forward、训练或新的远端实验，没有修改任何产品代码、现有资格原件、HIA 或 eval 代码。

## 2. 五棵树的精确关系

本次重新读取 GitHub `branches/main`，main 仍为 `7b19b2269f57776d464d0f5364dd601a2765ba2b`，提交时间 `2026-12-09T10:05:56Z`。该观察保存在 `MAIN_BRANCH_OBSERVATION.json`，不是用过时本地分支推断远端现状。

| 审计对象 | 固定 commit | root tree | Rust tree | 全树条目数 |
|---|---|---|---|---:|
| 当前 main | `7b19b2269f57776d464d0f5364dd601a2765ba2b` | `3da5c73b2ec174a59445aca6b680bcefb5e5fbb8` | `da1b31d2d57c70cdd59e0b6ea9847071aee9edc8` | 11,653 |
| 043f RSI 研究树 | `8c728bf784c878dd2e7fea5cd66fe2508d843331` | `768debc2803ff6a3169bbe4c0047c3008277d2e6` | `a6ec4f2b58c37276d924d7d13fc69c30b24a5a62` | 14,264 |
| checkpoint 9 | `9994424c0ce73c07d70d6733930e86e60acbf222` | `7ae6eb437e9e9aecbbd99cddea8327912a5d71cf` | `84d43e5e7d276246ebe3b3b5ffb641904c0f5506` | 20,937 |
| 本轮 Rust handoff 基线 | `3ade4c445f1994baae54ef4988320e32a5e3a98a` | `75d9f4a911799852b7fe84ce5f350e6cb4f703de` | `0fb60596bd4294c262b9c0ab18bebbb6725c2684` | 14,293 |
| 本附录核验的 direct 分支 | `ec8844c4a4e7ad89dd8b26ecf22407c174db07db` | `6d4c79bf5953025a6e18f3b24c4510a191880fd6` | `a18cbf3b4b6d3d3a67b14032b3c0d04a4ca82309` | 14,330 |

以下统计由完整 Git tree 的路径、mode、对象 ID 直接比较得到，方向为“左列固定树 → ec884”，不是 GitHub 的 merge-base 三点差异：

| 基线 | 新增 | 内容或 mode 不同 | 删除 | 相同条目 |
|---|---:|---:|---:|---:|
| main 7b19 | 2,755 | 90 | 78 | 11,485 |
| 8c728 | 108 | 37 | 42 | 14,185 |
| 999442 | 114 | 91 | 6,721 | 14,125 |
| 3ade | 81 | 45 | 44 | 14,204 |

四组均不构成任一方向的完整条目包含关系。GitHub ancestry 元数据也均为 `diverged`：ec884 相对 main、8c728、999442、3ade 的 ahead/behind 分别是 `274/6`、`45/3`、`75/339`、`37/2`；对应 merge base 分别为 `494689d10dde0883f9140b9ed6c42f1c97833fac`、`ba31fbf3e0e0f63bb123a686159cf2077d76e068`、`a3a815667c206f30037da16428f2eb8fa4db3adb`、`99e6f229866c6291dd63bb34fa30d5ffb23a5ea5`。

GitHub 对 main 和 checkpoint 9 的 compare 返回恰好 300 个文件，不能据此声称列表完整。本次用本地已核 ec884 对象逐 tree 比较补足了该限制；没有用 shallow history 推导 ancestry。

### 2.1 需要修正的全仓表述

`runtime_prepared.rs`、`neuron_canonical_bridge.rs`、`intelligence_neuron_commit.rs` 三条确切路径在 main、8c728、999442、3ade 均不存在，在 ec884 存在。存在与否及 blob ID 保存在 `KEY_FILE_VERSION_BINDINGS.json`。这只证明这些确切实现的树归属，不排除其他分支另有不同命名的实现。

反过来，`plasticity_owner_evidence.rs`、`plasticity_runtime.rs`、`outcome_credit_v2.rs` 在五棵树里的 blob 完全相同，分别为：

- `c3db02b42db094556889774b40306198292dc27e`
- `d1c57448d9c344171ae85d0abe888fe990e7a021`
- `b46598498d827b7bff37c46fe50029c35d6bf77f`

`registered_software_outcome.rs` 在 8c728、3ade、ec884 同为 `79bb1e50bbc5ba378be0be56019049dc3b713aa6`；main 不存在该路径，999442 有不同 blob。故本附录对具体 registered terminal 路径的结论以 3ade/ec884 为范围，不擅自把它扩展到 999442 的不同终态实现。

## 3. 精确新增／更改文件范围

完整 170 条两树差异（每条含 before/after blob 和 mode）在 `3ADE_TO_EC884_EXACT_FILES.tsv`；完整四组比较在 `TREE_COMPARISON.json`。其中 `codex-rs` 有 69 条差异，精确路径清单在 `EC884_PRODUCT_DIFF.tsv`：

| crate | 新增 | 更改 | 删除 |
|---|---:|---:|---:|
| hepta-agentd | 7 | 11 | 0 |
| hepta-contracts | 4 | 5 | 0 |
| hepta-infer-worker-host | 16 | 8 | 0 |
| hepta-intelligence-eval | 0 | 5 | 1 |
| hepta-intelligence | 0 | 1 | 0 |
| hepta-neuron | 3 | 6 | 0 |
| hepta-prompt-registry | 0 | 1 | 0 |
| hepta-shadow-qualification | 0 | 1 | 0 |

与 owner 两阶段提交直接相关的新增文件是：

- Agentd：`intelligence_neuron_bridge_test_support.rs`、`intelligence_neuron_bridge_tests.rs`、`intelligence_neuron_commit.rs`、`intelligence_neuron_maintenance.rs`、`neuron_canonical_bridge.rs`、`neuron_canonical_maintenance.rs`、`neuron_canonical_ready.rs`。
- Neuron：`runtime_prepared.rs`、`runtime_prepared_tests.rs`、`runtime_output.rs`。

对应原文件接线包括 Agentd 的 `intelligence_product.rs`、`intelligence_product_runner.rs`、`intelligence_staged.rs`、`intelligence_staged_ports.rs`、`state.rs`、`neuron_runtime.rs`，以及 Neuron 的 `runtime.rs`、`runtime_bound.rs`、`journal.rs`、`runtime_types.rs` 和两 crate 的导出／测试适配。

**不能把 ec884 的整个 tree 直接覆盖 3ade。** 例如两树差异包含 `hepta-intelligence-eval/src/product_cohort.rs` 的删除，以及 `product_runner.rs`、`lib.rs`、`PRODUCTION_CONTRACT.md` 等相反分支上的差异；这些不是本次 owner 桥的必要实现面。本次保持 paused eval 不动。现有 handoff 修复也必须在今后集成时保留，不能用分支覆盖把它退回旧队列交接。

## 4. 已实现的实际 owner 调用路径

以下文件均以 ec884 为固定版本，路径前缀是 `codex-rs/`；原始内容副本位于本目录 `EC884_ORIGINALS/`。

| 步骤 | 真实调用与检查 | 源码位置 |
|---|---|---|
| 主体 enrollment | `AgentdNeuronOwner::into_canonical` 保留原 runtime、实际 model port、持久 V2 binding；绑定完整 snapshot，不从 digest 相等推导使用权。 | `hepta-agentd/src/neuron_canonical_bridge.rs:216–244` |
| 构造输入 | `AgentdNeuralStagePlanV1::{Numerical,Owned}` 明确两种输入；默认 `build_neural_plan` 仍委托旧 `build_neural`，返回 Numerical。 | `hepta-agentd/src/intelligence_staged.rs:54–88` |
| 原 NDU 前驱 | worker 先取实际 `NduEvaluationReceiptV2`，核 objective、predecessor；Owned 请求进一步核 run、完整 snapshot、body generation 和 NDU digest。 | `hepta-agentd/src/intelligence_staged_ports.rs:39–104`；`neuron_canonical_bridge.rs:271–295` |
| 准备阶段 | 原 owner 的 `try_lock` 内执行 currentness closure；`prepare_with_inference_control` 调用实际适配器，验证原 feature receipt，检查 journal/witness frontier，再用原 sparse kernel preview。 | `neuron_canonical_bridge.rs:126–139`；`hepta-neuron/src/runtime_prepared.rs:57–109` |
| 准备对象身份 | `PreparedNeuronTickV1` 字段私有、不可 Clone、不可 decode；Weak owner incarnation、完整 config/input、原 model output、expected anchor 共同绑定。重开相同文件也不是同一 incarnation。 | `hepta-neuron/src/runtime_prepared.rs:19–33` |
| Ready 绑定 | 原 canonical pipeline 返回 Ready 后再次核 snapshot；只把真正 owner preparation 绑定成 `ReadyNeuronCommitV1`。完整 envelope/snapshot 都比较，不只比较其缓存 digest。Prepared 的 clone 共用一个 `Arc<Mutex<Option<...>>>`。 | `hepta-agentd/src/intelligence_product_runner.rs:220–259`；`neuron_canonical_ready.rs:14–104` |
| 普通 Ready 消费 | `AgentdState::start_canonical_intelligence` 的 Ready arm 在 `state.rs:770` 调用 `commit_prepared_neuron`；当前 RunStart、snapshot、Ready deadline 在原 owner 锁内重复核验。 | `hepta-agentd/src/state.rs:766–775`；`intelligence_neuron_commit.rs:8–39` |
| 提交 | 同一个 runtime 消耗 token；再次核 owner/config/input/前驱/witness；原 `journal.commit` 重算并写入，随后外部 witness CAS。没有导入调用者给出的 checkpoint，也没有第二次模型调用。 | `hepta-neuron/src/runtime_prepared.rs:111–171` |
| 不确定／下游失败 | journal 已写而 witness 失败，保留原 pending/input/anchor；显式 reconciliation 只重试原 CAS，不重跑模型、不追加第二帧。后续 run/context admission 失败，保留已提交 receipt，不能假装 rollback。 | `runtime_prepared.rs:173–208`；`neuron_canonical_ready.rs:88–120`；`state.rs:776–830` |
| 动作执行 | 完成独立 run/context admission 后，原 `registered_software` 路径在 `state.rs:844–848` 执行；owner publication 不等于动作授权。 | `hepta-agentd/src/state.rs:844–848` |

这不是横跨 neuron、learning ledger、RunStart 和 authority 的原子事务。它的“原子”范围是同一 owner 的一次性准备对象消费与原日志／见证协议。源码明确保留 publication 后仍可能发生的授权变化和后续 admission 失败。

### 4.1 测试覆盖到底用了什么

`intelligence_neuron_bridge_test_support.rs:47–75` 包装真实 `FileAnchorWitnessStore`；失败注入只决定本次 CAS 是否拒绝。`:158–175` 真正创建 `NeuronRuntime::bootstrap_bound_v2`、原 `AgentdNeuronOwner` 并 `into_canonical`。`:82–120` 的模型控制端是显式协议 fixture：它按照原 request 生成一个绑定完整模型 tuple 的 feature receipt，drive 的第一项是输入的四倍，prediction 为零。它不是已部署的大模型或独立功效实验。

正例 `actual_owner_ready_commits_once_and_recovers_bound_files` 使用实际 `build_invocation`、invocation validation、RunStart preparation，再调用普通 Ready 相同的 commit helper；原日志／见证文件、clone 一次性语义、重开文件都参与了检查。最后 RunStart currentness closure 是测试注入。不能将该正例描述为完整签名 ObjectiveStart/Fleet/daemon 启动。

本次全 `codex-rs` exact-symbol 搜索也确认：`Owned` 的 builder override、`into_canonical` 调用仅在上述测试支持与测试文件中。非测试 consumer 已接入，但实际 host 注册／启动 producer 仍未接入。搜索原文与命令在 `CALLSITE_QUERIES.json`。

## 5. direct delivery 分支另外实现了什么

direct 的新增普通可执行入口是 `hepta-neuron-envelope-service --research-config ...` 和 `hepta-infer-worker --profile local-research-neuron --task-config ...`。它们是显式选择的 Linux 研究 profile，真实启动两个进程、核对直接连接的 PID／可执行文件／cgroup／boot 身份，传输已选择的原 publication，写入私有新 handoff 并同步文件和目录。

历史正例使用 6,376 字节的原 publication；服务 ready 后替换原文件 pathname，worker 的 handoff 仍保留原已打开对象的字节。之后是 **资格 harness** 重新读取该 handoff，把原三方签名材料交给原 controlled owner 和原 kernel 执行一次数值操作；cold recovery 重新打开真实 claim/frontier/WAL 文件后拒绝 replay，数值 forward 不再发生。

这项实验说明真实进程交付和后续 controlled 数值消费者各自工作，不能合称默认 Agentd 已自动调用外部 neuron worker。原 `SCOPE.md` 也明确列出尚未完成的四项：默认 ObjectiveStart、生产 signer/issuer 安装、live revocation 分发、C2 registered owner 与 C5 envelope 的实际组合。

## 6. 原资格证据的独立只读核验

本次先以固定 Git blob 复制 64 个源文件／资格文件，共 1,627,738 字节；逐件重算 Git blob SHA-1 和 SHA-256。`EC884_SOURCE_COPY_MANIFEST.json` SHA-256 为 `a061caf169d97f29923f80ff32719ee3ca81b794b6e2b4ae558eea17ae1768ec`。

随后独立核验三个归档的总 bytes/SHA、全部成员集合、逐成员 bytes/SHA、相对 regular-file 路径，再解析原 JUnit。没有执行归档内脚本。核验后原件完整保留在 `VERIFIED_ORIGINALS/`，不是重构摘要。

| 原资格 | 归档 SHA-256 | 已核成员 | 亲读的最后 JUnit |
|---|---|---:|---|
| neuron_owner_ready_20261208 | `e41e99ddb131c6430f9c0181e62deb0d1e7bef42ec893ce2d1d92cccda6d646c` | 43 | `validation-v5/junit.xml`：10 pass、0 fail/error；SHA `3da97ff66091a477f02ccb4ab7ed405e28c79e76e5c4d91d014a0ad43919074f` |
| preapproved_neuron_delivery_20261209 | `e06259445d9882d28f5cab83cb606fdb30d683a2bdf7e30d8d309907bc283efb` | 55 | `native-v2/junit.xml`：10 pass、0 fail/error；SHA `2e3dd623c03763bb7171a9f6c985166951814c4b9c474bb54634fb45ed289d81` |
| direct_neuron_delivery_20261209 | `6cfb21f227399b169133af55ca760b2dfaffeac57568a62ee284f9cd142caf0b` | 133 | `native-v1/junit.xml`：11 pass、0 fail/error；SHA `1566a38af4a2bbabee244d971f67d976727599307d9d1c37e9561cf177bd5498` |

JUnit 只包含实际选择的 testcase，不能从其零 skipped 字段推断全部测试已执行。原 stderr 分别记录 Ready v5 `10 passed, 321 skipped`、preapproved v2 `10 passed, 150 skipped`、direct v1 `11 passed, 161 skipped`。三个范围有重叠，不能相加成 31 个独立实验。

Ready 原失败链也已亲读：v1 的 `assert_eq` 歧义 E0659 导致未运行；v2 实际 `104 run / 103 pass / 1 fail / 332 skip`，失败是 `invalid_request_or_witness_is_rejected_before_inference` 对更早输入校验错误的预期不正确；v3 修正后 1/1，通过后 Agentd 编译 E0004；v4 五个 pending/reconciliation 检查通过后 Agentd 编译 E0432；v5 Agentd 十项通过。没有把修正导入错误称作产品 red→green，也没有把重复检查累计成独立覆盖。

源绑定核验进一步确认：Ready 发布 manifest 的 26 个最终源文件全部与 ec884 相同；其中 10 个与 v5 实测字节相同，其余有格式化后的字节差异。direct manifest 的 13 个最终文件也全部与 ec884 相同，其中 3 个和实测字节相同。原资格均明确格式化后没有重跑行为测试。本次保留该限定，没有把完整 ec884 tree 标成实测。preapproved 的五个旧源中仅两个仍与 ec884 相同，另外三个已由后续 direct 变更；旧十项结果不能直接冒充后续整树的重新测试。

`SOURCE_QUALIFICATION_BINDING.json` 还从 gzip 原 v5 payload 解码并核验了 26 个 source body 的 bytes/SHA，decoded payload SHA 为 `9719cc66604456078ab7971ac85ca04ee9f0e9ce0b816085aea1a55267f5cc61`，与原资格记录一致。

### 6.1 Root 可直接打开的资格索引

以本文件所在目录为根：

- `EC884_ORIGINALS/qualification/neuron_owner_ready_20261208/README.md`、`VALIDATION.json`、`SOURCE_MANIFEST.json`。
- `EC884_ORIGINALS/qualification/preapproved_neuron_delivery_20261209/README.md`、`SCOPE.md`、`VALIDATION.json`。
- `EC884_ORIGINALS/qualification/direct_neuron_delivery_20261209/README.md`、`SCOPE.md`、`VALIDATION.json`。
- `VERIFIED_ORIGINALS/neuron_owner_ready_20261208/validation-v1/` 至 `validation-v5/`：所有编译失败、断言失败和最后 JUnit 原件。
- `VERIFIED_ORIGINALS/preapproved_neuron_delivery_20261209/native-v1/`、`native-v2/`：首次外层编译 timeout 与后续实际十项原件。
- `VERIFIED_ORIGINALS/direct_neuron_delivery_20261209/native-v1/stderr`：第 1083 行 `DIRECT_NEURON_PROCESS` 实际进程／handoff／数值次数记录；同目录原 `junit.xml`。
- 本次独立解析结果 `HISTORICAL_QUALIFICATION_VERIFICATION.json` 和 `SOURCE_QUALIFICATION_BINDING.json`。

原 PR 状态也已通过 GitHub 重新读取：[#8215](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8215)、[#8247](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8247)、[#8256](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8256) 均为 open、draft、`merged_at=null`。API 的 `merge_commit_sha` 不等于已合并证明。原始响应在 `compare/prs_*.json`。

## 7. 普通终态到学习仍未闭合的接缝

### 7.1 现有终态是实际环境结果，不是自评伪回报

在 3ade/ec884 相同的 `registered_software_runtime.rs:158–198`，等待的是实际子进程；终态状态登记后调用 `outcomes.record_actual`，然后写 feedback route。`registered_software_outcome.rs:118–343` 核对原 action、原 Decision、真实观察和当前 RunStart，保存原语义／选择程序／签名材料，要求已注册 Observer 签 Outcome 和 relation，持有原 `IntuitionPolicyLearningSink` 的 writer 锁核验并追加 Outcome。UNKNOWN 保留原材料但不制造 Outcome。append 后的索引失败保留已确认 append，不能重执行动作。

这一点应保留；缺口不是“没有反馈”。当前 `observed_goal_error_source` 已有独立的监督反馈数据准备路径，仍需要真实 source、Evaluator dataset、Memory Replay／ModelUpdate 等既有许可。它不等于本次要接的 NDU×eligibility 参数提案通路。

### 7.2 缺少独立 CreditAllocator 生产者

`hepta-intelligence/src/outcome_credit_v2.rs:106–124` 已有真实 `LedgerWriter::append_outcome` 后再 `append_credit_batch` 的库适配，重复和部分成功语义有原测试。但 ec884 的普通 Agentd terminal 路径未调用它，也没有 `CreditAllocationBatchV1` 生产调用。

不能让原 Observer 顺便给自己分 credit。`hepta-learning-ledger/src/production.rs:444–473` 要求当前 CreditAllocator 签名；`ledger.rs:655–741` 要求它与 Decision、Outcome 的 principal/controller/credential/key 独立，并执行 terminal、一次分配、唯一 target 和守恒检查。合法更新需要真实第三角色输入，不能生成一个看似有效的字段结构代替它。

### 7.3 NDU 与 eligibility 目前仍是冻结 descriptor 组合

`plasticity_process_bootstrap.rs:323–383` 从显式 descriptor 重开 NDU 原 journal，读取 descriptor 中的固定 Q32 向量，再恢复 neuron chain。`plasticity_owner_evidence.rs:188–202` 的 `modulator_values` 是构造时冻结的私有 Vec；`:323–349` 只核新查询仍指向该选择，不能自动变成新 Outcome 的数值调制。改变 NDU 选择会令旧 resolver 拒绝，而不会刷新原 Vec。

同一 resolver 的 `current_eligibility`（`:352–375`）取当前 checkpoint，并检查旧 acknowledged anchor 仍在链上。它没有按 `action_id/run_id/Decision` 读取执行当时的 eligibility。历史更早动作的延迟反馈不能随意乘上“此刻最新”的 trace。ec884 提供真实 owner receipt，是接入这项功能的合适基础；它仍没有把每次成功 witness 后的 action-specific trace 和 terminal receipt 持久关联起来。

### 7.4 live learning ledger 所有权是独立接口问题

`plasticity_runtime.rs:122–132,183–193` 持有独占 `DurableLedger`；`plasticity_host.rs:646–719` 从它读取 admission head。普通 Decision/Outcome 的原账本已经被 `LedgerWriter` 消耗并由 `IntuitionPolicyLearningSink` 唯一持有；`DurableLedger` 不可复制，另开同一活跃文件也受排他锁约束。用第二个文件、冷快照或绕过锁“接通”都会丢失原 owner/currentness 语义。

下一步应新增显式 live-owner composition：从原 `Arc<IntuitionPolicyLearningSink>` 的同步 `with_writer` 借用中取得当前 ledger、trust 和 active dataset 核验结果，完成一次有界的 admission；不得让 guard 逃到 async await，或者把旧 descriptor API 暗改成会自动刷新的状态。该问题与 Neuron 两阶段桥分开处理。

### 7.5 PlasticityRuntime 仍是受治理的提案 owner

`plasticity_learning_producer.rs:32–37` 仅转交已具备完整签名材料的 `ParameterPlasticityProductRequestV1`。`plasticity_runtime.rs:299–309` 再解析当前 owner frontiers，调用原 `propose_agentd_plasticity_v1`。它不是拿 scalar reward 就写权重的无条件 optimizer，成功提案也不自动选择、安装或 promote 模型。原 Generator、Observer、Evaluator 证明和 generation、registry predecessor、窗口与 anchor 检查都必须保留。

## 8. 可复用的最小接入顺序及边界

1. **复用已存在 #8215 owner prepare/commit。** 集成时限定原 26 文件 owner patch 与必需的调用点，保留本轮 handoff 修复；不导入 ec884 整棵分叉树，不回退 eval-cohort，不重写 FinalUse。
2. **新增执行事实与 action-specific eligibility 的 typed 关联。** 只能由原 enrolled owner 在 journal/witness 成功后产生；绑定 run、Decision、完整 model/config/generation、原 anchor、checkpoint／eligibility 摘要、trace 解释版本和期限。准备对象不是 durable receipt；pending witness 不得发放可学习关联。
3. **真实 terminal + 独立 signed CreditBatch → 新 NDU subject。** 每次学习材料采用稳定 outcome/action/recipe 身份，新适配器重验原 active Decision、有效终态、真实 allocator 签名、target 与守恒。向量、broadcast、学习率由显式已选 recipe 决定；本任务不擅自增加或改变数值规则。
4. **引入 live learning owner adapter。** 使用唯一 LedgerWriter，而不是复制 DurableLedger；新的每请求不可变 evidence context 与旧 descriptor snapshot API 分开。锁内完成 currentness 和有界提交，锁外等待签名／外部计算；队列仅是通知，不是丢失后无法恢复的唯一事实来源。
5. **继续走既有 PlasticityRuntime 提案／安装边界。** 真实独立 attestation 尚未到达就返回显式 NotReady/拒绝；不能用 fixture 或自己构造的 admission 伪装普通生产完成。

重复反馈必须返回同一原 operation/append 结果或明确冲突，不能再 dispatch；较迟反馈必须读原动作的 trace、检查保留期限和模型解释版本，不能偷换当前 trace。重启必须依靠原 ledger/witness、原绑定和持久 source bytes 恢复；进程内 capability 不可序列化复活。若历史 trace 或关系原件不存在，正确行为是给出可归因拒绝，不能从新当前值补造历史。

以上是下一候选的实现切面，不是本次已完成的产品集成。当前可确定的复用收益是避免重写已存在的 owner 两阶段能力；真正仍缺的工作是实际 host producer enrollment、action-specific trace 关联、独立信用输入及 live ledger/NDU/admission 的连接。

## 9. 可复核产物

- `inspect_version_trees.py`：固定五树直接比较，输出完整 `TREE_COMPARISON.json` 和两树路径清单。
- `collect_ec884_sources.py`：固定 Git blob 原字节复制，Git blob 与 SHA-256 双核。
- `verify_original_qualifications.py`：三个归档全部成员核验及历史 JUnit／日志解析。
- `verify_manifest_source_bindings.py`：原资格最终源与 ec884、原 as-tested payload 的精确身份区分。
- `KEY_FILE_VERSION_BINDINGS.json`：七个关键文件在五树中的 exact blob／缺失状态。
- `CALLSITE_QUERIES.json`：Owned enrollment 和 terminal→credit/plasticity 的精确符号搜索原文。

所有检查均是源码、原件和历史记录的只读核验。它们没有形成新的训练收益、在线稳定性、实际任务改进或 RSI 结论。
