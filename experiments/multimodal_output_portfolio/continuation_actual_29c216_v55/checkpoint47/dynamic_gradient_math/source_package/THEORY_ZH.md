# 真实动态份额路径的条件导数：law16、exposure、共享 continuation

本稿和源码是独立后继。原 DS `bfd3251a…`、已实际验证的十节点联合梯度 `8cd86073… / d2bece59…`、新的 ROOT exposure forward `217adea4…` 均不改。本文的所有新数值实际为空。`SOURCE_ORIGINS.json` 保存逐文件原字来源；正文中的模型接口以这些原件为准。

## 1. 本次求导对象

固定同一 W、两输入、硬质量表、价格、动作合法性、离散策略、时钟和原概率核参数，考虑有限生成图的实数公式延拓。每个已生成节点有完整 physical400、raw/output、历史、现金和 flow/reset 配额。对当前选定策略，用它自己的 child 值递归，不能拿每个 child 的最优值替换部署策略的 child 值。

本次的可变路径是原共享投影 W 到八个768维输出、encoded5和初始400状态的路径，以及新 ROOT 的两 row 共享四维 exposure α。当前状态和输入进一步决定四个实际 kernel 概率及16原子联合律。原body、head、kernel、readout权重固定。

冻结完整硬质量表后，Stop 的质量导数定义为0；这是一条条件目标，不是未经说明的硬 decoder 梯度。原 F64/RNE 程序作为有限字函数没有这里所用的通常光滑导数。解析导数作用于固定有效分支的实数公式；代码保留实际词、向外区间和舍入记录，但没有把全部 native/F64 primitive 的误差界设成0。

新 `217adea4…` forward 的 ROOT 参数是预先指定的 dyadic simplex 输入，而非已训练的head。三自由坐标 θ=(αT,αA,αI)，αV=1−Σθ，可作为实数延拓的局部坐标。有限 dyadic 参数集合的更新仍须真实端点验收。可选 `dg_actor.py` 的3×22精确有理head是另一个接口草案，其一般有理输出不自动满足父包dyadic输入合同，未接入ROOT forward。

## 2. 原 DS 的末次 exposure 条件梯度严格为0

原 `ds_budget.declared_actions` 只允许 root 的固定 U=(1/4,1/4,1/4,1/4)。变化的 TA、IV 只在最后一层 flow 可用。`ds_transition.signals` 在该flow之前，用当前cache boundary8、同一root encoded5、固定clock2产生概率。随后 `ds_mix.physics` 才用exposure合成held drive，执行16次原q.step。最后一层所有child都是终端Stop。

设该flow的child硬收益值为固定数 (c_b)，费用不依赖份额。则

\[
F_n(\alpha)=\gamma\{G(p_n,(c_b)_b)-f\}-e-d,
\qquad \partial_\alpha F_n=0. \tag{1}
\]

因为p在flow之前产生，不读取本次份额；c在条件目标中固定；γ、f、e、d固定。物理endpoint确实随份额改变，但条件标量没有读它的光滑后续量。原 `keep_live=False` 也不能事后变成可消费的ActiveStep context。

新ROOT exposure在第一层进入真实state，因此在f0、f15两个非reset child的下一次signal中可能产生 (D_\alpha p\)。它只移除了式(1)的结构性阻断，不保证非零：若策略在这两处选Stop或reset，条件目标仍可能与ROOT exposure无关；即使选flow，也可能因核的零方向或路径抵消得到0。后续必须允许这些结果和HOLD。

## 3. 实际16原子联合律及完整微分

law顺序T,A,I,V，对应项目索引(0,2,1,3)。令 (u_j\in[1/16,15/16])，原子 (b\in\{0,1\}^4) 按高位到低位排序，(z_j=b_j-u_j)，

\[
B_b=\prod_j u_j^{b_j}(1-u_j)^{1-b_j},\quad
C_b=1+\sum_{a<c}c_{ac}z_az_c,\quad p_b=B_b C_b. \tag{2}
\]

其中 (c_{TA}=-1/2)，其余五系数为−1/16。原frozen law给出 (p_b\ge1171/268435456>0)。代码从四个实际F64LE字精确提升Fraction，不从十进制display重建。

固定这些系数时，完整Jacobian是

