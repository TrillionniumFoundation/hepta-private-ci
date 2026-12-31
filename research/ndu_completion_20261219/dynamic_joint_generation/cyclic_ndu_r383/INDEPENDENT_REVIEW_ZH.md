# 循环/reset 原NDU提案：独立数学审查

状态：SOURCE_ONLY / READ_ONLY。完整读取142行原件并纸面复核；0循环模型、0数据、0训练、0风险/H/sqrt评价、0算术菜单、0provider、0普通ref修改。
原件：36355964fd68da1b1c0fcaa71b6c3814b04c2838，
8808 B / 58ecc91447e302637becad0b42c41fc3dd0a35cc8e2027f61d416aae69a77ce5。原件不改。

## C0. 结论

在完整payoff单调盒、共同逆域、m>1、逐动作/所讨论策略不变域、充分状态及可拼接递归策略合同下，未发现(C)、(V)、(R)、(B)、(E)的确定代数错误。
原稿正确区分T(K)不变与T_pi(K)不变，没有把有限状态最优偷换为全NN参数最优。

四项范围应保持明确：
1. 全历史策略每次选择已定义完整动作；不同clock/H的额外随机selector不是自动合法动作。
2. 任意历史/尾端结论使用全部合法动作及continuation的不变盒；只核T和一个部署T_pi不能扩大全集。
3. (B)给定误差上界的最坏情况保证尺度，不是每条实际序列必有严格正宽度下限。
4. reset也须满足本逻辑转移的收缩前件；物理零时间边界reset不能为得到m>1而额外折现。价值收敛不是物理非爆炸证明。

## C1. 不变域端点核验

任意合法child值逐事件位于
L0(s')-c(omega)<=Y(omega)<=U0(s')-c(omega)。
先用完整标量范围建立beta D<=1，再由F单调夹住RHS。
两端RHS在同一H逆域像内，才可推内部都在域内并使用H逆单调性；没有在未定义H域外循环论证。

逐动作Q_a(L0)、Q_a(U0)进入状态盒，STOP也在盒内，足以给所有Markov动作/策略的不变性，也夹住历史依赖的child值。
仅T=max Q_a映K不推出每个动作映K，原稿已排除这一错误。
若只审某几个T_pi，结论只覆盖这些策略；§5全部历史策略需采用逐动作端点不变性，或显式假设全部合法continuation留盒。

## C2. 压缩与原H常数

同P、同事件成本的F为盒内sup-norm 1-Lipschitz，H逆为1/m-Lipschitz；
有限max加不依赖w的STOP仍至多1/m-Lipschitz。
动作、概率、clock或成本若随候选w变化则不适用，原稿已冻结它们。

闭盒完备、T自映，迭代相邻差构成几何可求和序列，极限固定；两固定点距离<=kappa乘自身，故唯一。V式正确。
唯一的是值，不是策略；并列最优可有多个策略，迭代动作也可在并列中变化。

SOURCE、PROFILE的m-1分别可写成
17293822569102725/1152921504606846976，
17293822569102705/1152921504606846976，
均严格正而不相等。这来自原文两A与共同B的有理恒等式，仅纸面核对，不是新H求值。

线性H和c>4(A-1)的例子正确：形式固定点-c/(A-1)出[-4,0]，端点RHS不再属于声明逆域。形式收缩不能补偿域拒绝。

## C3. 全历史策略的Cauchy步骤

固定同一个允许的无限历史策略pi；n与n+k截断必须在前n步使用同一策略前缀，而不是每个horizon另选一个无关策略。
令J_n^pi(h;w)是n步值，尾端w属于K。全部合法continuation在盒内且所有动作/条件backup统一为kappa收缩。
把第n层之后k步看成一个随历史变化的尾端，其与w逐历史相差至多盒直径，因此
|J_(n+k)^pi(h;w)-J_n^pi(h;w)|<=kappa^n ||U0-L0||。
该式对k一致，给Cauchy及尾端独立性，补足原稿“统一消去尾端影响”的具体步骤。

用V*作截断尾端，由每层T_pi<=T和保序得J_n^pi<=V*。有限max选pi*，T_pi*V*=V*，其固定点即V*。
这不覆盖缺失状态、不可拼接的共享参数动作表或未定义的随机selector；控制器额外私人记忆也须属于声明历史信息。

## C4. 两残差和近似greedy

