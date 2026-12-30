# 概率相关风险边际：方差归一化凸域与两后继矩形投影

状态：独立 V4 理论与接口候选，SOURCE_ONLY。本文不改已冻结 V3，不运行候选、区间重算、求根、模型或 H。V3 父包为 b05f65595f92a0b7b2971e62c78904dbf89b86c3；完整身份及只读副本见 PARENT_IDENTITIES.json。本文不使用 V2/V3 实际数值选择 R、概率约束或阈值。

## 1. 对象、共同事件与全路径条件

固定有限支持 \(i=1,\ldots,K\)，同一动作的真实概率 \(p\in\Delta_K\)、时长 \(h>0\)、风险参数 \(\beta\ge0\)、费用和 driver。两个 continuation 向量为 \(Y^b,Y^c\)，令
\[
Y_t=(1-t)Y^b+tY^c,\quad D_i=Y_i^c-Y_i^b,\quad
F_h(Y)=p^\top Y-h\beta\left(\sqrt{1+\operatorname{Var}_p(Y)/h}-1\right).
\tag{P1}
\]

p 在 t 积分期间固定。这里是完整联合 outcome 形成的同一标量 Y；不把模态独立化或删除协方差。一个已证 R 须覆盖两个端点及整条线段的完整支持范围，并令
\[
c=\beta R\in[0,1].
\tag{P2}
\]
c 是无量纲范围系数，不是阶段费用。原 R349 的 I=[−1,0]、β=1/4 未扩展；一般推论允许 c≤1，但不改变原运行 profile。

可用概率集合 \(P\subseteq\Delta_K\) 是原共同事件 E₀ 上保证包含真实 p 的非空多面体。例如把原冻结 critic 的均值和 raw second-moment 区间写成线性上下约束，统一成 \(Ap\le b\)。系数必须是 calibration 前冻结的同一函数值。不能从方差标签倒推二阶矩、以经验频率点替代 P，或加入真律 counts、新 critic、新集中事件。

每个真实 D_i 已有可靠区间 \([\ell_i,r_i]\)。P、R 和差区间可由同一 E₀ 确定性地产生；后文是 E₀ 发生后的逐点代数推论，不需要另假设选定策略独立于 calibration 数据。同动作取消要求 law、费用、clock、driver 和终端对象相同；不同动作须分别处理其 continuation 修正并保留完整直接差项。

## 2. 更精确的概率相关边际

设 \(\mu_t=p^\top Y_t\)、\(s_t=\sqrt{1+\operatorname{Var}_p(Y_t)/h}\)。直接微分 P1 得
\[
\partial_{Y_i}F_h(Y_t)
=p_i\left(1-\beta\frac{Y_{t,i}-\mu_t}{s_t}\right).
\tag{P3}
\]
由于
\[
Y_{t,i}-\mu_t=\sum_{j\ne i}p_j(Y_{t,i}-Y_{t,j}),
\qquad |Y_{t,i}-\mu_t|\le(1-p_i)R,
\]
再用 \(s_t\ge1\)，定义积分权重
\[
w_i=\int_0^1\partial_{Y_i}F_h(Y_t)\,dt,
\]
中心化给 \(\sum_iw_i=1\)，P2 给 \(w_i\ge0\)，并且
\[
\boxed{
p_i-cp_i(1-p_i)\le w_i\le p_i+cp_i(1-p_i).
}
\tag{P4}
\]
真实风险差满足
\[
F_h(Y^c)-F_h(Y^b)=w^\top D.
\tag{P5}
\]
P4 比 V3 的 \((1-c)p_i\le w_i\le(1+c)p_i\) 更强。p_i=0 时 w_i=0，p_i=1 时 w_i=1；这里没有除以 p_i。

## 3. 一般有限 K：非空紧凸域和 SOCP 表示

定义对称二次松弛域
\[
\mathcal C(P,c)=\left\{(p,w):
p\in P,\ w\in\Delta_K,\
(1-c)p_i+cp_i^2\le w_i\le(1+c)p_i-cp_i^2
\quad\forall i\right\}.
\tag{P6}
\]

下端是凸二次函数，上端是凹二次函数；其 epigraph/hypograph 与两个 simplex、线性 P 相交仍凸。变量在 [0,1]，故集合闭且有界。只要 P 非空，任取 p∈P、w=p 即可行，所以该集合非空且紧。

