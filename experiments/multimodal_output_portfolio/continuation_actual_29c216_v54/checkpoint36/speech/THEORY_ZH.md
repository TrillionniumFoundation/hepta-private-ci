# 保存词标量差与初态记忆诊断的数学范围

本文只解释冻结旧语音实验并证明新有界诊断的公式。没有运行新界构造器、验证器、递推诊断、模型或原隐式根。下文理想实数结果不自动成为完整 IEEE 实现或网络梯度的误差界。

## 1. 正的 NDU 伴随不能解释零支路

四个实际 continuation 为 y_i=−1/4−MSE_i/2，波形与目标均在 [−1,1]，所以 y∈[−9/4,−1/4]^4。概率 p_i=1/4。设 m=Σp_i y_i，v=Σp_i(y_i−m)^2，s=√(1+v)。固定实数解释为

\[
H(U)=A U+\lambda\log\cosh U=m-\beta(s-1),
\qquad A=\operatorname{exact}(\mathrm{binary64}(1.02)).
\]

β、λ分别取原 binary64 0.1、0.005 的精确有理值。A 特意保持原 Python `1.0+delta*rho` 在进入 Tensor 乘法前已经舍入的词；不悄悄替换成精确有理数 1+ρ。原对 p 使用 softmax(0,0,0,0)，本 profile 的四个词恰为 1/4。

实数隐函数微分给

\[
\alpha_i=\frac{p_i[1-\beta(y_i-m)/s]}{A+\lambda\tanh U}.
\]

均匀四原子宽 2 的值盒有 |y_i−m|≤3/2，0≤v≤1，U≤0，A−λ>0。因此所有 α_i 严格为正，并存在固定正下界 `(1/4)(1−3β/2)/A`。原保存值约为 0.245；当前记录里的小初态梯度不是 `alpha=0` 或概率缺失造成的。这个比较不排除四个网络方向导数在 Σα_i dy_i 中相消。

局部 readout I 是 512 个初态分量的均值。状态 x=1/16+(7/8) sigmoid(z)，则 dI/dz_j=(1/512)(7/8) sigmoid(z_j)(1−sigmoid(z_j))。故保存的 `||dI/dz||₂ / ||dI/dx||₂ / (7/32)` 是各分量 sigmoid 导数相对最大值的 RMS。它约 0.99968 支持“整体未严重饱和”，不是逐分量最小值结论。

## 2. 固定输入的单层理想递推

原 renewal block 在固定帧输入、固定 dt/hit/rate 下为

\[
\begin{pmatrix}b'\\a'\end{pmatrix}
=M\begin{pmatrix}b\\a\end{pmatrix}+r,
\quad M=\begin{pmatrix}d_b&g\\0&d_a\end{pmatrix},
\]

其中 d_b=e^(−3dt/4)，d_a=e^(−(1/2+hit)dt)，

\[
g=\frac3{16}hit\int_0^{dt}e^{-3(dt-s)/4}e^{-(1/2+hit)s}\,ds.
\]

hit∈[0,1]，dt∈[0.05,1]。理想生成矩阵

\[
Q=\begin{pmatrix}-3/4&(3/16)hit\\0&-(1/2+hit)\end{pmatrix}
\]

为 Metzler，行和分别≤−9/16、≤−1/2。因此 `Q 1≤−(1/2)1`，正半群比较给 `M1≤e^(−dt/2)1`，所以

\[
\|M_{N-1}\cdots M_0\|_\infty\le e^{-\sum_t dt_t/2}.
\]

这只是固定输入的同层初态传播。两层实际网络中，第二层输入依赖第一层输出，存在 inter-layer forcing；全网络初态 Jacobian 还包括该路径和 readout。不能将单层界直接当成两层所有参数方向的等号。最粗 dt≥0.05、N≈48–62 只给一个相当粗的上界，不能由它推导已观测 1e−5 范数比。

原代码对小 gap 使用短 Taylor 分支计算 g；上式首先是对应理想函数的恒等式，不是整个机器实现逐位恒等式。`renewal_partial.py` 因而直接接受以后保存的 d_b,g,d_a **机器词**，用精确有理矩阵积记录实际词的组合，不以理想 exp 公式替换它们。

如果每帧外部 stack seed 为 ℓ_t=(ℓ_b,t,ℓ_a,t)，终端递推 bar 由

\[
\bar x_t=M_t^T(\ell_t+\bar x_{t+1}),\qquad\bar x_N=0
\]

给出。这里 ℓ_t 是对完整堆叠状态输出的下游梯度，**尚未经过本层时间递推的回传**。若把已经传播过的 state adjoint 当 ℓ_t，会重复计数。第一层 ℓ_t 必须包括真实第二层及 decoder 的依赖，不能只留下最后 readout。

给定完整词和正确外部 seed，纯有理 recurrence 是该固定系数映射的精确回传；与旧 AD 词的残差仍包含机器乘加/seed 舍入，故不能只据不相等判定旧 AD 错，也不能只据接近声称完整 IEEE 资格。新模块每 channel 最多 64 帧，分子/分母位数帽 16,384；此阶段没有这批完整 rate/seed 输入，也没有调用该函数。

