# 从读出可观测性到NDU最优控制充分状态

版本v1。本文绑定425/427的固定生成owner、可见信息、二点native C0、节点CE、费用与停止/继续结构。只做源码对照、数学推导和参考源设计；没有执行模型、C0/native、FD、VJP、hard decoder、target读取或新的资格。本文不改已冻结包或Git引用。

## 1. 问题不是“16能否还原392”

状态可观测性问：能否由读出历史重建物理初值。控制充分性问：丢掉的信息是否会改变合法动作、未来效用/风险、费用或最优决策。后者可能只需要远少于392维，也可能在一个关键方向丢失时就不成立。`rank≤16`本身不证明任何质量或控制价值损失；满秩也不证明最优控制充分性、目标校准或硬质量改善。

为避免把状态、原始输入与统计风险混成一个量，设完整可见历史为h，过滤为F_t。它包含已付费取得的输入/计算状态、时间、实际动作/创新历史及已知预算；不包含未揭示目标Y或未计算的其他分支。读出商状态为 `z=chi_t(h)`，必须F_t可测。chi可以是旧moment、learned8、24维、已实际取得的trajectory特征，但通常还需携带clock、remaining-work、固定owner/profile、encoded驱动、可见packet/缺失结构及必要的条件风险预算。

追加这些字段不自动给出紧凑表示。尤其以完整公共context ID令所有类成为singleton，会在有限表上形式成立，但不证明样本外压缩或泛化。

## 2. 当前源的标量算子和费用位置

令 `I=[-7/20,1]`、宽 `R=27/20`。此I包住当前保存续值；它是节点费用后、根固定入口费用前的共同域。对一个当前状态/继续动作，保存的正raw质量w−、w+先归一为q、p，保存increment为x−<x+，d=x+−x−>0。精确population二点法则给

\[
\nu=qv_-+pv_+,\qquad Z=(v_+-v_-)/d.
\]

定义

\[
F_{\rho,\kappa}(y)=(1+\rho)y+\kappa y^3,\qquad
H_{h,a}(v_-,v_+)=F^{-1}_{\rho,\kappa}
       (\nu-A\tanh^2Z)-c_{h,a}.
\]

当前费c在反解之后扣；Emit动作值是 `g_h−c_E`；节点对动作值做

\[
C_\ell(Q)=-\eta^{-1}\log\sum_a\exp(\ell_a-\eta Q_a),\quad\eta=4,
\]

而不是pi加权算术均值。根先减base-init/setup/copy/声明extra-initial费用，再做context CE。static与dynamic的base-init分别为6/7单位，Emit9、每次Refine18；旧完整path单位为15或16+18d。该Walsh研究profile仍不承认已校准部署tariff。[A1,A2,A3,A5]

系数映射代码固定，但rho/kappa/A依赖当时边界状态。当前范围可保守取 `rho≥1/20, 0≤kappa≤1/16, 0≤A≤1/4`。这不把优化状态使惩罚改变称为固定偏好参数下的质量改善。

费用必须按真实保存词或独立有理费用合同入式。例如源中 `float(1/2000)*18` 的词不能直接等同实数9/1000。本文所有费用缺陷均用实际c和cbar之差；不变集名义余量需带已知舍入项。C0非现金平移，不能把内部费用随意挪到根。[A3,A4,A5]

### 2.1 两个不同的“概率”语义

二点native均值/C/B使用归一后的raw质量；不能把小的F64归一误差隐去。节点保存log-policy作为实数词时，`exp(ell)`之和M也未必精确1。仍有

\[
C_\ell(Q)=CE_{\pi}(Q)-\log M/\eta,\quad
\pi_a=\exp(\ell_a)/M.
\]

因此保留源的log-CE功能时，归一因子也是算子的一部分；不能悄悄改成归一CE。真正物理路径概率/外部风险约束则必须使用声明的归一law。以下分别给出归一控制问题及保留log功能的修正项。相同公共根log常数造成的公共平移在同批增益中抵消，但节点不同质量偏差不能这样删去。[A2]

## 3. 精确商状态的充分条件

固定生成owner、psi映射、初始context先验与有限horizon。先选一个明确的控制类：例如每个商状态允许的有限动作/概率菜单，或闭的floor-simplex。不能以局部自由菜单冒称原共享神经actor参数类。时刻t相同类中的两历史h,h'须满足以下条件。

**S0 信息与实现。** chi只依赖实际可见/已计算信息，且其代价被支付。可见信息过滤、时间、剩余物理预算、强制Emit状态、允许随机化及root选择时序一致。若用trajectory，只有已执行路径的时点可免费作为“已取得”；完整离线21分支不能冒作一条部署路径的观察。

