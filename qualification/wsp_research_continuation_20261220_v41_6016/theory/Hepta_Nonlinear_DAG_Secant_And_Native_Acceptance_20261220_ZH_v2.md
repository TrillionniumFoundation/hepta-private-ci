# 单调非线性有限 DAG 的割线分解、联合 Q/B 规划边界与原生验收接口

日期：2026-12-20。状态：纯推导与源码静审；没有新模型、DP、聚合器、求解器或 native 执行。接口为待实现、待资格验证的设计，不是当前已安装能力。

版本 v2：保留 v1 全文，修正 §9 的 law 范围。共同 OwnTableLaw \(C_0=C_1\) 不推出它等于冻结评价 law F，也不使各臂部署修正自动为零或相消。§2–§8 的割线、残差、调用计数与 owner 源码结论不变。

## 1. 相对现有成果新增什么

通过 Git 取得项目已发布 V39 主报告的完整字节，对全文做关键词检索，并实际展开核对 §8.9、§8.52、§8.60。§8.9 已有单调收缩算子的残差界，§8.52 已有线性固定 law 的 occupancy / 性能差分恒等式，§8.60 已有连续 law、稳健 W 与安全动作合同。该已发布文本未出现 secant / 割线 / 混合后继构造。这个核对限于 pinned V39，不能声称搜索了所有未提交研究文件，也不主张数学优先权。

本补充给出有限 DAG 上不要求可微、也不要求全局收缩的精确局部割线分解；指出保存浮点值、混合向量定义域、零分母与原生事务接口所需的条件。它不重复已有线性 occupancy 推导，也不把后验分解包装成已解决的全局权重优化器。

来源：[V39 主报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/24e3135b80b1e82159fa55996d9be43cd14fd6b7/qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md)，该文件 Git blob e9ca7dfe689f014a3d74bc4a5a513605bac44e27。

## 2. 定义域与有限递推

设共同有限有向无环图有 n 个语义一致的状态，已给严格拓扑次序。状态 s 的唯一后继列表为 j_1,...,j_d，顺序在协议中固定。每条边均从较小 rank 指向较大 rank。令 H 为任一路径最多包含的状态数，则所有仅沿该图有非零项的严格三角矩阵的 H 次幂为零。

两个已固定的递归算子为

\[
V_s^i=F_s^i\bigl((V_j^i)_{j\in S(s)}\bigr),\qquad i=0,1.
\]

终端状态可视为零元函数，终端 reward / utility 的变化直接进入 F 的常数值。固定控制时，F 的变化可以只来自 law / utility；比较两个固定策略时，也可把各自已选动作并入 F 的身份。此处不在递推中重新取 max 或搜索动作。

每个 F 必须在本次所用的所有输入上有有限、确定的标量输出。F^1 在包含全部混合后继向量的公共矩形域上逐坐标单调不减，足以得到以下非负割线。只说“基线和候选两个端点有效”不够：非矩形定义域可能不包含中间混合向量，例如某些归一化约束流形。必须证明混合路径都有效，或改用另一个经过证明的路径。

重复 child ID 必须先规范成唯一坐标，让该状态的全部出现位置一起变化；若用逐边参数坐标，则分别记录贡献并在矩阵中按相同 child ID 求和。不得重复计算或漏掉其中一个出现位置。

## 3. 精确割线恒等式

写 \(\Delta_s=V_s^1-V_s^0\)，以及

\[
b_s=F_s^1(V^0_{S(s)})-F_s^0(V^0_{S(s)}).
\]

对每个状态按已冻结后继顺序定义混合向量：

\[
x_s^{(r)}
 =(V_{j_1}^1,\ldots,V_{j_r}^1,
   V_{j_{r+1}}^0,\ldots,V_{j_d}^0),\quad 0\le r\le d.
\]

所有混合点的函数必须是同一个新算子：

\[
y_s^{(r)}=F_s^1(x_s^{(r)}).
\]

不是交替调用 F^0 / F^1。定义

\[
K_{s,j_r}=
\begin{cases}
\dfrac{y_s^{(r)}-y_s^{(r-1)}}{\Delta_{j_r}},
 &\Delta_{j_r}\ne0,\\[6pt]
0,&\Delta_{j_r}=0.
\end{cases}
\]

若分母非零，单调性保证分子与分母同号或分子为零，因此 K 非负。若分母为零，两个实数输入向量相同，分子也必须为零，选 K=0 是一个确定的约定。K 的这个零值不是“真实导数等于零”的声明。

逐坐标望远镜求和给出

