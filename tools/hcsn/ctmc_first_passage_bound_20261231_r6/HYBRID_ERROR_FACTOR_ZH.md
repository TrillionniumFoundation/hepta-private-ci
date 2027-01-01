# 解析边界层的共同差因子与全时间误差合同

## 1. 比较对象与结论范围

本文件延续 [THEORY_ZH.md](THEORY_ZH.md) 第 11 节及 [HYBRID_CORNER_ZH.md](HYBRID_CORNER_ZH.md)。原理论固定提交为 eb8c9cf2433fe8215f0ed5b1c7bf38005a231356，角点证明提交为 e06730e5416b708598fc3e6968afcb005a75b6a5。本次只有条件解析证明，没有新科学执行、区间求值、Gaussian 参考、轨道、参数搜索或代码资格，不改变 R5/R7/R8 的源和门。

固定
\[
 D=8/25,\quad\mu\in\{-1/5,0,1/5\},\quad
 \ell=1/8,\quad\beta=1/4,\quad R=4,\quad
 \delta\in\{1/8,1/16\},\quad x_r=17/20,\quad h=1/5,
 \quad T=6/5.
\]
\(x_r\) 表示重置位置，下文 \(a(s)\) 仅表示一个 Brownian 核因子。分析取 \(q>0\)。以后若数值资格采用原 \(q=1/2,\Omega=4096\)，仍须另行冻结和执行；本文没有宣布这组参数已经通过新门。

先比较两个**具有同一个上出口 \(R\)** 的过程：

- \(H_\delta^R\)：边界模式使用真实 Brownian，在 0 发放，在 \(\beta\) 切入内部 CTMC；内部链下达 \(\ell\) 只切换模式，不发放。
- \(B^R\)：内部也使用相同 Brownian，按相同界面分解路径。模式标记不改变被 \(R\) 终止的原 Brownian 过程。

两者仅在 0 发放，随后等待精确确定延迟 \(h\)，再开始新的活动期。上出口不是脉冲，不进行 reset。它们都不是无限半线对象；第 8 节另计这个差异。

核心结果：下一次真实发放变换的差具有共同因子 \(a(s)=K_0(s,\ell)\)，提供不随初态 \(x\downarrow0\) 退化的 \(\exp[-\ell\sqrt{|\omega|/(2D)}]\) 高频界。它不表示低频积分已经足够小，也不表示原粗 0.02 / 细 0.01 门已通过。

## 2. 模式、内部核和一次投影

内部链在 \(\ell+j\delta\) 上采用
\[
 r_\pm=D/\delta^2\pm\mu/(2\delta)>0.
\]
\(\ell,\beta,R\) 均为合法节点。从 \(\ell\) 回到边界模式不产生事件；从 \(R\) 退出则进入 failure。每个完整界面循环至少包含一个内部跳步，其总率有限，故不会在有限物理时间发生无限次切换。发放数另受 \(h>0\) 限制。

对 \(j=\delta,B\)，定义
\[
 I_j(s,x)=E_x[e^{-s\tau_\ell};\,\tau_\ell<\tau_R],
 \qquad \Re s>0.
\]
下标 \(\delta\) 使用内部链，下标 \(B\) 使用 Brownian。后者为
\[
 I_B(s,x)=e^{-\mu(x-\ell)/(2D)}
 \frac{\sinh(\kappa(s)(R-x))}
      {\sinh(\kappa(s)(R-\ell))},\qquad
 \kappa(s)=\frac{\sqrt{\mu^2+4Ds}}{2D}.                 \tag{1}
\]
平方根取正实部支。\(I_\delta\) 是有限 killed 生成元的首达 resolvent，边值为 \(I_\delta(s,\ell)=1,\ I_\delta(s,R)=0\)。不能将上下出口一起当作下发放。

内部非格点初态只在进入时作一次正 hat 投影：
\[
 I_\delta(s,x)=(1-\theta)I_\delta(s,x_i)
                 +\theta I_\delta(s,x_{i+1}).
\]
reset 的 \(x_r\) 每事件同样只投影一次。若某投影支持为 \(R\)，其质量是明确的 failure；当前固定锚点的支持均严格低于 \(R\)。比较用的 \(I_B(s,x)\) 保持精确物理位置，不随之投影。因此 \(\Delta I_x=I_\delta(s,x)-I_B(s,x)\) 已包含初始/reset 的投影差。

