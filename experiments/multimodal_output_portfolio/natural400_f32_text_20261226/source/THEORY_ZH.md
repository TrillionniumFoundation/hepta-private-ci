# 保存特征上的 F32 文本头：储存误差、点积误差与真实字节验收

## 1. 有限对象与目的

本片固定旧 owner 8b9cfa4476bea723c77ee18f8aed2ed2f61e951c2b4ae0073eedc3a339705842 和
LP 后 owner 87c73dabcd3384b84b7bb4196a32d61bd716be57c2b0bfd00560d229c96dadfd。
输入只来自已完成 LP 的原 RESULT、原 RETURNS.frames 和独立读回报告；身份在 f32_contract.py。
只把同一组实际保存的 8×16 F64 readout 词和各 owner 的整个文本 W(16448,16)、b(16448) 转为 F32。
不重跑 400/encoder/其他模态/LP，不重新训练、读银行、读 eval 或访问新 target。

真实运算为两次完整 np.matmul(X,W.T)，随后各一次独立 np.add(...,out=F32)。
每个返回先按原 n4 记录器持久化，再检查。旧/新各 8 个文本均沿原 ASCII33..126 argmax、
输入侧 missing mask 和 canonical UTF-8 serializer/decode/visible 检查产生完整字节。
原 F64 完整 logits 和 payload 从原件读取，不重新计算 F64 基线。
j=1 的 94 类精确证书对应既有 8 个标签；整个文本是否保持另以完整 bytes 比较。

此处“旧 F32 不可认证”不等于旧 F32 一定输出错误；同理新 F64 裕量变大不自动证明新 F32。
实验允许任一 owner 的界非正或字节改变，并完整报告为负结果。正常完成与精度通过是两个字段。

## 2. 储存量化的精确分解

把每个保存 F64 词当精确实数。对一行、一类，
a_c=Σ_{j=1}^{16} x_j w_jc+b_c。
实际 cast 后得到 X_j、W_jc、B_c，q_c=ΣX_jW_jc+B_c 是这些 F32 词的精确实数点积。

每个转换词都由独立整数算法检验为 binary32 round-to-nearest-ties-to-even：
整数算法直接解析 F64 sign/exponent/significand，按目的 binary32 格距做 divmod，
比较余数与半格并在相等时取偶数；不调用 np.astype/float32 来制造期望词。
正负零保留。无穷/NaN/转换溢出拒绝；不饱和或改权重。

恒等式：
q_c-a_c = Σ[w_jc(X_j-x_j)+X_j(W_jc-w_jc)] + B_c-b_c。
因此储存绝对误差可分解为
S_c = Σ|w_jc||X_j-x_j| + Σ|X_j||W_jc-w_jc| + |B_c-b_c|。
源码保留三个项、其和，以及 exact signed(q_c-a_c)，并核绝对值不超过 S_c。
S_c 不把特征量化隐入“权重量化”，也不混入累加误差。
全部输入均以 Fraction 计算，不把浮点显示数当向外界。

## 3. 一个明确的条件累加误差模型

设 u=2^-24，γ17=17u/(1-17u)，η_abs=2^-150。
假设实际点积及末尾 bias 运算：
(a) RN binary32，正常渐进下溢，没有未计的 overflow；
(b) 每个原乘积/偏置到输出的舍入传播路径最多 17 个乘性误差因子；
(c) 全表达式最多 33 个绝对下溢舍入源，每个绝对值至多 η_abs；
(d) 没有 TF32/降低乘积尾数、FTZ/DAZ、未知额外变换。

这包含标准 16 次乘法、15 次加法、一次 bias 的逐项 RN 图；
也保守覆盖至多 16 次 RN FMA 再一次 bias 的图。固定其他普通二叉归约若满足同一计数也可用。
不因 NumPy 返回 dtype=F32 就声称所有 BLAS 内核满足这些假设。

