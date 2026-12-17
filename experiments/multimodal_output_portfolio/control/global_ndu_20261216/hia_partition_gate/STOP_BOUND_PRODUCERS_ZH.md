# 从生成控制模型产生全 continuation 的 STOP 判定界

## 1. 本补遗闭合哪一层接口

已有 HIA Core 接受 STOP partition 上界与全部合法 continuation 的共同下界；外向量化器只保持这些界的方向。本补遗给出可构造这些输入的 producer，重点是当前 caption→image-feature 的 FINISH/CONTINUE 结构。没有执行模型、抽样、oracle 或 HIA；下列数值是解析例子，不能当成自然任务结果。

本次实际读取了仓内 [Merton 高斯特例](../../merton_gaussian_ce/README.md)、[轨迹 CE 展平](../../trajectory_ce_flattening/README.md)、[partition utility API](../../trajectory_partition/partition_utility.py)、[自然 policy-only 目标](../../finish_hazard_reference/NATURAL_POLICY_TRAINING_ZH.md) 和固定 MUNI field 源。新增内容是全后续类 bound 的构造与成本/信息约束，不重证一般 Bellman 或重新定义 NDU。

这里固定一个当前 root、模型、外部质量、风险参数 \(\eta>0\) 和可行控制合同，比较
\[
 Z_\pi=E[e^{-\eta R_\pi}\mid\mathcal H],\qquad
 C_\pi=-\log Z_\pi/\eta .
\]
成本已经含在完整净回报 \(R_\pi\) 中。所有合法完整 continuation 都先 refinement，之后允许继续、STOP 和强制终止。STOP 的严格正有限 partition 记为 \(Z_0\)。一般非线性递归 NDU 不自动具有这个 partition 接口；有折扣时沿用匹配日程 \(\eta_{k+1}=\beta_k\eta_k\)，或者直接声明同一根的折扣总回报。

## 2. 先固定信息与实际剩余预算

当前自然 caption 合同中，caption context、显式初始噪声、当前已算 state、时间和预算可见；冻结 field 在这些输入固定后没有新的世界噪声。剩下的随机性仅来自 hazard 动作。目标图像、target norm、gallery labels、未来 FINISH quality 不可输入部署控制器。只有训练 loss 或独立 scorer 可以读取 target。

因此“先算真实 STOP alignment，再决定停止”不是当前部署接口。下面区分：

- 若外部质量已合法可观测，可直接构造净回报区间；
- caption target 不可见时，用对**所有可能 target**成立的几何差界；
- 若模型有未揭示随机未来，用完整世界的乐观包络及其合法统计界，不能沿用已实现世界的最优终点。

producer 的 field、feature、评分、区间算术、查表、HIA 调用和复制工作必须有自己的账本。调用 gate 前先支付这些工作，并按当前缓存及剩余预算重新确定完整可行类。这里的策略类实现同一个声明的调用/计费合同；跳过神经 policy 的廉价控制算法若有不同费用，必须作为另一个合同重新纳入比较。已算、可复用的 future field/output 成为共同沉没成本后，不能继续把它计成 continuation 独有的未来费用。

同样，完整 offline bank 并不免费提供部署 oracle；其计算成本必须保留。若只保留经准入的状态索引标量界、部署仍需生成输出，应明确索引覆盖、保留对象和真正的调用合同。本补遗不声称证明过的动作支配关系自动带来端到端算力收益。

## 3. Producer A：有界质量与必须支付的费用

设所有 continuation 的终端质量 \(Q_\pi\le q_{\max}\)，还须支付的总费用 \(C_\pi\ge c_{\min}\)。若合法渠道给出 STOP 质量下界 \(Q_0\ge q_{0,-}\) 及费用上界 \(C_0\le c_{0,+}\)，则
\[
 U_0=e^{-\eta(q_{0,-}-c_{0,+})},\qquad
 L_{\rm cont}=e^{-\eta(q_{\max}-c_{\min})}                 \tag{1}
\]
分别是所需上/下界。理由是 \(R_0\ge q_{0,-}-c_{0,+}\)、\(R_\pi\le q_{\max}-c_{\min}\)，负指数反转不等号，再取期望。

若 \(c_{\min}-c_{0,+}\ge q_{\max}-q_{0,-}\)，就能判 STOP。所有字段必须覆盖完整后续程序的费用，包括最终真实 emission，不能只计下一步成本。

对当前隐藏 target 的 cosine 任务，仅知道 \(0\le Q_0,Q_\pi\le1\)，便只能取 \(q_{0,-}=0\)。如果额外必付费用小于1，这个 producer 通常不能判定；不能把平均历史分数填成当前样本的确定下界。它仍可作为未展开 suffix 的保守叶界。

