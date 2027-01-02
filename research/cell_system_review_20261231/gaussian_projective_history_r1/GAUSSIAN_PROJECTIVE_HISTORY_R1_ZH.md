# Gaussian 先验编辑的全历史舍入界与有限编辑预算 R1

## 结论、对象及执行状态

这是源码级条件证明，延伸 R0 的正值范围与局部 metadata 误差；R0 原件和结果保持不变。R1 的常数控制在独立 RESULT_R1.json 出现前均为未执行。这里不运行模型、原生程序或 owner，也不扩大正在开发的 one-edit HIA 候选资格。

固定原源 hia/gaussian_pairwise_frame.hepta：Git blob 4c21386b491a3f01dbed257f515b604cd71a163c，68108 B，SHA256 522c41deeb3846e587ccc004b846cc3a1fcbfd97d794b6d45b45146002c564f4。前提是原 add64、mul64、gp_div_normal 在所用正常数范围上实现正确的 binary64 round-to-nearest ties-to-even（RN）。本证明不替代这些 helper 或编译器的形式化验证。

对象为 1089 个固定有序参数节点、每节点两个隐状态，共 2178 个正质量。转移系数和观测系数逐字固定，首观察跳过转移，后续观察按原两乘一加转移、emission 乘法、pairwise 归一化及逐项除法执行。每次编辑只改变先验，同一节点的两个隐状态共用同一个比率。

精确参照先验必须明确：a_ij=RN(wp_i*wh_j)，把这些**实际保存的 rounded product 字**视作精确实数，再以它们的精确总和归一化并各分一半。若改用未舍入的 wp_i*wh_j 作参照，初始计数应额外加 1；本文 B(0)=1 不能直接用于该参照。

## 一、正算子不会放大 projective discrepancy

对同维正向量 x,y，定义

\[
d_H(x,y)=\log\max_i(x_i/y_i)-\log\min_i(x_i/y_i).
\]

它忽略任意独立的整体正缩放。若非负矩阵 A 的各输出为正，则每个 (Ax)_j/(Ay)_j 是 x_i/y_i 的非负加权平均，权重为 A_ji y_i/(Ay)_j。因此

\[
d_H(Ax,Ay)\le d_H(x,y).
\]

逐项乘同一正向量不改变 d_H；除以任意共同正 normalizer 也不改变它。三角不等式由每个坐标比率相乘及最大/最小值的乘法界直接得到。此处只需非扩张性，不声称可约的 block-diagonal Gaussian 转移具有严格收缩系数。

令 u=2^-53、rho=(1+u)/(1-u)。若每个正坐标相对其精确运算结果落入 [(1-u)^k,(1+u)^k]，该次舍入增加的 d_H 至多 k log(rho)。正求和中的各项若均有此界，和也有同一界，不按项数相乘。

## 二、逐个源码运算计数

seed 以 a_ij 为输入，用实际 pairwise 总和作共同分母，每坐标 RN 除法一次；随后乘 1/2 在本域精确，故初始增加至多 log(rho)。pairwise 分母的误差只是共同尺度，不另计入 d_H。

首观察没有转移，每坐标 emission 乘法一次、除 normalizer 一次，增加 2 log(rho)。以后每次转移有两个乘法后一个加法；每项到输出的路径只有一次乘法与一次加法，因此是 2 次相对舍入，而非 3。再加 emission 和除法，合计 4。

于是无先验编辑、观察 cursor 为 t 时：

\[
B(0)=1,\qquad B(t)=4t-1\quad(1\le t\le64).
\]

对由旧 rounded product a_i 到新 rounded product b_i 的编辑，固定算法为

\[
\widehat r_i=RN(b_i/a_i),\quad
\widehat\tau_{i,s}=RN(\widehat\mu_{i,s}\widehat r_i),\quad
\widehat\nu_{i,s}=RN(\widehat\tau_{i,s}/\operatorname{pairwise}(\widehat\tau)).
\]

比率、乘法、最终除法各一次，故每次编辑增加至多 3 log(rho)。此计数包含比率生成误差；R0 的局部 metadata 公式则把已经生成的比率字视作固定输入，两者的对象不同。

## 三、编辑可穿过固定 dynamics 的精确论证

每次精确先验比率 D=diag(b_i/a_i) 在同节点两个隐状态上相等。它与 block-diagonal 转移 T 以及对角 emission L_y 对易。多次先验变化的比率相乘逐节点 telescopes，得到最终先验与初始先验之比。归一化的共同常数不影响 projective 类。

因此，只要整条 lineage 从真实 seed 出发，所有中间节点、T、L 和观察历史固定，任意时点插入 E 次这种编辑，在精确算术上等价于使用最终 rounded-product 先验重新处理同一历史。E 是实际发生的迁移算术次数，不是 model generation、owner revision 或 cursor 的差。

结合上一节及非扩张性，编辑后实际保存状态与该最终先验精确参照满足

\[
d_H(\widehat\mu_{t,E},\mu^*_{t,\mathrm{final}})
\le [B(t)+3E]\log\rho.
\]

以最终先验从头执行同一原生算法得到的 fresh 状态另有 B(t) log(rho) 的误差，因此

