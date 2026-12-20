# Signed Q16 / Q32 逆根与精确两结果 CE 规范

## 0. 这是规范，不是已执行的 native 核

本文件是 signed_ndu_interval_extension_v1 的静态整数设计。没有生成或运行新的 HIA Core、Fraction oracle、原生目标或功能测试。原 hia_q16_exact_core_static_v1 的输入、14 个案例、目标和原回执全部保留。

这里固定项目 profile：
alpha=1/4，beta=1，eta=1/8，h=1/8，
F(y)=9y/8+y³/64。
它不同于旧两结果 HIA 原型 F_old(y)=9y/8+y³/32。后者使用的 36/32 系数和 8192 余数换算不能拿来表示本项目 72/64 的逆多项式。

本节先给一般精确有理逆根，再给 Q16 两结果、零内部 rate 的无溢出商余数实现。可选确定 rate 的加入在第 6 节独立说明。

## 1. 精确逆根接口

输入：

- 整数精度 m≥1、Q=2^m。
- 精确有理 RHS z，已证明 F(-1)≤z≤F(1)，即 -73/64≤z≤73/64。
- 输出整数 k=floor(Q F^{-1}(z))，范围 [-Q,Q]。
- 同时保存 grid_exact=[F(k/Q)=z]，以及相邻格点比较证书；k=Q 时只需等号终点证书。

精确规范为

\[
F(k/Q)\le z<F((k+1)/Q)
\]

（k=Q 的合法情形只有 z=F(1)）。所以 0≤F^{-1}(z)-k/Q<1/Q。这个 lower bound 对负数同样成立。

任意精确 rational RHS 都可用任意精度整数交叉相乘验证：
Q F(k/Q)=(72Q²k+k³)/(64Q²)。
交叉相乘只在 arbitrary-precision 参考中允许；本节 Q16 u64 路线避免形成巨大交叉乘积。

区间 RHS=[z_lo,z_hi] 的包围为
[floor(Qg(z_lo))/Q,ceil(Qg(z_hi))/Q]，
其中 ceil 由 floor 和精确格点标志组成。若要继承旧 Q80 正值核在格点也保存严格右端点的历史约定，应走旧核，不用新的紧包围替换旧输出字节。

## 2. 奇函数与固定 16 次 greedy

先处理 |z|。若 |z|=F(1)，正根格点为 Q，精确；若 |z|<F(1)，正根严格小于 1，16-bit Q16 greedy 可从 n=0 开始依次尝试 bits 15,…,0：

- trial=n+2^bit。
- 精确比较 F(trial/Q)≤|z|。
- 成立才将 n 更新为 trial。

单调性保证结束时 n=floor(Qg(|z|))，即 [0,Q-1] 内最大可接受整数。这个过程是无循环展开的 16 个比较步骤也可以是有明确上限的参考循环；其数学定义不证明某个实际 compiler 的控制流 lowering。

随后做一次格点等号判定。正 z 返回 n。负 z 的返回值为 -n（等号成立）或 -(n+1)（非格点）。z=0 统一返回 0。

若实现希望固定比较次数，可对 |z|=F(1) 仍执行相同 16 次内部比较，再由已证明的端点等号返回 Q；如果选择端点提前退出，则应诚实记录较少调用，不能为满足旧计数伪造比较。新的运行合同必须预先选定其一，不能沿用旧 14 例的实际计数声明。

相邻格点验收可能需要评估 k+1=Q；它仍在下文的多项式范围内。符号取反不允许使用负正根 floor 作为 lower。主文的 p=Q/2、A=-1、B=0 给出严格反例：正确下界整数 -1，朴素取负为 0。

## 3. Q16 两结果的输入表示与直接溢出

令 Q=65536，输入 p 为 [0,Q] 内整数，A、B 为 [-Q,Q] 内整数，实际值为 A/Q、B/Q，概率为 p/Q、(Q-p)/Q。p 需要至少 u32；A、B 需要 signed 类型，不能继续当 u32，也不能使用 i16。所有边界检查必须先通过真实控制流完成，再计算依赖它们的减法、乘法。

定义

\[
S=pA+(Q-p)B,\quad
N=p(Q-p)(A-B)^2,\quad
D_0=4Q^3=2^{50}.
\]

则精确

\[
Q\,CE=\frac SQ-\frac N{D_0}.
\]