## 4. Producer B：固定世界下完整 FINISH 前缀集合

当前固定 field/context/world 下，CONTINUE 只有一条前缀链。合法终点为 \(j=0,\ldots,K\)，其中0表示现在 FINISH，\(j\ge1\)为 refinement-first。每个终点包括实际完成到 \(u=1\)、输出变换、此前每次 policy/field 的正确费用。令其确定净回报为 \(r_j\)。

任意合法随机停止策略产生概率 \(p_j\ge0,\sum p_j=1\)，故
\[
 Z_\pi=\sum_j p_j e^{-\eta r_j}.
\]
对 continuation 子类，和式只含 \(j\ge1\)。因此，若取得同时有效的 \(r_j\in[\ell_j,u_j]\)，
\[
 U_0=e^{-\eta\ell_0},\qquad
 L_{\rm cont}=\min_{1\le j\le K}e^{-\eta u_j}.             \tag{2}
\]
这覆盖所有允许的历史策略，包括共享神经策略的任意子类；不要求其可以表达纯确定终点。这里的下界可以来自更大的完整停止类，因此失败判定不证明受限神经类中存在更好策略。

若只展开部分终点，必须为每个未展开 suffix group 提供统一净回报上界，再把所有已展开/未展开组的指数下界一起取最小值。遗漏一个便宜动作、一个强制终点或一个预算边界就失去全类覆盖。完整类别可由冻结拓扑机械枚举，不是从有限抽样的几个未来推广得到。

若 future field、encoder、decoder、context 或质量模型还会改变，或者允许新的 modality/refinement 动作，原单链终点集合不再自动完整，需要新的树/状态 DP 或全域后缀包络。

## 5. Producer C：不看 target 的相对几何界

设外部质量严格固定为
\[
 Q(y,t)=\tfrac12\{1+\langle \bar y,\bar t\rangle\},
 \quad \bar y=y/\|y\|_2,\quad \bar t=t/\|t\|_2 ,
\]
所有讨论的 raw 输出及 target 非零。零 norm/非法输出必须按事前固定失败合同处理，不能跳过。

对任何未知 target，Cauchy–Schwarz 给出
\[
 Q(y_j,t)-Q(y_0,t)
 \le d_j:=\tfrac12\|\bar y_j-\bar y_0\|_2\le1.            \tag{3}
\]
如果完整费用差的合法下界为 \(C_j-C_0\ge a_j\)，取所有合法 suffix 的
\[
 m=\inf_{j\ge1}(a_j-d_j).                              \tag{4}
\]
则 \(R_j-R_0\le-m\) 对每个 target、每个终点成立。每条停止轨迹均满足
\[
 e^{-\eta R_\pi}\ge e^{\eta m}e^{-\eta R_0};
 \qquad Z_\pi\ge e^{\eta m} Z_0.                       \tag{5}
\]
这个论证也允许 target 在当前信息下随机；不必读取它或拟合其分布。若还有其他随机未来，(4)必须对它们逐世界统一成立，或改用第8节的条件积分；不能仅把平均距离代入。

### 正确的同-root 归一化

对所有候选用共同正尺度 \(1/Z_0\)，定义 \(\widetilde Z_\pi=Z_\pi/Z_0\)。这不改变当前 root 的 branch 排序，并给出
\[
 \widetilde Z_0=1,\qquad
 \widetilde Z_\pi\ge e^{\eta m}\ge
 L_{\rm rel}:=\max(0,1+\eta m).                        \tag{6}
\]
因此无需数值计算未知的 \(Z_0\)，便可提供**归一化目标**的 \(U=1,L=L_{\rm rel}\)。尤其 \(m\ge0\) 时可用 \(L=1\)；取 \(\Delta=1/n\) 使 STOP 上界在公共整数格点上，不因量化丢失这个相等判定。

producer record 必须明确 normalization=by-true-STOP-partition，并绑定证明条件。不能把1记录成原未缩放 \(Z_0\) 的估计；也不能把这个依 root 的正尺度用于跨 prompt 平均训练目标。它只服务同一 root 上的比较，不能以它规避 joint-root 与平均 conditional CE 的区别。

### 用 raw-output 半径代替完整 bank

