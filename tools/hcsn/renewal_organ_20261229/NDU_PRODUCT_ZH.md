# NDU HIA 判据的全输入复核

本次用独立验证器推导 [同一固定算子](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/ndu_box_monotonicity_native) 的五项义务。[原检查](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_proof_resource_v2) 第五项用尽内存，原记录保持 UNKNOWN。新路径从相同输入重新生成了五个字节级一致的 SMT-LIB 查询。第一项 SAT，后四项 UNSAT。第五项的原始摘要为 c94e24bbe4dfe5f17bebb93be6a4a4b930a88451caf14210b7d022a2cb02243a。

## 证明办法

令 V(x) 为存在违例的公式。从语法树中选最外层乘积。同一个查询里，把完全相同的乘积项统一换成同一个新常量，位宽按参数、拼接、乘法与加法递归检查。只允许由全局的五个 ABI 字与位向量字面常量构成的被替换项。本次固定查询的局部绑定均为不同名的 a! 序号。原查询摘要、词法范围和项宽均须保持。反向替换须逐个语法节点还原原文的解析树。

设替换式为 W(x,z)。对任意原赋值 x，都能取 z 为该赋值下各个实际的乘积，得到 W(x,z)=V(x)。因此若更宽的 W 不可满足，则 V 也不可满足。无需假设乘积不溢出，不约束五个 ABI 输入字。反方向不成立，抽象式返回 SAT 不能作为原式的具体反例。因此可满足性的第一项保持原式。第二项也无乘积。最后三项分别替换了 18、21、21 处，每项只需 15 个不同的任意值。数组、栈、控制流、返回和终止的约束仍在原式中。此处只针对这五个固定输入，不提供任意 SMT 文本的通用证明器。

## 重建和独立检查

- [完整重建](ndu_regenerate.py) 使用检查器 54 份源码、3 个冻结扩展和 Core、目标文件、最终 ELF 这 3 项工件。验证目标只作字节读取，未装载执行。解释器建立 17 条 Core 路径、17 条机器路径、261 条机器指令和 279 个符号步骤，含 12 条无符号乘法。只假设原先的栈边界与对齐。
- [完整结果](results/ndu_regenerated.json) 绑定原版 Z3 4.15.4、绑定层和库摘要。限制单 CPU、地址空间 512 MiB。脚本内部时间约 1.74 秒，峰值 RSS 109400 KiB。另对全零输入分别改变终止、返回值和一个调用方字节，三种变更都能满足违例公式。负对照的零输入约束没有用于五项主证明。
- [原公式复核](ndu_product.py) 在另一台机器用 Z3 4.13.3 读取历史归档的输入，直接处理五份文本。[逐项替换和结果](results/ndu_abstraction.json) 可与重建版按变换后摘要比对。两个路径共用同一项替换算法，不能当作两套相互独立的形式化基础。
- [整数区间和多项式](ndu_range.py) 直接从 37 个 Core 操作推导入口约束。非法输入直接返回 2。合法区间 n 和 δ 为 1…256，b 和 m 为 0…256，d 为 1…65535。逐步展开两侧多项式，验证精确比较 b²(n−1)²m²δ ≤ d²n²δ + d²(n−1)m²，以及通过返回 1、失败返回 0。[区间结果](results/ndu_range.json) 给出每个算术节点的非负上界。最大中间量 143829323676057600 小于 2⁶⁴，因此 Core 不会在本判据中触发受检算术中止。结合返回和中止的等价证明可把结论传到模型化的指定机器字节。

## 对权重编辑的意义

在原先定义的均匀 128 项风险函数中，取 δ=1，β 为 binary64 的 0.1 所代表的精确有理数。按[精确盒域公式](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3fcce7363a40f408711cab88a21170b9c1a1712/research/wsp_checkpoint_bridge_20261229_c072/ndu_box_monotonicity_native/MATHEMATICAL_SOURCE_ZH.md)，宽 21 时余量为正，宽 22 时为负。实际传给整数算子的保守 β 上界 101/1000 可证明宽 20 通过，宽 21 时此上界已不够紧。不能把 1/10 直接当成存储的精确数。盒域保序只允许将已经证明的逐点改善传递到这个固定的效用函数，未证明任一候选自然具有这种改善。

## 复算

准备 [Hepta 编译器树](https://github.com/TrillionniumFoundation/Hepta/tree/62649f3b05e84ef1309837de52958ca6df8fb923)、[固定主线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f3fcce7363a40f408711cab88a21170b9c1a1712) 和独立的 z3-solver 4.15.4.0 Python 包目录。Linux x86-64，Python 3.12。第一行用[装配脚本](ndu_identity.py)准备空目录，后三行分别检查 Core、归档公式和实际工件。读取归档的命令另需系统 libz3.so.4。

~~~sh
python3 -I -B ndu_identity.py "$HEPTA" "$CI" "$NEW"
python3 -I -B ndu_range.py "$NEW/subject/core.json"
python3 -I -B ndu_product.py "$NEW/queries"
python3 -I -B -S ndu_regenerate.py "$NEW/subject" "$SOLVER_DIR"
~~~

结论仍依赖固定解码器、指令模型、ELF 绑定、范围算法与求解器。硬件、操作系统、信号与并发、完整语言、外部授权、端到端浮点效用以及全部 HCSN 权重编辑均不在此证明内。未修改原检查器或默认入口。
