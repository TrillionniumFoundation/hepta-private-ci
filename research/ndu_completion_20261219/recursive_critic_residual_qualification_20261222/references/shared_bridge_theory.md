# 已验证 CE 到一般递归 NDU：共享策略的可实现性桥接

状态：SOURCE ONLY。本文不修改已冻结 CE/H3 源，不运行新检查、模型或训练。新问题不是再求一遍无限制树最优值，而是：同一 encoder/body/actor 参数能否实现该策略，不能实现时如何界定差距，以及如何对实际可实现目标求导。

## 1．三层目标必须分别绑定

原仿射 NDU、固定根风险的全局 entropic CE、一般递归 driver 是不同目标。现有 CE 实际资格为75案例/381检查，直接指数矩与递推对照使用4470保存政策行，模型调用为0；这些事实来自已保存 RESULT/退出投影，而不是本轮重算。[S8–S9]
一般合同是 \(dY=-f(t,X,a,Y,Z;w)dt+Z^\top dW\)，或明确的有限算子 \(V_n=A_n(w,h_n,q_n,V_{n\cdot})\)。原有限 tanh 隐式算子与另选的 CE+反馈算子也各自有 profile；它们没有由 CE 成功而获得等价身份。[S1 R1、R10；S2 D4；S3 R13–R18]
可以复用的是公开历史、相同 receipt 继承、正支持完成性、付费 STOP、预算与全政策库存的接口。不能直接复用 CE 的指数矩、归一化 tilted adjoint、pure-action 证明、误差常数1或隐式时间步精确性。

本文固定有限公开历史树、局部不变支持/信息集/菜单、可积终值及同一费用定义。所有正概率分支必须完成并付得起提交；不可行分支不能靠负值、零 adjoint 或低风险权重隐藏。一般 driver 额外需要指定唯一解、单调比较与可拼接性；局部导数还需要相应光滑域。谈实际取到节点最优时，再假设本地控制集有限，或紧且算子连续；否则仅讨论已定义的有限supremum和相应近似。

## 2．CE 对 BSDE 的准确识别，而非一般替换

本小节先证明没有内部跳费的 Brownian 连续段。设 \(d(t)=e^{-\delta t}>0\)，固定 \(\delta,\gamma_0\)，\(r_t\) 为该段已定义的净flow，终点
\(G_{\rm abs}=\int_0^T d(s)r_sds+d(T)\Psi\)。采用同一真实过滤，先条件于已知输入。
令
\[
\bar Y_t=-\gamma_0^{-1}\log E[e^{-\gamma_0G_{\rm abs}}\mid\mathcal F_t],
\quad A_t=\int_0^t d(s)r_sds,\quad Y_t=(\bar Y_t-A_t)/d(t).
\]
在有限T、净flow绝对积分和Ψ有界、Brownian predictable representation及相应解/比较条件下，Itô 公式给
\[
d\bar Y_t={\gamma_0\over2}\|\bar Z_t\|^2dt+\bar Z_t^\top dW_t,\qquad
dY_t=-[r_t-\delta Y_t-\tfrac12\gamma_0d(t)\|Z_t\|^2]dt+Z_t^\top dW_t,\quad Z=\bar Z/d.
\tag{B1}
\]
证明只需对指数条件鞅取对数，再对 \(d(t)Y_t+A_t\) 用乘积法则。因此本轮 CE 的局部风险参数 \(\gamma_t=\gamma_0d(t)\) 对应这个特定 quadratic driver。
反过来，若使用 \(f=r-\delta Y-\rho_t\|Z\|^2/2\)，绝对单位的二次系数是 \(\rho_t/d(t)\)。固定 \(\rho>0,\delta\ne0\) 通常不是同一个固定根 \(\gamma_0\) 的终端 CE；一般 \(f_y,f_z\) 更不被 B1 覆盖。[S1 R10；S8 C2–C5]
一次性encoder/STOP费用须按原时点用明确边界、终端或jump合同接回，不得为套B1而挪动费用。categorical 新信息需有限事件递推或 jump-martingale，不能把 token/持时标签当 \(dW\)。CVaR 的风险预算 \(z_{\rm risk}\) 与效用 integrand \(Z\) 也不是同一对象。

