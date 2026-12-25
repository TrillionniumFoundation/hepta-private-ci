# 多终端因子、精确排己量与一次终点推断

2026-12-14。本文是可实施算法的理论设计，尚未实现或执行本目录资格。已只读核对父目录 `finite_boundary_control` 的 THEORY、PROTOCOL 和 `finite_control.py`；读取时的原字节与 SHA 保存在 `SOURCE_AT_REVIEW.json`。不改写其已冻结研究或实验结论。

## 1. 可以缩小的成本，以及不能省略的条件

在 reference Cell CTMC 独立、终端 likelihood 给出显式小 scope 因子图时，反向势是一个有限 factor-graph partition function。给定消元顺序，一次前向消元及一次反向传递即可计算所有 Cell 的排己量；不需要把 m 个两项因子的乘积先展开为至多 `2^m` 个全局 product 项，也不需要为每个 Cell 重新消元。

若只消费终端参数，可进一步先从联合最优终端分布抽样，不模拟路径。若要生成同一最优边际路径律，可在抽到完整终点后让各 Cell 独立运行 reference bridge。这将跨 Cell 的反复状态推断转为一次终点联合推断，但它仍支付终点因子构建、消元、联合抽样与终点分发的费用；并且**边际 state-path KL 与 controller 已获知抽样终点时的条件跳率熵成本不同**。

核心条件是终端表示的实际结构与消元宽度。reference 独立本身不能把全局 likelihood 变成局部因子，也不能保证 controlled Cells 独立。本方法不构成一般 LLM 参数反演、唯一权重恢复或训练效率结论。

这里使用的 bucket elimination 和 sum-product 属于已有正式发表方法：Dechter, *Artificial Intelligence* 113 (1999), 41–85，及 Kschischang–Frey–Loeliger, *IEEE Transactions on Information Theory* 47 (2001), 498–519。本文不把这些方法宣称为新算法；以下给出其在父模型中的自足代数、信息条件和逐项成本。

## 2. 明确的模型

Cell i 的有限参数编辑状态集为 \(\Omega_i\)，大小 \(d_i\)。已知 row-convention 生成元 \(A_i\)，参考生成元为 Kronecker 和。给定共同时间 t 与当前完整状态 \(x=(x_1,\dots,x_K)\)，记

\[
P_i(\tau)=e^{\tau A_i},\quad \tau=T-t,\quad p_i(z_i)=P_i(\tau)_{x_i z_i}.
\]

条件于当前状态，reference 终端变量 \(Z_i\) 独立。初态是父模型中的确定 checkpoint；随机初态需逐初态条件化，不用一个全局 normalizer 偷改初始分布。

假设原终端目标**确实给出**

\[
g(z)=\prod_{a=1}^m\psi_a(z_{S_a}),
\qquad 0<\varepsilon_a\le\psi_a\le1,
\qquad \varepsilon=\prod_a\varepsilon_a>0. \tag{1}
\]

等价终端代价为 \(\Phi=-\beta\sum_a\log\psi_a\)。这是定义相同目标的精确乘积分解。把同一证据随意重复相乘会改变目标；若把它解释为数据的联合 likelihood，还需给出相应统计模型。仅作为已定义的加性终端 cost，不需要额外声称观测相互独立。

每个 factor 必须给出 scope、变量顺序、精确表或可核验的精确表达式。验证过的 factor 取值界属于输入条件，不能用抽样最小值替代。下文先使用非负表；有符号 CP 辅助表示在第 7 节单独处理。

## 3. h 与真正的排己量

由参考条件独立性，

\[
h(t,x)=\sum_{z\in\prod_i\Omega_i}
        \left[\prod_i p_i(z_i)\right]
        \left[\prod_a\psi_a(z_{S_a})\right]. \tag{2}
\]

这是 factor graph 的归一化常数，且 \(\varepsilon\le h\le1\)。因子之间允许共享终端变量；共享变量的两个 expectation 不能分别计算后相乘。

对 Cell i 定义排除其 reference unary 的量

\[
M_i(z_i;t,x_{-i})=
\sum_{z_{-i}}\prod_{j\ne i}p_j(z_j)\prod_a\psi_a(z_{S_a}). \tag{3}
\]

