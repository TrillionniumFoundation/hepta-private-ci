# F55-01 / F55-02：MEM-1 局部资源所有权修复

## 结论与范围

本候选仅修改 `scripts/memory_cell_mem1/native.py`、`scripts/memory_cell_mem1/run.py`，新增同目录 `test_lifecycle.py`。目标是普通初始化、clone/restart 交付失败和退出清理的功能正确性。作者只读原始 Git 正文、编写候选文本并做普通文本/JSON/身份元数据核对；没有 Python import、AST、编译、测试、native worker、训练、模型、H 或 ref 操作。

固定前像为 commit `9b849ab60cb26677831b3fcac409317093e9585e`。native 原 blob `fe58e9d8ffb27ead999e2555ed2e684ef19acf27`，run 原 blob `5496ac8c66cf75673417e0c32d4db1e60262856a`。来自 B55 的普通功能设计 `9a04b4597f88b0490219a2e70e9b1120ba3cc3a4`；该设计的八项建议原本没有实现或执行，本包新写的十三个测试也仍未执行。固定前像不能自动代表当前 main。

## 三处所有权交接

1. NativeMemory 构造先建立空句柄字段，再进入取得 stderr、Popen、reader 和发送原 new 命令的 try。若 Popen 尚未取得，清理只看到 stderr；reader 尚未启动时不会 join。成功构造才把客户端交给调用者。
2. clone 的新客户端由本地代码持有，restore 成功才 return。restart 保留原先写 checkpoint / 独立 owner-witness、关闭旧客户端、构造新客户端、读取与 restore、PID/digest 校验的次序；本地新客户端在全部原校验完成后才 return。restore、读取或校验报错时尝试清理新客户端，绝不把旧客户端的关闭当成新客户端的终态。
3. Trial 构造先把 raw/memory/anchor 设为 None，初始化过程中只清理已取得的对象。run 的 finally 改为独立尝试 memory、anchor、raw 三项。正常路径在统计 child CPU 前关闭 memory/anchor 的既有代码位置保持，raw 仍在最后清理；没有把成本测量移到 worker 关闭之前。

## 错误保留与重复关闭

共享 `cleanup_owned` 逐一调用所有已拥有的清理动作。正常清理错误汇入 `CleanupError`，该对象保存原正文异常 `primary` 和全部清理异常 `errors`，消息同时包含各原始 repr，并以正文异常作为 cause。因而原主错误加清理错误的组合不会被既有 main 的 `repr(error)` 输出隐藏。只有出现额外清理失败时才使用聚合错误；清理成功后以原异常对象继续传播。

KeyboardInterrupt、SystemExit 等非 Exception 控制异常在尝试全部动作后仍以原控制异常传播，不变为可被 main 的 `except Exception` 消费的普通试验失败。若同一已保存关闭错误在 finally 再次返回，它不会被重复列成一个新原因。

NativeMemory 记录一次关闭尝试及其错误。成功返回后的重复 close 不重复进程控制或文件关闭；失败后的重复 close 重新抛出同一错误，不自动增加新的关闭尝试。这是显式的重复调用语义，不是“请求关闭就证明终止”。句柄仍保留，失败也不会转为正常完成。

原关闭菜单逐字保留 quit、wait(2)、必要时 terminate、wait(2)、必要时 kill、wait(2)；reader 的 join(1) 数值保持。普通协议 command 的 10 秒等待保持。新增部分仅使错误路径继续尝试其余已取得资源。没有操作共享任务、外部工作树或任何不是该客户端创建的 worker。

## 科学合同未改

普通文本等值核对确认：

- native 的 read_replies、command、predict、update、checkpoint、restore、reset 与 argmax 完整正文相同；默认 width=16、outputs=8、eta=0.5 相同。
- restart 中原 restore 参数及 PID/digest 条件去掉新增 try 的缩进后完整相同。
- Trial 的 log、check_budget、retire、features、answer、evaluate、learn、sleep、change_owner、recover 完整正文相同。
- Trial.run 除最后清理块外完整相同；dump、child_cpu_ns、main 完整相同。
- 七个 ARMS、SLEEP_ARMS、CAPS、种子规则、checkpoint 字节验证、generation/scope、Replay 资格、HOLD 与 NoUpdate 保持。原环境模块未修改。
- Trial 原初始化计算只移入 try，其既有正文去缩进后相同；所有者、随机种子、计数器、时钟采样位置在原顺序内。

上述是源文本关系，不是模型输出相同的实测，也不替代原研究程序的完整功能门。清理多执行或不再重复执行的异常路径当然会有不同的清理耗时；不把旧耗时当新测量。

## 13 个普通回归的真实边界

测试只使用标准库、临时目录、受控的 Popen/reader 替身和有限协议记录。替身 reader 同步调用真实 read_replies；真实 checkpoint 哈希与持久文件路径逻辑仍通过 production 方法。不会启动 OS worker、发送 OS 信号或执行训练。

覆盖 clone 成功/restore 普通错误；restart 成功/原校验错误/读取错误；Popen 创建错误/reader 启动错误；原关闭升级次序/一个文件关闭失败仍处理后项及重复失败；Trial 构造错误/body 与两项清理错误/受控控制异常/成功构造交付与清理。Trial.run 的两例在受控 schedule 入口直接报错，未进入任何训练或预测循环。

这些测试将验证调用与所有权，不证明真实 OS 在所有平台一定完成关闭，不是实际进程泄漏复现。真实二进制恢复另属原正常入口，本包没有运行它。

## 规则与待执行门

固定根、scripts、memory_cell_mem1 三层目录的完整条目元数据已读取；只有根 AGENTS.md，两个子目录没有 AGENTS.md。最近 scripts/pyproject.toml `4340b6b78e83971e0032a7c90852f02791d3acbf` 要求 Python >=3.10。因此没有引入 ExceptionGroup、add_note 或 __future__；不新增依赖或改变锁文件。

ROOT 在隔离 checkout 核对前像后，按根 AGENTS 执行原 just fmt，再运行 GATE.json 的唯一标准库测试命令。必须保存实际后像、退出状态和完整测试日志；十三项预期不是已通过。作者的 59 项元数据谓词也不是十三项 Python 测试。

## 保留限制

- 原 reader.join 的一秒返回没有新增 is_alive 终态断言；文件 close 也没有新的 OS 级 deadline。因此不声称这个修复证明全 close 的硬墙钟上界。
- 真实 Popen/reader/流的关闭异常会继续作为失败报告；没有保证任意异常下 worker 已终止，也没有自动重试未明确完成的关闭。
- 普通同步异常和受控 BaseException 传播在本次范围内；解释器被强杀、崩溃或任意指令边界的异步信号不是 Python 局部所有权方案的保证。
- 未更改研究资格、授权、参数或策略，也不代表多模态/NDU 接口已接通。
- 此文是作者自查，不冒充独立 peer。P 的独立审阅和 ROOT 的实际门分别留待独立原件。
