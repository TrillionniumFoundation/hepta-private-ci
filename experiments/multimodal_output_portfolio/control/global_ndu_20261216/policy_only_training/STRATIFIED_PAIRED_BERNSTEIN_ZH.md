# 分层配对差值的方差自适应 NDU 下界

## 1. 固定问题与适用目标

本页为原 teacher 首轮的独立、结果盲的事后辅助分析。历史草稿7182b9417e022dc4e17123c6326211e1f2521f29在root首次读取数值结果（2026-12-17 21:41 UTC）之前形成，但原数据已于21:34 UTC生成，故不称预注册或原试验的前瞻分析。原试验、原lower word、原log40 Hoeffding输出、负于static的结果及accepted=false均保持。这里不新增actor、随机世界、训练、seed、候选选择或运行时间。

固定训练结果后，令 x_p 为原16个 heldout prompt，各有64个完整评价 replica。每个 replica 的 candidate 与一个 baseline 可以共享输入随机数，但不同 replica 必须独立；同一 prompt 的 replica 必须同分布。不同 prompt 的分布允许不同。候选须在 fresh evaluation 之前冻结。上述是概率定理的条件，保存PRNG seed或运行成功本身不证明这些条件。

令

\[
u_\eta(r)=\frac{1-e^{-\eta r}}{\eta},\qquad \eta=7/10,\qquad
D_{pr}=u_\eta(R^{\rm candidate}_{pr})-u_\eta(R^{\rm baseline}_{pr}).
\]

这里的输入回报可以是原程序保存的 F64 字，按精确实数解释；效用仍是精确实数函数。它不是 Torch 已舍入 utility word 的另一名称。

记 N=16*64=1024。目标为固定原16点 uniform root mixture 的

\[
\mu_D=\frac1N\sum_{p,r}\mathbb E D_{pr},\qquad
v=\frac1N\sum_{p,r}\operatorname{Var}(D_{pr}).
\]

条件于训练结果的这些式子允许跨 prompt 的均值不同；没有把1024个点假设成同一个 prompt 分布的 IID 样本。

若原回报范围为 [L,U]，记 V=u_eta(U)-u_eta(L)。对于随机 incumbent，D 落在 [-V,V]，可用 W=2V。对于每个 prompt 确定的真实 static STOP，其减数固定，各 prompt 的 D 区间虽然平移不同，宽度均为 W=V。可以使用经严格向上包围的有理 W；不要求 V 本身有有限有理表达。

## 2. 在每个 prompt 内构造方差观察

在每个 prompt 内固定配对 (r=0,1),(2,3),...,(62,63)，一共 M=N/2=512 对。定义

\[
Y_{pj}=\frac{(D_{p,2j}-D_{p,2j+1})^2}{2},
\qquad 0\le Y_{pj}\le B=\frac{W^2}{2}.
\]

由于该对的两个 D 独立同分布，

\[
\mathbb E Y_{pj}=\operatorname{Var}(D_{p,0}),\qquad
\frac1M\sum_{p,j}\mathbb E Y_{pj}=v.
\]

所有 Y 彼此独立。candidate 与 baseline 在同一个 replica 中的相关性已包含在 D 内，不需要拆开，也不能据此把两个 arm 当成额外独立样本。

不能跨 prompt 随意配对。否则两分布均值差的平方会进入 E(Y)，一般不再等于这里的平均方差。固定32对/每prompt也使各 prompt 在 variance mean 中的权重仍为1/16。

## 3. 独立非同分布有界非负和的单侧反演

令 S=sum(Y/B)、m=E(S)=Mv/B，先取 W>0。对任意 lambda>0，由 [0,1] 上凸函数的弦界，

\[
\mathbb E e^{-\lambda Y/B}
\le 1+(e^{-\lambda}-1)\mathbb E(Y/B)
\le \exp((e^{-\lambda}-1)\mathbb E(Y/B)).
\]

跨独立配对相乘后得到通常的下尾 Chernoff 界，特别是

\[
\Pr\{S<m-\sqrt{2mt}\}\le e^{-t},\qquad t>0.
\]

