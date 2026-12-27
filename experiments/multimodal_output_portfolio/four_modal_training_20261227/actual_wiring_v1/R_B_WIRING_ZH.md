# 四模态 V2R1：实际 A→R→目标转运→B 接线

本补充只解释已冻结协议，不改变源码、门限、次数或启动权限。A 唯一 job 为 `1a2b6dd61a0-d253-3c80c`；source commit `50ec1553d53cd2250db6d2b6e07a259aa9dcd371`，tree `1fa651abb537978b681848fd20b99156f25ece74`。root 已报告 A succeeded0、完整267/0、work110.95357892313041秒；本补充不重新远端读取或替代 root 的实际归档核验。

定义 `P=/home/qian-qi/work/ndu-four-modal-generation-training-29c21622-20261226-v2r1`。源 MF=`d0001b60af78ef8d1a6e1d873a191f8616f9c83ae0136856d89c3652263c2850`，执行器 MF=`a3d11635ba4ee2fc25188077261f2dbe46e30762166a4d5b5be749fc277475dd`。

## 1. 正常四原件：包装层与精度

| 原件 | 冻结 `admit_normal` 实际要求 |
| --- | --- |
| REQUEST | 直接 JSON，字段是实际 `h_process_start` 参数；不是工具外层 |
| START | 完整 CallToolResult JSON，`isError=false`，`content` 恰有一个 text；`_tool` 才解包其中字符串 |
| STATUS | 同上，内部是实际 succeeded/exit0 终态；complete/durable/terminal_publication_confirmed 真；automatic_retry/cancelled/timed_out 假 |
| LOGS | 同上；两流 offset=0、next_offset=size、eof=true，bytes_hex 对应完整 text UTF-8；与 STATUS 的 seen/stored/synced/errors/truncated 对齐 |

必须复制 root 已保存的四原件原字，不能将 START/STATUS/LOGS 只保存成解包对象或摘要。实际 START 内的 request_fingerprint 超过2^53：保留完整外层及 text 原字符串即可保持整数词；不要将内文先转 JS Number 再序列化。外层 `structuredContent:null` 原样保留。

当前本地 A REQUEST=`root_modal4_A_actual_v2r1/NORMAL_REQUEST.actual.json`，START=`START.original.tool.json`。目的名为 `P/normal_A/{REQUEST,START,STATUS,LOGS}.original.json`。改文件名不改变字节。root 已另写 create-only 准备器；本目录的 `prepare_r_binding.py` 只是未使用的本地元数据草案，不接管 root 安装/授权。

START 的 args/cwd/executable/host/key 必须等于 REQUEST。若日志接口只能分页，不能把人为合成对象称作原工具返回；冻结 ABI 要求完整 LOGS 原件，任何不满足需如实报告。A/R/B 由 outer 向 normal 输出简短摘要，child 的完整流另存文件。

## 2. A 原件与 R input

令 `A=P/first_generation_q1`。

| 用途 | 精确远端路径 |
| --- | --- |
| A RESULT | `A/science/RESULT.json` |
| 科学 receipt | `A/control/science.RECEIPT.json` |
| 外层 receipt | `A/OUTER_RECEIPT.json` |
| 科学 ZIP | `A/science.original.zip` |
| 控制 ZIP | `A/control.original.zip` |
| 科学 PROCESS | `A/science/PROCESS.json` |
| child PROCESS | `A/control/CHILD_PROCESS.original.json` |
| 科学 source-after | `A/science/SOURCE_AFTER.json` |
| 实际复制源 MF | `A/control/source/SOURCE_MANIFEST.json` |
| A 实际工作时间 | `A/science/ACTUAL_WORK_TIME.json` |

所有 pin 恰为 `{path,bytes,sha256}`，bytes 为 JSON 整数。小 JSON 从完整 binary_read 原字求全 SHA；分块时固定版本并拼完整再验。大档先取实际 `h_file_info` 的完整 sha256/size，与对应 receipt 的 `archive.archive_record` 一致；R 再逐成员 EOF/CRC/SHA核验。manifest SHA、某一块 SHA、ZIP全 SHA是不同身份。

