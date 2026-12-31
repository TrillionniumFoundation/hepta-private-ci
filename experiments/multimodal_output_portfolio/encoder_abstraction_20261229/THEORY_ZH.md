# 初值与状态压缩对 NDU 控制价值的条件误差界

本补充明确回答“encoder初值足以支持最优控制”的条件。它研究前阶段的完整创新/条件方差 NDU profile，不把不完备的有限维Z风险项直接替换成全部后继方差。已知某个embedding向量很接近或重建误差很小，不自动满足本文的受控分布条件。

## 1. 有界范围中的一般条件law

固定 Δ>0、ρ≥λ≥0、β≥0，令

\[
H(u)=(1+\Delta\rho)u+\Delta\lambda\log\cosh u,\quad
C=[1+\Delta(\rho-\lambda)]^{-1},
\]
\[
W(Y)=\mathbb EY-\beta\Delta(\sqrt{1+\operatorname{Var}(Y)/\Delta}-1),
\quad T_r(Y)=H^{-1}(W(Y)+\Delta r).
\]

H′≥1/C，所以其逆为C-Lipschitz。若Y取值于同一宽度D的区间，W的方向导数为

\[
DW(Y)[h]=\mathbb E\left[\left(1-\frac{\beta(Y-\mathbb EY)}{\sqrt{1+\operatorname{Var}(Y)/\Delta}}\right)h\right].
\]

密度期望为1；βD≤1时该密度非负。沿两个同区间随机变量之间的线段积分，得到单调性和

\[
|T_r(Y)-T_r(Y')|\le C\|Y-Y'\|_\infty.
\]

这个充分条件与最小原子概率无关，对有界连续分布同样适用；它只在声明的共同范围内成立，不能据此撤销前阶段无界后继的反例。若βD<1，密度有严格正下界。完整连续law的方差profile本身定义良好，但不等于已经证明任意连续时间NDU的离散一致性。

**范围保持。** 若终值在[-M,0]、奖励r∈[-R,0]，并满足

\[
H(-M)\le -M-\Delta R-\beta\Delta(\sqrt{1+M^2/(4\Delta)}-1),
\]

则T_r也落于[-M,0]。证明使用Var(Y)≤M²/4（由支撑区间直接得到），右端下界如上、上界不大于0，再用H逆单调性。固定本阶段Δ=.5、ρ=.4、λ=.15、β=.3、M=2、R=.1时，βM=.6；前阶段的有理数证明给H(-2)<-2.3，而sqrt3<2使右端下界大于-2.2，故条件严格成立。有限时域的所有最优、抽象和固定策略值均可在该范围中归纳。

## 2. 对受控后继分布的耦合界

在任意共同耦合上，m=EY与m′=EY′满足|m-m′|≤||Y-Y′||₁。中心化是L²的正交投影，因此标准差的反三角不等式给

\[
|\operatorname{sd}Y-\operatorname{sd}Y'|\le\|Y-Y'\|_2.
\]

s↦sqrt(1+s²/Δ)在非负半轴的导数至多1/sqrtΔ，故

\[
|T_r(Y)-T_{r'}(Y')|
\le C[\|Y-Y'\|_1+\beta\sqrt\Delta\|Y-Y'\|_2+\Delta|r-r'|].
\]

若Y=v(Z)、Y′=v(Z′)，v在所用状态度量下为L-Lipschitz，则对耦合取下确界得

\[
|T_r(v(Z))-T_{r'}(v(Z'))|
\le C[(1+\beta\sqrt\Delta)L\,W_2(P,Q)+\Delta|r-r'|].
\]

有限状态下W₂的最优耦合存在；一般度量空间可用逼近下确界的耦合，同样得到该式。需要有限二阶运输成本与适用的可测性。该分布差必须描述执行同一合法控制后的真实后继，不能用encoder空间中的点距离代替。

## 3. 压缩状态的有限时域控制损失

真实状态X、抽象状态z=φ_t(X)，要求φ_t(X_t)能由运行时已有信息算出。动作集合须完全一致，预算、剩余交付义务及其更新精确保留。令真实控制核P_t、奖励r_t、终值G，以及抽象模型Q_t、rhat_t、Ghat满足，逐状态/合法动作统一地：

\[
|G(x)-\widehat G(\phi_H(x))|\le\varepsilon_G,\quad
|r_t(x,a)-\widehat r_t(\phi_t(x),a)|\le\varepsilon_{r,t},
\]
\[
W_2((\phi_{t+1})_\#P_t(\cdot|x,a),Q_t(\cdot|\phi_t(x),a))\le\varepsilon_{P,t}.
\]

两系统使用相同driver及同一已证明保持的效用范围。抽象Bellman最优值Vhat_(t+1)的Lipschitz常数为L_(t+1)。定义

\[
E_H=\varepsilon_G,\qquad
E_t=C_t[E_{t+1}+\Delta_t\varepsilon_{r,t}+
(1+\beta_t\sqrt{\Delta_t})L_{t+1}\varepsilon_{P,t}].
\]

若抽象有限动作Bellman被精确求解，πhat为固定tie rule下选出的最大化策略，则

\[
\|V_t^*-\widehat V_t\circ\phi_t\|_\infty\le E_t,\quad
\|V_t^{\widehat\pi\circ\phi}-\widehat V_t\circ\phi_t\|_\infty\le E_t,
\]
\[
0\le V_t^*-V_t^{\widehat\pi\circ\phi}\le2E_t.
\]

证明逐层将真实备份分成两差：相同真实law下的后继值替换，用第1节的C-Lipschitz界；固定Vhat下的奖励与推前law替换，用第2节耦合界。对同一合法动作取最大值不放大误差；固定抽象策略评价时用同一归纳。最后合并两界并利用最优性即可。这里没有把任意动作最大值称为凹函数，也不假设丢失信息后的真实观测序列自动Markov。

若预算或合法mask被压缩丢失，lifted策略可能根本不可执行，以上价值界不能修复这种结构错误。若φ_t需要未知真值或未来标签，本定理不能作为实现保证。仅对初始输入进行压缩时，可把原输入作为真实状态中的不可变坐标、其编码作为抽象状态中的不可变坐标，并保留实际可观测生成进度；仍须验证上述全部条件。更新encoder或decoder改变这些条件时，应重新评价。

## 4. 不可恢复的信息反例与本阶段资格

一个均匀输入bit决定正确动作，正确终值0、错误-1。完整输入控制可取值0；常数encoder丢掉bit后，任何与bit独立的确定或随机动作仍产生各半的0/-1分布，值为H逆作用于[-.5-βΔ(sqrt(1+.25/Δ)-1)]，严格为负。再精确的后续求解不能从常数初值恢复该bit。

数值资格使用完整状态=(可观测进度4类、不可变输入bit、精确保留预算0..3)，抽象只删输入bit。五个动作成本0/1/1/2/3，未来真实进度可观测，始终保留bit的真实转移law用于独立评价lifted策略。36个固定模型覆盖三个时域、四个信息损失幅度、三个种子；ε=0时压缩确实充分。全部值、策略和误差保留。这是受控合成模型的实现检验，不是已证明自然encoder满足相应分布界。F64检查的容差也不是统一机器舍入定理。
