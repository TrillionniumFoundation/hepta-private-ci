# Native builder v4：阶段截止点修订独立复核

结论：本轮限定静态复核通过；v3 的 B2 已由这次最小修改闭合，原 B1 单命令门保持。没有执行 build、Native、旧测试或合成超时实验。

固定 v4 SOURCE_MANIFEST：2465 B，SHA256 afbbb1d7eb0ecc78f4879d45649d114a1dae7f0e2b32d1453346d4989bdabeca。
固定 patch：2648 B，SHA256 962d1f2d1966deac666caf106eefcc5c8998028d4ab7e39b327e25417c61d67b。

实读五执行源、完整 patch、协议、SOURCE_BINDINGS、REQUESTS、BUDGETS 和 manifest。独立文本重构确认 build/readback 仅新增两个阶段 check，control_common 只改 v4 固定根；seal_receipt.py、readback_process.py、BUDGETS.json 全文与 v3 原件相等。

最终 scan 返回后立刻 guard.check，位于既有异常捕获区；若扫描尾部越界，失败先进入非成功 RESULT。RESULT write/flush/fsync 与 stdout flush 完成之后，拟返回 0 的分支再次 guard.check；这个后置检查若失败，原 RESULT 与摘要保持原字节，RuntimeError 经已有外层 OWNER finally 释放锁并向外传播，实际进程不能返回 0。

所有后继仍要求独立真实 H exit0、complete/durable/confirmed/双 EOF。因此 post-report 失败即使保留 succeeded=true 的较早文件，也不能成为 seal/readback/下一 build 的成功前提。原第一失败路径不新增尾检查覆盖其首错，锁持续到正常返回或异常展开。

v6 bounded_process 的单命令 final_command_check 仍在 wait、流 fsync/close 和日志 identity 后检查 command/program 两个严格期限；Native 固定 stdin 收集器原字节未改。程序 90/290/890 s 与外层 120/300/900 s 保持，seal 仍 H30 s。core 六例及 state 六例保持。

本稿不重新评估 v6 metadata 实际运行结果，不重跑其阶段；其真实先决由根代理独立观察并绑定。也不证明编译必成功、Native 数值误差界、完整图 selector、模型/backend 或四模态完成。review 只覆盖 v3→v4 指定修订及上述实际继承文件。
