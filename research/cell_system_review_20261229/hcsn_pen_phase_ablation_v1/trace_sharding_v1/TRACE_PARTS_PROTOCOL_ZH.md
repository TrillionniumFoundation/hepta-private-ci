# Pen Phase 原始 trace 分片与交付说明

## 已完成的改动

云端 private profile 对单文件设有 4 MiB 上限。原 3,498 行 trace 单文件为 18,819,252 bytes。本次修改尚未发布的研究 example，把写入直接分成每片最多 512 行，保留全部原始记录；不使用压缩代替这个输出限制。

只修改入口的 trace 写入与结果清单，新增 trace_parts.rs 和独立测试文件。model.rs、原两项 example 测试以及 PREDICTIONS.bin 的数值和布局均保持。外层五个参数仍为 MODEL、MODEL_SHA256、TEST_CSV、TEST_SHA256、OUTPUT_DIRECTORY。

最终源码已冻结。单独的实际静态 GNU 构建和正式数据执行由父任务/构建代理负责；本交付没有运行正式 3,498 条模型消融。

## 精确格式

每片文件以 8 字节 ASCII HCPABT01 开始，接 little-endian u32 本片行数。随后每条记录为原始全局 u32 行号，以及 8×24 个条目，每条目 7 个原始 f32 little-endian 字。记录顺序为 step-major、cell-major；字段依次是 drive、voltage、filtered、raw_base、reduced_base、bump、original_output。

每条记录 4＋8×24×7×4＝5,380 bytes，不拆记录、不重新编号。

| 文件 | first_row | rows | bytes |
|---|---:|---:|---:|
| TRACES.part000.bin | 0 | 512 | 2,754,572 |
| TRACES.part001.bin | 512 | 512 | 2,754,572 |
| TRACES.part002.bin | 1024 | 512 | 2,754,572 |
| TRACES.part003.bin | 1536 | 512 | 2,754,572 |
| TRACES.part004.bin | 2048 | 512 | 2,754,572 |
| TRACES.part005.bin | 2560 | 512 | 2,754,572 |
| TRACES.part006.bin | 3072 | 426 | 2,291,892 |

每片均小于 4 MiB。七片原始记录总长度仍为 18,819,240 bytes；加七个 12-byte 片头共 18,819,324 bytes。若需要旧单文件表示，先生成 HCPABT01＋u32(3498)，再按片序拼接去除各 12-byte 片头后的记录，即恢复原 18,819,252-byte 布局。不能直接把七个完整文件连起来充当旧格式。

零行的工具边界约定为零文件、空清单。正式 runner 仍要求 3,498 行输入。PREDICTIONS.bin 保持原格式：12-byte 总头，每行 706 bytes，总 2,469,600 bytes。

RESULT.json 的 trace_parts 逐片给 filename、first_row、rows、bytes、format；trace_format 说明片头、本片行数、全局索引、条目和字段顺序。摘要不替代收集阶段对实际文件的 SHA256 核验。

若 Git 的单 blob 大小门要求进一步原字节切片，这是交付存储层的另一合同；不能改变上述科学输出文件的逻辑内容或冒称已经运行新的模型。

## 失败语义

行序、行数和 trace 形状在 I/O 前检查。I/O 开始后任何错误将 writer 标为失败；之后 write_row 和 finish 均拒绝。已有同名文件不覆盖。只有 flush、sync_all 和实际长度核对完成的片才加入完成清单；finish 拒绝缺行、未关片或失败状态。

失败运行可能留下部分命名文件。本实现没有声称原子发布每片或抵御同宿主并发篡改；只有成功的完整回执和经哈希核验的输出集合才可作为完成证据。

## 实际验证与版本关系

原未分片版本由父任务真实执行 408/408、0 skipped。其 8 成员 TESTED_SOURCE.zip、最终 3 成员源码和完整格式差异已只读核验；原件保留。

本分片版本另在 ROG 执行：

just test -p codex-hepta-neuron --example hcsn_pen_phase_ablation --success-output immediate

实际 10/10、0 skipped：原 2 项＋新增 8 项。新增边界覆盖 0、1、512、513、3,498 行，逐记录重组、元数据、错误行序/形状/超量、未完成流和已有文件失败。3,498 行使用合成原始位模式，包括特殊 f32 位模式；没有读取正式测试集。原 2 项中的 8 行 fixture parity 是既有功能回归，预测类别没有被作为真实标签。

真实回执为 scoped_tests_v1/RESULT.json，SHA256 eb9cf28c2f2b56c79fcb85946aeb7e6a7ca2d3d8870c7047ffbee7660d3c8f23；原 stderr 含五个 TRACE_PARTS_BOUNDARY 观察及 10 passed。outer 10,505,378,945 ns，nextest 0.218 s；它们是嵌套时间，不相加。

just fix 返回 0 且源码零改；just fmt 返回 0，只调整 writer 与新增测试的排版；未在格式化后重跑。10 成员已测源码 ZIP、5 成员最终 ZIP、5,366-byte 完整格式差异和 13,822-byte 实现差异已逐字重建核对，记录见 EVIDENCE_READBACK.json。不能把旧 408 和新 10 相加成独立覆盖总数。

cell_architecture_audit 的独审和最终格式绑定仅是独立只读检查，没有把作者实际测试冒称独审重跑。原数学文稿保持原件；本补件不声称科学质量提升、速度收益、owner 权能或 RSI 闭合。
