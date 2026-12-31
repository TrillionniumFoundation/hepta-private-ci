# 固定金融 FIELD：唯一射击与 reset 资格协议

本协议扩展 d231d62 的消费者源码冻结，原七文件不修改。此协议及 qualify.py 冻结时尚无新金融射击/reset科学运行。请求固定为 `hcsn-financial-shooting-reset-20261230-v1`，只有一个受控科学面板；不搜索、重启或重跑旧金融/三常场资格。

## 输入及唯一主调用图

沿原 THEOREM 和 PROTOCOL 的精确输入、D/q/epsilon/L/x0/a/h 与门。输入是已发表 FIELD 原件和原金融 RESULTS；科学源码均为明文。资格进程：

1. 记录字节身份，完成一次合法 FixedField 构造；保存 LIFTED_FIELD、完整157片的精确21项系数与误差。
2. 一次 core.solve(field.pieces, field.field_error, budget)。
3. 在同一解上依次 query(Fraction(1,2))、query(Fraction(17,20))；完整原返回立即写盘。
4. 这两条原返回直接进入一次**有效主 reset_enclosure**。独立指数实际尝试/完成必须恰为1；其输入和返回先后写日志。
5. 保存有限域、半轴的真包含、四个实际输出、每步浮点运算、同存储输入有理公式、传播误差及算术误差。

无新 Gaussian/HX/boundary/金融 oracle、无数值参考、无 Monte Carlo、无梯度有限差分、无训练。消费者来源检查仅用于绑定该受控调用图，不将任意字典宣称为核心输出。

## 固定22个负对照/表示控制

这些控制明确标记 synthetic/not_a_core_query；它们是拒绝路径测试，不增加真实科学查询。

- 4 个输入身份控制：FIELD、金融 RESULTS、core 各首字节异或1；另一个 FIELD bytearray 输入。前三个保留原字节与改动偏移描述，绝不执行被修改的core。
- 3 个不可变性控制：field.pieces 属性、首片映射、首片系数tuple尝试赋值。
- 8 个查询数值类型控制：value/derivative各替换bool、complex、NaN、Inf。
- 1 个注册自定义 Real 控制：其 __float__ 会报错，必须在转换前拒绝，实际转换次数为0。
- 1 个精确坐标控制：第二位置换成binary64 .85，不许视为17/20。
- 1 个scope控制、1 个ideal误差身份控制、1 个负numeric误差控制。
- 2 个原始概率返回域控制：Ahat=1.5与Bhat=-.25。为了专门抵达原始概率门，同一合成记录的 real_value 也被显式改成该浮点值的精确比值；日志明确它是假造的**拒绝测试输入**，绝不视为真实query来源。两者必须在 exp 和 reset 算术前返回 rejected，不裁切原值。

因此总数是22；字段构造总尝试5/合法完成1；reset入口总尝试16，其中主有效调用1、合成拒绝尝试15。只有主调用能进行实际指数和reset传播。每个控制前后比较 solve/query/exp尝试数及全部core预算计数，必须不变；原始返回域控制另要求 discount_exp_calls=0、无binary64输出。

## 固定10项总门

1. 固定FIELD身份、完整全域提升；
2. 单次solve与两个精确查询；
3. 保存R/S的精确积分和C1拼接；
4. 两条core值与导数各自numeric界≤1e-13；
5. 有限域reset值总界≤1e-9、x0/a/h三导数各≤1e-8；
6. 半轴按值单侧、导数双侧尾重新传播后满足同样四门；
7. 独立r误差≤1e-15、实际四项算术误差各≤1e-12；
8. 固定身份/不可变表示控制；
9. 22控制全部拒绝且无额外科学工作；
10. 所有调用数及共享预算严格符合冻结值，主reset整体accepted。

场误差使用原保守total，不为救援切换更小界。原始Ahat/Bhat必须直接处于[0,1]。任何失败都保留，不更换目标、点、系数、网格、阶数或算法。

## 运算及资源预算

将实际预定子步数记为N（由157原片按宽度≤1/8确定，不搜索）。原核心资源上限不变：N≤384。完成时必须精确满足：

| 计数 | 预定值 |
|---|---:|
| steps | N |
| field_transform_terms | 231N |
| rounded_s_coefficients | 48N |
| integrated_r_coefficients | 49N |
| recurrence_convolution_terms | 798N |
| residual_convolution_terms | 1029N |
| core queries | 2 |
| actual exp | 1 |

共享科学Budget为180秒，从输入读取/提升前开始，最后控制和检查仍必须在此预算内。子进程实际512MiB RLIMIT_AS、CPU软200/硬210秒、单文件64MiB；单CPU affinity在科学gate前落实，外监督240秒。父进程动态B（最少256MiB、最多4GiB）也实际施加；总地址空间上限是B+512MiB，只有B=256MiB时才称768MiB。独立包装必须单独冻结并获准，不能只凭本文声称限制已经施加。

## 日志与失败保留

每个主调用、查询、指数、控制都在执行前写CALLS.jsonl，完成/失败另写。每个core子步保存开始、完成及完整残差；CURRENT_STEP和RUN_PROGRESS保留阶段及失败前缀。主reset中途异常时，另保存该固定消费者的选定实际算术局部变量；所有float用hex可保存非有限失败值，不能丢失失败证据或把它变成通过结果。

RESULTS包含完整solution；SUMMARY只去掉大solution，保留两原query、reset全分项和22控制。FINAL_RECEIPT对全部科学文件字节/哈希建清单。父包装流式校验大文件，完整归档，不以摘要替代残差原件。

## 独立保存算术检查

review_saved.py只读取SUMMARY及CALLS，不导入消费者、金融或ODE模块，不调用exp、oracle或新query。它重算独立33项正Taylor包含、查询误差接线、不同半轴尾、实际存储输出与精确同输入公式的差；用两类输入盒共64个有理顶点检查reset公式外包，再核对8个总误差门和日志/控制计数。

顶点检查仅是有限维有理公式的独立算术：概率域上分母正，公式对每一变量在固定导数符号下单调，故盒上极值位于顶点。它不重新验证ODE残差传播，也不是新数值首达参照。检查器使用独立执行身份、独立输出，拒绝覆盖已有结果；须以非-O Python运行。建议外限30秒、128MiB、1CPU，后续实际资源和成本分别记录。

当前所有文件仍处源冻结阶段；未启动此唯一面板。
