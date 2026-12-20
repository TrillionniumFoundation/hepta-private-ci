# 59395 容量阶段诊断：实际输入绑定与执行前规格

本目录在容量诊断启动前发布。源码、helper 和包装身份已来自实际成功准备/构建；三项先行回归仍需终态与后置身份，容量诊断尚无运行结果。不能由这份协议推定两个原超时已解决。

## 实际已完成的 helper

固定源码为 59395d7289d05f54dd4830a0a5c2d1843af79cd3，tree 为 ebb3f3afdb65f217a43c0dbf047c202583f60734。原正常 cargo build --locked -p codex-cli --bin codex 只运行一次，返回 0，457.6689526322298 秒；493 项指定输入、Cargo.lock 和 Git 状态前后相同。helper 565222704 B、SHA256 6f0d3aaa284cd86059511d3bd1a5da976702c21ab80482cac3c58bf63655f412 为宿主观测身份；本地没有下载并重新计算整个二进制。

该次真实新构建生成独立 result（1968 B、SHA256 ae84d968566aa2ce0888e0733ae60b001448eb5c87bf1bcdbef0da541e89c9d9）。二进制与旧 054cc 相同，不是把旧 receipt 改标签复用。六件完整 helper 原件的公开表示均在本目录，stdout/stderr 没有删行；原始身份在 ORIGINAL_IDENTITIES.json。它们证明本次构建完成，不是测试通过。

PUBLISHED_SOURCE_MANIFEST.json 是实际准备 AFTER 的原始 92145 字节，SHA256 ef73f3e1fcd4be1b471e55ff4036e6d77b8f18a356880a9c41b4943f0e41ba3e；同一完整字节随后成功上传为运行时 published manifest，没有重新生成或重序列化。493 是明确指定输入范围，不冒充所有外部编译器、传递依赖或缓存均在该清单中；完整 Git tree/clean checkout 与实际工具链分别绑定。

## 待执行的单次诊断

EXECUTION_SPEC.json 给出完整 source/tree/manifest/helper、实际 driver、原 observer/launcher、process 参数与环境、expected just argv 及顺序约束的脱敏表示。完整私有规格保留原路径、宿主别名和操作 key；其 SHA 单独记录，公开表示不冒充可直接复用的原始字节。

CAPACITY_PHASE_DIAGNOSTIC_DRIVER.py 保留实际被审阅的 12171 字节（SHA256 306465a6cf8eb6c1b38ca0ea3db019f8a8d5d68da408d672a44efb61242f1dcd）。它只在独立 checkout 应用已发布的 63461d41 阶段补丁。补丁及两文件后像定义见上级目录；scoped fmt 后必须仍精确匹配冻结后像，否则不得启动测试。

选择范围保持原两个完整 case：core 的 pending_receipt_budget_is_protected_from_other_appends_and_released_by_result，以及 worker-host 的 full_metrics_wal_rejects_batch_before_backend。仍使用原 just/observer/launcher、原 capture、单线程、零重试、原 60 秒用例上限、原输入和全部断言，仅增加成功时输出阶段日志。外层进程的 7200 秒上限覆盖准备和编译，不改变用例的 60 秒 watchdog，也不表示预定执行两小时。

启动前须取得先行三回归门的终态和正确源码/helper 后置身份；其原始非零结果也必须保留，不把先行通过设为未观测事实。两个 gate 不并发占用同一 Cargo target。诊断结束同时核对插桩 checkout、原未插桩 checkout、helper 和 observer。

## 解释边界

阶段日志包含单调时钟、格式化、stderr 与一次只读 reservation 统计扫描的观察开销。经过时间不等于 CPU，嵌套阶段不重复加总；计划容量与填充次数不当作实际已完成工作。插桩结果单独记录，不重分类 331、054cc 或 59395 的任何未插桩历史结果。

公开日志仅替换已声明的私有路径和 nonce 后无损压缩。exit/witness 是派生表示，witness 中的 exit SHA 继续指向私有原件。完整原始工具返回、EOF、版本与字节保留在私有执行档案中。
