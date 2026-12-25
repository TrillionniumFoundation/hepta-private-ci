# 一般 NDU 的一个可线性化 Brownian BSDE 子类

## 1. 结论和范围

本文给出一个条件明确的标量变换定理，不声称任意递归 NDU、任意神经生成元或整个连续控制问题已经可解。固定变换可以把每一条合法策略下的特定非线性 BSDE 化为线性 BSDE；策略最优化、物理预算、根随机选择和数值证明仍是分别需要满足的条件。

核心结论是：对一个 epoch 内共同固定、导数处处非零的单调变换 \(\phi\)，恰当的生成元形式为
\[
f(t,h,y,z,a)=
\frac{\alpha(t,h,a)\phi(y)+\beta(t,h,a)}{\phi'(y)}
+\frac{\phi''(y)}{2\phi'(y)}\|z\|^2. \tag{1}
\]
这个结论在同一物理概率下成立，不作改变概率测度的替换。

根混合始终使固定物理轨迹统计量的期望线性。需要另证的是根递归效用采用同一 \(\phi\) 的聚合方式，以及选择信息的揭示时刻与 BSDE 信息结构相容。只有满足这些条件，变换后的标量列才能直接进入物理预算 LP。

## 2. 定义和不可省略的条件

取有限时域 \([0,T]\)，给定物理概率 \(P\)、过滤 \((\mathcal F_t)\) 和 \(m\) 维 Brownian motion \(B\)。固定一个合法、非预见的可预测控制 \(a\)。考虑
\[
dY_t=-f(t,H_t,Y_t,Z_t,a_t)\,dt+Z_t\cdot dB_t,\qquad Y_T=G. \tag{2}
\]
这里 \(Y\) 为标量，\(Z\in\mathbb R^m\)，\(H_t\) 是该控制器可使用的物理历史或已经证明充分的状态。

取开区间 \(I\subseteq\mathbb R\)，要求：
- \(G\in I\)，且待讨论的解全过程保持 \(Y_t\in I\)。
- \(\phi:I\to J=\phi(I)\) 属于 \(C^2\)，并且 \(\phi'(y)\ne0\) 对所有 \(y\in I\) 成立。因此 \(\phi\) 严格单调，逆函数 \(\psi=\phi^{-1}:J\to I\) 也为 \(C^2\)。
- \(\phi\) 在整个 epoch、所有合法历史及行动之间共同固定，不依赖 \(t,h,a\)、策略权重或训练参数的当前变化。
- \(\alpha,\beta\) 为原始可预测系数；在固定 \(t,h,a\) 后不再依赖待求 \(y,z\)。物理历史核不通过未声明的 \(Y,Z\) 反馈把这些系数重新变成隐式未知量。
- 所有随机积分、时间积分和终端值属于所选解类；局部 Itô 恒等式升级为条件期望时，还须下面明确给出的真鞅或一致可积条件。

严格单调的 \(C^2\) 本身不保证导数非零，例如 \(y^3\) 在0处导数为0。本稿的除法、逆变换和 \(Z\) 恢复不能直接覆盖这种点。

物理核、行动许可和成本规则必须在 epoch 内固定。允许控制依赖合法的过去信息；不允许把未来终端质量、隐藏奖励或混合抽签结果在其实际揭示前交给控制器。

## 3. 变换定理：必要性、充分性和逆向恢复

设
\[
U_t=\phi(Y_t),\qquad \widetilde Z_t=\phi'(Y_t)Z_t.
\]
Itô 公式逐项给出
\[
dU_t=
\left[-\phi'(Y_t)f(t,H_t,Y_t,Z_t,a_t)
+\tfrac12\phi''(Y_t)\|Z_t\|^2\right]dt
+\widetilde Z_t\cdot dB_t. \tag{3}
\]
因此，要求对允许的每一个 \(t,h,a\)、所有 \(y\in I,z\in\mathbb R^m\) 都有
\[
dU_t=-(\alpha_tU_t+\beta_t)\,dt+\widetilde Z_t\cdot dB_t \tag{4}
\]
的漂移恒等式，等价于
\[
\phi'(y)f(t,h,y,z,a)-\tfrac12\phi''(y)\|z\|^2
=\alpha(t,h,a)\phi(y)+\beta(t,h,a),
\]
再除以非零的 \(\phi'(y)\)，恰为(1)。这同时证明充分性与该“对所有 \(y,z\)”命题的必要性。若只在一条实际解轨道上核相等，只能得到沿该轨道的充分条件，不能据此断言生成元全域具有(1)。

反过来，设(4)有解，且 \(U_t\in J\)。令
\[
Y_t=\psi(U_t),\qquad Z_t=\frac{\widetilde Z_t}{\phi'(Y_t)}.
\]
利用
\[
\psi'(u)=\frac1{\phi'(\psi(u))},\qquad
\psi''(u)=-\frac{\phi''(\psi(u))}{(\phi'(\psi(u)))^3},
\]
对 \(\psi(U_t)\) 使用 Itô 公式，其漂移正好是(2)中的 \(-f\)，终端为 \(G\)。逆向结论仍要求恢复出的 \(Y,Z,f\) 满足原解类的可积性；接近 \(\phi'=0\) 或区间端点时不能省略此项。

这给出两个指定可积解类之间的一一对应。它不单凭代数公式证明所有终端分布下的存在、唯一性或稳定性。

## 4. 积分因子及原物理概率表示

固定策略，记
\[
D_t=\exp\!\left(\int_0^t\alpha_s\,ds\right)>0.
\]
要求 \(\int_0^T|\alpha_s|ds<\infty\) 几乎处处。乘积公式给出
\[
d(D_tU_t)=-D_t\beta_t\,dt+D_t\widetilde Z_t\cdot dB_t.
\]
故
\[
M_t=D_tU_t+\int_0^tD_s\beta_s\,ds
\]
是局部鞅。若它是真鞅并具有所需条件期望，例如随机积分平方可积，或经局部化后一致可积，且终端和费用绝对可积，则
\[
U_t=
E_P\!\left[
\frac{D_T}{D_t}\phi(G)
+\int_t^T\frac{D_s}{D_t}\beta_s\,ds
\ \middle|\ \mathcal F_t\right]. \tag{5}
\]
指数的符号是 \(+\int\alpha\)。若要表达正折现率 \(\delta\)，应设 \(\alpha=-\delta\)，不能把(5)自行换为负指数。

从条件期望反建 BSDE 解，还需上述鞅在实际过滤下具有 Brownian 随机积分表示。过滤若含额外正交鞅或未建模的跳变，不能默认它们由 \(Z\cdot dB\) 表示。

一个确实闭合的有界子类是：\(\alpha=\beta=0\)，Brownian 鞅表示可用，且 \(G\) 落在 \(I\) 的紧子区间内。此时 \(U_t=E[\phi(G)\mid\mathcal F_t]\) 落在 \(J\) 的紧子区间；逆函数及其一阶导数有界，鞅表示的平方可积性可传给恢复的 \(Z\)。于是
\[
Y_t=\phi^{-1}\!\left(E[\phi(G)\mid\mathcal F_t]\right) \tag{6}
\]
确实给出这一可积解类中的解，而不只是形式变换。

一般 \(\alpha,\beta\) 下，即使终端在 \(J\)，(5)也可能离开 \(J\)。范围检查是实质条件，见第9节的反例。

## 5. 对给定 \(F+q\|z\|^2\) 的可检验判据

设生成元已写成
\[
f(t,h,y,z,a)=F(t,h,y,a)+q(y)\|z\|^2,
\]
其中 \(q\) 在 \(I\) 连续。先解
\[
\frac{\phi''}{2\phi'}=q.
\]
对任意 \(y_0\in I\)、常数 \(K\ne0,B\)，全部非退化解为
\[
p(y)=K\exp\!\left(2\int_{y_0}^yq(v)\,dv\right),\qquad
\phi(y)=B+\int_{y_0}^y p(u)\,du. \tag{7}
\]
证明：令 \(p=\phi'\)，方程是 \(p'=2qp\)，积分得到(7)；反向直接求导成立。\(K\) 的符号决定单调方向，同一 \(q\) 的解仅相差非零仿射变换。

解出 \(\phi\) 还没有完成线性化。必须对每个 \(t,h,a\) 核
\[
y\longmapsto\phi'(y)F(t,h,y,a)
\quad\text{在变量 }\phi(y)\text{ 上为仿射函数}. \tag{8}
\]
即存在不依赖 \(y\) 的 \(\alpha,\beta\)，使 \(\phi'F=\alpha\phi+\beta\) 在整个指定域成立。

不要求 \(F\) 可微时，可固定不同的 \(y_0,y_1\) 决定唯一的斜率和截距，再核所有 \(y\) 的同一等式；有限采样点不能替代全域核验。若 \(F\) 对 \(y\) 为 \(C^1\)，(8)等价于
\[
F_y(t,h,y,a)+2q(y)F(t,h,y,a)=\alpha(t,h,a)
\quad\text{与 }y\text{ 无关}. \tag{9}
\]
证明：\((\phi'F)'/\phi'=F_y+2qF\)。该比值为常数时积分得到(8)；反向由(8)求导即得。

如果实际二次系数是 \(q(t,h,y,a)\)，而两个合法历史或行动在共同的 \(y\) 域上要求不同的系数，则同一个固定 \(\phi''/(2\phi')\) 不可能同时匹配。状态或行动相关并非一概不可能，但必须在共同域满足同一比值；不能凭每个局部分别可变换就拼成一个全局固定变换。

## 6. 三个准确例子

### 6.1 Entropic：\(\phi(y)=e^{-\eta y}\)

固定 \(\eta>0\)，\(I=\mathbb R,J=(0,\infty)\)，并且
\[
\phi'=-\eta e^{-\eta y},\qquad
\frac{\phi''}{2\phi'}=-\frac{\eta}{2}.
\]
匹配生成元为
\[
f=-\frac{\alpha}{\eta}-\frac{\beta}{\eta}e^{\eta y}
-\frac{\eta}{2}\|z\|^2. \tag{10}
\]
尤其 \(\alpha=\beta=0\) 时，
\[
Y_t=-\eta^{-1}\log E[e^{-\eta G}\mid\mathcal F_t].
\]
在本稿 \(dY=-fdt+Z\,dB\) 的符号约定下，风险厌恶 entropic 的二次生成元是负号。

若 \(\beta=0,\alpha=-\eta r(t,h,a)\)，则
\[
f=r-\tfrac12\eta\|z\|^2,\qquad
U_0=E_P\!\left[\exp\!\left(-\eta\left(G+\int_0^T r_sds\right)\right)\,\middle|\,\mathcal F_0\right]. \tag{11}
\]
这里保留原 BSDE 的初始信息 \(\mathcal F_0\)。本文只在 \(\mathcal F_0\) 平凡，或在已明确固定初始信息的条件概率问题中以 \(E\) 作简写时，省略该条件。信息揭示前的值须另按第7节的 \(0-\) chance 边界定义，不能把揭示后的 \(U_0\) 直接视为无条件根值。

这准确恢复已审的总奖励指数矩。一般非零 \(\beta\) 的变换目标还含 \(\int D\beta\)，不能继续直接称为同一个总奖励指数矩。

### 6.2 正域 CRRA：\(\phi_\gamma(y)=y^{1-\gamma}/(\gamma-1)\)

取 \(y>0,\gamma\ne1\)，通常的风险厌恶参数取 \(\gamma>0\)。此处故意使用递减的负效用约定：
\[
\phi_\gamma'=-y^{-\gamma},\qquad
\frac{\phi_\gamma''}{2\phi_\gamma'}=-\frac{\gamma}{2y}.
\]
所以
\[
f=\frac{\alpha y}{1-\gamma}-\beta y^\gamma
-\frac{\gamma}{2y}\|z\|^2. \tag{12}
\]
\(\gamma>1\) 时 \(J=(0,\infty)\)；\(\gamma<1\) 时 \(J=(-\infty,0)\)。两种情况下 \(\phi_\gamma\) 都递减。变换列可能为负，不能沿用 entropic moment 的正数假设。

\(\alpha=\beta=0\) 且所需范围和可积性成立时，
\[
Y_t=\left(E[G^{1-\gamma}\mid\mathcal F_t]\right)^{1/(1-\gamma)}. \tag{13}
\]
例如 \(\gamma=2\) 是条件调和平均，生成元为 \(-\|z\|^2/y\)。这只是所选生成元的解，不声称任意 CRRA 型递归 NDU 都具有(12)。

### 6.3 Log：\(\phi(y)=-\log y\)

在 \(y>0\) 上，\(J=\mathbb R\)，并且
\[
\phi'=-1/y,\qquad \frac{\phi''}{2\phi'}=-1/(2y).
\]
故准确生成元为
\[
f=\alpha y\log y-\beta y-\frac1{2y}\|z\|^2. \tag{14}
\]
\(\alpha=\beta=0\) 时，\(Y_t=\exp(E[\log G\mid\mathcal F_t])\) 是条件几何平均。反变换保持正值，并不自动给出原 \(Y,Z\) 的全部可积性。

### 6.4 CRRA 的 log 极限必须先中心化

原 \(\phi_\gamma\) 有发散常数 \(1/(\gamma-1)\)，不能声称它本身收敛到 \(-\log y\)。应使用
\[
\psi_\gamma(y)=\frac{y^{1-\gamma}-1}{\gamma-1}\longrightarrow-\log y. \tag{15}
\]
该收敛及前两阶导数在任意正紧区间上一致。平移变换后，线性 BSDE 的截距也要改变：
\[
\bar\beta_\gamma=\beta_\gamma+\frac{\alpha_\gamma}{\gamma-1}.
\]
若固定有限的 \(\bar\beta_\gamma\to\bar\beta\)、\(\alpha_\gamma\to\alpha\)，则
\[
F_\gamma
=\alpha_\gamma\frac{y^\gamma-y}{\gamma-1}
-\bar\beta_\gamma y^\gamma
\longrightarrow \alpha y\log y-\bar\beta y.
\]
若保持未经补偿的原 \(\beta_\gamma\) 和非零 \(\alpha\) 不变，一般不存在这个有限 log 极限。中心化是同一 \(Y\) 的坐标变换，不能同时偷偷保留不相容的旧截距。

## 7. 根随机选择：揭示时刻与聚合器

先固定根选择之前的信息 \(\mathcal F_{0-}\)。独立于未来环境随机性，根以权重 \(x_j\) 抽取完整合法策略 \(J=j\)；抽签在 \(0+\) 揭示给控制器，后续策略可以记住它。对固定初始信息，每一列是
\[
u_j=E_j\!\left[D_T\phi(G)+\int_0^TD_s\beta_sds
\ \middle|\ \mathcal F_{0-}\right],\qquad
c_j=E_j[C\mid\mathcal F_{0-}]. \tag{16}
\]
所有列的物理规则和条件来源在选择 \(x\) 前固定。

若根边界明确规定使用同一变换聚合：
\[
Y_{0-}(x)=\phi^{-1}\!\left(E[\phi(Y_{0+}^{J})\mid\mathcal F_{0-}]\right), \tag{17}
\]
则
\[
\phi(Y_{0-}(x))=\sum_jx_ju_j,\qquad E[C]=\sum_jx_jc_j. \tag{18}
\]
证明：在每个 \(J=j\) 条件下使用(5)，再对独立根选择取全期望。对于有限列，每个 \(u_j\in J\)，而 \(J\) 为区间，故其凸组合也在 \(J\)。

(17)是明确的初始 chance 边界合同，不是从没有该边界的 Brownian BSDE 自动推出来的。若 \(J\) 已属于原 \(\mathcal F_0\)，则 \(Y_0\) 是按 \(J\) 条件化的随机量，BSDE 自身没有替选择之前的评价者指定聚合器。若 \(J\) 尚未揭示，不能先按 \(j\) 调用不同策略而声称没有增加信息。

如果混合选择有时间、费用或状态更新，须在列与边界中记入。可固定的逐列成本可以并入 \(c_j\)；取决于整个权重向量的非线性抽样/编码开销不能凭空消失。若物理核本身随混合权重改变，固定列表示也需要重建。

根在输入揭示前评价时，每一列还要包含原输入分布和条件控制；不能把各输入的条件 \(Y_0\) 作算术平均，也不能给每个输入自动复制一份总预算。

## 8. 物理预算 LP 的准确范围

给定有限的固定合法列库、有限 \(u_j,c_j\) 和非空可行集
\[
X=\{x\ge0:\mathbf1^\top x=1,\ Cx\le b\},
\]
若 \(\phi'<0\)，最大化根 \(Y\) 等价于
\[
u^\star=\min_{x\in X}\sum_jx_ju_j
=\max_{\lambda\ge0}\left[\min_j(u_j+\lambda^\top c_j)-\lambda^\top b\right]. \tag{19}
\]
若 \(\phi'>0\)，则为
\[
u^\star=\max_{x\in X}\sum_jx_ju_j
=\min_{\lambda\ge0}\left[\max_j(u_j-\lambda^\top c_j)+\lambda^\top b\right]. \tag{20}
\]
有限 LP 的强对偶适用，不要求 Slater。可行集紧，最优值可取；取最优极点，正分量数不能超过归一化与活跃预算行的秩，所以存在支持至多 \(d+1\) 的最优混合。\(u_j\) 的正负不影响这些 LP 论证。

“完整列库”必须指明相对于哪个策略类。有限合法历史树可枚举完整纯策略表；一般 Brownian 历史上的全部可预测控制并非有限列库。有限神经策略库的 LP 只保证这个库允许根混合后的最优性，不自动保证连续全策略或共享神经参数类的全局最优。

根随机混合须被原策略类允许。若另做逐状态动态规划，合法类还须允许按观察历史拼接策略，并具备充分状态、条件可测选择和相应 DPP。共享参数、跨历史耦合许可或隐藏信息都可能使逐节点最小化不合法。固定策略的线性化不等于受控最优化本身成为线性微分方程。

物理成本不能误乘积分因子。用于(19)的 oracle 是
\[
E\!\left[D_T\phi(G)+\int_0^TD_s\beta_sds+\lambda^\top C\right]. \tag{21}
\]
直接把 \(\beta\) 改为 \(\beta+\lambda^\top c\) 会得到 \(\int D_s\lambda^\top c_sds\)，通常不是所需物理期望费用；把终端成本加进 \(\phi(G)\) 也会被 \(D_T\) 加权。可把当前 \(D_t\) 作为额外正权重状态，分别累计 \(D_t\beta_t\) 和未加权物理费用，但这种后继控制求解仍需独立闭合。

## 9. 不能省略的反例

### 9.1 解出二次系数仍不够

取 \(q=0,F(y)=y^2\)，在任一非退化开区间上要求全域线性化。由 \(\phi''=0\) 得 \(\phi(y)=ay+b,a\ne0\)。于是 \(\phi'F=ay^2\) 不可能是 \(\phi(y)\) 的仿射函数。故任意神经漂移即使没有二次 \(Z\) 项，也不自动属于本子类。

更一般地，若 \(f\) 含非零 \(\|z\|^4\) 项，同一固定标量 Itô 变换只提供二次校正，不能对全部 \(z\) 消掉四次项。带线性 \(z\) 项的测度变换也不是本稿同一物理概率的定理。

### 9.2 不同行动的风险曲率冲突

在同一 \(I\) 和同一允许的 \(y,z\) 域，两行动分别要求 \(q_0(y)=0,q_1(y)=-1/2\)。同一 \(\phi''/(2\phi')\) 不可能同时为两者。这是固定变换的直接阻断，不可用分别选取 \(\phi_a\) 后忽略切换项来绕开。

### 9.3 线性解离开变换范围

令 \(\phi(y)=e^{-y}\)、\(T=2\)、\(\alpha=0,\beta=-1,G=0\)。匹配生成元为
\[
f(y,z)=e^y-\tfrac12\|z\|^2.
\]
满足真鞅表示的线性解唯一为 \(U_t=t-1\)，在 \(t\le1\) 不属于 \((0,\infty)\)。因此不存在覆盖整个 \([0,2]\) 且满足本稿可积对应条件的有限实值 \(Y=-\log U\)。终端合法和生成元代数匹配不能替代范围/存在性证明。

### 9.4 根聚合器不匹配

取 \(\phi(y)=e^{-\eta y}\)，两列在揭示后的确定值为 \(0,\log4/\eta\)，各半选择。同一 \(\phi\) 的兼容根值为 \(\log(8/5)/\eta\)；若另外规定根目标为 \(E[Y_{0+}^{J}]\)，值却是 \(\log2/\eta\)。所以后者不能冒用同一指数矩 LP 的效用值。

这个反例只否定“可无条件沿用同一 \(\phi\)”；算术根聚合器本身可能有另一种线性表示。没有据此断言所有非 entropic 根聚合器都不可能线性化。

## 10. 一般效用间隙必须使用实际逆函数

设 \(\phi\) 递减，真实可行候选的变换值为 \(u_\pi\)，且有效上下界满足
\[
L\le u^\star\le u_\pi\le U_{\rm bd},\qquad [L,U_{\rm bd}]\subset J.
\]
则
\[
\phi^{-1}(U_{\rm bd})\le Y_\pi\le Y^\star\le\phi^{-1}(L),\qquad
0\le Y^\star-Y_\pi\le\phi^{-1}(L)-\phi^{-1}(U_{\rm bd}). \tag{22}
\]
证明仅使用逆函数递减性；全策略下界与可行候选上界的来源仍须按实际策略类证明。若端点不在逆函数域，不能截成合法数值。紧区间上还可用
\[
Y^\star-Y_\pi\le (U_{\rm bd}-L)
\sup_{u\in[L,U_{\rm bd}]}|(\phi^{-1})'(u)|.
\]
递增情形则需 \(L\le u_\pi\le u^\star\le U_{\rm bd}\)，间隙界为 \(\phi^{-1}(U_{\rm bd})-\phi^{-1}(L)\)。

具体地：
- entropic 的逆为 \(-\log u/\eta\)，才得到 \(\log(U_{\rm bd}/L)/\eta\)，且必须 \(L>0\)。
- log 变换 \(-\log y\) 的逆为 \(e^{-u}\)，间隙为 \(e^{-L}-e^{-U_{\rm bd}}\)，上下界不必为正。
- 未中心化 CRRA 的逆为 \([(\gamma-1)u]^{1/(1-\gamma)}\)，必须 \((\gamma-1)u>0\)，间隙是相应两项之差。
- 中心化 CRRA 的逆为 \([1+(\gamma-1)u]^{1/(1-\gamma)}\)，括号必须为正。

因此不能把旧 entropic 的对数比界作为一般 NDU 的通用效用损失公式。数值实现还需按实际单调方向对逆函数、根和幂作向外界定。

## 11. Jump 和时间/状态相关变换不自动继承

本文主定理只有 Brownian 部分。若改用补偿 Poisson 表示
\[
dY=-fdt+Z\,dB+\int K(e)\,\widetilde N(dt,de),
\]
则 Itô 漂移另含
\[
\int[\phi(y+K(e))-\phi(y)-\phi'(y)K(e)]\,\nu(de),
\]
跳鞅的幅度是 \(\phi(y+K(e))-\phi(y)\)。在这个明确的补偿约定下，匹配(4)的漂移需要把上式除以 \(\phi'(y)\) 后加进生成元(1)，而且还须 \(y+K(e)\in I\)、非局部项可积及对应的解/鞅条件。这里只记录必要的非局部改项，没有证明一般 jump NDU 的全域线性化。

初始根 chance 边界(17)是单独规定的信息/效用合同，不等于已经证明了时域内部任意跳变。若允许 \(\phi(t,h,y)\)，Itô 公式还会出现时间、状态和共同噪声交叉项；不能只套(1)。

## 12. 与已有交付的关系和实际状态

本稿的逐项推导使用本任务给定的 BSDE 符号约定。有限策略根混合、物理预算 LP 和上下界范围与以下已交付数学审阅接合：
- /home/qian-qi/.cache/ndu-entropic-physical-budget-independent-review-282018167c22-v1/REVIEW_ZH.md；SHA256 357c74a42d7975bf65429bb5ba68ce5612e13a2baa8dfce3d51b0da9cbe794c8。
- 同根 supplement_v1/REVIEW_ZH.md；SHA256 7504a4172c56b47753bd6ed5b33831c8934872457992534e2a09c6ed860ff523。
- 已读主稿 NDU_ENTROPIC_PORTFOLIO_METHOD_ZH.md 的历史版本为19,935 B，SHA256 969b1e2fc1289d35d420e1e5643a0b5213545160eb485b8e2b82f36d49705c5e；不把它后来可能的文字修订冒充同一字节。

本文没有运行 BSDE、LP、数值积分、模型、AST、SMT、H 或 Git；没有把有限参考实验的实际结果作为本定理的证明。后继可执行工作应先选择确实满足(1)、范围及信息条件的具体生成元，再单独确定参考误差与实际物理成本，不能把这一子类结论提升为一般递归 NDU 已解。
