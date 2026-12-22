# SSE-only 精确实现说明：执行前冻结

状态：科学 core、launcher 与只读合同辅助模块已经写入并通过 AST 解析；没有调用它们生成矩阵、求解、评价新的 SSE 或运行模型。原理论与协议、四套 FEATURES、原行与旧上下界均保持原字节。

## 实际模块

- gain_floor_sse_v1.py：受限NPZ/NPY解码；原行逐字对账；整数Gram；四面Fraction LDLᵀ；精确KKT/dual；一次构造实际f64候选并逐原行精确评价。
- frozen_contract_v1.py：完整源清单与输入身份、实际Python/关键stdlib模块身份、当前环境和输出清单检查，不计算科学结果。
- run_once_v1.py：必须显式 --execute-frozen-once 与完整FREEZE SHA；execution-v1存在即拒绝。先核runtime/源码/空间，再单次启动独立子进程并在其终态后写真实控制记录；没有retry循环。

标准库原生整数/Fraction与原dyadic输入足以执行既定算法，不导入NumPy、BLAS或旧P15模型/训练模块。RUNTIME_PINNED.json 固定实际ROG CPython3.14.4、可执行文件和fractions/zipfile/struct/ast/json/resource等相关模块；内建math/_struct/zlib以实际origin记录。它不是宣称封存整个操作系统/全部间接stdlib。源码和runtime在运行前后再次核对。

## 固定算法与失败语义

每Cell的三种整数矩乘积项固定合计768000，四Cell3072000。每个face的自由维数23/22/22/21，原floor精确缩放后固定active项。没有从原ridge矩阵减正则的舍入路径，也不把ridge可逆性移植到无ridge情形。

全部面保存factor、reduced RHS、完整系数、rho及精确目标。精确零pivot单独记录该面秩缺陷未决定；精确负pivot标记不变量错误，最终进程失败。都不加jitter、改floor或换算法。若成功面给出完整精确KKT，该候选可证明最优；若所有四面都满秩成功，代码要求至少一个精确KKT面并核所有KKT值相同。

实际f64候选每个坐标只构造一次用于候选数组。JSON中的有理数小数显示另作转换并单列 serialization 计数，不能把368次候选构造称为所有显示转换的总数。非有限系数/Overflow原样记录转换失败，不裁剪。prediction/residual数组只是精确值的f64显示；如显示溢出，其非有限显示计数与原始字节保留，不能当作native有限输出资格。原实际候选的精确SSE仍由原输入与f64系数的dyadic值逐行计算。

Fraction源码内部gcd、临时大整数机器指令数量未推断；实际CPU和输出成本包含它们。保存各阶段观测到的已约分中间分子/分母或已存矩的最大位长，不将其称为内部未约分临时对象的峰值。

## 控制与输出

child硬限制：CPU180秒、AS512MiB、单文件16MiB；核心实际检查这些值。launcher在240秒触发终止、最多5秒清理，外层需265秒。总输出16MiB由每次写入前检查；科学写入预留64KiB用于最后控制文件。所有原文件create-only，科学函数无自动恢复或重试。

正常完整输出最多133个regular files：每face 7个、每Cell另2个、其余13个控制/流文件。两个展示张量合81920个double、655360B；实际系数另2944B。严格因子下三角3700、D352、RHS352个有理数按面保留。完整计数检查只在16面全部完成时触发；失败时以实际计数、已写文件和phase为准，不伪填未完成数组。

完整科学目录边界由 FINAL_OUTPUT_MANIFEST.json 给出，它在子进程退出且stdout/stderr关闭后创建。CORE_OUTPUT_MANIFEST是在core尾部创建，明确其stdout/stderr当时仍可增长；不能拿它充当关闭后的流身份。所有partial也进入launcher最终清单，若控制文件因预算/磁盘问题缺失则明确失败。

## 资源范围

实际ROG元数据/限制探测job 1a29db9b853-d253-a3af exit0，未读科学输入；当次MemAvailable约47GiB、磁盘约288GB，限制设置被实际接受。执行前仍会重新核空间/runtime并记录当时负载，不把历史资源快照当未来可用性保证。科学事件使用独立新目录，计划H单元1CPU/512MiB；不碰C75或任何退休target/其他任务目录。

先前Colab容量实例因私有输入task-key合同不适用已正常释放；没有将私有输入嵌入公共code或修改profile复用。该历史负观察不等于所有Colab不可用。本次ROG小型标准库诊断的资源路径已获root认可，但科学执行仍待固定源码独立审阅后唯一授权事件。

原λ=1 ridge结果、S/C唯一事件、原run-1失落记录/run-2恢复身份都不被覆盖。本目标是新的SSE-only保存数据拟合，不是原J的再优化胜利或独立验证。
