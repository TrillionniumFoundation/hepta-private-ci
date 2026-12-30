# HCSN Pen Phase：一状态基底归约、相位反例与浮点边界

## 1. 固定来源与结论范围

本文直接分析固定提交 **22e2aa9fac5d6c4aa230210d52a49c5645db86cc** 的 [hcsn_pen_phase.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/22e2aa9fac5d6c4aa230210d52a49c5645db86cc/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs)。没有修改生产数值代码，没有执行模型、训练、数据集推理或新的科学实验。

在下述理想实数语义中，\(z=f+2v\) 严格满足无需显式重置的一状态泄漏方程。这个结论消除了**输出基底**中的重置，没有消除完整输出的相位项，也没有保留接口独立返回的 spike_count。精确八步反例表明：合法驱动可在末步产生相同的 \(z\)、当前驱动和步号，却给出不同的相位输出。因此需要真实消融，不能直接推断相位无用。

实际源码为 **7,863 bytes**，SHA256 为 3cefcb09577644c478134de35900db6a9030b2da1b0513a17fa40a4674d14c69，Git blob 为 74946f3a54486a8d9f191001baa418d0e1bd1ea7。父任务本地摘录多一个末尾换行，长度 7,864 bytes、SHA256 为 aab9b7711a4b9996e5e4a7e507e2e9251e2ee9f9da29195091fece5f82119794；本分析以实际仓库字节为源绑定。详细来源及未读原件范围见 SOURCE_BINDING.json。

## 2. 源码对应的理想模型

对一个 cell，记 \(v=\mathrm{voltage}\)、\(f=\mathrm{filtered}\)。固定

\[
h=\frac15,\quad\theta=\frac12,\quad
\lambda=\frac15,\quad\varepsilon=10^{-7}.
\]

每步驱动恒定且 \(d_n\in[3/20,37/20]\)，初态 \(v_0=f_0=0\)。步内

\[
v'=d_n-v,\qquad f'=-f,
\]

达到 \(v=\theta\) 时立即重置 \(v^+=0,\ f^+=f^-+1\)。

驱动来自坐标归一化、embedding、sigmoid、表插值、gain 和第二次 sigmoid；将相应运算解释为实数后，外侧表达式是 \(3/20+(17/10)\sigma(\mathrm{signal})\)。后文的线性结论只针对已形成的驱动，不是对原坐标的线性分类器结论。

定义

\[
q=\operatorname{clip}(2v,0,1),\qquad
\psi_\varepsilon(q)=
\exp\!\left(4-\frac1{\max(q(1-q),\varepsilon)}\right).
\]

完整理想输出为 \(y=f+q+\lambda\psi_\varepsilon(q)\)。源码的 24 个 cell 各自推进状态；8 步输出均值和末值构成 48 维特征，经线性 readout 得 10 个 logits。每次 predict 从零状态开始，不在样本间携带这些状态。

这里的 \(h\) 是模型计算时间。官方 UCI 数据的 8 点表示经空间重采样，不能据此把每步 \(0.2\) 解释成人类书写或神经系统的物理采样周期。

## 3. 定理：重置连续的一状态基底

