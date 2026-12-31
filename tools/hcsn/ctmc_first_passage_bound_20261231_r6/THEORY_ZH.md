# 半线离散首达根、正更新核与有限时间空间误差

## 0. 结论和范围

本文件是固定常系数 CTMC 的纯证明补充，没有新网格、参考、Gaussian、金融、轨道或优化运行。它不改变 [R5 原唯一面板](../state_generator_20261230_r5/RESULTS_ZH.md) 的 36 点结果和门。

可以用半线 birth–death 的解析首达 Laplace 根，将空间离散误差写成一个有限频段的明确积分，加显式高频尾界。正更新核随后传播到真实 reset / 确定不应期的累计事件量；上边界截断有独立的一次费用。本文也给出可以直接处理完整累计量的 Laplace 形式，以避免逐次首达三角界过松。

但“所有正状态、从 0 起所有时间都满足原 0.02 / 0.01 误差门”有明确反例，不能继续当作尚待补齐的空白证明。有效合同须规定初始状态域、时间域或初始分布的边界质量。

这里使用经典 birth–death、强 Markov、Laplace 变换和正测度卷积技术。贡献范围是为当前 HCSN/R5 数值对象补全可检查的误差合同，不将这些经典结构本身认领为新神经元。

## 1. 精确比较对象

固定
\[
D>0,\quad \mu\in\mathbb R,\quad \delta>0,\quad
|\mu|\delta<2D,\quad a>0,\quad h>0.
\]
连续活动过程为 \(X_t=x+\mu t+\sqrt{2D}W_t\)，0 是下吸收边界。每次命中 0 后，等待确定的物理时间 \(h\)，再从 \(a\) 重启；以后 Brownian 增量独立。初始状态是 fresh active，或另行明确给定的 active / refractory 混合。

理想半线离散链在 \(i\delta,\ i=1,2,\ldots\) 上有常率
\[
r_\pm={D\over\delta^2}\pm{\mu\over2\delta},\qquad
\lambda=r_++r_-={2D\over\delta^2}.                  \tag{1}
\]
0 吸收。总率有限，链不爆炸。这里的“理想”指执行源中精确有理数目标生成元，不是最后保存的 \(2^{-48}\) 行权重。后者的误差已经属于 R5 的数值预算，不能在本文件里重复计费或忽略。

非格点 \(x\) 采用一次正 hat 初态。令 \(x=(i+\theta)\delta\)，\(i\ge1\)、\(0\le\theta<1\)：
\[
\alpha_x=(1-\theta)\delta_{i\delta}
          +\theta\delta_{(i+1)\delta}.
\]
reset 的 \(\alpha_a\) 同理，每个事件只投影一次。本文要求支持点严格大于 0；有限上边界版本还要求初态和 reset 的支持点严格小于 \(R=M\delta\)。不能悄悄把投影到 0 的质量当作普通 fresh 状态。

所有首达分布按**缺陷子概率分布**解释；未到达的路径对应 \(\tau=\infty\)，\(e^{-s\infty}=0\)。当 \(\mu>0\) 时不作条件归一化。

## 2. 半线解析根

记
\[
A_s=s+\lambda,\qquad
W_s=\sqrt{A_s^2-4r_+r_-},\qquad
\rho_\delta(s)={2r_-\over A_s+W_s},\quad \Re s>0,       \tag{2}
\]
平方根取正实部支。该写法避免减去两个接近的大数。

**命题 1。** 从格点 \(i\delta\) 开始的下首达变换为
\[
L_{\delta,i}(s)=E_{i\delta}[e^{-s\tau_0};\tau_0<\infty]
               =\rho_\delta(s)^i.                    \tag{3}
\]

**证明。** 首跳分解给
\[
r_+u_{i+1}-(s+\lambda)u_i+r_-u_{i-1}=0,\quad u_0=1.
\]
特征多项式为 \(r_+z^2-(s+\lambda)z+r_-\)。在 \(|z|=1\) 上，
\[
|(s+\lambda)z|\ge\Re s+\lambda>\lambda
 \ge|r_+z^2+r_-|.
\]
故恰有一个根在单位圆内；另一个在单位圆外。首达变换有界，排除后者，得到 (3)。式 (2) 就是单位圆内的根。对 \(\Re s>0\)，平方根不存在穿越负实轴的歧义；也可由正实 \(s\) 的公式作解析延拓。证毕。