每个普通舍入写成 fl(z)=z(1+δ)+ξ，|δ|≤u、|ξ|≤η_abs。
逐项展开计算图，原乘积和偏置的相对扰动至多 γ17；
每个 ξ 的传播因子至多 (1+u)^17≤1/(1-17u)。
三角不等式给
|actual_c-q_c| ≤ E_c
= γ17(Σ|X_jW_jc|+|B_c|) + 33·2^-150/(1-17u)。

本 profile 中有限输入/权重上界远离 F32 overflow；源码仍检查实际返回全部 finite。
下溢常数是该模型中的绝对界，不忽略小量。
记录实际 Python/NumPy/核心 ELF/已加载 native 文件哈希、NumPy 编译配置、CPU dispatch 信息、
实际单线程和调用式，但这些观测本身不是 BLAS 指令序列证明。

## 4. 两个独立的充分 margin 下界

固定目标类 t，对每个 c≠t：

L_storage(t,c) = (a_t-a_c) - S_t-S_c-E_t-E_c；
L_quantized(t,c) = (q_t-q_c) - E_t-E_c。

各自全部严格大于零，才在第 3 节模型下推出目标是严格 argmax。
第二个界利用实际转换后精确点积，通常比先逐类三角界更紧。
两者都保存；不选择较有利条件后掩去另一结果。

另对实际返回 F32 词精确解码，保存 actual_c、|actual_c-q_c|、
是否≤E_c，以及全部 744 个实际目标-竞争类差。
这是本次、这些已保存输入和这条实际 NumPy 路径的点态检查；
即使全部满足，也不能推出其他输入、别的 BLAS 或整个 F32 400 图的保证。
不为使界为正而修改标签、缩放、重算 LP 或增加训练。

## 5. 从数字到原硬 codec

原 media 只在 memory.missing 消费 head[offset,33:127]，使用最小索引 tie。
新 profile 对完整 F32 logits 做相同规则，复制原可见字节，并调用未改的
memory.serialize_integers(0,...), codec.decode(0,...), memory.assert_visible。
它不绕过原 F64 checked：这是显式的新 F32 接口；原接口和原物理图均不改。

j1 数学证明只覆盖 j1。完整文本字节相同须另外逐字确认所有 missing 位置。
若某 owner 的 8 个完整文本与其保存 F64 基线逐字相同，且原其他三个模态的字节与原费用保持，
则对同一原 target，奖励、联合 min 质量、CE、静态 NDU 都保持；此推论不需要重新读 target。
若文本改变，本片不评分，不能推出质量改善或 CE 可行。

原 static15 单位和各行 setup/copy fee 原字保留；这只是保持比较的目标定义。
本实验实际只执行两次 text head 和 text codec，不把其成本误报为已执行完整 static forward，
也不把少跑三模态的 wall time 宣传为系统加速。

## 6. 固定工作与失败合同

6 次实际 cast（1 个 8 词边界向量、共享 128 词特征、两 owner 各 W/b）：
559,368 个词逐一独立核对，其中生产词 559,360。
两 matmul、两 add、两完整 ASCII argmax、16 文本输出；
j1 两 owner 共 1,504 个 exact logits、1,488 margin pairs。
明确包装的 Fraction add/sub/mul 500,000 次尝试上限，4096 位结果上限；
转换检查每 4096 词、Fraction 每 128 命名操作及每行检查协作期限。
这些 named counts 不冒充全部解析/比较/整数运算；实际 CPU/AS/墙钟预算另外约束它们。

101 个真实记录调用；27 个独立 snapshot；成功路径 229 capture +103 event =332 frame。
任一已返回值先保存；失败保留完整已有 prefix、计数、错误和原目录。无自动重试。
执行成功需要 child actual exit0、最终日志完整、outer 完整归档和 normal-h complete/durable；
纸面条件界、原 LP PASS 或本片源码审查都不能替代这些实际门。

此稿及源均为新候选。当前没有执行任何 F32 推理/转换/资格。