**S1 合法控制。** 两历史有相同动作/子策略可拼接规则与相同允许策略概率集合；相同停止/继续reserve和参数/数值准入。不同floor、root-static bypass、付费router或Direct模块是新动作合同，不得混入旧集合。欲用Bellman最优性，控制与子策略须具有规定的矩形性、可测选择和最大值可达性。

**S2 终端和费用。** 所有合法终端动作的NDU终端标量g、外部条件指数矩m以及对应费用在类内相同。这里

\[
m(h,e)=E[\exp(-\eta G(Y,payload(h,e)))\mid F_t]
\]

是目标联合law下的条件矩，不仅是平均quality。g按实际NDU终端合同定义；除非该合同确实如此，不额外假定 `g=-log(m)/eta`。可见copy、mask、输入相关setup/copy fee和target posterior若会改变这些量，必须被保留或以等价条件矩表征。目标只能在评估阶段进入，不得为了合并状态让在线chi读取Y。若终端Y仍随机，须保留实际叶聚合所需的条件效用law或充分统计，而不是把平均quality当终端NDU。比如确定G=1/2与等概率G=0/1均值相同，但指数矩分别为e^(-2)与(1+e^(-4))/2，严格不同。当前连续G/M扩展本身不是自然target条件校准证据。

**S3 受控转移与递归噪声。** 对每个继续动作，下一商状态及C0所用increment/时长的联合条件核，给定h，只依赖z。raw法则的归一、increment单位与秩合同均保留。仅保留下一商状态的边缘分布，一般不足以保留population Z。

**S4 递归驱动。** rho/kappa/A、eta、h、C0反解分支/共同域和当前费用时点只依赖z与动作，或至少所定义的整个continuation算子在类内一致。必须覆盖所有合法后继续值，不是仅在某一保存的v上偶然相等。固定psi代码并不自动保证两个被合并状态的系数相同。

**S5 根先验与全局约束。** context先验按chi推送，入口费用保留；外部CE约束与NDU目标同时保留。若用全局风险预算Bellman，需要商状态带上可见的剩余moment promise q，而不只是物理余额。所有q_e按可见后继分配、子策略可拼接，不能依赖未观察Y。

### 3.1 对实际population C0更弱且可计算的核合同

S3的完整联合核是充分条件，不是必要的最小表示。对一个有限商类集合Z'，令

\[
P_z=Pr(\chi(h^+)=z),\quad
\mu_X=E[X],\quad C=Var(X)>0,\quad
 a_z=E[(X-\mu_X)1_{\{\chi(h^+)=z\}}].
\]

有 `sum a_z=0`，对任何类函数v，

\[
\nu(v)=\sum_zP_zv_z,\qquad B(v)=\sum_za_zv_z,\qquad Z(v)=B(v)/C.
\]

所以保留P、a、C及S4，就足以保留此标量C0对所有类续值的作用；不需要保留它不会使用的X高阶矩。427的二点输入可直接按原w/x词构造这些有理量。两个后继被映到同一类时，不能顺便把真实increment支持删成秩零；该类函数虽给B=0，原native法则仍需合法。

一般Σ/B接口中“只留P不留increment”确实可能出错：p=q=1/2，类续值0/1，X为±1与±2时Z分别1/2、1/4，均值相同但正A的tanh²扣项不同。此是接口必要范围的反例，不声称427固定sqrt构造可以任意把原increment换成±2；若保留原p和其生成x原词，这一自由度本来已被锁定。

### 3.2 精确价值与控制等价定理

**定理1。** 在S0–S4、第4节覆盖整个共同值域的单调性、有限深度与矩形控制类下，存在商Bellman算子，使最优值 `V_t^*(h)=Vbar_t^*(chi_t(h))`。商策略可经chi提升为合法可见策略，并实现相同递归NDU。固定任何商可测策略时，NDU和物理外部风险矩也完全相同。

证明按逆深度归纳：单调性保证每个可拼接子策略取较大价值不会降低父值；终端由S2；后继值为商类函数后，S3或P/a/C合同使nu和Z相同，S4使反解及费外扣相同；S1使同一动作聚合/最大化可选。因此类内Bellman值相同，逐层选择商最优动作即可。固定策略的外部风险矩由条件期望塔性质、相同费用和转移归纳。根先验/固定费用由S5处理。□

不宣称每个任意历史依赖策略都有一个仅靠裸读出的、同NDU的Markov化替代；非线性递归和风险约束下该断言需要额外记忆/预算。也不由这个定理宣称共享神经actor在全网权重上达到Bellman最优。对固定可实现策略族，只有同时保留该族及其表示时，才能说该族内比较等价。

### 3.3 外部CE约束的正确状态

采用未计根入口费的剩余外部moment预算q时，继续动作的合法分配应满足

