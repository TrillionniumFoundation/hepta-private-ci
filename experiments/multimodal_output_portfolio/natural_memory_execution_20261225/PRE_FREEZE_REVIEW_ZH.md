# 执行前独立复核修订

首版执行 manifest `164c2a5005724c97eeb5092dfedc8e02b4cf425cebde6f8a5545f90673543d21` 及其全部 16 个文件已逐字另存于 `natural_memory_execution_preparation_20261225/pre_review_v1`。该版只进行 AST/compile、codespell 和公开源字节容量检查，没有科学运行、模型载入或媒体解码。

独立审阅 `REVIEW_INITIAL.json`（SHA `5de720291a298d46524f276fa0190a8549d08d666a22bec6b08910278ba861eb`）指出：原 qualification 没有 `check_time`，所以把 520 秒 cooperative 窗口写入所有 role 的 ADMISSION 不准确。本次明确 qualification 为 native CPU soft/hard 550/560 与 wall 600 only；cooperative 字段为 null，520 秒检查只属于 prepare/candidate。没有修改原资格的数值定义或添加另一轮资格。

同时自查发现失败路径的 `cap += 2 MiB` 可能在正常路径已经恢复 cap 后再加一次 reserve。改为直接赋角色的固定 40/40/16 MiB 上限。这样成功或失败处理都不能把内部声明上限变成 42/18 MiB。

两项都是执行前的边界/声明修正。原科学 core `23328a5c4d5feb460cc2e21a4bd338cd9dcb16f82033e935092ced817d84e526` 的 27 个文件、目标、全部候选、模型 words、数据分割、价格和选择规则完全未改。首次运行仍须等待 owner 发布修订源、真实环境 lock 和实际 native 准入。