对固定差区间，最强 P6 松弛界为
\[
L_{\rm quad}=\min_{(p,w)\in\mathcal C}\ell^\top w,\qquad
U_{\rm quad}=\max_{(p,w)\in\mathcal C}r^\top w.
\tag{P7}
\]
线性目标在非空紧凸域上取得最值。真实 D 与 w 的可实现性关系没有全部保留，故 P7 是松弛外界，不是一般真实 NDU 最值。

P6 是凸 QCQP，也有不需要无理常数的旋转锥表示。规定
\[
\mathcal Q_{\rm rot}=\{(a,b,z):a\ge0,\ b\ge0,\ 2ab\ge z^2\}.
\]
令 \(t_i^-=w_i-(1-c)p_i\)、\(t_i^+=(1+c)p_i-w_i\)，两个二次约束分别等价于
\[
(t_i^-,c/2,cp_i)\in\mathcal Q_{\rm rot},\qquad
(t_i^+,c/2,cp_i)\in\mathcal Q_{\rm rot}.
\tag{P8}
\]
c>0 时，平方条件给 \(ct_i^\pm\ge c^2p_i^2\)，即 \(t_i^\pm\ge cp_i^2\)。c=0 时，锥给两个 \(t_i^\pm\ge0\)，合起来为 w=p，仍与 P6 等价。该表示只说明数学问题类别，不声称已有特定 solver、HIA opcode 或执行资格。

真实权重在 E₀ 上属于 \(\mathcal C\)，而 \(\mathcal C\) 是 V3 对称线性松弛的子集。因此精确求得的 P7 不宽于同一 P、同一差区间下的旧域。有限精度 solver 的可行 primal 点不能替代全局外界；可验证接口见第9节。

## 4. 两后继：对称二次域的精确投影

令 p 表示第0后继概率，另一概率为1−p，且 \(p\in[p_L,p_U]\)。P4 对两个分量归一化后给同一个区间
\[
f_c(p)=p-cp(1-p)\le w_0\le
g_c(p)=p+cp(1-p).
\]
两个端点导数分别为 \(1-c+2cp\) 与 \(1+c-2cp\)，均不低于 \(1-c\ge0\)。每个 p 都有 \(f_c(p)\le p\le g_c(p)\)；域非空紧凸。其 w₀ 投影精确为
\[
\boxed{
W_{\rm quad}=
[\,p_L-cp_L(1-p_L),\
p_U+cp_U(1-p_U)\,].
}
\tag{P9}
\]

与 V3 两条仿射端点的差可显式写出：
\[
\begin{aligned}
f_c(p)-(1-c)p&=cp^2,&
f_c(p)-[-c+(1+c)p]&=c(1-p)^2,\\
(1+c)p-g_c(p)&=cp^2,&
[c+(1-c)p]-g_c(p)&=c(1-p)^2.
\end{aligned}
\]
故 P9 区间包含于 V3 的归一化线性投影。两者可能相同，例如 p 区间是[0,1]或 c=0；权重区间更窄也不保证某个差目标严格变窄。

对任一已得的权重区间 \([a,b]\subseteq[0,1]\)，风险差界仍仅需两端仿射优化：
\[
\mathcal L(a,b)=\min_{w\in\{a,b\}}\{w\ell_0+(1-w)\ell_1\},\quad
\mathcal U(a,b)=\max_{w\in\{a,b\}}\{wr_0+(1-w)r_1\}.
\tag{P10}
\]
非负权重使差区间端点选择合法。真实 D 与路径权重的相关性仍被放松，不能把 P10 当作真实可达极值。

## 5. 两后继的有符号路径信息

设第 i 个后继整个路径的已证区间为 \([a_i,b_i]\)，定义
\[
d_t=Y_{t,0}-Y_{t,1},\quad
d_L=a_0-b_1,\quad d_U=b_0-a_1,\quad
R=\max(b_0,b_1)-\min(a_0,a_1).
\]
于是 \(-R\le d_L\le d_t\le d_U\le R\)。两后继方差精确为 \(p(1-p)d_t^2\)。范围界还给 \(\operatorname{Var}(Y_t)\le R^2/4\)：对 Y∈[a,b]，\(\mathbb E[(Y-a)(b-Y)]\ge0\)，故方差≤\((\mu-a)(b-\mu)\le(b-a)^2/4\)。

