# 初始终端保护图的共享前向工程结果

阅读`SHARED_FORWARD_RESULTS.zh.md`查看结果、实际成本与范围；`SHARED_REPLAY_PROTOCOL.zh.md`是执行前冻结协议。三个执行文件是原字节，公共控制表仅去除了私人路径，不是原可执行请求的替代。

`SMALL_RESULT`保存固定64 OOD+16旧IID资格及20个ABBA块；`FULL_RESULT`保存一次完整32k旧世界复放。所有实际完整50字段输出都在Library私有证据包，公共包只有aggregate结果、身份和代码。旧观察、checkpoint或entropy没有放入公共目录。

`shared_root_forward.py`以原AST节点捕获和复用prefix，不折叠BLAS；`run_shared_replay.py`读旧数据并逐字核对；`run_bounded_replay.py`记录外层预算/退出。`post_run_identity.py`完成后只读核对文件身份；`summarize_shared_costs.py`只整理保存计时，不重新执行模型。

独立静态与实际raw复核均已通过，二者原报告保留。源码绑定操作计数不冒称硬件跟踪，有限ABBA不冒称普遍加速；B17减速和Direct弱差异完整保留。新HIA控制核未被插入本冻结版本。没有新增世界、训练、endpoint或质量alpha，也不把工程等价当新的泛化结论。