## 3．状态与聚合时钟：动态一致性有两种含义

最保守状态为
\[
s=(\text{public history},h_w,\text{belief/cache},u,\text{现有输出/完成责任},
t,B,c,\text{driver/profile/version},\text{policy commitment}).
\]
若另有全局 CVaR 门，再带固定 \(\eta,z_{\rm risk}\)；只在 CE profile 中可用 \(\gamma_t\) 表示其风险缩放，不替代期限和其他真实时钟字段。累计隐藏费用/持时与未来质量相关时，须保留联合过滤信息，不能只存其平均值。encoder、规划、失败、提交全部先准入并计费。[S5 §§2–4；S6–S8]

对一个已定义、适定且满足 comparison 的 BSDE，其条件评价具有 flow 性质：
\[
\mathcal E^f_{t,T}[\Psi]=\mathcal E^f_{t,\sigma}[\mathcal E^f_{\sigma,T}[\Psi]]
\tag{B2}
\]
其中 \(\sigma\) 为可接受的停止时刻，前后使用同一 driver、状态、实际累计费用和终端单位。证明是拼接同一解，再用唯一性；优化还另需控制可拼接。随机 macro 的完整持时/中间状态必须足以定义这项评价，不能把 \(E[\Delta t]\) 直接当真实时长。
对声明的有限算子，动态一致性仅指在**冻结聚合图**上递归自洽。它不自动满足任意时间拆分的 B2。例 \(y=v+h ay\)、\(a=1/4,h=1,v=1\)：一步 \(4/3\)，两次半步 \(64/49\)，差 \(4/147\)。两者都单调且根唯一，却是不同离散目标；连续线性 driver 的精确值为 \(e^{1/4}\)。
所以新增日志、缓存拆分或规划调用，不能无声明地多应用一次 \(A\)。执行 DAG 的共享只有在局部参数邻域内数学函数及 AD 边相同才合法。若目标确为连续 BSDE，应证明离散一致性/稳定性/误差；本轮不声称这些条件已在真实模型闭合。[S2 D4–D7；S3 R10–R18；S5 §6]

费用的插入位置也属于 profile。对上述隐式步若 flow 为 \(ay-c/h\)，\(c=1/4\)，则正确 \(y=(1-c)/(1-a)=1\)；把它误换为“先评价无费续值、最后减同样c”会得到 \(4/3-1/4=13/12\)。不能从 CE 的 cash translation 性质推断一般 driver 允许移动费用。

## 4．共享参数为何阻断逐节点 oracle

固定生成参数后，令 \(\Pi_{\rm rect}\) 是允许在各公开历史独立选择、并保持全部完成约束的策略类。单调算子和拼接性质可证明 Bellman 值
\(V^*=\sup_{\pi\in\Pi_{\rm rect}}J(\pi)\)。
真实网络给出的类却是
\[
\Pi_{\rm shared}=\{\pi_\phi:\ \phi\in\Phi,\ \pi_\phi(a\mid s)
\text{ 在所有节点使用同一参数/特征合同}\}\subseteq\Pi_{\rm rect}.
\]
这里Φ只含在同一完成/预算合同下全正支持可行的版本。因此仅有 \(\sup_{\phi}J(\pi_\phi)\le V^*\)。根动作唯一、树上每个局部最大值可取，都不证明存在同一 \(\phi\) 实现全部取值。共享生成参数还改变物理核，比较上界时必须固定同一生成版本。