边界模式使用真实起点 \(0<x<\beta\)，不投影。重叠区 \([\ell,\beta]\) 必须保留模式；已证角点的 \(x=\ell\) 指边界模式。在 \(\beta\) 采用立即进入内部模式的连续端点约定。原固定通道的候选入口为：

- fresh：内部模式 \(x=9/20\)。
- mixed：质量 \(1/2\) 位于 \(x=\beta\)，质量 \(1/4\) 位于 \(x=5/4\)，均为内部入口；另有质量 \(1/4\) 尚余确定不应期 \(1/10\)，之后从 \(x_r\) 返回。

这些是新候选的模式合同。旧纯 CTMC 的保存 jet 不能充当本候选的 jet。

## 3. 同上出口的精确差恒等式

两出口 Brownian 核为
\[
 K_0(s,x)=e^{-\mu x/(2D)}
 \frac{\sinh(\kappa(s)(\beta-x))}{\sinh(\kappa(s)\beta)},\qquad
 K_\beta(s,x)=e^{\mu(\beta-x)/(2D)}
 \frac{\sinh(\kappa(s)x)}{\sinh(\kappa(s)\beta)}.       \tag{2}
\]
它们包含等待时间和退出端点的联合信息。设
\[
 a(s)=K_0(s,\ell),\quad b(s)=K_\beta(s,\ell),\quad
 d_j(s)=1-b(s)I_j(s,\beta),\quad j=\delta,B.           \tag{3}
\]
从边界入口 \(\ell\) 到下一次真实发放的变换满足
\[
 H_j(s,\ell)=a(s)+b(s)I_j(s,\beta)H_j(s,\ell)
            =\frac{a(s)}{d_j(s)}.                   \tag{4}
\]
这是第一轮退出、返回后强 Markov 分解；第 4 节保证级数绝对收敛。

记 \(U_j^{\rm bd},U_j^{\rm in}\) 为指定初始模式下、先于上出口的下一次真实发放变换。则
\[
 U_j^{\rm bd}(s,x)=K_0(s,x)+K_\beta(s,x)I_j(s,\beta)
                     \frac{a(s)}{d_j(s)},\qquad
 U_j^{\rm in}(s,x)=I_j(s,x)\frac{a(s)}{d_j(s)}.        \tag{5}
\]
对连续对象，重叠区的两式是同一 Brownian 路径的不同分解；离散候选不能据此丢弃模式。

通分得到
\[
 \boxed{\Delta U_x^{\rm bd}
 =K_\beta(s,x)\,a(s)
       \frac{\Delta I_\beta}{d_\delta(s)d_B(s)}.}    \tag{6}
\]
内部初态及 reset 则有
\[
 \boxed{\Delta U_x^{\rm in}
 =a(s)\left[\frac{\Delta I_x}{d_\delta(s)}
       +\frac{I_B(s,x)b(s)\Delta I_\beta}
                    {d_\delta(s)d_B(s)}\right].}    \tag{7}
\]
reset 必须使用 (7) 的 \(x=x_r\)，保留它自己的 hat 差。边界模式中的直接下出口项 \(K_0(s,x)\) 在 (6) 中精确抵消。这些是两个不同过程之间的差恒等式，不是二者等同的声明。

## 4. 复分母的一致下界

令 \(s=q+i\omega,\ q>0\)。首达核是未条件归一化的正子概率测度的 Laplace 变换，故
\[
 |I_j(s,x)|\le I_j(q,x)\le1,\quad
 |K_\beta(s,x)|\le K_\beta(q,x)\le1.
\]
特别设
\[
 b_q=K_\beta(q,\ell)<1,\qquad d_*=1-b_q>0.            \tag{8}
\]
严格小于 1 来自正起点的正退出时间和下端退出的正概率。因此整条复竖线都有
\[
 |d_j(q+i\omega)|\ge1-b_q I_j(q,\beta)\ge d_*.        \tag{9}
\]
如果另行严格包围 \(I_j(q,\beta)\)，可使用各自更紧的下界，不得混用两个对象。