利用 \(\sqrt{1+x}\le1+x/2\)（x≥0，平方右侧即可验证），得到有理上界
\[
1\le s_t=\sqrt{1+p(1-p)d_t^2/h}
\le S_{\max}:=1+\frac{R^2}{8h}.
\tag{P11}
\]
这个新推论无需计算平方根。令 \(\phi_t=d_t/s_t\)，有符号区间除法给
\[
\phi_-=
\begin{cases}d_L/S_{\max}&d_L\ge0\\d_L&d_L<0,\end{cases}
\qquad
\phi_+=
\begin{cases}d_U&d_U\ge0\\d_U/S_{\max}&d_U<0.\end{cases}
\tag{P12}
\]
所以 \(-R\le\phi_-\le\phi_t\le\phi_+\le R\)。负分子不能使用正分子的分母选择。d 与 s 的相关性被放松，只会扩大外区间。

两后继的 P3 有精确形式
\[
w_0=p-\beta p(1-p)\bar\phi,\qquad
\bar\phi=\int_0^1\phi_t\,dt\in[\phi_-,\phi_+].
\]
每个固定 p 的允许切片为
\[
\underline W(p)=p-\beta\phi_+p(1-p),\qquad
\overline W(p)=p-\beta\phi_-p(1-p).
\]
两端点导数是
\[
1-\beta\phi_+(1-2p),\qquad1-\beta\phi_-(1-2p),
\]
均不低于 \(1-\beta\max(|\phi_-|,|\phi_+|)\ge1-c\ge0\)。每个切片非空、端点连续非减，因此精确投影为
\[
\boxed{
W_{\rm signed}=
[\,p_L-\beta\phi_+p_L(1-p_L),\
p_U-\beta\phi_-p_U(1-p_U)\,].
}
\tag{P13}
\]

这里不能一般地用联合域凸性证明。正确证明是：连续映射
\((p,t)\mapsto(1-t)\underline W(p)+t\overline W(p)\)
把连通紧矩形 \([p_L,p_U]\times[0,1]\) 映成连通紧实区间。端点单调使最小、最大值恰为 P13 两端，所以中间没有缺口。c=1时非严格单调已经足够。

由 \(\phi_+\le R,\phi_-\ge-R\)，逐个 p 有
\[
f_c(p)\le\underline W(p)\le\overline W(p)\le g_c(p).
\]
故 \(W_{\rm signed}\subseteq W_{\rm quad}\subseteq W_{\rm V3}\)。在相同差区间下应用 P10，风险差外界也依次不宽。

## 6. signed 联合域不一定凸：明确反例

对称域 P6 的凸性无误；signed 域却有额外符号区别。若 \(\phi_-\le0\le\phi_+\)，其下端凸、上端凹，联合域仍凸。若 \(\phi_->0\)，上端 \(p-\beta\phi_-p(1-p)\) 是凸函数，其 hypograph 一般不凸；若 \(\phi_+<0\)，下端则是凹函数，其 epigraph 一般不凸。

取完全合法的纸面参数
\[
d_L=d_U=R=h=1,\quad\beta=1/4.
\]
P11–P12 给 \(S_{\max}=9/8\)、\(\phi\in[8/9,1]\)。在 \(p\in[0,1]\) 上，(p,w)=(0,0)与(1,1)都在 signed 域中。但中点(1/2,1/2)违反
\[
w\le p-\frac{2}{9}p(1-p),
\]
因为该右端在 p=1/2 为 \(1/2-1/18<1/2\)。这不是运行结果，而是非凸性的明确反例。

因此一般 K 的对称凸 QCQP/SOCP 接口不能不加证明地替换成 signed 非凸域；两后继 P13 不受影响，因为它已通过单调端点和连通性直接求得投影。

## 7. signed inverse、支配链与退化域