以下为同一物理树上三个显式有限目标的反例，终端效用单位自行声明，不替换旧H3的Ψ或实模型评分。
最小反例保留公开信息和付费完成：H=3，第一步公开 L/R 各半；第二步选 A/B，费用及硬支出各1/2；第三步 STOP 再付1/2并吸收。总预算1，所有支可完成，\(\beta=1\)。L中A、R中B的终端效用载荷为2，其余为0，净回报为±1。
若两历史的 actor 特征都相同，同一参数给 \(P(A\mid L)=P(A\mid R)=p\)。成功概率恒为1/2，所以所有共享p的仿射净值0；可区分历史的 oracle 值1。这里L/R确实公开，差距来自表示/共享约束，不是偷看隐藏标签。
若特征相同只在当前θ发生，反例只限制该固定特征投影；若要限制全部联合参数类，须结构上对全θ保持相同，例如encoder不接收这个公开receipt。不能由单个状态碰撞推断神经模型永远无法改善。
固定 \(\gamma=\log2\) 的全局 CE 下，共享策略的指数矩为5/4，oracle为1/2；共享值 \(-\log(5/4)/\log2<0\)，oracle值1，任意 \(0<p<1\) 都不消除差距。
另设一个明确**非CE**根算子 \(y=m+(3/16)y^2\)，指定 \(y\in[-4/3,4/3]\)，\(m=(v_L+v_R)/2\in[-1,1]\)。该区间上 \(1-(3/8)y\ge1/2\)，映射为压缩且根唯一/单调。共享两子值为 \(2p-1,1-2p\)，根值0；oracle两子值1，根值4/3。故共享策略缺口同样存在于非线性递归 profile；这第三个 profile 不替代原仿射目标。

## 5．可表示的具体条件与可执行承诺

冻结状态特征 \(f_n\)（含常数列）和合法菜单，线性 softmax actor 对正目标律 \(\mu_n\) 的精确可表示性等价于存在共同列 \(w_a\)，使
\[
f_n^\top(w_a-w_b)=\log {\mu_n(a)\over\mu_n(b)}
\quad \text{对每个节点及合法 }a,b.
\tag{B3}
\]
必要性来自 softmax 比值；充分性由同一菜单归一化。不同菜单须全部纳入同一约束系统。这是整张目标政策的表示条件；只要求实现其价值时应检查相关可达历史，不把单个不可达冲突自动算成正值差。有限 logits 不能精确表示含零概率的确定策略。
若采用 greedy 部署，严格可表示条件是同一组线性不等式
\(f_n^\top(w_{\pi^*_n}-w_b)>0\) 对全部合法竞争动作成立；有限节点时可等价缩放为统一正 margin。实际 F64/平局/概率 underflow 仍另验，实数可解不等于机器路径相同。
相同特征不可能同时给 A/B odds 3和1/3；给两个节点相反可见特征才可能用共同权重实现。encoder 可训练后 B3 变成共同非线性可行问题，不应把“网络很大”当作存在性证明。

最小可实现路线有两种：直接评估一个已承诺共享 \(w\) 的完整递归目标并训练它；或预先冻结有限参数目录，在根选择一个目录项、全请求保持该项不变，各项分别评估后取根最大。后者精确解的是该有限共享类，不是无限制节点 oracle。
仅把“当前theta”放入state，却允许每个子节点重新优化成不同theta，仍然破坏承诺。跨输入共用训练参数时也不能逐输入各选一个最优目录项再称同一网络；输入条件化选择须本身是已定义的策略，并计其费用。
对于一般 \(A\)，纯动作最优性必须来自该动作/彩票层的单独假设；单调 child sensitivity 本身不限制概率依赖。例如 \(A(\mu,v)=\sum\mu v+\kappa H(\mu)\) 对child单调，却在两个零值动作间偏好随机化。本文不把这个另选熵奖励加入原NDU。[S6–S7]

## 6．投影到共享策略后的误差，使用效用敏感性