\[
e^{\eta c_a}\sum_e P(e\mid z,a)q_e\le q,
\]

终端满足 `exp(eta c_E)m≤q`。动作随机化时还需在动作层按真实概率组合，且各动作/后继promise均可见。根入口费在预算上乘对应指数一次。这是既有visible-budget合同在商状态上的应用，不是把C0改成期望。

可等价地保存每个(z,q)的可达 `(NDU,moment)` 前沿。不同历史若有相同读出但不同风险promise，不一定允许同一继续策略；所以裸16维特征通常不够。仅最大化NDU的动作Q后再检查外部CE，不是一般的约束最优Bellman。


## 4. 可复用的共同域单调与收缩常数

本节调用已证明的共同域条件，不以若干保存比较点的正导数冒充整盒证书。对全部被比较状态/动作，在同一个I和固定该状态的law/系数下要求

\[
\min(p,q)d^2>2A_{max}R,\quad d>0,\quad\rho\ge1/20,\quad\kappa\ge0.
\]

令tau(z)=2tanh(z)sech²(z)，D=1+rho+3kappa y²，则

\[
\partial_{v_-}H=(q+A\tau(Z)/d)/D,\qquad
\partial_{v_+}H=(p-A\tau(Z)/d)/D.
\]

由 `|tau(z)|≤2|z|`，两偏导在整个I²严格为正；和为1/D≤`L=20/21`。所以

\[
|H(v)-H(w)|\le L\|v-w\|_\infty.
\]

这固定当前状态、law、psi和费用；当参数/初值改变它们时，差异必须另进模型误差，不能藏进“child Lipschitz”。原native保存increment一般不能未经证明以 `d=1/sqrt(pq)`替换。

固定支持的节点CE对动作值单调、sup范数1-Lipschitz；梯度是正的归一指数倾斜权。即使保存log权质量和不是1，此值方向性质仍成立。Emit不依赖续值，continue的Lipschitz常数为L，所以固定策略聚合及允许菜单的max均保持L。费用与log质量须另外保证映回I；根入口费用尚未在此I内扣除。原子菜单/共享参数约束改变时，要重新说明允许集合，不自动沿用“max是Bellman”。

## 5. 有界近似商状态：从可核算缺陷到价值误差

以下界对完整联合可见历史支持上的所有合法比较状态成立，或仅对明确列出的有限表成立；不能用平均误差冒充每分支上界。

### 5.1 直接算子缺陷

对h落入商类z，定义

