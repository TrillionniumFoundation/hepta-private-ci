# HCSN 独立理论审计：连续 reset 源的密度重建与可微范围

日期：2026-12-19，America/New_York。审计基线
`d6bb277d16ff65ca9af6e193a53b8b6387b49552`。本文接续已有理论，新增的是
**Gaussian 历史源的全空间稳定界、无原子二阶重建、以及与 reset cusp 相容的
梯度空间**。不把原仓已证明的仿射 renewal 有限和或连续反馈适定性重复算作新增。

## 1. 已有结果与本次处理的缺口

已逐式阅读 `hcsn_continuation_20261218` 下的 `BLOCKERS_ZH.md`、
`causal_network/CONTINUUM_STATE_ERROR_ZH.md`、
`causal_network/feedback_continuum/{FIRST_PASSAGE_ZH,FEEDBACK_THEORY_ZH,GAUSSIAN_HISTORY_ZH}.md`，
并核对 `affine_renewal/state.py`、原始四通道逆与标签目标学习的理论。

已有 Gaussian 历史表示把活跃密度写成初始自由 Gaussian、负吸收源、正 reset 源。
已有状态误差稿证明：旧矩形释放的 reset 点误差通常为 O(sqrt(h))；补一个末端
Dirac 半权只能改善弱观测，仍有一阶总变差障碍。本稿对这些结果没有异议。

这里改变**重建方法**：把源率与出生位置在时间格内连续插值，积分完整 Gaussian
源；不在格端注入点质量，也不把 Dirac 当作有限密度。它是新观测/重建算子，
没有更改冻结的 streaming、causal 或 Torch 状态递推。

