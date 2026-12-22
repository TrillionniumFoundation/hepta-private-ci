# latest-main 固定对象差异与正式审计身份迁移核验

## 结论

对固定基线 `9b849ab60cb26677831b3fcac409317093e9585e` / tree `87bc796d1993c52fb13ebd1a45edd7b0cc446af2` 与 ROOT 指定 main 快照 `20b364bbb7d36da37a7d2015134468322d637412` / tree `4a37ace6cb14131bc5e6a59a18c4cd26e6a0c448`，完整浅层 Git tree 分层比对得到 **新增 1,792、修改 17、删除 0**。全部差异共有 1,809 个路径，不是 GitHub compare 前 300 个文件的结果。

正式索引 `551f0b27099479b57b8702ca1b46b93c734f2ea1` 的 **3,343 个不同路径**全部分别从两棵根树解析到实际对象。旧索引的 blob、bytes、已声明 mode 均与基线吻合，索引错误 0。目标快照中 **3,326 条同 path、同 blob、同 type、同 mode**；**17 条内容改变**，没有仅 mode 改变或删除的已审路径。

这 3,326 条仅满足旧对象审读证据的身份继承条件。它们没有在本轮重新逐行语义审读，也不因此获得新的集成或原生执行资格。17 条改变项必须补充新源码语义证据。正式覆盖与任何 Git ref 均未改动；目标分支身份迁移仍由 ROOT 接受。

## 完整性如何建立

比较从两个固定根树开始。相同 tree SHA 且 mode 相同的目录停止展开；不同、增加或删除的目录读取完整非 recursive tree，并处理每个直接成员。共展开 266 对目录，产生 212 个相同子树截断点，差异比较使用 276 个不同 tree 对象。待处理队列最终为空。

为避免仅凭旧索引的路径声明迁移，另对 3,343 条路径逐级解析两侧祖先。两阶段合计保存 **804 个完整浅层 tree 对象、8,038 个直接成员**；每个 tree 均依据原序的 mode、basename、20 字节 object ID 重新序列化并核对实际 Git tree SHA。树对象内保留完整成员和原 GET 全文的字节/SHA256 收据；响应文本的计算 blob SHA 明确标为未单独发布，不能当作已存在正常 Git 文档。

独立递归验证器以封存的树对象重新生成全部变化及相同子树集合，再独立解析全部索引路径。实际执行了 99,704 个纯 JavaScript 元数据断言；大量断言是重复的祖先查找，**不是原生测试数量或新语义覆盖数量**。两个真实离线反例检查均拒绝：删除一条新增文件记录；把改变的已审 blob 假标为可直接迁移。

未调用 H、Python、Cargo、模型、Git 工作树写入或 ref 更新。除先前 B67 修复 peer 外，本轮差异与迁移阶段没有读取变化文件的源码正文来冒充语义审计。

## 差异分布

| 根目录 | 新增 | 修改 | 删除 |
|---|---:|---:|---:|
| codex-rs | 1 | 17 | 0 |
| research | 1,710 | 0 | 0 |
| tools | 81 | 0 | 0 |
| 合计 | 1,792 | 17 | 0 |

完整路径、before/after mode/type/blob/bytes 在 `COMPLETE_DIFF.json`。删除清单为空已由完整比较证明。文件名变化未做启发式 rename 合并，以免同内容的新路径被误当作已审路径继承。

唯一新增的 codex-rs 文件是 `codex-rs/hepta-automation/src/taskflow_kernel_tests.rs`。17 个修改项分布为 hepta-agentd 4 项、hepta-automation 5 项、hepta-fleet 2 项、hepta-intelligence 4 项、hepta-types 2 项：

- `codex-rs/hepta-agentd/tests/native_terminal_capture_driver.rs`
- `codex-rs/hepta-agentd/tests/native_terminal_capture_durable_driver.rs`
- `codex-rs/hepta-agentd/tests/native_terminal_capture_durable_history.rs`
- `codex-rs/hepta-agentd/tests/support/native_capture_driver_host.rs`
- `codex-rs/hepta-automation/src/automation_taskflow.rs`
- `codex-rs/hepta-automation/src/taskflow_kernel.rs`
- `codex-rs/hepta-automation/src/taskflow.rs`
- `codex-rs/hepta-automation/tests/authorized_effect.rs`
- `codex-rs/hepta-automation/tests/durable_causal_chain.rs`
- `codex-rs/hepta-fleet/src/lease_ledger_tests.rs`
- `codex-rs/hepta-fleet/src/lease_ledger.rs`
- `codex-rs/hepta-intelligence/src/prompt_delivery_tests.rs`
- `codex-rs/hepta-intelligence/src/prompt_delivery.rs`
- `codex-rs/hepta-intelligence/src/prompt_pipeline_tests.rs`
- `codex-rs/hepta-intelligence/src/prompt_pipeline.rs`
- `codex-rs/hepta-types/src/cell_split_tests.rs`
- `codex-rs/hepta-types/src/cell_split.rs`

