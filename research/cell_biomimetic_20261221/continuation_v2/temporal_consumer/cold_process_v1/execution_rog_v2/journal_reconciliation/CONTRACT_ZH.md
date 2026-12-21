# v2 原任务 journal 的只读补充核验

原 3 项 Rust 目标均已真实 exit 0；原 RUN.py 在第三项后的严格文件比较 exit 1。此补充核验保留该事实及原 FAILURE.json、AFTER_STAGE_3.json，绝不把原驱动改称 PASS。

唯一未声明的内容变化必须是冻结 WARM_EXPORT 所指同一 Fleet/Agent home 的 objective-run-start-v1/journal.bin。不得用路径通配、豁免模型 owner、重新签名、重训、重做 warm 或重新发出任务来消除失败。

校验器使用本次测试产生的原 codex_hepta_learning_ledger 和 codex_hepta_objective 公共库。原 before 文件来自退出 warm 后的 WARM_SNAPSHOTS；after 是退出 cold 后的原 journal。两者以 File::open（O_RDONLY）进入 DurableRunStartJournal::recover。before 取自身真实 head，after 要求 Acknowledged(before anchor)。额外完整帧扫描要求末尾精确落在文件尾；任何截尾尝试不能在只读 FD 上成功。只接受旧两条与新前三条中的前两条完整对象相等、旧 bytes 为完整前缀、无 conflict、恰好追加一条 run.capture.3 / objective:3 / ingress sequence 3。

owner ID 来自先前封存 WARM_EXPORT；profile 从先前 WARM_SNAPSHOTS 的原 profile JSON 由公共 decoder 恢复，并与当前文件逐字一致。核 owner binding、subject 对应的 scope、spawn/run generation fence、profile ID/revision/digest、runtime body、snapshot 已知输入、Compiled 和 DENY_ALL。新增帧的完整 record digest/chain 必须等于真实 cold capture；核 objective observation、capture frame checkpoint、COLD_NEXT_TASK_ADMISSION、scored request objective 与实际 cold PID。RunStart record digest 覆盖整份 snapshot 和 admission payload，不以仅比较 objective digest 替代。

原函数 compare 在补充核验后仍必须产生完全相同的失败 delta。全部被观测原件的 size/SHA/mtime/inode/mode 保持不变。不打开 SQLite、不运行模型，不生成新签名/许可。历史 AuthBus 验签由原已通过的真实 cold 进程提供；此后验工具不重建原 signed body、不重新认证签名有效期、不授予任何当下权限。

编译是一个独立只读核验程序，复用已编译 rlib；不是第四个 agent 测试。保留直接 rlib、rustc、输入、程序源码与可执行文件身份。父驱动完整保存 compile/readback argv、退出和原始日志。默认仅计划，--run 才执行一次；失败不自动重跑。使用新目录，原 v1/v2 驱动、源码、DB、输出均不修改。

本结果若 PASS，应表述为“v2 三项真实测试通过，原收集合同漏列普通新任务启动 journal；独立原件核验验证唯一追加，无模型 owner 改写”。不能表述“原 v2 driver exit 0”。v1 已发生的第一次 warm 与 v2 第二次 warm 成本分别保留；不再创建第三次 warm。