\[
F_s^1(V^1_{S(s)})-F_s^1(V^0_{S(s)})
 =\sum_j K_{sj}\Delta_j.
\]

加上 b_s，得到精确的有限维关系

\[
\Delta=b+K\Delta,\qquad
\Delta=N(K)b,\qquad
N(K)=I+K+\cdots+K^{H-1}.
\]

因为 K^H=0，这个求逆不需要极限、谱半径小于 1、可微性或连续性。有限点上存在跳变也不破坏代数恒等式；但仍必须有有限输出和相应单调性。所谓“无需可微”不意味着任意程序的输出或任意 NDU 实现自动满足这些条件。

## 4. 支配、严格改善与有符号归因

如果 b 逐状态非负，则 K 和 N(K) 都非负，故 \(\Delta\ge0\)。

对于指定根 r，严格改善的充分必要条件是：存在 b_s>0，且从 r 到 s 有一条所有 K 边权严格为正的路径。长度为零的路径允许 s=r。此“必要充分”是在 b 全非负、确切 K 与同一有限图的条件下成立。

对于固定非负根权重 \(\mu\)，设

\[
w^\top=\mu^\top N(K),\qquad
\mu^\top\Delta=\sum_s w_s b_s.
\]

允许部分 b_s 为负时，仍可按全部有符号贡献求和来证明总目标改善；单个正项或“多数状态改善”不能代替总和。当前线性归一化 law 中可用既有 occupancy 恒等式；一般非线性 K 的 w 只叫割线传播权重，不能称访问概率或期望访问次数。

改变坐标替换顺序通常改变 K、w 和逐项归因，但总和 \(\mu^\top\Delta\) 不变。这个分解不是唯一因果归因，不是 Shapley 值，也不意味着单独干预某个 b 项会保持其他 K 不变。K 依赖本次两个价值端点和算子，不能直接作为所有后续候选的固定灵敏度矩阵。

## 5. Lipschitz 包围与 H 倍界的正确条件

若在公共矩形域内有已证明的逐坐标界

\[
|F_s^1(z+te_j)-F_s^1(z)|\le L_{sj}|t|,
 \qquad L_{sj}\ge0,
\]

则本次 K 满足 \(0\le K\le L\)。L 沿同一 DAG，因此

\[
|\Delta|\le N(L)|b|,\qquad
N(L)=I+L+\cdots+L^{H-1}.
\]

证明先由 \(|\Delta|\le |b|+L|\Delta|\) 反复代入 H 次，最后的 L^H 项消失。可直接按逆拓扑计算

\[
D_s=|b_s|+\sum_j L_{sj}D_j,
\]

不必生成稠密逆矩阵。这里的复杂度是 O(n+E) 次域算术，不是对任意精度整数位复杂度、实际 wall time 或 HIA 已有算术容量的承诺。

不能无条件推出 \(H\max_s|b_s|\)。若已证明 L 的每行和不超过 \(\gamma\)，则有

\[
\|\Delta\|_\infty
 \le\left(\sum_{k=0}^{H-1}\gamma^k\right)\|b\|_\infty.
\]

\(\gamma=1\) 时才得到 H 倍界；\(\gamma>1\) 时可能放大。即使一个非线性算子本身是 1-Lipschitz 于无穷范数，按不同混合点形成的各坐标割线之和也不必小于 1。例如 F(x,y)=max(x,y)，从 (1,0) 按 x、y 顺序变到 (2,3)，两条割线分别为 1 和 1/3。该例只作解析反例，没有数值实验。

如果另有直接的节点无穷范数界

\[
|F_s^1(x)-F_s^1(y)|\le\gamma_s\|x-y\|_\infty,
\]

则可单独使用
\(D_s=|b_s|+\gamma_s\max_{j\in S(s)}D_j\) 的逆拓扑界；这条证明不依赖 K 的行和。当实际 utility 的 cash-translation 等结构可证明 \(\gamma_s=1\) 时，可以使用对应有限深度界，不能只凭“NDU”名称假定这一性质。

## 6. 保存浮点价值的残差不能省略

若保存值 \(\widetilde V^i\) 并不已经证明满足某个指定的精确算子，而是

\[
e_s^i=\widetilde V_s^i-F_s^i(\widetilde V^i_{S(s)}),
\]

那么同样的混合构造给出

\[
\widetilde\Delta
 =b+K\widetilde\Delta+e^1-e^0
 =N(K)(b+e^1-e^0).
\]

