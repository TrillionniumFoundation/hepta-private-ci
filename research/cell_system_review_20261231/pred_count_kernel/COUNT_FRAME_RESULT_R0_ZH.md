# Core v9 计数核：原 owner 完整输出帧 R0 实际结果

## 结论和实际范围

唯一冻结请求的原监督终态为 **succeeded / exit 0**，输出完整、持久、终态确认。新资格实际完成 2 次编译发射、48 次 CoreVM、48 次 admission native、24 次原 owned native；总共 72 次 native、26 个 native 子进程。只有一个新 HIA 代码槽 adopt、一个原代码 owner、一次 acquire 和一次 release。此前数值摘要请求没有重跑。

本次取得并核对的是 **72 个实际返回 buffer、3,201,789 字节**。8 个正例的完整返回帧解码并比较全部 **66,560 个 u64 槽**；16 个拒绝例全部保持原输入及原输出，包括原先已经为 1 的 commit marker。实际输出均由原 store 的 invocation-buffer 读取，没有用期望数据组装。

这闭合的是固定 24 例的完整帧获取与原 HIA 代码/lease 寿命资格。它不把 HIA code owner 转换为 PRED/Agentd 的业务 owner；不证明任意观察历史的当前性、整个输入域、任意 alias、Beta 积分、后验归一化、模型采用或 RSI。

## 原路径及可追溯性

安装固定于 Hepta4959d90065628ef211531e7272e74d4f980d11b3。新上下文产生的 canonical Core（55,568 B）和 ELF（38,720 B）与原官方构建的固定摘要完全相同。原上下文与旧 receipt 没有被改时钟、恢复或用于新采用。

原 hia_evaluate 的两个角色使用同一候选；真正数值对照仍来自冻结的独立游程组合参考。随后使用原 OwnedSlotLeases 的同一 service/store，固定一个代码代次和 24 个调用号。每次原 invoke 都先提交完整 pending 请求，再在确认终止后提交匹配代次和代码的原响应。原 metadata 的 lease、generation、artifact、function、argument、termination 被逐项核对。

metadata 本身不含逐次 nonce。独立只读复核另外从已关闭 SQLite 的完整原字节建立只读副本，用 mode=ro、immutable=1、query_only 核对 **24 个原 nonce 对应的完整 request/result、原 acquisition、原 released lease 和 issued artifact namespace**。这一步没有打开 HIA service 或新 owner，没有重复任何 VM/native 调用。

原 owner 的 close/observe 均确认 24 completed、0 pending、精确 acquisition 已释放。原 wrapper 在关闭 owner 后再次读取同 72 个原 artifact，并和已保存实际字节比较；原 service、tool journal、owned journal 全部正常关闭。

## 计数结果与精度

实际正例仍为 genesis→0/1、zero t1→0/1、zero t63→0/1、alternating t63→0/1。T63 来自原独立组合参考的完整帧；本次没有把这些案例冒充一条实际串行运行的 64 步轨迹。

T64 每个 sign 的质量为 **9223372036854775808**，总质量为 **18446744073709551616**。原长帧最大计数为 **93238099417432800**，超过 2^53。原二进制和 UTF-8 JSON 完整保留；大整数摘要写为十进制字符串，没有经浮点 Number 往返。

参考正例 steps 为 537744、537744、538106、538106、1280618、1280618、1280618、1280618。两个原角色均吻合固定预测，并处于原每例 10,000,000 ticks 及静态保守 1,290,000 上限内。正式执行没有修改安装、步数上限或 HIA 指令。

## 原件保管与独立复核

原 wrapper 的 CLOSED_CAPTURE.zip 为 **2,382,157 B**，SHA256 **1a6102435cbc5f7d4d05b233aed78c929ccd26bb7815138fa664924a2d943894**；351 成员、350 个成员摘要，原字节回读和 CRC 通过。

随后独立只读 collector 实际完成 **68,431 项断言**，包括原 admission、24 个 journal 请求/响应、72 个原 artifact 完整字节和所有正例 u64 槽。这个数字是核对项数，不是新增实验数。collector 耗时 1.0340210479989764 秒，新 HIA import、CoreVM、native、owner、重执行均为 0。

完整私密原包为 **PRED_COUNT_FRAME_R0_PRIVATE.zip，5,849,342 B**，SHA256 **ece5123ea620aa7caf4a1875463d9183e54327686ee45af468441b16fa30a23d**；394 成员、393 个成员摘要、所有原 bytes 回读和 CRC 均通过。包含固定源码/输入、原请求/监督回执、原 SQLite、全部 actual buffer 文件及独立检查源/结果。账户路径、运行身份和原数据库留私密保管。本报告不声称 Library 上传已经完成。

## 成本与验收边界

原 admission 的两 native batch 共用 5 秒累计门。原 owned API 为每个 single-case invoke 提供 5 秒门，24 次另有最多 120 秒的名义调用额度；不能称全部 72 次共用 5 秒。本请求还受 600 秒 context、620 秒监测触发和 720 秒外层进程组监督约束。

原 RUN_RESULT 出版前墙钟为 **26.171505543999956 秒**；完整区间及 CPU、各调用包装器间隔见配套 JSON。这些不是纯 kernel 基准。原 full_cost_ledger 仅覆盖 evaluation prefix，原 expected_invocations policy 为 0、外部及完整搜索成本不完整；实际 24 次 owned 调用另行计数。没有速度优越性、净收益或完整研发成本证明。

最终采用原 outer0、完整 RESULT/CLOSED、无 FAILURE、原 owner 精确释放及全部原字节复核的联合验收。tmpfs 中成功关闭后的完整保管不等于可恢复旧 owner/lease 或跨重启继续执行资格。三个借用 buffer 仍是原 snapshot adapter 的三个独立 roots；任意指针重叠不在本资格内。