于是
\[
L_\delta(s,x)=(1-\theta)\rho_\delta(s)^i
                  +\theta\rho_\delta(s)^{i+1},        \tag{4}
\]
而连续 Brownian 首达变换为
\[
L(s,x)=e^{-\kappa(s)x},\qquad
\kappa(s)={\mu+\sqrt{\mu^2+4Ds}\over2D}.              \tag{5}
\]
(5) 可由 \(Du''+\mu u'=su,\ u(0)=1\) 的有界解验证。两式中 q 之类的正实参数是分析变换的辅助参数，不应混同金融模型的贴现率。

当 \(s\downarrow0\) 时，从格点 \(i\delta\) 开始的离散命中概率为
\(\min\{1,(r_-/r_+)^i\}\)，连续模型为
\(\min\{1,e^{-\mu x/D}\}\)。它们在正漂移时本来就有离散差别；有限窗分析不能通过强制总质量为 1 抹去差别。

## 3. 有限窗 CDF 的精确逆变换合同

令 \(F_\delta(x,t)\)、\(F(x,t)\) 为 (4)、(5) 对应的首达 CDF。固定 \(q>0,T>0\)。先对实 q 用 Tonelli，再由绝对可积性换序扩展到复竖线，
\[
\int_0^\infty e^{-st}F(x,t)\,dt={L(s,x)\over s},
\]
离散式相同。对严格正起点，这两条 CDF 连续，且竖线上的变换绝对可积；下一节给出显式尾界。因此 Bromwich 反演给
\[
F_\delta(x,t)-F(x,t)
 ={e^{qt}\over\pi}\Re\int_0^\infty
 e^{i\omega t}{L_\delta(q+i\omega,x)-L(q+i\omega,x)
                    \over q+i\omega}\,d\omega.       \tag{6}
\]
所以
\[
\sup_{0\le t\le T}|F_\delta(x,t)-F(x,t)|
 \le {e^{qT}\over\pi}\int_0^\infty
 {\,|L_\delta(q+i\omega,x)-L(q+i\omega,x)|\,
                    \over\sqrt{q^2+\omega^2}}\,d\omega. \tag{7}
\]

(7) 是完整有限时间值误差合同，不是只检验几个时间点。它仍需一个严格的有限频段上包；“代入高精度点值”不够。

若要同时覆盖一个固定正距离区间 \([x_{\min},x_{\max}]\)，必须在每个 hat 格分支内对 x 也取严格上包，再合并有限多个分支。本文没有把固定 x 的结果直接推广成全状态域结果。

## 4. 显式高频尾

设 \(s=q+i\omega,\ \omega>0\)。\(A_s^2-4r_+r_-\) 的虚部与 \(\omega\) 同号，主平方根的虚部也同号。因此
\[
|\rho_\delta(q+i\omega)|\le {2r_-\over\omega}.        \tag{8}
\]
对 \(i\ge1\) 与任意 \(\Omega>0\)，
\[
\int_\Omega^\infty
 {|\rho_\delta(q+i\omega)|^i\over|q+i\omega|}\,d\omega
 \le {1\over i}\left({2r_-\over\Omega}\right)^i.      \tag{9}
\]
选择 \(\Omega>2r_-\) 有利于数值大小，但不是不等式成立的额外条件。

连续根满足
\[
\Re\sqrt{\mu^2+4Dq+i4D\omega}\ge\sqrt{2D\omega}.
\]
记 \(z_\Omega=x\sqrt{\Omega/(2D)}>0\)，则
\[
\int_\Omega^\infty { |L(q+i\omega,x)|\over|q+i\omega|}
 d\omega
 \le 2e^{-\mu x/(2D)}E_1(z_\Omega)
 \le {2e^{-\mu x/(2D)-z_\Omega}\over z_\Omega}.       \tag{10}
\]
最后一步由
\(E_1(z)=\int_z^\infty e^{-u}du/u\le e^{-z}/z\)。

对非格点 x，离散尾用 (9) 的正加权和：
\[
B_{\delta,x}(\Omega)=
 {1-\theta\over i}\left({2r_-\over\Omega}\right)^i+
 {\theta\over i+1}\left({2r_-\over\Omega}\right)^{i+1}.
\]
把它与 (10) 相加即可控制 (7) 的整个高频尾。这里没有忽略初始投影，也没有把某个已存 Brownian 尾值当作 CTMC 尾值。

## 5. 有限频段的可实现外包

取事前固定分割 \(0=\omega_0<\cdots<\omega_m=\Omega\)。若严格区间计算给出
\[
S_j\ge\sup_{\omega\in[\omega_j,\omega_{j+1}]}
 |L_\delta(q+i\omega,x)-L(q+i\omega,x)|,
\]
则
\[
I_{[0,\Omega]}
 \le\sum_{j=0}^{m-1}
 {(\omega_{j+1}-\omega_j)S_j\over\sqrt{q^2+\omega_j^2}}. \tag{11}
\]
(7)、(9)、(10)、(11) 合成一个有限计算对象。四则、平方根、指数、复指数和 \(\pi\) 的误差必须全部向外包围；不存在“计算精度足够高便自动严格”的豁免。

平方根可用正实部公式，并用虚部等于原虚部除以两倍正实部来避免近实轴消去。式 (2) 的分母在该域不为 0。低频差值的相关性损失可能使 (11) 很松；若使用中心展开或更高阶求积，须另给其余项界，不能只换成一个更好看的点估计。

这里的代价依赖频段数、x 的格分支数、区间精度与保存账本。当前尚未给该外包的实测成本或通过现有门的数值证明。闭式 Laplace 根也不等于已经获得无需求积的有限时间闭式 CDF。


## 6. 正更新核：逐次首达误差传播

以 \(H_x,H_a\) 表示连续首达的缺陷子概率测度，离散版本记
\(H_{\delta,x},H_{\delta,a}\)。fresh active 初态的第 \(n\) 个事件时刻分布为
\[
S_n=(n-1)h+\tau_x+\tau_a^{(2)}+\cdots+\tau_a^{(n)}.
\]
各段等待独立，故累计事件均值为
\[
M(x,t)=\sum_{n=1}^{J(T)}
 (H_x*H_a^{*(n-1)})([0,t-(n-1)h]),\quad 0\le t\le T,
 \qquad J(T)=\lceil T/h\rceil.                      \tag{12}
\]
非正活动时间的项为 0；当 T/h 是整数时仍适用，因为所有首达等待严格正。
离散式把两种 H 替换为离散测度。

假设对整个 \([0,T]\) 已有
\[
\|F_{\delta,x}-F_x\|_\infty\le\epsilon_x,\qquad
\|F_{\delta,a}-F_a\|_\infty\le\epsilon_a.
\]
正子概率测度与 CDF 差卷积时，其 sup 范数不增：每个卷积都是对质量至多为 1 的正测度积分。对乘积逐因子望远镜，得到
\[
\sup_{0\le t\le T}|M_\delta(x,t)-M(x,t)|
 \le J(T)\epsilon_x+
 {J(T)(J(T)-1)\over2}\epsilon_a.                    \tag{13}
\]
缺陷概率不影响该证明，前提是没有把子概率测度错误归一化。

(13) 完整包含每事件 reset 的离散化代价，但可能很松。不能因单次值差很小而漏掉 repeated reset，也不能在尚未验证整个时间窗的 \(\epsilon_x,\epsilon_a\) 时把几个参考点的最大误差直接代入。

初始 active 混合可按其非负质量加权。初始 refractory 质量则先按真实剩余等待时间平移，再从 a 开始；若要量化年龄，必须另给年龄误差，不能用平均年龄替代完整分布。

## 7. 直接对累计量作正更新变换

还有一条不必逐项使用 (13) 的路线。对 \(\Re s=q>0\)，正更新级数绝对收敛：
\[
\mathcal L_tM_\delta(x,\cdot)(s)
 ={L_\delta(s,x)\over s[1-e^{-sh}L_\delta(s,a)]},\qquad
\mathcal L_tM(x,\cdot)(s)
 ={L(s,x)\over s[1-e^{-sh}L(s,a)]}.                  \tag{14}
\]
原因是
\[
|e^{-sh}L_\delta(s,a)|
 \le e^{-qh}L_\delta(q,a)<1.
\]
该式保留了确定 h 的相位因子 \(e^{-sh}\)，不把不应期替换为指数等待。

记
\[
B_\delta(s,x)={L_\delta(s,x)\over1-e^{-sh}L_\delta(s,a)},
\quad B(s,x)={L(s,x)\over1-e^{-sh}L(s,a)}.
\]
用同样的绝对可积反演，
\[
\sup_{0\le t\le T}|M_\delta(x,t)-M(x,t)|
 \le {e^{qT}\over\pi}\int_0^\infty
 {|B_\delta(q+i\omega,x)-B(q+i\omega,x)|
                  \over\sqrt{q^2+\omega^2}}\,d\omega. \tag{15}
\]
对于所有频率，分母分别有正下界
\[
d_\delta=1-e^{-qh}L_\delta(q,a)>0,\qquad
d=1-e^{-qh}L(q,a)>0.
\]
所以高频尾可直接用
\[
B_{\delta,x}(\Omega)/d_\delta+B_x(\Omega)/d,          \tag{16}
\]
其中 \(B_x\) 是 (10) 的右端。低频的 \(|B_\delta-B|\) 须在**同一个表达式**上包围；先把各模型的绝对值分开会丢失有用差值，但仍是合法的较松界。

当前 mixed 初态的 numerator 恰为
\[
\tfrac12L_\delta(s,1/4)+\tfrac14L_\delta(s,5/4)
 +\tfrac14 e^{-s/10}L_\delta(s,a),
\]
分母仍为 (14) 的 reset 分母。连续式同样替换 L。高频尾按这些正权重及 \(e^{-q/10}\) 加权。由此可直接包围本次 mixed 初态整个有限时间窗，不需要新 Brownian 参考查询。

(14)–(16) 是分析合同，尚未作低频数值资格。它们没有证明现有网格的统一界已经小于点门，也没有提供任意神经网络的训练梯度。

## 8. 有限上边界的一次费用

令理想有限链在 \(R=M\delta\) 上吸收为 failure，0 的下事件仍按同一 \(\alpha_a,h\) 再生。初态与 reset 支持严格在 \((0,R)\)。将有限链与半线链耦合，直到首次上撞 \(\sigma_R\) 前二者完全相同。

上撞时没有发放或 reset；半线过程的未来状态为 active R，有限链不再产生事件。强 Markov 性质给
\[
0\le M_\delta^\infty(x,t)-M_\delta^R(x,t)
 =E[1_{\{\sigma_R\le t\}}
       M_\delta^\infty(R,t-\sigma_R)]
 \le M_\delta^\infty(R,T),\qquad t\le T.             \tag{17}
\]
这里 \(\sigma_R\) 是完整再生过程的**首次**上撞。式 (17) 只计一次未来值费用，不是把所有重复上撞的概率相加。

对任意 \(q_*>0\)，Markov 不等式与正更新卷积给
\[
M_\delta^\infty(R,T)
 \le e^{q_*T}\rho_\delta(q_*)^M
   \sum_{k=0}^{J(T)-1}
       [e^{-q_*h}L_\delta(q_*,a)]^k
 \le {e^{q_*T}\rho_\delta(q_*)^M
       \over1-e^{-q_*h}L_\delta(q_*,a)}.             \tag{18}
\]
这是当前 CTMC 自身的显式上边界预算；没有调用旧 R4 的 Brownian \(M_R(T)\) 去替代它。有限几何和比无限几何界更紧，二者均合法。

因此，如果 (15) 的严格上界为 \(E_{\rm semi}\)，(18) 的严格上界为 \(E_R\)，则
\[
\sup_{0\le t\le T}|M_\delta^R(x,t)-M(x,t)|
 \le E_{\rm semi}+E_R.                             \tag{19}
\]
最后在某个已实际求值时间 t，才可加上那个时间的 R5 数值误差 \(E_{\rm num}(t)\)，得到保存 F64 输出的总界。当前只保存了有限个 Poisson 时间表；它们的点态数值误差不能未经扩展就作为所有时间的数值合同。

## 9. 初始 / reset 投影是合同的一部分

式 (4)、(14) 已把两种正 hat 分布完整纳入，故直接比较法不会遗漏投影代价。若希望把它单列，可在有限频段利用线性插值余项：
\[
|(1-\theta)e^{-\kappa i\delta}
  +\theta e^{-\kappa(i+1)\delta}
  -e^{-\kappa x}|
 \le{\delta^2\over8}|\kappa|^2
        e^{-i\delta\Re\kappa}.                     \tag{20}
\]
这仅是正距离格内、给定复频率的界；不是对所有频率或边界角点的统一二阶结论。高频仍应使用显式尾，不能将 (20) 无条件积分到无穷。

实际 dyadic 初始权重和生成元保存误差仍在 \(E_{\rm num}\) 中单列。初始 hat 只发生一次，每个 reset 发生一次；两者与 R4 逐时间步投影的语义不同。

确定 h 本身保留年龄记忆。六块增广链是 fresh / 已知初始年龄的有限窗求值装置，并未把任意初始年龄分布和在线确定等待精确变成一个无需历史的有限维 Markov 向量。


## 10. 已闭合的反例：原点门不能覆盖全部正状态和全部小时间

**命题 2。** 取 \(\mu=0\)、初态恰为 \(x=\delta\)，并取
\[
t_\delta={3\delta^2\over100D}<h.
\]
无论上边界是半线还是任意 \(R=M\delta>\delta\) 的有限 failure 边界，
\[
|M_\delta(\delta,t_\delta)-M(\delta,t_\delta)|
 >{3887\over160000}=0.02429375.                     \tag{21}
\]

**证明。** 此时 \(\nu t_\delta=2Dt_\delta/\delta^2=0.06\)。
“恰一次 Poisson 跳动且向下”的事件已经保证命中 0，所以
\[
F_\delta(\delta,t_\delta)
 \ge {1\over2}(0.06)e^{-0.06}
 \ge {3\over100}\left(1-{6\over100}\right)
 ={141\over5000}=0.0282.
\]
这只是一个下界事件，不是把整个 CTMC 首达等待分布误写成指数分布。

Brownian 反射公式给
\[
F(\delta,t_\delta)
 =2\Phi\!\left(-{1\over\sqrt{0.06}}\right)
 \le e^{-25/3}<{1\over256}.
\]
其中 \(2\Phi(-z)\le e^{-z^2/2}\) 可直接由
\[
2\Phi(-z)
 =e^{-z^2/2}{2\over\sqrt{2\pi}}
   \int_0^\infty e^{-zu-u^2/2}\,du
 \le e^{-z^2/2}
\]
证明；而 \(e>2\)、\(25/3>8\) 给最后一个严格界。

由于 \(t_\delta<h\)，两个再生过程中第二次事件都尚不可能发生，所以
\(M=F\)、\(M_\delta=F_\delta\)。相减得
\(141/5000-1/256=3887/160000\)。有限上边界不影响所用的向下一跳事件。证毕。

对实际 R5 的 \(D=8/25\)：
\[
\delta=1/8:\quad t_\delta=3/2048,\qquad
\delta=1/16:\quad t_\delta=3/8192.
\]
两者均小于原 h=1/5，并且均不属于原 36 个观察点。

因此，**若要求以原粗 0.02 / 细 0.01 门同时覆盖全部正起点和从 0 开始的全部时间，该命题已被严格否定，不能继续标记为待证。** 这与已保存 36 点成功完全相容。细化网格时起点和时间共同按 \((\delta,\delta^2)\) 移向角点，所示差值不消失；固定正起点的收敛没有被否定。

该反例还解释了局部生成元 \(C^4\) 残差为何不足：首达观察在初始/吸收角点不具备所需一致光滑性。一个正率 CTMC 从边界相邻节点可在一次跳动中立即贡献 \(O(t)\) 的命中概率，而正距离 Brownian 极短时首达是指数小量。不能把矩匹配当成消除了这一机制。

对一般初始分布，若希望通过弱误差避开这个反例，必须控制其随 δ 缩小的边界层质量，例如给出有界密度或其他明确可积控制。任意原子质量可以集中在 \(x=\delta\)，仅有总质量为 1 不够。

## 11. 下一结构方向：解析边界层与内部 CTMC 的正耦合

这是一个**尚未实现、尚未数值资格**的结构合同。它不修改 R5 的源或门。

选固定重叠界面 \(0<\ell<\beta<R\)，其中 \(\ell,\beta\) 是网格节点。内部链向下首次到达 \(\ell\) 时，切换到真实 Brownian 在 \((0,\beta)\) 上的联合首退出核。该核保留“退出时间”和“从哪个边界退出”两种信息：

- 从 0 退出才发放，等待确定 h 后按真实 reset 合同重新进入；
- 从 \(\beta\) 退出不发放，进入内部 CTMC 的 \(\beta\) 节点。

入口是 \(\ell\)，上返回是不同的 \(\beta\)，从而没有把同一接口上的即时返回当作无时间循环。初始位于边界层内的 active 质量可以直接使用其真实起点 x 的解析核；重叠区域还必须保留当前模式，不能仅凭当前位置丢失来路。

每个完整接口返回循环都包含至少一个内部 CTMC 跳步。其总率有限，因此有限物理时间内这类循环数受内部跳步数控制，不会发生无限次即时切换；真实下事件另由正不应期 h 排除有限时爆发。

令
\[
\eta(s)={\sqrt{\mu^2+4Ds}\over2D}.
\]
固定 \(0<x<\beta,\ \Re s>0\) 的联合 Laplace 核是
\[
K_0(s,x)=e^{-\mu x/(2D)}
        {\sinh(\eta(s)(\beta-x))\over\sinh(\eta(s)\beta)},
\]
\[
K_\beta(s,x)=e^{\mu(\beta-x)/(2D)}
        {\sinh(\eta(s)x)\over\sinh(\eta(s)\beta)}.      \tag{22}
\]
它们分别是
\(E_x[e^{-s\tau_{(0,\beta)}};X_\tau=0]\) 和
\(E_x[e^{-s\tau_{(0,\beta)}};X_\tau=\beta]\)。
由同一二阶 ODE 及两端 Dirichlet 数据验证；实 q>0 下为正子概率核。等待时间一般不指数化。

记 \(I_z(s)\) 为内部 CTMC 从 z 到 \(\ell\)、先于上出口 R 的首达变换。它可由其固定有限吸收生成元的 resolvent 求出；上出口必须保持 failure。设 \(H_\ell\) 为从解析层入口起直到下一次真实下事件的变换，则正接口循环给
\[
H_\ell(s)
 ={K_0(s,\ell)\over1-K_\beta(s,\ell)I_\beta(s)}.       \tag{23}
\]
对于初始解析层模式，
\(H_x=K_0(s,x)+K_\beta(s,x)I_\beta(s)H_\ell\)；
对于初始内部模式，
\(H_z=I_z(s)H_\ell\)。
实 q>0 下各返回因子小于 1；复竖线上由相应实 q 正核控制分母。真正的 reset / 不应期随后仍用
\[
\mathcal L M(s)={H_{\rm initial}(s)\over
                  s[1-e^{-sh}H_{\rm reset}(s)]}.
\]
reset 的 a 若落在重叠区，必须事前固定其进入模式及是否投影；这里的 \(H_{\rm reset}\) 指该固定选择的首达变换。这些是该混合半 Markov 过程的形式闭合式；不是声称混合过程已经等于原 Brownian。

关键状态代价必须保留。若一个粒子已在解析层中等待活动年龄 u，它的条件剩余联合退出分布由完整 \(K_0,K_\beta\) 与其生存概率决定，不能重置为 fresh；群体可保留进入时刻卷积历史或年龄分布。一个指数等待率、当前 M/J 或平均年龄都不足以精确替代这个信息。

后续仍须证明并计费：

1. 内部 CTMC 首达接口误差、投影及上逃逸的传播；
2. 联合核的严格时间域或变换域求值、条件残余年龄和所有逆变换尾；
3. 反复接口循环的正 resolvent 放大界；
4. 若再将年龄/历史近似成有限向量，该近似的值误差与存储/运算成本；
5. 参数或状态导数。值误差不自动给导数误差，hat 格点折角也须处理。

该路线用于消除“边界相邻节点一个 CTMC 跳动就被解释为真实 Brownian 首达”的错误近似来源，但仅有式 (22)–(23) 尚不能证明最终误差门、速度或训练收益。

## 12. 下一最小资格应明确什么

首先只处理原三个 μ、两个 δ、四个正初态/reset 锚点及 \(T_{\max}=6/5\)，不增加或重算参考。应在执行前冻结：

- 是资格 (7)/(13)，还是直接累计量 (15)；不得结果出来后挑更好的门；
- q、\(\Omega\)、频段分割、区间精度、最大细分次数与整体成本上限；
- 若声明正距离区间，给出完整 x 域和所有 hat 分支覆盖；不要用四个锚点代替该覆盖；
- (18) 的上出口预算、初始/reset 投影、数值存储与求值误差分别怎么计费；
- 接受或拒绝的固定阈值，以及失败前缀、未覆盖部分和全部实际成本的保存方式。

若选解析边界层新结构，则它是新的科学对象，需要独立事前协议；不得改写原 R5 结果冒称同一代码获得了更广结论。

当前归属如下：原 36 点资格已实证通过；本文件的半线根、尾界和正更新传播为纯证明；含吸收角点的原统一门已由严格反例否定；固定正锚点的全时间数值外包、混合边界层结构及其梯度/成本仍未资格。