对非零向量 \(a,b\)，分别交换分母作三角不等式可得
\[
 \left\|\frac a{\|a\|}-\frac b{\|b\|}\right\|
 \le \frac{2\|a-b\|}{\max(\|a\|,\|b\|)} .
\]
若已证明全部合法后缀 \(\|y_j-y_0\|\le D\) 且 \(\|y_0\|>0\)，则
\[
 d_j\le d_{\max}:=\min(1,D/\|y_0\|).                  \tag{7}
\]
半径界本身不保证 \(y_j\ne0\)。\(D<\|y_0\|\) 是充分条件；否则需要另外证明每个输出非零或纳入固定失败收益。只要完整额外费用统一下界 \(a_{\min}\ge d_{\max}\)，就能用(6)判 STOP。

这里没有虚构当前 MUNI 已具有有用的 D。全域网络界可能很松，以致 \(d_{\max}=1\)，而必付费用不足，此时应返回不能判定。

## 6. 固定 MUNI 架构给出的可计算半径路线

已读冻结 MLPFlowDenoiser 的 final layer：无 affine 的 LayerNorm（epsilon=1e-6），经固定 context/time 的 shift、scale 调制，再过线性输出。对 hidden width h，在实数网络中
\[
 \|\operatorname{LN}(x)\|_2\le\sqrt h
\]
对所有 x 成立。因此不论内部 residual state 多大，只要从固定权重与当前 context 给出每个时刻
\(|{\rm shift}_i|\le A_i,\ |{\rm scale}_i|\le B_i\)，就有每坐标全域 field 界
\[
 |v_r|\le\sum_i |W_{ri}|\{(1+B_i)\sqrt h+A_i\}+|b_r|. \tag{8}
\]

这些 conditioning 界可以从已绑定 state-dict 用绝对值矩阵乘法构造：sin/cos timestep embedding 的每坐标有界，固定 label/context 支路有界；SiLU 满足 \(|{\rm SiLU}(x)|\le|x|\)，线性层用绝对值行和传播。没有把 sampled derivative 或当前一个点的梯度当全域界。

conditional/unconditional 分开得到 \(V^c,V^u\) 后，CFG4 的系数为4和−3，故可取 \(V=4V^c+3V^u\)。它覆盖同一冻结 context 下所有 raw state 和剩余时刻，不需要再读取 target。权重/condition 的区间以及计算这些量的真实成本仍须固定并记录。这里要求有限的冻结权重、eval 模式和完整确定 field；dropout、在线权重更新或尚未覆盖的新增条件分支不属于这个界。

现在令当前时刻 u、剩余长度 T=1−u、下一段长度 h0；当前 v0 已合法付费。对任意后续 FINISH 点 j≥1，Euler 展开给
\[
 z_j^{\rm finish}-z_0^{\rm finish}
 =\sum_{i=1}^{j-1}h_i(v_i-v_0)+(1-u_j)(v_j-v_0).
\]
右侧非负系数之和为 T−h0。若 image std 的坐标为 s_r>0，反标准化 mean 抵消，从(8)得到
\[
 |(y_j-y_0)_r|\le s_r(T-h_0)(V_r+|(v_0)_r|),\quad
 D:=\left[\sum_r s_r^2(T-h_0)^2(V_r+|(v_0)_r|)^2\right]^{1/2}. \tag{9}
\]
这里 T、h0 与 grid 相同，非任意外推距离；到末段 T=h0 时已由结构强制 FINISH。

(8)–(9)是固定实数网络/Euler 的构造公式，不是已经执行的 MUNI bound evaluator。实际 F32 field、时间 embedding、范数和矩阵计算必须再加经证明的数值包络；严格 F32 flags、finite 检查和重复执行一致都不自动给出误差界。模型/law 改变后也必须重建或扩大包络。

这条路线可避免把整个 bank 作为免费 lookahead，但先付当前 field 再用 v0 会改变原来“先policy、后field”的信息时点。需要独立的 paid-cache/预算准入；不能直接宣称原冻结 hazard 已支持这些新增特征或控制顺序。

## 7. 模型、数值与折扣误差怎样入界

如果使用近似输出 \(\widehat y_j\)，且对整个声明后缀同时有
\(\|y_j-\widehat y_j\|\le\epsilon_j\)、两者 norm 至少为 \(\rho_j>0\)，则由(7)的归一化不等式，
\[
 d_j\le \tfrac12\|\overline{\widehat y_j}-\overline{\widehat y_0}\|
          +\epsilon_j/\rho_j+\epsilon_0/\rho_0 .
\]
可再截于已知的1。若固定评分数值实现相对数学 cosine 的误差分别为 e_j、e_0，则质量差界另加 e_j+e_0；费用差用下界 \(\underline C_j-\overline C_0\)。共同已付费用应精确抵消，不应通过无关区间重复放大或漏记。区间必须真正包含原对象；普通 F64 算术不自动向外舍入。

