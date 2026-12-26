# 固定状态效用、固定偏好和硬质量：429 endpoint 的解释边界

## 1. 本稿不改变冻结实验

本稿对429源码作纯证明和源对照；不改变20参数块、三个步长、费用、原G/M、连续叶扩展、数据、接受阈值或科学矩阵。没有调用C0、native worker、模型、codec或target。首次endpoint在外层磁盘门失败，0子进程；新资源恢复尚未启动。

同一个固定函数 ψ(state) 定义的NDU，在不同控制参数下仍是同一数学目标。但控制改变状态以后，ρ、κ、A的值可能改变；这部分效应能提升NDU而不提升终端质量。故须区分：

- Jψ(θ)：各owner使用同一状态效用函数ψ，状态、概率和叶输出随θ改变。
- J固定系数(θ)：先固定一张节点系数表再比较θ，是另一项反事实目标。
- 硬质量和硬CE：必须用真实payload、完整目标law与费用计算。

当前完整VJP求的是第一项。删除state→ψ的条不能仍称为该目标的完整梯度。源中ψ代码固定，并不意味着跨owner的系数值固定；但也不意味着直接重新训练了ψ函数。改变偏好合同必须独立声明，不得在观察端点后改目标。

下文把保存常数解释为实数，并用固定sigmoid/tanh函数定义光滑目标；不把普通F64/libm结果解释为全图outward证书。

## 2. 实际源码中的两个不同的 driver

driver_raw是(2,5)物理输入控制，盒[-16,16]。动作a、sign s使用
\[
 o_{a,s}=\tfrac14\tanh(d_a+s\Delta),\qquad x_{a,s}=x+o_{a,s},
\]
作为每边16个qvi步的held input。它没有直接作为C0偏好参数传入。

C0从当前full state的8个boundary取
\[
 f_i=2(b_i-\mathrm{LOW})/\mathrm{SPAN}-1,\quad
 r_j=B_j+\sum_iW_{ij}f_i,\quad
 \psi_j(f)=\mathrm{BASE}_j+\mathrm{SCALE}_j\sigma(r_j).
\]
W/B/BASE/SCALE全是冻结源码常数，不在20块更新中。实际系数盒是
\[
 \rho\in[.05,.125],\quad\kappa\in[.02,.0625],\quad A\in[.10,.25].
\]
因此控制链为driver_raw→held input→physical state→boundary features→固定ψ→C0。physical state还可改变head/actor/kernel。冻结这些模块的参数，不等于冻结它们的状态依赖输出。

## 3. 局部完整微分与可检查的质量不变改善条件

固定正质量、满秩的population law。令ν为continuation mean，Z=BC^{-1}；在当前二点标量场景Z为标量。h=1的实际反解为
\[
 F_\psi(y)=(1+\rho)y+\kappa y^3=\nu-A T(Z),\qquad T(Z)=\tanh^2Z.
\]
current_fee在反解后扣除：H=y-c。由于
\[
 D=1+\rho+3\kappa y^2\ge1+\rho_{\min}>0,
\]
实根存在唯一，并有
\[
 dH=\frac{d\nu-2A\tanh Z\,\operatorname{sech}^2Z\,dZ
             -y\,d\rho-y^3\,d\kappa-T(Z)dA}{D}-dc. \tag{1}
\]
这与native adapter的mean/Z种子、coefficient_bars及fee bar=-bar一致；数据/物理状态对law与ψ的两条链均须计入一次。

当y>0，固定ν/Z/c时降低ρ或κ提升H；当y<0，这两个符号反转。A偏导为-T(Z)/D，不为正。不能在含负continuation的盒里把“降低所有惩罚”写成普遍改善定理。

若一个合法控制方向满足dν=dZ=dc=0，以及
\[
 -y\,d\rho-y^3\,d\kappa-T(Z)dA>0,
\]
则dH>0，即使终端质量不变。此条件必须来自实际可达方向；仅存在driver_raw字段不能证明当前N2基点有该方向。

## 4. 当前ψ像内的严格局部反例

