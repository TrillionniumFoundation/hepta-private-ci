# 同一有限GC图：full94与固定两类条件律的误差界

## 1. 语义与目的

本片是一个可调用、未执行的纯有理/整数后验界库 `source/ascii94_tail_bounds.py`。输入为同一owner、同一节点、同一真实payoff表的完整94个保存logit词和预先固定的两类支持；比较full94归一CE与两类条件归一CE。它不改变support，不读target选字符，不重算模型或codec，不将旧top2端点与新full94端点当同目标。

保存F64 logits按其64-bit词精确解释为实数。C0系数固定为 `a=exact(1+rho_word)`，不是先执行Python `1.0+rho`后舍入得到的系数词；raw事件权重按原两个词作精确实数归一。本片只证明这个明确实数定义的界，没有包含原F64 CE、native近似逆、libm或真实梯度的误差，不能据此称原IEEE值已有严格包络。

库接收原件identity但不自行核验整个原归档；完整实际来源/参数/费用相同性仍须独立caller绑定。没有normal入口或实际资格声明。未来调用这些界是新的数学计算，不能标为“零科学、只搬元数据”。

## 2. 共同child盒上的C0界

固定 `a>0,kappa>=0,A∈R,d>0,w−>0,w+>0,w−+w+=1`。gross child `u=(u−,u+)` 在 `[0,1]^2`，相同terminal费t在两child以及两比较中均不变。令

\[
v_i=u_i-t,\quad z=(u_+-u_-)/d,\quad
a y+\kappa y^3=w_-v_-+w_+v_+-A\tanh^2z.
\]

左边在整个实轴严格递增且趋向两端无穷，故唯一解y存在。隐式函数定理全域适用，`D=a+3kappa*y²>=a`。写 `s=2A tanh(z)sech²(z)/d`，则Jacobian为

\[
(\gamma_-,\gamma_+)=D^{-1}(w_-+s,w_+-s).
\]

一个点的最大范数诱导范数是 `|gamma−|+|gamma+|`；有限差需要共同域上界。由于 `|z|<=1/d`，

\[
t_*=\min(\tanh(1/d),1/\sqrt3),\quad
q_*=2|A|t_*(1-t_*^2)/d
\]

满足整个盒上的 `|s|<=q*`。恒等式

\[
|w_-+s|+|w_+-s|=1+2\max(0,s-w_+,-s-w_-)
\]

给统一界

\[
L=\{1+2\max(0,q_*-\min(w_-,w_+))\}/a.\tag{1}
\]

任意两组合法child间的线段仍在盒内，沿线段积分即得 `|y(u)-y(u')|<=L||u-u'||∞`。不要求C0单调；负child bar的放大已计入。若全盒 `q*<=min(w−,w+)`，可取 `L=1/a`。只在某一个端点检查单调不足以作此简化。

源码为避免新tanh/sqrt实现，使用闭合有理上界

\[
q_{safe}=\min(2|A|/d^2,4|A|/(5d))\ge q_* .\tag{2}
\]

第一项由 `tanh Z<=Z`、`sech²<=1` 得到；第二项由 `max t(1-t²)=2/(3sqrt3)<2/5` 得到。把(2)代入(1)只会扩大L。库返回完整固定参数、归一权重、q_safe和L；未计算端点y，未用点态D偷换a。

若两child费用不同，z域必须扩为 `|u+-u−-(t+−t−)|/d` 的共同上界；若a、kappa、A、law、d或fee也改变，还需加入相应误差项。本片对此不作结论。相同t并不使y独立t，其微分仍为 `-1/D`。两比较的current/critic等外扣费也不能自动从误差中消失。

## 3. 不调用exp/log的保守tail界

有限logit词满足 `|ell_c|<=256`。令M为94个精确实数词的最大值，`delta_c=M-ell_c∈[0,512]`。用Q=`2^192`向下/向上夹delta，保持整个原64-bit词列表。

上界取固定16阶正项Taylor。初始 `t0=Q`，递推

\[
t_k=\lfloor t_{k-1}\,\delta_{down}/(Qk)\rfloor,\quad P=\sum_{k=0}^{16}t_k.
\]