对固定折扣、根相对权重 \(\gamma_0=1,\gamma_j>0\)，完整收益写为 \(\gamma_jQ_j-C_j\)。target-independent 质量增益的锐球面上界改为
\[
 d_j^\gamma
 =\tfrac12\{\gamma_j-1+\|\gamma_j\bar y_j-\bar y_0\|\}.
\]
若 \(0<\gamma_j\le1\)，也可保守用 \(d_j^\gamma\le\gamma_j d_j\)。所有已折扣费用必须重新计算；晚付 decoder fee 的折扣可能让净费用差降低，不能假定“多走一步”必定增加折扣后总成本。学习 discount 或采用真实 wall-time discount 需要新的合同。

对有界未来 reward 的 law 模型误差，可另用已核的 TV/CE kernel 界或直接 partition 幅宽×TV扩大区间；必须针对完整 reward/observation 相关 law，而不是只比较下一状态均值。未证明的 neural critic 误差不能设成0。

## 8. 随机未来：全类可采样下界是乐观包络

若完整 continuation 的潜在结果可在同一个合法世界 W 上耦合，令全部 refinement-first 合法终点集合为 J(W)，要求每个世界该集合非空；若没有可行 continuation，交给预算强制终止分支而不计算空集最小值。相同固定环境的潜在结果必须同时覆盖所有合法动作历史，实际策略仅能使用它到当时已可观察的信息。定义
\[
 A(W)=e^{-\eta R_0(W)},\qquad
 B(W)=\min_{j\in J(W)}e^{-\eta R_j(W)} .
\]
对任何非预见策略，实际终点属于该集合，因此
\[
 Z_\pi\ge E B(W).                                    \tag{10}
\]
这一下界甚至放宽到知道整个未来的选择器，故可保守覆盖全部实际策略。它可能松，但没有只给某一个 rollout policy 下界。完整世界内部允许相关；世界之间的 IID、可行类与模型必须固定。

不能换成 \(\min_j E e^{-\eta R_j}\)。反例：两个世界各1/2，两个合法后缀的指数值分别为(1,4)与(4,1)；世界在两个后缀选择前可见。每个固定终点的平均为5/2，但合法适应策略达到1。STOP partition 为2时，错误的5/2下界会误判STOP；正确的乐观包络为1，保留不能判定。

若所有相关指数值均处于事前固定 \([a,b]\)、a>0，对 M 个 fresh IID 完整世界，设
\[
 r_M=(b-a)\sqrt{\log(2/\delta)/(2M)} .
\]
在概率至少 \(1-\delta\) 的同一事件上，计入均值计算向外数值误差 e_A、e_B，
\[
 U_0=\min(b,\overline A+r_M+e_A),\qquad
 L_{\rm cont}=\max(a,\overline B-r_M-e_B)              \tag{11}
\]
有效。A/B 可共用世界且相关；Hoeffding 只要求各边跨世界 IID。共同随机数不自动降低差值方差。

(10)使单个 envelope 的置信事件覆盖全部策略，不需逐策略枚举置信区间；代价是必须真实覆盖每个世界内的所有 suffix 或为未展开部分提供保守 bound。多动作生成树可能昂贵，不能声称总计算成本仍是单链。模型、bound选择或训练若使用同一批评估样本，需预先联合覆盖/新鲜批次；多 root/顺序查询另分配 alpha，不能把一条路径的几个 query 当全域保证。

当前 caption 部署没有可读取真实 target 的质量 oracle，因此(11)不是已经可运行的在线 alignment producer。只有任务允许的模拟器、固定外部评分或合法独立校准数据才能支持其统计含义；不得读取 heldout target后将结果反馈成部署信息。

## 9. 两个明确的 HIA 输入实例

以下是固定有限控制模型的解析示例，向量可补零嵌入768维；不是观测到的 MUNI 输出，也未运行新试验。完整 continuation 集只有一个后续 FINISH 点，故覆盖其所有随机化策略。共同 producer/decision 成本已经支付，以下费用差是**仍真实需要支付的净差**，不是已缓存 future field 的虚构费用。

取
\[
 \bar y_0=(1,0),\quad
 \bar y_1=(119/169,120/169),\quad \eta=3.
\]
两者为单位向量，\(\|\bar y_1-\bar y_0\|=10/13\)，所以 d=5/13。

| 情形 | 额外费用 a | margin m=a−d | 归一化 U | 保守 L=1+3m | 单位 \(\Delta\) | 整数 u,l |
|---|---:|---:|---:|---:|---:|---:|
| 可判定 | 2/5 | 1/65 | 1 | 68/65 | 1/65 | 65,68 |
| 不能判定 | 1/5 | −12/65 | 1 | 29/65 | 1/65 | 65,29 |

