# 同一固定策略的连续误差包络 V3

本增量衔接已校正的连续残差证明（Git blob 18357193ac4fd84aadb047a5b5eae238ffdebf09），不替换其命中、远场与原目标定义。V2 完整结果为 71584b1ae286688ee642b87e782bf93d2996bceb：计算完成，但风险包络不足以验证风险阈值。V3 只收紧同一策略的误差分析。

## 1. 固定对象

仍考察单 cell、当前 active、\(D>0,\lambda>0,U\ge0\)、\(0<T\le h\) 的首次命中：
\[
dX_t=(u_t-\beta)dt+\sqrt{2D}\,dW_t,\quad
\tau=\inf\{t:X_t\le0\},\quad q(u)=P(\tau\le T).
\]
\[
E(u)=E\int_0^{T\wedge\tau}r u_t^2dt,\quad r=\lambda/(4D),\qquad
J(u)=c q(u)+E(u),\quad C_\delta(u)=(c+\delta)q(u)+E(u).
\]
本例 \(c\ge0,\delta\ge0\)。命中后没有继续执行费用，也没有第二次事件。

反馈仍是已导出的 \(\delta=1.2\) 表：remaining time 分阶段保持、空间在内部节点间线性插值、两侧最近节点延拓、\(x>L\) 取零、命中后停止。保留原短窗 \(0<s<s_0\)，没有替换终端动作。

FIELDS SHA256：
93617b6480b38ca27c03e20ca89bea24d40817e72c49a27379dcb9a445b3ff60。

原 V2 三个 Hermite 重构的 NPZ SHA256：
ac13e48106ffbe72b9c47c796cb6aebda32d9f4c597e0eccbf78f694c767f688。
V3 直接读取原件及完整节点 jets，不重新求 gradient；身份不符即失败。

## 2. 停止于虚拟命中的正部支配

**命题。** 在允许保留原 filtered randomness 和虚拟轨迹的 weak/progressive 控制类内，任意 \(|u|\le U\) 均可由一个取值 \([0,U]\) 的因果控制支配：命中概率、停止能量、\(J\) 和 \(C_\delta\) 均不增加。

在原 admissible filtered space 上保留原状态 \(X\)、控制 \(u\) 和 stopping time \(\tau\)，定义
\[
\widetilde u_t=u_t^+1_{\{t<\tau\}},\qquad
\widetilde X_t=x+\int_0^t(\widetilde u_s-\beta)ds+\sqrt{2D}\,W_t.
\]
此控制 progressive、有界且非负。对 \(t<\tau\)，
\[
\widetilde X_t-X_t=\int_0^t(u_s^+-u_s)ds\ge0,\qquad X_t>0.
\]
所以 \(\widetilde\tau\ge\tau\)，并有
\(\{\widetilde\tau\le T\}\subseteq\{\tau\le T\}\)。
新动作在虚拟原命中 \(\tau\) 后永久归零，因此
\[
\int_0^{T\wedge\widetilde\tau}r\widetilde u_t^2dt
=\int_0^{T\wedge\tau}r(u_t^+)^2dt
\le\int_0^{T\wedge\tau}ru_t^2dt.
\]
结合 \(c,c+\delta\ge0\) 即得各项支配。由控制类包含关系，两类惩罚最优值相等；机会约束下原可行策略变成风险不大的可行策略，所以可行最优值亦相等。

关键是“在原虚拟 \(\tau\) 后归零”，不是对新轨迹全程使用 \(|u|\) 或 \(u^+\)；后两者可能因命中推迟延长能量支出。该证明不依赖 HJB 可微性。

这里 \(r\) 是相同非负常数（可扩至相同确定性权重）；不能无说明换为依赖新状态的费用。也没有证明“只依当前实际状态且没有虚拟记忆”的特定参数类闭包。weak 类最优值是更窄实现类的下界，因此它给出的 lower bound 仍适用于实际策略比较。不得推广到命中后继续计费或多次 reset。

## 3. 中心参考测度

取常控制 \(a=U/2\) 为参考；其吸收过程漂移为 \(a-\beta\)，half-line killed kernel 是原公式中的 \(K_{\beta-a}\)。对任何 \(u\in[0,U]\)，
\[
|u-a|\le U/2=:R.
\]
由停止的 Girsanov 密度 \(Z_t=dQ^u/dP^a\)，对 \(p>1\)，
\[
E_{P^a} Z_t^p\le
\exp\!\left(\frac{p(p-1)R^2t}{4D}\right).
\]
有界漂移满足 Novikov，相反方向同样成立。该估计覆盖 weak adapted 控制，不要求反馈可微。