当阈值为负时事件为空；m=0 时 S=0 几乎必然。反演二次不等式给出同一概率保证下的

\[
m\le S+t+\sqrt{t^2+2tS}.
\]

所以

\[
\widehat v_U(t)
=\min\left\{\frac{W^2}{4},
 \frac{B}{M}\left[S+t+\sqrt{t^2+2tS}\right]\right\}
\tag{1}
\]

以至少1-e^{-t}的概率覆盖 v。第一项来自每个 D 的有界区间方差上界，再取平均；它没有从样本估计。若采用不小于真实宽度的 W，两项仍然有效。

对实现更直接的等价形式，令 \(T=\sum Y\)，则
\[
\widehat v_U(t)=\min\left\{\frac{W^2}{4},
\frac{T+Bt+\sqrt{B^2t^2+2BtT}}{M}\right\}.
\tag{1a}
\]
第二项对非负T、B、t保序。它避免先除以B；B=0时所有D确定，另以确定情形处理。T的严格上包络可直接送入(1a)。

不需要用经验最大最小值缩小原区间。也不把观测 S=0 当作真实方差为0：此时 (1) 的第二项仍为 W²t/M。

## 4. 均值的 Bernstein 下界

令 X_i=D_i-E(D_i)。则 |X_i|<=W。对0<lambda<3/W，指数展开及 k!>=2*3^(k-2) 给

\[
\log\mathbb E e^{\lambda X_i}
\le \frac{\lambda^2\operatorname{Var}(D_i)}
 {2(1-\lambda W/3)}.
\]

对全部独立 replica 求和，Chernoff 优化得到

\[
\Pr\left\{\bar D-\mu_D>
 \sqrt{\frac{2vt}{N}}+\frac{Wt}{3N}\right\}\le e^{-t}.
\]

可直接检查优化常数：令总方差 \(V_\Sigma=Nv>0\)、\(c=W/3\)、
\(s=\sqrt{2t/V_\Sigma}\)、\(\lambda=s/(1+cs)\)。
在偏差 \(\sqrt{2V_\Sigma t}+ct\) 处，代入矩母函数上界的Chernoff指数恰为 \(-t\)。
零方差单独由确定分布处理。

这里 Wt/(3N) 来自上述 sub-gamma 矩母函数界的直接优化。若仅从较粗的 Bernstein 分式尾界反解，应使用其对应根式，不能漏掉线性项。

结合 (1)，定义

\[
L_B(t)=\bar D-\sqrt{\frac{2\widehat v_U(t)t}{N}}-\frac{Wt}{3N}.
\tag{2}
\]

方差事件与均值事件使用同一数据，但联合界只用 union bound，不要求两个事件独立。对每个 arm 比较，失败概率至多2e^{-t}。

若所有 observed pair 的差均为零，未截上界时 (2) 的半径为7Wt/(3N)，仍为正。这个表达是确定算术，不是本轮数据结果；真实数据的半径应按原始 Y 计算。

## 5. 两种明确区分的辅助报告族

两种方式必须区分。原实验既有的 log40 Hoeffding 记录不重写。

### 独立 Bernstein 辅助族

两种 baseline 各有方差和均值事件，共4项。固定 t=log80 后，两个 L_B 同时有效的失败概率不超过4/80=1/20。这项保证只属于该辅助族；不能把其正下界与旧 log40 结果做 OR，同时仍声称全体失败概率为1/20。

### 本页选择的联合辅助族

为了在同一新报告内合法选择较紧界，再加入两种 baseline 各自的 Hoeffding 事件：

\[
L_H(t)=\bar D-W\sqrt{\frac{t}{2N}}.
\]

现在共有6个单侧事件。固定 t=log120，对每个 baseline 报告

\[
L_{\rm combined}=\max\{L_H(\log120),L_B(\log120)\}.
\tag{3}
\]

两个 combined 下界同时有效，失败概率不超过6/120=1/20。因此可以在这个固定族内选择更紧界，无须事后把有利的方法当作事先唯一的方法。旧 log40 字段仍是另一个记录，不能加入 (3) 的 max。

