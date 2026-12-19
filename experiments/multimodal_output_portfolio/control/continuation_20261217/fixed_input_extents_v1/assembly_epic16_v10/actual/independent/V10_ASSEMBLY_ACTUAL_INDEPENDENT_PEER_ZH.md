# V10 实际 assembly 原件独立审阅

## 结论与范围

结论：**PASS_METADATA_CONSISTENCY_FOR_P_PREPARATION_NOT_P_ADMISSION**。
实际 V10 作业的完整业务原件、正常读取原文和跨文件来源账在本范围内一致，未发现新的元数据阻断。
这支持把本次实际产物用作 P 的待准入输入；不等于 P/E 已运行、科学环境已恢复或读取预算已实际通过。
本审阅仅使用正常 Git 取得的原字节及自有 JSON、字节哈希、整数比较；没有 H 调用、AST、import、候选源码执行、大媒体读取/重哈希、模型或 refs 操作。

## 固定实际身份

- 作业：`1a28c5f11e5-774e-72da`。
- 正常终态：Git `e7c6586c3b177e0f086ecdeda88347a5fd662c93`；succeeded、exit 0、完整且耐久、终态确认，未取消/超时。
- 完整 receipt：Git `63f7aedc1e90eff749b01a33ddcb898a7965483b`，115,200 B，SHA256 `43d9947105d0be86be980422ed2582a0ef265a4e873912575b562d774ac51093`。
- 最终 ROOT 收件索引：Git `88c760f06d287db2a0ce97046ed73f8342f501c7`；旧 `5442395fb3d64e8cbb545ca3842806f41c1f76ba` 保留，69 项业务原件身份没有改写。
- 实际 driver：Git `2768978936ee14e425d77380a8da92866c7c62ef`；实际 source graph：Git `b52f6bf55ac10d7b5944a970f6bfd664b8da8a53`。
- 待执行 P：Git `d803671691b91416f0c6ee7f7b22a0aa0fc53502`；准备 closure：Git `b5fe6f8ecaa0d33b985f7dfc033e1532f48b6af9`。本次未修改这组源。

## 收件完整性

68 个 evidence 叶逐一取得全文并独算 bytes、SHA256 和 Git blob，合 857,735 B。
再加完整 receipt，共 69 件、972,935 B；这也低于本次 assembly 的 1 MiB 元数据总量门。
六批 read_multiple_files 的 66 份 UTF-8 正文，与对应 Git 原文和 normal version 逐字相同；两份较大 objects/29、objects/30 及 receipt 的成功 binary 分块按 offset、chunk SHA、version、EOF 重建全文。
27 个正常 H 原件也全部取回并独算 Git 身份；其中历史 SSH/读取 deadline 失败原文原样保留，不被解释为 assembly 科学失败。
最终 8 页 stdout 的 bytes_hex、text、offset、EOF 全核，拼接所得 115,200 B 与磁盘 receipt 原字完全相同；stderr 为 0 B。
收件仅证明这些已观测字节与版本，不把多次独立读取称为原子快照或持续不变租约。

## 16 个完整对象的来源闭合

| 项目 | 独立核对结果 |
| --- | ---: |
| EPIC16 对象 | 16 |
| 完整对象累计字节 | 1,956,384,776 |
| 已验证旧前缀 | 9，共 553,064,179 B |
| canonical 区间 | 173，共 1,403,320,597 B |
| 原直接完成区间 | 34，其中 23 completed、11 superseding |
| 分片组装区间 | 139，其中 117 fragmented、22 recovered |
| 选中分片 | 708 |
| 18 个分片来源的原计划 part 行 | 743，另 35 行未选入最终对象 |

16 份最终 objects 原文均与 receipt 摘要、固定 plan 的 object ID、相对路径、原 URL、publisher MD5、期望长度及 retained path 一致。
每个对象的 ordered_provenance 与原 plan 的 prefix/extent ID 顺序完全相同；首字节为 0，闭区间相邻，末尾为完整长度减 1，没有空洞、重叠或重复 canonical ID。
173 个 canonical 的集合精确等于原 plan 的 EPIC16 区间集合，不混入模型对象。
streamed 与 final 的 bytes/SHA256/Git/MD5 一致；各 reported stat_before/stat_after 使用 JSON 数字词法保留后比较，没有把纳秒整数先舍入为 JavaScript Number。
这些是对 producer 保存的盘验证结果的独立一致性核对；本审阅没有再次读取 1.956 GB 媒体，不能冒称第二次媒体全量哈希。

## 完整 producer 回执与 HTTP 行

