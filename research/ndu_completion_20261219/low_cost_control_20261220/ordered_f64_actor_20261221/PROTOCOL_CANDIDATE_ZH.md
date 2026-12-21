# 顺序 F64 96×3 logits：源码候选合同

状态：SOURCE ONLY，尚未 import 本候选、调用 generate、构造 Core、验证 Core、emit、链接、加载或执行。只有字节身份和 Python AST；无权重、模型、数据或新质量评估。它是后继资格的候选，不是已经通过的 replacement。

## 1. 来源与固定能力

沿用固定 hepta-runtime f3b7c04cc1471d53b688aa3bfeaecffad89eff44 的研究 profile，公开来源为 experiments/weight/hia_newlp_f64_native_20261221_0b80。实际 compiler 是 COMPILER_INPUT_IDENTITIES.json 的 52 文件/695,781 B 保留快照；implementation_sha256 在既有 BUILD 中为 1bce6bd84adb214e8b26a4a0ca0cb842f9c174eaff04faf0b016634162bd4275。这不是 Hepta main 5d680b82367d77337b17fabf0f61dec6d2edb057 的同字节编译器；未来构建必须核全部源、解释器/linker/运行平台和环境选择器，不可用 installed hia 的名称代替身份。

hia_builder.py 逐字节复制该固定实验 source/hia_builder.py，只负责文本构造；generate() 显式改为 hepta.hia.program.fp64_words_research.v1。使用的浮点 op 仅 f64.bits.mul.rne 与 f64.bits.add.rne。没有新增编译器指令，没有把 hosted Python direct codegen 称为自举。

## 2. 输入、输出与资源

公开函数候选 hia_ordered_f64_actor96_v1(x:readbuf, parameters:readbuf, out:mutbuf, mask:u64)->u32；foreign_buffer_exports 计划显式设该名字/4096。三 loan 经 SysV ABI 展开为 ptr/len，完整 C 返回为 u64：高32位是 wrapper ABI status，低32位是 Core u32，必须全部检查。

x 精确768 B：96个 little-endian binary64 words。parameters 精确2328 B：先按 C 行主序存96×3个 W words（offset=24i+8j），再3个 bias words（2304+8j）。out 精确32 B：前三个原始 score words，最后 u64 诊断动作下标0/1/2。mask 是非零且不超过7的合法动作集合。参数是显式只读 ABI 输入，而非本候选内置的某个真实 profile；后继 caller 必须冻结其来源/布局/完整字节，并在 synchronous call 全程保持两 readbuf 不变。这里尚未载入任何真实参数。

Wrapper 先验证长度上限、非空指针、地址加法与任何涉及 mutbuf 的区间重叠，readbuf/readbuf 可重叠是旧 ABI 本身的规则。数字 guard 不验证任意地址的分配来源、权限或存活期。资格只能用自有、实际分配且持续存活的范围。

Core 拒绝顺序固定：1 shape；2 mask；3 第一遍所有 features/weights/bias 的有限性；4 乘法、部分和或 bias 和的非有限结果。第一遍全为整数位检查，signaling NaN 不先经 host float 转换。只有全部计算完成才写4个输出 word；因此上述普通拒绝保持全部 caller bytes。外部信号、非法内存或硬件故障不在此原子返回保证内。源码尚未通过 Core 权限/类型和执行资格。

## 3. 数值目标及与旧 actor 的差别

每列 s=+0；依 i=0..95 执行 p=RNE64(x_i W_ij)，s=RNE64(s+p)；最后 s=RNE64(s+b_j)。三列在同一 i 循环交错求值，但每列内部保持此顺序。不使用 FMA、重结合、并行归约、float cast 或 quantization。每次正常返回的底层浮点 op 按研究后端保存/设定/恢复 MXCSR；不能把这说成 signal-handler 期间完全不可观察的 fenv 事务。

这是显式串行舍入合同。旧 NumPy x@W+b 的数学式相同，但其实际 BLAS/归约/融合顺序尚未按此固定，故不能声称逐位等价。未来资格至少分别比较本合同的独立逐操作 oracle、实际旧 NumPy logits、旧 F64 softmax 后动作；所有不一致保留，不重定容差去抹平差别。

诊断 argmax 只比较合法、有限 raw scores，±0 仅在比较时合并，输出 score words 不变；严格大于才更新，故第一合法最大值获选。它没有 exp/归一化，不能自动替换旧 actor 的 np.exp(...)/sum 后首个 argmax，更不能保持 stochastic policy。第一条可评审接线路径是把三个 native logits 交回原 softmax；即使这样，点积数值差仍须独立检验。若最终选择直接 logit argmax，应登记为新数值策略。

## 4. 成本及后续准入

每次成功为288 MUL、291 ADD，共579浮点 op；在当前后端按每op一 STMXCSR/两 LDMXCSR，动态环境指令合计1737。两遍读取共有774次 u64 loads，成功4 stores；这是源码静态计数，不是耗时实测。逻辑 Linear MAC仍为288，但额外 finite/ABI/位排序/FFI/host softmax/日志成本真实存在。部分失败或 fallback 的既有工作也须计入。不得由此降低已冻结576预留或更改实际 budget/STOP/menu；新账本和部署合同须另审。

后续先冻结独立 IEEE-word oracle、有效分配/guard/full-u64/错误优先级、cancel/subnormal/±0/溢出/fenv fixtures及真实profile绑定，再提出有界首次构建/资格协议；此稿不给执行授权。另行验证生成路径/RNG/预算/实际费用后，才能讨论保持输出或收益；另行计时后，才能讨论速度。既有 residual85 的177world通过不能代替这些步骤，且其 Fresh64 原候选仍为 REJECT_FRESH64_REGRESSION。