这 17 项恰好等于正式索引的全部对象漂移。研究材料的新路径不能借旧正式索引直接计入覆盖。

## 对原研究目标的范围含义

树身份显示 `codex-rs/hepta-ndu`、`hepta-neuron`、`hepta-runtime`、`hepta-learning-artifacts`、`hepta-learning-ledger` 和 `hepta-control-plane` 子树与基线相同。这只说明此快照对比没有更改这些子树，不能从中推出其实现已经满足全模态大模型目标。

新增研究材料集中在 WSP 的风险控制、root-aware 候选、HIA admission/selector、HCSN 数值导数与反向学习等目录。依据路径和扩展名，research 新增源码有 364 条、277 个不同 blob；这些数字只用于排队，重复源拷贝不是独立方法证据。tools 新增主要是 HCSN 的 channels、JVP/VJP、训练比较及 reachable inverse 源码和保留结果。

下一步优先审阅 18 个实际产品/测试变化，再检查 19 个直接关联 NDU、HIA、控制与 Hepta 学习的新增源。精确固定范围在 `PRIORITY_REVIEW_SCOPE.json`。该范围仍是待审元数据，不计正式语义覆盖；实际实验结果必须另取其原件与载体判定，不能从报告文件名推出 native-confirmed。

## 继承边界

- 同路径同对象只能继承旧对象的语义阅读记录；接口调用关系因新增调用者或改变的依赖而变化时，集成资格仍需检查。
- 旧正式索引保持 3,343 / 12,636 的原固定树口径。本轮没有把 3,326 身份相同条目当作“新增审了 3,326 个文件”。
- 如果沿用正式清单的旧总量 12,636，以完整差异推算该快照有 14,428 个叶路径；此总量起点来自正式索引，本轮没有展开所有相同子树再做一遍总量普查。
- 固定 main 快照可能继续前进。本报告绑定完整 commit/tree，不声称未来移动分支仍相同，也不推断与 R18 研究分支的祖先关系。
- 加密相关路径即使被树枚举，也仅作对象身份维护；没有开展密码算法弱点分析。

## 可复核交付

- `COMMIT_BINDINGS.json`：blob `c41fd094ebd0ae802f59c8895677b26672175450`；3629 B；SHA256 `2af07f1bc4fc684bd9ae72d6466ddc1f763a85836eb3bedc865d8f04f28b5b99`。
- `TREE_PROOF.json`：blob `6ca69676d5ab8482ad31803a067910ad082d8df5`；2041963 B；SHA256 `1027c3ef0bd99a64134109d0adcc136f6ad0e61b23a42fd78d11b9692c8f4cf6`。
- `COMPLETE_DIFF.json`：blob `dae33b978ae2040f4bc9ef8923006e9b36edd1ab`；704446 B；SHA256 `b3f524f8fff55cefee2a4a32b099aca92159eaed5d15781f0c67cc42df5b2882`。
- `INDEX_IDENTITY_MIGRATION.json`：blob `944bd0cd3e09d1d3057dc15c362dfa416e182ee4`；2620574 B；SHA256 `7335cad16352290beb28b4a18927661de361c7d359ed04797fc42baff63861ea`。
- `verify_migration.js`：blob `2c76f3d4ad021e2bfc15327d92137917e8e503c6`；9615 B；SHA256 `049dd2d3180a64bd7841ac4758613bb7adc5cff0f52e7ce49ebfab10b64b46b0`。
- `VERIFICATION.json`：blob `50f3406b4c8f875fb96361f5ed4225b5502c6b60`；1135 B；SHA256 `325e8c80ccee5cdd25606106cd615cca4b329b7c87d6c29315348de7f137d466`。
- `PRIORITY_REVIEW_SCOPE.json`：blob `989df33a9f2c53e15991e614badb23f768937df4`；15525 B；SHA256 `447ee75b0ddcc5da99f405fe816eba7e59d968651dc209d579a8833a737155ad`。

`verify_migration.js` 定义 `verifyAuditMigration(treeProof, diff, migration, formalIndexText)`，使用封存的三个 JSON 与原正式索引全文即可离线重建核验。它不访问网络、不执行源码或模型。完整正常 Git 保存/全文回读由交付 manifest 单独列明。
