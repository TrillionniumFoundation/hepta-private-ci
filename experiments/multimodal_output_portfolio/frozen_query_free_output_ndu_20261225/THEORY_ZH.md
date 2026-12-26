# 冻结 query tree 的递归 NDU 自由输出上界与价格敏感性

## 0. 状态与来源

这是纯数学装配合同，0模型、0terminal oracle、0区间算子、0旧训练重放，未读新数据或517。对象是固定head-only query37/static19；物理前缀、prior/channel、各history belief与parent系数冻结。来源为commit3391ae7a6b68a5fb95dc193a25498b4149265d59的hq_objective及继承observation_terminal、weighted_implicit_feedback；本次从immutable packet cbada8492f288db1aedaee27ffe6d46257e997fd读取其原字，provenance另列SHA。

保留真实h=1核：
\[
F_i(y)=(1+\rho_i)y+\kappa_i y^3,\quad
F_i(y_i)=q_i v_{i,-}+p_i v_{i,+}-A_i\tanh^2z_i,\quad
z_i=\sqrt{p_iq_i}(v_{i,+}-v_{i,-}).
\]
当前费在核外。此处不是Merton二次方差替代。结论首先属于保存参数定义的归一化实数法则；原NumPy/float/libm整图须另有误差合同。本文不填任何新的数值结果。

除显式数学常数和变量price t外，源码中以十进制展示的系数/盒端点在实际调用合同中均取相应保存binary64字的精确有理值；不把显示小数重新解释为另一个十进制实数。

## 1. 固定信息与输出类

context i=1,…,n有固定正权重w_i、和为1。旧例n=2、w_i=1/2。query有可见events−/+，q_i=1−p_i，p_i∈[0,1]；只有可能event才需完整终端law。固定rho_i,kappa_i,A_i≥0，每个context的continuation盒J_i=[a_i,b_i]宽R_i，且
\[
2A_iR_i<1. \tag{1}
\]
原代码rho∈[.05,.125]、kappa∈[.02,.0625]、A∈[.10,.25]、J=[−.35,1]，本稿不放宽。

每个history h的三个联合目标为(label l_a,image I_a)，beta_{ha}>0且和1；输出在目标未揭示时选择pi∈Δ_10与z∈[0,1]^32。reward为
\[
G_h(K,a,z)=\tfrac12{\bf1}_{K=l_a}
+\tfrac12\left(1-\frac{\|z-I_a\|^2+c_{ha}}{64}\right). \tag{2}
\]
必须保留visible像素的target-dependent常数c，除非代码证明为0。原terminal使image及每个target的visible32都复制同一observed，再仅替换missing32，所以本片c=0；MSE分母仍64。

eta=4，T_h=−log E exp(−eta G_h)/eta。真实头有共享线性参数、finite logits和原盒约束。更大的自由输出product类允许每个记录history独立选pi/z，包含全部真实头输出。它给上界，不能把逐history oracle见证拼成一个378字头；如不同记录在部署可见等价类上无法区分，product类还放松了必须同输出这一约束。

约定：p=0或1时，所有后续写成两child的公式只取可能child，另一child以原None合同省略；z按0定义，moments/means求和也省略该项，绝不把0乘未定义值或凭空补terminal见证。

## 2. 已有18次叶oracle的输入

同一h的指数矩为
\[
M_h(\pi,z)=e^{-\eta/2}\sum_a\beta_{ha}
e^{\eta(\|z-I_a\|^2+c_{ha})/128}
[1-(1-e^{-\eta/2})\pi_{l_a}]. \tag{3}
\]
固定z时对pi线性，最小矩可取simplex顶点。三个正概率label互异时，非label token被任一正beta的label token严格支配。故6history×3label对应18个像素子问题；这不说明finite softmax能精确表示纯token。