它仍保留所有涉及 i 的 likelihood factors，不能把它们一并删除。由 (1)，\(\varepsilon\le M_i\le1\)。对每个候选本地状态 j，

\[
H_i(j)=\sum_{z_i}P_i(\tau)_{jz_i}M_i(z_i)
      =h(t,x^{i\leftarrow j}). \tag{4}
\]

所以原支持上的瞬时受控速率为

\[
A_i^*(x_i,j;t,x_{-i})
=A_i(x_i,j)\frac{H_i(j)}{H_i(x_i)},\qquad j\ne x_i. \tag{5}
\]

完整排己向量长度只有 \(d_i\)。已知该向量后，只求当前允许的 outgoing destinations 时，本地运算为 \(O(d_i[1+e_i(x_i)])\)；求全部候选状态为 \(O(d_i^2)\)。局部半群的构建费用另计，不能藏在这个计数中。

将每个 unary 的各 entry 视为自由代数变量，则

\[
M_i(z_i)=\frac{\partial h}{\partial p_i(z_i)}. \tag{6}
\]

这是有限多项式的逐项求导，且 h 对每一整组 unary 是多仿射的。这里求的是自由 entry 的偏导，不是沿概率单纯形归一化约束的导数。即使某些 \(p_i(z_i)=0\)，(3)、(6) 仍定义良好。用 posterior marginal 除以 unary 恢复排己量会在这种情况下出现 `0/0`，无法得到替代状态的必要值。

## 4. 一次 forward/reverse bucket elimination

固定一个明确的变量消元顺序 \(\pi\)。把每个原 factor 和每个 unary 放到其 scope 中最早被消去变量的 bucket。第 i 个 bucket 的当前输入 factors 为 \(f_{i1},\dots,f_{iq_i}\)，scope 并集为 \(B_i\)，其中包含要消去的变量 i；令 \(N_i=B_i\setminus\{i\}\)。生成消息

\[
u_i(z_{N_i})=\sum_{z_i}\prod_{\ell=1}^{q_i}
f_{i\ell}(z_{S_{i\ell}}). \tag{7}
\]

若 \(N_i\ne\varnothing\)，把 \(u_i\) 放进其中最早剩余变量的 bucket；否则它是一个 component 的标量。最后把 component 标量相乘得到 h。精确性直接来自有限求和的交换与分配律。

保留所有 bucket 输入引用与生成的消息。以最终 h 的 adjoint 为 1，逆消元顺序传播。若 \(\alpha_i(z_{N_i})=\partial h/\partial u_i(z_{N_i})\)，则对该 bucket 的一个输入 factor \(f_{i\ell}\)，

\[
\frac{\partial h}{\partial f_{i\ell}(c)}
=\sum_{b:\ b|_{S_{i\ell}}=c}
\alpha_i(b|_{N_i})
\prod_{r\ne\ell} f_{ir}(b|_{S_{ir}}). \tag{8}
\]

对原始 unary 的 adjoint 就是 (3)。这是对 (7) 的有限乘加规则逐项应用 chain rule，不借助近似、采样或 loopy BP 的收敛假设。

每个 bag assignment 的所有排己 products 用 prefix/suffix product 生成，避免除法和零值错误。前向只用加乘；反向也只用加乘及索引求和。不要把消息先归一化却丢失其缩放常数，然后把反向值冒充未归一化 M。小型 exact 原型保留所有 Fraction 的原尺度。

## 5. 严格计算、存储、通信和位数计数

定义

\[
D(S)=\prod_{v\in S}d_v,\qquad D(\varnothing)=1,\qquad
w_\pi=\max_i(|B_i|-1).
\]

这里使用 bag 大小减 1 的宽度约定。它是给定顺序的 induced width；未证明最优前不能把它称为最小 treewidth。图的 primal edges 来自同一 factor scope 中任意两变量。Scope 本身大时，第一步就有相应 clique。

### 5.1 运算次数

逐 bag assignment 计算 q_i 个输入、prefix/suffix、前向求和及反向累加，整体 field operations 为

\[
O\!\left(\sum_i(q_i+1)D(B_i)\right). \tag{9}
\]

每个原 factor/unary 进入一个 bucket，每个生成消息最多进入一个后继 bucket，故 \(\sum_iq_i\le m+2K\)。当 \(d_i\le d\) 时，