由 \(|\Delta I|\le2\)、(6)、(7) 及 \(d_*+b_q=1\)，
\[
 \boxed{\sup_{\text{合法模式/初态}}
   |\Delta U(q+i\omega)|\le\frac{2|a(q+i\omega)|}{d_*^2}.} \tag{10}
\]
内部项的计算为 \(2|a|(1/d_*+b_q/d_*^2)=2|a|/d_*^2\)。正 hat 和固定非负初始混合不破坏此界。

(10) 不声称误差很小或二阶收敛。它没有 \(x\downarrow0\) 时的退化。
(6) 还使单次边界首达差随 \(K_\beta(q,x)\to0\) 消失；但重复发放仍包含 reset 差，不能据此声称长时间累计差也随 \(x\downarrow0\) 消失。

## 5. 共同因子的显式高频界

设 \(\omega\ge\Omega>0\)，记
\[
 k_q=\frac{\sqrt{\mu^2+4Dq}}{2D},\qquad
 k_\Omega=\max\{k_q,\sqrt{\Omega/(2D)}\},
\]
\[
 C_\Omega=e^{-\mu\ell/(2D)}
 \frac{1+e^{-2k_\Omega(\beta-\ell)}}{1-e^{-2k_\Omega\beta}},
 \qquad z_\Omega=\ell\sqrt{\Omega/(2D)}>0.           \tag{11}
\]
主平方根满足
\[
 \Re\kappa(q+i\omega)\ge k_q,\qquad
 \Re\kappa(q+i\omega)\ge\sqrt{\omega/(2D)}.
\]
设 \(r=\Re\kappa\)。对 \(L>0\)，三角与逆三角不等式给
\[
 |\sinh(\kappa L)|\le(e^{rL}+e^{-rL})/2,\quad
 |\sinh(\kappa L)|\ge(e^{rL}-e^{-rL})/2.
\]
对 (2) 中分子用上界、分母用下界：
\[
 |a(q+i\omega)|
 \le e^{-\mu\ell/(2D)}e^{-r\ell}
       \frac{1+e^{-2r(\beta-\ell)}}{1-e^{-2r\beta}}
 \le C_\Omega e^{-\ell\sqrt{\omega/(2D)}}.           \tag{12}
\]
最后一步对分式和指数分别用正确方向，没有对复 \(\sinh\) 作实数单调性假设。

当前 \(\beta=2\ell\)，还可精确简化为
\[
 a(s)=\frac{e^{-\mu\ell/(2D)}}{2\cosh(\kappa(s)\ell)},\qquad
 C_\Omega=\frac{e^{-\mu\ell/(2D)}}{1-e^{-2k_\Omega\ell}}.
\]
这是同一个界，不是改动候选几何。结合 (10) 得
\[
 \boxed{\sup|\Delta U(q+i\omega)|
 \le\frac{2C_\Omega}{d_*^2}
          e^{-\ell\sqrt{\omega/(2D)}},\qquad\omega\ge\Omega.} \tag{13}
\]
右端不含最近格点指数或 \(x/\delta\)。它关闭高频差的边界退化机制，并未直接授予任何全状态误差门。

## 6. 精确不应期、初始年龄和 reset 传播

设 \(B_j(s)=U_j^{\rm in}(s,x_r)\)。对总质量为 1 的固定初始分布，活动部分 \(\pi_{\rm act}\) 保留真实位置和模式，refractory 年龄部分 \(\pi_{\rm ref}\) 位于 \(u\in[0,h)\)。第一次发放变换为
\[
 A_j(s)=\int U_j(s,z)\,\pi_{\rm act}(dz)
       +B_j(s)\int_{[0,h)}e^{-s(h-u)}\pi_{\rm ref}(du). \tag{14}
\]
这没有用平均年龄替代年龄分布。若只知道边界模式的进入位置和已等待年龄，而不知道当前位置分布，须先给出条件残余核；不能把进入位置重新当成 fresh 状态。

原固定通道恰为
\[
 A_j^{\rm fresh}=U_j^{\rm in}(s,9/20),
\]
\[
 A_j^{\rm mixed}=\tfrac12U_j^{\rm in}(s,\beta)
   +\tfrac14U_j^{\rm in}(s,5/4)+\tfrac14 e^{-s/10}B_j(s).
\]
两个对象保持同一真实 \(h\) 和初始剩余时间 \(1/10\)。

