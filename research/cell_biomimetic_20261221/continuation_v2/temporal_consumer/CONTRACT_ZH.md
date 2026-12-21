# A5c：temporal 原生发布物到真实 Agentd 任务消费者

本切片新增两段真实实现：原 temporal crate 中的 `publication_consumer.rs`，以及完整 `codex-rs/hepta-agentd` 的 `cell_learning_source_policy.rs` / `cell_learning_source_score.rs`。既有 Memory/ridge 专用的私有 `CompletedCellHeadPublicationV1` 和 `PublishedCellHeadArtifactV1` 没有被冒充或放宽。

## 1. 私有来源构造和逐次使用

`PreparedTemporalActionHeadPublicationV1::load_published` 再读原 Completed journal、核对原发布请求、读取真实 Artifact Owner 的 ACK，验证历史 registry 前缀及现行源/完整祖先资格，再从真实 snapshot/payload 文件恢复同一 native head。它不重发 publication，不训练，不申请 selector 或 activation 权限。

`PublishedTemporalActionHeadV1` 逐次检查原源授权、bundle、Completed 材料、registry/trust/withdrawal/祖先和 pinned bytes。先交给宿主持久化 admission，再重验并进入数值调用。调用后的 source 和 artifact 两项检查分别保留；任一失败都会关闭该实例的缓存，但不会撤销或隐藏已经发生的数值事实或发布 ACK。

## 2. Agentd 的明确宿主扩展边界

`CurrentCellHeadPolicySourceV1` 是受信任宿主接口，不是 sealed authority 或任意插件的认证。测试中的 `source_adapter.rs` 只委托给上述私有构造对象，并持有真实 temporal journal、原 source authorization、bundle 和 parent cache。不能用人为伪造实现声称来源有效。

Agentd 自己另外验证独立 selector 签名、确切 artifact/binding/代际/目标类、实际 activation lease、原始 `AgentdObservedInvocationInputV1`、候选身份与顺序及新 policy profile。执行只替换 utility，生成真实数值对应的 scoring/assignment commitment。正常 Generator/Evaluator/Observer 资格、`prepare_v3` 和持久 `commit_v3` 仍不可省略。实例构造没有修改 AgentdConfig、分派工具效果或证明总体能力提升。

## 3. 有限、预先固定的资格例

测试先冻结参考动作、数值 profile 和通过规则，再完成两个真实 temporal 更新，之后才创建新的 AuthBus holdout 任务。父模型为 14 维，来自现有 `CalibratedCellActivationProfileV1`；动作顺序是实际 task 的 `action.read` / `action.wait`。两个候选分别接受正/负方向的受控 scalar credit，没有声称这些人工 credit 来自真实用户收益或 Memory/ridge 训练。

好候选必须在同一个新任务上优于错误的父模型，且拒绝固定的越界 probe。坏候选保持 HOLD，不能获得本测试 selector 的签名或进入 activation。好候选获得独立角色的选择及实际 lease 后，才创建第三个 AuthBus 任务并经过真实原始 capture、数值 scorer、正常角色签名及持久 policy ledger。这个过程是隔离开发域中的任务消费功能例；不是部署验收、总体校准、外部科学独立性或 RSI 证据。

其他必要拒绝包括：有 selection 但缺 activation、候选顺序替换、policy digest 替换、使用另一条 temporal source、以及 admission I/O 期间原源被撤销。撤销必须阻止后续数值入口，已存在 ACK 不消失，原训练 journal 保持不变。

## 4. 资格 workspace 与执行边界

测试源保留在本研究目录，不添加 canonical Cargo 依赖。`PREPARE_QUALIFICATION.py` 只在明确指定的**隔离完整仓库 checkout**中做资格 overlay：将三个既有 research crate 投影到实际 `codex-rs` workspace，给真实 Agentd 包加入 dev-only 本地依赖，把本目录 `agentd_tests.rs` 挂为现有 `predecision_input_tests.rs` 子模块。它没有 stub、同名替身、裁剪 Agentd、公开私有 capture，或自动网络/编译行为。

脚本保留修改前 manifests、test mount 文件与 Cargo.lock，以及 overlay 文件 SHA。执行者必须另行保留离线 lockfile 解析差异、完整测试输入、原始测试日志和运行结果。准确目标是完整 Agentd lib 的 nextest expression `test(temporal_consumer_real_source_hold_and_next_task_policy)`，通过 `just test` 运行。本文写入时 Rust 尚未执行；结果以之后归档的真实报告为准。

Artifact Owner 与 temporal journal 的恢复是同进程 close/reopen；该事实不等于独立进程 cold adoption。测试 Artifact/activation 使用受控逻辑时钟，AuthBus 和正常 policy ledger 仍走各自原有现实入口。研究结果必须逐项注明这些范围。