只有 e^0=e^1=0 时才可删去残差。仅 b≥0 不能支配一个带负残差差的保存值；非负性检查必须作用于完整 forcing \(b+e^1-e^0\)，或者使用覆盖残差传播的严格余量。

必须区分三种目标语义：

1. 精确有理 / 实数递归算子：需真正精确输出或经证明有效的区间证明。
2. 指定浮点程序的本次保存结果：如果完整算子调用、运算顺序和 profile 相同，所有有限返回字可视为 dyadic 数，按原字证明递推或明确残差。这证明的是该程序语义，不自动证明理想 exp / sigmoid / utility。
3. 理想值与实际浮点值的桥接：若两套算子的误差残差有界，并有各自 Lipschitz 传播界 \(D^0,D^1\)，则理想根改善的下界是保存根差减去 \(D_r^0+D_r^1\)。没有这些界，不把实际单点误差升格为全域证明。

对浮点程序还有一个零分母陷阱：+0 和 −0 是相同实数却有不同字节，某些程序能区分其符号。若 \(\widetilde\Delta_j=0\) 但替换该坐标后聚合器输出差非零，则不能设置 K=0 并继续。验收应拒绝该实数函数解释，或要求经过证明的零规范化；不能偷偷修改原输入位字。

全局单调性证明是事前保证 K 非负的充分条件。针对已完成的有限一对结果，也可直接精确验证每条割线的符号，从而得到仅对此 pair 的非负 K；后者必须标为“本次路径割线非负”，不能冒充全公共域或所有未来候选的单调性资格。

## 7. 原生验收接口：明确输入与证据层

建议一个独立、版本化的 SOURCE_ONLY 接口 hepta.ndu.finite_dag_secant.v1。它首先是验证器，不负责规划最优权重、不负责擅自调用模型，也不更改旧 artifact 的通过状态。

### 7.1 必需绑定

- 原 source / target 完整模型 SHA、完整头身份、artifact_id、owner、implementation、kernel / profile，以及原问题和协议 SHA。
- state schema / mask / 根列表、原始 DAG CSR 与严格 rank；重复 child 的规范化规则。
- 两套固定 policy 和 F^0 / F^1 的身份；固定 law 与 learned-law 必须分字段，不能只写一个模糊 belief 名称。
- V^0 / V^1 的完整原字与格式；每节点 F^0(V^0) 和 F^1 混合输出的完整 transcript，或已合格且逐字绑定的对应端点证据。
- 坐标顺序、公共域、数值语义、原字 / 有理 / 区间模式，以及残差是否确切为零。
- 目标是逐状态支配、指定根的非负 / 严格增益，还是仅误差包围；阈值和根权重预先冻结。
- 聚合器实际调用数量、已复用调用数量、整数位宽 / 节点 / 边 / 存储 / CPU / wall 上限；任何未知调用或溢出状态不能作为 0 或 pass。

SHA 和源码身份只能证明所核 bytes 的绑定，不能单独证明任意提交的数值确实来自那个算子。聚合器输出的来源资格、实际完成回执、算子数值正确性与本地代数验证是不同证据层。不能仅凭一个自报 passed 的 JSON 接受模型。

### 7.2 可避免浮点除法的检查

非零割线可用非负有理对 \(p/q\)、q>0 表示，精确核对

\[
q\,(y^{(r)}-y^{(r-1)})
 =p\,(\widetilde V_{j_r}^1-\widetilde V_{j_r}^0).
\]

不需要先以 FP64 除出 K，再用 tolerance 检查。也可以直接保留两个同号 dyadic 差值作为分子 / 分母。零分母必须伴随零分子。

如果目标只是本次逐状态支配，则无需形成有理路径乘积：检查所有局部恒等式、完整 forcing 非负、割线非负和 DAG 后，用逆拓扑归纳即可。严格根改善用非零分子边的布尔可达传播。原始 \(\Delta\) 的符号可再作独立精确一致性核验。

若要完整有符号路径归因或 Lipschitz 数值包围，则必须另外限定有理乘加的位宽与输出量。超过上限返回未完成及原前缀，不能截断分子 / 分母，也不能以浮点近似接替一个声称 exact 的门。这个一般有理模块尚未作为现有 HIA 能力资格通过。

### 7.3 调用成本

d_s 个唯一后继的全混合链有 d_s+1 个 F^1 点。若端点 F^0(V^0) 和 F^1(V^1) 已经有可复用的合格原件，则至多需要 E 个新的 F^1 混合调用；没有可复用端点时，总调用为 2n+E。输入字完全相同的重复点可以沿冻结规则复用，必须报告实际减少的调用数。