固定token的F=log M/eta满足
\[
\nabla F=(z-\mathbb E_\lambda I)/64,\quad
\nabla^2F=I_{32}/64+\eta\,\operatorname{Cov}_\lambda(I)/4096\succeq I_{32}/64. \tag{4}
\]
已有收缩/强凸残差分析给每个token最优CE区间[L_hj,U_hj]；本稿不重算。自由terminal最优
\[
T_h^*=\max_{\pi,z}T_h\in[\max_jL_{hj},\max_jU_{hj}]=[L_h,U_h]. \tag{5}
\]
若输入正moment区间[m^-_hj,m^+_hj]，先取[min_j m^-_hj,min_j m^+_hj]，再反向log。必须覆盖所有非被证支配token、同law身份、严格正矩。由(2)且c=0，整个类T_h∈[1/4,1]；可用该已证界收紧区间，原oracle原件不改。

## 3. 原核比较与压缩

写delta=v_+−v_-、s=√pq、phi(z)=tanh(z)sech²(z)/z，phi(0)=1。实数z上0≤phi≤1；D=1+rho+3kappa y²>0。隐式微分：
\[
H_{v_-}=\frac{q[1+2Ap\delta\phi(z)]}{D},\quad
H_{v_+}=\frac{p[1-2Aq\delta\phi(z)]}{D}. \tag{6}
\]
由|delta|≤R及(1)，所有可能child偏导严格正；absent child权重为0且不应伪造值。并有
\[
H_{v_-}+H_{v_+}=1/D\le1/(1+\rho). \tag{7}
\]
沿盒内线段积分得到
\[
|H(v)-H(\tilde v)|\le\|v-\tilde v\|_\infty/(1+\rho). \tag{8}
\]
这是完整H的性质，不把tanh²单独误认作逐child单调。p=0/1时H仍为F^{-1}(唯一child)，不是identity；原None合同保留。

## 4. 自由输出NDU装配定理

price t≥0，要求所用所有child T−18t仍在原盒。令
\[
y_i^*(t)=H_i(T_{i,-}^*-18t,T_{i,+}^*-18t),\quad
Q_i^*(t)=y_i^*(t)-19t, \tag{9}
\]
\[
Q_{\rm NDU}^*(t)=\mathcal C_\eta^w(Q_i^*(t)),\quad
\mathcal C_\eta^w(v)=-\eta^{-1}\log\sum_iw_ie^{-\eta v_i}. \tag{10}
\]
这是固定query自由product类的真正递归NDU最大值，不只是外部CE上界。

证明：任一输出T_h≤T_h^*；H逐child单调，context CE亦逐分量单调，故其根NDU≤(10)。token simplex/image cube紧、T连续，各h最大值存在；product类允许各h同时取最大，所以(10)可在该放松类达到。共享头未必实现这些选择，只得到其NDU≤(10)。整个论证没有优化p、系数、物理轨迹、收费或hidden目标，不增加免费gate。

若只有[L_h,U_h]，用同一核分别代入两个lower和两个upper：
\[
\mathcal C_\eta^w(H_i(L_{i,-}-18t,L_{i,+}-18t)-19t)
\le Q_{\rm NDU}^*
\le
\mathcal C_\eta^w(H_i(U_{i,-}-18t,U_{i,+}-18t)-19t). \tag{11}
\]
所有端点必须先与已证terminal范围相交且检查盒；不能将越域输入硬送入旧核。

## 5. 与外部CE门的关系

同一eta=4、同一完整leaf目标law与terminal分数下，固定query的外部净CE为
\[
Q_{\rm ext}(\{T_h\},t)
=-\eta^{-1}\log\sum_iw_i\{q_ie^{-\eta T_{i,-}}+p_ie^{-\eta T_{i,+}}\}-37t. \tag{12}
\]
它也逐T_h单调。因此同一个product最大向量{T_h^*}同时最大化(10)的NDU和(12)的外部CE。于是给定实数门B：

- 若Q_ext^*(t)<B，整个自由product类不可行，故原共享头类也不可行；
- 若Q_ext^*(t)≥B，自由product类的NDU最大值(10)本身可行，故此放松类的受约束NDU最大值仍等于(10)。

此结论利用同一个terminal CE统计量、单调核、完全固定的物理tree及逐leaf独立输出。若外部门使用另一eta、额外模态门或head输出影响后继状态/law，就不能直接套用。product可行不推出共享头可行。

