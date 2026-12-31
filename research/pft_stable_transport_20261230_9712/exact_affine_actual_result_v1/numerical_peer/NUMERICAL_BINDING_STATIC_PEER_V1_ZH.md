# 固定 128×44、3 行仿射 lift：数值与来源接线独立静态审阅

## 结论与范围

数学、列顺序、实际存储坐标、六 RHS 与未改核心接线未发现阻断。V1 的 read-returned 计量位置发现一个最小缺口；根已制作 V1R1，本审阅核对其两行缩进差异并得到完全相同的最终 driver SHA，**该项已闭合**。本结论仅覆盖这里逐项列出的数学/接线和 driver 差异；operator/builder 全文生命周期由另一独立审阅者负责。

初始 tree 7156c93ebfc9dac785b9a3b4a89fcb99c6cd20f8 与文档补齐 tree b1e901b152fdc3939479bfaca895757fb255781b 中，原 10 件 blob 逐项相同。全文阅读 inputs、driver、spec、三个原 core、执行协议、操作预算、README、来源 manifest；另只读 operator 的 child argv 与 summary 消费接口。

本轮只做 Git 原文读取、JSON 元数据解析、身份核验与静态推导；0 import、AST/compile、builder、资格、Fraction 数值运行、capsule base64 解码、数组解码、模型、solver、云或 commit/ref。源码与输入的字节读取不算零计算，也不等于执行其内容。

## 1. 实际来源与列顺序

固定输入原件 86463 B，SHA256 1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316，blob 2452d4ad33131196a4ec07ad93d9fdbd38faf1fa。本审阅取得原件、核完整身份，仅解析元数据；未解码其中 base64。父 checkpoint/head、审计 stdout/code、RESULTS/归档、6 段范围、payload/NPY/row 摘要、44 列及 36 个目标 hex 均绑定。逐项元数据检查确认全部 44 个 role/index/call/hidden-SHA 对应与全部 36 个目标字符串一致。

实际协议只解一次 42008 B capsule base64，核完整 SHA 并回编码检查规范性。前五段及共 51 行各核摘要；第六段 parent_new32_hidden 随完整字节被读取/哈希，但不作数值解释，不进入 K/B/Y，保持“已暴露开发数据”身份。

\[
K=[H_{\rm protect};H_{\rm teacher}]^\top\in\mathbb Q^{128\times44},
\quad P,Y\in\mathbb Q^{3\times128},\quad
B=PK+[0_{3\times32},D^\top].
\]
前 32 列是 KL_PROTECT 的 call 77–108；后 12 列是 KL_TEACHER 的 call 65–76。P/Y 是 original_rows/rows 的绝对存储值，D 是固定 12×3 wanted_delta_f64 的精确 dyadic。

这并不使先前 log/exp 的实数值变成精确，也不保证本次 B 与 native kernel 输出相同。这里只继承已固定审计/归档的来源链，不重读 checkpoint、旧 NPZ 或旧 parent 数组。

## 2. 解码、构造与核心数学

F32 使用 I·2⁻¹⁴⁹ 解码：subnormal 的 I=mantissa，normal 为 (2²³+mantissa)·2^(exponent−1)，再取符号；exponent=255 拒绝。±0 数值均为零，原字节身份保留。F64 hex 的 13 位小数与 exponent−52 公式给出精确 dyadic；没有 Python float 或先浮点乘法再提升。

K 转置及 D 转置索引正确。B 用 Fraction 逐项 P·K，只对后 12 列加相应目标增量。adapter/core 的 canonical digest 使用同一 K/P/B/Y 顺序、hex 分数与 dual:none 终段。

唯一 audit_affine_lift 调用传 dual=None、rows 原 1536 B。stored_f32 不是 Y−P，更不是新 cast。core 再按原 API 解码 384 个字，独立计数。三个核心 SHA 与已合格版本相同：
- contract：dd5a40cff35c586a1c3b6a4f882fa310b3196c41cbf8fa6af4ac9d35fa65b060；
- linear：6d66bd12659b6181f531ea0286e2b66e59f7cfffc2d083dd3796ad3d3a4dc1c2；
- lift：9fc99cd72ce7923e35a8c8da1a020bfd196b9728f930888b726688a037366c20。

核心确切求解 G=KᵀK、q=B−PK、r=B−YK；将 q/r 的 3+3 个 RHS 放在同一增广系统。零主元按精确相等判定，rank0/冗余列不要求求普通逆；不可达时核原 G 的左零向量及非零 RHS 配对，不仅检查已处理前几行。返回前再验全部六个原 Gram 方程，以及 optimum·K=B、repaired·K=B。