|S|≤Q²=2^32；用 signed 64-bit 有余量。虽然差 A-B 在 signed 32-bit 内，但平方前必须提升为足够宽的类型。用有范围证明的 signed 差或 signed max/min 后转成非负幅度，不能在 eager unsigned 分支里先算可能为负的 A-B。

关键边界：

\[
p(Q-p)\le Q^2/4,\qquad (A-B)^2\le4Q^2,\qquad N\le Q^4=2^{64}.
\]

在 p=Q/2、A=Q、B=-Q 处取等号。2^64 超过 u64 最大值 2^64-1，所以旧正值核的单次 N 乘法不能复用。这里必须分拆，而不是以 checked overflow 拒绝一个合法 signed 输入。

## 4. 不形成 N 的精确 quotient / remainder

设 P=p(Q-p)，B2=(A-B)^2。先作

\[
B2=b_0+Qb_1,\quad0\le b_0<Q,
\]
\[
T=P b_1=t_0+(4Q^2)t_1,\quad0\le t_0<4Q^2,
\]
\[
R=Q t_0+P b_0.
\]

于是

\[
N=D_0t_1+R,\quad
q_N=t_1+\lfloor R/D_0\rfloor,\quad
n_N=R\bmod D_0,
\]
满足 N=q_N D_0+n_N、0≤n_N<D_0，整个过程从未计算 N。

逐项中间上界：

| 项 | 已证明范围 |
|---|---|
| P | 0≤P≤2^30 |
| B2 | 0≤B2≤2^34 |
| b0 | 0≤b0<2^16 |
| b1 | 0≤b1≤2^18 |
| T | 0≤T≤2^48 |
| t0 | 0≤t0<2^34 |
| P*b0 | <2^46 |
| Q*t0 | <2^50 |
| R | <2^50+2^46<2^51 |
| qN | 0≤qN≤Q/4，由精确恒等式和 N/D0≤Q/4 |
| nN | 0≤nN<D0=2^50 |

所有实际乘法和加法都在 u64 内。上界 N=2^64 的案例给出 qN=Q/4、nN=0，仍可精确表示。

本恒等式及这些中间上界已收到同行纸面代数核对。该意见不包含 HIA schema、具体 lowering、全域 native verifier 或执行结果。

## 5. 有符号 Euclidean 除法与 CE pair

对 signed S 使用 Euclidean 表示

\[
S=mQ+r,\quad0\le r<Q.
\]

不要假定宿主语言对负数的 div/rem 一定按 floor。可用 |S| 的非负商余数 a,b 建立可移植规则：

- S≥0：m=a，r=b。
- S<0 且 b=0：m=-a，r=0。
- S<0 且 b>0：m=-a-1，r=Q-b。

这里 |S|≤2^32，绝不会触及 i64 最小值取绝对值的问题。

令 t=4Q²r，0≤t<D0，borrow=1[t<nN]。精确 CE pair 为

\[
C_{\rm floor}=m-q_N-borrow,
\]
\[
C_{\rm rem}=
\begin{cases}
t-n_N,&t\ge n_N,\\
D_0-(n_N-t),&t<n_N.
\end{cases}
\]

于是 Q CE=C_floor+C_rem/D0，0≤C_rem<D0。C_floor 的减法必须使用 signed 表示；旧非负 payoff 的 m≥q+borrow 论证不再适用。主文的 CE∈[-1,1] 保证 -Q≤C_floor≤Q，因此这些 signed 运算安全。

如果 select 是 eager，先算 diff=max(t,nN)-min(t,nN)，再在 diff 与 D0-diff 中选，两个预计算都安全；不要同时预计算一个负的 unsigned 差。

为了复用正半轴 greedy，把 signed pair 转为绝对值 pair：

- C_floor≥0：不变。
- C_floor<0、C_rem=0：(-C_floor,0)。
- C_floor<0、C_rem>0：(-C_floor-1,D0-C_rem)。

然后按第 2 节做精确逆根并恢复 floor 所需符号。不能只取 C_floor 的绝对值而忽略 remainder。

## 6. 可选 Q16 确定 rate

如果新接口还接收 rate=R_int/Q，固定 h=1/8，则 Q*h*rate=R_int/8。统一不变性区间对应 |R_int|≤9Q/8=73728。