若比较原static19 baseline，须给同一实数语义下baseline NDU区间[B_N^-,B_N^+]和外部门B_E各自身份。Q_NDU上界<B_N^-才排除该类的NDU改善；Q_ext上界<B_E排除外部CE可行。一个上界高于baseline并不证明原头存在改进。原F64训练阈值可作为精确binary64常量保留，但不能据此省掉整图IEEE桥。

## 6. 严格有向求值合同

对任意z区间[l,u]，定义a=min|z|（跨0时a=0），b=max(|l|,|u|)。则
\[
\tanh^2([l,u])\subseteq[\tanh^2a,\tanh^2b]. \tag{13}
\]
不能仅取端点平方的最小值而漏掉跨0。可用非负a,b上的
tanh x=(exp(2x)−1)/(exp(2x)+1)与严格正分母的有向算术；exp/log/sqrt须有固定余项、位长、工作门，失败返回invalid，不是普通libm值贴上严格标签。

对(11)的每个corner，先有向算s、z、tanh²及rhs区间[r^-,r^+]。F严格增；以
[min(0,r^-/(1+rho)), max(0,r^+/(1+rho))]
为合法共同初始bracket，再用精确有理多项式符号二分下/上根。保留F(lower)≤r^-和F(upper)≥r^+，不要依赖F64残差代替该不等式。最后外扣19t并对正加权矩做outward exp/log。

因(8)和context CE的单调平移性，若所有leaf最优区间宽≤epsilon，忽略额外求值舍入时root装配区间宽≤max_i epsilon/(1+rho_i)。可直接用实际各角点区间获得更紧界；这个粗界只作核对。风险平方项不能随意从上界中删除，除非明确宣布更松弛的界。

## 7. 价格敏感性与最多一个交点

取一个连通合法price区间，物理law、系数、output类和terminal reward不随t变化；各leaf两支共同扣18t，parent核外共同扣19t。T_h^*独立于t，故
\[
z_i^*=\sqrt{p_iq_i}(T_{i,+}^*-T_{i,-}^*)
\]
不随t变化，且
\[
F_i(y_i^*(t))=m_i^*-18t-A_i\tanh^2z_i^*,\qquad
\frac{dy_i^*}{dt}=-\frac{18}{D_i(t)},\
D_i(t)=1+\rho_i+3\kappa_i y_i^*(t)^2. \tag{14}
\]
context净query导数为−19−18/D_i，不是−37，一般也不是常数。设omega_i(t)是(10)的正context tilted权重，则
\[
\frac{dQ_{\rm NDU}^*}{dt}=-19-18\sum_i\omega_i(t)/D_i(t). \tag{15}
\]
static自由类没有该implicit节点：
S_NDU^*(t)=C_eta^w(T_{i,s}^*)−19t，导数−19。因此
\[
\frac d{dt}(Q_{\rm NDU}^*-S_{\rm NDU}^*)
=-18\sum_i\omega_i(t)/D_i(t)<0. \tag{16}
\]
即同一合法连通区间内至多一个break-even；没有两端异号证据就不保证存在。零价格时也可能query已因rho/cubic/tanh风险而较差。端点用相应单边导数。

这里比较的是两种固定自由类在共同price下的最优NDU，或query自由类对一个固定static输出策略的净NDU；若对固定数值B而不让其随t扣费，则差的导数是(15)，不能声称(16)。shared-head最优可能随t换参数，不能无证明套用同一terminal最大向量。分支费不同、隐藏随机费、p/系数/物理law随price变化时，z可能随t变化，上述式子不适用。

原external CE query/static差随同样price的导数是−18，因为(12)总扣37t，static扣19t；这与(16)不同。所以此前external CE break-even不是本稿NDU break-even。

## 8. 归一化实数法则与原IEEE图的边界

输入应明确选择以下一种可重复的概率语义：原保存的精确Fraction；一个保存p字并令q=1−p；或两保存正字除以其精确和。不能混用三种定义。每个beta也须记录原质量S_beta、精确归一化因子、归一化后完整联合label/image支持。若声称与同一parent先验的Bayes更新完全相容，须另核Σ_e p_e beta_{e,a}=beta_parent,a；否则只声明由p_e beta_e定义的缓存条件law，不冒称恢复未知真实posterior。

