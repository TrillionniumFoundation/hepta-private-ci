# 原 E6 四输出头 U4 捕获：完整父字重放通过

## 结论及成立范围

在固定的 128 个已保存 TRAIN 世界中，原 E6 正占用支持包含 1,386 个物理状态。本次对每个状态执行一次原完整 `4×48` 矩阵向量乘法，保存偏置相加前的四个 F64 字 `u`，再执行一次独立的四元素偏置相加。全部 1,386 行的最终 **32 字节** 与既有 `parent4` 完全相同，包含第四个 belief logit 和有符号零的位表示。没有通过 `parent − b` 反推中间值，也没有把矩阵拆成三个 Q 行来调用。

这是一个在记录环境及固定支持上的真实头部捕获结果。它为后续三个 Q 偏置的机器语义检查提供了新的、明确绑定的中间值，但尚未证明新偏置候选、完整 Actor 或任意 BLAS 实现的等价性。本次 `decision=null`、`production_eligible=false`，未产生或采纳参数候选。数据资格的原始结果为 [RESULT.json](prepared_v2/data_q1/RESULT.json)，公开摘要为 [PUBLIC_RESULT.json](PUBLIC_RESULT.json)。

## 实际执行及前置资格

微型资格与真实数据捕获是两个分别批准、分别启动的原作业，均取得可信 `succeeded`、退出码 0、完整持久输出的终态。没有失败后换键重跑，也没有补跑以改变统计口径。

| 项目 | 微型资格 | 原保存 TRAIN 捕获 |
|---|---:|---:|
| 测试方法 | 13 | 不适用 |
| 被计数的资格 API 请求 | 39：7 返回、32 预期拒绝 | 不适用 |
| 行捕获请求 | 17 | 1,386 |
| 实际完整 `4×48` GEMV 返回 | 7 | 1,386 |
| 实际四元素 add 返回 | 6 | 1,386 |
| 完整父四字核验成功 | 3 个手算输入 | 1,386 个保存状态 |
| 原构造器调用 | 1 次合成构造 | 1 次实际 checkpoint 构造 |
| 新完整 Actor / W1 / tanh / hidden 计算 | 0 | 0 |
| 新 PMF / 前向流 / 拟合 / TEST 读取 | 0 | 0 |
| Core / HIA native / 阈值查询 | 0 | 0 |

因此，两项资格累计实际执行 1,393 次头部 GEMV 与 1,392 次四元素 add；其中 1,386 对属于真实保存 TRAIN 支持，其余属于预声明手算与拒绝案例。微型资格中的溢出案例保留已发生的算术返回观测，未将它们算作成功的父字匹配。13 类案例覆盖第四字、signed zero、次正规数、不可逆相加、输入类型与布局、乘法与加法溢出、先记 intent、固定源身份、只读浮点控制及费用别名。原记录见 [tiny RESULT](prepared_v2/tiny_q1/RESULT.json) 和 [测试源码](prepared_v2/test_capture.py)。

## 全部七个 tick 的支持

| 原 tick | 实际捕获物理行 | 正占用增广行 |
|---|---:|---:|
| 0 | 128 | 128 |
| 1 | 124 | 124 |
| 2 | 122 | 122 |
| 3 | 130 | 130 |
| 4 | 184 | 184 |
| 5 | 298 | 298 |
| 6 | 400 | 400 |
| 合计 | 1,386 | 1,386 |

本表保留完整预声明支持，没有按收益、动作类型或捕获结果筛选行。NPY 头中全部原物理行合计 57,635，实际只对上述 1,386 行进行头部运算。每行仍使用原物理状态对应的缓存 hidden 和 parent；增广 exact fee 仅作为来源与占用标签保留，没有替代原 Actor 的 `charges` 或其他输入。来源行清单与二进制偏移由私有 `CACHE_MANIFEST.private.json`、128 个 `rows/*.jsonl.gz` 绑定。

## 原始算序、数据与环境门

入口从固定 `joint_deploy.py` 的同一已校验源字节提取原构造器和原 `out` 表达式，要求结构为完整矩阵乘法后独立相加。窄模块不加载 `represent` 或 `predict`。它读取原 hidden49 前 48 个 F64 字并要求最后一个 bias 特征是精确 `1.0`；原 `w2` 的形状固定为 `4×48`、`b2` 为 4，全部实际数组需通过 dtype、有限性、连续布局和步长检查。每行记录 GEMV intent/return 与 add intent/return，并在返回后复核输入和参数未改变。源实现见 [capture_head.py](prepared_v2/capture_head.py)。

原输出坐标固定如下，后续不能交换坐标：

| 原 `out` 坐标 | 含义 |
|---|---|
| 0 | WAIT 的 Q 值 |
| 1 | READ 的 Q 值 |
| 2 | REPAIR 的 Q 值 |
| 3 | belief logit |