\[
O((m+K)d^{w_\pi+1}). \tag{10}
\]

这一界同时涵盖全部 M_i，未再乘 K。异构状态数时应报告实际 \(D(B_i)\)，而非用未说明的统一常数 d。求一个好的消元顺序和构造 factor table 的成本另计；原型采用预先冻结顺序，不把排序器的耗时或最优性当作已解决。

直接 Python projection 还会为每次 lookup 做 `O(|scope|)` 个整数 index 步骤。候选实现单独记录这些步骤，因此 field-operation 界不是无条件的实际运行时间界。预存 projection tables 可以换时间，但会增加存储，首版不隐藏这种取舍。

### 5.2 存储

若按 assignment 流式计算 bucket product、保留输入 factors 与输出消息而不存整张 bag product，则主存为

\[
O\!\left(\sum_aD(S_a)+\sum_i d_i+\sum_iD(N_i)\right) \tag{11}
\]

个有理数，另有同阶 adjoint、索引与每次 prefix/suffix 临时区。简单实现若额外缓存完整 bag product，会增加 \(\sum_iD(B_i)\)，必须如实记录。

### 5.3 按 Cell 持有 bucket 的通信

让 Cell i 持有消去自身变量的 bucket、自身 unary，以及预先分配到本 bucket 的原始 likelihood factors。每个 \(u_i\) 向后继 bucket 传 \(D(N_i)\) 个有理数，反向 adjoint 回传相同 shape。非根 bucket 一次全量 forward/reverse 的 payload 数为

\[
2\sum_{i:\ N_i\ne\varnothing}D(N_i), \tag{12}
\]

再加 disconnected component 的标量组合。原 factor 的首次安置、model metadata 和当前时间/状态身份绑定不在这个表项计数内，应单列。若实际部署不能按这种 owner 分配，还要计 unary 和 M 的传输，最多另加两次 \(\sum_i d_i\) 的向量发送。

这是逻辑 bucket-tree 的消息费用；真实网络拓扑中的路由、重发、认证和进程控制另计。并行深度受消元依赖树高度限制，一次 inward/outward 需约两次依赖路径长度；树宽小不保证直径小。

一条真实 jump 在固定 t 只改一个 unary，但其他 Cell 的 cavity 一般会变，更新可能传播整个树。随着时间 t 改变，各半群 unary 也改变。若选择在线 Markov h-transform 模式，就不能把旧 snapshot 消息无说明地跨时复用。Model/factor/order/time/epoch/snapshot 都需绑定；这只检查一致身份，不认证内容诚实。

### 5.4 有理位数与数值稳定性

设所有输入表 entry 的分子/分母最多 B bits，输入有理数总数为 L。相同数值若来自不同 factor occurrence 或不同 table entry，仍各计算一份输入，不按数值去重。以所有输入分母的乘积作公共分母，bit 长度至多 BL。每个中间项由原 factor 各使用至多一次的多项式组成；在非负输入不超过 1 的条件下，未归一化求和最多引入 \(\sum_i\log_2d_i\) 的计数位数。可取保守幅度界

\[
B_*=O(BL+\sum_i\log d_i).
\]

反向消息也对应互补因素的有限求和，满足同类界。于是 (9) 是 arithmetic-operation 数，bit 成本还要乘 exact rational 运算的实际 \(C_{\rm rat}(B_*)\)，通信位数按各消息实际 numerator/denominator 长度计。不得把每个 Fraction 当固定 8 bytes。

因子数增加时 \(\varepsilon=\prod_a\varepsilon_a\) 可能很小。低树宽不消除 `1/epsilon` 的速率上界、浮点分母敏感性或固定点位宽要求。本原型用 Fraction；移植到浮点/HIA 需要另给外向舍入与真实分母下界。

## 6. 参考独立不推出受控独立，也不推出局部当前状态依赖

考虑三个二状态 Cell，参考生成元均为
\(A=[[-1,1],[1,-1]]\)，剩余时间 \(\tau=\log2/2\)，因此

\[
P(\tau)=\begin{pmatrix}3/4&1/4\\1/4&3/4\end{pmatrix}.
\]

终端有两个相邻因子 \(\psi_{01},\psi_{12}\)，相等时为 1，不等时为 1/2。该图是宽度 1 的链，且 \(g\ge1/4\)。手推结果：

