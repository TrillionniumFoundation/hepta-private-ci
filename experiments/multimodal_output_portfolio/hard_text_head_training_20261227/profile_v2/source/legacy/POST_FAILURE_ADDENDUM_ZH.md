# 原 G 失败与独立组合消费的边界

原冻结 G/C v2r1 的 64 个成员不修改。G 的唯一实际作业 `1a2b565350d-d253-387ab` 正常终态为 FAILED / exit 1，原 science 与 outer 两份失败 receipt、完整 stdout/stderr 和两个 ZIP 均保留。新的只读验收成功也不追溯改变该终态。

本次缺陷是记录器返回结构的嵌套字段误读。完整 capture 的摘要在 `cap["manifest"]`，其内容 manifest SHA 位于 `cap["manifest"]["frame"]["manifest_sha256"]`，而非摘要顶层。三份原文件共四处访问需要独立修正版：G readback 一处、旧成功 G 准入两处、C readback 一处。`frame_sequence`、`capture_sequence` 和 `computation_returned` 仍在摘要顶层；只读验收报告主动扁平化后的 `capture_identities[name]["manifest_sha256"]` 不改。

原 G 已保存 `study_returned=true`、`group_closed=true`；实际计数为 1342 个已返回、已记录且已持久化调用，2514 个 capture、322 个 event、2836 个 frame。它们是保存的实际执行事实，不单独构成完整验收成功。后续必须由新的独立只读作业核验所有原成员、CRC/EOF/SHA、source、调用关系、目标释放时序、返回词、封口及真实 normal，不能只挑选五份有利返回。

`KERNEL_RESULT.original.json` 的 `semantic_counts.new_cache_consumer_named_calls=35` 是未来 C 的计划口径，不是本次 G 已执行次数。原 C 尚未启动，实际 C 调用为 0。新的消费 profile 才计划另外执行相同的 35 个 CE/梯度调用，完整保留 72 个 capture、2 个 event、74 个 frame，且不运行 G、codec、目标读取、C0、模型反向、FD、训练或参数更新。

目标文件 I/O 同样分账：G 首次释放 8 份目标，`Bank.postcheck` 再完整读取 8 份作完整性核对，共 16 次目标 payload 文件返回，均在全 44 bundles / 176 payloads 封存之后。新消费不打开目标源文件，只读已保留评分返回。

另保留先前元数据限定：`actor72_external_ce.py` 会导入 objective 模块使用 `_ce/_context`，因此旧 SOURCE_PINS 中该 helper 的 `not_imported_by_generation_or_cache=true` 文字不准确；它不调用递归/native C0 路径。这不改变冻结原文件身份，也不把 import 误记为一次 C0 调用。

新组合准入证据包括两个不同作业：原 G FAILED，以及新只读验收 normal exit 0 / complete / durable。独立验收只宣称 saved returns verified，不能授权 C。C 需根另行发布新源、绑定完整准入文件并授权唯一新 key。新 admission 不含虚假的 `normal_complete_exit0=true` 原 G 字段，也不伪造旧成功 G 合同。

所有普通 JSON 字段和 SHA 是可核查来源绑定，不是不可伪造的权限能力。新 profile 不开放生产权限、不自动采用参数，原 72 参数 CE 数学和保存 F64 law 的范围不变。
