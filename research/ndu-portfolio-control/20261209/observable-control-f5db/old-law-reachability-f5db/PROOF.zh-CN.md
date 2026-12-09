# 固定两模型、原 v5 law 的部分可达域界

## 1. 现在闭合了什么，仍没有闭合什么

本结果把先前的符号合同推进到**已封存两个模型的真实参数聚合值**和**实际 Torch 安装所声明的精确 commit 源码**。没有构造模型、执行 forward、反向传播、采样新创新或占用统计额度；原候选、原三次 shared 后 STOP、原 grad-enabled v5、主门及其结果全部保持原样。

已核原件：全部 55 个 generator 字段的极值，三个媒体末层的精确逐行 L1 与对应 bias，原 checkpoint / generator 身份链，实际 Torch CPU normal / uniform 相关头文件，固定 shape 和数学递推。得到六个媒体末层的实数 mean 界都小于 8；两模型文字 logits 的实数界分别小于 43.70 和 43.29；三步电压有具体的有限实数包络。

**这些不构成原 binary64 程序在全部 seed 上成功完成的证明。** 尚需把真实原生算子的计算与实数包络连接起来，并证明原 v5 的严格 mass、direct survivor、score 和 near-barrier 守卫对每个可达分枝均通过。下文给出一个位于粗包络内的数学点，证明这些包络本身不足以推出 direct survivor 守卫；它不是冻结模型的实际参数坐标、可达 PRNG 创新或失败轨迹。

所有小数只供阅读，精确有理数在 `RESULT.json`。复算入口 `derive_bounds.py` 使用 Fraction、整数平方根和固定哈希，不使用 Torch。源绑定为 `SOURCE_BINDINGS.json`；原聚合回执 SHA 为 `f7259a3472d036518a7815ff5085b825cad9346121c7ae00445c6e558ffb5b67`，精确末层行和回执 SHA 为 `d2beb6d2ddb1962852c03d98478bce9321a4dc82fbdc6715e4ca39f10ab2e648`。

## 2. 原模型身份与读回边界

candidate1801 的原完整模型为 `c4b12b98…`，原 `FINAL.pt` 为 `d32f3e0b…`；已核其固定 run_id 和 120 次既有更新。ancestor 原 `MODEL.pt` 为 `61e71dc1…`，原完整张量树为 `7c740314…`，去掉不执行的 controller heads 后原 generator 为 `d889b537…`，按既有导入合同转为 float64 后为 `31e428b4…`。后者由旧 import receipt 连接到主门 incumbent `c6bdc064…`。读回没有重新初始化那些不执行的 controller heads，不能把原完整 checkpoint 摘要误写成导入后完整模型摘要。

两个独立只读 job 均使用 `weights_only=True`，未实例化模型或 optimizer，实际 CPU 全局 RNG 前后相等。candidate 的整个安全 checkpoint payload 被反序列化，因此其中 Adam tensor 子树也进入了内存；没有检查该子树的数值，也没有构造或恢复 optimizer 对象。导出物只含极值、精确聚合范数和身份，不含私有权重数组。

## 3. 精确 Torch 源与有限创新支持

实际回执：Torch `2.13.0+rocm10.0.0`，git `6596a0dea537c1c78520c73cc6678214781a9d06`，CPU capability AVX512。CPU 运算发生在此 wheel 中，不能改用另一版本或 float 的 SIMD normal 算法。