每项向下舍入且delta_down/Q≤delta，所以 `P/Q<=exp(delta)`。因此 `U_c=ceil(Q²/P)/Q>=exp(-delta)`；再与1取小仍是上界。全部17个实际整数项保留；不假设截断Taylor等于exp，也没有忽略舍入累积。

下界对两类支持各取

\[
L_c\le(1-\delta_{up}/(1024Q))^{1024}\le e^{-\delta_{up}/Q}\le e^{-\delta}.
\]

基底先向下舍入到Q网格，固定10次平方，每次向下截断；还与 `max(0,1-delta_up/Q)` 取大。这两项都是下界。基底≥1/2；严重下溢得到0是合法粗下界，不追加精度。

设 `U=sum_outside U_c`、`L=sum_inside L_c`。真实尾质量

\[
\tau=O/(O+I)\le U/(U+L).
\]

最后一次除法向上舍入；若L=0，界就是1。支持可以是之前预先固定的任意两类，不必在新owner仍为top2。最大logit只用于数值锚定，不选择目标相关支持。

## 4. 从tail到terminal有限差

令payoff振幅 `r=max u-min u∈[0,1]`。完整/条件两类CE的精确混合恒等式给

\[
|C-C_S|\le\min\{r,\ \log(1+\tau(e^{4r}-1))/4\}.
\]

为使本库不依赖新log原语，使用 `log(1+x)<=x` 与凸性 `e^{4r}<=1+r(e^4-1)`。`e^4<55` 可独立初等证明：

\[
e<\sum_{k=0}^{5}1/k!+\frac{1/6!}{1-1/7}
=11743/4320<87/32,
\]

而 `87^4=57289761<55*32^4=57671680`。因此可取

\[
\epsilon=\min(r,27r\bar\tau/2).\tag{3}
\]

这通常比带严格exp/log的界粗，但完整、有限、独立于libm。完整94payoff表严格常数时，r=0、误差严格0；不凭预期相等强制归零。

## 5. 沿真实有限GC拓扑传播

每个context有Stop与四个两事件行动。按原位置比较同一费用时，Stop误差是对应joint terminal误差；第m个paid action误差≤`L_m max(epsilon_m−,epsilon_m+)`。固定log质量的raw或normalized CE对payoffs都具有正、和1的偏导，所以是最大范数1-Lipschitz，raw的额外质量常数在两图相同。

第i行J界为这五个action误差的最大值；两context J界再取两行最大值。每个gross H的event/action/context都是normalized CE，逐层常数1，所以其界为18个对应terminal误差最大值。三numeric质量表在此字符族恒定时，这三列界恰为0。

这个递推无需C0正child bars；非单调放大已经由共同域L控制。它不把含C0隐式逆的J拍平成普通路径期望。更深有限树可在每个C0节点重复共同域计算、在每个CE节点取max；共享参数不是删除任何路径误差的理由。

两个候选若只拥有截断目标的独立严格值区间和本片误差，可分别外扩再比较。例如 `J_S(trial).lo-e_trial > J_S(base).hi+e_base` 足以证明full94实数目标严格上升。不能把本片误差直接加在未经严格包围的F64点值上就称完成实数证明。

## 6. 有限源码、资源与尚缺接口

一个N2调用只接2行×9节点、完整1692个F64 logit词、90张94项payoff表、8个C0参数记录。固定27072个Taylor递推、360次下界平方；没有自适应项数、精度或重试。词精确解码输入整数≤1200bits，工作整数≤2048bits，Fraction返回≤8192bits，越界明确拒绝。算法不调用候选、exp/log/tanh、cubic solver、FD、目标或native。

由有限输入域，Taylor每项≤Q*512^16，实际≤337bits；全term流、两lower-power流及有限Fraction字段可在保守16MiB JSON envelope内表示。这是新后验界返回，不混入旧2MiB typed-graph门；完整caller应逐个node返回先耐久，再保存root汇总。当前尚未写该normal/实际原件提取器，也没有把未来输出算作已保全。

本阶段仅source/证明/AST，没有运行此库；没有断言旧top2误差小、实际payoff表不恒定或full94必改善。后续实际源绑定须核同一owner、完整固定支持、同law/psi/费用及完整hard表；与B/R1当前两端点实验保持独立。