\[
\partial_{u_j}p_b=
\underbrace{p_b\frac{z_j}{u_j(1-u_j)}}_{\text{独立因子变化}}
-\underbrace{B_b\sum_{l\ne j}c_{jl}z_l}_{\text{交叉项变化}}. \tag{3}
\]

所以 (\sum_b p_b=1)，(\sum_b\partial_{u_j}p_b=0)。遗漏第二项会得到错误law梯度。固定系数诊断列为 (\partial_{c_{ac}}p_b=B_bz_az_c)，源码明确禁止自动更新系数。对方向和cotangent，

\[
\dot p_b=\sum_j\partial_{u_j}p_b\dot u_j,
\qquad \bar u_j=\sum_b\bar p_b\partial_{u_j}p_b. \tag{4}
\]

`dg_law` 实现(2)–(4)。独立 `dgr_law` 不重新生成概率多项式，而检查全部16个centered tensor moments：对 (S\subset\{0,1,2,3\})，

\[
M_S=\sum_bp_b\prod_{i\in S}z_i=
\begin{cases}1&S=\varnothing,\\c_{ij}u_i(1-u_i)u_j(1-u_j)&S=\{i,j\},\\0&\text{其余}.\end{cases} \tag{5}
\]

两列函数1与(b_i-u_i)的评价矩阵行列式为1，四重张量积可逆。因此16矩唯一确定16质量，不只是抽查边际。每个j再核

\[
\sum_b(\partial_{u_j}p_b)\prod_{i\in S}z_i
=\partial_{u_j}M_S+1_{j\in S}M_{S\setminus\{j\}}. \tag{6}
\]

每列的16矩唯一确定该列Jacobian。共有4×16导数矩，另有6×16固定系数诊断矩。式(5)(6)依赖系数固定；可训练系数必须另加dc项。

## 4. 子值种子q与概率种子g不能混用

令 (m=\sum_i p_iv_i)，(s^2=\sum_i p_i(v_i-m)^2)，(S=\sqrt{1+s^2/h})，

\[
G_{h,\beta}(p,v)=m-h\beta(S-1). \tag{7}
\]

固定正归一化p时，

\[
q_i=\partial_{v_i}G=p_i\left(1-\frac{\beta(v_i-m)}S\right),
\qquad\sum_iq_i=1. \tag{8}
\]

在概率单纯形切向 (\sum_i\dot p_i=0) 上，一组合法概率导数代表为

\[
g_i=v_i-\frac{\beta(v_i-m)^2}{2S},
\quad \dot G=\sum_iq_i\dot v_i+\sum_ig_i\dot p_i. \tag{9}
\]

g可加同一常数而不改切向微分；q不能代替g。反例：β=0、p=(1/2,1/2)、v=(0,1)、\(\dot p=(-1,1)\)，真实概率方向导数为1，但\(q\cdot\dot p=0\)。

cash平移 (v\mapsto v+c\mathbf1) 使G增加c、q不变、g增加c；式(9)的概率项因切向约束不变。这也检查共享图不能额外除以row数。若未来用softmax产生p，则 (\partial_{z_j}G=p_j(g_j-\sum_i p_ig_i))；本次实际kernel是受界sigmoid，不把softmax当其ABI。

本包现金盒 (K=[-1/16,1])，宽 (D=17/16)。Flow h=1/4,β=1/2,γ=4/5；初态h0=1/2,β0=1/4。由S≥1及|vi−m|≤D，flow有 (15p_i/32\le q_i\le49p_i/32)，初态有 (47p_i/64\le q_i\le81p_i/64)。因此盒内保序、cash可加和L∞非扩张；不能升级为原G全实域单调。每个费用后的完整值区间仍须进入K，空交集拒绝，不静默裁剪。

若h或β也由actor改变，还须加

\[
\partial_hG=-\frac{\beta(S-1)^2}{2S},\qquad
\partial_\beta G=-h(S-1). \tag{10}
\]

当前h、β、physical16ticks及reference clock固定，本包不包含(10)的训练路径。

## 5. 共享own-policy DAG的完整伴随

节点只有三种算子：固定hard Stop叶；reset/root-prefix的单child加固定负费用；risk节点

\[
F_n=\gamma_n\left[G(p_n,(F_c)_c)-f_n\right]+o_n. \tag{11}
\]

对flow，f为原refine+4P的精确F64提升，o包括一次entry和当前controller；reset不折扣，减一次P和该节点controller；root-prefix只扣一次静态前缀。现金账只做可行性，不作为另一笔效用费用再扣。