**定理。** 在上述混合动力系统中，\(z=f+2v\) 跨重置连续，满足 \(z'=2d_n-z\)。因此令 \(a=e^{-h}\)，步末值严格满足

\[
\boxed{z_n=a z_{n-1}+2(1-a)d_n.}
\tag{1}
\]

**证明。** 两个事件之间，

\[
z'=-f+2(d_n-v)=2d_n-z.
\]

每次重置的跳变量为

\[
z^+-z^-=1+2(0-\tfrac12)=0.
\]

所以各段方程的解在事件处连续拼接，等于无重置线性方程的解，得到式 (1)。对可积的时变驱动，同理有

\[
z(t)=e^{-t}z(0)+2\int_0^t e^{-(t-s)}d(s)\,ds.
\]

证毕。

这个恒等式不需要“每步最多一次事件”：每次跳变都分别抵消。单次事件限制是当前源码用一个 if 推进整步所需的条件，下节单独证明。

归约依赖 \(v/f\) 相同的衰减率、阈值 \(1/2\) 和跳增量 1。一般阈值 \(\theta>0\)、跳增量 \(J\) 时，\(f+(J/\theta)v\) 在重置处连续，但若两种状态的衰减率不同，该组合通常不直接闭合成一维方程。不能把结论推广到仓库所有 HCSN profile、其他 ODE 或任意神经元模型。

合法理想状态上 \(q=2v\)，因而

\[
\boxed{y_n=z_n+\lambda\psi_\varepsilon(2v_n).}
\tag{2}
\]

只有去掉相位项后，logits 所需的基底可由式 (1) 直接生成；事件计数仍是另外的可观测量。

## 4. 理想条件下为何单个事件分支足够

假设步初 \(0\le v_0<1/2,\ f_0\ge0\)。自由解为

\[
v_{\rm free}=d+(v_0-d)e^{-h},\qquad f_{\rm free}=f_0e^{-h}.
\]

电位是 \(v_0\) 与 \(d\) 之间的单调轨迹。若 \(v_{\rm free}<1/2\)，整步没有 hit。若 \(v_{\rm free}\ge1/2\)，必有 \(d>1/2\)，首次 hit 时间及剩余时间为

\[
\tau=\log\frac{d-v_0}{d-1/2}\in[0,h],\qquad r=h-\tau.
\]

一次重置后的步末值为

\[
v_{\rm next}=d(1-e^{-r}),\qquad
f_{\rm next}=f_0e^{-h}+e^{-r}.
\tag{3}
\]

这对应源码的 remainder、exp_m1 与事件贡献。若 \(r>0\)，

\[
v_{\rm next}<dr\le\frac{37}{20}\frac15
=\frac{37}{100}<\frac12;
\]

若 \(r=0\)，新电位为零。因此剩余时段不可能再 hit，且步末保持合法；由零初态归纳覆盖 8 步。等价的最短重置后到阈时间为 \(\log(37/27)>1/5\)。

这是实数条件下的实现论据，不是任意驱动、步长或外部初态都成立的断言。源码没有单独检查浮点 remainder 落在合法区间，也没有逐步证明浮点状态不变域。

## 5. 相位项边界与八步不可消除反例

### 5.1 幅度不等于 readout 影响

对 \(q\in[0,1]\)、\(0<\varepsilon\le1/4\)，

\[
e^{4-1/\varepsilon}\le\psi_\varepsilon(q)\le1.
\tag{4}
\]

理想相位增量非负且至多 \(1/5\)。带地板的端点值严格为正实数；浮点下可能下溢为零，二者不能混同。

因为 \(\psi_\varepsilon(0)=\psi_\varepsilon(1)\)，完整理想输出在重置处也连续。相位信息来自周期内非线性变化，并不要求输出在 hit 处跳变。max 地板使函数在内部两个 \(q(1-q)=\varepsilon\) 接点一般不是 \(C^1\)，不应直接称为整个闭区间上的标准光滑紧支撑 bump。

### 5.2 精确反例

下面是驱动层面的理想反例，不声称它由冻结 PenDigits 模型或真实样本实现，也不声称两轨迹全部“均值＋末值”泄漏特征相同。

令 \(r=e^{-2/5}\)，

\[
d_*=\frac{\frac15+\frac95r}{1+r}.
\]

取合法八步驱动

\[
A=(\tfrac95,\tfrac95,\tfrac15,\tfrac15,
\tfrac9{50},\tfrac9{50},\tfrac9{50},\tfrac9{50}),
\]

\[
B=(d_*,d_*,d_*,d_*,
\tfrac9{50},\tfrac9{50},\tfrac9{50},\tfrac9{50}).
\]

首先有

\[
\frac23<r<\frac{25}{37}.
\tag{5}
\]

右侧来自 \(e^{2/5}>1+2/5+(2/5)^2/2=37/25\)。对左侧，正 Taylor 尾项从二次项起相邻比不超过 \(2/15\)，所以

\[
e^{2/5}<1+\frac25+
 \frac{(2/5)^2/2}{1-2/15}
=\frac{97}{65}<\frac32.
\]

轨迹 A 在前两步恰好一次 hit：从零状态出发的首次时间与之后的 hit 间隔同为 \(\tau_0=\log(18/13)\)，且 \(1/5<\tau_0<2/5\)，所以 \(2\tau_0>2/5\)，前两步不可能发生第二次。此时

\[
v^A_2=\frac95-\frac{162}{65}r\in(0,\tfrac15).
\]

后续低驱动不再产生事件。对 B，先计算无事件自由解，得到下列式 (6) 的 \(q^B_4\)；式 (7) 证明它小于 1。由于自由电位单调增加，之前也未达阈值，故无事件解有效；后四步低驱动同样不产生事件。

第 4 步：

\[
z^A_4=z^B_4=\frac25(1+8r-9r^2),
\]

\[
q^A_4=\frac25+\frac{16}{5}r-\frac{324}{65}r^2,\qquad
q^B_4=\frac25+\frac{16}{5}r-\frac{18}{5}r^2.
\tag{6}
\]

两个相位多项式在式 (5) 区间严格递减。其有理端点值分别为

\[
q^A_4(2/3)=62/195,\quad q^A_4(25/37)=25494/88985,
\]

\[
q^B_4(2/3)=14/15,\quad q^B_4(25/37)=6288/6845,
\]

从而

\[
\frac14<q^A_4<\frac13,\qquad
\frac9{10}<q^B_4<\frac{19}{20}.
\tag{7}
\]

后四步使用相同驱动 \(9/50\)，所以由式 (1) 得 \(z^A_8=z^B_8\)，并且

\[
q^i_8=\frac9{25}
 +(q^i_4-\frac9{25})r^2,\quad i\in\{A,B\}.
\tag{8}
\]

由 \(4/9<r^2<49/100\) 与式 (7)，

\[
\frac14<q^A_8<\frac{47}{135}<\frac7{20},
\qquad
\frac35<q^B_8<\frac{6491}{10000}<\frac{13}{20}.
\tag{9}
\]

因此

\[
q^A_8(1-q^A_8)<\frac{91}{400}
<q^B_8(1-q^B_8).
\]

地板不活跃，所以 \(\psi_\varepsilon(q^A_8)<\psi_\varepsilon(q^B_8)\)，最终

\[
\boxed{z^A_8=z^B_8,\quad d^A_8=d^B_8,\quad
y^A_8<y^B_8.}
\tag{10}
\]

A 总计 1 次事件，B 为 0。故仅依据当前 \(z\)、当前驱动和步号的固定无历史 readout，不能一般性恢复完整输出。反例不证明冻结 logits 一定区分这两条序列，更不证明真实分类必然从相位受益；这些是后续消融问题。

## 6. 同权重消融的 readout 界

相同理想驱动下，完整与去相位的 48 维特征满足

\[
H_{\rm full}=H_{\rm base}+\lambda\Phi,\qquad0\le\Phi_i\le1.
\]

第 \(k\) 行 readout 为 \(W_k\)，则

\[
|L_k^{\rm full}-L_k^{\rm base}|
 \le\lambda\|W_k\|_1.
\tag{11}
\]

本文没有读取 model binary 的实际 readout 数值；该式不是已测得数值。源码允许任意有限 readout 权重，没有统一范数上限，因此“小于 0.2 的特征增量”本身不保证 logits 或类别不变。

对类别 \(a,b\)，令 \(u=W_a-W_b\)，有

\[
\lambda\sum_{u_i<0}u_i
\le {\rm gap}_{ab}^{\rm full}-{\rm gap}_{ab}^{\rm base}
\le\lambda\sum_{u_i>0}u_i.
\tag{12}
\]

若完整模型胜者 \(a\) 对所有 \(b\ne a\) 满足

\[
{\rm gap}_{ab}^{\rm full}>
\lambda\sum_i\max(W_{ai}-W_{bi},0),
\]

则理想基底也严格选择 \(a\)。实际浮点比较还须加入独立包围的算术误差。源码实际 class() 在计算出的精确相等 logits 间选择较小下标；历史 fixture 对冻结参考相等类别的测试容许规则，应与本次实际 argmax 分开。

## 7. 浮点、clamp 与可验收的误差合同

不能把式 (1) 视作生产 f32 的逐位恒等式：

1. decay 先以 f64 的 -0.2 调用 exp 再转 f32；remainder 的 0.2 是 f32。f32 字面量精确为 \(13421773/67108864>1/5\)，f64 字面量为 \(3602879701896397/18014398509481984\)，不是同一精确步长。
2. 自由解、事件时间 ln、重置后 exp_m1、事件对 \(f\) 的 exp 和既有 \(f\) 的衰减各自舍入。实数消去关系不会自动穿过这些操作。
3. 0.15、1.7、输出 0.2 和 1e-7 也是浮点常数。实数界 \(37/20\)、\(1/5\) 不能未经包围就称为全部 f32 结果的严格界。
4. phase clamp 不修改 voltage 状态。浮点状态若越出合法域，\(q=2v\) 的前提失效。
5. loader 的有限参数检查与合法正 sd 不提供统一范数界。极小 sd 或很大有限权重可能导致运算溢出；源码有部分 Arithmetic 拒绝点，但有限最终 logits 不证明全部中间状态都满足理想不变域。
6. table 的端点和分别单调性保证各列在 \([0,1]\)，不要求每行两列之和为 1。不可补入源码未验证的条件。

这些是数值合同需要覆盖的项目，不是本分析已找到实际错误样本的声称。

可定义有限轨迹的严格缺陷：将存储 f32 状态和驱动解释为精确实数，令 \(\widehat z_n=\widehat f_n+2\widehat v_n\) 为数学组合，固定 \(a=e^{-1/5}\)，

\[
e_n=\widehat z_n-
 \left(a\widehat z_{n-1}+2(1-a)\widehat d_n\right).
\]

若独立向外区间计算给出 \(|e_n|\le\eta_n\)，同一存储驱动的一状态理想解满足

\[
|\widehat z_n-z_n|
\le a^n|\widehat z_0-z_0|
 +\sum_{k=1}^n a^{n-k}\eta_k.
\tag{13}
\]

这只覆盖基底。完整输出还需包围 \(\widehat q_n-2\widehat v_n\) 的 clamp 缺陷、shape/输出算术、特征汇总及 readout；若比较理想相位，还需跟踪相位与事件分支。普通 f32/f64 差值、重复计算一致或最终有限输出，都不能单独当作严格 \(\eta_n\)。

本次没有对任何实际 PenDigits 轨迹执行区间资格。

## 8. 对下一步工作的含义

本结果把待实验的问题缩小为：该 profile 的驱动后基底记忆可以用一状态泄漏递推表示；完整模型额外保留相位特征和事件计数。应测量它们在固定真实任务中的质量贡献、算术差异和完整成本，而不是只比较公式外观。

这不反驳其他 HCSN profile，不要求七族统一为同一个 ODE，也不赋予生产 owner 或自动采用权限。它不是标签认证、NDU 完整继续值合同或 RSI 结果。实际消融验收建议在同目录 PENDIGITS_ABLATION_PROTOCOL_ZH.md。

## 来源

- [固定数值源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/22e2aa9fac5d6c4aa230210d52a49c5645db86cc/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs)。
- [fixture 来源、差异与容差说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/22e2aa9fac5d6c4aa230210d52a49c5645db86cc/codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.md)。
- [现有集成测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/22e2aa9fac5d6c4aa230210d52a49c5645db86cc/codex-rs/hepta-neuron/tests/hcsn_pen_phase.rs)，只读，未重跑。
- [UCI 数据说明](https://archive.ics.uci.edu/dataset/81/pen-based+recognition+of+handwritten+digits)，[DOI:10.24432/C5MG6K](https://doi.org/10.24432/C5MG6K)。只使用其数据表示与划分说明，不冒充已核验原始数据字节。
