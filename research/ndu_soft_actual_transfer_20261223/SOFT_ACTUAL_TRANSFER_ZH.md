# Soft proxy 的改善何时能传递到实际 count16 / codec NDU

状态：理论续篇；不读取本轮结果，不执行模型、资格或数值实验，不修改任何冻结源码。本稿针对当前两步、\(\gamma=\beta=\kappa=1,c=0\)、同一固定研究价格的终端 CE。它不把代理改善等同实际语义改善，也不扩称一般不兼容 recursive NDU 的保证。

## 1. 比较对象：同一动作路径，不是同一物理状态

固定 checkpoint \(\theta\)、训练 context 和既定目标面板。用 \(\omega\) 表示动作及两点创新的完整终端路径；STOP 吸收，第二次 refinement 自动结束，所以最多 \(H=2\) 次动作选择。soft 与 actual 在同一套路径索引上定义概率，但同一路径下的反馈、后继 F64 状态、head 和 payload 可以不同。创新符号仅用于离线配对发生项，不能作为 actor 新增可见输入。

记 \(P_\theta\) 为 continuous-floor policy 与 soft feedback 的路径律，\(Q_\theta\) 为 count16 与 decoded feedback 的路径律。分别记归一化代理净回报 \(R_\theta^S\)、原 codec 净回报 \(R_\theta^A\)，则
\[
J_\theta^S=C_\eta(P_\theta,R_\theta^S),\quad
J_\theta^A=C_\eta(Q_\theta,R_\theta^A),\qquad
C_\eta(P,R)=-\eta^{-1}\log E_Pe^{-\eta R}. \tag{1}
\]
本轮 \(\eta=1\)。同一路径使用相同 FixedPathPrices，分解回报误差时费用相消；这不是实测资源成本结论。各 context 的 CE 最后按固定 \(1/8\) 求均值，不换成跨 context pooled CE。

需要独立处理三项：**同状态策略整数化、反馈造成的后继状态/输出差异、两种质量定义本身的差异**。将它们全部叫作量化误差会漏掉主要前提。

## 2. 同状态取整界，以及反馈引起的策略偏差

原 integer_policy 先将五个正 F32 概率词作为精确有理数归一化，记为 \(\widehat p\)，再返回
\[
n=1+\operatorname{LR}(11\widehat p),\qquad
q=n/16,\qquad
\bar\pi(\widehat p)=1/16+(11/16)\widehat p. \tag{2}
\]
因为 \(16\bar\pi_i=1+11\widehat p_i\)，这正是对 \(\bar\pi\) 做分母16的 largest remainder，使用同一索引破平手。既有量化证明给出
\[
\operatorname{TV}\{\bar\pi(\widehat p),q\}\le3/40. \tag{3}
\]
当前 soft 图已采用同一 floor 中心；若比较未经 floor 的原始 \(p\)，还必须计入 \(p\to\bar\pi(p)\) 的偏差，不能直接套式(3)。

对匹配前缀 \(h\)，soft 与 actual 状态分别为 \(z_h^S,z_h^A\)。理想相同 actor 的 raw softmax 记为 \(p(z)\)，则
\[
d_h:=\operatorname{TV}(\pi_h^S,q_h^A)
\le\min\!\left\{1,\frac3{40}
+\frac{11}{16}\operatorname{TV}\bigl(p(z_h^S),p(z_h^A)\bigr)
+\nu_h\right\}. \tag{4}
\]
\(\nu_h\) 单列 F32 / F64 softmax、原概率词归一化、log-floor 再 softmax 等数值差异；可具体取
\[
\nu_h=\operatorname{TV}\{\pi_h^S,\bar\pi(p(z_h^S))\}
 +(11/16)\operatorname{TV}\{p(z_h^A),\widehat p_h^A\}.
\]
这里理想 softmax 可基于该侧已表示的 logits 词定义。实数证明不表示数值操作逐字相等；也可从完整已留条件概率直接核 \(d_h\)，通常比最坏界紧。