root 已报告原值：RESULT8831B/`c18f860c876fbe68aa79c53811051a370187bb0c1970c8fe3ae272d1f0cad040`；scienceZIP419926193B/`13b35a75112ac2cb8a69662cbd4c32ec24c9448fd7e1df244010a047f9a7389d`；controlZIP1015669B/`7f17424fe2607269bb061b7f13ab0e60a963234bbeacec24e438196979bf4769`。

R binding 的 `stage_A.handoff_manifest_sha256` 来自 **RESULT.study.handoff_receipt.sha256**，即 `42eae269d3b2e9d876942f0d07779bb07db43053fc2e0afba07c82cc8b5b4c2a`。不能填 RESULT SHA、journal SHA或 generation_identity。generation_identity 为 `d39c5d6a96cf959ba362033c00d761ac02ab47eaeb4957ba2a1c54a943abd259`，另字段独立匹配。

R input 顶层仅四项 schema/两个MF/stage_A。stage_A 精确九项 root/job_id/normal_originals/result/science_receipt/outer_receipt/science_archive/control_archive/handoff_manifest_sha256。不加入 private 路径或 operator ledger。

## 3. R 请求与实际成功门

从冻结 R publication 模板创建 `P/ROOT_PUBLICATION_R.json`：schema=`ndu.modal4.stage-a-readback-publication.v2`，authorize_once=`first_generation_readback_q1`，automatic_retry=false；填实际 commit/tree、两个 MF、A job/resultSHA。verified 字段只能依据 root 已完成源审和 pure8 实际核验置真。

先 create-only 保存并全文读回 `P/ROOT_STAGE_A_READBACK_BINDING.json` 和 publication，再用**实际写入字节 SHA**替换冻结 R request 的 commit/publicationSHA/inputSHA 三项；其余 key/argv/resources 不改。R key=`ndu-modal4-stage-a-readback-first-29c21622-20261226-v2r1`，normal600秒、work480秒、AS2GiB、CPU1、nice15，无自动重试。

令 `R=P/first_generation_readback_q1`。

| R 原件 | 精确位置 |
| --- | --- |
| RESULT | `R/RESULT.json` |
| receipt | `P/first_generation_readback_q1.RECEIPT.json` |
| 唯一 ZIP | `P/first_generation_readback_q1.original.zip` |
| PROCESS/source-after | `R/PROCESS.json`、`R/SOURCE_AFTER.json` |
| 正常四原件 | `P/normal_R/{REQUEST,START,STATUS,LOGS}.original.json` |

**R 只有一份档、一个正常进程，无 science child/第二档。** receipt 与 ZIP 位于 R 目录外。RESULT 提前存在不代表 finalization/归档成功；必须同时核最后 normal 和 receipt。

R 完整读 A 两档、所有 typed192和实际 handoff，恢复全对象并逐词/类型/别名比较。GraphView.restore_live 无科学 forward/新owner构造；后续 table.verify_closed、Owner.validate、kernel.check 会重算已有 seal/hash，不能写成所有seal调用为0。

R RESULT 必须同 A job/resultSHA/generation_identity/handoff SHA；typed_192_payload_readback_passed、complete_live_saved_words_restored_and_compared 真；new_target_reads/new_model_codec_native_calls/new_owner_constructions_or_identity_replacements 零；existing_seal_hash_integrity_checks_recomputed 真。B 会再次读取真实 R normal、receipt、单档，而非只信这些摘要。

## 4. 受控 private 运输与 ledger

只允许 A 与 R 完整成功后，由 root 开始第一次本 profile private 读取。这里仅继承冻结 metadata，没有读取正文。

| local row / ordinal / episode | desktop private 根 | ROG files_root |
| --- | --- | --- |
| 0 / 2 / P18_08 | `/home/qian-qi/HeptaRuntimeTasks/ndu-remaining-range-windows-29c21622-20261226-v3/first_window_02_v3/science/window/private` | `P/private_after_A_R/02` |
| 1 / 3 / P31_06 | `/home/qian-qi/HeptaRuntimeTasks/ndu-remaining-range-windows-29c21622-20261226-v3/first_window_03_v3/science/window/private` | `P/private_after_A_R/03` |

