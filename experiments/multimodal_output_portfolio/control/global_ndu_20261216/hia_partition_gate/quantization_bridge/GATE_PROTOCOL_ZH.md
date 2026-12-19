# 外向量化 bridge 的一次有限工程 gate

## 前瞻冻结

这次执行只验证现有六 u64 HIA 接口的 Python 转换桥与有限 oracle。
不加载模型，不调用 HIA，不生成自然任务样本，不估计任何外部 partition bound。
源码、证明、独立静审和本协议先固定到 Git，再执行一次。

`partition_quantization.py` 的 SHA256 为
`83b762fca413a05e38c3189534c029f53acc2659f3e2ee2305e6c8b5226e907f`。
`verify_partition_quantization.py` 的 SHA256 为
`a2fe56ce439a13dfc142c2cf89c04c548044fbfa91cfb525c7f05a28a66ce1f1`。
运行器在子进程前后读取两者身份，子进程也核对转换桥身份。
运行器自己的 SHA256 记入原始回执；本协议绑定随同提交的运行器 Git blob。

## 固定用例

- 3,168 个小有理数输入：README 给定的 U/L/Delta 网格，参照是枚举0至24的整数格点；不用 quotient、floor 或 ceil 公式。
- 10 个表示边界：u64端点、下界稍超 M 仍可表示、最小 subnormal 除大单位、负零下界、2^53/2^63浮点表示、2^64以下最后一个binary64、公共分数单位及4096bit输入两端。
- 3 个锐间隔实例 n=3/17/1009；理论常数的锐性来自一般n证明，有限实例只检验对应输入。
- 25 个拒绝例：类型、符号、非有限值、表示位数、u64溢出、显式valid、预算和伪造数据类。
- 9 个六参数ABI记录：3组预算各含valid=false、valid=true与budget-only，完整u64用十进制字符串记录。

每个有限例保留原输入标识、输出或异常；失败不替换成成功样本。
整个枚举不会证明外部 U/L 的真实性或所有实数输入的正确性；一般方向、分辨率及可表示域由 README 中的推导承担。

## 实际资源与隔离

标准库 Python 子进程，`-I -B`，显式要求 optimize=0。
固定1CPU affinity、256MiB地址空间、CPU软/硬5/6秒、wall10秒、nice增加15。
独立进程组在超时或残留时终止，只对本运行器创建的组操作。
输出目录 `actual_v1` create-only；存在即拒绝，不能覆盖原失败后使用相同目录重跑。

保留完整 stdout/stderr、SHA256、源前后身份、实际退出码、超时状态、墙钟、子进程CPU/RSS及进程组终态。
运行器的进程组终态是工程资源证据，不改变模型或工具权限。
本地标准库 gate 不安装依赖、不申请云训练资源。
