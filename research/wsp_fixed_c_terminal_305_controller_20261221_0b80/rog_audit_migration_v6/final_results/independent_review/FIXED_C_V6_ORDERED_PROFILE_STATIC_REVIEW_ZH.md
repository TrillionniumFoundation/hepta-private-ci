# V6 profile 插入序修订：独立静态复核

结论：所审差分未发现执行前阻断。复核只读源码、协议及既有失败描述，未导入目标模块、未读真实 305 图或候选内容、未执行 Actor、LP、DP、聚合、provider 请求或任何子进程科学事件。

## 关键绑定

协议 `PROTOCOL_ORDERED_FROZEN.json` 为 8663 B，SHA-256 `0fd0ac51f545426171ae6521f2669c1470367feee2564779c4f4d8f4bb546878`。其余实际输入逐项绑定在本说明的 INPUT_PINS 文件。

1. `prepared_slot` 在生成期待 bootstrap 之前，仍把整个 `private_inputs` 与含官方 `PROCESS_PROFILE.copy()` 的预期对象作全值相等比较；source、五输入、identity、before-attestation 原门保留。新 `generation_payload` 仅在临时副本恢复该 profile 的插入顺序，用于 `repr(profile)` 源码再生；随后仍比较整份原 bootstrap 字节。不更写实际 payload、bootstrap、科学输入或资源限额。这能解释 JSON `sort_keys` 往返导致的期待文本差异，并没有以语义近似替代原字门。
2. `prechild_failure_boundary` 先核已固定原 H start/status/read，原命令/key、failed exit 1、同步完整日志，及旧 STOPPED 的 completed 空集、current_batch=1 和特定 ValueError。它同时核诊断原 durable exit 0 / 完整 stdout 原字、19 bootstrap 逐字相等结论，并在新父锁之前再次逐项拒绝 19×9 个子工件的存在（含 broken symlink）。结合所审旧 failure 位于 `prepared_slot` 内、早于 CHILD_START/Popen 的调用序，修订没有把已经完成的科学 child 当作可重跑对象。该结论有赖冻结原源码和已绑定原回执，不是从文件缺席单独推导任意历史无执行。
3. 新父 `run_ordered_once` 与新原始 H receipt 路径、聚合 `aggregate_ordered_once` 均独立于旧失败目录；源差分仅 import、协议/父目录/receipt 名及前置失败边界核验。原 child ID、原 Entry、五输入、305 seal、质量数学与预算不变；一旦新 child 失败或 UNKNOWN，原停后续/不重试规则仍适用。
4. 聚合仍要求新父 H 完整 durable exit 0 和新 END/无 STOPPED，原一批 Colab + 十九批实际本地来源区分未移除。不得称全正式 Colab，也不得把本次纯格式修订或前置诊断计为 289 世界的新候选拟合。

## 范围限制

这是源码等价性/执行边界审阅，不是安装环境或未来运行成功证明。原 H `1a29c240fcc-d253-7e58` 的失败、其成本、旧锁及两个诊断的原记录必须继续保留；不能把新的成功反填为旧事件成功。源码以固定 bytes/SHA 作为输入身份，Python 对象的键顺序修复不扩大可接受 profile 值。