同一w与目标下
||V*-w||<=r_star/(1-kappa)，
||V_pi-w||<=r_pi/(1-kappa)，
故regret<=(r_star+r_pi)/(1-kappa)。非负损失使用pi确属允许策略类。

完整严格动作带经max给[l_T,u_T]，max(|l_T-w|,|u_T-w|)包围残差；不是取较近端点或中点。
STOP独立纳入，STOP-only不调用空law/H。

同一w的真动作gap T w-T_pi w<=delta，故r_pi<=r_star+||delta||，
(2R_star+||delta||)/(1-kappa)正确。已有直接R_pi时可更紧。
这里残差和delta都是H之后的值单位；若只有F/RHS误差，应先按对应H斜率换算。
## C5. 严格上下迭代

L<=T L、T U<=U且L<=V*<=U。
L+=max(L,T_minus L)>=L，所以
T L+>=T L>=L且T L+>=T_minus L，故L+<=T L+。
又T_minus L<=T L<=V*，故L+<=V*。

U+=min(U,T_plus U)<=U，所以
T U+<=T U<=U且T U+<=T_plus U，故T U+<=U+。
又T_plus U>=T U>=V*，故U+>=V*。
新带因此仍在原闭盒内，不必要求数值T_minus和T_plus各自单独映盒。

U+-L+<=T_plus U-T_minus L
<=T U-T L+epsilon_plus+epsilon_minus，
取sup用压缩即得(B)及几何和。
每轮误差不同还可写
width_n<=kappa^n width_0+
 sum_(j=0)^(n-1) kappa^(n-1-j)(epsilon_minus,j+epsilon_plus,j)。

epsilon只有上界性质，故(B)不证明实际width一定停在正数。
准确含义是：仅凭固定上界，不能保证任意小宽度；最坏情况保证有上述尺度。实际带可能更窄，须按真实保存输出判断。

## C6. 近似greedy与闭盒

L是subsolution，T L-T_pi L<=delta，故L<=T_pi L+||delta||。
取d=max_s(L(s)-V_pi(s))_+，w=max(L,V_pi)仍属于同一闭盒。
保序及压缩给L<=T_pi w+||delta||<=V_pi+kappa d+||delta||。
于是d<=||delta||/(1-kappa)，
regret<=||U-L||+||delta||/(1-kappa)。
原稿这一步正确，避免将可能出盒的平移向量送入算子。

数值greedy应在全部声明状态上形成同一个固定可行策略，再评T_pi；仅保存访问路径不足以给全状态残差。

## C7. Encoder接合

最优与部署W1敏感度分别保留。d_j是费用、law、rate、H误差的RHS单位之和。
e_j<=max(epsilon_stop,(e_j+d_j)/m)：
若e_j>epsilon_stop，强制(m-1)e_j<=d_j；否则直接STOP误差控制。
所以max(epsilon_stop,d_j/(m-1))正确，不能把STOP也除以m-1。

真实regret<=e_star+e_pi+eta_opt，其中eta来自同一模型目标与部署策略。
只有两payoff都有共同有效误差界时才合并2e+eta。TV路线无需为任意有界payoff新增Lipschitz。
不同初始分布、未知费用、未验证的W1敏感度仍另计。

本节显式假设两固定点及真实/抽象比较域成立；有限S压缩不自动证明真实连续隐藏历史的encoder充分性。

## C8. Reset边界与建议文字

零成本、无H的瞬时self-reset可有T w=w；即使[-4,0]保序不变，也有无穷多个固定点。
它违反m>1，不是本条件定理的反例，却说明reset一词不能自动套用当前结果。
若真实reset不折现，可另给多步压缩或适当终止合同；不能给它未声明的额外H制造收缩。
单位物理时间内是否无限reset，也不由逻辑价值收敛证明。

建议§5加：
“策略每次选择一个已声明完整动作；额外随机selector只有在其law、clock、H和费用已纳入合法动作合同后才计入。全部历史最优性要求全部单动作和历史continuation的不变域，而不只是T及一个部署T_pi。”

建议§7改精度语句为：
“固定单侧误差上界给出的最坏情况宽度保证存在所列尺度；仅凭它们不能保证任意精度。这不是断言每条实际序列必有同样的正宽度下限。”

建议§9加：
“本离散压缩不证明物理reset非爆炸；不经H的瞬时reset须另给适当终止或多步压缩合同。”

不建议更改现有公式、原风险偏好、H参数或等输入的64 DAG源。
本独审只记录数学与量词范围，不制造任何循环控制已实现的执行记录。
