# Pocket4 rank4 同输入兼容性：一次实际未决结果

## 实际结论

唯一冻结请求已正常运行并完整收集，**数学结论为 UNRESOLVED_RESOURCE_CAP，不是兼容或不兼容**。首个触及的限制是 `RELATIONS.jsonl` 的预先冻结16 MiB总量门；没有超时、清理信号、重试或新候选。

已提交34个ACT输入独立列及各自完整原字验证记录，保存第35个目标四向量后，在提交该列关系记录之前达到证据总量限制。全部已提交关系保留完整系数、原列索引、X/Z像和pivot。没有通过截断关系、删除前缀或放宽上限继续。

`rank_G`、`rank_N`、`rank_joint`均为null。保存结果只给出已认证的joint rank下界34；这34个basis都来自G，所以也是G中的34个独立输入列，但不能把下界当成完整秩。尚未进入PRICE列的目标/消元阶段。没有不兼容关系见证，不能据此排除rank4共同编辑范围，也不能宣称它已可行。

## 身份与原终态

- key：`wsp601614-pocket4-rank4-same-input-compatibility-20261221-v1`。
- 原协议63135 B / `86694c9b3a67b9e579e3c1e884aa033a821155c40aa5f1b817d373507c1af9b4`。
- 根准入原件2594 B / `54b58c4c5f56384a66dc44ead1d4d10761dda57bdbd2b5c1b3a60abc7b4081de`。
- 唯一工具链：dispatch216834 / session46906，轮询542dfa，终态7fda68 / exit0。
- 父记录：`accepted_complete_terminal=true`、`accepted_mathematical_decision=false`、`new_scientific_launches=1`、`cleanup_signal=null`、`automatic_retry=false`。
- 执行目录：`/tmp/wsp601614-pocket4-rank4-compatibility-execution-20261221-v1`。

正常exit0表示未决终态和原件完整保留，绝不代表数学通过。源码、输入和平台原针前后均通过原程序检查；after-only又核了冻结自有源与14件输入的完整字节。

## 实际工作与保留范围

| 保存计数 | 实际值 |
| --- | ---: |
| 原F32整数lift，全部输入及父/当前A | 390144 |
| 目标点积乘法 / 加法 | 53760 / 53760 |
| 完整目标四向量帧 | 35，每帧328 B |
| fraction-free标量更新 / 精确divmod | 473620 / 473620 |
| fraction-free乘法 / 减法 | 947240 / 473620 |
| 独立原字验证解码 / 乘法 | 591360 / 591360 |
| 独立原字验证加法 | 618240 |
| 已提交basis及完整关系记录 | 34 |
| 完整索引对象 | 69（35目标+34关系） |
| 原程序观察到的最大整数位长 | 9810 |
| 原程序basis对象计量 | 9621592 B，不是进程峰值RSS |

35个目标对应70个实际两行点积；没有重启此前单输入两点积程序。全504列的F32原字已经解码，但解码不等于目标映射、消元或兼容性已经完成。

已保存 `RELATIONS.jsonl` 为16,422,684 B，`TARGETS.bin` 为11,480 B。下一完整关系不能装入剩余额度，因此在写入前返回未决。没有未索引部分尾部，证据poison为空、close_errors为空。第35列的未提交关系不被报告成新的已保留basis。

原生HIA、模型forward、Gram、投影、候选/参数写入、优化求解器、训练、旧科学重放均为0。此次确实执行了一次精确列关系诊断，不能称为没有数学运算。

## 费用边界

| 范围 | CPU |
| --- | ---: |
| worker起点至写RESULT前 | 11.216364054 s |
| child完整wait4 user | 11.045654 s |
| child完整wait4 system | 0.252950 s |
| child完整wait4合计 | 11.298604 s |
| parent起点至COMPLETION前快照 | 0.474763256 s |
| 可相加的parent+child已观测CPU | 11.773367256 s |

worker计量嵌套在child中，不能再次相加。parent快照已包括收集与归档，但不包括其后写COMPLETION、外层shell或后续Library运输。终末前整体wall为11.846166985 s，child wall为11.444290597 s。工具等待时长不能与包含式计时相加。

这些费用产生了完整保全的未决结果，不能包装为rank4编辑成功、速度优势或NDU收益。原资源限制保持不变。

## after-only核对与保全

原 `OUTPUTS.zip` 为16,448,439 B / `448258a254d705a8c8b8388a1176166758b6d8525dff9e475a5f6ae152833750`，8成员。所有成员CRC、完整SHA、清单长度及对应原文件全字相等。完整执行目录含原ZIP及终态文件为32,896,378 B。

after-only逐个核对69个已保存对象的offset、长度与SHA，检查35目标帧头和34关系的原身份及字段长度；没有把十六进制系数再转成整数，没有重新计算Xc、Zc、秩、点积或投影。该核查是原字与保全检查，不是第二次独立数学验算。

`ACTUAL_V1_AFTER_ONLY_BYTE_REVIEW.json`保留全部原文件pins、关系身份及独立费用。`RANK4_EXECUTION_TOOL_ORIGINALS.json`保存根准入读取、唯一dispatch和两次原session轮询全文。完整私包另含全部冻结自有源码、14件原输入、claim、请求/协议、根准入、两流和原输出ZIP。

## 对后继编辑的含义

原纸面结论不变：只保护G的实数构造D*=Dc(I−PG)+DpPG存在；同时保DcN与DpG需要共同核条件。本次尚未完成后者，不提供候选，也不授权改写Pocket4。

实际阻塞是当前保存格式在较早basis阶段用尽关系证据额度，不是已证明约束矛盾。新的有限域满列秩充分判据可以作为另一个SOURCE_ONLY合同研究；它不延长或修补本次实际运行。旧结果、费用和所有原件保持不变，本轮没有Git推送。
