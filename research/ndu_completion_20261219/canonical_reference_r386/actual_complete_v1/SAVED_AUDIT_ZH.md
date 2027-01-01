# R386 canonical reference：完整保存原件与独立字节核验

## 结论与限定

已完整接收原归档的 277 页，18,088,560 字节整包 SHA256 为 `742e9463a7dd905f5120bf2627cdad810f862776297cb0bfacec0dfea7117f00`，与 Root 给定身份完全一致。18 个原响应分片包均已创建不可变 Git blob 并逐字读回；没有重读任何远端页，没有重启 collector、原模型或科学作业。

独立本地保存数据核验最终为 **996 项通过 / 0 项失败**，状态 `PASS_SAVED_BYTES_AND_STRUCTURAL_JOINS`。这是字节、结构和保存记录接合，不是 996 次科学测试，也不是数学结论的重新计算。核验器只导入 Python 标准库，从未导入或执行归档内 Python 程序。

## 原件身份与完整性

- 远端：`rog:/home/qian-qi/ndu-canonical-evidence-282018-r386-v1/ACTUAL_COMPLETE.tar.gz`。
- 原版本：`66306:44083556:18088560:1798797534585774753:1798797534585774753`；所有 277 页均绑定该原版本，前 276 页各 65,536 字节，末页 624 字节。
- 外层 gzip 完整解码到 EOF，CRC 通过；解码后的完整 tar 为 72,826,880 字节，SHA256 `e8730d0df26100e1c9d9a1dbbddb59cb7cb0841a5e05136acf1df1a87654405c`。
- tar 含 123 个唯一、路径规范、普通文件成员：122 个 run 原件共 72,660,277 字节，加 1 个完整 MANIFEST。没有提取整个 run 到磁盘。
- MANIFEST：73,268 字节 / `02190d6569381f7f5d496ee25f08f30b569869227a02db71e95780b8cfdfcb16`。其 122 个文件路径、原字节数、SHA256、权限字段全部与实际成员接合；128 个 inventory 条目恰好为这 122 个文件及 6 个目录。
- OWNER_RESULT 原件：353,672 字节 / `e5a7c6501f0649e8bae5aa3d5d2a6f90056dfefd1d387f5e9d27c327e1017a57`。
- WORKER_RESULT 原件：482,701 字节 / `7a60c950fe1e7d8db3a202f869dfc1c3820154ccca0f0cd51d5873824b4a447f`。
- 本次读取没有新增 H process。collector exit0/full 的事实由 Root 提供；本代理未另发 status 请求，不把本地 archive 核验写成独立 H 终态观测。

