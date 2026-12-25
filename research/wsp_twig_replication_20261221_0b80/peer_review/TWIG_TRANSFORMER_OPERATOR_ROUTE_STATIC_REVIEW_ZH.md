# Twig operator 路线修订独立静审

仅阅读三个差异、实际源码与协议，做 AST 解析和原字比较；没有导入 Twig/NumPy，没有编译、规划、apply、模型或优化器执行。未发现执行前阻断。

实际 wrapper 全文等于已审 Colab v2 的三个明确替换：运行键改为独立 operator 身份、Python 必须恰为 3.14.4、NumPy 必须恰为 2.3.5。实际 bootstrap 全文仅改私有隔离根和运行键。这证明科学调用、观察器、51 个原 golden hash、signed-zero 稀疏往返及输出限额没有其他修改。原输入 manifest 逐字相等。

Colab 原请求明确 REJECTED/not_dispatched，runtime/kernel 提交计数均为 0；此次是预先声明环境的独立路线资格，不抹掉旧失败，不把来源要求 Python>=3.11 扩成任意环境均已验证。作者 NumPy 1.26.4 身份仍与本次 2.3.5 区分。最终所有原 hash 门仍必须实际通过。

原同 PID 175/180 CPU、210 秒内部 wall、1 GiB AS、1 核 affinity、线程变量和 nice 下限保留；外层 H 明确 CPUQuota=100%、MemoryMax=1 GiB、240 秒。MemoryMax/CPUQuota 的实际生效依赖正式 H 启动回执。1.5 MiB logical 预写累计、3 MiB 包含 ZIP 的物理上限、archive 与父目录 fsync、post-fsync stdout 及 durable exit/fetch/SHA 终末验收仍保留。

第一段审阅元数据脚本误用不存在的 inputs/INPUT_MANIFEST.json，已按真实 builder 的同目录 INPUT_MANIFEST.json 纠正并留记。这没有调用目标源码或任何科学路径。精确最终 pins 见同目录 TWIG_TRANSFORMER_OPERATOR_ROUTE_STATIC_REVIEW.json。
