# 执行前生命周期修正

R0 未执行源码、7,346-byte 协议与原 source manifest 保留在 preexecution_revision/r0。R0 简单 Popen.wait 监督器不再作为执行入口；没有补造旧版本执行结果。

当前监督器直接复用已审 source_dual_gap_v1/run_source_once.py（6,516 bytes，SHA 0d852df427eee33400e33013faa1119bf8e71668ef60a0ddbdcbef98b6767669）的父死亡 SIGKILL、双侧父 PID 检查、owned PID/session/starttime 身份、waitid WNOWAIT、清理后唯一 reap。identity 与 record 两函数原文未变。差异只覆盖本任务入口、资源上限、单线程 BLAS 环境、全源双 roster 一致性和额外协议 bookend / timeout 成功门。

外部必须传入已冻结协议 SHA；child 同时接收并核该 SHA。当前小资格协议为 9,801 bytes，SHA 84207786b1797755a44d6bbd639ecae3a9b7c41bae4a86c49a48fb8ea1243db7。20 个源码文件均有启动前后 hash 核对。资格 checker 的数学与用例函数相对 R0 字节不变，仅 main 新增外部协议 pin 参数和验证。

仅编译与静态比较，没有增加资格用例或科学运行。小 q40 资格与真实四批先验仍各为 0 次。后续真实 M 组成是来源/工程核验，不把求解精度等同于当前固定目标可获得显著能力改进。