完整私有归档已保存为 [ACTUAL_COMPLETE.tar.gz](https://chatgpt.com/library?file_id=libfile_fde3_f-9cd4657f9720819198d690555b373534_8da960a3c0b48191a74898256d846263&account_id=personal)。Library create 原回执保留；本地上传原件已验证整包 SHA。未额外声称完成 Library 下载回环。

## 16 条流 / 25 个分片

逐流验证：明确固定顺序和分片名、每片不超过 4 MiB、非末片恰好 4 MiB、完整分片 SHA、顺序拼接后的物理 SHA；手工解析 stored DEFLATE 块长度与补码、空终块、trailer CRC32/ISIZE，并与标准库 zlib 的独立解码全文比较；逻辑 SHA、规范 JSON 全字重编码、唯一键、单记录尾 LF、序列化节点计数均通过。没有删除宽区间、失败字段或原始条件声明。

| 流 | 分片数 | 逻辑字节 | 物理字节 | 序列化节点 | 保存记录 |
|---|---:|---:|---:|---:|---|
| INPUT_JOIN | 1 | 76537 | 76570 | 3178 | 14 saved prior-stream receipts |
| PROJECTION_T0 | 2 | 7315027 | 7315610 | 92524 | 25 steps |
| CENTER_T0 | 1 | 333741 | 333794 | 3279 | 25 steps |
| LOCAL_T0_1 | 1 | 63433 | 63461 | 567 | 25 input rows |
| LOCAL_T0_2 | 1 | 63338 | 63366 | 567 | 25 input rows |
| LOCAL_T0_3 | 1 | 63302 | 63330 | 567 | 25 input rows |
| PROJECTION_T1 | 9 | 37412624 | 37415502 | 471708 | 128 steps |
| CENTER_T1 | 1 | 1675594 | 1675747 | 15742 | 128 steps |
| LOCAL_T1_1 | 1 | 318749 | 318797 | 2730 | 128 input rows |
| LOCAL_T1_2 | 1 | 318272 | 318320 | 2730 | 128 input rows |
| LOCAL_T1_3 | 1 | 317756 | 317804 | 2730 | 128 input rows |
| PROJECTION_T2 | 1 | 3761941 | 3762254 | 44316 | 2 steps |
| CENTER_T2 | 1 | 35812 | 35840 | 496 | 2 steps |
| LOCAL_T2_1 | 1 | 6503 | 6531 | 84 | 2 input rows |
| LOCAL_T2_2 | 1 | 6501 | 6529 | 84 | 2 input rows |
| LOCAL_T2_3 | 1 | 6558 | 6586 | 84 | 2 input rows |

合计：**51,775,688 逻辑字节 / 51,780,041 物理字节 / 641,386 序列化节点**。16 条流各含一条完整规范 JSON 记录；不得把块数、JSON 节点或分片数混作科学调用次数。

三个 projection 和 center 分别保存 25、128、2 个步骤，中心步骤合计 155，范数记录合计 144，已保存的输出坐标计数合计 4,960。九条 LOCAL 分别保存对应 25、128、2 行，总计 465 行；所有 LOCAL 结果都明确为 `CONDITIONAL_CANONICAL_LOCAL_INPUTS_ONLY`，`final_LOCAL_outputs_computed=false`、`new_checkpoint_admission=false`、`new_theta_machine_FP_bridge_proved=false`。本报告不把它们改称已求出的局部输出界。

## before / after 与外部前提

18 个 source 和 22 个 input 的 before/after 原字均完整保存在归档并独立核对；每个 worker read receipt 的 expected、observed、bytes_read 及稳定 metadata 也已接合。冻结 RUN_FREEZE 的 before/after 记录与归档原件一致。

旧 73 个 segment 的 before/after 保存记录逐项相同，但这些旧 segment 原文件不在本次 122 个 run 原件内。本核验没有重新读取它们；INPUT_JOIN 中 14 条旧流检查的记录保留为先前执行的证据，不冒称本次独立复读了旧流原字。原 Q2 collection complete 的限定和旧数学准入外部前提保持。

本核验未重新求根、计算 sqrt、提取范数、调用 NDU/模型/provider 或运行 Rust。它不证明新 θ 的机器浮点误差、不证明完整费用或生产采用资格，不增加 canonical 源审覆盖。

## 中断、失败和更正均保留

1. 原 /tmp 在前 85 页已收到时被环境重建。前 84 页已落盘，页 84 原响应已在 V8；原 exec transport disconnected 记录完整保留。85 页完整原响应先封成 6 个 Git blob；随后由原响应恢复新本地前缀，远端重读 0。
2. 页 140 的本地保存调用发生普通 exec yield，继续同一个本地 session 后 exit0。它不是远端数据错误或候选执行失败，原 yield 和完成回执均保留。
3. 初始 owner 原件副本扩展名误标为 .source；实际是完整 OWNER_RESULT JSON。后续正确文件名和说明保留，字节未改。
4. 一次本地 schema 诊断误用 inventory 的 name 字段，真实字段是 path，导致 KeyError；纠正后读取成功，原诊断失败记录未覆盖。
5. 首次 verifier 源材料化多出一个尾 LF，源码 pin guard 在执行 verifier 之前拒绝。多 LF 原文件、错误回执与按冻结原文恢复的源均保留。
6. 第一个实际 verifier 保存 **767 项中 766 项通过、1 项失败**，失败为 LOCAL_T0_1:result_identity。原因是本核验器误要求小 WORKER_RESULT 的 result 与完整流 result 全对象相同。全读 `canonical_native_work.py` 后确认 `invoke_and_retain` 和 `run_fixed` 明确从小汇总中省略 local_tubes，完整 tubes 留在流中。V2 仅按此原合同核对小汇总字段，并另行核对所有完整 tubes 数量；原件、候选源和旧失败结果均未改变。V2 全部 996 项通过。
7. 本次没有 H binary_read 错误；所有原 H JSON 回执完整保存在 18 个 Git 分片包。未归一化、裁剪或用摘要替代原回执。

## 可复核文件

完整页索引：Git blob `b61cf4c91ef52f4da775a1b696087014e7b756cb`，86,442 字节 / `81f14d52b3d709b3a8d84c3bdc6df2578d96f697016e723660660707009cfe54`。索引包含原版本、277 页次序/块 SHA、18 个原回执 blob、Library 原回执、中断与更正，不改旧 85 页索引。

最终 verifier：`VERIFY_SAVED_STREAMS_V2.py`，21,869 字节 / `36433d5c403f72b61c5e174b1ad8d15ed0db76d188cc64bd1d61cda095672582`。
逐项结果：`SAVED_STREAM_VERIFICATION_V2.private.json`，127,992 字节 / `4f0ffc5fb044bffa3e1738762f7fa9ab20c6f470dc26d5c6a29d781d574ce179`。
完整 stdout：400 字节 / `b2bdf3c6518b2d673bb33da9a79e888f059c8ec9badf443a87960209dd9204ac`；stderr 为 0 字节。实际独立保存数据核验进程 exit0；未冒充原科学进程的新执行。

完整 packet 同时保留 V1/V2 全源、原 stdout/stderr、逐项结果、源 guard 失败、prefix 临时核验、支持源和全部索引。固定 canonical 审计基数仍为 Root 已接纳的 **1953/3898、remaining1945**。
