# 冷进程夹具执行器验证

本阶段只新增执行器、原件连接和成本记录。三个真实工作者、二十次工具调用的固定工程夹具尚未运行；源提交发布并回读后才执行一次。完整科学 cohort 始终未开始。

首轮四项 admission 断言均通过，但生成测试回执时运行时指纹失败：本环境的 `_sqlite3` 是 CPython 的 built-in 模块，没有独立扩展文件或映射的 SQLite 动态库。首轮失败记录保存在 `BOUNDARY-UNIT-FAILURE-v1.json`，当时六个源文件的完整字节保存在 `BOUNDARY-SOURCE-pre-runtime-fix.zip`。一次后续只读检查误读 `__file__` 的 AttributeError 也已记录，均没有工具 API 调用或工作者启动。

修正后的指纹显式区分 built-in 和 extension，绑定实际解释器字节、实际 SQLite 扩展字节（如有）、映射的 SQLite/Python 动态库字节（如有）、版本与编译选项。当前实际环境为 CPython 3.12.16、SQLite 3.53.1、built-in 绑定，动态 SQLite/Python 库集合为空；不会为不存在的动态库虚构 SHA。指纹只声明这些已绑定成分，不宣称原生执行托管或完整运行时形式化证明。

新 epoch 的四项 admission 检查和指纹读取均通过，完整原回执在 `BOUNDARY-UNIT-v2.json`。检查覆盖原始 stdin 字节变化、源码 epoch 变化、已声明但未返回的 UNKNOWN 曝光，以及来自不同实际进程的回执拒绝。API 调用和进程启动均为零。此前后端七项单元检查累计二十二次实际 API 尝试，保留在独立的 `UNIT-RECEIPT-v1/v2.json`，没有重执行。

成本区分父进程 CPU、实际等待的子进程 CPU、每次 handler CPU 和端到端墙钟。handler 小计已经包含在子进程成本中；缺失响应保留计划分母与 UNKNOWN，不因为最终目标未通过就把已知调用次数抹掉。公开策略输出只使用 `policy_view`，完整世界 SHA 和私有回执只进入 owner 原件。