额外读取并逐原字核验 22 份完整 transport 回执，以及固定 210,097 B plan；其中 3 份 producer receipt 已包含在 68 叶中，未当作不同原件。
34 条直接完成行及 708 条选中 part 行均对回相应完整回执：精确首尾、长度、父 canonical、对象、URL、一次请求、206、Content-Range、Content-Length、ETag、Last-Modified 和条件请求头一致。
每条 selected part 的 record 身份、原 evidence 项、canonical ordered_parts 与最终对象 fragmentation 引用相同；该行 reported payload identity、stat 和 written-prefix SHA 也相互一致。
139 个分片 canonical 的完整覆盖、schema/method、源 receipt/record 身份与最终对象引用一致。
本审阅没有另外抓取 708 份历史 part record 正文或全部 173 份历史 canonical record 正文；上述行级核对使用完整 producer receipt 内保存的行与 16 份实际最终对象原文。
因此既没有重放 source graph，也没有把它报告读取的全部 1,271 个路径冒称为本审阅逐件全文覆盖。

## 失败、后继与费用

22 个 extent replacement 均指向原 plan 同一完整 canonical 区间和新完成来源，旧失败 receipt 没有改写。
7 类 failed_attempts（phase11、14、15、17、18、recovery15、subphase20_2）与完整原失败 receipt 的失败 canonical/part 行一致；未把旧 partial 或旧未选 payload 计作最终来源。
phase11、phase14 两项原 unknown 后继，以及 phase20/subphase2 的原 unknown 后继，继续保留 historical unknown、original_cost=null、current_process_quiescence_verified=false、original_request_replayed=false。
recovery11/18 的历史恢复语义继续由保存的原回执与固定 history source 承载，没有从本次 assembly 成功反推原未知作业未运行。
history_definition_sources 记录 5 次加载、4 个唯一完整源；本审阅独立取回这 4 份原字并核 SHA/Git。重复的 fca453 源没有被计成第五个唯一源，也未把定义加载解释为再次网络传输。
22 个唯一 job 的成本行，对回 22 份完整原 receipt；13 成功、9 失败。21 个直接绑定的正常终态原文与额外 recovery15 失败正常终态均核对。
reported_written_payload_bytes 合计 **1,536,390,281 B**，与 receipt 的有限已知账一致；这不是 wire bytes、全部历史传输成本或最终唯一文件字节。
所有 unknown 成本继续 null，未补零；未把多个 RSS 求和成峰值，也未把 wall 之和称为项目耗时。
本次 assembly 自身报告 CPU 48.439831 s、elapsed 55.80541832186282 s、maxrss 39,444,480 B；其 900 s outer /840 s checkpoint 身份不变。

## P 准入仍需实际完成的门

P 的 8,388,608 B 元数据 cap 保持原值，尚无实际 P meter 通过结果。
assembly graph 报告 1,271 个路径、12,586,717 B；该数不能直接当作 P 的读集大小。
P configure(..., None) 跳过 708 份独立 selected-part 正文（其声明长度合 1,245,416 B），还跳过重复 source/producer/helper/plan/prefix 及部分 parent/history 副本。
P 仍需读取完整 receipt、canonical 与实际历史原文，并读取自己的对象、sidecar 与来源；没有据静态差值声称完整 P 读集已经低于 8 MiB。
未运行 P，未填写或认可缺失的实际资源/MemoryMax/科学环境准入；P 还需按原合同核其真正输入与全部媒体的当前盘上身份。
本次 assembly 的 full_model_verified、model_loaded、science_executed、encoder_accepted 均为 false；自然模型、64 次 encoder forward 和训练仍不在本结论内。

## 独立核对产物与自有检查修订

- 原件身份表：Git `5c49b6497cbbbf7908c205b5c015e60211d33aee`。
- 完整对象/canonical/part 来源映射：Git `4a6f138911be8ebfdaf5ab6c3a363301a9c3dc85`。
- 自有数据 checks：Git `f775914b4e9510bc7f37137de55f09fa8b083b86`。
- 5,004 项有效检查通过，0 项未解决失败；另保留 14 项已明确 supersede 的自有初版 schema 假设错误，共 5,018 个检查记录。修订针对 previous_index 的字符串类型、recovery 的 additional_planned_body_bytes 和 phase11 的 reported_written_bytes；原科学字节从未改变。
- 一次自有 JavaScript 书写语法错误发生在任何嵌套操作前；其后只修正自有数据核对代码，不属于候选/科学执行或重跑。
- 所有上述数量均为本次独立数据谓词；不与任何 worker 自报检查数量相加，不作为 producer 授权或媒体质量证明。