| 当前状态 | Cell 0 cavity `M0(0), M0(1)` | h | Cell 0 `0→1` 速率 |
|---|---|---|---|
| `(0,0,0)` | `(47/64,31/64)` | `43/64` | `35/43` |
| `(0,0,1)` | `(37/64,29/64)` | `35/64` | `31/35` |

Cell 0 的当前状态和直接邻居 Cell 1 都没变，但两跳外 Cell 2 改变了它的受控速率。不能把 reference 的独立生成元或 terminal 图的局部 edges 当成 controlled process 的条件独立图。

同一个例子，分别求两个 factor 的 reference expectation 都是 `13/16`。将它们相乘得到 `169/256`，而正确联合 h 是 `43/64=172/256`；差 `3/256`。这个固定反例拒绝“多个终端因子各自传播然后直接相乘”的捷径。

## 7. 与原 CP 展开的关系，以及全局 factor 的困难

若每个观测已有

\[
\psi_a(z)=\sum_{r_a=1}^{R_a}c_{ar_a}\prod_{i\in S_a}g_{iar_a}(z_i),
\]

可保留辅助 rank index r_a，不展开其所有组合。此时

\[
h=\sum_{z,r}\prod_i p_i(z_i)\prod_a c_{ar_a}
\prod_{a,i\in S_a}g_{iar_a}(z_i). \tag{13}
\]

这是另一个 factor graph；优化消元顺序可避免某一种展开，但费用由新的带权图和所有状态数共同决定。“至多 \(2^m\) 个直接展开项”是展开上界，不是每个问题的最小 CP rank 下界。

若每个观测都涉及全部 K 个 Cell，rank-index 图包含完整二部图 \(K_{K,m}\)。其宽度为 \(\min(K,m)\)：先消较大一侧给出上界；设 \(p\le q\)，取 p−1 个各含一条两侧匹配边的 branch sets，再取剩余的一对单点，得到 \(K_{p+1}\) minor，给出相同下界。这个图论结论只约束通用 graph elimination 表示，不能排除特殊数值对称性或另一种表示进一步压缩。

所有 rank index 为二元时，先消 Cell 会产生 \(2^m\) 大小的 rank separator；先消 rank index 则会产生 \(\prod_i d_i\) 大小的 Cell separator。它可能在两种指数方向中选择较便宜者，却不保证追加全局观测仍是固定成本。

父模型 OR 的两项 CP 系数含负值。式 (13) 作为有限代数求和仍正确，但这些带符号“latent weights”不能当概率直接抽样。必须使用原正 likelihood factor，或另构造并核验非负辅助变量表示；后者的新增变量、状态数与图宽都要计入。例如用累积 OR 的二状态辅助链可局部表示单个 OR，但多条观测链共享各 Cell 时，会重新引入跨观测 separator。低 arity 不自动等于低 treewidth。

更根本的自足下界：若 g 仅作为任意全局黑盒提供，且当前 reference terminal 对所有 z 有正质量，任何没有询问某个 z 的 exact h 算法都无法区分两个只在该点改变 g 的合法正函数。两者 h 相差 \(p(z)\Delta g\ne0\)。因此，最坏情况下必须询问全部 \(\prod_i d_i\) 个终点。已知 input/output 本身没有给出可绕过这个下界的 factor scope、低秩或小树宽结构。

把网络 forward 中间激活加作辅助变量可以降低单个 factor arity，但可能扩大状态空间和图宽。要应用到实际模型，必须真实构造并量化共享参数、多个样本与跨层连接所形成的 separator；本设计没有假定 Transformer 的终端 loss 自动局部化。

## 8. 一次联合终点抽样与本地桥

令确定初态为 x0，reference 终端质量为

\[
p(y)=\prod_i P_i(T)_{x_{0i}y_i},\qquad
\pi(y)=\frac{p(y)g(y)}{h(0,x_0)}. \tag{14}
\]

对任意可达终点 y，父模型 Gibbs 路径律满足

\[
Q_*(\cdot\mid Z_T=y)=P(\cdot\mid Z_T=y)
=\bigotimes_i P_i(\cdot\mid Z_{iT}=y_i). \tag{15}
\]