以 (U=G_{1/2,1/4}((1/2,1/2),(V_0,V_1))) 为根，伴随初值为1。每条risk边给

\[
\bar F_c\mathrel{+}=\bar F_n\gamma_n q_{n,c},
\qquad \bar p_{n,c}\mathrel{+}=\bar F_n\gamma_n g_{n,c}. \tag{12}
\]

reset的child种子为\(\bar F_n\)，不再乘γ。共享child、共享law、共享W的入边均相加，不覆盖、不平均。逆拓扑序逐节点应用链式法则即证明(12)，有限DAG保证有限步终止。

外部请求μ固定为(1/2,1/2)，没有可训练跨请求ν直接项。初态的子值种子是q，不能替成1/2，不能对已含q的embedding种子再次平均。若以后每一请求内部另有可训练隐变量law，应另加明确risk节点；两不同请求不是同一输入的隐变量样本。

`dg_dag` 保存图、全部local G/q/g、每条反向贡献及共享池累计。`dg_jvp` 独立用原始二阶矩：

\[
\dot m=\sum_i(\dot p_iv_i+p_i\dot v_i),\quad
\dot e_2=\sum_i(\dot p_iv_i^2+2p_iv_i\dot v_i),\quad
\dot G=\dot m-\frac{\beta}{2S}(\dot e_2-2m\dot m). \tag{13}
\]

其根区间由独立96-bit二分得到，producer由整数平方根得到。保存reader只核端点平方，不运行任一求根器。反向点积区间与JVP区间相交仅是必要交叉检查，不能单独充当全模型梯度证明。

## 6. simultaneous exposure的实际物理接线

每个原子已有四个原drive (d_m\in\mathbb R^5)，

\[
x=\sum_m\alpha_m d_m,\quad
\dot x=\sum_m(\dot\alpha_m d_m+\alpha_m\dot d_m),\quad
\bar d_m=\alpha_m\bar x,\quad\bar\alpha_m=\langle\bar x,d_m\rangle. \tag{14}
\]

这不是随机选一个kernel。四个drive、四个actuator及原费用都存在，零份额不删除工作。实际F64混合是四个乘积按T,A,I,V左折叠；`dg_exposure`给出实数延拓和exact rational dual pairing，明确不伪称重放了RNE primal。

`dg_live_vjp.physics_vjp` 消费真实q.Rollout，调用原q.pullback得到16组input cotangent，再从正零按tick0到15相加。每个drive种子为实际αm乘held种子，保留一次RNE转换。α种子为五个实际词乘积的精确有理和。旧固定四分之一种子不用于ROOT。

完整反向消费实际issued ActiveStep.vjp；条件硬质量下raw/output与head-feature种子必须逐词为0，否则拒绝。随后把真实parent_physical种子送入trace；原kernel四路pullback用(3)(9)(12)的概率种子，返回15features：前8经当前readout回到当前state，中间5累加到rootencoded，最后2仅作固定时钟诊断。

reset物理seed回到**本row、本W原始initial400**，不回到reset前state。persistent raw/output保留自己的历史身份，只是条件质量导数为0。全部origin与reset种子聚齐后，只调用一次initial.pullback和一次input.pullback，得到完整(1,4,768)embedding。原body/head/kernel/readout权重保持固定或诊断，不能冒称foundation塔反向。

两row的ROOT α种子先求和，三自由坐标导数为\((\bar\alpha_T-\bar\alpha_V,\bar\alpha_A-\bar\alpha_V,\bar\alpha_I-\bar\alpha_V)\)。数学DAG共享值按(12)相加，但同一个实际physical context不得以两个别名重复消费。

## 7. 独立ROOT前向切线与误差边界

`dg_physics_jvp` 从已保存qvi_batch trace逐tick展开原方程，固定body参数。它不调用q.step、q.rollout或q.pullback，依次微分两项observation、drive、sigmoid target、velocity、boundary、左右flux、FIFO、escape、deposition。deposition导数仍用原局部helper，这是明确保留的共同原子，不称完全独立native证明。

设旧state为(b,A,y,e)，方向为带点量。关键flux链是