在物理时间 slab \(I=[t_0,t_1]\) 与空间分区 \(C_j\) 上，设 \(|f|\le e_j\)，且
\[
M_j\ge\int_I P^a(X_t\in C_j,\tau>t)dt,\qquad \Delta=t_1-t_0.
\]
Hölder 和时间积分的 Hölder 不等式给出
\[
E_{Q^u}\int_I |f(t,X_t)|1_{\{\tau>t\}}dt
\le
\exp\!\left(\frac{(p-1)R^2t_1}{4D}\right)
\Delta^{1/p}
\left(\sum_j M_j e_j^{p/(p-1)}\right)^{(p-1)/p}.
\]
另有 \(\Delta\max_j e_j\)；实现取 \(p=2,4,8\) 与此平凡上界的最小值。固定时间迹误差用 \(\Delta=1\) 与 state masses。各空间格先合并其 \(L^{p/(p-1)}\) 量，再做 Hölder，避免逐格做 Hölder 后相加的额外松弛。

当前策略的导出节点非负、凸插值与外域零动作直接满足上述范围。对 weak 最优值下界，第 2 节支配构造使同一估计对必要的整个最优控制类一致成立。改变参考控制只改变误差运输分析，不改变真实 SDE 或实际策略。

## 4. 精确限制原多项式

若原 cell 多项式为 \(P(\xi,\eta)\)，子格上的函数定义为
\[
\widetilde P(z,w)=P(a+(b-a)z,c+(d-c)w),\qquad (z,w)\in[0,1]^2.
\]
实现直接按二项式公式转换幂系数，全部用 Fraction。其物理宽度相应变为 \((b-a)\Delta s,(d-c)\Delta x\)。因此函数及物理一、二阶导数仍是原函数的精确限制，未产生新插值模型。

原网格的全部 2127 个完整函数/法向导数接口检验仍须通过；新增子格内另做 9384 个完整接口检验。跨原格的子接口继承原完整边上的恒等式。原空间 \(C^1\) 性及分片有界二阶导保持，所以广义 Itô 中的空间局部时间系数 \([P_x]/2\) 仍为零。时间分割边上的函数连续，时间导数可以分片使用。

原 17×22 个格中，每个时间格二分，前 18 个空间格四分，其余四格不作空间细分，得到 2584 个残差格、34 个统一时间 slab。这个划分不更改原三次函数；每个原格的子矩形面积之和用精确有理数核为 1。

## 5. 实际阶段与空间动作范围

设原时间节点为 \(s_i\)，动作第 \(i\) 行对应开区间 \((s_i,s_{i+1})\)。子时间段 \((\ell,h)\) 的真实行索引为
\[
i_{\rm begin}=\operatorname{bisect\_right}(s,\ell)-1,\qquad
i_{\rm end}=\operatorname{bisect\_left}(s,h)
\]
（end 不包含；与有效范围相交）。这恰好选出正长度交叠，不额外包含仅接触端点的行。有限个确定时间端点对漂移积分和残差积分的 Lebesgue 测度为零；有界漂移的非退化扩散与参考法则等价，固定时刻命中亦无概率原子。

对每个选中动作行，只取子空间段两端的**精确线性插值**及其严格内部的真实节点值。分段线性函数在闭区间的极值正由这些位置取得；不需要将子格外的括号节点本身纳入范围。最小/最大值仍是整个实际动作的严格包络。之后风险的仿射控制项、能量的凹控制项和惩罚 Hamiltonian 的饱和分支使用原有整格证明；并未用采样判断分支。

## 6. 原短窗的反射包络

保留原策略的全部 \(0<s<s_0\)。由于 \(0\le u\le U\)，对任意初始距离 \(x>0\)，
\[
F_{\beta-U}(s_0,x)\le q(s_0,x)\le F_\beta(s_0,x).
\]
仍有 \(0\le E(s_0,x)\le rU^2s_0\)，以及
\[
(c+\delta)F_{\beta-U}\le C_\delta(s_0,x)
\le(c+\delta)F_\beta+rU^2s_0.
\]
V3 将每个原空间迹区间八分，共 176 个子区间，分别对原迹多项式取精确 Bernstein hull，再与上述真实短窗域作差。不存在将短窗丢弃或把正命中概率静默当成零的步骤。

