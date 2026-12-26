# 适用于 C1 Hepta 流的局部权重编辑几何

本节采用 [CrispEdit 的正式会议论文页面](https://proceedings.mlr.press/v306/ikram26a.html) 所描述的“以 Bregman 差异定义能力保持约束、利用相应 Gauss–Newton 曲率”的思路。论文由 Zarif Ikram 等发表于 ICML 2026，PMLR 306。下面对 $C^1$ 流的中心 Hessian、有限编辑余项及 nullspace 条件作独立推导；这些适配结论不被额外归给原论文作者，也不把论文的 LLM 结果移用于当前 Hepta 原型。

## 1. 对象和精确假设

取参数开集 $U\subset\mathbb R^p$，基点 $\theta_0\in U$，以及有限维输出

\[
F:U\longrightarrow\mathbb R^m,\qquad
F\in C^1(U),\qquad y_0=F(\theta_0).
\]

输出可以是固定输入和初态政策下的有限时间流读出，也可以把一个预先固定的保留面板上的输出拼成向量。初态、输入切换时刻、读出时刻和参数化方式都必须属于 $F$ 的定义；不能在编辑前后悄悄更换它们。

令 $\phi$ 在包含这些输出及所需输出线段的开凸集上为 $C^2$ 凸函数。使用以当前输出为中心的 Bregman 保持损失

\[
\mathcal R(\theta)=
D_\phi(F(\theta),y_0)
=\phi(F(\theta))-\phi(y_0)
 -\langle\nabla\phi(y_0),F(\theta)-y_0\rangle.
\]

这里 $y_0$ 在编辑过程中固定。中心是当前模型自己的输出，因此下述中心梯度为零不要求基模型已经把另一项训练损失优化到收敛。

## 2. F 仅为 C1 也有精确的中心 Hessian

记 $J_0=DF(\theta_0)$、$H_0=\nabla^2\phi(y_0)$。链式法则给出

\[
\nabla\mathcal R(\theta)=
DF(\theta)^\top
\left[\nabla\phi(F(\theta))-\nabla\phi(y_0)\right],
\qquad
\nabla\mathcal R(\theta_0)=0.
\]

由于 $F\in C^1$，当 $\Delta\to0$，

\[
F(\theta_0+\Delta)=y_0+J_0\Delta+o(\|\Delta\|),
\qquad
DF(\theta_0+\Delta)=J_0+o(1).
\]

又由 $\phi\in C^2$，

\[
\nabla\phi(F(\theta_0+\Delta))-\nabla\phi(y_0)
=H_0J_0\Delta+o(\|\Delta\|).
\]

相乘得到

\[
\nabla\mathcal R(\theta_0+\Delta)
=J_0^\top H_0J_0\Delta+o(\|\Delta\|).
\]

因此 $\nabla\mathcal R$ 在 $\theta_0$ 处可作 Fréchet 微分，中心 Hessian 精确为

\[
\boxed{\nabla^2\mathcal R(\theta_0)=J_0^\top H_0J_0.}
\]

这证明的是中心处 Hessian 存在。没有用到 $D^2F$，也没有声称 $\mathcal R$ 在整个邻域都属于 $C^2$。凸性保证 $H_0$ 半正定；若 $\phi$ 在该点没有正定曲率，Hessian 的零空间可能大于 $\ker J_0$，不能把两者自动等同。

## 3. 四次保持误差需要额外的 Jacobian Lipschitz 条件

进一步假定闭球 $\overline B_r(\theta_0)\subset U$ 上，Jacobian 的欧氏诱导算子范数满足

\[
\|DF(\theta)-DF(\theta')\|_{\rm op}
\le L\|\theta-\theta'\|.
\]

对 $\|\Delta\|\le r$，沿参数线段积分：

\[
F(\theta_0+\Delta)-F(\theta_0)-J_0\Delta
=\int_0^1
\left[DF(\theta_0+t\Delta)-J_0\right]\Delta\,dt.
\]

由此得到

\[
\boxed{
\|F(\theta_0+\Delta)-F(\theta_0)-J_0\Delta\|
\le\frac L2\|\Delta\|^2.}
\]

如果编辑方向满足准确的线性保持条件 $J_0\Delta=0$，则对平方输出保持损失 $\phi(y)=\frac12\|y\|^2$，

\[
\boxed{
\frac12\|F(\theta_0+\Delta)-F(\theta_0)\|^2
\le\frac{L^2}{8}\|\Delta\|^4.}
\]

对于一般 Bregman 损失，还需在相应输出线段上验证 $0\preceq\nabla^2\phi\preceq M I$，才能得到

\[
D_\phi(F(\theta_0+\Delta),y_0)
\le\frac{ML^2}{8}\|\Delta\|^4.
\]

所以不带 $M$ 的常数 $L^2/8$ 特指平方欧氏输出损失，或已经独立证明 $M\le1$ 的情形。

若投影或数值求解只满足近似保持关系，则适用

\[
\frac12\|F(\theta_0+\Delta)-F(\theta_0)\|^2
\le\frac12
\left(\|J_0\Delta\|+\frac L2\|\Delta\|^2\right)^2.
\]

近似低曲率投影不能未经检验就按精确 nullspace 编辑计为纯四次误差。采用近似曲率矩阵或低秩近似时，其误差需要进入这里的 $\|J_0\Delta\|$ 或相应加权残差。

### 为什么 C1 本身不够

取 $0<\gamma<1$，标量输出 $F(t)=t|t|^\gamma$。它是 $C^1$，且 $DF(0)=0$；中心平方损失的 Hessian 确实为零。但保持损失为 $\frac12|t|^{2+2\gamma}$，不能在零邻域用一个有限常数乘 $|t|^4$ 来控制。缺少的条件正是 Jacobian 的 Lipschitz 连续性。

反过来，$F(\theta_1,\theta_2)=\theta_1+\frac12\theta_2|\theta_2|$ 是 $C^1$ 而非全域 $C^2$，其 Jacobian 是 $1$-Lipschitz。在原点沿 $\Delta=(0,t)$ 编辑，平方保持损失恰为 $t^4/8$，说明该常数可以达到，同时并不需要全域二阶可微。

## 4. 何时能够改善一个新目标

若新目标 $\mathcal E$ 在基点可微，令 $g=\nabla\mathcal E(\theta_0)$，并令 $P$ 为 $\ker J_0$ 的正交投影。若 $Pg\ne0$，则对足够小的 $t>0$，方向

\[
\Delta=-tPg
\]

满足线性保持条件，同时

\[
\mathcal E(\theta_0+\Delta)-\mathcal E(\theta_0)
=-t\|Pg\|^2+o(t).
\]

这给出局部目标下降与保留面板四次误差之间的一个充分条件。若 $Pg=0$，或者参数盒、结构约束不允许该方向，就没有这样的第一阶改善保证。维数大也不自动保证存在对任务有用的保持方向。

这些结论以已知的 $J_0$、局部 $L$、曲率界及足够小的可信步长为条件。求 Jacobian、构造投影和检验新目标仍需要计算；定理没有给出“无需梯度就训练整个网络”或同质量墙钟优势。

## 5. 对本轮 HCSN 原型的适用范围

本轮数学模型使用固定近似表、$C^1$ 内向恢复场、固定输入切换时刻和明示的初态政策：固定 margin，或者显式包含物理初态的反解链。清洁、匹配校准且边界幅度远离零时，边界反解可通过隐函数定理求导；在参数盒内部、轨迹与阶段仍处于已定义域的小邻域内，有限时间连续流以及声明的 SSPRK3 离散映射具有所需的一阶参数导数。参数盒边缘上的编辑还必须满足可行方向约束。

因此第 2 节的中心 Hessian 结构可以用于这个模型，不必先宣称财务接触延拓或恢复力处处二阶可微。第 3 节的定量四次界则仍需在具体输出、具体参数球和具体演化时长上提供 Jacobian Lipschitz 常数 $L$。本轮没有给出一个全网络、全训练域的 $L$；已有的状态域、消息斜率或单坐标导数界不能直接替代它。

当前浮点 Newton 反解和隐式一阶链已经在有限实例上通过完整重积分差分检查。这是数值一致性证据，不把有限迭代程序和精确实数隐函数之间的误差自动升级为全域二阶误差证明。带噪声硬饱和的接收策略也不满足此处的全邻域 $C^1$ 前提，需单独处理。

在清洁 decoded wire 中，发送变换与接收校准对 $e$ 的直接通信导数抵消；单元内部的权益、风险、边界输运和绝对读出仍有 $e$ 的效应。构造编辑 Jacobian 时应保留这些项，不能把通信链中的抵消误写成整个网络不依赖 $e$。

最后，$F$ 若只包含有限保留面板，上述保证只控制该面板的输出。它不自动覆盖未见数据、所有模态、完整能力分布或长期流稳定性。HIA 可以记录基点、面板、Jacobian 来源、编辑约束和回读结果，但日志或验证状态本身不能产生缺失的曲率常数与任务效果证明。