## 3. 原方向门与梯度方向不能混用

对预定单位 d，中央差分测 `g·d`，不是 `||g||₂`。即使 g≠0，d 与它接近正交也可使信号无法分辨。h=2^−10、2^−12 的原 pair 门分别等价斜率 4.096e−9、1.6384e−8，显著高于原 10^−11 量级方向导数。

若未来从原冻结 AD 张量构造 d_new=g/||g||，一阶导为 ||g||。这是一项明确事后选择的方向资格实验；它不恢复原随机方向的分辨率，不代表任意方向都正确，也不提供统计泛化。必须固定新方向/两步长后保存全部正负端点和无更新恢复，不能按结果再选步长或删除失败。本文没有构造该 Tensor 方向或计算新端点。

## 4. 只用原 continuation 词的新标量包围

令 y⁺、y⁻ 是已经保存的两个四原子 binary64 向量，解释为精确有理数。分别计算 m±、v±；`sqrt_outward` 取 K=192，

\[
n=\lfloor2^K\sqrt{1+v}\rfloor,
\quad s\in[n/2^K,(n+1)/2^K],
\]

若平方恰好相等则上端也取 n/2^K。实现用 `isqrt(floor(2^(2K)(1+v)))`；floor 嵌套不会改变整数平方根的 floor。独立 verifier 只查两个平方不等式、dyadic 格点与宽度，不调用 isqrt。

### 4.1 负根的区间不等式

固定 RHS 区间 [R_L,R_U]，H'(u)=A+λtanh u≥A−λ>0。初始盒 [−4,0] 由

`A(−4)+λ(−4)^2/2 ≤ R_L ≤ R_U ≤ 0`

足够保证包含唯一根，因为 0≤logcosh u≤u²/2。若根在 [L,H]⊂[−4,0]，则

\[
U\ge\frac{R_L-\lambda L^2/2}{A},\qquad U\le R_U/A.
\]

把左端向下、右端向上舍入到 Q192，并与原盒相交仍包含根。恰好八次更新，不按结果追加迭代。这是新标量区间计算，不是模型 forward 或原二分求解器重跑。

### 4.2 小差的有理化

避免两个 O(1) 根相减，先用

\[
s_+-s_-=(v_+-v_-)/(s_++s_-).
\]

分母严格正；对固定有符号 Δv，取所有端点商的 min/max 是有效区间。于是

\[
\Delta R=\Delta m-\beta\frac{\Delta v}{s_++s_-}
\]

得到严格有理包围，同时保存四个带符号的 `(y_i⁺−y_i⁻)/4`，以区别 mean 的相消与 risk 差。

两根都落在 [L,H]≤0。对 x≤0，有 x≤tanh x≤x−x³/3：后一个不等式由正半轴 `tanh t≥t−t³/3` 的导数比较和奇性得到。tanh 单调，因此全区间

\[
A+\lambda L\le H'(u)\le A+\lambda(H-H^3/3).
\]

下端经明确门检查为正。均值定理给 ΔU=ΔR/H'(ξ)；取四个分子/正分母端点商得严格 ΔU 区间，再除以精确 2h 得 slope 区间。即使 ΔU=0，该结论也成立。没有在区间里假定 AD 或 finite difference 已相等。

### 4.3 科学界限

该区间包住的是 **以原 y± 机器词作为精确输入的新实数隐式值差**。原机器前向还包含网络/decoder/MSE/mean/variance/sqrt/logcosh/bisection 的各处舍入。没有它们的整体误差界时：

- 原 AD 在区间内，不足以证明网络导数；
- 原 AD 在区间外，也不足以独自定位哪个机器环节错误；
- 新区间排除零，不能覆盖原 `8e−12` 门或将旧 weak 改为 passed。

新任务的可验证信息是保存端点精确 y 变化的符号、四项 mean/risk 的相消和理想标量差，与原 U 机器词差并列。全部新界结果仍待 root 审阅源码后批准执行。

## 5. 有限资源与失败语义

固定两模式×两方向×两步长=8 对；16 个 complete endpoint 必须逐一与原 private artifact pin、U 原词、所有相位索引连接。原完整 PARTIAL 226 条全部读取，合法重复的 `fd_pair_retained` 不得覆盖具体端点。两份输入总 2,333,204 字节；每个输出 JSON≤4 MiB，总完成文件数≤10。每对恰好 2 个 sqrt enclosure、16 次负根界更新；独立 verifier无平方根/根函数。

已固定的输入值盒和 Q192 更新使中间有理数位数有有限上界；平方根前整数约数百位，后续有理商不需要无限精度自适应。固定循环界不保证特定机器必在时间内完成：工作 30 秒、关闭绝对 45 秒、CPU 20/25 秒、AS 256 MiB。工作软超时尽力形成失败RESULT；硬退出不保证RESULT，必须保留此前逐件fsync的REQUEST/pair前缀与外部原process/logs。外部 normal 60 秒仍由 root 派发；没有自动换 key 或重试。`renewal_partial` 是另一个未来输入合同，不由当前 scalar runner 调用，也不混记其操作数。
