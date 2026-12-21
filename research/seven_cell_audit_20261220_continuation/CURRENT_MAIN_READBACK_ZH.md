# 当前 main 截止回读：7e6060e

## 截止与增量结论

原审计 main：`dd25ea192c1be82044066706d38d894f74865ee6`，tree `7dbed7e359f00a64af682449c248624fe734c2d7`。本次唯一截止：`7e6060e2290d126527565933ba74a50836990ed0`，tree `42d3db53e861a474e8b88e3d5eefa117b302c5e2`。**main 已推进，不能继续写成 ref 未变化；本次净增量没有增加第二 kernel 的 Cell 实际派发，也没有增加训练到模型采用的新连接。**

[提交说明](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7e6060e2290d126527565933ba74a50836990ed0)为合并 PR #8482：“test(agentd): keep native capture fixtures on a local executor”。第一父提交恰为原审计 main；另一父提交 `c3302fffd59e1e5db016abdf251027cb591430e8` 与合并结果拥有同一 tree。[固定比较](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/dd25ea192c1be82044066706d38d894f74865ee6...7e6060e2290d126527565933ba74a50836990ed0)返回 ahead 9、behind 0；9 是包含反复 reanchor/merge 的分支历史，最终文件净差只有 **4 个测试/fixture 文件、15 行增加、1 行删除**。

三个测试改为 `LocalSet::new().run_until(run_fixture()).await`；共用 fixture 把 `tokio::spawn` 改为 `tokio::task::spawn_local`。没有产品源码净差。本次只读 GitHub 提交、比较、目录对象与相关源码，不运行测试，不追逐截止之后的 ref，不修改 main 或研究分支。

## 精确 changed pins

以下相对 `codex-rs/hepta-agentd/tests/`；列值为 Git blob SHA。

| 文件 | dd25ea1 | 7e6060e |
| --- | --- | --- |
| `native_terminal_capture_driver.rs` | `075e1fccc8f57b58cc6e1279f2f0fbe752cb5e4e` | `0f22ce049c939679b99d6bd764c6c5249dfdecdc` |
| `native_terminal_capture_durable_driver.rs` | `75046549cfaf19475dcca8740bdde83433fca52b` | `b1551301e3c8083cfcb282e6e49b0623fcbc9edf` |
| `native_terminal_capture_durable_history.rs` | `0422f822665e95a08b9eee1e2e170cedfda8edec` | `431f2510b8c060687bac71d2e930800f8d5f0229` |
| `support/native_capture_driver_host.rs` | `f4e4ebdf30e5df9b0a806e483aceac5b86475e78` | `a2af4607e95de3b1e4b43001b5830d5168ad154d` |

## 精确 unchanged pins

逐项比较两端完整 src 目录的 path/type/blob：neuron 94 → 94；types 36 → 36；agentd 130 → 130；artifacts 63 → 63，均无新增、删除或变更。子目录条目也比较其 tree SHA。下表聚焦指定核心与实际学习/发布入口，**每行的 old SHA = new SHA = 所列 SHA**。

前缀：N=`codex-rs/hepta-neuron/src/`；T=`codex-rs/hepta-types/src/`；A=`codex-rs/hepta-agentd/src/`；L=`codex-rs/hepta-learning-artifacts/src/`。

| 文件 | 两端共同 Git blob SHA |
| --- | --- |
| `N/cell_types.rs` | `712fe850d16abeea3dc859827e0082bf3343c780` |
| `N/cell.rs` | `2ed26e46ec0628a227982d1a57d6879074138361` |
| `N/cell_inference.rs` | `6a3eca4f35dfe570c514836b5faf94dbc6fb665a` |
| `N/cell_owner.rs` | `71b69648a67b768e62dd9321e9ec14a43c4651a2` |
| `N/cell_binding.rs` | `669e52b01affd89b954d8ed099f8b097cf8ea488` |
| `N/cell_journal_codec.rs` | `ea797a9a92e0f24b3321c9f3789e3173c1b51c0a` |
| `T/cell_role.rs` | `b199071fc551314263d1904c537c83bae3e5084b` |
| `N/cell_population.rs` | `a1a10837c47ce5a7dcd9bbeffdcd35d5faeb8de6` |
| `N/cell_population_staged.rs` | `3a53ca07c61e3218626b5b0460f9d0cc8def4d85` |
| `N/cell_population_tests.rs` | `3362baee5a0c4e9ac743993146cc38d229654c61` |
| `N/cell_population_staged_tests.rs` | `bfe0f0f8c5c8265c62e58f80213db97eaa32d00d` |
| `N/cell_update.rs` | `98450a43ac2306f79dfe309628be23108f020094` |
| `N/cell_head.rs` | `43e2259fd71a000c953cad69b85f024e506de1e3` |
| `N/head_learning_contract.rs` | `591b360f9a251b9a7965cecd6afcc26879241e76` |
| `N/task_head_native.rs` | `de86c6716dc495f257f16b3f17fea66d13f7b232` |
| `N/inference_control.rs` | `4a18bed8ebb8299de2e23001f89924a14a6ecf03` |
| `A/shared_terminal_bound_training.rs` | `50621d381ddb58eb795039694fb776761f164855` |
| `A/shared_terminal_publication.rs` | `4874812018a376e582a6644accd0a3924ccd7c43` |
| `A/shared_terminal_runtime.rs` | `6a265ec0890e4b8abc2e9facfd485a4b05428c58` |
| `A/shared_terminal_cell.rs` | `cf41ee70b14473f8c590e3b593b0021642268709` |
| `A/plasticity_learning_producer.rs` | `507dc9a4e89399a3a67dc48c8f8b12f2a1a46a67` |
| `L/owner_service.rs` | `09a2c265cc427e41f7957ed1fe193b65c3de6842` |
| `L/selection.rs` | `509777a4727fccd7716d7490d0b0cdd6e2d529e2` |
| `L/cell_parameter_bundle_owner.rs` | `3d1386a8eeacd7580a955bf365c3e01b5df90792` |
| `L/lifecycle_journal.rs` | `ceeddc93e1476c3aec2930c741aebc6dfc3ff247` |

