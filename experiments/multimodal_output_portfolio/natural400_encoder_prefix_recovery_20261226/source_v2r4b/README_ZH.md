# 编码器原前缀的独立续接候选 V2r3

## 实际基点与本次范围

原编码器作业 `1a2b43f0eed-d253-34812` 保持 **FAILED**。它在第 30 次模型 forward 完整返回后、下一 pooling 准入前达到原工作期限。原 87,379,299 字节 ZIP、303 帧、212 capture、91 event 和成功的独立只读核验均由 `PRIOR_FIXED.json` 固定。旧失败与两次只读任务的历史不被覆盖或追认为成功。

本候选只做下表中的独立新工作。没有重新选择窗口、增加样本、读取 private target、生成下游媒体或训练模型。

| 项目 | 已保存旧作业 | 本次新作业 | 完整数据集 |
|---|---:|---:|---:|
| processor 返回 | 30 | 34 | 64 |
| foundation forward 返回 | 30 | 34 | 64 |
| pooling 返回 | 29 | 35 | 64 |
| raw/unit F32 对 | 29 | 35 | 64 |
| 命名的算子/F32/最终返回 | 118 | 139 | 257 |

新调用的逻辑号是 90–192，局部实际计数从零开始。逻辑号 90 是唯一补做的 pooling；输入来自旧逻辑号 89 的完整返回。随后仅调用原 `Encoder.one` 的索引 30–63。新进程加载一次同字节模型，不重做任何旧 processor 或 forward。

## 原字恢复与科学代码

`vendor_encoder_v3/` 包含原实际运行的完整 30 文件闭包，逐字身份在 `INHERITANCE_MAP.json` 中列明。原 processor 参数、模型配置、CPU/F32 推理、均值 pooling、unit normalization、有限性/长度/范数门以及模态顺序不改。

待 pooling 的两个输入单独核验：

- `last_hidden_state` 为 CPU F32，形状 `[1,68,768]`，208,896 字节，SHA256 `a780b8963e7dba51949e0101a526e306a5e3fa347c61930a26dd85cd66c1e60e`。
- `attention_mask` 为 CPU int64，形状 `[1,68]`，544 字节，SHA256 `6b1c01b016ed6bf07e954f235be9bbbe3baca538b9d60562ded6df5cf4277648`。

只将已准入字节解释为原 dtype/shape 并复制到 CPU tensor，再逐字核回；没有执行 pickle 或构造保存图中的任意 Python 类。新 pooling 使用原表达式。其完整返回先写入新格式，之后才检查数值门。

旧 29 对直接从原已核 byte records 取出，和原 29 个 `.f32` 文件比对后逐字复制。旧 API/环境/模型和公共输入在本次仍独立准入：39 个包、10 个 transformers 源、15 个模型资产，以及完整的模型 pre/post 哈希都保留。16 个窗口只消费原编码器已保存的 64 个 public payload。旧 producer 的完整 source、archive、manifest、normal streams 与原输入绑定先核验；没有调用 private validator。

旧 reader 通过独立模块别名加载原 3 个文件，随即恢复平面模块绑定。它仅解析旧格式。新 HN4GC04 reader 不用于追认旧文件的耐久性。

## 一套共享记录格式

本候选逐字消费独立 pure10 的五个公共文件，资格源 MF 固定为 `cc09f8d002d8a9b708e64074d50ab840c2fca9e381253d80a2512eeb574df162`。实际资格结果目前不在源码中填造；其真实 commit、normal job、完整控制与两个原 ZIP 必须由 root 填入已成功的输入绑定。

`capture` 返回仅表示完整帧已追加；`flush` 成功后才可把该组标为 durable。每个新的 F32 对完成后显式 flush，才进入下一模态。普通组上限 32 帧/8 MiB，超过 8 MiB 的单帧单独成组，原每帧上限仍小于 64 MiB。所有源来自同一 recorder，不存在第二套编码器格式。

实际调用、结构完整 recorded、已 ACK durable 分开记账。失败或突然终止时，只有实际保存的前缀可恢复；不能把计划计数或完整但未 ACK 的尾帧写成已完成。原第 30 次 forward 的 tower hook 增量未独立保留，继续记为未知，不用“源应调用一次”的推断补成 actual。