发放测度的 Laplace 变换及累计均值的时间变换为
\[
 \Psi_j(s)=\frac{A_j(s)}{1-e^{-sh}B_j(s)},\qquad
 \mathcal L_t M_j^R(s)=\frac{\Psi_j(s)}s.              \tag{15}
\]
首发放后每周期包含确定 \(h\) 与新的活动首达等待。必须保留 \(e^{-sh}\) 的复相位，不能替换为 Erlang 或指数不应期。

令 \(r(s)=e^{-sh}\)、\(d_h=1-e^{-qh}>0\)。正性给
\[
 |1-r(s)B_j(s)|\ge d_h.
\]
差恒等式为
\[
 \Delta\Psi=\frac{\Delta A}{1-rB_\delta}
    +\frac{r A_B\Delta B}{(1-rB_\delta)(1-rB_B)}.      \tag{16}
\]
若 \(\sup|\Delta U|\le E(s)\)，由正初始质量得到
\(|\Delta A|,|\Delta B|\le E(s)\)、\(|A_B|\le1\)。因此
\[
 |\Delta\Psi(s)|\le E(s)\left(\frac1{d_h}
                      +\frac{e^{-qh}}{d_h^2}\right)
                  =\frac{E(s)}{d_h^2}.              \tag{17}
\]
重复 reset 的放大已经在这个分母中，不能删掉后只使用单次首达界。

## 7. 条件全时间合同

定义
\[
 Z_H(s)=\frac{\Psi_\delta(s)-\Psi_B(s)}s.
\]
各次真正发放前的活动等待严格为正；\(h>0\) 排除有限时发放爆发。固定合法初态下累计均值连续。(13)、(17) 保证差变换的竖线高频绝对可积，有限频段因 \(q>0\) 无奇点。故可对连续差作反演：
\[
 M_{H_\delta}^R(t)-M_B^R(t)=
 \frac{e^{qt}}{\pi}\Re\int_0^\infty
       e^{i\omega t}Z_H(q+i\omega)\,d\omega.           \tag{18}
\]
此处对“差”使用绝对可积性，不要求分别为靠近 0 的每个原始首达变换证明一致尾界。

用 \(|q+i\omega|\ge\omega\)，换元 \(v=\ell\sqrt{\omega/(2D)}\)，有
\[
 \int_\Omega^\infty |Z_H(q+i\omega)|\,d\omega
 \le\frac{4C_\Omega}{d_*^2d_h^2}E_1(z_\Omega)
 \le\boxed{\frac{4C_\Omega e^{-z_\Omega}}
                 {d_*^2d_h^2z_\Omega}}=:U_H(\Omega). \tag{19}
\]
这里 \(E_1(z)=\int_z^\infty e^{-v}dv/v\le e^{-z}/z\)；因子 4 是 (13) 的 2 与 \(d\omega/\omega=2\,dv/v\) 的乘积。

若后续严格外包给
\[
 I_{\rm low}\ge\int_0^\Omega |Z_H(q+i\omega)|\,d\omega,
\]
则
\[
 \boxed{\sup_{0\le t\le T}|M_{H_\delta}^R(t)-M_B^R(t)|
       \le\frac{e^{qT}}{\pi}[I_{\rm low}+U_H(\Omega)].} \tag{20}
\]
低频也可保留符号并加时间格覆盖，但须对本候选同一差表达式建立新的 jet/余项；不能直接使用 R8 的旧纯 CTMC 节点。

若声明完整初态域，低频外包也须覆盖位置、模式和全部 hat 分支。只资格四个锚点仍只得到四锚点范围。(19) 只关闭高频部分；实际低频宽度、舍入、执行时间与存储代价仍开放。

## 8. 上出口计首次逃逸后的未来事件值

上面比较的是同上出口的 \(H_\delta^R,B^R\)。现在才将 \(B^R\) 接到原无限半线 Brownian reset 过程 \(B^\infty\)。