## 仍有效的架构判断

- **Cell 状态链仍绑定 Sparse。** `CellDefinitionV1.native: SparseConfig`、owner snapshot 的 `SparseCheckpoint`、step proposal/checkpoint 与 journal codec 均未变化；`CellDefinitionV2/CellCapabilityProfileV1` 的角色声明没有因本次合并成为第二 kernel 的运行时分派。此判断限定该 Cell owner 链，不否认仓库另有 HCSN/PEN 等数值实现。[当前类型](<https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-neuron/src/cell_types.rs#L47-L107>)、[角色契约](<https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-types/src/cell_role.rs#L146-L309>)。
- **population 仍消费宿主固定的完整定义表。** 四个 population 文件完全相同，`open/step/recover` 没有新增学习、独立选择或参数采用；换一张外部 selected 表不能证明新模型执行。[当前 runner](<https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-neuron/src/cell_population.rs#L41-L117>)。
- **main 不是没有真实学习/发布消费者。** 既有 `AgentdSharedReplayHostV1::train_bound` 从实际 ledger/dataset、source relation 经 `freeze_terminal_cell_from_owner_v1/fit_terminal_cell_from_owner_v1` 产生 tabular candidate；`PreparedTerminalPublicationV1::publish` 调用真实 Artifact owner，load/predict 再核 CURRENT。该既有链字节未变，发布消费者仍明确只返回只读预测，selection/FinalUse 属于独立调用方。[训练入口](<https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-agentd/src/shared_terminal_bound_training.rs#L92-L137>)、[发布与预测](<https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-agentd/src/shared_terminal_publication.rs#L1-L6>)。
- **独立 selection 仍不授予 activation。** 其验证、记录 Selected、精确加载接口未变，不能据本次测试执行器修正宣称新的训练采用闭环。[当前 selection](<https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e6060e2290d126527565933ba74a50836990ed0/codex-rs/hepta-learning-artifacts/src/selection.rs#L1-L7>)。

## main 与研究提交必须分开

`SOURCE_TO_ADOPTION_GAPS_ZH.md` 核对的是研究提交 `98035e9f82585b6232e99837406a3ee26dc5c69a`。该提交确有 dense-head publication/cold-start 消费者；**这不是本次 main 的能力声明**。

在两端完整 src 目录中，下列精确路径均不存在：N 下 `cell_head_artifact.rs`、`cell_head_ridge.rs`、`cell_head_training.rs`、`cell_head_update.rs`、`cell_readout_model.rs`；A 下 `cell_head_artifact_publication.rs`、`cell_head_artifact_shadow.rs`、`cell_learning_cold_start.rs`、`cell_learning_cold_score.rs`、`cell_learning_training.rs`。这不否定 main 已有的 tabular/shared-terminal 路径，也不改变研究分支 A4b 的限定证据与尚未闭合的 A5a/采用接线。

## 证据边界

新 root tree 的非递归 Git API 回读含 56 条目，`truncated=false`；四个 src 目录分别完整回读并作对象身份比较。该检查是固定两提交的结构/源码增量核对，不是重新读取全仓 blob 的 SHA256 清单，也不是对新 main 的测试通过声明。报告保留原审计及研究证据的固定来源，不把其他工作的测试修正或研究分支能力合并计为本次新增成果。