对两个真实 backup 的同一 H，假定其真实值及中间值所在域有
\(0<d_H\le H'(v)\le D_H\)。定义
\[
\tau_-(x)=\begin{cases}x/D_H&x\ge0\\x/d_H&x<0,\end{cases}
\quad
\tau_+(x)=\begin{cases}x/d_H&x\ge0\\x/D_H&x<0.\end{cases}
\]
两个映射连续单调。风险差下端送入τ₋、上端送入τ₊，得到递归 NDU 差外界，在相同输入下保留
\[
I_{\rm signed}\subseteq I_{\rm quad}\subseteq I_{\rm V3}.
\tag{P14}
\]
V3指原归一化线性松弛，再包含于旧weighted与extreme交集。不能省H逆或把风险层常数平移当成H逆平移线性。原R349仍用 \(d_H=7/4,D_H=2\)。

退化与反例边界：

- β=0或R=0时c=0，对称域令w=p；signed公式同样回到该关系。R=0还约束真实路径，不能声称差矩形全部可实现。
- p=0或1给w=0或1；c=1允许端点导数为0，单调证明仍成立。
- 所有D_i是同一精确常数a时风险差恰为a，旧极值界本已精确，故不保证普遍严格收紧。
- 纸面例p=1/4、c=1/4、D=(1,−1)：V3权重为[3/16,5/16]；P9为[13/64,19/64]，风险差为[−19/32,−13/32]，严格窄于V3的[−5/8,−3/8]。但取Yᵇ=(−1,0)、Yᶜ=(0,−1)，两端方差相等，真实风险差仍是点值−1/2。新域依然只是松弛。
- 对负d错误地用d_L/Smax作下端会漏真值。例如d=−1、s=1、Smax=9/8，真φ=−1，错误下端−8/9更大。P12符号分支不可删。
- c>1时非负性与端点单调不再自动成立。例如p−2p(1−p)在[0,1]不是非减，不能只取p端点。当前接口拒绝该范围。
- K>2不能套两后继d=Y₀−Y₁公式。例p=(1/3,1/3,1/3)、Y=(0,0,−1)中d₀₁=0，但Y₀−EY=1/3，所以β>0时第0风险边际小于p₀。忽略第三后继会错；一般K应使用P4/P6或另证完整signed约束。
- p沿路径变动时导数还含law项，D=0也可能有非零风险差。同动作名称不足以替代law及费用/clock身份。

例子均为纸面代数，不是新增候选、测试、科学运行或R349输出。

## 8. 概率事件与事后方法

P4使用原真实p和完整范围；P6、P9、P13仅收紧原E₀上已成立的确定性约束。对每份符合来源/域的数据D和每个满足E₀(D,p)的真实law，真实权重与差值均在所得外集合内。看到旧结果后提出这个推论，不改变逐点全称命题，因此不增加统计失败事件。

不能把“各固定方法分别以1−δ有效”替代共同事件；新critic、样本中心化事件、未覆盖自适应函数、真律筛选或改变费用/目标，都须另证。保留原δ、政策、law、clock、负值及未标定采用成本。数学收紧不是训练收益、V*改进、自然多模态资格或采用许可。

P为空或新旧界相交为空时记录不一致并拒绝，不能以真值修边、取中点或删约束。空集可能来自事件失败、输入错误或实现错误，不仅一种原因。

## 9. 一般K的可复核全局下界，不假设强对偶

一般K的求解须保方向：可行primal点给最小化问题的上界，不能冒充P7安全下界。以下任何合法乘子都给全局下界，不依赖Slater或solver最优状态。

把P写作 \(p\in\Delta_K,\ Ap\le b\)，先最小化 \(\ell^\top w\)。定义
\[
g_i^-=cp_i^2+(1-c)p_i-w_i\le0,\quad
g_i^+=cp_i^2-(1+c)p_i+w_i\le0.
\]
任选非负乘子 \(\alpha\ge0,\eta_i^-\ge0,\eta_i^+\ge0\) 和等式乘子 \(t_p,t_w\in\mathbb R\)，在盒 \(\mathcal X=[0,1]^{2K}\) 上令
\[
\begin{aligned}
\mathcal L(p,w)
={}&\ell^\top w+\alpha^\top(Ap-b)
+t_p(\mathbf1^\top p-1)+t_w(\mathbf1^\top w-1)\\
&+\sum_i\{\eta_i^-g_i^-+\eta_i^+g_i^+\}.
\end{aligned}
\]
对P6每个可行点，\(\mathcal L(p,w)\le\ell^\top w\)，故 \(\inf_{\mathcal X}\mathcal L\) 是P7最小值下界。盒约束使该下界有限，无需附加stationarity条件。

令
\[
\begin{aligned}
a_i&=c(\eta_i^-+\eta_i^+)\ge0,\\
b_i^\star&=(A^\top\alpha)_i+t_p
 +(1-c)\eta_i^--(1+c)\eta_i^+,\\
d_i^\star&=\ell_i+t_w-\eta_i^-+\eta_i^+.
\end{aligned}
\]
\(b_i^\star\) 与右端向量b不同。拉格朗日函数按p_i与w_i分离。精确盒上二次最小值为
\[
\psi(a,b)=\min_{0\le x\le1}(ax^2+bx)
=\begin{cases}
\min(0,b),&a=0,\\
0,&a>0,\ b\ge0,\\
a+b,&a>0,\ b\le-2a,\\
-b^2/(4a),&a>0,\ -2a<b<0.
\end{cases}
\tag{P15}
\]
分支在交界一致，仅a>0时除以a。用顶点位置或配方即可证明。因此
\[
\boxed{
\mathcal D_\ell=
-\alpha^\top b-t_p-t_w+
\sum_i\{\psi(a_i,b_i^\star)+\min(0,d_i^\star)\}
\le L_{\rm quad}.
}
\tag{P16}
\]
输入及乘子为有理数时，P15/P16无需sqrt或浮点优化即可复核。binary64数可按精确dyadic解释；区间实现则须给经过验证的外向下端，不能取中点。

对上界，换目标为−r，独立取得 \(\mathcal D_{-r}\)，则 \(U_{\rm quad}\le-\mathcal D_{-r}\)。两目标可用不同乘子，分别完整记录。若已有旧有效风险界[Lold,Uold]，可返回
\[
[\max(Lold,\mathcal D_\ell),\ \min(Uold,-\mathcal D_{-r})].
\]
较弱乘子也不会放宽旧界；空交集拒绝。

精确最优值在几何上不宽于旧域；有限容差或非最优乘子本身不保证严格改善。可另核精确可行(p,w)，用primal值与dual界记录优化gap；它是松弛问题的gap，不是真实NDU gap。未找到可行点不能直接标域为空，未收敛不能改成已最优。

p_i=0、c=0或重复约束可能使严格可行性失败，但P16弱对偶仍成立。本文不借未经核验的强对偶、solver residual或舍入stationarity声称严格安全。

## 10. 可实现接口：数学状态与运行状态分开

本次只规定接口，不提供新执行入口或修改V3。

**输入。** 必须有固定的state/action/support顺序、law与费用/clock/driver身份、原共同事件及两冻结critic来源、精确概率约束P、差区间、覆盖整个比较路径的后继值区间、β与h，以及signed inverse的已证真实值域和d_H/D_H。数值用有理分子/正分母或带明确外向语义的区间；binary64输入按原word的dyadic解释。R与c在一个优化问题内是固定常数，不能换成未经证明的p依赖R(p)。

**两后继分支。** 检查K=2、0≤pL≤pU≤1、h>0、β≥0、R覆盖输入路径、c≤1、所有区间有序。依次保留V3线性投影、P9对称二次投影、P11/P12以及P13 signed投影，分别用P10和signed inverse输出外界。记录相对前一界的逐端点支配与相等/严格标志。任一必要域失败不降级为已证明；不能在c>1时悄悄删负权重或clamp结果通过。

**一般K分支。** P6输入维数和A/b须冻结。可以接一个有界数值solver寻找乘子，但必须独立按P15/P16复核全局外界。所有不等式乘子非负，等式乘子有限；先验不要求stationarity。可行primal需精确检查全部P6约束；不得用未通过检查的primal估计最优性。可行p见证自动给w=p可行，证明P6非空；没有找到见证只能报未确认，不能假称不可行。

**输出。** 完整记录输入身份、c/R/P、各投影和风险/递归区间、旧界、dominance、两目标乘子、P15每分量分支与精确值、P16常数项/线性项/二次项、可行性与可选primal-dual gap、失败/未完成前缀。区分“条件于E₀的外界有效”“E₀实际发生”“数值程序完整运行”“原NDU可达集合精确识别”；后者在本方法中始终不能宣称。

**资源。** 实际实现前须冻结K、矩约束行数、对偶候选数量、整数位数、同一Work的操作/时间、读写与输出帽。单个乘子候选的验证只需A转置乘法及K个分离二次分支，代数规模为O(K×行数+K)。两后继闭式接口规模固定；这不是实际CPU/GCD临时位数上界。不得因新理论自动提高既有2M/4096-bit等资源帽，也不把未运行接口算为现有HIA或solver资格。

一般K的V3对照域仅指其线性约束的数学推广；当前已冻结V3代码仍只有两后继，本文没有声称它已经支持一般K或获得新原生资格。

## 11. 范围结论与来源

在固定公共信息、同一原共同事件、完整支持与同一目标下，P4/P6进一步保留概率相关的风险边际，P9给两后继对称域精确投影，P13利用同路径有符号对比再收紧。正确链条是“真实权重属于松弛域—投影/线性极值给外界—signed inverse保序”，不是把松弛极值称为真实NDU最值。

一般K对称域凸；signed两后继联合域通常非凸，但闭式投影不依赖其凸性。一般K使用经过独立复核的全局对偶外界，不能用局部收敛标签或primal目标代替。统计预算仍来自原E₀，不因方法事后提出而自动失效，也不因看到好结果而扩大适用前件。

本文继承V3的函数/单位/输入合同；只读父数学源码及证明分别列于PARENT_IDENTITIES.json。initial_actual_peer已纸面确认第6节凸性区分及连通区间族的投影论证；这不冒充其对本文全部对偶接口的独立审阅。没有使用外部网页摘要或数值试验补证明。

Root报告V3实际完成时本文已在独立推导，但本文未读取V3 actual文件、未依据其正结果改R/阈值，也不重跑其菜单。所有新实现和执行都仍是后继工作；本包只含论文、接口与可复核公式。

## 12. 两后继精确分母：矩形松弛的闭式投影

继续固定 p、h、β、完整路径范围。令 \(t=p(1-p)\)、\(x=td^2/h\)，真实瞬时第0权重为
\[
W(p,d)=p-\frac{\beta t d}{\sqrt{1+td^2/h}}.
\tag{P17}
\]
直接求导：
\[
\partial_dW=-\frac{\beta t}{(1+x)^{3/2}}\le0,\qquad
\partial_pW=1-\beta d(1-2p)\frac{1+x/2}{(1+x)^{3/2}}.
\tag{P18}
\]
这里 \(t'=1-2p\)。因 \(0<(1+x/2)/(1+x)^{3/2}\le1\)、\(|d|\le R\)，有 \(\partial_pW\ge1-\beta R\ge0\)。该判断覆盖负d、p=0/1、β=0及c=1；没有把绝对值项的符号丢掉。

因此在固定矩形 \([p_L,p_U]\times[d_L,d_U]\) 上，最小值在 \((p_L,d_U)\)，最大值在 \((p_U,d_L)\)。连续实值函数把连通矩形映为实区间，故其投影精确为
\[
\boxed{W_{\rm rect}=[\,W(p_L,d_U),\,W(p_U,d_L)\,].}
\tag{P19}
\]
真正的积分权重是 \(\int_0^1W(p,d_t)\,dt\)，每个被积值属于P19，故其平均也在其中。此处“精确”只指放松矩形的函数值域；原两条固定continuation的路径 \(d_t\) 是指定的线性插值，不能任意挑d或改变p。P19不宣称原整条策略线段能达到两个矩形端点。它也不需要signed联合域凸。

对每个p,d，P12的φ外界包含 \(d/\sqrt{1+td^2/h}\)，故 \(W_{\rm rect}\subseteq W_{\rm signed}\)。P19采用真实分母，进一步收紧了P11粗分母引入的松弛。端点含平方根，实际输出需按第14节外向复核，不可直接采用未经包围的binary64结果。

## 13. 一般K的方差归一化对称域仍凸

对 \(0<p_i<1\)，置 \(\delta_i=Y_i-\mu\)。由 \(\sum_{j\ne i}p_j\delta_j=-p_i\delta_i\) 和加权平方和不等式，
\[
\operatorname{Var}_p(Y)
=p_i\delta_i^2+\sum_{j\ne i}p_j\delta_j^2
\ge\frac{p_i}{1-p_i}\delta_i^2.
\tag{P20}
\]
函数 \(x/\sqrt{1+ax^2}\) 在x≥0、a≥0上非减；结合 \(|\delta_i|\le(1-p_i)R\)，得到
\[
\left|\partial_{Y_i}F_h-p_i\right|
\le\frac{\beta R\,p_i(1-p_i)}
{\sqrt{1+(R^2/h)p_i(1-p_i)}}.
\]
同一p下积分保留此界。p_i=0/1时边际精确为p_i，按连续极限定义，无需实际除以 \(1-p_i\)。

令 \(a=R^2/h\)、\(f(t)=t/\sqrt{1+at}\)、\(t_i=p_i(1-p_i)\)、\(g(p)=c f(p(1-p))\)。有
\[
f'(t)=\frac{1+at/2}{(1+at)^{3/2}}>0,\qquad
f''(t)=-\frac{a(1+at/4)}{(1+at)^{5/2}}\le0.
\tag{P21}
\]
其中1/4系数来自完整求导，a=0时二阶导为0。f非减且凹、p(1−p)凹，所以g在[0,1]上凹。下界p−g凸、上界p+g凹，于是
\[
\mathcal C_{\rm vn}=\{(p,w):p\in P,\ w\in\Delta_K,\ p_i-g(p_i)\le w_i\le p_i+g(p_i)\}
\]
是非空紧凸域；w=p始终可行，真实积分权重属于此域。因 \(0\le f(t)\le t\)，有 \(\mathcal C_{\rm vn}\subseteq\mathcal C\)。这是对称方差约束的安全松弛，不是一般K的真实可达权重集合。

两后继中，p±g的导数是 \(1\pm c f'(p(1-p))(1-2p)\)。由 \(0<f'\le1\) 和c≤1，两端非减，所以该对称域的精确投影为
\[
W_{\rm vn}=
\left[p_L-\frac{c\,p_L(1-p_L)}{\sqrt{1+a p_L(1-p_L)}},\
p_U+\frac{c\,p_U(1-p_U)}{\sqrt{1+a p_U(1-p_U)}}\right].
\tag{P22}
\]
P19逐点满足这个方差界，正确的支配关系是
\[
W_{\rm rect}\subseteq(W_{\rm signed}\cap W_{\rm vn})
\subseteq W_{\rm quad}\subseteq W_{\rm V3}.
\]
不能一般宣称 \(W_{\rm signed}\) 与 \(W_{\rm vn}\) 彼此包含。取p=1/2、d_L=d_U=R=h=1、β=1/4：signed下端 \(p-\beta t\) 小于vn下端 \(p-\beta t/\sqrt{1+t}\)，而signed上端小于p，vn上端大于p。两者各有更紧的一端。此为纸面反例，不是新增计算菜单。当 \(d_L=-R,d_U=R\) 时P19与P22相等；p范围[0,1]时所有这些权重投影仍是[0,1]，不能保证收紧。

## 14. 根号端点的有理外包围与拒绝边界

P19/P22的每个平方根输入都是已知正数x≥1。可提交正有理数 \(s_L\le s_U\)，逐项精确核验 \(s_L^2\le x\le s_U^2\)。这就是足够的外包围见证，不要求相信某个浮点sqrt。后继若用定点整数开方生成它，必须另冻精度、位数、成本和失败前缀；本稿未执行该生成器。

在P17取x=1+td²/h。d≥0时，\(d/s\in[d/s_U,d/s_L]\)；d<0时，\(d/s\in[d/s_L,d/s_U]\)。乘以−βt时交换端点，再加p。P19只需要下端 \(W(p_L,d_U)\) 的可靠下界和上端 \(W(p_U,d_L)\) 的可靠上界。βt=0时返回精确p，不以额外除法或根号强加新失败门。P22的非负g同样用 \(s_L\) 取得g上界；其结果可能暂时超出[0,1]，只能与已证simplex/旧投影求交收紧，不能把无效算术伪装成clamp成功。

精确的支配关系不保证任意粗数值外包围也逐端点更紧。实现须保存原始外向端点，再与先前有效投影求交，报告算术精度和各层支配；空交集拒绝。P10与P14保序，故相同差区间和同H域上，这种合法交集不会放宽旧风险/NDU界。平方根包围失败不是事件E₀失败；二者须分别记录。

若只有p区间[0,1]，P19在p端点仍给[0,1]，无论d符号多明确都可能没有改进。更强的终端矩可实现性或同leaf约束是另一条松弛研究路线，不能借本接口宣称已经识别替代law。

## 15. 新凸域的有理全局外界接口

P16仍是旧二次外域的合法全局下界，但它不会自动成为 \(\mathcal C_{\rm vn}\) 的精确优化器。本节给可复用P15的、充分而可复核的增量：用f的向上切线构造有限凸二次外域，然后验证弱对偶。它不把solver的局部残差当作安全下界。

对任意预先声明的 \(t_0\in[0,1/4]\)，凹性给
\[
f(t)\le b_0+m_0t,\qquad
m_0=\frac{1+at_0/2}{(1+at_0)^{3/2}},\quad
b_0=\frac{at_0^2/2}{(1+at_0)^{3/2}}\ge0.
\tag{P23}
\]
等式系数由 \(b_0=f(t_0)-m_0t_0\) 推出。取有理 \(\underline s>0\)、\(\underline s^2\le1+at_0\)，令
\(\bar m=(1+at_0/2)/\underline s^3\)、\(\bar b=(at_0^2/2)/\underline s^3\)。
则 \(\bar m\ge m_0,\bar b\ge b_0\)，因t≥0仍有 \(g(p)\le c\bar b+c\bar m\,p(1-p)\)。这些系数是可精确复核的有理数，\(\underline s=1\)总合法但可能很松。

为每个坐标i保留有限个外包络 \(e_{ij}(p)=b_{ij}+a_{ij}p(1-p)\)，其中 \(a_{ij}=c\bar m_{ij}\ge0,b_{ij}=c\bar b_{ij}\ge0\)。还必须保留旧行 \(a_{i0}=c,b_{i0}=0\)。约束
\[
a_{ij}p_i^2+(1-a_{ij})p_i-w_i-b_{ij}\le0,\quad
a_{ij}p_i^2-(1+a_{ij})p_i+w_i-b_{ij}\le0
\]
形成紧凸QCQP外域 \(\mathcal C_{\rm env}\)，满足
\(\mathcal C_{\rm vn}\subseteq\mathcal C_{\rm env}\subseteq\mathcal C\)。
有限粗切线一般不等于新真实凸域，不能标“精确求解vn”；采用多少切线及如何寻找乘子都须纳入固定资源菜单。

对上述两类约束给非负乘子 \(\eta_{ij}^-,\eta_{ij}^+\)，仍用α≥0对应Ap≤b及自由 \(t_p,t_w\)。分离系数及弱对偶为
\[
\begin{aligned}
\widehat a_i&=\sum_j a_{ij}(\eta_{ij}^-+\eta_{ij}^+),\\
\widehat b_i&=(A^\top\alpha)_i+t_p+
 \sum_j[(1-a_{ij})\eta_{ij}^--(1+a_{ij})\eta_{ij}^+],\\
\widehat d_i&=\ell_i+t_w+\sum_j(-\eta_{ij}^-+\eta_{ij}^+),\\
C_0&=-\alpha^\top b-t_p-t_w-
 \sum_{ij}b_{ij}(\eta_{ij}^-+\eta_{ij}^+),\\
\mathcal D_{\ell,{\rm env}}
&=C_0+\sum_i[\psi(\widehat a_i,\widehat b_i)+\min(0,\widehat d_i)]
\le\min_{\mathcal C_{\rm env}}\ell^\top w
\le\min_{\mathcal C_{\rm vn}}\ell^\top w.
\end{aligned}
\tag{P24}
\]
所有符号与P16相同；新增常数−Σbη不可遗漏。用目标−r独立给安全上界。保留旧行使域不会放宽，但一个较差对偶乘子仍可能给较差界，因此最终仍与原有效风险界求交。仅当域或对偶的完整外向核验通过时才能声明对应外界；原可行primal依旧不能冒充最小值下界。

P24不依赖强对偶、最优乘子或Slater。它给真正可以小幅接入现有有理复核的接口，却不宣称本次已有solver调用、最优性或新HIA数值算子。退化c=0、p=0/1、重复约束仍合法；把两个根号端点的浮点值直接当切线系数、删旧包络行或省略常数项都会破坏该合同。

## 16. 完整后继边界

新增P17–P24沿用P1–P2全部条件：同一p贯穿路径，同一h/β/费用/driver，完整跨模态联合Y与全支持R，原E₀/δ及冻结critic。一般K的方差归一化对称域是凸的；signed两后继联合域一般非凸，P19的矩形映射投影不靠凸性成立。所有“精确”分别限定为矩形函数值域、对称松弛域投影或有理弱对偶复核，不泛称实际NDU可达极值。

接口须额外保存：P19每个端点的p/d与根号见证、P22原始外向端点、与signed/旧域的交集，P23每条切线的t₀/根号下界/包络系数，P24全部乘子和常数项。未来预算还要冻结根号见证数量、包络行数和对偶候选数量；本稿没有自动提高既有Work/时间/位数帽。任何新实现、求根或区间入口都未运行。

第1–11节增补前原稿及接口完整保存在history_before_variance_addendum/，最小文字差异另存；它们此前尚未发布不可变包。父V3全字节保持原件。新增公式逐项由本文纸面核对，不把同行先前关于非凸性的一条窄意见扩大成对P17–P24的全文接受。
