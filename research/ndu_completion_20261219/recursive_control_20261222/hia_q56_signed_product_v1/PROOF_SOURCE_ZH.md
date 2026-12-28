# Q32×Q24→Q56：HIA 有符号 64×64→128 标量叶算子

状态：源码与全域整数证明；0 candidate verification、emit、evaluate、native、reference execution、adopt。当前候选不是浮点 Head VJP，也没有继承旧 K256/181 或其他数值资格。

## 1. 精确外部问题与 ABI

SOURCE_PROGRAM.json 是 hepta.hia.program.v9 Core，显式 exports 为 q56_product_lo、q56_product_hi。两者都接收 (a_bits:u64,b_bits:u64)，各返回一个 u64。输入是原 i64 的二补码位图，不是将负值裁成0或缩窄。两次调用必须绑定同一原始输入对和同一已冻结源/ELF；完整结果须同时具备 lo、hi 后才能组装。缺任一结果、trap、未知或身份不合均不得发表部分128位值。

两个结果组装为
\[
 U_{128}=\mathrm{lo}+2^{64}\mathrm{hi},\quad
 P=\begin{cases}U_{128},&\mathrm{hi}<2^{63},\\
 U_{128}-2^{128},&\mathrm{hi}\ge2^{63}.
 \end{cases}
\]
P 恰为两个有符号 i64 输入的数学乘积。没有 foreign buffer、指针、额外多结果 ABI、循环、call、float 或未声明的 memory effect。

原仿射 VJP 的 seed 是 Q32 raw，point 是 Q24 raw，因此精确实乘积为 P/2^56；本叶算子不舍入、不clip、不累加，也不更改原参数域。i64×i64 的乘积总在有符号 i128 可表示域内，因最大绝对值至多2^126。

## 2. 无符号乘积的32位拆分

令 B=2^32，0≤a,b<B²，a=a0+B a1，b=b0+B b1，每个 digit 在[0,B−1]。取
\[
 p00=a0b0,\quad c00=\lfloor p00/B\rfloor,\quad l0=p00\bmod B,
\]
\[
 t10=a1b0+c00,\quad w1=t10\bmod B,\quad c10=\lfloor t10/B\rfloor,
\]
\[
 t01=a0b1+w1,\quad m=t01\bmod B,\quad c01=\lfloor t01/B\rfloor,
\]
\[
 H=a1b1+c10+c01,\quad L=l0+Bm.
\]
展开得到精确整数恒等式 ab=L+B²H。低词在源码中由两个不重叠位段 bit.or 构造；没有先令 checked a*b 溢出再取低位。高词采用四个显式checked digit乘法及checked加法；其完整界如下。

|中间项|统一整数上界|
|---|---|
|任意32位digit乘积|B²−2B+1|
|c00|B−2|
|t10|B²−B−1|
|c10|B−2|
|w1、m、l0|B−1|
|t01|B²−B|
|c01|B−1|
|a1b1+c10|B²−B−1|
|H|B²−2|
|mB|B²−B|
|L|B²−1|

每个乘法的两个输入≤B−1；每个加法按上表逐步检查，没有依赖最终消去来掩盖中间溢出。所有 checked 中间量均在 u64，不能把它们误当 i64：H 可以超过2^63−1。两个固定右移量32、63均小于64；左移 m<<32 由于 m≤B−1而不丢位。源码保留必需的 trap effect，即使在合法 typed 输入下本证明显示该trap不可达。数学证明不替代真实 Core admission 或后端资格。

源码17-op低词、28-op高词各自完整计算；没有调用共享 helper，避免引入未准入的 tuple/foreign返回或多函数内部调用证明假设。

## 3. 有符号高词修正

设 s_a=floor(a/2^63)、s_b=floor(b/2^63)，均为0或1。原有符号值为 A=a−s_aB²、C=b−s_bB²。因此
\[
 AC=ab-B²(s_ab+s_ba)+s_as_bB^4.
\]
取模 B^4=2^128，低词仍是 L，高词为
\[
 H_s=(H-s_ab-s_ba)\bmod2^{64}.
\]
SOURCE_PROGRAM 的两处 int.sub.wrap 正是这一模减法；不是把有可能下溢的 int.sub.checked 冒称可用。int.shr.checked 的对象是 u64，故 sign 位来自逻辑右移，不能用有符号算术右移得到全1掩码后误作0/1。

独立参考中的模减不借任意精度负数来假装checked无溢出：对0≤x,y≤U=2^64−1，若x≥y返回x−y；否则按 (U−y)+x+1 逐次checked加法。因x<y，后一路中间最大U，结果等于2^64+x−y。Core 使用真实显式wrap opcode，参考给出它的独立有界实现。