若已支付 gate/producer 后的合法预算输入为 remaining=5、reserve=3、min_refine_cost=2，六元组分别为(5,3,2,65,68,1)与(5,3,2,65,29,1)。按照冻结 HIA Core，第一个返回 code3，第二个返回 code4；这是精确整数推导，不是 native 执行回执。

第二例确实不能普遍加强为STOP：取不可向部署控制器泄漏的单位 target \(t=(-5/13,12/13)\)，则 \(Q_0=4/13,Q_1=9/13\)，continuation 的净收益增量为12/65>0。反向 target 则偏好STOP。相同可见输出与费用不能从未知target中杜撰更强结论。

如果为算这些向量已付费并缓存了所有后续输出，就必须用缓存后的新费用差重算本表；原额外费用可能已变为0，原code3前提随之消失。

## 10. Merton 特例提供另一种独立 producer

仓内已经证明固定条件 Gaussian、仿射增量和二次成本的 CE 公式。要把它变成此处的相对 STOP producer，还须限定：当前先选一个 \(\alpha\)，随后不再观察新噪声自适应修改它；STOP 基线回报已知确定，或与增量条件独立。此时 refinement 相对 STOP 的 CE 增量是
\[
 q(\alpha)=a^\top\alpha-\tfrac12\alpha^\top H\alpha-c_0,\qquad H\succ0 .
\]
若 \((R_0,\varepsilon)\) 共同 Gaussian 且相关，也可保留这个形式，但线性系数必须含 \(-\eta\operatorname{Cov}(\varepsilon,R_0)\)；不能只使用孤立增量的均值。\(H\) 含二次成本曲率及 \(\eta\Sigma\)。因此在这个一次决策模型的任意约束可行域上，都有可计算的全域上界
\[
 \sup_\alpha q(\alpha)\le\tfrac12 a^\top H^{-1}a-c_0 .
\]
若验证了 \(H\succeq\lambda I,\|a\|\le A\)，可进一步保守用 \(A^2/(2\lambda)-c_0\)。上界非正即可构造相对 STOP 的 partition lower≥1，覆盖该明确一次决策 Gaussian 控制类及独立于未来噪声的动作随机化。多阶段自适应控制必须另作完整 Bellman 上界，不能把这个静态 QP 值当其全局上界。参数不确定性必须统一扩大 A、降低lambda、降低必付成本；不能把一个局部优化返回值当全局上界。

这只是使用已证特例产生全控制上界的方法，没有证明 MUNI/Hepta reset 为 Gaussian。仓内同均值/同协方差反例已经说明均值协方差拟合不足；Gaussian reward 无界，不能直接套有界幅宽的TV/Hoeffding条款。若 Gaussian 仅近似，需要另有整个可行域的 log-Laplace 或其他合法模型误差界。

## 11. 可实现顺序与保留的边界

优先交付的 producer 应携带：固定模型/state/context/scorer/费用/root风险身份、完整终点或后缀覆盖、实际支付与缓存账本、原或STOP归一化partition标记、数值/模型/统计误差及共同量化单位。满足(1)、(2)、(6)或(11)中的一种明确合同后，才将 bounds_valid 置1；不能仅因浮点估计看起来有利而置1。

下一具体实现可以先做目标无关的有限几何/半径 producer，用精确有理数或向外 norm 包络验证(3)–(9)，并在独立工程 gate 中核费用重算及所有 suffix 覆盖。是否能给真实 MUNI 产生非空洞界、是否能节省端到端资源，仍需真实权重、数值包络和付费执行证据。本文没有启动这些工作，也没有修改已冻结自然模型或 hazard 源。

### 已实际读取的来源身份

- Merton README：112474fdc86faf6c32a3117ed73adcb8028a8401。
- 轨迹 CE README：a11c8b896cd9b871b0ac752da498f3a912851dae；partition API：a30362c156377ba8538e813210a15735d5bf9fc8。
- 自然训练补遗：cd0a2bad6e4f022cbda34831284cea8455c5c8a3；NDU scope：da7f8776dbcb2ce75bbb576e074f0286c6e9e048。
- MUNI MLP field：78250faa1392b28dc4f49c034592a083459ddccb；conditioning/modulate 原件：493b1dfc93b63dae8d1232e79aaac3177430a743；FlowSampler：1a159225ca2c8322f024a24d00e5d55afc52e662，均来自上游581bcab7921f2046342c294dc4559c806d5e301c。
- 冻结预算拓扑：a98a8f811ffd4295b7ae9dc4b674e40a09a74356；原HIA Core：69956ca8e2aaa30c5acadc5a95624edf33f84bed。
