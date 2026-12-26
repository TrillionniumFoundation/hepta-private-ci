# 隔离SHR候选的根预审

根已读完整补丁、设计、协议、admission、retention、capture_environment和外层监督器。此发布保存22件候选原字；新增metadata准备脚本只物化候选及探测当前Python/git/ld/Z3身份。新profile不进入共享MCP/Worker，旧profile不修改。

本提交时尚无环境锁、编译、solver或native执行。只有纯元数据探测可先行；执行资格仍要完成其余资格模块的静态审读、实际锁回读及上游checkout身份/正常资源准入。1.5GiB归档是前瞻最坏容量，不是已发生计算或旧任务限额的扩大重试。
