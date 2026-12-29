# 前瞻检查点桥 V2：显式 B 恢复来源与归档失败门

本版是独立源码修订；V1 源码、HOLD 收据和此前 B 失败均不改。此时没有 B 恢复成功、检查点导出或七视频评估的实际成功声明。

## 1. 修正的归档契约

原 `mm4_archive.preserve()` 会把库存、写档、完整成员校验失败收集到返回字典，并不保证抛异常。V1 只捕获异常，可能在归档失败时仍给出成功 receipt。V2 首先把 preserve 的完整原返回 create-only 写到输出目录外的 `.ARCHIVE_RETURN.original.json`，随后要求 `preservation_passed=true`、`errors=[]`、`full_member_sha_and_eof_crc_checked=true`，且实际整档身份与 verification 均存在。任何一项不成立，最终 receipt 必须 failed，进程退出 1；科学或导出已返回的前缀仍保留。原 preserve 算法与各个归档上限不变。

归档返回放在已封口目录之外，以免在成功 ZIP 建成后又改变其成员集。`PROCESS.json` 仍是归档之前的工作状态，并显式要求最终归档与正常进程；它不取代最终 `.RECEIPT.json`。下游须核完整正常四原件、receipt、FILE_MANIFEST、整档 SHA、所有成员 SHA/EOF/CRC。

## 2. A 与恢复 B 的来源分开

A 仍使用原 source `d0001b60…` / executor `a3d11635…`，原 owner、图和 192 个 payload 不变。B 只接受独立 v2r2 的 source `128951c0…` / executor `fa9ac57a…`，固定新目录名 `first_training_recovery_q1` 与新 key。新 B 必须已经完整成功，保留原失败 job `1a2b70297f3-d253-3ccb1` 的 FAILED 身份与累计 3895 次 named attempts 口径。

本桥调用已冻结恢复版的精确 source compatibility 检查，并独立准入原 A。B 的 `RECOVERY_SOURCE_BRIDGE.json` 必须来自实际完整归档，保持原 A manifest 和生成身份，同时绑定当前消费源码。它不是把旧 A 重新封装成新 source。原 A restore 仍传原 A SHA；B 六相位使用新 B SHA。base23、独立 kernel、三个 joint11 共 58 个数组仍只从实际保存图逐字导出，不运行模型、训练、LP、native 或硬 codec。

## 3. 选择与评估边界

四个评估臂仍由已完成的 P18_08/P31_06 development 结果一次固定：原静态、shared 静态、独立 Direct、development 选中的全局模式。七个前瞻视频的窗口选择、观察值、编码或目标均不参与这次固定。P17 四视频、P37 三视频是两个 participant cluster，每个 P17 视频权重 1/8，每个 P37 视频权重 1/6。旧完整 annotation CSV 的历史读取和未知预训练/全项目历史继续披露；本版不声称标签全历史从未曝光。

未来窗口 producer 必须先核本版真实导出 normal 与归档，再一次选择固定七视频各一个合法窗口。失败视频不替换、不按质量筛除。前瞻推理复用同一个实际检查点与费用表，完整生成所有冻结臂后才能另行释放目标；没有 test-side DP、LP、更新或再次选模。

## 4. 本版只读与静态范围

本地只进行文件构造、原字比较、AST/compile；没有导入候选或读取 B 结果、目标、媒体、embedding。实际 B 恢复 normal、结果、训练 capture、source bridge 和两档 identities 必须由根代理在成功后填入新绑定；缺任一项拒绝。所有实际运行仍需独立发布与正常入口授权。