用同一路径、同一 reset 机制耦合 \(B^R,B^\infty\)，直到完整再生过程第一次上达 \(R\) 的时刻 \(\sigma_R\)。上达时是 active \(R\)，并没有发放。强 Markov 性质给
\[
 0\le M_B^\infty(t)-M_B^R(t)
 =E[{\bf1}_{\{\sigma_R\le t\}}M_B^\infty(R,t-\sigma_R)]
 \le M_B^\infty(R,T),\qquad t\le T.                  \tag{21}
\]
这是一笔首次逃逸后的未来累计事件值。单独的 \(P(\sigma_R\le T)\) 不能替代它，因为未来可以发放多次；也不能将所有重复上撞概率相加。初始混合或初始不应期不改变上达时 active \(R\) 的状态。

对任意 \(q_*>0\)，令
\[
 \lambda_*=\frac{\mu+\sqrt{\mu^2+4Dq_*}}{2D}>0,\quad
 L_*(x)=e^{-\lambda_*x},\quad J(T)=\lceil T/h\rceil.
\]
正更新卷积和指数 Markov 界给
\[
 M_B^\infty(R,T)
 \le e^{q_*T}L_*(R)
       \sum_{k=0}^{J(T)-1}
          \{e^{-q_*h}L_*(x_r)\}^k
 \le\frac{e^{q_*T}L_*(R)}
          {1-e^{-q_*h}L_*(x_r)}
 =:E_{R,B}.                                        \tag{22}
\]
有限和更紧。当前 \(T/h=6\)，活动等待严格为正，所以 \(J(T)=6\)。
这里用 Brownian 的精确 reset 位置；hybrid 的 reset 投影差已在 (7)、(16) 计入。正漂移的缺陷概率不条件归一化。

最终对原 Brownian 目标：
\[
 \boxed{\sup_{0\le t\le T}
   |M_{H_\delta}^R(t)-M_B^\infty(t)|
 \le\frac{e^{qT}}{\pi}[I_{\rm low}+U_H(\Omega)]+E_{R,B}.} \tag{23}
\]
本路线的出口费用属于 Brownian 比较对象，与 R7“半线 CTMC 后再截断”路线的 CTMC 出口费用不是同一个量。只有实际数值实现的误差也已覆盖相应时间域后，才可再加其数值费用。

## 9. 低频与状态代价的剩余工作

低频可使用有限内部 resolvent、(6)–(7) 与完整更新差 (16)，避免过早把两模型的绝对值相加。一个经典辅助界是：令 \(f(x)=I_B(s,x)\)，则内部中心率残差满足
\[
 |\mathcal G_\delta^{\rm Dir}f-(Df''+\mu f')|
 \le\delta^2\left(\frac D{12}\|f^{(4)}\|_\infty
                +\frac{|\mu|}{6}\|f^{(3)}\|_\infty\right).
\]
这里 \(\mathcal G_\delta^{\rm Dir}\) 表示含已知两端 Dirichlet 值的完整差分 stencil；瞬态 killed 矩阵另记 \(T_\delta\)。后者的正半群行和不超过 1，故
\(\|(sI-T_\delta)^{-1}\|_\infty\le1/q\)。
共同端点条件把该残差转成内部首达差界；非格点另加
\(\delta^2\|f''\|_\infty/8\) 的正 hat 余项。所有导数须在实际复频段和空间域被包围。该界可能很松，本文没有把它称为原门的已完成证明，没有开展频率或网格搜索。

下一实现仍须冻结：内部核和低频差的严格求值、分母下界、初态/reset 的全部 hat 分支、相位/舍入/尾/出口的合成、唯一门以及完整成本。旧 R7 原归档缺口与 v2 UNKNOWN/未来围栏状态均保持其原始归属，不能被新候选覆盖。

该候选仍包含真实 Brownian 边界模式、模式记忆和确定不应期。联合退出核与进入时刻卷积可以表示群体，但不会自动产生有限维、无历史的 Markov 向量。在线耦合、移动边界、状态/参数梯度、条件年龄压缩、实际保存字节误差和训练收益仍需独立证明。

本文件使用经典强 Markov 分解、吸收链 resolvent、正更新测度及 Laplace 反演，为当前候选补充条件误差接口，不将这些工具本身认领为新理论。