He–Xiong 正式原文核对至式 (5)、(8)–(12)、附录 (A7)。其中首次通过风险与
股权价值不是两条现成的再生动力学；原模型违约终止。原仓已经正确区分这点。
原文来源：[Journal of Finance 2012 正式 PDF](https://www.princeton.edu/~wxiong/papers/rollover.pdf)。
EventProp 已处理硬阈值 SNN 的几乎处处精确梯度，因此“可以 BP”本身不是
HCSN 独有优势：[Wunderlich–Pehle, 2021](https://www.nature.com/articles/s41598-021-91786-z)。

## 2. 一个通用连续源

固定 L>0、sigma>0、mu 为实数。令 J 为 [0,L] 上有界源率，c 为绝对出生位置，
满足 Lipschitz 常数不超过 v。定义全实线源密度

\[
S[J,c](y)=\int_0^L J(s)q_\sigma(L-s,y-c(s)-\mu(L-s))\,ds,
\quad q_\sigma(t,z)=\frac{e^{-z^2/(2\sigma^2t)}}{\sigma\sqrt{2\pi t}}.
\tag{1}
\]

有界 J 足以使积分在每个 y 绝对收敛；若 J 非负则源密度非负。源可以有任意
总质量，单独的 (1) 不是已经归一化的神经元概率分布。HCSN 吸收源取 L=T、
c(s)=b(s)；reset 源取 L=T-r、c(s)=b(s+r)+xr。最终由初始密度减吸收源再加
reset 源得到活跃密度。后者的非负性依赖正确的 J 与 b，而非三项分别非负。

令 c_sigma=(sigma sqrt(2 pi))^(-1)，M=v+|mu|，并定义

\[
B_0=2c_\sigma\sqrt L,
\qquad B_1=e^{M^2L/(2\sigma^2)}\frac{c_\sigma}{\sigma^2}
\left(2\sigma\sqrt\pi+2M\sqrt L\right).
\tag{2}
\]

### 引理：沿任意有界速度源曲线的积分导数有统一上界

\[
\sup_{y\in\mathbb R}\int_0^L
|\partial_yq_\sigma(\tau,y-c(L-\tau)-\mu\tau)|d\tau\le B_1.
\tag{3}
\]

证明：写 z=y-c(L)，e(tau)=c(L)-c(L-tau)-mu tau，故 |e(tau)|<=M tau。
利用 (z+e)^2>=z^2/2-e^2，积分核至多

\[
e^{M^2L/(2\sigma^2)}\frac{c_\sigma}{\sigma^2}
\left(|z|\tau^{-3/2}+M\tau^{-1/2}\right)
e^{-z^2/(4\sigma^2\tau)}.
\]

第一项的积分在 z 非零时至多 2 sigma sqrt(pi)，在 z=0 时等于零；第二项
至多 2M sqrt(L)。故 (3) 对所有 y、所有上述 Lipschitz 曲线成立。没有把
`sup_y` 先送入积分而产生不可积的 1/tau 上界。常数可能非常保守或数值溢出；
这不是已测条件数，也不是小扩散下的均匀界。

## 3. 密度和 L1 稳定性

对 J、J_tilde 有界，c、c_tilde 的速度均不超过 v，令
epsilon_J=||J-J_tilde||_infty，epsilon_c=||c-c_tilde||_infty。则

\[
\boxed{\|S[J,c]-S[\widetilde J,\widetilde c]\|_\infty
\le B_0\epsilon_J+B_1\|\widetilde J\|_\infty\epsilon_c.}
\tag{4}
\]

证明先分离 J 的变化。该部分由 q<=c_sigma tau^(-1/2) 给出 B0。
另一部分对 c_lambda=(1-lambda)c+lambda c_tilde 用微积分基本定理，再交换
lambda 与时间的绝对积分。每条 c_lambda 仍为同一速度界的 Lipschitz 曲线，
所以 (3) 适用；其终端位置也随 lambda 变化，但上界对 z、y 统一，不能把
终端位置固定不动。这证明对任意允许的两条曲线都成立，而非仅仿射曲线。

全实线 Gaussian 的空间积分为一，且
||partial_y q_sigma(t,.)||_1=sqrt(2/pi)/(sigma sqrt(t))，因此同样有

\[
\boxed{\|S[J,c]-S[\widetilde J,\widetilde c]\|_1
\le L\epsilon_J+
\frac{2\sqrt{2L/\pi}}\sigma\|\widetilde J\|_\infty\epsilon_c.}
\tag{5}
\]

它还控制任意可测子集上的源质量误差。这里 L1 指绝对密度积分；若采用概率
文献中含 1/2 的 TV 约定，应相应换算，不混用常数。

## 4. 无原子的二阶重建

设 J,c 属于 C2[0,L]，用包含 0,L 的任意网格作连续分段线性插值 J_h,c_h，
最大格长 h。两者的插值误差分别至多 h^2||J''||_infty/8 与
h^2||c''||_infty/8；c_h 的速度不超过 ||c'||_infty，且
||J_h||_infty<=||J||_infty。于是

\[
\boxed{\|S[J,c]-S[J_h,c_h]\|_\infty
\le\frac{h^2}{8}\left(B_0\|J''\|_\infty+
B_1\|J\|_\infty\|c''\|_\infty\right).}
\tag{6}
\]

把 B0、B1 换成 (5) 的常数得到全实线 L1 的同阶结论。该界包括
y=c(L) 的 reset 点，不要求查询点离开 cusp。由于整个源为 Lebesgue 密度，
不存在旧半权原子造成的 TV 一阶障碍。

如果输入节点本身有误差 e_J、e_c，且插值后仍保持共同速度界，把其误差加入
(4)、(5) 即可。这给出重建误差的明确组合规则；**没有替代计算 J、b 的反馈
求解器误差证明**。只知 b 属于 C1 时不能直接使用 ||b''||；Lipschitz 源率与
出生位置只能从 (4) 保证对应的 O(h) 插值误差。有限空间、warm state 和物理
参数变化仍须另行处理。

### 每格如何积分

在一格内，改用 age=tau=L-s，J_h=A+B tau，Gaussian 自变量为 z+d tau。
取 tau=u^2 后，该格积分为

\[
\frac{2}{\sigma\sqrt{2\pi}}\int_{\sqrt{\tau_0}}^{\sqrt{\tau_1}}
(A+Bu^2)\exp\left[-\frac{(z+du^2)^2}{2\sigma^2u^2}\right]du.
\tag{7}
\]

z=0 时 u=0 的极限为 2A/(sigma sqrt(2pi))；z 非零时为零，奇因子已经消失。
公式也可用 erfc 原函数闭式积分。当前参考实现为 (7) 的自适应求积，逐格返回
数值误差估计；(6) 的纯插值界需要再加实际求积误差。QUADPACK/quad_vec 的
误差估计不被当作严格区间界。程序在 |z|/sigma 的局部尺度加分点，以防很近的
reset 查询被普通求积漏采。

固定 r 不必取 h 的整数倍；reset 源使用自己的 [0,T-r] 网格，或使用原网格
与平移网格的并集。不能把物理不应期四舍五入。当前资格包含非整数比例的 r。

## 5. cusp 保留：值二阶不等于点值梯度存在

最简单的 J=1、c=0、mu=0 给出

\[
S(y)=\frac{\sqrt{2L/\pi}}\sigma e^{-y^2/(2\sigma^2L)}
-\frac{|y|}{\sigma^2}\operatorname{erfc}
\left(\frac{|y|}{\sigma\sqrt{2L}}\right).
\tag{8}
\]

故 S'(0+)=-1/sigma^2，S'(0-)=1/sigma^2。对一般 C1 源率和 C2 源位置，
同一个局部展开给出 reset 处导数跳跃

\[
\partial_yS(c(L)+)-\partial_yS(c(L)-)=-2J(L)/\sigma^2.
\tag{9}
\]

原 HCSN 密度的其他项在内部 reset 点没有相同的短年龄源奇性，因此跳跃保留。
移动 c(L) 会移动 cusp；在该位置使用中心差分得到零，不能证明两侧导数相同。
密度平移通常不在 L_infty 中 Fréchet 可微。本文没有暴露 reset 点的点值
参数 VJP，也不对全空间密度梯度声称二阶。

## 6. L1 可微性和适合训练的弱观测

固定 L,mu,sigma。若 theta 到 (J,c) 在 C[0,L] 中为 C1，且局部有界，则
theta 到 S 在 L1(R) 中为 C1，其方向导数为

\[
DS[\dot J,\dot c](y)=\int_0^L
\left[\dot J(s)q_\sigma(\tau,y-c(s)-\mu\tau)
-J(s)\dot c(s)\partial_yq_\sigma(\tau,y-c(s)-\mu\tau)\right]ds.
\tag{10}
\]

证明使用 q 的 L1 平移可微性。差商由常数乘 ||partial_y q||_1 控制，其时间
积分有限；导数连续性也由 L1 平移连续性及同一可积控制得到。这里不需要在
reset 点作非法的点态极限交换。因此每个固定有界可测观测 phi 的积分均可求导。

若进一步 phi 属于 C_b2，弱观测可写成

\[
O_\phi=\int_0^LJ(s)E[\phi(c(s)+\mu\tau+\sigma\sqrt\tau Z)]ds,
\]
\[
\dot O_\phi=\int_0^L\left\{\dot J E[\phi]+J\dot c E[\phi']\right\}ds.
\tag{11}
\]

J,c 及方向 dot J,dot c 均 C2 时，对它们分别线性插值可给 (11) 的值与方向
导数 O(h^2)：展开两表达式之差，分别用 ||phi||、||phi'||、||phi''|| 控制
核均值及其平移，余项至多 L 乘各插值误差的有界线性组合。没有逆平方根
导数损失。当前程序以有界光滑 cosine 观测核验此结论；未把它未经扩展地
套在所有 Call/Put、移动积分边界或不连续任务损失上。

## 7. 资格与后续工作

`qualify_reset_source.py` 在新目录先写固定协议和源码摘要，再运行全部记录。
仿射完整密度对照原仓独立正 cohort 闭式解；非仿射合成源对照 60 位 mpmath
直接积分；保存各层网格所有查询值、误差、质量与负值。另保留旧矩形 reset
半阶对照、cusp 双侧差商和弱观测导数检查。没有只保留最有利查询或迭代。

首轮在保存最后一项时遇到 NumPy 布尔值的 JSON 序列化错误；已完成的四组原始
结果及 failure.json 保留在 run_v1。仅修复该布尔值转换后，完整方案重新执行于
run_v2。实际结果和是否达到门限以 `reset_results/run_v2/summary.json` 为准。合成非仿射
源并非已求解的内生反馈网络。这个重建原型消除了特定源注入误差，却没有关闭
一般反馈 J/b 的时间离散、任意 warm state、全网络训练成本、GPU/HIA 浮点 ABI
或全模态质量优势。上述剩余问题与本次已证明的源算子稳定性应分别记录。