取p=q=1/2，increments为(-1,+1)，两个child均为1/2。于是C=1，ν=1/2，Z=0，正质量/满秩成立。比较
\[
 f^0=0,\qquad f^\epsilon=-\epsilon e_3,\qquad0<\epsilon\le1/2.
\]
e3指索引2；该行W=(.13,.06,-.10)。两组boundary均严格处于原LOW/HIGH内部，且固定sigmoid映射给出
\[
 \rho_\epsilon<\rho_0,\quad\kappa_\epsilon<\kappa_0,\quad A_\epsilon>A_0.
\]
Z=0使A项消失。两个根都为正，并满足
\[
 (1+\rho_j)y_j+\kappa_j y_j^3=1/2.
\]
在旧根y0处，新左端严格更小，故yε>y0。两根都在(2/5,1/2)：最大盒系数给F(2/5)≤.454<.5，而F(1/2)>.5。同一outside fee 18/2000扣除后，净值仍严格提高。

这给出同law、同continuation、同fee、同ψ代码而NDU提高的反例，没有质量增量。其可行性范围是实际C0映射像与boundary状态域，**不是**当前fwd_002/Walsh初值、共享20块或固定N2数据能够到达这两组状态的证明。

若终端head为常数、actor和innovation对状态不敏感、输入/目标law和费用不变，则硬输出及外部CE保持不变；但当前保存owner不应被假定具有这些性质。

## 5. driver-only控制如何体现该机制：必须保留的可达性界

源中physical continuation接口容许合法q.State：active=age=0、escape=1，boundary在中点。这个顶点使call/put observations恒为0。令body反馈/耦合/偏置为0，只有第三cell的第一个held-input权重为1，encoded x=0；正softplus gains乘到0 observations。则16步后的第三boundary为
\[
 b_{16}(d,s)=a^{16}b_0+(1-a^{16})
 [\mathrm{LOW}+\mathrm{SPAN}\sigma(\tfrac14\tanh(d+s\Delta_1))],
 \quad a=1-\mathrm{DT}\,\mathrm{RELAXATION}\in(0,1).
\]
降低d严格降低该boundary，其余不变。d取0附近时参数盒、边界和原CFL均有严格余量。这展示了driver控制到固定ψ的真实源码路径，而非直接修改偏好常数。

然而有限Walsh softmax无法精确产生escape=1顶点。此例只属于已有q.State/rollout的continuation域，不能当作当前792参数初值或实际endpoint的科学见证。对当前完整树的driver-only归因，仍需证明真实叶/actor/kernel不变、该控制方向可达，以及全部比较child处于共同单调盒；本稿不增加该实验。


## 6. 系数变化单独能贡献多少：当前盒内的有限差界

固定同一局部raw law、两个continuation、increments和outside fee；只改变ψ。两个正原子用真实归一化质量，且Δx≠0，因此
\[
 Z=(v_+-v_-)/\Delta x
\]
与该两点law的质量无关，不能把保存的F64 increments未经证明替换成理想单位方差式。设沿系数线段使用上述ρ/κ/A盒，child区间为[-7/20,1]。则ν也在该区间，ν−A tanh²Z∈[-3/5,1]。因为F(0)=0且F′≥21/20，每个实根满足
\[
 |y|\le M=20/21 .
\]
在固定ν/Z时沿系数线段积分式(1)，得到
\[
 |H'-H|
 \le {M|\Delta\rho|+M^3|\Delta\kappa|
             +\tanh^2Z\,|\Delta A|\over 21/20}.                 \tag{2}
\]
若只知道child区间宽R=27/20及|Δx|，可用
\[
 \tanh^2Z\le\min\{1,(R/|\Delta x|)^2\}.
\]
这里R是全区间宽，不是半径。按系数整个盒的宽3/40、17/400、3/20，式(2)给出保守的局部上界
\[
 |H'-H|\le 47813/194481 .
\]
当Z=0时，A项严格为零，界降为20030/194481。两界只是整个系数盒的上界；既非可达性证明，也非本次三个endpoint的实际增益，更非质量增益。实际ψ的像通常小于独立三系数盒。