第一步因为倾斜密度在固定终点事件上为常数；第二步因为参考 Cell 的整条路径独立，且 conditioning event 是各 Cell 终点事件的交。于是

\[
Q_* = \sum_y\pi(y)\bigotimes_i P_i(\cdot\mid y_i). \tag{16}
\]

算法可以先精确联合抽样 y，再分发每个 y_i，之后各 Cell 生成自己的桥。边际路径律与 h-transform 相同。没有必要在每个 snapshot 跨 Cell 重算 M，前提是目标只含终端项、reference 真正独立，而且允许这种联合随机终点的生成方式。运行中增加反馈目标、跨 Cell 约束或修改参考动力学时，不能直接继续用这条分解。

如果产品只消费终点参数，(14) 已是所需分布，不必模拟桥。它仍给出一个随机参数选择规则；MAP、path mean 或 \(-\beta\log h\) 都不是自动得到的唯一权重最优解。MAP 优化的是 \(\Phi(y)-\beta\log p(y)\)，一般不等于单独最小化 \(\Phi\)。

### 8.1 由消元表精确抽样

保留 (7) 的输入 factors，从逆消元顺序抽样。已经抽出的 separator 取值为 s 时，

\[
\Pr(Z_i=z_i\mid s)=\frac{\prod_\ell f_{i\ell}(z_i,s)}{u_i(s)}. \tag{17}
\]

沿正概率 branch，分母严格正。把这些条件概率相乘，生成的消息分子分母逐级相消，得到 (14)。对照可以枚举所有小终点并验证这一恒等式；不需要 Monte Carlo 频率声称 exact。

单次抽样在完成前向表后约需 \(O(\sum_i q_id_i)\) 次表查询和乘加，另加随机 bit 成本。一般有理概率的 exact sampler 先化成公共分母 D 的整数权重，从 `ceil(log2 D)` 个无偏 bits 生成整数 U，若 `U>=D` 重取，按累积整数权重选择。平均尝试少于 2；bit 费用仍随 D 的长度变化。不能用 `U mod D` 替代拒绝步骤。

按 bucket 分布时，反向抽样只需向子 bucket 发送已采 separator assignment，而无需整张 adjoint table；这是与“计算所有 cavities”不同的任务和通信量。每条边需约 \(\sum_{v\in N_i}\log_2d_v\) bits 的赋值及 metadata，再加 endpoint 分发与随机性协调。前向 separator tables 的成本仍在。

## 9. 固定终点有限 CTMC 桥：速率可发散，但熵与跳数可有限

单 Cell 条件桥目标 y 的瞬时速率为

\[
r^{(y)}_{ab}(t)=A_{ab}\frac{P(T-t)_{by}}{P(T-t)_{ay}},\quad a\ne b, \tag{18}
\]

定义在有正 future mass 的 bridge support 上。有限齐次链在有限 T 不爆炸；若 \(p_y=P(T)_{x_0y}>0\)，条件路径律相对 reference 的密度是 \(\mathbf1_{Z_T=y}/p_y\)，所以

\[
D_{\rm KL}(P(\cdot\mid y)\|P)=-\log p_y<\infty. \tag{19}
\]

设 reference 最大退出率为 \(\Lambda<\infty\)，则

\[
E[N_T\mid y]\le\Lambda T/p_y<\infty. \tag{20}
\]

因此桥的跳数几乎必然有限且均值有限；这不要求每个状态上的近终端速率一致有界。若 a 到 y 的最少跳数为 r≥1，则
\(P(\tau)_{ay}=c_{ay}\tau^r+O(\tau^{r+1})\)，其中最短路径正率乘积给出 \(c_{ay}>0\)。沿最短路径下降一步的边有 `1/tau` 级比值；总领先退出率为 \(r/\tau\)。因为初始于 a 的最短路径展开满足 \(\sum_bA_{ab}c_{by}=r c_{ay}\)，这一系数也是直接可核的。

明确二状态例子：单位翻转率、从 0 到 y=1、\(T=\log2/2\)，有 \(p_y=1/4\)。剩余时间 \(\tau\) 的桥速率

\[
r_{01}=\coth\tau\sim1/\tau,
\qquad r_{10}=\tanh\tau\sim\tau,
\]

