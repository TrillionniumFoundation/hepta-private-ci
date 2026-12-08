# 原件进入实际计数进程的最小接缝

入口为 `python -m experiments.verification_cell_verify1.event_memory_live_import --request-sha256 <整个 stdin 原字节 SHA256>`。请求从 stdin 一次性读取，上限 16 MiB；子进程不接受原件磁盘路径，也不自行发现训练数据。`--describe` 只返回当前实现的递归源码与运行时身份，用于 native 调用方冻结新实现 epoch。

请求 exact schema 为 `hepta.event-memory-live-import-request.v1`，字段为 `transaction_id`、`mode`（identity 或 alpha）、`legacy_checkpoint_sha256`、`expected_source_identity`（sources/runtime）、`prior_checkpoint`（null 或 utf8/sha256）、`sources`、`operations`。sources 每项含 `source_id`、`body_utf8`、`body_sha256`；operations 每项含 `kind`（observe/retract）和 `source_index`。source_index 必须是精确整数，source_id 不可重复，operation 不得改变来源类型。

`body_utf8` 是真实 Memory live-entry 交付的完整正文原字节，schema 为 `hepta.native-received-external-observation.v1`，exact 字段为 schema、source_body、reception_payload、observer_evidence。前两个 payload 是原 UTF8 JSON 字符串，Observer wire 是对象。Python 接缝核对完整字节与内容关系；native CURRENT、签名、来源访问与数据集权限由外层真实 owners 保证。Python 不通过收到一个声称已签名的对象来授予权限。

观察 source_body 的 schema 为 `hepta.external-finite-observation.import-source.v1`，包含完整 original_plan、original_attempt、original_execution、original_observation UTF8 文档。接缝把 stdin 提供的 attempt/execution 原字节写入自己创建的临时私有目录，仅用于调用既有只读原件准入函数；它不会执行源程序。该函数核对真实抽样序列、typed actual/expected、事件、源码/运行时、原 Popen 身份与完整文件 SHA。准入重建的 OBSERVATION 必须与输入原件一致，再由 EventScopedMemory 派生实际 0/1/unknown 状态。

原 PLAN 的 115 源码及旧运行时身份属于历史执行 epoch；请求的 expected_source_identity 属于当前计数子进程实现，两者分别记录。新增 child 文件不会把旧原件改绑今日源码。旧 53d 仍只作 UNBOUND 指针；不导入其无域标签或校准。前一检查点只能是本实现 epoch 的完整 canonical 原字节，冷重放必须与当前 mode、legacy 指针、源码与运行时一致。

研究状态撤回 source_body 的 exact 字段为 schema=`hepta.external-event-memory-retraction.import-source.v1`、origin=`content-bound-external-unanchored`、original_withdrawal（原 UTF8）。原件包含 operation_id、prior_snapshot_sha256、protocol_sha256、reason。接缝以原撤回文件完整 SHA 作为证据，调用研究计数 retract，并保留原曝光及 journal。此操作不是 native grant revoke、原 Observer 撤回、访问权限撤回或参数遗忘。

成功输出 schema=`hepta.event-memory-live-import-result.v1`，状态 COMPLETED_UNANCHORED，包含 request_sha256、transaction_id、实际 pid、current_source_identity、逐来源 read_manifest、逐操作结果、before/after 派生分区、完整 checkpoint_utf8、完整文件 SHA 以及 canonical 内容 SHA。read_manifest 分别绑定 outer/body/reception/observer wire、四原件和历史 source/runtime。输出保持 qualified_risk=null、native_authority=false、NO_ADOPTION、executed_source_programs=0、model_forwards=0、independent_science_n=0。native Caller 应在实际读取回调里提供原字节，并保存其自身完整过程成本与权限证据。

失败返回 FAILED、错误类别和原请求 SHA，checkpoint_utf8 为 null，退出码为 1；禁止采用部分结果，也不自动重试。子进程只在本地内存中改变研究计数，成功 stdout 之外没有模型发布或采用副作用。它的自报时间不包括模块导入和最终输出序列化，外层进程等待成本另由 native Caller 记录。

本阶段 5 项测试通过，其中两个实际 stdin 子进程使用明确的机械接收 envelope 重放原先 5 组反馈，再撤回 M_A1、冷恢复并重复提交 M_A2。两次 checkpoint SHA 相同，曝光 5、当前有效 4、撤回 1；第二次反馈为 IDEMPOTENT。没有任何 native owner 或真实签名验证调用，没有增加或重跑候选程序，没有新增科学样本；这些测试不替代接下来真实 native LiveMemory→Dataset→ModelUpdate→Artifact 的联合验证。