当前捕获使用固定 Python 3.11.15、NumPy 2.3.5、threadpoolctl 3.6.0、OpenBLAS 0.3.30、SkylakeX/pthreads 单线程。入口对实际解释器、扩展模块和实际加载的 BLAS 文件核验原摘要。只读浮点观测要求 nearest-ties-to-even、FTZ/DAZ 关闭、异常屏蔽，记录 x87 control word 895、MXCSR control bits 8064。开始和结束的控制值相符；状态标志单独记录，未把可能变化的状态位误当控制位。每个作业各有 2 次 `fegetmode` 和 2 次 `fegetround`，这些 libc/元数据操作不属于 HIA 执行。threadpoolctl 内部外部函数调用没有逐个计数，不能把四次显式观测称为全部 FFI 调用。见 [浮点环境门](prepared_v2/fp_environment.py) 和 [冻结协议](prepared_v2/PROTOCOL.json)。

真实数据作业核验 128 个 NPZ 完整容器的前后身份，并仅在前读解码 hidden49、parent4 两个成员，共 256 个 NPY 成员。128 个原支持表及 checkpoint 同样前后核验。因此，每一侧有 257 个输入文件校验，读取字节均为 53,320,329；NPZ 前后合计 256 次完整读取。69 个冻结源、环境与浮点控制的 after 门全部通过。该有限支持的全字结果并不能证明 BLAS 内部指令序列，也不能追认未保存的历史浮点环境。

## 输出身份与下一阶段可用内容

| 文件 | 字节数 | SHA-256 |
|---|---:|---|
| `U4.f64le` | 44,352 | `a76b8b861bebdbce9101b965dfa5e70a6194c34ff3d32d5d47ca87bcf177fbfd` |
| `PARENT4.f64le` | 44,352 | `10a2a2db6eba818346dc9531e04c3c9f35141e0dd6354ffaaf279e30b6e9fced` |
| `CACHE_MANIFEST.private.json` | 16,837 | `fa4c81f2bef543ff74be037e99dd986f8cf5b1d8b77fc4cbebff327dfe3e76b7` |
| 真实数据 `RESULT.json` | 4,581 | `2ab90e159b6262f43519ef60310ff3319c8fc92a46dbf3198c4f7d9d83cb2789` |
| 微型 `RESULT.json` | 3,147 | `e2e93313a447dabbedf1c9d17cb2d2778cafa6c9d77c66371963aa3d607868ad` |

每行带 world、physical id、tick、合法动作、原动作、fee 别名及原占用、global row number、两个 32 字节偏移、hidden 原字摘要与 NPZ/支持表来源身份。完整私有索引另外列出原 terminal/shared-hidden scalar bank 的 128 个文件身份；连接键为 world 与 physical id，仍须核对完整 parent32B、hidden 原字、合法动作和原动作。原 scalar bank 的 `belief_f64le_hex` 是 sigmoid 概率，与这里 `out[3]` 的 logit 不同。

本次输出对原 `b2` 完整 32 字节记录了摘要 `6a8edcfb42dc20ee12c37ab7c4841a4f65eef3d7e36703eb854e7ccae3f5c999`，没有另写一个偏置 raw 文件。后续需要从已固定 checkpoint 或既有参数原件取出实际四字并核对该摘要，不能使用 `parent−u` 还原。新捕获的 `u` 可以用于新合同；即使 `RN(u+b_old)` 完全匹配 parent，也不能据此推出它等于未保存的历史中间值。

## 资源与准备版本

真实数据阶段记录 CPU 1.259705483 秒、finalization 前壁钟 9.07622033287771 秒、峰值 RSS 119,708 KiB；微型阶段分别为 0.20991553 秒、0.35888670291751623 秒、65,128 KiB。两者均实际读回单 CPU quota、512 MiB cgroup 和 address-space 上限、nice 19。微型 CPU 软/硬限为 10/12 秒、外层 20 秒；数据为 30/35 秒、外层 50 秒。内层 alarm 在 finally 收尾时取消，收尾仍受原外层超时约束；上述阶段壁钟不能冒称含全部收尾的总作业耗时，也不是整个主机资源上界。本次没有训练速度比较。

首版准备使用 Python 3.12 的 AST 序列化，与目标 3.11 的 AST 身份不符，未执行 tiny 或 data。原首版源码与身份阻断完整保留。独立第二版仅在目标固定 3.11 上生成两个 AST 身份字段，并更新入口键及来源绑定；8 个计算/门控模块保持原字。未放宽 source、环境、精度或父字门。第二版的源码差分与两轮真实结果均保留，不能把首版准备称为已通过资格。

## 私有归档与仍未完成的边界

`E6_U4_TINY_DATA_SOURCE_Q1.private.zip` 为 1,610,749 字节，SHA-256 为 `20ce4dce5737e4a4640aef939db62e2eba450fd674f097cdba33683369f475ed`。归档含 296 个成员，其中 295 个载荷共 4,760,812 字节，保留 tiny、data、原日志与可信终态、源冻结、两版准备、来源索引和静态审阅。封存仅做已存字节及摘要核验，新增科学调用为 0。原数组、参数字、特征、逐行结果及账户路径均留在私有归档，不包含于本公开说明。

这次已关闭“当前固定支持没有可绑定的四输出 pre-bias 中间值”这一观测缺口。后续三偏置家族仍需单独建立候选参数原字、实际运算与阈值合同、完整前缀与全局目标门；实际新候选必须按批准的合同核验。本次没有查询阈值、选择半径或端点、计算新 PMF、训练或修改 checkpoint，也没有证明模型能力或端到端收益改善。