为了给 \(F_d\) 一个不依赖普通浮点特殊函数的上界，反射原理给出
\[
F_d(t,x)\le\operatorname{erfc}\left(\frac{(x-d_+t)_+}{\sqrt{4Dt}}\right).
\]
令 \(z\ge0\)，有
\[
\operatorname{erfc}(z)\le 1,\qquad
\operatorname{erfc}(z)\le e^{-z^2},\qquad
\operatorname{erfc}(z)\le \frac{e^{-z^2}}{\sqrt\pi\,z}\quad(z>0).
\]
最后一个上界由对 \(\int_z^\infty e^{-w^2}dw\) 使用 \(1\le w/z\) 得到。

另令
\[
S_N(z)=\sum_{j=0}^N\frac{(-1)^jz^{2j+1}}{j!(2j+1)}.
\]
当 \(N\) 为奇数时，Taylor 的 Lagrange 余项符号保证
\(S_N(z)\le\int_0^z e^{-w^2}dw\)，对全部 \(z\ge0\) 成立，不要求逐项递减。
用整数根得到 \(z_{\rm lo}\le z\)，用 Machin/整数根得到 \(\sqrt\pi_{\rm hi}\ge\sqrt\pi\)，故
\[
\operatorname{erfc}(z)\le
1-\frac{2\max(0,S_N(z_{\rm lo}))}{\sqrt\pi_{\rm hi}}.
\]
实现分别在 \(z_{\rm lo}\le1,\le2,\le3\) 取 \(N=15,31,47\)，更远处保留 Mills/Chernoff 上界。指数、根、\(\pi\) 全部采用已有向外有理包络；最终取各有效上界的最小值。没有用 mpmath 点值差替代严格余项。

## 7. 向外舍入与输出预算

Bernstein 系数、原函数限制、输入参数与动作插值保持精确 Fraction。只在已证明为上界的位置——参考 state/occupation mass 与每个 transported positive error——向上舍入到 \(10^{-32}\) 的整数倍。再取已知物理上界（参考质量不超过对应时间长度或 1）的最小值，仍是有效上界。

这些操作可能加宽区间，不能收窄真实范围；每次向上量化增加小于 \(10^{-32}\)，但后续有非线性幂与根，因此本文不把“量化次数乘 \(10^{-32}\)”冒充整个最终区间的舍入误差公式。最终判断仍用有理数与原阈值直接比较。没有修改 \(\epsilon\)，没有把双精度偏差当容差吸收。

原源与结果保持不变。V3 的 17 个原时间格分别产生一个确定性 gzip 原始 cell 记录文件；完整顺序、记录数和内容哈希列入清单。初始迹另存一个 gzip 文件。每个输出预设不超过 3.5 MiB，全部产物最多 26 件，兼容上层 4 MiB/32 件约束；超限应失败并保留已落盘记录，不能裁剪记录或宣称完整。

子进程自身 CPU 上限仍为 120 秒，只降低上层既有 hard limit。以 V2 9.972933 秒按格数比估算约 69 秒是规划估算，不是 V3 的已执行结果。V3 不重算 PDE、不重新拟合 dual、不采样轨迹。

## 8. 门与结论范围

原残差符号、远场补偿和弱对偶逻辑沿用已校正主证明。特别地
\[
J_\epsilon^*\ge\max(0,V_\delta^*-\delta\epsilon)
\ge\max(0,L_\delta-\delta\epsilon).
\]
当前策略原目标仍由 \(J=cq+E\) 评价；惩罚策略上界与最优惩罚下界之差给出同一 \(\delta\) 的次优差包络。

只有精确风险上界满足原 \(\epsilon\) 时，才设置 continuous_risk_verified；否则即使完整计算成功，也设置 error_bound_inconclusive。此门只覆盖已冻结 \(\delta=1.2\) 的 stage-held 连续策略，不验证 \(\epsilon=.35\) Newton 候选，更不证明此前约 \(3.22\times10^{-5}\) 的同有限网格费用差在真实连续系统上成立。

本证明与执行协议不转授多 cell、反复 reset、依赖状态的执行代价、神经网络学习效果、模型外数据或硬件收益。V3 冻结时尚未执行完整面板；结果必须由带来源身份的实际运行单独给出。
