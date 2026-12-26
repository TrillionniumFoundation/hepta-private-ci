# natural400 objective：固定 C0、实际硬评分和提案 cotangent

状态：source-only，0 import/模型/codec/资格；不修改25/28或21-node核心。
原动作/context聚合依据 fe2858e7834bccdca8fff6a1f4bff2f792c48400；隐式adapter a22e547197003dd7dc6a15542bac5e87b74502ec；标量核20076b640b1f7aacb68f6b67580d5655d2917573。adapter当前费用一律在隐式反解后扣，不能移入child。

## 1. 费用与实际值

P=1/2000，e=9P，r=18P。每row初始观察附费
\(s_i=1/1024+\mathrm{visibleCount}_i/2^{24}\)。
static根初始化b=6P；dynamic根初始化b=7P。于是完整路径费
\(c_{i,h}=s_i+b+e+|h|r\)，得到static15和dynamic16/34/52。
这些是累计外部费用；C0只扣每个本地项一次。

设已生成、重新decode且visible核对后的gross质量为G_{i,h}。静态和depth2强制Emit。动态内部节点：
\[
a_{i,h,0}=G_{i,h}-e,\quad
a_{i,h,a}=H_{i,h}(V_{i,h(a,-)},V_{i,h(a,+)};p_{i,h,a})-r,\ a=1,2,
\]
\[
V_{i,h}=-\tfrac14\log\sum_a\pi_{i,h,a}e^{-4a_{i,h,a}}.
\]
root行值u_i=V_{i,()}-b-s_i，最终NDU=CE4_uniform(u)。
static没有任何H调用且NDU=CE4_uniform(G-root完整15fee)，与其实际外部CE相同（浮点结合顺序可有舍入差，非逐位恒等声明）。

复用原ContinuationBox(-.35,1.)。G∈[0,1]，单调H及H(l,l)≥l（l≤0）给depth d的节点值
\(V_h≥-[9+18(2-d)]/2000\)，最大≤1，整个值域落入原box。该实数比较没有取消F64参数/值准入，也不是IEEE误差证明。

完整终止路径物理质量为
\(P_{i,h}=\exp(\log reach_{i,h}+\log\pi_{i,h,Emit})\)。
\[
Z=\frac1N\sum_{i,h}P_{i,h}e^{-4(G_{i,h}-c_{i,h})},\quad C=-\log Z/4.
\]
root scorer只使用真实hard G。目标从不进入core；internal创新不是新目标信息。累计c已含root/每continue/一次emit，不再从CE额外减平均费用。

## 2. 显式bar（全部以最大化效用为正）

CE(action)的后验rho_a=pi_a exp(-4a_a)/sum，故dV/da_a=rho_a。
设pi=floor+(13/16)soft，给定节点credit b_h：
\[
\bar\ell_j=-\frac{13b_h}{64}soft_j
 \left(\frac{\rho_j}{\pi_j}-\sum_k soft_k\frac{\rho_k}{\pi_k}\right).
\]
forced Emit直接取rho=(1,0,0)、logit bar全0，不求0/0、不对0概率取log。
由context CE posterior初始化根credit，按浅到深：leaf quality bar=b_h rho_0；
Continue的bar=b_h rho_a，调用原adapter.pullback，把child bars加到子节点、
p bar交给kernel，完整400局部preference条加到该节点state bar。
此局部条仅占boundary8，但之后物理carry必须保留全400。
root初始化/rowcopy的fee bar=-context posterior；Emit=-b_h rho0；Continue=-b_h rhoa。
费用目前固定，所以这些fee bars只是可审账本，不产生虚构费用参数梯度。

外部moment记M_{i,h}=E[exp(-4(G-c))]，统一倾斜权重
\(w_{i,h}=P_{i,h}M_{i,h}/\sum_{j,k}P_{j,k}M_{j,k}\)。
其bar_M=-w/(4M)，bar_logP=-w/4。
节点每动作A_a是所有采用该动作的终止后继w之和，则actor公式同上以A代rho、b=1。
kernel plus bar为\(-[W_+/p-W_-/(1-p)]/4\)。
自然kernel有固定正floor，仍在调用前检查0<p<1。
外部目标没有C0局部偏好条；不能把NDU contraction credit替代w。

## 3. proposal与硬目标边界

evaluate_actual只读terminal真实scores及其源tree绑定，返回无扰动CE/NDU。
evaluate_proposal接受每叶平滑质量均值、平滑外部moment和相应head-output score bars；
它们必须来自同一tree、完整joint target law及固定Gaussian协议。
其NDU是同一C0图作用于平滑叶均值；外部CE由平滑moments形成。两者明确是proposal-only。
cotangents返回leaf scalar sensitivities及actor/kernel/state bars。只有proposal对象能把这些scalar bars与Gaussian输出bars组合为head cotangent；actual对象的head bar固定0，真实硬codec不假装可微。

原head.pullback已承担numeric tanh斜率；core.proposal_pullback再承担head/readout/actor/kernel/20carry/唯一initial/input链。本模块不重复任何物理反向。
finite sample经过非线性C0/归一CE的plug-in仍一般有偏，不能因完整链式规则正确而称真实硬目标梯度或保证收益。
同一row相同depth完整400字相同的兄弟需具有相同续值；actual确定性图应满足，proposal须在这些同可见结果上共享噪声/估计，不能用独立MC差异制造额外状态信息。

原件/资源：evaluate/cotangents要求显式retain_c0(record)，每次原adapter的request及完整return都在后续断言前交给该回调；terminal真实返回另由caller即时保全，所有actual与proposal评价计费。只检查callable不证明实际存储，外层必须提供真正持久化实现和失败原件。这里没有执行器、sigma/K/优化菜单、训练和实际资源资格。普通F64 exp/log/implicit residual不是outward证明。