整数 AC 位于 i128 范围，所以其模2^128位图加上外部有符号解码唯一还原 AC。INT64_MIN 不需要先取有符号 abs 或 negate；这避免了 −INT64_MIN 的 i64 溢出。

## 4. 原仿射 VJP 门不变

依据完整父包 c609d30010cb1f2ff6b4b01360f72aa76c334b87（417006B / 4e013ff3701e6fbd2ec424810a470eedf926a6c78428c1b4b75c603718612536），本接点来自：
- riccati_affine_vjp.rs：13574B / 9519815bc2fb73c0808272b5ae1a830642c0fe30ccc87c5fc3a631146b70f726；
- riccati_affine_vjp_kernel.rs：3737B / 696cb746d23c909803b4378fad56391a720ffcc436c4be7dad521776f3bcae1a。

原 seed 满足 −2^48≤lower≤upper≤2^48；点值 input/weight 的绝对值严格小于8·2^24=2^27，bias derivative 的点为2^24。单乘积绝对值严格小于2^75，bias乘积至多2^72。输入cotangent按原row顺序checked累加，不能改变顺序、截断低词、独立量化每项或用wrapping和替代原i128 checked和。

将区间seed乘同一个point时，必须分别算两端完整有符号128位积，再按有符号数值取min/max；负point会交换端点。原可选 outward_q32 用 div_euclid(2^24) 作下界floor，上界加非零余数得到ceil，再检查±2^48。它不属于本叶实现，原代码与门继续保留。

原前向 affine replay 使用 /Q24 朝零截断；本叶是冻结 residual 连续扩展的乘积，不重写前向为RNE，也不对残差或离散门求导。原shape、参数/输入/seed digest、generation、native范围、uncertainty边界、同Episode账户预费与checkpoint必须原样接合。全i64叶的数学域更宽，并不扩大真实接入的seed/参数域；尚未修改这些Rust源或接入owner。

## 5. 当前安装支持与未取得的资格

已完整读回并核SHA：
- manifest：17930B / e9525cc95adda2b6a3600f56c1f710dad75708733dfd114104622cf754a68e53；
- backend：2637B / 18cdaa12f5fec3c6068fba5ee203b800fa9b6032a997038638e7c06d2b2f2b76；
- Core doc：6934B / 3fd6e880812e0367aa8a4868c35f078ffdd3c94e451a380b04e7918f8af3bd94；
- language registry：67748B / 91801442f1ebe39842f378a18dcee5520a31ccf360530ab5e5fbd68f37e65c41；
- assembly grammar：14346B / 1937aeedd44c8d5270f49d3b68bd27f0685310cf3d9d3f452e7bca0a796f761d。

catalog=e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9。当前direct Linux x86-64 backend列54项opcode，允许本候选的整数/布尔指令、单次scalar result和显式exports。程序常量仅0、32、63、4294967295，JSON中均精确；a/b及返回词必须无损u64传输，不能经过不安全Number。

registry明确 program可选exports、function/block/instruction完整字段与type/effect规则。候选按Core JSON精确书写；文档兼容不等于已验证。registry中scalar-call机器证明的受限ops清单不含本候选checked mul/shift，且该单export/call范围与本双export主体不同；原单函数profile也不能覆盖这个完整双出口主体。本轮没有取得该主体的独立native refinement；不会删required claim、改profile或借旧181来宣称已证明机器码。

原生后端不含f32/f64；此叶是精确整数运算，不使浮点Head VJP、全部工具链或全模型训练变为HIA原生。frontend/worker的hosted-Python身份照实保留。源码、独立数学参考、Core admission、真实emit/link、finite原生差分、可用的独立证明及采用权限必须分别记录。

## 6. 下一唯一参考与后续实际门

另附未执行的 bounded exact BigInt参考源码。模型端只用逐步checked u64、32位digit和显式模减；oracle独立用完整有符号BigInt乘积，并检查完整lo/hi/符号解码。含全word边界、原Q32/Q24合法边界、区间端点交换和错误符号/错误合并carry的反例。源码与工作上界先交Root审核；本稿没有新的数值PASS。

未来HIA真实门应冻结相同的全部输入、两个export、Core/ELF与ABI；保留每个原返回词、状态和失败前缀。两次调用只算两次实际scalar调用，不能包装成一次多结果ABI，更不能把原结构费率冒为物理时间。先完成原门资格，再讨论在原private episode account内替换单项乘法；本源码包不自动修改费用、source selector、Rust实现、安装或模型。