固定同一生成版本、同一树和同一终端，记候选共享策略 \(\pi\) 的单步算子为 \(\mathcal T_n^\pi\)。假定 oracle 的本地控制域包含它，且有关凸续接域上算子 \(C^1\)、各 child 导数非负。定义
\[
e_n=V_n^*-\mathcal T_n^\pi(V^*_{n\cdot})\ge0,\quad
\Delta_n=V_n^*-V_n^\pi,\quad
\bar\alpha_{nj}=\int_0^1\partial_{v_j}\mathcal T_n^\pi
(V^\pi_{n\cdot}+t\Delta_{n\cdot})dt .
\]
有限维基本定理给出**精确**递推
\[
\Delta_n=e_n+\sum_j\bar\alpha_{nj}\Delta_j,\qquad
\Delta_{\rm root}=\sum_{n\ {\rm internal}}\bar\lambda_ne_n,\quad
\bar\lambda_{\rm root}=1,\quad\bar\lambda_j=\bar\lambda_n\bar\alpha_{nj}.
\tag{B4}
\]
终端差为0。证明是加减同一个 \(\mathcal T_n^\pi(V^*)\) 再逐层展开；若叶也近似，另加叶差项。若第k层行和有统一上界L_k，则根差≤\(\sum_k(\prod_{i<k}L_i)\max_{\text{层}k}e_n\)。
这不是使用已访问样本的平均误差，也不是以物理到达概率加权。前述非CE反例在p=1/2时，两个子节点局部损失均1，根的两个积分敏感性均2/3，根差4/3；换成物理各半会错误给1。使用当前点导数而不是线段上的统一界也不能得到这个有限差距保证。
若单步仅改变同一物理核上的动作律，且整个连接概率段上 \(\operatorname{osc}_j(\partial_{q_j}A)\le C_n\)，则 \(e_n\le C_n\,TV(q_n^*,q_n^\pi)\)。这是积分与零和概率扰动的界；须覆盖支持边界和共同child槽，不能从训练平均KL或一个点的critic拟合代替。联合更新encoder/body会改变状态/核，此项须与相应模型/状态误差分开。

## 7．实际共享目标的完整梯度

固定可微参数邻域及其可行树，所有 live 状态由同一个encoder/body/形成参数生成。声明联合聚合节点时可写 \(q_{nj}=\mu_w(a\mid h_n)p_w(y\mid h_n,a)\)；若原profile分成actor与结果两个聚合节点，则分别使用μ与p，不能借概率可乘合并非线性聚合。定义
\[
\alpha_{nj}=\partial_{V_j}A_n,\quad b_{nj}=\partial_{q_j}A_n,\quad
d_n=D_w^0A_n,\quad \lambda_j=\lambda_n\alpha_{nj}.
\]
\(D^0\) 固定q/child两个槽，但保留当前状态、费用、时长、driver及显式参数的连续链。完整共享目标满足
\[
D_wJ=\sum_{n\ {\rm int}}\lambda_n[d_n+\sum_jb_{nj}D_wq_{nj}]
+\sum_l\lambda_lD_wG_l .
\tag{B5}
\]
其中 \(D_wh_0=D_wE_w(x)\)，后继 \(D_wh_j=T_hD_wh_n+T_w\)；形成状态u→下一物理输入→actor→费用均保留。共享计算图只求一次VJP并累加所有入边，不能因复用而删梯度或重复encoder项。[S4 N1–N3]
若使用实际路径估计，精确系数是 \(\lambda/P\)，不是把 \(\lambda\) 当真实q；该一阶surrogate的系数detach，local-direct与logprob仍live。noisy critic、乘积/倒数、条件可测性及完整PRNG状态的界限照原合同，CE的归一化终端权重不替代一般B5。[S4；S5 §5]
对独立参数记号，\(D_wJ(w,\pi_w)=\partial_wJ+(D_w\pi_w)^\top D_\pi J\)。detached oracle分支求导只在严格最优/同策略类的envelope合同内等于 \(D_wV^*\)，不是任意不可实现 \(\pi^*\) 的实际训练梯度。tie需Danskin方向，菜单/支持/可测分区随参数改变则须另论。[S7]
连续反馈版本仍使用原 reduced coefficients，并含encoder初值、漂移、扩散及driver的全项；\(Z=\Sigma_a^\top\nabla V\) 必须是候选动作自己的量。若策略依赖实际待解Y/Z，则是耦合问题，不能沿用简单显式反馈公式。[S1 R7–R12]