optimum=P+ΛKᵀ（Λ 为三行最优系数），repaired=Y+最小可行修正，二者概念没有混淆。精确验证
\[
J(\mathrm{repaired})-J(\mathrm{optimum})
=\tfrac12\|\mathrm{repaired}-\mathrm{optimum}\|_F^2.
\]
四块 [0,32)、[32,64)、[64,96)、[96,128) 不重不漏地覆盖物理特征坐标；每块保留完整 44×44 Gram 的约束交叉项，并使用共同 dual。平方 gap 账本不是把不同约束列的独立解相加。

原 Y 的全部 132 个存储残差均检查；只要一项不为零，stored optimum gap 保持 None。不能因 Y 的能量较小就称它优于精确可行 optimum，也不能把 repaired 与原 Y 当成同一候选。未改 core 的 provenance/native/cast false 范围在外壳中保留。

## 3. 静态工作与实际预算的区别

独立按循环结构核对下列计数，未运行求解：

| 阶段 | Work 成功路径保守上界 |
|---|---:|
| input（含 core 384 字转换） | 6916 |
| gram_and_rhs | 325248 |
| combined_exact_solve | 389356 |
| lift_and_full_constraints | 136464 |
| exact_objective_and_dual | 17450 |
| provided_stored_bits | 35214 |
| 合计 | 910648 |

其中增广宽度 2×44+6=94；pivot 搜索用 44² 保守计数，归一化/消元保留每个实际列，不省略 identity 变换。成功路径原方程检查为 6×44×89=23496。不可达分支的左零见证校验上界 4005，早停全程上界 702029。上述分支极值不必同时发生，故是上界而非实测值。

adapter 另有 6400 个 F32、3 个 I64、36 个 dyadic 解释；B 准备为 mul16896、add16932，共33828，未混入 core Work。问题摘要在 adapter/core 各算一次，完整 capsule、各段/行的 SHA 工作另计。第六段数值字数零不表示其字节没有被读。

有限 F32 单位整数 |I|<2²⁷⁷，128 项乘积和在共同分母 2²⁹⁸ 下分子 <2⁵⁶¹；加固定 |D|<16 后 <2⁵⁶²，输入和 B 准备适配 2048-bit 门。此论证不保证整个消元的返回分数均小于32768位，仍逐次检查。6532 个 canonical 输入标量的 hash 上界小于8 MiB。

910648<1500000 只说明显式 Work 结构预算足够；不保证 450/460 s CPU、512 MiB AS、480 s wall 或13 MiB witness 足够。Fraction 内部 bigint/GCD、容器、hash、I/O 和序列化不等于一次 Work，也没有被当成免费。所有 bit/time/memory/output 失败必须保留，不能扩 cap 或自动重试。

## 4. 单次调用、失败与 V1R1

driver 在核心调用前单独保存 CALL_INTENT；其名称已说明它不能证明核心实际进入。随后 attempted=1，唯一调用返回才置 returned=1，再检查 core completed 和原约束已核。失败不重试；可核不可达保留负数学状态，不混入可行成功。

源/输入前后10项身份全部相同才可能成功。witness/trace/summary 的异常使结果失败；完整核心返回而 witness 超限不能当作完整交付。stdout fallback 失败也退出非零，因此磁盘 summary 与最终终态必须组合看。已读 operator 接口的 argv 正确传入 source/freeze/SHA/out，消费 summary 同时要求 child exit0、completed、source/input unchanged 和1次返回。完整 lifecycle/费用审阅另由 greedy_and_frontier 提供。

V1 driver 的 read_bound 在 with 退出后才加 bytes_read/reads_returned；read 已返回而退出异常会漏记。最小修补仅前移这两行至 with 内 read 后，validated 保留关闭和身份检查后。

本审阅用已逐字取得的 V1，加根指定的精确缩进变化，得到：
- V1：19193 B，e5e32a300e5d0025b9178f5634770a339ad958731d163b93f365e69440a27a52；
- V1R1：19201 B，e9f0025a814ac0ce06b3226e133621a95ec367158099f3719f6fd8718a442ee7。

所得完整 SHA 与根报告的落盘 R1 一致，语义变化仅是读返回计量前移。这里只主张“原件＋精确 delta 的身份一致”；H 文件读取对共享路径返回 not found，没有冒称另行取得该本地文件。operator/builder 的同型 R1 改动交由其全文审阅者核对。

## 5. 准入范围

在最终源 freeze 固定上述 R1 driver、未改 inputs/spec/core/数学/caps，且根/另一审阅者完成 operator/builder 对应差异审核的条件下，本数值与来源接线审阅无未闭合阻断。它不授权自行派发，不建立 native 可行性、KL 全局最优、总体保持、历史权重识别或分布式加速结论。

本次仅固定 D、固定44列、欧氏 μ=1 的精确实数最小范数与修复研究。原新32的严格保护失败不因它被重新求解而消失，且这些点仍不是新留出。没有重做旧资格、旧审计或任何实际科学调用；执行和完整费用仍须由唯一拥有者后续记录。