\[
\dot v=\mathrm{RELAXATION}(\mathrm{SPAN}\,\sigma'(\mathrm{drive})\dot{\mathrm{drive}}-\dot b),\quad
\dot b^+=\dot b+\mathrm{DT}\dot v,\quad
\dot r=-\dot v/(2\Delta x),\quad\dot l=\dot v/(2\Delta x). \tag{15}
\]

新active方向逐项由旧A乘transition方向加旧transition乘A方向，deposit部分为\(\dot y_0\,D(b^+)+y_0D'(b^+)\dot b^+\)。FIFO平移和escape通量完整保留；不能把原400状态缩成均值ODE后冒称同一个导数。

`dg_root_jvp` 遍历两row整个416分支，固定W/encoder/body/heads，仅ROOT α有方向。reset的α方向回到不随α变的origin零方向；**W方向不能这样置0**。state tangent经boundary8仿射特征、实际kernel固定权重和原sigmoid导数得到四个概率方向。全部十个signal parent均记录，不给未选节点随意填0。

这只验证ROOT exposure路径。完整W JVP还需独立input/initial/共享projection方向接口。F64 tangent涉及exp和deposition等原子，目前没有其完整误差包络，返回 `primitive_error_qualification=null`。真实有界FD和VJP/JVP有限差值可以诊断，但无误差预算的浮点接近不是证明。

原始实数链的正确性来自逐项微分原式。所有使用具体F64 primitive的整体导数数值准确性则另需：本次实际source/tape身份、函数分支有效域、各primitive的误差界或明示仅数值检查。两者不得混称。

## 8. 源码、live生命周期与接受门

纯有理层可消费实际word导出，不使用上游passed布尔值替代whole archive/source/typed准入。`dg_ds_bridge`只识别原DS及精确217adea ROOT父源，接原{'n','d'}约分对、原node/receipt、完整hard/policy表。未来外层仍须绑定producer normal、完整saved reader、root准入和不可变源清单。

217adea仍 `keep_live=False`，新live adapter必须拒绝旧context。fresh梯度profile须独立源身份和真实工作预算。若策略在target后才选择，实际forward需保留全部416条live ActiveStep，然后只消费≤96条并release余下。只有生成前冻结的可见策略可仅保留可达≤96条，不能混用两种资源预算。

已协调的最小可见策略是：root→ROOT；f0→U；f15→reset；f15/r→U；其他Stop。两row相同，只读已发生history/key及合法mask，不看target。每row50可达节点、3flow、48活跃Actuator、12kernel VJP、一次reset。完整原416分支forward仍保留。该策略是显式有限history策略，不伪称9维memoryless actor或全策略最优。

`dg_projection`沿原八输出共享W边界，将独立原ordinary-J与新fixed-μ-U种子相加一次、转F32一次，再调用一次shared W VJP，完整参数词必须不变。组合方向名为条件J+U，不是已证真实hard-J梯度。α只影响新joint路径，原ordinary-J不读取α，因此actor-only更新的旧J通常严格恒定；不能偷偷把原“J严格改善”门改成“J不降”。

W+α候选仍须同origin/输入/target/费用重新真实生成，原ordinary paidJ和新U分别验收完整端点与区间。固定hard表中的方向、JVP相交和源级推导不能替代该端点门。

## 9. 独立读取器及尚未闭合的条件

`dgr_words/law/dag/main`不导入producer、不调用isqrt或模型。核全部字段/输入pin、16矩和64导数矩、fixed μ、完整own-child、每个G/q/g区间、每条反向贡献、四个独立原始矩JVP、全部exposure dual pairing，不只摘取成功片段。

其结论仅为指定输入上的有理层保存关系。真实导出、primitive回读、live生命周期、端到端机器梯度误差是不同门。旧十节点实际2751关系、295根端点、8负控属于父实现；原root admission已保全，不能搬成当前425节点或新physical JVP的实际。

有限个光滑控制候选在唯一严格最优分支处可用该分支导数；并列时通常只有方向导数max(active gradients·direction)，不能任取一条叫梯度。共享actor不是逐状态任意拼接的矩形类；本包固定完整可实现策略，不证明参数/策略全局最优。动态拓扑、预算切换、codec argmax、RNE边界均需另行分析。

当前闭合的是条件公式、可调用算子和明确ABI设计。新ROOT梯度是否非零、同目标是否改善、fresh worker/tape是否成功及全模型误差是否有界，全为空；所有失败和HOLD必须保留。