而路径 KL 恰为 \(\log4\)。此例 reference 跳数为 Poisson(T)，桥要求奇数跳，所以
\(E[N_T\mid y]=T\coth T=3T<\infty\)。这与连续扩散的零测点终端约束不同：有限状态下事件本身有正概率。

在有限链的 bridge 支持上，以已知目标 y 的过滤计量，通常的逐时跳率熵积分与 (19) 相等；可先截到 T−δ 应用有界区间路径似然，再取 endpoint 条件密度极限。\(\log P(\delta)_{X_{T-\delta},y}\) 的尾项在有限状态和最短路径幂次下按 \(O(\delta^r|\log\delta|)\) 消失。该结论仍不保证硬件可实现无界速率；若生产控制幅度有上限，需截断/另求受限桥并保留其误差与代价。

## 10. 终点已知给 controller 时，多出什么信息成本

式 (16) 精确复现的是混合后的边际 state-path law。它不等于说每个已获知 y 的 bridge controller 都使用原 h-transform 的同一 Markov 速率。后者是未揭示 latent y 时，条件于当前整体状态的平均强度。

设终点为有限集合，约定 \(0\log0=0\)。混合路径的 KL 为

\[
D_{\rm KL}(Q_*\|P)=D_{\rm KL}(\pi\|p).
\]

但平均条件桥 KL 是

\[
\sum_y\pi(y)D_{\rm KL}(P(\cdot\mid y)\|P)
=\sum_y\pi(y)[-\log p(y)]
=D_{\rm KL}(\pi\|p)+H(\pi). \tag{21}
\]

若参考比较对象在扩展系统中是“先独立取 Y~π，再运行未条件化 P”，联合目标与该参考的 KL 正好是左边；边际化掉 Y 才得到右侧第一项。若实际费用按 controller 已知 Y 后的 conditional rate entropy 收取，不能忽略 \(H(\pi)\) 并宣称仍达到原无 latent 信息成本的值。只消费终点，或问题的目标确实只计边际 state-path KL 时，(16) 仍是正确生成策略。

一个无须数值 log 近似的结构对照：二状态 reference 从 0 出发，T 如上，取 \(g=(1/2,1)\)。则 p=`(3/4,1/4)`，Z=`5/8`，π=`(3/5,2/5)`。混合 KL 为
\((3/5)\log(4/5)+(2/5)\log(8/5)\)，条件桥平均 KL 为
\((3/5)\log(4/3)+(2/5)\log4\)，两者差正好是 \(H(3/5,2/5)>0\)。首验只核对其精确概率及符号恒等式，不把普通 float log 当严格误差判据。

## 11. 应冻结的范围

最小实现采用 Fraction dense factor、显式 order、一次 forward/reverse、固定正 factor gate；首次只做 3 个小模型及预定反例，见 `PROPOSED_PROTOCOL.zh-CN.md`。只先验证 exact h/cavity/rate、endpoint 条件分解与表示成本，不实现云端在线控制、不模拟需要指数/根求解的连续跳时、不调用真实 owner，也不声称 full LLM 距离因此清零。

这里实际缩小的是多目标 **已有低宽度表示** 时的表示与重复推断成本，并提供仅终端消费时避免重复跨 Cell 消息的正确路径。全局目标 scope、可构建的参数编辑 reference、控制可写性、诚实数据来源、全精度数值费用和真实任务质量仍要分别解决。

## 正式 primary sources

1. Rina Dechter, *Bucket elimination: A unifying framework for reasoning*, Artificial Intelligence 113 (1999), 41–85. [正式 DOI](https://doi.org/10.1016/S0004-3702(99)00059-4)，[作者大学公开的正式论文](https://ics.uci.edu/~dechter/publications/r76A.pdf)。用于方法归属；本文的 CTMC cavity 和具体成本逐式自足推导。
2. Frank R. Kschischang, Brendan J. Frey, Hans-Andrea Loeliger, *Factor Graphs and the Sum-Product Algorithm*, IEEE Transactions on Information Theory 47(2) (2001), 498–519. [正式 DOI](https://doi.org/10.1109/18.910572)，[作者正式出版物目录](https://www.comm.utoronto.ca/~frank/PUBgraphs.html)。只用于正式方法归属，不引用 preprint。
