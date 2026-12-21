# A5b：temporal 候选的真实工件发布与复现

日期：2026-12-21。A5b 已将真实 durable Completed/Candidate 接入既有 Artifact owner 的发布路径，并保存成功及后检失败两类持久事实。本切片没有新增独立质量准入、selector、activation 或普通 Agentd 采用。

## 1. 实现与合同在哪里

唯一 Rust 实现位于：

```text
research/seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/temporal/
  publication.rs
  publication_lineage.rs
  publication_fixture.rs
  publication_tests.rs
  lib.rs
```

`lib.rs` 显式导出六个 publication API。它们属于原 `codex-hepta-temporal-durable-research`，没有新增依赖。本目录不再保留第二份 Rust 源码；保存的是 [CONTRACT_ZH.md](CONTRACT_ZH.md)、原始输入 overlay、验证证据、finalizer 及复现说明。

首个实际发布例从训练前通过真实 Artifact owner 发布的 **5 维父 head** 开始。其 manifest 已绑定原身份 encoder、source profile、宽度和有序动作 `action.read`、`action.write`，随后才建立 bundle、冻结材料并实际训练。候选由原 Completed 读回，保留 HEPTACH1 原字节到 native `CellHeadArtifactV1` 的对应关系。原 2 维 A5a fixture 没有被补零、重定标或改称另一种 encoder。

合同宽度为既有 identity action ABI 与 HEPTACH1 的交集 5..64；本轮成功发布 fixture 实测宽度为 5，另有真实 2 维完成历史的拒绝测试。它不是对每种允许宽度的性能实验。

## 2. 实际测试结果

| 冻结输入 | 普通测试 | 独立进程 cold 门 | source 文件数 | 用途 |
| --- | --- | --- | ---: | --- |
| `publication_round1` / V1 | 21 passed，2 skipped | 2 passed，21 skipped | 480 | 首版实际发布与冷读资格 |
| `publication_round2` / V2 | **22 passed，2 skipped** | **2 passed，22 skipped** | **480** | 增加原 registry 历史前缀检查及失败证据保全后的正式输入 |

以上 skipped 为 nextest 过滤口径。每份 JUnit 只记录实际运行的 testcase，均为 `skipped=0`、`failures=0`、`errors=0`。V2 原文件是 `publication_round2/live.junit.1.xml` 和 `publication_round2/cold.junit.1.xml`，完整命令、工具版本与结果在同目录 `RESULT.json`。

V2 的 22 个普通测试包含 A5a 的 17 个原测试与 A5b 新增的 5 个测试。不能将 22 个测试全记为新增，也不能用 V1 的通过结果覆盖 V2 新增的历史检查。

| A5b 新增测试 | 本轮实际检查 |
| --- | --- |
| `original_temporal_candidate_is_published_and_cold_loaded_without_retraining` | 真实预绑定父源、真实 Completed、精确签发请求、真实 owner ACK、停止重开 owner、从实际 snapshot/payload 文件构造原 action binding 并执行、原训练 journal/witness 字节不变 |
| `source_rejection_prevents_publication_but_postcheck_failure_retains_ack` | writer 成功后由受控来源 owner 撤销来源；来源后检失败、工件后检仍成功；重试不再进入 writer，仍读回原 ACK，record 数不变 |
| `original_action_contract_cannot_be_relabelled_at_publication` | 事后重排 action IDs 或替换原 native parent pin 被拒绝 |
| `original_registry_prefix_rejects_other_storage_and_history` | 基于真实 Completed/CURRENT，检查不同 storage binding、不同历史 head、未来 record 数量、空历史；原材料不变。成功发布例另覆盖同链合法追加 |
| `legacy_two_coordinate_completion_is_not_padded_into_action_abi` | 真实旧 2 维 Completed 被 profile 检查明确拒绝 |

测试身份来自仓库既有隔离测试 realm，使用既有签名库与真实 owner 验证路径。新 candidate 使用其真实 training producer 对应的受控 writer lease；没有部署凭据、自签发生产权限或伪造 ridge receipt。

## 3. 两种“冷读”不能混为一谈

**新增 publication 成功例的 Artifact owner 冷读发生在同一个测试进程中**：先关闭实际 owner，再按已发布的 signed CURRENT 重开，读取实际 registry snapshot 与 native payload 文件，严格构造 `FrozenCellActionHeadV1` 并数值执行。它验证持久文件读回和模型解释，未另起一个 publication 独立进程。

另一个明确的 runner 阶段会用 `--run-ignored only --test-threads 1` 启动两项既有独立进程 cold 测试：

- `training_cold_tests::retained_original_journals_cold_read_without_live_objects`
- `handoff_tests::retained_candidate_handoff_without_training_or_authority_owners`

它们读取原 temporal journal/handoff，没有重新构造 live 训练对象，也没有新增 credit；runner 核对整个 retained 树在前后字节相同。**这两项不是新增的 publication 独立进程冷启测试，也不是 Agentd activation。**

## 4. 成功发布与后检失败都保留事实

`publication_round2/retained/publication-candidate/PUBLICATION_RESULT.json` 保存实际发布 ACK 与冷读输出，便于审阅的准确副本为 [execution_v2/PUBLICATION_RESULT.json](execution_v2/PUBLICATION_RESULT.json)。观测包括：

- head generation 为 2，source input width 为 5；
- native payload digest 为 `b816211a4a5d29848e34efe5fb576594e777dc8d39ab5b633d77355d0936c78f`；
- 从真实发布文件解释出的 action logits 为 `[18874368, -8388608]`，即 Q24 的 `[9/8, -1/2]`；
- source/artifact 两项后检成功；新增 credit 调用为 0；
- `independent_quality_qualification=false`、`selection=false`、`activation=false`、`RSI_claim=false`。