成功路径的新日志有 250 captures、105 events、355 frames；其中 139 是本任务的命名新返回，103 是完整请求，8 是准入/环境等辅助返回。既有 118 个命名返回由旧 producer 提供。因此 257 是跨两个明确 producer 的完整命名集合，不是新作业重新执行了 257 个算子。

## 成功门

本次只将独立 pure10 harness V2 的成功准入接入。原恢复 V1 的 52 源及静态原件保持不变；新目录、key、source manifest 和实际 publication 独立。原 pure10 V1 在六份已保全报告后达到协作边界，继续保持 FAILED；V2 的十份新报告使两个资格 producer 累计十六次 case 执行，不计成十次历史总数。四个 recorder 核心和 fraction、原 30 文件编码算法、恢复本身的 103 次包装调用与所有资源上限原字不变。

资格 RESULT 明确要求 `v4r2`、单份 `cases/<name>/RETURN_BEFORE_ASSERT.json`、完整 `CASE_REPORT_INDEX.json` 与每 case 的双追加原件。对 `BYTES.raw` 和 `RETURNS.jsonl` 除全文件身份外，还逐段核连续偏移、长度、SHA、顺序、标签、原始 JSON 和每个字节引用；独立 close 必须已 ACK，记录数必须与 durable 数相等，拒绝尾部未索引字节。正常两流的独立核对仍保留。

`erp_storage_gate.py` 只读实际 pure10 结果，不重新运行故障矩阵。它核十项 case、正常 case 的 GROUP_CLOSE、预期失败 case 的原 failure marker、全部原件成员和两份 ZIP 的 SHA/CRC/EOF。另行将 normal 两流的 job、offset、EOF、hex、text、size、next_offset 与 status 的 log_bytes/log_synced/log_truncated/log_errors 对齐，避免只保存 NORMAL_LOGS 却不核完整性的缺口。

`erp_success.py` 在新 GROUP_CLOSE 完成后完整扫描并展开新 250 captures，检查全部请求/意图/返回序列、实际新计数、每个新 F32 对与 pooling 原始行字节、64 个导出文件，以及旧 29 对完全不变。最终结果还需 source/input post-check、PROCESS/RECEIPT、整个新 ZIP 和 normal exit 0/完整两流共同通过。RESULT 单独存在不足以成功准入。

失败保全不依赖前一步成功：Store close、source/input after、进程资源记录、PROCESS、清单、ZIP 和 receipt 各自尝试并保留错误。已失败的 close 不自动重试。

## 固定资源与实际时间

本次仍为 **1200 秒 cooperative work/CPU、1470 秒 normal、1 CPU、8 GiB、nice 15**。原 192 MiB Output、2 GiB 返回存储、3 GiB 完整 ZIP、8 GiB free-space 门不变。早期设计中的 2400 秒建议没有采用。

34 个 processor、34 个 forward 和 35 个 pooling 的返回大小门分别保持 16 MiB、4 MiB、64 KiB；682.1875 MiB 是这些已接受 tensor-value 返回的 subtotal，不是包括请求/元数据/内存的普遍完成保证。完整返回仍先保全，再做大小断言；超界或 I/O 失败则本次失败并保留前缀。

旧 PROCESS 没有总 CPU user/system/RSS，不能把 1207.32 秒墙时都归因于模型。新作业记录各准入阶段、模型 session 构造、invoke、tensor 转换、group sync/readback 及实际进程 user/system/RSS。嵌套计时不相加冒充独立成本。是否能在相同上限内完成，仍由新实际作业回答。

## 新 producer 与后续消费

输出 schema 为 `natural400.prefix-recovered-embeddings.v1`，这是原恢复序列化合同的版本，不表示复用 V1 执行身份。为保留数值/返回接口原字，`new_prefix_recovery_v1` 这一来源类别标记也保留；每条记录同时绑定本次独立的实际 source commit、source manifest 和 normal job。PLAN 另外明确 `source_revision=2`。旧原件仍是 FAILED，新增的独立成功不能改其原标签。该 schema 明确携带 29 对旧原字、一个旧 forward 的新 pooling、34 个新 forward、全部跨 producer 来源和旧 hook 缺口。

