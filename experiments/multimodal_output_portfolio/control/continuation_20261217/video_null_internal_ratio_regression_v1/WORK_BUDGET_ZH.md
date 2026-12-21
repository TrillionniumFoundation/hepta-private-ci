# 固定工作与资源上限

本包预算是明确的有限上限，没有运行计时承诺。它不重新计算神经网络/VJP/codec，不求解 LP，只以已有数据运行原模型准入和 LP 系统构造。

## 字节与资源

- 新 namespace 内恰好 12 件输入/源码文件：10 个依赖、29342 B 回归源码、3980 B INPUT；总 339703 B。
- 作者完整计算两遍输入/source 字节读量为 679406 B，合同上限 2097152 B。对子输出 prepared/LP_SYSTEM.json 的一次完整读回另计输出读，单件上限 1048576 B。
- 工作 6 CPU 秒/10 wall 秒；出版累计 8 CPU 秒/12 wall 秒；RLIMIT_CPU 软 8 硬 9，wall alarm 12，外层 H timeout 20。
- 一个 CPU5、nice15、H quota 100%，地址空间及 H memory 各 512 MiB；无子进程，故无遗漏 child CPU。
- 全输出总 4 MiB，单文件 1 MiB，原 child writer 自身的 1 MiB/4 MiB 帽保留。prepared 文件计入总输出；manifest 的自身字节也受 writer 总帽约束。
- wrapper 检查上限 200000；出版不再次触发已经耗尽的科学检查数门，但仍保留时间/字节/身份条件。

## 函数菜单

三个 original_model 完整调用包含 3×2304 个保存 A 词和 3×96 个科学行。
第一段在内部 rho 失败，norm 产品 0；第二段在首个 nominal radius 失败，norm 产品 17；第三段完整 48×17=816 个 norm 产品、96×48=4608 个零锚乘项。三个实例合计 named rational_multiply_terms=5441。第三段原 WORK 必须恰好 unique_A_words=2304、scientific_quality_rows=96、sparse_basis_norm_products=816、anchor_primal_products=4608、scaled_matrix_entries_scanned=18915、solver_calls=0。

只有一次 prepare_lp，完整 195×97=18915 元素、195 RHS。独立反缩放/锚点检查记 18915+195+195=19305 个有理乘项，上限 20000。原 prepare 自己的 195 个锚点乘法和 rho² 等有限标量运算没有被冒称包含于 named counters；F64 转换、除法、整数 gcd、JSON 与 hash 成本同样受统一时间/内存/字节门约束，而非由乘项数代替。没有任何循环依赖 solver 收敛。

还有完整 576 字段审计、48 字段复制/反向恢复、135 固定内部类型/约分案例、4 个固定非规范外部 pair 与合法 canonical zero 检验。四个定义实例互不重置/隐藏 WORK；汇总保存各自工作。

## 保留的原事实

原 R4 exit1、solver0、actual tree0；本包只验证修复接线及准备矩阵。两个预期失败对照是正常回归菜单的一部分；任何非预期失败必须整体退出非零。未运行测量，当前源码/合同仍静态。
