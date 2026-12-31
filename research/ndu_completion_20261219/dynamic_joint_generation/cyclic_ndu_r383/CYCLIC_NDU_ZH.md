# 原递归 NDU 的循环控制：不变域、压缩映射与可执行误差界

状态：条件推导及独立复核已完成；没有执行循环模型、生成数据、训练或修改原实验。这里使用项目原 delta=1 的 F 与原 H，不使用连续极限稿另行定义的 delta 族。

## 1. 从有限 DAG 到含 reset 的控制

现有完整 64 条件方案是有限 DAG。reset、再次生成、重新分配预算或循环调用可能产生有环状态图；有限树反向归纳不能直接证明其无限期价值存在。

以下固定有限状态 S 和每个状态的有限合法 continue 集 A(s)，可另有直接 STOP 值 G(s)。动作含完整联合事件 law、clock 和 H 选择，动作集不随候选价值 w 改变。状态有限不表示未声明的神经参数优化已变成有限问题。

一次事件 omega 给下一状态 s' 和同事件费用 c_sa。固定 P_sa、rate r_sa：
F_P(Y)=E_P Y-beta(sqrt(1+Var_P(Y))-1)，beta>=0；
Q_a(w)(s)=H_sa^{-1}(r_sa+F_Psa(w(s')-c_sa))；
T w(s)=max(G(s),max_a Q_a(w)(s))。
没有 STOP 时只取 continue 最大值；没有 continue 时只取 STOP，至少一项存在。STOP 不通过 H，不给不同 clock 的控制发明一个混合 H。

## 2. 必须先核不变域

令 K=product_s [L0(s),U0(s)] 为非空闭盒，取 sup norm。对全部 s、a、w 属于 K 要求：

1. 所比较 Y_w 及连接线段位于共同 payoff 盒，宽度 D_sa 满足 beta D_sa<=1。
2. RHS 属于固定声明 H 逆域的像；连接任意两个相关根的全部区间上 H_sa'>=m>1。
3. 可用 STOP 属于相应状态盒，T(K)包含于K。
4. 所讨论固定策略算子 T_pi 也映 K 到 K。对所有动作策略成立的一种充分条件，是每个 Q_a(K) 分别进入相应状态盒。

第4项不能只由 T(K)包含于K推出：差动作可能离开盒，即使 max 后最优算子留在盒内。讨论所有策略或部署误差时，须覆盖它们的真实 continuation。

保序可把完整盒核验缩成端点：先建立整个 payoff 盒的单调性，再查 w=L0、U0 的每个动作 RHS、根域和输出界。两端在同一个固定逆域内，才能推出中间所有 w 的域和包围。不得先在未定义域上调用单调性，或以有限访问样本替代全部声明状态。

## 3. 原 H 给出的严格压缩

同 law、同事件费用下，F 在共同盒内保序且为1-Lipschitz：
|F_P(w(s')-c)-F_P(v(s')-c)|<=||w-v||_infinity。
H逆为1/m-Lipschitz，有限 max 与直接 STOP 不放大误差，故
||T w-T v||<=kappa ||w-v||，kappa=1/m<1。             (C)
同一个结论适用于每个所声明的 T_pi。

K 完备且 T 映 K 到自身，唯一固定点 V* 存在：相邻迭代差至多 kappa^n ||T w0-w0||，因此 T^n w0 为 Cauchy，极限留在闭 K，连续性给固定点。两固定点之差至多自身的 kappa 倍，故唯一。并有
||T^n w0-V*||<=kappa^n ||w0-V*||
              <=kappa^n ||U0-L0||。                 (V)

这是原离散递归系统的收敛，不是把连续 HJB 局部一致性提升成完整 PDE 收敛证明。

## 4. 当前斜率与费用不变域的区别

已区分的 SOURCE、PROFILE 实数提升均使用
H(u)=A u+B logcosh(u)，u属于[-4,0]，B>=0，
故 H'=A+B tanh(u)>=A-B。
SOURCE 的 A=2296835809958953/2251799813685248；
PROFILE 的 A=293994983674745979/288230376151711744；
共同 B=5764607523034235/1152921504606846976。
两者分别 A-B>1，但不能据此把两个目标认作相同。

斜率条件不能代替 RHS 和费用不变域。单状态强制循环、无 STOP、确定费用 c>0、H(u)=A u、A>1 时，形式 T w=(w-c)/A，固定点为-c/(A-1)。若逆域仅[-4,0]且 c>4(A-1)，固定点在域外，T(-4)<-4。因此不能用形式压缩接受原严格逆已拒绝的输入。

一次 mandatory setup 不应在每个循环重复收费。reset 的真实时间、费用和预算必须进入事件或状态，不能为了收敛删掉。

## 5. 对允许的历史策略的最优性

假设 S 是充分状态，事件、clock、费用和策略类具有同一时间一致递归语义，策略允许逐历史拼接，全部合法 continuation 留在第2节盒中。每次选择一个已声明的完整动作；额外随机 selector 只有在其 law、clock、H 和费用已纳入动作合同后才计入。全部历史策略的结论要求全部单动作和历史 continuation 的不变域，不能只核 T 与一个部署 T_pi。

有限 horizon 下，保序给逐节点最优性；尾端任意 w 属于K，最优 n 步值为 T^n w，按(V)收敛且不依赖尾端。
每个状态选择达到有限最大值的 pi*(s)，则
T_pi* V*=T V*=V*。
T_pi* 的唯一固定点因此为 V*，给出最优固定状态策略。任意合法历史或时间变化策略以 V* 作有限尾端时，由保序不超过 V*；统一 kappa^n 消去尾端影响，故其声明无限期递归值也不超过 V*。

固定同一个无限历史策略 pi，令 J_n^pi(h;w) 为尾端 w 属于 K 的 n 步值。比较 n 与 n+k 时前 n 步必须使用同一策略前缀。第 n 层之后的 k 步仍给出盒内的历史依赖 continuation，因此
|J_(n+k)^pi(h;w)-J_n^pi(h;w)|<=kappa^n ||U0-L0||。
右端对 k 一致，给出 Cauchy 及尾端独立性；不能每个 horizon 换一个无关策略并据此宣称其轨迹收敛。

这是可拼接控制类的最优性，不等于共享神经参数可表示策略类的全局参数最优。encoder 合并历史后转移不同，仍须 encoder 误差定理连接真实与抽象系统。

## 6. 可执行的严格残差与部署界

对实际存储 w 属于K，令
r_star(w)=||T w-w||，r_pi(w)=||T_pi w-w||。
由(C)：
||V*-w||<=r_star/(1-kappa)，
||V_pi-w||<=r_pi/(1-kappa)，
所以全部状态的指定策略损失满足
0<=V*(s)-V_pi(s)<=(r_star+r_pi)/(1-kappa)。            (R)

两残差必须针对同一个完整联合事件、费用、H 和全状态集。它们不要求训练已最优，也不能由训练 loss 代替。

若每动作严格带 l_sa(w)<=Q_a(w)(s)<=u_sa(w) 已成立，将可用 STOP 的准确值也纳入，令
l_T(s)=max_a l_sa(w)，u_T(s)=max_a u_sa(w)。
它们包围 T w(s)，故
R_star=max_s max(|l_T(s)-w(s)|,|u_T(s)-w(s)|)
上包围 r_star。对实际 pi 同样形成 R_pi，接入(R)。不能用 midpoint residual 代替这个上界。

若 pi 达到最大下界，则
delta(s)=max_a u_sa(w)-l_s,pi(s)(w)>=0
上包围真动作 gap。由 r_pi<=r_star+||delta||，也可用
(2R_star+||delta||)/(1-kappa)。
已有直接 R_pi 时保留更紧的两残差界；近似 argmax 本身不证明无限期最优。

## 7. 单调上下迭代与数值误差地板

另设已核 sub/supersolution L0<=T L0，T U0<=U0。
精确 L_n=T^n L0、U_n=T^n U0 满足
L_n<=L_(n+1)<=V*<=U_(n+1)<=U_n，
||U_n-L_n||<=kappa^n ||U0-L0||。

实际严格下/上 backup 分别 T_minus、T_plus，可更新
L_(n+1)=max(L_n,T_minus L_n)，
U_(n+1)=min(U_n,T_plus U_n)，
其中逐状态 min/max。真值在每次带内时，包围和 sub/super 不变量保留。出现 L>U 应拒绝，不能剪裁掩盖矛盾。

若两个单侧误差统一不超过 epsilon_minus、epsilon_plus，则
width_(n+1)<=kappa width_n+epsilon_minus+epsilon_plus，
width_n<=kappa^n width_0+
 (epsilon_minus+epsilon_plus)(1-kappa^n)/(1-kappa)。  (B)
固定单侧误差上界给出的最坏情况宽度保证具有所列尺度；仅凭这些固定上界，不能保证任意精度。这不是断言每条实际序列都必有正宽度下限。逐轮误差变化时可将(B)中的几何和换为 sum_j kappa^(n-1-j)(epsilon_minus,j+epsilon_plus,j)。严格风险/H带应按预定预算细化，耗尽时保留当前宽度。

精确 greedy 于 T L_n 时，T_pi L_n=T L_n>=L_n，故 V_pi>=L_n，损失至多 ||U_n-L_n||。
按数值下界选择、真动作 gap 至多 delta 时，不能直接继承无 delta 的界；正确为
V_pi>=L_n-||delta||/(1-kappa)，
regret<=||U_n-L_n||+||delta||/(1-kappa)。
证明令 d=max_s(L_n(s)-V_pi(s))_+。同盒 max(L_n,V_pi) 与保序给
L_n<=T_pi L_n+||delta||
    <=T_pi max(L_n,V_pi)+||delta||
    <=V_pi+kappa d+||delta||，
故 d<=||delta||/(1-kappa)。不需要把移出 K 的平移向量送入算子。

## 8. encoder、law、费用误差的无限期接合

在已审 encoder 定理的同事件比较前件下，对 j 属于{*,pi}令
d_j=epsilon_c+epsilon_law^j+epsilon_r+epsilon_H。
最优和部署的 W1 payoff 敏感度分别成立；共同 TV 界无需额外平滑性。
两系统固定点存在、比较域和策略量词成立且误差 sup 有限时，
e_j<=max(epsilon_stop,(e_j+d_j)/m)，
因此
e_j<=max(epsilon_stop,d_j/(m-1))。                   (E)
若 e_j>epsilon_stop，不等式强制 (m-1)e_j<=d_j；否则直接由 STOP 界控制。

模型内指定策略 gap<=eta_opt 时，真实部署损失
<=e_star+e_pi+eta_opt。
严格残差或区间带可给模型内 eta_opt 的可审计上界。不同初始分布、未知真实费用、失效的敏感度前件不能被隐含归零。

## 9. 实现接口与准确范围

先固定状态、全部合法控制、真实联合 law、同事件费用、H profile和不变盒，完成全状态端点核验，再运行有限预算区间迭代。输出完整动作带、实际策略、两残差、迭代成本与全部拒绝。

HIA 可承载状态表、固定维度 backup、区间内核及独立核验。现有有限标量 native 资格不等于循环控制已经实现，本稿不新增 native 通过数。

本离散价值压缩不证明单位物理时间内 reset 非爆炸。不经 H 的瞬时 self-reset 可以给 T w=w，虽保序不变却没有 m>1 和唯一固定点；它须另给适当终止或多步压缩合同，不能添加未声明折现来制造收敛。

现有 64 DAG 无需人为加环。同事件固定 law 的线性 portfolio、实际 mask-law 控制保持各自语义，只有真实动作合同成立时才调用相应阶段优化。真实多模态 encoder/decoder、环境 joint 误差、全参数训练和无限期 reset 合同仍须分别取得实际证据。