现有 generation/scoring 423 的旧 `fresh-embeddings.v2` 门不被伪装通过。实际续接完成后，需要另行将新恢复 producer 的成功门明确接入后续 generation；本包不会自动调用 generation 或评分，也不会取得 targets。

## 启动与尚缺的实际绑定

唯一入口为 `run_encoder_recovery.py`，由已锁 Python 的 `-I -B` 模式启动。`metadata/OPERATOR_REQUEST_TEMPLATE.json` 在完整 manifest 构建后生成；root 只填真实 commit、已成功 pure10 输入 SHA，并去掉两个非工具模板字段。新 owned workspace、key 和 output 固定在 PLAN。

源码准备、AST/compile 和 root 审阅不是执行授权。当前仍缺实际 pure10 成功原件以及本候选的新 Git publication/root authorization；缺失时入口拒绝。没有资格、processor、模型、pooling 或 target 在本次源码准备中执行。

## 发布前模板修订记录

未发布 V2 包 `4f10d14d67afe81fee8b63310b62210c4b0b943e48039daf29f58ffa4e485fd8` 和其本地静态结果保留。该包的两份输入/授权模板仍含旧资格 MF 和 V1 路径/key，虽不影响已静读 Python 算法，但不可作为启动模板。本 r2 以独立 owned `-v2r2`、`first_recovery_v2r2` 和新 key 对齐所有 PLAN/输入/授权/normal 模板；唯一 Python delta 仍为 V1→V2 的资格消费门，V2→V2r2 全部 Python 原字。该修订之前无远端物化、无模型/资格/恢复执行。

### r3 的 manifest ABI 修复

V2r2 包 `c8b89ca104dd8d5b65d5424c993db049a7ab6c804c6c1ef1ee4560ad304bba47` 保留未执行。包装器把根 SOURCE_MANIFEST.members 误写为 dict，而已冻 `erp_support.source_originals` 只接受 list[{path,bytes,sha256}]。在任何远端物化或启动之前发现，r3 修回原列表形状并采用独立 `-v2r3` 路径/key/output。全 31 个 Python 与 V2r2 原字相同；原 52 路径和全部科学字段/资源保持，静态准备对 manifest 的实际消费 ABI 和三模板同时核验。


## V2r4：旧前缀索引 ABI 修复

V2r3 实际 job `1a2b4bfaa40-d253-3650c` 保持 FAILED。旧 scanner 只有 path/records/captures/events/bytes/frame_count/last_frame_sha256 七项，没有整文件 SHA；不是改成 frames_sha256。消费者先用 stream_identity 核 82,089,801 B 原文件固定 SHA，扫描后再核同字节与文件 token，完整 212 capture 展开后再核。旧 vendor 与 RecordReader 全部原字，未补造任何返回字段。

新 normal key/output 使用独立 V2r4。模型/processor/pooling、103 新阶段、1200 s 工作及 1470 s normal 保持。实际旧前缀只读 integration 是独立 metadata/readback 作业，必须先于任何新模型授权；它可以导入原 NumPy reader，但禁止 Torch/transformers、pooling、模型、网络和 target。原 stdout 新 forward 数为 null，原字保留；仅按源码和 phase 表说明失败发生在模型会话创建之前。


### V2r4b：只读接入发现的局部变量覆盖

V2r4 首个只读 job `1a2b4d0922e-d253-3687e` 在真实旧前缀展开后保持 FAILED，0 新模型、0 pooling、0 target。新增加的整文件身份变量 `before` 被原循环的 `towers_before` 重新绑定；该失败不证明原文件变化。完整原源、102 成员归档与正常两流保留。本修订在整函数统一使用 `frame_path`、`frame_identity_*`、`frame_stat_*` 独立名称，并在相同保存前缀上另作实际只读准入；所有科学公式/调用/预算及 vendor 原字保持。
