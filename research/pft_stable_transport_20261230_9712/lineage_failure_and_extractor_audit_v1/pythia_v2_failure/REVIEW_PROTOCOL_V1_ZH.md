# Pythia V2 失败结果：独立只读元数据审阅

本项只读已完成并收取的 V2 原件。生产科学状态继续为 `execution_failed`，不因本审阅通过改写。实际无数组，因此不创建或执行 F32 数组审计。

输入是原实际 56 成员 ZIP、原资格 76 成员 ZIP，以及 runtime 另行正常读取的外层 stdout/stderr。两个 ZIP 的完整 SHA、字节数和外日志身份均在源码 `PINS` 固定。恢复只从原 Library 版本取回字节；不重新执行实际、资格、下载或收取操作。原实际包包括一个非冻结 `__pycache__` 文件，仅按字节保存，不导入或执行。

检查范围：实际包全部 55 个 manifest 成员；25 项运行时 source before/after；源码 ZIP 与源码原件；12 个结果产物和结果 ZIP；科学失败的 exact code、完整异常摘要和 traceback 摘要；模型加载/forward/构造计数；协议新旧字段及 AST 中原 exact-additions 条件；下载与科学子进程的终态、成本范围；正常 execute/collect 的同一身份、停止与 release；原 stdout 中的正常 JSON 与规范记录一致；两份独立读取外日志与产物字节相同；原 8 组/71 断言资格结果、33 项资格来源与失败覆盖范围。不会运行被审源、模型、solver、ML 包或旧测试。

本项是一次新的 stdlib 文件审阅，不是新科学实验。逐项检查遇错误立即停止并保留已完成条目、异常和计量；不自动重跑。程序仅输出到新的 `actual_review_v1` 目录，原输入前后 SHA 均需一致。CPU/墙钟在本程序进入审阅至写出结果前测量，范围不包含此前人工读源、Library 传输、文件写出、控制器与云端费用；缺失费用保留未知。

公开材料只含失败投影、结果计数、源/输入 SHA、独立审阅源、协议、结果和中文报告。完整 provider 回执、私有路径、原 traceback、原资格 fixtures 与实际原包仅进入私有归档。原 V1 的 `RuntimeError` 细节丢失、原 UNKNOWN fetch、V2 丢失一份 running 状态原响应均继续保留，不推断为零或已闭合。
