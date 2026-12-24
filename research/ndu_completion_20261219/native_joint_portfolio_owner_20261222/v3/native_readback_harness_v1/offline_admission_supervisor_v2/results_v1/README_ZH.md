# Native 离线准备 v2 的真实执行

已发布源提交为 08ddc2f4、39350955、36e7cd96，源码 manifest 为 b0edc375a0aa4cdd3ce02e32cd6c12cbbd1ac0b209523800f63483662644be4f。

`prepare_owned` 实际成功退出 0，复制 2,511 个依赖文件、411,184,266 B，以及 47 个外部 harness 文件、1,174,726 B。隔离 ABI 为 8，原 18 件 Native 文件与锁文件的前后身份相同。

随后唯一 `core_metadata` 任务实际退出 1。首个只读 Git 子命令在 Popen 启动阶段访问 `/dev/null` 失败；`subprocess.DEVNULL` 的读写打开方式与原隔离规则冲突。该子命令 returncode 为 null、child CPU 为 0，Git 尚未启动，Cargo metadata、编译和 Native 运行均为 0。state_id 条件阶段没有授权或运行。

两项 H 作业的实际终态、完整持久输出及双 EOF 已独立读取核定。原 AUTH、RESULT、子命令预留与结果均保留原字节。SUMMARY 为不含启动 nonce 的公开终态投影。

后续修订将只修正 stdin 为只读已打开 fd；原隔离规则、预算、原 Native 源及旧 Rust 测试保持固定。v2 失败不重放，不回填为新修订结果。