更贴合固定ψ的上界来自sigmoid导数≤1/4：
\[
 |\psi_j(f')-\psi_j(f)|
 \le \min\left\{\mathrm{width}_j,
 {|\mathrm{SCALE}_j|\over4}\sum_i |W_{ij}|\,|f'_i-f_i|\right\}.    \tag{3}
\]
式(3)中的W/SCALE按源码保存词定义，不能把十进制展示的舍入值另当原字。组合(2)(3)可限定“只变系数”这一条作用路径。若同时变law、child、状态输出或费用，还必须加入相应变化；不能把(2)冒作全参数更新的增益上界。

## 7. 在树上怎样传播，哪些假设不能省略

本节比较的是另一项严格限定的反事实：同一可见树、同一真实归一law、同一actor策略、同一叶函数值、同一费用，只改变各节点系数；每一层比较用候选与旧值共同的ContinuationBox。必须先证明对应C0在整个比较矩形上对子值单调，而不是只看到保存点的两个正导数。

对二点回归Z=Δv/Δx，child偏导之和恰为
\[
 \partial_{v_-}H+\partial_{v_+}H=1/D\le L=20/21.
\]
因为同时给两个child加常数只改变ν，不改变Z。充分单调门可取
\[
 \min(\bar p,\bar q)>{2A R\over(\Delta x)^2},
\]
其中bar p/bar q是原raw质量的真实归一值、R为共同盒的全宽。p/q严格正、Δx≠0和整个比较区域的同一门都须成立。若该保守门失败，并不自动证明实际不单调，但本节证书不能继续使用。

节点的action聚合实际上是
\[
 \mathcal C_\eta(a)=-\eta^{-1}\log\sum_k \pi_k e^{-\eta a_k},
\]
不是Σπ_k a_k。固定π时其梯度是非负倾斜概率、和为1，故对sup范数为1-Lipschitz。同样的结论适用于最外context CE。由局部系数误差ε_h和逆深度归纳，
\[
 E_h\le \epsilon_h+L\max_e E_{he}.
\]
深度至多2且叶值相同的当前树给出
\[
 E_{\rm root}\le \epsilon_0+L\max_{|h|=1}\epsilon_h .
\]
这是满足全部共同盒、同law和同π条件的实数函数界。更新driver_raw一般还改变head、actor、kernel及后代ψ，故不能直接套这个“系数单独变化”界。仅driver_raw变化时根初值和根ψ不变；但若不能另证root law/π和全部叶函数不变，就不能把这一事实扩大成全树固定比较。

## 8. 费用和最外层CE：只在实际扣费位置比较

设两个owner在每个context的、尚未扣共同入口费的递归根为V_i,V'_i，实际入口费为K_i,K'_i。固定context先验w_i>0、η>0，并令
\[
 \tau_i={w_i e^{-\eta(V_i-K_i)}
             \over\sum_jw_j e^{-\eta(V_j-K_j)}} .
\]
则
\[
 J'-J=-\eta^{-1}\log\sum_i\tau_i
       e^{-\eta[(V'_i-V_i)-(K'_i-K_i)]}.                         \tag{4}
\]
这只是最外层context CE的精确恒等式。它没有把一般C0当现金可加，没有把每层18P移入/移出cubic。原current_fee在每次隐式反解后扣除；emit9P、base7P及setup/copy、额外初值资格费分别保留原位置，并且只扣一次。式(4)只能用于原本就在根外的K。

当前endpoint冻结相同输入及额外资格费用。已审fee_check从保存的根聚合值独立减base/setup/copy再减extra一次，和context_values及root CE核对；fee bar为负的实际root tilt。费用相同可以在式(4)中消掉，但不得解释成硬件实测初始化免费或旧work()已开放。

## 9. 对这次endpoint结果允许的结论

三个固定步长的实际接受只比较同一固定ψ、连续叶扩展、固定输入和费用下的完整净NDU返回值。20块中的driver_raw、初值及头等可共同改变状态，整条VJP必须保留state→ψ项。保存M的独立诊断若随策略law变化也可能变化；它不等于新硬payload的真实质量。

因此即使endpoint被实际接受，正确表述仍是“在该冻结研究目标和有限三候选菜单内，保存的净NDU满足预注册数值改善门”。不得推出固定偏好下的质量改善、硬CE改善、部署收益、自然数据泛化、全局最优或已校准资源收益。欲声称后者，必须按相应独立合同生成实际硬输出并评分，或固定另一个预先声明的评价者后再比较。本稿不增加那些科学调用。

式(1)和C0像内的反例没有发现需要更改429执行的数学错误；它们约束的是结果解释。本稿保留旧失败、原owner、原费用和全部冻结代码，也不将反例当作已保存N2的可达方向。
