# 冻结 Gate：新64完整输出字节重放 V1

状态：只准备源码；本包尚未调用 replay，不运行模型、分词器、求解器、权重取整或旧资格。唯一实际调用需使用本冻结及原完整 ZIP，保留正常或失败终态。源码和数据由 Root 最终审阅，分支引用仅 Root 操作。

## 1. 固定对象及问题

沿用 commit 6b3a5c9a147a8da05e23883e0dad0291989ae8a4 的规则：S=65536、绝对隐藏值域256、binary32 ties-even 整数量化，12个旧teacher中心、64个旧开发保护点、R_i=floor(D_i/4)，进入任一闭球只选择一次原 W1；其他输入选择父 W0。没有依据新64修改中心、半径、规则或候选。

7776字节数值体 SHA256 为 61ae99a3bbdfcab023833442ab3c9e2effd0cde38b4841c145db41a2661b8744；其最后1536字节是既有绝对W1，不是新增量。来源是已完成 V8 构造原件94744 B/e0fc386041e637dd8dd4b6f6ec034a8e4a6d4ff0297873141713150c226273f6。旧Python构造函数存在于原core中，但本次不调用。

原新64科学结果保持 completed_negative：原候选严格1/5000门0/64、argmax保持63/64。先前新输入目前已经曝光；本次是同一固定集合的事后离线架构重放，不称新的未见留出或概率独立泛化。

## 2. 来源与旧schema投影

固定原ZIP为26,850,365 B，SHA256 1c908c6393934978ee0b18d0d3be9ee722f6442444a39f8ca2afed814f1db4c8。仅从 runtime_reconcile 完成全SHA并发布的本地最终路径读取；不读 .part、不重新下载、不访问H/云。

固定 capsule197278 B/ef04ccb5591c9b0f78fcb48127303a2dca0f210b251604b0bd643fac3a66c6cd、原OP12988 B/33aa1795d08f687c6b056c32c38ec416834d9148109ee60d9d7c1091c9fec3ce、规则2391 B/4d408add4bf6764dd6daeea5272c6fe1ca68f3900f3ee6f39b815ea152acad01。capsule仅提供隐藏字节、原始身份与原metrics，不能替代完整logits。

load_gate原接口只接受 pft.cell-gated-head.construction.v1；已完成V8原件使用 pft.cell-gated-head.v8-construction.v1。本driver首先核完整V8原件、source blob/SHA、旧commit、completed、rules及body，然后显式投影为load_gate所需六字段（schema、completed、rule_sha256、numeric_body、minimum_distances_decimal、radii_decimal）。原body、原minimum/radii不变。receipt完整列出source_schema、projected_schema和投影。此为来源绑定适配，不声称Python构造曾执行。

## 3. 原归档准入与唯一新工作

执行器只使用标准库。原 cell_gate_core.py（12894 B/6f4698b89b4c859c2e3a31027198be0b4c9619aa8f0d3527cb74ee5d5309e7bb）和 cell_gate_replay.py（7812 B/fcdc0516ef8c4acf8b33705393a18f399a0cc59c59650c0cc0b220080532c8c8）逐字复用。

driver核原transport ZIP/manifest/OUTER、原完整scientific JSON、source freeze及token freeze。四NPZ只各打开一次，内部12个NPY只各解析一次；仅接受ZIP_STORED和固定顺序、固定无对象dtype、canonical NPY v1 header、完整array SHA及ZIP CRC。不重新运行旧来源提取器或source suite。完整源ZIP已包含在原固定顶层归档身份内；本次不重新解压其24个源码。

从原四NPZ取得 parent_a/b、candidate_a/b 的完整32×50304 F32 logits及隐藏原字节。核capsule与原scientific的64metrics完全一致、128条调用/64prefix映射、每行hidden/logit SHA、parent/candidate隐藏逐字一致。全部非编辑50301坐标逐字比较，避免用只含三个编辑坐标的摘要代替完整词表。

一次 replay_raw_pairs、最多64 route、8192个新隐藏F32词、768个128维距离、98304坐标差平方累计、294912次显式距离算术、768次闭球比较。无新原生forward。float只出现在原metrics与计时metadata，科学路由使用有界整数；不解码logits为float，不重算KL或argmax。

## 4. 输出语义和旧teacher证据

每个新输入只从其自身已有完整 parent/candidate logits二选一。driver再次逐行核序列化后的201216字节确为所选原行；不改被选中的任何word，不重建输出。父行被选时完整相同蕴含真实KL=0、所有差0及同argmax；候选行被选时保留原始已绑定严格门/argmax布尔量，原KL只属于原F64近似测量。完成负结果仍完整保留，不把不通过写成程序失败。

原纯API的 original_archive_admission 文本明确其自身不验原归档；driver另写 adapter_archive_admission，记录本次外部准入已完成，原文本不篡改。

必须并列保留旧独立实际：tree 8b4851d0cdbf64e5ce90cc4c24f87acbc6cd52a6，actual blob130b7bb0252788d8b2144e48081bcb5d709c9345，144992 B/1aa51ae1574997145711573e37077636e4befba27b8730fd3464e88a8a64faa8，旧teacher12/12路由1、旧开发保护64/64路由0。本次不重算这76query；其结果以既有证据引入。新64若全选parent，不能仅据新64称编辑成功；旧teacher的候选路由证据负责说明门并非处处关闭。两者都不是已运行的native gated module。

## 5. 完整输出及有界运行

create-only actual_v1 下写：
- SELECTED_A_LOGITS.f32le：6438912 B。
- SELECTED_B_LOGITS.f32le：6438912 B。
- SELECTED_HIDDEN.f32le：32768 B。
- REPLAY_REPORT_V1.json 与 RUN_RECEIPT_V1.json：各至多262144 B。

前三件合计12910592 B；加两JSON硬上界13434880 B，低于总cap13697088 B。单文件FSIZE8MiB；正常stdout为小摘要，receipt无法落盘时完整stdout fallback≤262144 B。写部分失败不覆盖，不重试计算。stdout/stderr及外部终态必须保留，硬杀/进程级资源错误不虚构完整内部receipt。

单进程 Linux CPython3.12.16，-I -B，1个允许CPU，nice≥15，CPU soft15/hard20秒，AS512MiB，alarm40秒。外部 timeout -k 2s 45s，加 Bash time -p；无新增Python parent runner。受保护流程结束后正常晚观察≥40秒也拒绝完成。外部wall/user/sys为0.01秒分辨率并包含timeout轻微开销；RSS由此child内部getrusage观察，whole-process外部RSS未知时null。

源与全部输入执行前/后完整SHA均核；原ZIP各完整读一次用于前后身份（总两次本地完整read，不是两次科学重放）。归档四NPZ解码只在前一次read后各一次。显式IO ledger记录read返回字节、CRC/SHA、NPY和写入；Python导入器/OS物理IO/GCD内步不冒称已经逐项计数，完整进程成本另留。最终receipt自写/fsync/stdout不包含在其内部IO快照，正文明确列示。

## 6. 准入与失败

SOURCE_FREEZE_V1.json绑定九文件；调用者固定其bytes/SHA。包括四固定输入、两原core/replay、新driver、此协议与draft peer。新actual目录必须不存在。没有新资格suite；此前构造及独立76query不重跑。

具体命令由冻结身份生成，使用 runtime 发布的固定完整ZIP。仅在冻结源码完成静态审阅且归档ready后唯一调用。任何schema、CRC、header、source/row pin、body或输出门错误均保留partial trace，退出1，不自动改规则或重试。本包准备时所有新replay/route执行数为0。