## 8．下一项最小、可反驳的有限资格设计

仅提案，不执行。固定下面8个案例；完整预期由本文手推，随后源码/PLAN、计数及容差另冻结。原75/381与612/2506均不重跑，不用模型、真实标签或新训练。

| 案例 | 固定输入与独立预期 |
|---|---|
| F1 仿射共享限制 | §4树、p=1/2：共享值0，公开历史oracle值1；四物理原子各1/4，所有支成本1且完成。 |
| F2 CE共享限制 | 同树、γ=log2：共享指数矩5/4，oracle1/2；只用有理数核矩，不近似log来决定符号。 |
| F3 非CE共享限制 | 同树、根 \(y=m+3y^2/16\) 的指定区间：共享0、oracle4/3；保留唯一根和单调域核对。 |
| F4 表示冲突 | 相同actor特征要求odds3与1/3，无共同解；相反特征可表示，不能把表示条件遗漏。 |
| F5 投影误差 | F3的两项 \(e=1\)、积分敏感性各2/3；B4给4/3，物理各半的错误替代给1。 |
| F6 共享全链梯度 | \(h=3/16,p=1/4+\theta/16,v_+=1+\theta,v_-=\theta\)，\(f=y/4+z^2/16\)，θ=0：\(y=67/244\)，全导545/488；漏encoder槽为33/488，漏噪声归一化项为68/61。 |
| F7 非精确拆步 | §3的隐式线性步：4/3 对64/49，必须保留非零差4/147，不称相同BSDE精确解。 |
| F8 费用位置 | 同隐式步、flow费c=1/4：正确1，错误末端减费13/12；所有成本仍登记。 |

F6中 \(x=E_\theta=\theta\) 进入 \(v_+=1+x,v_-=x\)，p另显式读同一θ；“漏encoder槽”仅固定x而保留p直接依赖。
F6直接参照可把 \(z^2=p(1-p)(v_+-v_-)^2/h\) 代入显式有理式后用独立双数求导；候选走隐式局部导数和状态链。该新离散profile在所声明邻域的单调性需同时检，不把它称原tanh实现。
最小验收产物包括每个公共节点/共享参数、实际动作律、可完成见证、费用、oracle与受限值、B4系数和全参数导数，以及全部失败对照。预期0模型/0RNG；有限代数耗时、参照和记录费用另计。
对真实网络仍缺：跨所有可能公开历史的可表示/投影依据，general driver与真实生成核同版本绑定，可靠critic/曲率误差及同成本闭环评价。以上有限提案不能宣布一般NDU、四模态系统或全局PDE已闭合。

## 固定来源

精确本地字节/路径和读取范围见 SOURCE_BINDINGS.json；这里只引用已读合同，不把旧数值资格升级为新证明。
[S1] GENERAL_RECURSIVE_NDU_ZH.md；[S2] discrete_recursive_20261220/THEORY_ZH.md；[S3] RECURSIVE_PORTFOLIO_REVIEW_20261220_ZH.md；[S4] recursive_reach_adjoint_20261221/THEORY_ZH.md。
[S5] end_to_end_portfolio_contract_20261221/SPECIFICATION_ZH.md；[S6] H3 source_v1/THEORY_ZH.md；[S7] H3 gradient_contract_v1/THEORY_ZH.md；[S8] H3 global_ce_contract_v1/THEORY_ZH.md；[S9] CE已保存REPORT/RESULT/ACTUAL_EXIT_RECEIPT，公开结果提交c484ddfa2aad3b4bf428aa17573b8f58817b6943。
