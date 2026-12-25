# 两宿主 HIA 保存证据的独立整数复核

## 结论

**通过。** 本复核从冻结的完整 512 列 fixture 与两侧实际输入包出发，用 Python 标准库的无限精度整数逐项重算 **153600 个乘积、600 个原始 partial 和 300 个最终值**。全部结果与三个原任务的 **900 条原生观察**、完整 stdout 及收据一致：260 个 action 输出、40 个辅助零输出全部相符。

复核没有导入实验的 bindings、worker、aggregate 或 native_bridge，没有加载 ELF，没有新建远端任务，也没有运行模型或重新执行 13 项逻辑负例。验证器在结束时再次核对所读原件没有变化。

固定源码锚是 [cf5a5818 的 freeze.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cf5a581817104b1ed2c8d86b0f8f9816d7a196a4/qualification/pft-single-input-20261213/hia_q24_native_two_host/frozen_v2/freeze.json)：SHA256 为 a3cd756418fdf2485d2cddfb8dfe976ec2c281ecc4d67e1a9fc310013b3d2072，Git blob 为 ec742263c8b90f468d184a8a47cdc46c17f36fed。该锚已从固定 Git 提交独立读取。

## 核对内容

| 范围 | 结果 |
|---|---|
| 科学冻结 | 36 件文件的字节数、SHA256 与 Git blob；4 个源码/分阶段 tar 共 64 个成员逐字节相等 |
| 原始证据 | 两宿主 40 件原件、2 份 manifest、2 个归档；所有声明哈希相符 |
| 数值 | 600×256 个整数乘积与每个前缀；600 个 partial；300 个单次最终截断 |
| 输入及 ABI | 从完整 fixture 重建两侧切片、CellHead/request/encoder/input/feature/bias/column digest；600 条输入前后哈希、状态字与输出 40 字节完整核对 |
| 执行链 | 三个不同原科学 job、三个 child PID、退出状态、collector journal、完整流和收据相互一致；同时核对 8 个外层部署/科学/收集 job |
| 真实传输 | ai395 的 288539 字节右片收据，经 6 个同版本块读出；ROG incoming 文件逐字节相同；上传 SHA 与聚合 CLI 实际消费 SHA 一致 |
| 历史 | 13 条拒绝记录原样保留；4 次 EDQUOT、准备阶段 PyInit_native 导入失败，以及 3 次只读连接观察失败均保留 |

总计读取并在结束时重新核对 **134 个文件**。详细结果和每个重建数值在 [verification.json](run_v2/verification.json) 与 [arithmetic_rows.json](run_v2/arithmetic_rows.json)。

## 算术口径

令 Q=2^24。每片保留未截断整数：

\[
L=\sum_{j=0}^{255}x_jw_j,\qquad R=\sum_{j=256}^{511}x_jw_j.
\]

最终值重新计算为

\[
s=\operatorname{trunc}_0\!\left(\frac{L+R+bQ}{Q}\right).
\]

验证器对绝对值使用非负整数整除，再恢复符号，避免 Python 对负数的 // 向下取整。没有浮点计算、逐片截断或重复 bias。实际最大单项乘积绝对值为 22170538605566，最大 partial 前缀绝对值为 145588463085120；这批输入满足声明的每项和每前缀范围。wide numerator 最大绝对值为 271797270175250。

三个完整流分别对应原 job 1a27415f3e8-10ced-18289、1a274160bc0-10ced-1828c、1a2741b00ae-10ced-18320。右片原文件 SHA256 为 d2bebe88f11f4cc09fb68beffe9fc99e67c194a2c865b7cc3e43feb9a949e0bc。两宿主绑定的 machine-id 和 hostname 哈希均不同。

## 复核开发记录

第一次只读复核在已完成数值重建后，对归档首块强制读取 expected_version 字段，触发 KeyError。归档首块的合法用途正是发现版本，后续块再绑定该版本。修正只读解析后，第二次复核通过；第一版验证器及失败结果保存在 history 和 run_v1，未覆盖。右片的全部 6 个收据块本来就显式绑定同一版本，不受此解析修正影响。两次复核新增的原生、模型、分布式或逻辑负例执行次数均为 0。

## 可支持的结论及限制

这批保存证据支持：在固定的 20-case、512 列、同一操作者管理的两个宿主上，原生 partial 与实际传输后的原生合并符合精确整数目标。它是有限资格证据，不是整个机器码输入域的证明，也不是独立运营者、Byzantine 执行证明或硬件远程证明。哈希提供内容绑定，不能单独证明诚实计算。

13 项逻辑负例只是保存记录的复核；hidden_raw_bias 的原拒绝依赖已知 fixture oracle。活内存来源、调用期间无并发写及独占输出仍是 host bridge 的前提。公开 RPC 投影未包含私有连接原始全文，因而不声称重建其完整私有 trace；已成功读写的逻辑 payload 和右片实际文件字节则已经核对。

900 条记录的 ctypes 耗时合计 5329122 ns，包含 FFI，不能据此宣称训练提速或推断通信带宽。本复核没有形成新的模型推理、训练或全权重求解结果。