从现有完整 value vectors 得到一些代数差不需要重跑 Actor 或完整 DP，但补混合点仍是新的 utility / aggregator 数值工作，必须独立计数和准入。本次仅写合同，新增这些调用为零。

### 7.4 状态输出

应至少区分：CERTIFIED_PAIR_DOMINANCE、CERTIFIED_FIXED_ROOT_GAIN、BOUND_ONLY、REJECTED、UNQUALIFIED、INCOMPLETE_BUDGET / UNKNOWN。旧权重半径、量化、mask、first-legal、保护和真实来源门仍独立保留。此新证书不能抹去已有结构拒绝，也不能把仅在已曝光世界上的诊断当作新 holdout 通过。

## 8. 已有 HeptaRuntime owner 的真实接缝

独立读取 runtime commit 9b44effdde2fc586e5a385bd6a744210514f47da 的两份完整源：

- [weight_gzip_tools.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9b44effdde2fc586e5a385bd6a744210514f47da/src/mcp/weight_gzip_tools.rs)，Git blob a6e211eb31d573e77c1600609e966a555378163e。
- [weight_artifact_f64_gzip.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9b44effdde2fc586e5a385bd6a744210514f47da/src/mcp/weight_artifact_f64_gzip.rs)，Git blob 946e57b649ee478d0c3ed1fc288d3e9c52856cde。

已有 patch → subject → validate → inverse 路由。validate_owned 在 gate 拒绝或先前 validation.started 没有完成 gate 时，将状态视为失败；随后由固定 validation request digest 派生 inverse key，调用 restore_owned。operate 保存 native.intent；intent 存在而 return 缺失时禁止再次执行 native。这个失败闭合机制不是缺失的。

真正尚缺的是新的质量证书类型。AcceptanceGate 只有 HeadIdentity 和 SavedPolicyIdentity。前者只是完整头身份。后者硬绑定旧 13452 状态、33 世界、14 次 native call 和特定 execution key 的完整策略身份；它不接受新策略的 NDU/root 改善、同时 law 改变或本节的非线性割线证明。

Manifest / Operation 绑定 owner、implementation、kernel、source / target gzip 与 head、problem / protocol / request、generation / direction、parent_artifact_id 和 original_r3。现有 owner 原生编辑保持 B49 与非 Q 不变，属于 Q-only 合同，不是一个已经可写联合 Q/B 的通用接口。

现有 subject / validation outcome 也明确 source_modified=false、incumbent_pointer_modified=false、production_eligible=false。因此 inverse 生成的是精确恢复 artifact；不能把它描述为运行中生产策略指针已经自动回滚。

新增质量 consumer 应显式扩展一个受审版本的 gate / coordinator，复用现有 owner 事务和原件保留，但不借 HeadIdentity 或旧 SavedPolicyIdentity 的名字承载更强语义。实施还要处理版本事实：implementation() 的摘要含 owner 源文件；修改这些文件会改变 owner identity，旧 artifact 的 restore / validate 要求原 owner 匹配。必须保留历史 owner 版本，或预先定义明确的新旧版本交接，不能把放宽 identity 比较当作迁移方法。

## 9. 对联合 Q147/B49 编辑规划的具体含义

当前已审完整 Actor / evaluator 的三个 belief 概念不同：递归 mass、策略末层 p_theta、law posterior。固定 core / confusion / body 及同一 law 生成口径时，Q147 和 B49 只是最后 W2/b2 的四行；B49 改 p_theta 和两个 terminal 分数，不改 mass、forecast bank 或由这些固定参数定义的 OwnTableLaw。因此两臂的 own-law 可以满足 \(C_0=C_1=C\)。这只表示没有由 Q/B 引入的 own-law 参数变更，不能推出 C 与实验共同冻结的父 law F 相同。部署与冻结 F 是否一致，必须独立资格确认。同 F 对照中没有新增 law 参数项；不能据此将部署相对于 F 的修正归零，也不能把头修复称作 filter / First-Passage / Reset 修复。

具体地，令 \(V_i^F\) 是第 i 个固定策略在冻结 F 下的价值，\(T_{i,L}\) 是该策略与 law L 的 Bellman / utility 算子。即使 \(C_0=C_1=C\)，仍可能有

\[
E_i=(T_{i,C}-T_{i,F})V_i^F\ne0.
\]

E_i 还依赖策略 i 及其基准价值 \(V_i^F\)，所以两臂的修正不必相同，更不必相消。在线性有限 DAG 中，