以 Euclidean 方式写 R_int=8r_floor+r_rem，0≤r_rem<8。把 r_floor 加到 C_floor，把 r_rem*(D0/8) 加到 C_rem，执行一次 carry 归一化即可。两个 remainder 相加小于 2D0<2^51，signed floor 仍在 [-73Q/64,73Q/64]；边界是 ±74752。

这样精确保留负 rate 和 terminal fee。没有把负 rate 截断；没有将同一 fee 扣两遍。本段仅定义确定节点 rate，未定义随机 edge rate。

这是一种统一域输入模式。若允许超出统一 rate 区间而依靠具体实际 RHS 仍合法的输入，应另给整数范围证明；本文件不把这个额外模式偷偷纳入已给 u64 上界。

## 7. 精确逆多项式的商余数比较

对 k∈[-Q,Q]，

\[
QF(k/Q)=\frac{P_k}{D_U},\qquad
P_k=72Q^2k+k^3,\quad D_U=64Q^2=2^{38}.
\]

|P_k|≤73Q³<2^55，signed 64-bit 足够。可先取 |k|、在 unsigned 中算幅度并再恢复符号；或逐项使用已证界的 signed 算术。若使用 signed polynomial 的 Euclidean 分解，

\[
P_k=f D_U+e,\quad 0\le e<D_U,
\]

则余数 e*(D0/DU)=e*4096<D0。因此只需 lexicographic 比较

\[
(f,\ 4096e)\ \le_{\rm lex}\ (C_{\rm floor},C_{\rm rem}).
\]

这等价于 F(k/Q)≤CE，且不形成 P_k*D0 或 N。确定 rate 模式只替换右侧为第 6 节归一化后的 pair，左侧不变。

g 严格递增及最后两格点证书证明返回值是原精确 signed NDU 的 floor，而不是某个先 floor 均值、再 ceil 方差的替代算子。因此该离散输出在 alpha=1/4、共同 [-1,1] 上也逐 payoff 单调；floor 本身单调。

## 8. Q16 与 Q32 的误差和存储边界

对精确输入 law，Q16 返回 k/Q 是原 U 的下界且误差<2^-16。Q32 同样有理规范给出误差<2^-32，但其单字实现完全不同：

| 对象 | Q16 | Q32 |
|---|---|---|
| payoff raw 范围 | ±2^16，可用 i32 | ±2^32，至少 i64 |
| 概率 raw 最大值 Q | u32 可容纳 | u32 不可容纳 2^32，至少 u64 |
| 两结果直接 variance 分子 N | 最大 2^64，u64 不可直接容纳 | 最大 2^128，需要至少 129 个无符号位 |
| 逆多项式绝对值 | <2^55，i64 足够 | <2^103，需要宽整数/多 limb |
| 上文 Q16 分拆 | 已给逐项 u64 界 | 不可不加证明直接复用 |

因此 Q32 初版应使用 stdlib 任意精度整数/Fraction 参考，或另外证明并实现 checked 多 limb。没有新依赖不等于能在一个 u64 中完成所有乘法。Q80 严格区间端点同理需要任意精度或多 limb。

payoff 先行 RNE 与逆根 floor 是两个误差源。对同一精确 p、r，输入 Qm RNE 误差≤1/(2Q) 经单层传递至多 8/(18Q)，再加逆根 floor 的 <1/Q。若还量化概率或 rate，主文的独立误差项需相加；不能把该数写成实际 codec、F32 policy 和冷加载全链的总误差。

## 9. 后继必须验收的分离层次

1. 数学整数恒等式和范围证明：本文件提供。
2. 新 signed Core 的真实 schema、branch、cast、checked 算术：尚未写入/验证。
3. 独立 Fraction oracle：必须直接使用中心方差和 F(k/Q) 两侧判据，不能重用同一 quotient/remainder 实现作为自己的 oracle。
4. 有限原生案例与非法输入 guard：必须在新合同中执行并保留原始回执。
5. 全域 native lowering/refinement：不能由有限案例推得。旧 verifier 的已知适用范围与完整核所需操作数不同；没有扩大它的证明范围。
6. 多结果递归：本两结果 CE 不可通过任意 pair fold 代表一般多结果 CE。完整多结果均值/方差和公共分组应独立聚合。

本包没有启动上述后继项目，也没有更改旧有效 14 例菜单。负失败原值、原 positive profile 身份和原全部历史分数保持可追溯。