同pi/z下，未归一beta的实数log-sum评分与归一评分满足
\[
T_{\rm raw}^{\mathbb R}=T_{\rm normalized}^{\mathbb R}
-\eta^{-1}\log S_\beta. \tag{17}
\]
这是可显式传递的修正，不是整个F64图误差。p/q各自舍入、softmax/sigmoid、矩阵乘加、exp/log/tanh/sqrt及cubic求根都还需各自界。不能用保存几次residual或有限差分替代统一机器误差合同。

一个足够的条件桥是：在整个待排除参数类及共同continuation盒内，已证每叶terminal机器/实数差≤e_T，每支扣18t差≤e_18，每parent核（含p/系数语义差与数值反解）差≤e_H，每当前扣19t差≤e_19，pooled CE实现误差≤e_pool。则
\[
\widehat Q_{\rm NDU}(\theta)\le
Q_{\rm NDU}^{*,\mathbb R}
+\max_i\left[e_{H,i}+e_{19,i}
+\frac{\max_e(e_{T,ie}+e_{18,ie})}{1+\rho_i}\right]+e_{\rm pool}. \tag{18}
\]
证明逐叶三角不等式、(8)、context CE非扩张。相应baseline误差若比较实数baseline也须加入；若门是已保存F64常数，则其literal值可直接使用。没有这些统一依据，(11)只排除所声明实数自由类，不排除原整图机器结果。

真实根残差的条件形式也须分清：若已证精确实数
|F(y_hat)−rhs_real|≤r，则 |y_hat−y_real|≤r/(1+rho)。机器计算的residual本身不自动是这个r。系数若没有被保存为精确word/Fraction，不可由四舍五入的Step导数反推唯一原word；需要明确已保存输入或另一个被审的系数map区间合同。

## 9. 下一次调用的最小合同（仍未授权执行）

输入必须绑定：原source commit/manifest；同一两context与权重；全部六history的身份/visible等价关系；18个token-image最优区间及其原算法、误差和工作收据；原完整beta/support和归一化记录；p/q语义；rho/kappa/A的确切输入；原box与费用位置；baseline/m门身份。不得只抄rounded摘要值。

固定顺序可为：

1. 只读核所有原件身份、18区间完整性、正矩/有效端点及原label覆盖，不重跑terminal迭代。
2. 每history按(5)组合token区间，记录输出放松而非共享头见证。
3. 对query两个context分别做lower/upper角点的原H严格区间求值；保留跨0风险区间、全部根bracket与失败前缀。
4. 按(11)装配NDU，按(12)装配外部门；static原baseline、static自由类各列，不混为同一控制类。
5. 只在严格有向gap支持时声明该实数类的排除/余量；否则not_excluded或invalid。若无(18)依据，不写IEEE排除。
6. 价格分析单列固定合法区间；如未来求交点，先冻结有限二分次数/工作上限并保存每个不确定符号，不通过调整价格域或精度追求想要的结果。

已有18次oracle费用仍列历史成本。本装配即使不跑模型，也有新的sqrt/exp/log/tanh区间、多项式比较、root二分和汇总成本，必须另计。旧head、旧优化、benchmark、517、原预算和阈值都不修改。本文没有设定或执行新的数值资格矩阵；完整实现/协议/执行器须另经发布。

## 10. 可回答与不能回答

这层界回答：冻结物理law与真实非熵偏好核下，连自由终端输出都不可能提供的NDU/CE改善，以及该放松类是否存在价格交点。它保留rho、cubic、tanh²、中间风险和费用时点，比仅终端external CE界更贴近当前收益blocker。

它不能证明共享有限盒头达到该界、Gram局部QP达到全局最优、目标条件law学对、或存在总体真实多模态收益。若自由NDU上界仍高于baseline，下一问题是表示/优化/实际费用，而不是已经得到可部署最优portfolio。若自由NDU上界已经低于baseline，调相同冻结生成器的decoder/actor不能突破这个声明实数类上界；要将其升级为机器或总体结论，仍须对应误差与概率合同。