若用状态距离控制式(4)，必须有适用的 actor / transition 常数，不能假设 Hepta 状态收缩。例如可验证
\[
\Delta_{h'}\le L_z\Delta_h+
L_f\|f_h^S-f_h^A\|+\epsilon_h^{\rm arith},\qquad
\Delta_h=\|z_h^S-z_h^A\|. \tag{5}
\]
\(L_z\) 须包含 feedback projection 对旧状态的间接依赖。理想 logits 的 softmax 满足
\[
\operatorname{TV}(\operatorname{sm}\ell,\operatorname{sm}\ell')
\le\min\{1,\operatorname{span}(\ell-\ell')/4\}.
\]
沿线段的导数总变差为 \(\tfrac12E_p|v-E_pv|\le\operatorname{span}(v)/4\)，积分即得。有限域与浮点余量另计。式(5)不保证输出相近：text argmax/EOS 不连续，非文字 codec 也有字节边界。

令深度 \(t\) 所有存活匹配前缀满足 \(d_h\le\delta_t\)。匹配动作后耦合相同创新，得到
\[
\operatorname{TV}(P_\theta,Q_\theta)
\le\tau_\theta:=1-\prod_{t=0}^{H-1}(1-\delta_t). \tag{6}
\]
这是路径标签律的界；标签相同时输出仍可能不同，须由下一节处理。不能引用旧“相同物理核和奖励”的耦合结论跳过该项。本稿不额外使用 STOP 改进界，以免默认继承数值实现未证明的共同 floor。

## 3. 回报误差：反馈效应与指标效应分开

定义离线桥接量 \(R_\theta^H(\omega)\)：在 soft feedback 路径已生成的 raw heads 上，应用原 codec 的 emit/decode/quality 与原聚合 \(G\)，扣同一路径费用。它不反馈进模型，不改变 \(P,Q\)，也不需要新 forward；若原始 head / payload 字节缺失，不能由哈希反演该量。

可分别检查
\[
\epsilon_\theta^{\rm metric}
=\max_\omega|R_\theta^S(\omega)-R_\theta^H(\omega)|,\qquad
\epsilon_\theta^{\rm feedback}
=\max_\omega|R_\theta^H(\omega)-R_\theta^A(\omega)|, \tag{7}
\]
从而
\[
\|R_\theta^S-R_\theta^A\|_\infty
\le\epsilon_\theta:=\epsilon_\theta^{\rm metric}
+\epsilon_\theta^{\rm feedback}. \tag{8}
\]
第一项固定同一 raw head，量化 normalized loss / 配对校正与原 codec quality 的定义差异；第二项固定 codec 评分，量化反馈改变状态和输出后的差异。

原 \(G(q)=\sum_mq_m/8+\min_mq_m/2\) 对 \(\ell_\infty\) 是1-Lipschitz。逐模态误差若有界为 \(e_m\)，则 \(G\) 误差不超过 \(\sum_me_m/8+\max_me_m/2\)。这允许在完整有限叶表上核式(7)，无需假设 text codec 连续。

normalized proxy 的
\[
q_{ij}=e^{-\ell_{ij}/b_m},\qquad
s_{im}=1/4+3q_{ii}/4-\overline q_{i,\ne i}/4
\]
不是原 byte-edit / normalized-SSE quality，也不是它的统一仿射变换。面板固定且 \(b_m>0\) 只定义同一代理目标；共享尺度、零基线 Jensen 界、配对项均不自动给出小的 \(\epsilon^{\rm metric}\)。所有分数在 \([0,1]\) 至多给出粗界，不能据此得到有用的改善保证。

即使 \(\tau=0\)，不控制 reward map 仍可能代理上升、实际下降。例如目标 byte A 的概率从 .40 升到 .45，竞争 byte B 从 .39 升到 .46，其余255类分摊剩余正概率；EOS 行保持正确。目标 CE 降低，实际首 byte 却从 A 变 B。此为一般实数 softmax 的代数例，不声称本实验参数产生了这些分布；配对校正也没有消除这类失配的普遍定理。

## 4. CE 稳定性与一次更新充分条件

若实际净回报在共同区间 \([L,U]\)，令 \(D=U-L\)，复用既有量化文档的
\[
B_\eta(\tau,D)=
\eta^{-1}\log\!\left(1+\tau(e^{\eta D}-1)\right). \tag{9}
\]
由 CE 单调性、平移等变性及旧 TV–moment 引理，
\[
|J_\theta^S-J_\theta^A|
\le E_\theta:=\epsilon_\theta+B_\eta(\tau_\theta,D_\theta). \tag{10}
\]
先在同一 \(P\) 上将 \(R^S\) 换为 \(R^A\)，误差至多 \(\epsilon\)，再对同一 \(R^A\) 从 \(P\) 换到 \(Q\) 即得。费用范围须用本轮新价格；若 \(G\in[0,1]\)，可用 \(D=1+\max C-\min C\)，不能复制旧实验的费用跨度。

对 before/after 两个固定 checkpoint \(\theta_0,\theta_1\)，各 context 给出 \(E_{\theta,i}\)，令 \(\bar E_\theta=\tfrac18\sum_iE_{\theta,i}\)，则
\[
J_{\rm mean}^A(\theta_1)-J_{\rm mean}^A(\theta_0)
\ge J_{\rm mean}^S(\theta_1)-J_{\rm mean}^S(\theta_0)
-\bar E_{\theta_1}-\bar E_{\theta_0}. \tag{11}
\]
因此 **代理增量的严格下界大于两端误差上界之和** 足以推出实际 mean-conditional NDU 严格改善。数值使用还须有外向区间或已证明误差；保存的工程 tolerance 不自动成为式(11)的严格认证余量。

这个条件充分但非必要，失败时实际仍可改善。缺少统一 reward 误差界时，单独 TV 小或状态距离小不能推出改善。完整 actual before/after 的直接评价仍有效，不能因为式(11)保守而将代理结果冒充实际结果。对一般不兼容 recursive 参数，应逐节点传播 CE / reward / continuation 误差，不能直接沿用单终端式。

## 5. 两个可检查的边界

**整数残差平手。** 五个 raw 概率词全相同时，精确归一化为 \(1/5\)，\(11p_i=11/5\)。索引破平手给 \((4,3,3,3,3)\)。理想实数模型中，任意小但使另一动作 \(j\ne0\) 单独领先的 logits 扰动可把额外一个 count 移给 \(j\)，两实际策略 TV 为 \(1/16\)；实际 F32 还须跨过舍入及排序边界。式(3)始终成立，但它不是参数到整数策略的连续性定理。质量不变而该质量移向便宜动作，也可改变 CE，不能据此声称学到内容或条件控制。

**完整 text 正确性的充分条件。** 长度 \(L\le63\) 的有效 UTF8 target，检查 \(T=L+1\) 行（全部 target bytes 加一个 EOS，无 EOS 后 padding）。将要实际序列化的 logits 若满足
\[
m_t=z_{t,y_t}-\max_{k\ne y_t}z_{t,k}>0
\quad\text{对所有 }t<T,
\]
argmax 与首个 EOS 就给出逐字相同 target。若 logits 逐元素扰动不超过 \(\rho\)，原 \(m_t>2\rho\) 可保住结论。另一充分条件是
\[
\sum_{t<T}-\log p_{t,y_t}<\log2
\quad\text{即平均有效-prefix CE}<\log2/T, \tag{12}
\]
因为每项非负，所以每行 \(p_{t,y_t}>1/2\)。它很强且非必要；平均 CE 下降、首 byte 对 EOS 的 margin、非空完成率均不是式(12)。soft 状态的 logits 满足条件，不会自动使 actual 后继满足。actual 若仅存 head 哈希，没有 logits，不能从哈希检查 margin；仍可直接检查已保存 payload 与 target 是否相同。

## 来源与范围

- [既有整数化证明](../ndu_natural_hia_quantization_20261223/DERIVATION_ZH.md)，SHA256 673c2e4ca01cd301e93db42858384f4338b59bb5ad7d2b3407a96065ee5929ff；本稿复用一步 TV 与 CE 引理，不重复资格。
- 原 neural_media_tree.py 的 integer_policy：ebd7b5d8df3e2daac3e181d63a7bb745ea4aa40d35597388a81890daf4025179。
- stateful_recursive.py 的 continuous-floor 与 soft-feedback 图：ae0f4946df5082d0635de014abbf7216a1cfd6713086fa4f8b783540a9754c42。
- [冻结 joint_quality.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/185d1384ab4e639d5d942301bb061aecc5fab003/research/ndu_stateful_joint_update_20261223/joint_quality.py)：9e6a1547d39e4f22432286d3d1079e827b7d1756804b33b47938b271e7bd0f1d。

本稿未断言本轮满足误差余量、margin 或代理/实际改善条件；未增加结果选择规则、模型调用或新训练。上述枚举与界只说明什么证据足以转移结论，以及现有 TV 理论没有覆盖什么。