\[
\epsilon_E(t)\ge\sup_{h,e}|(g_h^e-c_h^e)-(\bar g_z^e-\bar c_z^e)|,
\]
\[
\epsilon_R(t)\ge\sup_{h,a,v\in I^{Z'}}
|H_{h,a}(v\circ\chi)-\bar H_{z,a}(v)|.
\]

这是全盒函数缺陷，不是仅在保存的实际v上一个差。实际单点缺陷可解释那个固定策略/已保存树，但不足以保证所有候选政策或最优性。

### 5.2 可由有限law有理量计算的保守缺陷

对第3.1节两个模型，补零后在同一有限类集合上比较P/a/C。若 `C,Cbar≥c0>0`，令

\[
\delta_P=\tfrac12\sum_z|P_z-\bar P_z|,\quad
\delta_a=\sum_z|a_z-\bar a_z|,\quad
\delta_C=|C-\bar C|,\quad K_a=\sum_z|\bar a_z|.
\]

因a和abar之和为零，可将v减去I中点而不改变B，得到

\[
|\nu-\bar\nu|\le R\delta_P,
\]
\[
|Z-\bar Z|\le
\frac{R\delta_a}{2c_0}+\frac{RK_a\delta_C}{2c_0^2}=:\epsilon_Z.
\]

又 `|(tanh²)'|≤4/(3sqrt(3))<1`。若参考未扣当前费的逆根 `|ybar|≤Y`，则

\[
\boxed{\epsilon_R\le |c-\bar c|+
 L\{R\delta_P+|A-\bar A|+A_{max}\epsilon_Z
 +Y|\rho-\bar\rho|+Y^3|\kappa-\bar\kappa|\}.}
\]

证明：均值差用概率TV和v范围；Z差拆成 `(B−Bbar)/C+Bbar(1/C−1/Cbar)`。反解时在ybar代入原F，残差等于RHS缺陷加系数缺陷；原F全局导数至少1+rho_min，故反解差至多L乘残差，再加外扣fee差。这里概率、a、C全部可由两原子F64词的精确有理解释构造，不调用native或模型。它们不自行认证上游条件law为真。

若两分支已经按相同商后继对齐，另可用更简单式

\[
\epsilon_R\le |\delta c|+L\{R|\delta p|+|\delta A|
+A_{max}R|\delta d|/d_{min}^2+Y|\delta\rho|+Y^3|\delta\kappa|\}.
\]

对当前共同单调盒，常值端点比较可给未扣费逆根在 `[-1/3,20/21]`，因而Y=1足够。若新费用/时长/driver使该条件失效，不能继续使用此Y或L。

### 5.3 action/context log权差

支持相同且 `max_a|ell_a−ellbar_a|≤delta_ell` 时，逐项指数夹逼给

\[
|C_\ell(Q)-C_{\bar\ell}(Q)|\le\delta_\ell/\eta.
\]

这同时包含保存log质量偏移，不需要偷偷归一。不同forced-stop支持、不同动作集合不得用该有限log差式；应重新对齐控制合同。若允许集合相同且控制概率在比较时精确保留，epsilon_A=0。

### 5.4 有限深度递推，提前Emit不应被折扣

记E_t为真实最优值与精确商最优值的sup差。终点T=2时 `E_2≤epsilon_E(2)`，此前

\[
E_t\le\epsilon_A(t)+\max\{\epsilon_E(t),\epsilon_R(t)+L E_{t+1}\}.
\]

这是将共同续值误差先经原H传播，再加算子缺陷，最后经单调1-Lipschitz的动作CE/同菜单max得到。特别不能写成统一 `L^2 epsilon_E`，因为根可以立即Emit。

若另有商Bellman近似值的逐层残差r_t，令 `u_t=epsilon_A(t)+r_t`。同样论证给两个层次合并的保守式

\[
E_0\le\max\left\{
 u_0+e_0,\ 
 u_0+c_0+L(u_1+e_1),\
 u_0+c_0+Lu_1+Lc_1+L^2(u_2+e_2)
\right\},
\]

此式中的 `e_t=epsilon_E(t), c_t=epsilon_R(t)`；这里c_t是误差记号，不是物理费用。为避免混账，参考源使用 `continuation_defect` 命名。

根每context入口费缺陷再加一次。固定context先验下，最终CE仍1-Lipschitz，所以全局NDU误差不超过最大逐context误差。若保留逐context E_i，可直接以 `CE(vbar_i−E_i)`、`CE(vbar_i+E_i)`给更紧根区间。context先验/log权本身变化须另计，不可当公共常数取消。

### 5.5 硬decoder无需光滑

epsilon_E和终端moment缺陷来自完整硬返回/条件law包络，不从状态距离自动推导。有限同类表可以直接取质量/费用范围；未知自然分布需要另外的条件矩校准和误差合同。仅有接近特征或rank不足/满秩，均不给该误差。

如果已有合法logit/量化区间证书，可证明某个类内hard bytes不变：文本所有对手margin保留正号，数值输出区间不跨整数round阈值，且mask与可见copy输入合同一致。否则把实际离散跳变完整纳入终端范围，不对argmax/round强加Lipschitz假设。

## 6. 独立外部CE误差及约束后悔

外部CE不是递归NDU的别名，需独立误差账。以尚未支付当前费的剩余物理指数矩M为例：

\[
M_h^\pi=\pi_E e^{\eta c_E}m_h+
 \sum_{a\ne E}\pi_a e^{\eta c_a}\sum_eP(e\mid h,a)M_{h_e}^{\pi}.
\]

根入口费乘其指数一次。若读取现有终端M，它可能已经包含完整path费用；应沿当前源约定使用，不得再按此展示式重复收费。源中额外initial fee在外部context值外扣一次。[A2,A5]

设两子矩均在 `[m_min,m_max]`，`c,cbar≤c_max`，给定child矩sup误差E_M，则一个continue项可保守控制为

\[
E_M'\le e^{\eta c_{max}}E_M+
 e^{\eta c_{max}}(m_{max}-m_{min})\,TV(P,\bar P)
 +\eta e^{\eta c_{max}}m_{max}|c-\bar c|.
\]

终端类似，用终端条件矩缺陷；动作概率差另以其action-moment范围乘TV计入。正的最大预算给有限m_max，质量/费用界给严格正的根M_min。若根矩绝对误差≤epsilon_M，则

\[
|CE-CEbar|\le\eta^{-1}\log(1+\epsilon_M/M_{min}).
\]

以上指数/对数须由已合格有理区间功能或其他实际证明包围，不能拿普通F64近似当证明。若仅宣称已保存law的函数比较，则条件law/target校准范围仍不得扩大。

### 6.1 无约束或给定有限候选集

若对同一可实现策略类每个pi都有 `|J(pi)−Jbar(pi)|≤E_J`，而pihat在该商问题中是delta_opt近似最优，则

\[
J(pi^*)-J(pihat)\le2E_J+delta_{opt}.
\]

精确矩形商控制定理下，pi*可为原完整历史的最优控制，因为存在商最优实现；只有有限表/固定神经族的证据时，pi*也必须限制于该类。delta_opt可由有限菜单枚举或Bellman区间上界与已评价策略下界之差取得，不能把一次梯度方向资格当最优性证书。

### 6.2 约束会改变可行集合

再有 `|C(pi)−Cbar(pi)|≤E_C`。只选 `Cbar≥B+E_C` 的策略可保证真实C≥B。若在该保守集合上近似最优，则对任何满足 `C(pi)≥B+2E_C` 的比较策略，仍有上述 `2E_J+delta_opt` 后悔界。已独立认证的旧可行baseline可以作为保底单独保留，不要求用近似门重新证明它。

**没有风险余量时不存在这样的统一小后悔保证。** 两个合法候选可有NDU分别高/低、第一候选真实CE恰在B附近；任意小误差就可使保守门排除高值候选。因此只能比较有明确余量的最优值，或另外控制边界最优值随风险预算的敏感性。不能把近似可行集合变化藏在2epsilon里。

实用端点接受门可写为：候选外部CE严格下界≥原B，候选完整净NDU下界≥incumbent上界+冻结delta，并保留费用/输入/owner/生成前target门。区间重叠表示未证明，既不宣布不可行，也不自动调整阈值或再搜索。


## 7. moment-null动态显露例能否否定实际lumpability

旧证明固定边界和encoded输入，用单cell active三点扰动 `(+1,−2,+1)` 保持质量和与旧moment，却改变下一物理tick的CALL/PSI drive和边界。

它能严格否定：在所证明的内部合法邻域，旧读出作为**每一个microtick**的确定Markov商状态；因为相同R(s)可产生不同R(F(s))。

它不能单独否定：425/427控制决策处的**16tick宏转移** `R(F_16(s))` 的lumpability。中间差异可能在所选宏时刻被消掉；原证明没有排除这种可能。最小逻辑反例为 `F(x,y)=(y,x), R(x,y)=x`：一步暴露y，而16步F^16为恒等，宏读出只依赖x。这个反例不是当前Hepta动力学实现，只说明推论缺少一步。

若要否定实际16tick商转移，需在固定动作/创新分支、同可见输入和同合法域上，给出 `R(s)=R(s')` 但不同宏后继商law，或证明某个v∈ker DR(s)满足 `D(R∘F_16)(s)v≠0` 并把局部方向实现为同fiber曲线。最后一项对非仿射chi还须真实fiber条件，不能仅把线性零方向当精确同类点。本文没有执行此宏验证，也不把已保存全树FD方向当作该反例。

即使宏lumpability确实失败，也不自动证明当前目标损失。还需不可见差异改变目标相关的终端/递归算子，并有可行动作利用该差异、收益足以覆盖真实费用。举例，若所有合法terminal价值及递归算子都与被丢状态无关，则物理状态不可辨仍可控制充分；若立即Emit始终最优，继续路径的不可观测差异也无最优值损失。

反过来，低秩不自动否定任务充分性：若真正所需条件指数矩、费用和控制转移都仅依赖某个一维变量，则一维商状态足够。全状态可观测性比目标充分性强得多。

## 8. 对四种读出及Direct，可执行的有限审计量

以下不新增模型矩阵。对未来已授权生成的有限完整表，可读取保留值并形成审计；对尚未生成/未标定的类只标unknown，不能补造数值。所有最大值只覆盖该有限表，未证明连续输入域时不得外推。

### 8.1 商类与信息合同

每条记录绑定：owner/source、context/时间/路径、完整可见输入、实际physical/work余额、risk promise（若使用）、读出类型及其计算费用、合法动作/概率菜单。类标签只能来自预先固定的input-only映射，不以读取目标后的最有利分组替代原部署router。

旧moment/learned8可保留边界8，但裸读出不含encoded5、clock、packet/缺失与copy收费。忽略这些字段的类尚不满足S0/S1/S2。24维或trajectory也一样；维度增加不自动保留过滤或预算。trajectory只能使用实际经过的历史，且按新中时完整state余切接口训练，不能免费拼全树反事实。

### 8.2 有限表应保存的量

| 量 | 可计算定义 | 不能替代的保证 |
|---|---|---|
| 合法动作一致性 |同类actions、stop reserve、floor、风险预算分配规则逐项比对|不自动证明共享actor能表示每个局部选择|
| 硬终端缺陷 |同类g/c区间、conditional m区间及payload/mask身份|裸训练target质量不等于自然conditional moment|
| 转移P |raw质量精确归一后按后继商类累加|不单独保留population Z|
| 中心增量核a与C |原increment词、P、均值与population方差的有理值|不认证原概率来自真实可见law|
| C0共同域门 |最小归一质量、d²、Amax、R、rho/kappa范围和区间不变性|单点positive derivative不替代整盒|
| fee/psi/log缺陷 |保存词差、费用位置、同支持log权范围|不把psi代码固定误称系数固定|
| 类内operator缺陷 |第5节上界或全盒严格区间证书|一次实际child v差不是sup缺陷|
| Bellman残差 |预定有限菜单下，Vhat与严格备份区间的距离|共享神经全参数最优性|
| 全局两目标界 |context NDU区间与独立外部CE区间|任一目标不能替代另一个|
| 真实资源账 |各arm实际调用/存储/CPU与冻结tariff分开|参数少不等于速度或费用已校准|

新参考源 `quotient_error_bounds.py` 仅定义有理law摘要、算子缺陷上界和当前depth2误差递推，0模型/库桥/生产consumer；源码未作为新数值资格运行。指数/对数留给既有严格区间实现，避免另造一个未经资格的transcendental内核。

### 8.3 同信息Direct比较

Direct与Hepta变体须有同一可见原始信息权限、相同目标law/psi/约束、同样的先生成后target门。它们的内部状态不必有相同维数；可比较的是各自可实施策略类在共同信息与预算下的完整净值。

若Direct免费使用了Hepta已付费计算的未来state，则不是同信息成本对照。若Direct直接从同可见输入算出等价输出且更便宜，应保留为强基线；不能用“它没有392维状态”排除。readout学习、head增宽和trajectory取得的费用在每种方法里分别计，不以旧固定tariff掩盖新增工作。

在不同owner/初值/learned potentials上重新训练后，law、reachable类、叶函数与费用都可能变化；旧fixed-tree商误差或policy-improvement界不会自动转移。须重新取得该候选所需的有限证据或有覆盖整个参数域的统一证明。

## 9. 已有共同参考区间结果的准确位置

根报告：pure18和四棵保存树严格有理区间已实际完成并验证。源发布为438，commit前缀`bb4552ce`；结果/源439发布前缀`70d061b2`。三端点共同参考递归增益下界的显示值分别为

- `1.8675342456e-5`；
- `9.3371933048e-6`；
- `4.6684334940e-6`。

根已确认三者均大于冻结`2^-24`。这是根已验证观测，本文未再次运行或解码区间端点；这些显示十进制不替代原始有理端点。

该结果为**固定保存law、系数、gross及费用语义**上的实数递归正增益证据。它不证明新硬生成质量，不证明某个读出是充分状态，也不把整个生成图的IEEE误差包含在内。公共根log常数在同批四树增益中抵消，节点保存log-policy仍按其原词功能使用。这个严格结果可作为同一固定有限表的比较事实，不能扩成自然分布或整个参数类最优性。


## 10. Dense初值接入NDU的显式预算合同

### 10.1 线性资格不等于目标或价格合同

根报告Dense完整初值的9棵dynamic加1棵static、2次VJP、4个方向差分实际通过；其目标是固定连续线性critic。这不认证native C0、递归NDU、硬质量或计时tariff。新profile的work入口主动拒绝旧tariff，应继续保留，不能通过伪装Tree类型绕过。

Dense与Walsh输出同一400维物理布局，计算却不同。Dense一般可训练分支的8个边界仿射量和8×49质量logit共400个输出，输入宽3076，涉及400×3076=1,230,400仿射MAC/row，另有bias、非线性、旧分支及混合。新增1,230,808参数、总2,056,135参数不是运行时间；精确legacy分支的工作须按实际分支计数。Walsh总826,119参数也不直接给速度比较。[D1]

最小连接可先采用明确操作资源约束，不宣称已校准秒数价格。所要补的是动作/成本语义，而不是同名C0或新生产consumer。

### 10.2 两种预算、两种费用

扩充状态为
\[
\zeta=(z,t,b^{op},q^{risk},\mathsf{profile}).
\]
b是剩余操作资源，q是外部指数风险promise，量纲不同。对已定义primitive建立整数向量k，例如规范MAC、非线性标量调用、解码字节或设备调用。所有正概率后继都要满足
\[
b_{\rm next}=b-k(z,a,e)\ge0.
\]
MAC不自动等于机器指令或固定纳秒。memory peak用峰值约束，不能把各层峰值相加；CPU/wall deadline仍是实际准入/失败边界，未经证明不当精确可加Bellman资源。

分支相关工作未知时，执行前预留当前动作上界及后继合法停止所需资源，再按实际调用结算。每个正概率后继须有合法完成方式。不得先超支再将失败免费处理，也不借未揭示target决定预算。有限DAG可逆向计算可完成集合；进入无可执行Emit的终点前应拒绝，不补造负预算终端值。

初始化、输入编码/复制、读出、hard生成均占资源。固定总预算B_op时，每种方法先支付自己的工作：
\[
b_0=B_{op}-k_{encoder}-k_{init}-k_{setup}.
\]
Dense因此可能有更小的后续动作集，不能将初始化藏在参数中免费处理。完成调用、拒绝尝试、记录开销与工作上界分别保留。

可另预先固定规范性效用费用
\[
c^{norm}=\lambda_{work}^{T}k,\qquad\lambda_{work}\ge0.
\]
它表示计算偏好，不是实测时间价格；lambda_work与8个初值lambda_mix不同。也可取lambda_work=0，只在硬预算内优化效用；这仍是约束问题。日后标定时间tariff须另冻结硬件、计时方法和不确定性，不追认规范费用为测量。

费用位置须固定：Refine费在原cubic反解外扣，初始化等前置费在context根外扣一次，Emit费在终端动作值扣一次。外部CE按同一声明成本形成路径净值。C0一般非现金平移，不能将全部内部MAC费移到根而称目标相同。若NDU与CE采用不同成本，应显式分列。

这里反解外的当前标量费必须在当前信息下已知。若实际资源k依赖尚未观察的后继e，应把已知当前费用与后继局部费用分开，后者按原递归时点进入对应child值/风险矩；不能用E[k]的费用替代该随机费并移到反解外。另一可选合同是预注册每动作已知上界作为规范费用，但须标明它是规范定价，与实际资源结算分别报告。外部风险矩中的随机费用同样须保留联合条件law，不用exp(eta E[c])替代E[exp(eta c)]。

历史B仅在成本合同相同或有合法转换证书时可直接沿用。新规范成本profile应使用同成本/预算/信息的已认证baseline或预注册风险门；旧tariff下B可旁列，不能自动变成新可行保证。

### 10.3 最小实现顺序，不增加本次实验

1. 使用既有compact N2输入/owner和独立Dense Owner/Tree。保留旧work拒绝，另建资源描述，不改冻结源。
2. 保留400布局/20条物理边；以原native人口矩接口算nu/C/B/Z、同factor反向、原cubic及费外扣。psi映射固定；状态造成的系数变化属于该目标语义，不冒称固定偏好质量改进。
3. 动作由剩余b和Emit reserve准入，记录实际k/费用。时长及increment单位固定，不借预算调整h来造收益。
4. 21节点的head/actor/kernel/C0余切逆深度汇总后，根initial pullback恰一次；encoded条加入input bridge，直接embedding/missing条各加一次，不再调用旧adapter初值反传。离散missing的形式bar不等于已证明可训练连续mask。
5. 连续G/M扩展只认证固定扩展的NDU接线。性能候选必须先实际hard生成封存，再按授权读取target，评价完整NDU与独立CE。旧保存G/M不能当新Dense hard质量。
6. strong static与Direct用同信息、总资源、风险/费用定义，支付各自初值/读出/生成工作。后续有限参数提案另冻结；本稿不增加模型或方向矩阵。

这是现有数值API的类型/资源接入建议，RunStart、DENY_ALL与生产权限不改变。实际Dense NDU连接仍待类型准入、资源合同和真实目标资格；线性critic通过不自动完成这些步骤。

### 10.4 预算商状态和可行域误差

定理1加入b，S1保存真实动作与资源转移，可得V_t(z,b,q)的预算Bellman。硬路径预算并不等于无约束
\[
\sup_\pi\{J(\pi)-\lambda_{work}E[K(\pi)]\}.
\]
离散动作、路径约束、非线性C0和风险约束下，不假定某个乘子精确实现原预算问题或整个预算前沿。

第5节递推须有相同可行动作。小的资源估计误差若改变可行集，可产生固定价值损失：整数预算1，低值Emit耗1，高值动作真实耗1但被上界记为2；效用表即使精确，保守控制仍失去高值动作。连续资源在预算边界也可由任意小误差产生这种跳跃。

若完整路径资源估计误差逐分支≤E_b，以估计消耗≤B_op−E_b准入保证真预算；真消耗≤B_op−2E_b的比较策略落入保守类。平均MAC界不能证明硬路径预算。资源余量与CE的E_C/2E_C分别保留。

仅在这个共同保守可实现类上有统一NDU误差E_J和求解gap delta_opt时，才给2E_J+delta_opt后悔界。安全门排除的策略不能包含在比较最优值里；其边界最优值缺口需另报或证明敏感性。

### 10.5 同信息的Direct与读出对照

共同对象是同可见信息、conditional target law/psi、总预算、风险要求和费用时点，内部状态维数可不同。learned8/24的读出/头工作逐节点支付；trajectory只用已运行路径，缓存/处理计费，不拼未计算分支。

Direct若更便宜地产生相同或更好payload，应保留为强基线；若使用Hepta中间state，须支付取得成本。有限动作/预算/law表可以有最优值与残差证书，但不证明共享Dense/learned权重已实现该表，不证明自然充分性或质量提升。

## 11. 路由控制域缺口独立于读出和事件概率

实际非终点actor为
\[
\pi_i=1/16+(13/16)\operatorname{softmax}_i,\quad i=E,A,B.
\]
有限logit时各分量严格大于1/16且小于7/8。闭floor simplex只是放宽；共享有限参数/特征又可能使可达集更小。分别记Pi_shared、Pi_floor、允许纯动作的Pi_full，不能把它们混称最优控制类。

这些集合和本节gap均指明确归一的实数控制律。保存F64 log-policy仍按第2.1节保留其质量偏移；若要对保存词功能套用理想simplex比较，必须单列归一化/log质量误差，不假设浮点质量和恰为1。

物理event创新p在[1/16,15/16]，与actor路由floor是不同对象。C0的正质量/秩/整盒门不要求部署routing保留探索floor。训练与部署不同须另立合同，不暗改旧profile。

固定Q时，最大化收益CE等价于最小化sum pi_i exp(-eta Q_i)。Pi_full最佳纯动作值为Qmax；闭Pi_floor把剩余13/16质量给最佳动作。若跨度Qmax-Qmin≤R_Q，则
\[
0\le Q_{\max}-\max_{\Pi_{floor}}CE_\pi(Q)
\le \eta^{-1}\log[7/8+(1/8)e^{\eta R_Q}].
\]
两个非最佳动作均等于Qmin时取等。无跨度界时不存在建议的常数上界−log(7/8)/eta。反例Q=(1,0,0)、eta=4：精确gap为log[7/8+e^4/8]/4，严格大于该值；e^4>5>15/7即可证，不需计算exp。

该式只覆盖固定Q和闭floor集合；原有限logit/shared类还有表示/优化缺口，不能用此式包住。若所有比较节点有统一R_Q且其他合同一致，可将局部floor缺口作为额外aggregation defect传播；一组保存Q不自动覆盖全参数类。

总后悔应分为读出/模型误差、Bellman残差、actor可达域限制、风险/资源可行域缺口。2E_J+delta_opt只覆盖明示的共同控制类，不吸收未估计的Pi_shared→Pi_floor→Pi_full差异。

## 12. 实质边界

精确充分状态必须同时保留信息、动作、效用/风险矩、费用、受控递归核和预算。近似充分性应交付可核的model defect、Bellman residual、独立CE误差和安全余量，而不是只有rank或FD。

本文的定理允许给定有限菜单和完整有限表的严格值/后悔界；不宣称共享神经policy、连续生成权重或自然任务全局最优。当前learned8的静态源窄审可说明VJP与owner链如何接入，却不能代替上述充分性或质量证据。

## 13. 源码和报告来源

A1–A8均来自本包SOURCE_PINS.json锁定的425/427源文本；本次只读源码和元数据，不导入其模块。完整旧可观测性稿已由根发布440，commit 8fc6244e763113d21e8841114b7e8a694e8d6f90，目录research_synthesis_20261226/readout_observability_v1，子树c76e14a693309c8e870d370e78084a87dbe88cee。

| 标记 | 427成员 | 本文用途 |
|---|---|---|
| A1 | vendor_c0/research/native_weighted_adapter.py | population nu/Z and native pullback |
| A2 | research/natural400_objective_walsh_native.py | node/context CE, independent leaf extension and fees |
| A3 | research/natural400_walsh_core.py | actor floor, work refusal, tree and physical kernel |
| A4 | vendor_c0/legacy/ndu_weighted_driver.py | coefficient map and cubic/continuation domain |
| A5 | vendor_c0/legacy/natural400_terminal.py | hard terminal and separate exact fees |
| A6 | vendor_c0/legacy/natural400_readout.py | old moment and state admission |
| A7 | vendor_c0/legacy/qvi_batch.py | microtick transition and reverse interface |
| A8 | research/natural400_walsh_adjoint.py | one root initial pullback and input/direct sum |

D1是根给定的Dense架构/参数形状和本轮实际成功报告，不是本稿新运行或读取结果。1,230,400仅由400×3076计算的仿射MAC静态口径；未测延时。第9节的439严格区间结果同样是根已验证报告，显示十进制不替代原始有理端点。新的learned8四核心静审绑定独立JSON；AST与源码审不等同实际前向/VJP/质量资格。
