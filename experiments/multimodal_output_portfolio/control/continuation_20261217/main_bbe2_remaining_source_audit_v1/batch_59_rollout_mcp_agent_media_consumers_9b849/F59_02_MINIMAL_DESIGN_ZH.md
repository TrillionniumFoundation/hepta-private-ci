# F59-02 最小普通正确性修复设计（尚无源码应用/运行）

固定前像：codex-rs/rollout/src/state_db.rs，Git 321096849e99c94a3d7c72d304fefb217f26b7b2，24,770B。辅助 SQL 前像：codex-rs/state/src/runtime/threads.rs，Git 4ed89c1e84c79fae6c10d0a1cd095d6d995fdc53；只读补充范围不增加覆盖。

## 需保持的不变量

文件扫描发现一个 immutable rollout，并不能据此证明它是 SQLite 当前选定的 rollout。同一 thread 可以有多份 immutable rollout。只有成功读取 `Ok(Some(existing))` 才能比较选定路径、保留显式 title/git；只有成功读取 `Ok(None)` 才能按原规则 seed。Err 是未知读取状态。

## 两个最小修改点

1. reconcile_rollout 第557行将 `.ok().flatten()` 改为显式 Result 分支：Ok(existing) 继续；Err(err) 使用原风格 warning，return。其后路径检查、metadata merge、archived 和 memory_mode 逻辑原样。
2. read_repair_rollout_path 第617–618行将 thread_id 存在时的查询拆开处理；Err 同样停止本次修复；Ok(None) 仍进入原 slow path；Ok(Some) 保持原 no-op、不同路径 return 和已有 upsert 错误行为。不要因失败擅自删除行或修改历史。

SQL upsert 的 rollout_path 更新是既有正常写操作，不在这次设计中改变。这个范围没有声称 read-modify-write 原子化：如果需要抵抗正常并发选择更新，需要另做 transaction/CAS 合同，不能夹带在本补丁里。

## 有意义的普通回归

保留 state_db_tests.rs 原 selected-path、memory_mode、显式title和 missing-row 测试。新增私有 repair 规划/typed read-result seam，证明已有metadata与另一个普通rollout同时存在时，读取Err不产生upsert/set_memory动作；Ok(None)仍按原正常路径seed；Ok(Some)保留选定项。测试错误只在内存适配器中提供，不能新增公共测试API或故障/攻击复现。此 seam 的测试只证明被抽取生产阶段，不冒称已经运行真实SQLite故障全链。

最终源码及回归必须由 ROOT 另行完整审阅，按根 AGENTS 原 just fmt/fix/test 门执行。本包没有修改依赖/锁文件，没有编译、测试或原件执行。F59-02 是静态功能设计，不能登记为已修复。