\[
V_i^C-V_i^F=N(P_{i,C})E_i,
\]

从而

\[
V_1^C-V_0^C
=(V_1^F-V_0^F)
 +N(P_{1,C})E_1-N(P_{0,C})E_0.
\]

共同 C 不等于共同策略转移矩阵：\(P_{1,C}\) 与 \(P_{0,C}\) 也可能不同。非线性情形要分别使用各臂部署比较的相应割线传播，不能假定是同一个 K。只证明 F 下改善时，结果的 scope 就必须留在 F；若要声称 C 下改善，应另行验证完整部署修正、经证明有效的修正界，或 C=F 的确切合同。

一个纯解析的一步例子说明此区别：Call 的 payoff 是事件指示，Put 是其补事件指示。冻结 F 的事件概率为 2/5，共同部署 C 的概率为 9/10。基线选择 Call，候选选择 Put，则 F 下差为 1/5，C 下差为 −4/5；对应 \(E_0=1/2,E_1=-1/2\)。没有任何 Q/B 引入的 law 变更，两臂相对 F 的修正仍然不能抵消。该例不是 Hepta 实际数据或新实验。

对固定状态表示 h_s，三个 Q 分数对 Q147 仿射，B logit 对 B49 仿射。理想 sigmoid 下 terminal 分数是相反的 tanh(g_s/2)，实际程序仍须保留原 clip / exp / division 与两条 terminal 的各自运算顺序，不把实数恒等式当作 FP 位同。

权重到动作的 first-legal argmax 具有离散分支。给定完整动作策略时，固定 law 的根值不随同一动作 cell 内的 Q/B 分数连续变化；其收益取决于实际跨过哪些动作边界。收益分解可以帮助挑选与根有关的变化，而不是奖励大量不可达状态的分类正确率。

但下列困难仍存在：

- 一个共享参数向量必须同时实现所有被选择的状态动作；有利的状态策略不自动能由现有表示线性头实现。
- Q 与 tanh(B) 的联合排序通常是非线性；安全动作集合的选择是析取。固定 B、固定一个动作分支或已证明的内近似，可得到局部凸子问题，不是整个联合问题的全局凸化。
- 新策略的 occupancy 或非线性 K 依赖这个新策略 / 新值。不能固定旧权重后把有符号净收益公式当成独立的线性 objective 来宣称全局最优。
- 原 R4 必须使用同一完整 196 参数与正确中心，包括 bias 和 Q/B 共同占用；不能把两组独立预算加在一起扩大原球。owner 的 source-centered step 与研究的 parent-centered R4 是不同门。
- 存储 RN32、实际 lift、first-legal 开闭不等式和 actual profile 都必须单独验证。理想可行点或 inner posterior 不等于实际动作 / NDU 通过。

可以比逐状态 b≥0 更灵活的未来合同是：在已经固定的根目标下允许少量负局部贡献，但精确证明全部有符号加权和和独立安全门都通过。它需要在规划前明确新质量目标，不能在看到已有候选失败后追认旧保护门。可将规划器和验证器分离：规划器只提出一个候选；验证器检查该候选的完整动作、固定 law / utility 与根目标，并沿 owner 事务保留失败及恢复 artifact。解析分解负责可审计的验收，不自动保证找到最优修改。

未来若改 core / confusion / 状态 law，局部 forcing 可按共同基线价值分成“旧 law 下换策略”与“同新策略下换 law”两项。把它们相加后才能进入上述 K 传播；分解顺序改变归因，不改变总变化。候选自己的 learned law 给自己更高价值，并不等于外部真实环境改善。固定外部评价 law 或经过验证的 uncertainty 合同必须单独成立。

## 10. Reset、状态变化与可执行边界

如果 Reset 仍严格减少剩余时域 / budget，并已把这些变量纳入状态，DAG 证明可以继续适用。若 Reset 形成真实有向环，K^H=0 不再成立；需要另证传递性、适当谱半径或 contraction。即使某一对值的 K 满足谱半径小于 1，也不自动证明整个非线性程序所有 fixed point 唯一。

改变状态表示如果只影响同一语义状态上的动作读出，可继续固定图。若改变状态集合、起点、路径、终端语义或 law 的状态解释，则必须提供语义映射和边 / reward 一致性证明；简单按数组位置对齐或补零不能替代这个条件。

本补充关闭的是理论与接口边界的歧义。尚未执行该非线性聚合器证书，也没有新联合 Q/B 候选、编译、模型质量结果或生产部署。