历史结果盲草稿已选择(3)作为待实现的辅助输出：两个baseline、原pair顺序、一次原cohort及t=log120全部固定。此次读到负结果后保持这个选择；不会将它追认为实验前规定的主接受规则。

## 6. 如何从已保存的原件实现

计算输入必须是完整的 candidate1024、incumbent1024、static16及其原 prompt-major/replica-minor 顺序。缺少完整 cohort 时不能补采样、复制数据、只删失败 world 或用已有前缀冒充1024项。

使用已经定义的精确标量模块给 D_i 的有理区间。若 d∈[l,u]，则

\[
d^2\in
\begin{cases}
[0,\max(l^2,u^2)],&l\le0\le u,\\
[\min(l^2,u^2),\max(l^2,u^2)],&\text{否则}.
\end{cases}
\]

用这些区间构造每个 Y 的上界、S_U和均值下界。式 (1) 对 S、t、W 单调非减，可以向上计算。全部平方根取严格上界，Hoeffding与Bernstein半径也向上；最后减法取下端。log120可由log40+log3形成，log3对应atanh参数1/2，其尾界沿用精确几何余项。

固定 pairing、各组输出身份、实际输入F64字和计算中间量应保留。无需保存新的 actor 轨迹；同一组原数据足以复核。实际实现仍需独立检查这些顺序和区间方向。

## 7. 不同目标、失败和接受条件

以上置信结论首先属于精确 eta=7/10 作用于原回报字的期望 utility 差。若迁移到已表示的 eta-word，应按既有确定 beta=1/(10*2^52) 从最终下界再扣一次；它不覆盖 Torch utility 运算的舍入误差。

失败或超时的全世界回报必须有事先定义且落在所用 [L,U] 的完整目标。只报告成功世界、把运行级timeout当成独立world失败或事后给缺失world填回报，均不由上述定理支持。原 abort-on-any-failure 的无条件错误事件包含论证仍按自身条件适用，不自动提供一个条件于全部成功的概率结论。

positive combined utility difference 在固定同一 eta、同一root mixture下蕴含 candidate 的entropic CE优于相应baseline。它不证明整个参数类的全局最优、一般递归NDU的相同结论，或自然媒体生成质量。

本页尚无数值 cohort 计算。源路径、全部概率条件、全世界目标及浮点实现合同未全部核实前，原 accepted 仍为false；辅助算术完成也不自动部署或改写模型。

## 8. 为什么目前不因新辅助界扩大试验

原通用范围给 \(V>1/3\)，随机incumbent对应 \(W=2V>2/3\)。
由于 \(4<\log120<5<M/4\)，(1a)在T=0取得最小且未触及确定方差上限。
因此不论新数据的观察方差多小，Bernstein半径仍至少
\[
\frac{7W\log120}{3N}>\frac7{1152}>0.006.
\]
同一族的Hoeffding半径更大：由t<9N/98得
\(W\sqrt{t/(2N)}>7Wt/(3N)\)。
所以若按原R字严格重算的incumbent配对均值小于0.001，联合辅助下界必为负。
原Torch日志给出的均值约0.0003947提示此条件可能成立，但这里没有将日志近似值当作严格标量重算。

这项条件判别支持优先完成受限策略价值界与实际原轨迹核对，而无需为辅助分析增加样本或调整t。原candidate对static的负均值保持；本页不输出新的数值接受结论。

## 9. 来源与审阅范围

历史草稿全文保存在historical/STRATIFIED_PAIRED_BERNSTEIN_RESULT_BLIND_DRAFT_ZH.md；其旧“前瞻/queued”字样属于当时未及时同步的状态，以上实际时间说明优先。
独立概率静审为stratified_paired_bernstein_independent_review.json，绑定原7182草稿；它确认概率常数、非同分布配对和log120六事件族，并要求上述时间措辞修正。
本最终稿增加等价T式、直接Chernoff代入和条件负号判别，未修改方法族或原结果。
