# 同一 harmonic 系数和正值域内，递归 properness 仍可能失效

本页补充 RECURSIVE_PROPERNESS_AND_CALIBRATION.zh-CN.md 的第二个反例。它保留当前 recursive bridge 声明的 i=1/4、β=3/4、G∈[1,2]，说明失效并不是因为前一例使用了不同的偏好系数或不兼容的终端正值域。

这仍是一个完整可手算的有限概率模型。它不导入或执行 Hepta，不替换当前 public observer，也不修改 7935 bridge、7a3 temporal 或 acb4 action-CV。

## 已声明的时间与信息

在时刻 0 承诺生成概率 p，外部真实目标为 Y∼Bernoulli(3/4)。随后生成 Z₁,Z₂∼Bernoulli(p)，两个粒子相互独立，也与 Y 独立。

F₀ 没有目标信息；F₁ 只揭示 Z₁,Z₂；F₂ 才揭示 Y。不存在提前观察目标、固定目标代替条件律、共享子stream 或复制粒子。

取二元单位核的 proper U-stat

\[
\widehat S=
\mathbf1\{Z_1=Z_2\}
-\mathbf1\{Z_1=Y\}
-\mathbf1\{Z_2=Y\},
\qquad
G=\frac4{3+\widehat S}.
\]

Ŝ 只取 −1 和 1，故 G 只取 2 和 1。单层 inverse 风险为

\[
R_{\rm flat}(p)=E[1/G]
=\frac14\left(\frac72-3p+2p^2\right).
\]

它严格 proper，唯一最优 p=3/4。

## 两层都使用当前 g

使用

\[
g(z)=\frac{z}{3/4+z/4},\quad
W_1=g(E[1/G\mid Z_1,Z_2]),\quad
W_0=g(EW_1).
\]

四个生成 pair 的中间 inverse 值分别为

\[
W_1(00)=\frac{28}{31},\quad
W_1(01)=W_1(10)=\frac47,\quad
W_1(11)=\frac{20}{29}.
\]

令 a=28/31、b=4/7、d=20/29。根外层 g 严格递增，因此最小化 W₀ 等价最小化严格凸二次式

\[
Q_0(p)=a(1-p)^2+2bp(1-p)+dp^2.
\]

二次项 a−2b+d=2832/6293>0。唯一全局最优为

\[
p^*=\frac{a-b}{a-2b+d}=\frac{87}{118}\ne\frac34.
\]

精确数值如下。

| 报告 | 根前 continuation Q₀ | 递归 inverse W₀ | 原 flat proper inverse |
|---|---:|---:|---:|
| 真实 p=3/4 | 4145/6293 | 4145/5756 | 19/32 |
| 递归最优 p=87/118 | 272/413 | 1088/1511 | 16537/27848 |

递归目标改善

\[
W_0(3/4)-W_0(p^*)=\frac{567}{8697316}>0,
\]

而原 proper 风险变差

\[
R_{\rm flat}(p^*)-R_{\rm flat}(3/4)=\frac9{111392}>0.
\]

所有量都使用精确条件期望；没有 finite-L 截断、Monte Carlo 偏差、浮点误差或学习误差。这是不同目标的真实最优点不同。

## 对实现的含义与证据

正值域通过、相同偏好系数、完整条件核与独立粒子都是必要的实现约束，但它们不自动保证校准。若基础模型需要保持真实条件联合分布，应把正确层次的 proper risk 保留为独立目标或显式约束，并对基线校准与约束可行性分别给证据。

独立脚本 portfolio_math/verify_recursive_properness_current_profile_v1.py 用 Fraction 枚举 8 个 pair／target 项，重建全部条件值和二次多项式，解析验证唯一全局最优。实际回执为 portfolio_math/RECURSIVE_PROPERNESS_CURRENT_PROFILE_EXACT_V1.json。零 Torch、零神经、零随机抽样、零 optimizer；它不证明实际 Hepta 模型已经发生同样的偏移。
