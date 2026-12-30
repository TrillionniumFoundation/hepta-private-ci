# v1 编排与实际导入失败：独立只读审查

## 实际结论

本次没有取得 SMT 精化证明。唯一资格会话 89003 的原终态为 exit 1，`FAILED_OR_INTERRUPTED`，异常为 `FileNotFoundError: Can't open orphan path`。完成查询为 0，被审 HIA ELF 调用为 0；这是新 loader 的包资源接口缺失，不能解释为 NDU 数学反例、SMT 超时或机器码不一致。

原协议 SHA-256 为 `3a2eb5533c10c5dd716cbe5a829e25a725e109fa0d6935e02e10635cd6351faa`。实际 `qualification/RESULT.json` 为 15,280 字节，SHA-256 `41fd96190f1b39be0cd651d6751748dc04e5dbfc8764306e4bd4fa835dde8da8`；`EXECUTION_TERMINAL.json` 为 242 字节，SHA-256 `063edae1242c50373e1bbfa1de1dca157fc5c8bb8ade256123c9e2e30902b98b`。

## 源码和冻结输入核对

我完整阅读 `validate_ndu.py`、`proof_custody.py`、`run_proof.py`、机器协议和中文设计，连同此前已审的两份乘法扩展。只读抽取原 `_Theory.arguments/merge`、五义务库存和 checker/solver 身份函数，确认这些继承关系没有把原五个 u64 参数的合法数值域加入 solver 假设。

07:29:58 同轮只读核验时，82 项冻结目录输入共 24,088,168 字节，路径、普通文件、字节数与 SHA 全部符合声明；67 个受审模块名均映射到清单，53 份原 checker 身份一致。当时新 qualification 目录尚未存在。这是文件核验，不是加载或求解资格。

声明的五义务仍为一个 SAT 的非空性检查及四个 UNSAT 的违规排除：内存边界、SysV 状态、终态覆盖以及返回/abort/调用者字节精化。源码拟共享一个 60,000 ms 总期限，并在任何 unknown、错误、超时或身份变化时不准入；只有五项完整且顶层终态成功才可称完成。该设计本身不代表五项已执行。

## 失败位置及保留证据

原 PROGRESS 只有两条：82 项声明身份已核验，随后导入阶段异常。没有 `models_built`、`query_completed` 或验证结果。实际 `pinned_solver_library_opens = 0`；`python_process_handle_opens = 1` 是 ctypes 的 Python 进程句柄引导，不是打开被审 HIA ELF 或 Z3 库。

记录中五个 Z3 源模块已经进入自定义 loader。该列表在执行模块体前追加，因此不应将其表述为五个完整模块都已成功导入。最终 z3 导入并未完成。

固定 `z3core.py` 在共享库打开前调用 `importlib.resources.files('z3').joinpath('lib')`，再用 `as_file` 取得目录。v1 的 `PinnedLoader` 没有 `get_resource_reader`。实际 Python 标准库的 FileReader 要求 `loader.path` 并返回其父目录；现有 v1 没有提供这一接口。这一静态调用路径与原异常、未打开 solver 库及查询为 0 的结果一致。审查没有重新 import 或 probe 此路径。

实际主进程 wall 为 0.8312764200018137 秒，CPU 为 0.7221695429999999 秒，峰值 RSS 为 43,256 KiB。记录有 512 MiB 地址空间限额、CPU 90/95 秒、一个 affinity CPU 和 nice 10。没有 cgroup OOM 观察，不能由此报 OOM 为零或把失败归因为 OOM。

执行后 `POST_FAILURE_INPUT_READBACK.json` 为 14,635 字节，SHA-256 `457b529e62dc56a0beb742bf3e548fad88eae9cf2a6e1929ebfc8293d7849026`；其 82 项对应原冻结声明且均匹配。原源、Core、object、ELF、solver 和旧 9,380 次 ABI 资格没有被覆盖或重跑。

## 资格边界

本轮只能报告“包资源导入失败，尚无查询”。此前独立乘法语义窄审仍是源码分析，不能升格成全输入证明。修补 loader 必须保留本次失败，以新目录、新 source/protocol 身份和独立实际结果记录；不得把下一次运行说成整个任务第一次尝试。

本独立审查新增 solver import/查询、编译、链接、机器模型运行、HIA ABI 及模型调用均为 **0**；没有修改原源、协议或实际结果。