官方 exact-commit 源包括 [DistributionTemplates.h](https://github.com/pytorch/pytorch/blob/6596a0dea537c1c78520c73cc6678214781a9d06/aten/src/ATen/native/cpu/DistributionTemplates.h)、[DistributionsHelper.h](https://github.com/pytorch/pytorch/blob/6596a0dea537c1c78520c73cc6678214781a9d06/aten/src/ATen/core/DistributionsHelper.h)、[TransformationHelper.h](https://github.com/pytorch/pytorch/blob/6596a0dea537c1c78520c73cc6678214781a9d06/aten/src/ATen/core/TransformationHelper.h)、[MT19937RNGEngine.h](https://github.com/pytorch/pytorch/blob/6596a0dea537c1c78520c73cc6678214781a9d06/aten/src/ATen/core/MT19937RNGEngine.h) 和 [CPUGeneratorImpl.h](https://github.com/pytorch/pytorch/blob/6596a0dea537c1c78520c73cc6678214781a9d06/aten/src/ATen/CPUGeneratorImpl.h)。本地保留完整上游原文和通过 H 实读的完整安装原文；五对文件都满足：安装文件 = 固定 254 字节 stable-API 包装 + 上游原文。逐字节关系由脚本验证。

源码匹配和实际二进制 SHA 记录，使算法识别有可核依据；它们还不是完整的编译可重复性证明，不能排除未审的补丁、编译器或原生库差异。`CPUGeneratorImpl.cpp`、`DistributionKernels.cpp` 与 `Distributions.cpp` 也取自同一官方 commit，参与静态调用链审查；没有伪称这三个 cpp 是实际安装 wheel 内提供的源文件。

### 3.1 Uniform 的支持界是逐字词结论

double uniform 将 `random64()` 的低 53 位整数 (k\in\{0,\ldots,2^{53}-1\}) 乘 (2^{-53})。因此

\[
U=k2^{-53},\quad 0\le U\le1-2^{-53},\quad1-U\ge2^{-53}.
\]

整数转换、乘二的整数次幂以及这里的 (1-U) 都有精确的 binary64 表示。在通常 IEEE 基本运算合同下，这一部分不需要假设理想连续 uniform，也不需要假设不同坐标独立。它对每个返回的 64bit 字词都成立。

实际 core 每次产生 contiguous double `[1,32]`，媒体一次分别产生 768、1024、3072 个 double，均为 16 的倍数。它们进入 `normal_fill<double>` 的 scalar `NormalFill16` 分枝；float 的 AVX2/VSX 特化不适用。这里先生成 uniform，再用

\[
Z_1=\sqrt{-2\log(1-U_1)}\cos(2\pi U_2),\qquad
Z_2=\sqrt{-2\log(1-U_1)}\sin(2\pi U_2).
\]

所以在**实数解释**下

\[
|Z|\le\sqrt{106\log2}<\frac{8571674349}{10^9}<8.572.
\tag{1}
\]

脚本用 

\[
\log2=2\sum_{j=0}^{19}\frac{(1/3)^{2j+1}}{2j+1}+R,
\quad0<R\le\frac{2(1/3)^{41}}{41(1-1/9)}
\]

和向上整数平方根验证最后一个有理数界。机器 `std::log/sqrt/sin/cos/fma` 的输出还需误差合同；式 (1) 不能未经该步骤就改写成已证机器支持界。

### 3.2 有限循环与 seed 身份

上述 normal 路径没有拒绝重抽循环。生成 n 个这里的 double normal，需 n 次 `random64()`、n/2 次 Box–Muller 对；每个 `random64()` 调用两次固定宽 MT19937。MT 初始化和状态刷新均为固定 624 字状态上的有界循环。因此已确定这部分源码的循环次数；互斥锁、内存分配、原生数学函数和 OS 调度的完成仍是宿主条件。

固定三步的单条轨迹使用 96 个 core normal 和 96 个 bridge uniform；单次交付使用 4864 个媒体 normal。整棵 RR 树还要按其实际节点数相乘，不能把每路径计数误当整门成本。

该 exact-commit 的 MT 初始化将 seed 的低 32 位写入初始状态首字，并由此递推其余状态；完整 uint64 seed 另作元数据保存。相同低 32 位且缓存初态相同会得到相同 engine 字词序列。63bit seed 合同因此不保证存在 (2^{63}) 条不同 CPU 创新流。fresh 独立 seed 经固定函数仍是独立的实际流样本；低位碰撞不自动破坏主门对其实际 (\nu_{seed}) 的条件检验，也不证明有限 PRNG 等于理想独立高斯过程。

## 4. 公共输入、内容和真实 decoder

已核 `conditional_mechanism_v4.public_input` 与 `observable_codec_v3.validate_observation`。对由该合同生成的 public：image/video 在[0,1]，audio 在[-1,1]，mask 在{0,1}；缺失媒体和孔洞经 `np.where` 写为正零。文字有条件时是 `[1,2+shape,6+tone]`，否则 `[0,0,0]`，长度3、token ID 在0至9。本结果没有宣称额外扫描了全部960投影或算出其更紧经验 min/max；使用的是 constructor 的保守定义域。

实数 tanh 界给 context/shared/content 绝对值不超过1。每次 shared 的 slot 加 (\tfrac14\tanh(\cdot))，所以第 t 步后 slot 绝对值不超过 (1+t/4\)，第三步后为7/4。content 写入为两个[-1,1]量的凸组合，保持该界。没有 verify，因此 feedback为0，但 `feedback_projection(0)` 的 bias 仍计入信号。

对每个真实线性层使用固定参数的精确 (n\max|w|) 行和上界；末层改用实际逐行 Fraction 求和。所有检查是当前两模型的原矩阵，而非重新初始化模型。其他仿射实数幅度最大值约为 ancestor311.46、candidate309.96；三次 transition signal 上界最大约53.27。这些数值没有被当作 native matmul 误差界。

对数学 LayerNorm，令 (v_i=x_i-\bar x\)，有 (\sum v_i=0\)。Cauchy–Schwarz 给

\[
\sum_jv_j^2\ge v_i^2+v_i^2/(W-1),\quad
\frac{|v_i|}{\sqrt{W^{-1}\sum_jv_j^2+\epsilon}}\le\sqrt{W-1}.
\]

W=32，乘原 affine weight/bias 后绝对界约6.557和6.549。实际安装 LayerNorm 的默认 eps 原字节已核，精确值为 `5902958103587057/590295810358705651712`。这个正数足够证明数学归一化分母正；实际 reduction/variance/rsqrt 的舍入要另行包围。

三个末层都消费 tanh 后的输入。对行 i，

\[
|\mu_i|\le\sum_j|W_{ij}|+|b_i|,
\]

先对每行精确求和再取最大，得到：

|模型|audio mean界|image mean界|video mean界|
|---|---:|---:|---:|
|ancestor|4.788456995|5.703319954|7.921975099|
|candidate1801|4.804935758|5.681143308|7.905873080|

这些是实数上界的小数显示；守卫32的裕量全部大于24。一个已经足够、且容易单独验证的机器条件是：hidden tanh 有限且绝对值≤1，末层每个原生 dot 相对其精确 dot 的**绝对误差≤1**。该条件比要求逐位正确舍入弱得多，但本文件没有把它冒称为已证明的 BLAS 合同。

文字 logits 的保守实数界分别为43.697418437、43.280794060，明显低于原守卫 (10^6\)。K≤63且每个logit在[-L,L]时，

\[
p_i\ge e^{-2L}/63.
\]

用同一有理数 log2 下界可得 ancestor每类 (p_i\ge2^{-133}\)，candidate每类 (p_i\ge2^{-131}\)。这是数学 softmax 的正质量界，给未来机器 softmax 下溢审查留下很大裕量，不等于已经审完实际 log_softmax/exp kernel。

同 commit [Distributions.cpp](https://github.com/pytorch/pytorch/blob/6596a0dea537c1c78520c73cc6678214781a9d06/aten/src/ATen/native/Distributions.cpp) 的单次 multinomial 使用 exponential 比值后 argmax，没有类别拒绝重抽。CPU exponential 的 uniform=0 可给0，因而内部比值可能为+inf。不能因“输入概率为正”就断言其所有中间值有限；需要按实际 argmax 与选中 log mass 的合同分析。若每类机器概率严格正且有限，此种+inf本身也不等于选中零质量类别。当前证明将这一机器义务保留，没有把实际有限程序说成精确数学 categorical。

## 5. 固定参数的三步电压包络

以已读原 raw 参数值作为精确实数输入，softplus 的两侧界为

\[
\max(0,\ell_2+z/2)\le\operatorname{softplus}(z)
\le u_2+\max(z,0),
\]

其中 (\ell_2<\log2<u_2\) 是上面的有理数包围。raw_adaptation 的最大值在两模型均小于 ( -2u_2\)，故 `softplus(raw_adaptation)<exp(raw_adaptation)<1/4`。原字面量1e-4先按其 binary64 精确有理数处理，再作为实数相加。

|参数界|ancestor|candidate1801|
|---|---:|---:|
|recovery上界|0.732705|0.733282|
|regeneration上界|0.902377|0.902056|
|diffusion下/上界|0.631744 / 0.874250|0.631080 / 0.876275|
|boundary下/上界|0.862078 / 1.333622|0.861588 / 1.334867|
|每次adaptation增量上界|0.25|0.25|

此表是小数显示，不允许按显示值再做严格区间计算；全部运算使用RESULT中的有理数。特别是下界显示四舍五入不表示该更大十进制数也是下界。

设步前 (V\in[\ell,u]\)、adaptation在[0,A]，\(\delta=1/2\)，\(R\in[0,r]\)。保留 V 与恢复项的相关性：

\[
Y=(1-\delta R)V+\delta(c+T+GE-A_{state})+\sigma\sqrt\delta Z,
\]

其中T在[-1,1]，G在[0,g]，E在{0,1}。从四个端点乘积取min/max，而不把V与−RV分别极值化。第一步E=0；之后A至多每步增加1/4。Gaussian支持式(1)给噪声项的有理数外界。

bridge在Y≥b时为1，合法U<1必hit并重置0；survivor则Y<b。因此在正确实数分枝下，V保持低于其**自身坐标**的boundary，包络上端可放宽为全坐标boundary最大值。三步得到：

|完成shared步数|ancestor电压下界显示|candidate电压下界显示|放宽上界|
|---|---:|---:|---|
|1|-5.659481347|-5.672471469|各模型boundary上界|
|2|-11.443962695|-11.469942938|各模型boundary上界|
|3|-17.353444042|-17.392414406|各模型boundary上界|

第三步前的 drift 包络约为 ancestor[-2.199,10.824]、candidate[-2.202,10.849]。该粗界已排除此前任意合法 `mu=1000` 标量示例在此包络中的适用性。它没有穷尽固定网络可达组合，也没有把极小概率分枝删掉。

## 6. 为什么这些有限幅度界仍不足以通过原 guard

原 v5 在生成时同时计算理想分布梯度表示。因此仅证明有限 endpoint 和正确reset分枝不够。必须逐可达prefix验证：严格hit/survival质量或原rare-complement修复域、全score有限、direct分枝的条件CDF (q\in(0,1-10^{-12})\)、killed density正、near分枝的全部有限域限制和误差门。主门实际使用grad-enabled入口，不能把这些操作移除后仍称原law。

以下是**粗包络不足的数学反例点**：

\[
x=-10,\ b=1,\ \mu=1,\ \sigma=7/10,\ \delta=1/2,\ Z=8,\ U_{bridge}=1/2.
\]

它落在两模型第三步前已给出的各边际宽区间内；我们没有声称它等于任何真实参数坐标或CPU可达创新。此时d=11、s²=49/200，

\[
Y=-19/2+(14/5)\sqrt2\le-53/10,\quad\eta=b-Y\ge63/10.
\]

所以bridge小于 (e^{-500}<1/2\)，该点确为survivor；\(\eta/s>12\)，不会走near分枝。direct CDF中的u=8，反射标准化变量v≤−36，反射倍率的log小于45。由Mills界

\[
1-\Phi(a)=\int_a^\infty\phi(t)dt
\le a^{-1}\int_a^\infty t\phi(t)dt=\phi(a)/a,
\]

得到 (1-\Phi(8)<2^{-49}\)，反射项小于 (e^{-603}<2^{-800}\)。除以生存概率S≤1只会增大非负条件CDF，故

\[
q>1-2^{-49}-2^{-800}>1-10^{-12}.
\]

末项比较由纯Fraction核验。这保留了survivor条件，没有把被hit重置的endpoint误当可达survivor。结论只是：**当前边际包络无法证明旧 direct guard 总通过**。要认定真实旧law失败，仍需一个完全合法的固定模型/public/seed轨迹；本工作没有生成或发现这样的轨迹。

反过来，有限53bit支持也不能被替换为连续Gaussian尾概率来自动计算失败概率。跨步关联、MT词序列可达性、特定参数坐标和binary64运算都属于后续必要约束。

## 7. 下一层可验证义务

1. **机器算子连接。** 对已核backend验证 tanh/sigmoid范围、LayerNorm reduction/eps、dense absolute error、softplus/exp/log/special-erfc/log_ndtr的域和误差。当前原参数范围已把大多数仿射量限制到几百，正常数学函数输入也有明确范围；仍不能以幅度小替代实现证明。
2. **保留相关性的可达域。** 按固定坐标参数、实际公共输入、三期DAG、hit/survivor谓词以及实际PRNG支撑收紧。near/direct分界与条件CDF守卫必须在同一分枝上核验。若区间不决定符号，应继续分割或明确未闭合；不能标记“安全”，也不能标记“实际失败”。
3. **内部辅助值。** 即使输出mean与文字概率有裕量，原v5的score、implicit transport和near-barrier quadrature仍可能先拒绝；没有把这些从原程序移走。zero更新推理所需的更小计算law可另立profile，但不追溯替换既有门。
4. **测量完成。** codec、原文件读回、目标表积分、文件系统与宿主资源失败是测量abort。不能吞成数值失败原子，也不能以重抽成功替代原创新。

这些义务把剩余问题限定到了具体的旧源码与两组固定值。此前完整主门的观测通过及其条件统计接受保持原结论；本文件既没有撤销它，也没有将其totality前提升级为已证。