每行五件：TARGET_RETURN.json、targets/0..3.raw；全部精确SHA与路径已在冻结 `OPERATOR_AFTER_A_R_TARGET_RELEASE.template.json`。descriptor29230/30297B；payload分别(19,3172,32044,12616)、(11,3172,32044,12616)，总155221B。local row0/1不可错接ordinal0/1。

create-only十件，保存全部 source工具原返回、destination写返回、完整目的读回及其身份。结果UNKNOWN先查实际身份，不盲重写。模板的passed/数量/布尔不可提前改成成功。实际 ledger=`P/OPERATOR_TARGET_RELEASE.json`：

| 字段 | 从何取得 |
| --- | --- |
| stage_A_job_id/result_sha256/generation_identity | 已核A normal/RESULT；generation须与R相同 |
| independent_readback_job_id/result_sha256 | 已核R normal/RESULT |
| 三项 before_source_access | root在首个private读取之前已核完A normal/两档/typed192及R normal/单档才置真，不事后倒填时序 |
| source_descriptor_full_returns/source_target_full_returns | 真实完成2/8原返回 |
| installer_local_validation_reads | 真实10个目的完整验证读 |
| scientific_target_calls_before_stage_B | 0；不能据此隐去operator已读10原件 |
| files local_row/mode | 恰10个唯一组合；mode=-1 descriptor，0..3 payload |
| source_file/destination_file | 恰{path,bytes,sha256}；分别匹配旧metadata和目的全字 |
| source_return_original/destination_return_original | 保存工具外层JSON文件的实际pin，不是其内部payloadSHA |

source_host=desktop，destination_host=rog；full_destination_readback_equal 仅全字一致后真。文件目的根必须预先正常create-only创建。descriptor自带监督，读取它已属于目标暴露，不是只有payload才算。当前16行均development；reserved_no_access仅表示本profile未读P17/P37，不推未知全历史。

冻结 admit_target_release核ledger和十项身份，但不重新解析20份历史工具原件证明过去时序；root须由实际保存控制确认。B科学目标接口随后独立执行2descriptor+8payload+8decode。operator preparation IO与科学调用分账。

## 5. B assembly

B binding顶层精确六项：schema、两个MF、stage_A、independent_A_readback、target_release。stage_A沿用R已核的九项。independent_A_readback精确六项root/job_id/normal_originals/result/receipt/archive，采用上一节R外置receipt/单档路径。

target_release精确四项operator_ledger、rows、stage_A_job_id、stage_A_result_sha256。rows各为{descriptor,files_root}；files_root是.../02与.../03，**不是targets子目录**。ledger pin用实际完整字节SHA。

B publication保留原schema/stage/authorize_once，填A/R实际job/resultSHA、实际commit/tree、两个MF、原pure8 binding；private_transfer_after_A_verified只在真实转运完成后置真。写并读回binding/publication后，只替换冻结request三占位。B key=`ndu-modal4-stage-b-first-29c21622-20261226-v2r1`；normal1470秒/AS2GiB/CPU1/nice15，现场磁盘准入14GiB。

B从1200秒总工作预算扣除真实A工作110.95357892313041秒及B前置实际准入/归档恢复耗时；这些上限不是实测完成保证。不得换host、扩大门或自动重试。

B依次重新准入A、恢复保存对象、准入R、准入operator ledger，之后才建立TargetIO。TargetIO接收 `admit_target_release` 返回的八字段 operator_release；不能直接塞原ledger，也不能补造原来缺失的operator_preparation。payload相位必须baseline_generation。

固定矩阵A1102+B2785=3887；192初始payload在首次私有接触前封存，训练后shared192+Direct128属于post-target development，总512不全盲。score_saved463不再生成baseline。两fresh native会话各8LINEARIZE，无旧factor、编译、FD或VJP。R只读工作独立计。

## 6. 结论与边界

本次完整核对 execute_modal4、verify_stage_a、mm4_resume、mm4_stage_b、mm4_artifacts、run_modal4、目标接口与R/B/转运模板，接线范围无新确定协议阻断。原V2 HOLD保持；V2R1的phase/operator_release修订仍有效。

该说明不授权R/B，不读取private，不运行候选或新资格；A实际成功数据明确引用root刚保存的原件。任何后续RESULT passed都必须与真实normal、receipt、source-after及全档/typed检查共同成立。