\[
d_H(\widehat\mu_{t,E},\widehat\mu^{fresh}_{t})
\le [2B(t)+3E]\log\rho.
\]

这是两个数值状态的相对误差界，**不是历史 bit replay 或逐字相等**。若起点只是可被 codec 接受的任意帧，不能套用真实 seed 结论；必须额外加入它相对目标的初始 d_H 偏差，或由完整 owner/source provenance 证明可达性。

## 四、概率、原始保存字和 Markov 参照的区别

把两组保存质量各自用精确总和归一化为 p,q。若其 d_H 不超过 log R，均值比率等于 1，故每坐标 p_i/q_i 落在 [1/R,R]，相对误差至多 R-1。

更精确地，设最小比率为 a，最大比率不超过 Ra，端点凸性给出

\[
TV(p,q)\le\frac{(1-a)(Ra-1)}{a(R-1)}
\le\frac{\sqrt R-1}{\sqrt R+1}
\le\frac{\log R}{4}\le\frac{R-1}{4}.
\]

中间最值在 a=R^-1/2 取得。最后一个有理式可直接用 Fraction 控制，无需用近似 log 或 sqrt 通过阈值。

令 gamma_k=ku/(1-ku)，原 pairwise 最大深度 12。任何一次原归一化产生的保存字精确总和 S 满足

\[
A_-=(1-u)/(1+\gamma_{12})\le S\le
A_+=(1+u)/(1-\gamma_{12}).
\]

故两组**原始保存字**的坐标比率落在 [1/(RK),RK]，K=A_+/A_-；其 L1 距离不超过 2 A_+ TV+(A_+-A_-)。精确总和和 codec 再做一次 pairwise 的总和不是同一对象。

原 h 与 hn=RN(1-h) 的精确和 S_h 在 1±delta 内，delta=2^-54，并非恒为 1。上述精确目标使用保存字定义的 T。若另选逐节点 T/S_h 作为严格 Markov 参照，n=max(t-1,0) 次真实转移额外增加至多

\[
n\log((1+\delta)/(1-\delta)).
\]

这是不同精确模型之间的项。actual 与 fresh 使用相同保存 T 时不需要再加此项。正函数比值 M/D、J/D 对 d_H 具有 1-Lipschitz 的对数界，可用于后续连接 R0 的局部 metadata 界；本文不把它冒充完整 fresh-native metadata 的逐字或端到端舍入资格。

## 五、有限的重复编辑预算与正常数范围

R0 及独立 dyadic 证明已经给出：真实 seed 的每个质量至少 2^-52；每次原 Observe 至多损失 11 个下界指数位；一次实际 multiplier 字在 [1/4,4] 内的编辑至多损失 5 位。后者使用 tau>=m/4、实际 pairwise(tau)<8，因此新质量至少 m/32。新质量也不超过 1，归一化后的 pairwise 和严格位于 1±2^-40。

这个归纳可以在每个已接受编辑和 Observe 后继续，得到

\[
\widehat\mu_{t,E}\ge 2^{-(52+11t+5E)}.
\]

为了留在原 codec 的 2^(-64-14t) 之上，必须对 lineage 的**每个前缀** s 验证

\[
5E_s\le12+3s.
\]

于是 t=0 最多容纳 2 次，t=64 最多容纳 40 次。最终满足 E<=40 不能允许把 40 次提前花在 seed。达到预算后继续 Observe 可扩大以后允许的预算；不能通过改变 generation 或复用旧帧来重置计数。真正重新 seed 才重新开始本定理的初始状态。精确幂等重试若不执行算术则不增加 E；重新执行归一化，即使名义 prior 不变，也须计入。

在所有满足条件的 t<=64 前缀，最坏下界指数为 956。编辑中额外两位、Observe 中 likelihood/transition 的正常数检查还有余量；控制程序采用更保守的 exponent+13<1022。prior products 在 [2^-40,1]，其商始终正常；最终实际比率还必须通过 [1/4,4] 检查。任一中间阶段都没有用 underflow 后的相对误差界论证自身正常性。

比率范围必须检查最终 actual RN(b_i/a_i)，并验证它由同一 old/new packed product 得来。分别限制两个轴的比率、未绑定来源的 caller 比率或改变 dynamics 的编辑，均不满足本定理。

## 六、预先固定的常数控制与实现边界

prove_gaussian_projective_history_r1.py 只核对本说明的有理常数、65 个 cursor 的所有合法整数编辑预算、舍入计数和最大误差。预定最大指数为 exact-target 375、actual-vs-fresh 630；单编辑对照最大指数 513。后两者只是上界计数，不是新轨迹数。

控制要求所有合法前缀满足 codec floor 和正常数余量，并以精确有理数核验：最大 raw-coordinate 相对误差 <2^-42、normalized TV 上界 <2^-44、raw L1 上界 <2^-43。十进制近似只用于展示，验收仅用 Fraction 不等式。

原 helper 形式化语义、完整 17584 B HIA 迁移、三处 metadata 写入、owner/journal 的真实 edit-count lineage 及采用事务，均须另行验收。当前 one-edit HIA 开发仍只允许一次；研究定理的 E<=40 不自动改变生产上限。这里的数值稳定性也不意味着编辑带来任务收益或 RSI 改进。