失败观察来自 `publication_round2/retained/publication-postcheck/POSTCHECK_RESULT.json`，副本为 [execution_v2/POSTCHECK_RESULT.json](execution_v2/POSTCHECK_RESULT.json)：真实 writer 已经成功，来源后检返回 `Training(SourceUseDenied)`，工件后检仍成功；原 ACK 可读回；重试 `publication_attempted=false`，registry 仍为 5 条记录，总 consumer entry 仍为原 1 次。

两例都在 owner 停止后保存实际 `published-artifact-owner/` 文件树。后检失败没有删除已发布的工件、改写原 ACK 或假装发布未发生。预检、发布和后检是顺序观察，不构成跨 owner 原子事务；后续使用必须另行通过相应来源和使用准入。

## 5. 测试时输入与最终源码

两轮 A5b 均从 A5a **round4 as-tested** 字节加 publication overlay 得到。复原器以每轮 480 文件清单逐项验证这个事实；不是根据目录名称或 `base_a5a_round` 字段推断。A5a 后续 fix/fmt 版本没有被偷偷拿来替代这两轮测试输入。

V2 输入在 V1 之上增加原 registry 历史前缀检查、对应测试以及停止后的成功/失败 owner 文件归档。公开 receipt 的新观察只有在与原 material 的 storage binding、原 chain prefix 连续时才可接受，不改写原 material。

V2 测试后执行 `just fix -p codex-hepta-temporal-durable-research --locked --offline` 与 `just fmt`，均 exit 0。finalizer 使用原 formatter manifest 和 13 份准确的封存输入；原输入保存在 `finalization/FINALIZER_INPUTS.json`，最终源码在 `finalization/FINAL_SOURCE_FILES.json`，完整差异在 `finalization/FINALIZATION_DIFF.patch`。

最终源码相对 V2 as-tested 共有 9 个文件变化：`handoff.rs`、`handoff_tests.rs`、`lib.rs`、4 个 `publication*.rs`、`training_tests.rs`、`training_wire.rs`。最终 handoff/training 文件与 A5a 最终版本一致；新增 publication 导出及实现位于 canonical temporal crate。

`finalization/RESULT.json` 明确记录 `tests_rerun_after_fix_fmt=false`。因此 **22 + 2 是 V2 as-tested 的真实测试结果，fix/fmt 成功是后续独立事实**。本次交付整理没有重跑已经 fix/fmt 的 Rust 测试。

## 6. 固定证据与离线还原

| 本目录输入 | SHA256 |
| --- | --- |
| `INPUT_OVERLAY_V1.json.gz` | `fdfd2d7aa33110198a0353fa84ac471fc5d63140dfb691baf7d42bde30567fca` |
| `INPUT_DELTA_V2.json.gz` | `74a061bebcae1e5684c6ddb602e045dfe479681aacd9e52b228bf83ab9a54c5a` |
| `A5B_PUBLICATION_EVIDENCE.tar.xz` | `3cb3d880eb9d1e9f66219e40f4f4501989515add6a1c473da13ce84ebec63e1c` |

证据 tar 为 185920 bytes；内部 manifest 列出 1736 个普通证据文件，加上 manifest 自身共 1737 个。`execution_v2/TEST_RESULT_SUMMARY.json` 是删去大体积 retained pin 表后的审阅摘录，保留原 RESULT SHA；完整表在 tar 中，不能用摘录代替完整归档验证。

在仓库根目录执行：

```bash
python3 research/cell_biomimetic_20261221/handoff_validation/REPLAY.py \
  --profile a5b-v2 \
  --dest /absolute/existing-parent/a5b-v2-replay
```

默认只校验输入、还原 480 个 as-tested 文件、核对完整 source manifest 和 retained 原字节，不调用 Rust/native/训练。目的目录必须是新目录，输入不会覆盖。V1 可选择 `--profile a5b-v1`，独立保存到另一个新目录。

只有显式 `--run` 才执行固定 `just test`；需要事先安装原工具版本和离线 cache，不自动联网、安装或 fetch。参数、输出布局和限制见 [A5a 复现说明](../handoff_validation/README_ZH.md)。工具不运行 finalizer，不将最终源码替换进 as-tested workspace。

本次对两个 A5b profile 都已实际运行默认 prepare/verify，逐项还原 480 个文件并在写后读回；V1/V2 输出 manifest 的原始字节和 SHA 也与各自归档相同。检查记录为 [REPLAY_PREPARE_CHECK.json](../handoff_validation/REPLAY_PREPARE_CHECK.json)，不包含新增 Rust/native/训练调用；显式 `--run` 分支未执行。

## 7. 本切片尚未证明什么

Artifact owner 的 ACK 表明相应工件经过其真实发布协议并产生持久回执。它没有证明候选优于 baseline、来源数据具有统计独立性，或该工件已经被选中并用于下一任务。

A5a 的受控零目标评价中，原 candidate 误差实际更高；A5b 的 publication fixture 也不生成独立质量资格。要继续进入生命周期、selection、activation 与 Agentd cold-start/score，仍需要真实独立评价、冻结任务和成本/保持证据、有效 selector 与 lease，以及对 temporal 完成来源的实际消费者适配。现有 strict-Memory/ridge 路径不能通过填造 receipt 来跳过。跨任务泛化、七类分化的预算收益和 RSI 继续保持未关闭。
