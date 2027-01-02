# HCSN 森林图共享资源预算：解析消息、反馈与执行合同

日期：2027-01-02。本文为有限完整计数支持、森林费用图和一个全局共享整数资源预算给出可独立核对的理论与实现合同。规范实现仅为 [`budget_messages.py`](../../../tools/hcsn/stateful_linear_operator_20261231_r19/budget_messages.py) 与 [`forest_budget_feedback.py`](../../../tools/hcsn/stateful_linear_operator_20261231_r19/forest_budget_feedback.py)；物理核、费用准备和边界语义继续引用原实现。本文不登记任何新的正式试验通过数，运行资格须绑定实际执行的源码与原始结果。

## 1. 继承关系与新增范围

审计的固定基线是 `TrillionniumFoundation/hepta-private-ci@27944c924debe7f03289d15b506e1bbffbb9ceaf`。以下原结果已存在，本次不重新计为理论首创：

| 基线原件 | 已有结论 | 本次使用方式 |
| --- | --- | --- |
| [解析熵控制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/27944c924debe7f03289d15b506e1bbffbb9ceaf/tools/hcsn/stateful_linear_operator_20261231_r19/entropy_control_20270101/THEORY_ZH.md) | 噪声与费用匹配、正配分函数、Gibbs 路径律可达性、精确同目标差、首达与 reset 粘合 | 保留原活动扩散和确定年龄，不另造控制器 |
| [共享事件预算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/27944c924debe7f03289d15b506e1bbffbb9ceaf/research/hcsn_fbsde_review_20261231/shared_event_budget_20270101/THEORY_ZH.md) | 二元事件的解析对偶、原目标增量、资源轴树消息的理论；当时明确森林实现尚无预算维 | 填补其登记的森林预算实现缺口 |
| [固定预算反馈](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/27944c924debe7f03289d15b506e1bbffbb9ceaf/research/hcsn_fbsde_review_20261231/shared_budget_feedback_20270101/THEORY_ZH.md) | 固定绝对终点与根对偶、条件风险鞅、完整历史、尾 CDF 导数 | 将完整联合枚举换成精确森林资源消元 |
| [参数编辑与率控制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/27944c924debe7f03289d15b506e1bbffbb9ceaf/tools/hcsn/stateful_linear_operator_20261231_r19/rate_edit_20270101/PARAMETER_EDIT_AND_RATE_CONTROL_ZH.md) | 费用响应、识别与方差/协方差关系 | 不重复创建参数编辑主干 |
| [部分观察](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/27944c924debe7f03289d15b506e1bbffbb9ceaf/research/hcsn_fbsde_review_20261231/partial_observation_20270101/THEORY_ZH.md) | 观察模型、可实施信息及条件律限制 | 本文不把全状态反馈自动升级成部分观察控制 |

森林消元和相对熵本身均是已有数学工具。本次新增工程范围是：把一个全局资源轴接入原森林耦合费用层，保留完整计数与两种历史，提供同一固定根问题的条件反馈及可检查的数值、工作预算合同。它不证明一般非线性全耦合 FBSDE 全局可解，也不证明 HCSN 全任务能力全面提升。

## 2. 完整条件问题与两本历史账

固定原绝对终点 \(T_*\)、温度 \(\lambda>0\)、当前充分状态、共同终值 \(g_0\)、原物理模型及信息滤过。相位为活动位置或物理不应年龄；各节点未来新增事件数为 \(M_i\in S_i=\{0,\ldots,K_i\}\)。\(p_i(k)\) 是原被动物理核给出的条件计数质量，满足非负性与单位总质量。此处要求在当前完整状态下，各节点被动未来律按原独立噪声模型分解；额外共同噪声或未纳入的动力学耦合不能直接沿用这一乘积形式。

费用图 \(G=(I,E)\) 是森林。令 \(n_i^{\rm root}\) 为根问题已有费用历史，\(a_i\) 为根时刻之后实际新增事件数，则当前费用历史为

\[
n_i=n_i^{\rm root}+a_i.
\]

原费用势及剩余费用为

\[
F(n)=\sum_i\kappa_i n_i+\sum_{(i,j)\in E}J_{ij}n_i n_j,
\qquad
\Delta C(m;n)=F(n+m)-F(n).
\]

因此

\[
\Delta C(m;n)=\sum_i\bar\kappa_i m_i+
\sum_{(i,j)\in E}J_{ij}m_i m_j,
\qquad
\bar\kappa_i=\kappa_i+\sum_{j:(i,j)\in E}J_{ij}n_j. \tag{2.1}
\]

已支付的 \(F(n)\) 不再次计入未来费用。配对系数可以为负；有限完整支持使费用有确定上下界。费用准备唯一引用 [`count_potential.py`](../../../tools/hcsn/stateful_linear_operator_20261231_r19/count_potential.py)，不在研究目录复制实现。

资源历史是另一本真实账：

\[
b_t=\mathrm{resource\_initial}+\sum_i w_i a_i,
\qquad
A=\left\{b_t+\sum_iw_iM_i>B\right\}, \tag{2.2}
\]

其中 \(w_i\) 为非负整数，\(B\) 为原资源预算。`resource_initial` **不是** `CountPotential` 的历史，也不能擅自设成 \(\sum_iw_i n_i^{\rm root}\)。两者可以在某个具体业务合同中恰好相等，但接口本身不作此假设。严格大于号表示恰好耗尽预算仍安全。

定义非归一化完整权重

\[
W(m)=\prod_i p_i(m_i)e^{-\bar\kappa_i m_i/\lambda}
       \prod_{(i,j)\in E}e^{-J_{ij}m_im_j/\lambda}. \tag{2.3}
\]

所有计数上界来自原有限时域、正不应期和当前完整状态。不得根据采样最大值缩小支持，不得因某个质量很小便删掉该计数层。结构性零质量可以不参与数值求和，但对应原计数轴和求导所需 cavity 仍须保留。

## 3. gcd 压缩与吸收溢出槽的精确性

令剩余预算 \(R_b=B-b_t\)。先处理两个退化模式：

- \(R_b<0\)：所有未来路径已越界，固定罚项是共同常数。
- \(\sum_iw_iK_i^{\rm eff}\le R_b\)：完整未来支持上越界不可能；\(K_i^{\rm eff}\) 只能由原物理支持严格确定。

其余为混合模式。令 \(d_r=\gcd\{w_i:w_i>0\}\)、\(v_i=w_i/d_r\)、\(b=\lfloor R_b/d_r\rfloor\)。全部权重为零时直接使用前述退化判定；代码为保持元数据完整将 gcd 记成 1。

因为未来资源属于 \(d_r\) 的整数格，

\[
\sum_iw_i m_i>R_b
\iff \sum_i v_i m_i>\lfloor R_b/d_r\rfloor. \tag{3.1}
\]

剩余预算无需整除 gcd。使用所有正权重的 gcd，即使某个节点当下只能产生零事件，仍是正确压缩，最多没有达到最紧压缩。

资源槽为 \(0,1,\ldots,b,b+1\)，末槽表示吸收溢出。定义

\[
\operatorname{cap}(r)=\min(r,b+1),\qquad
(f\star g)_k=\sum_{r,s:\operatorname{cap}(r+s)=k}f_rg_s.
\]

对非负整数 \(r,s\)，

\[
\operatorname{cap}(\operatorname{cap}(r)+s)
=\operatorname{cap}(r+s). \tag{3.2}
\]

因此饱和卷积结合、交换并对加法分配，其单位为槽 0 的单位质量。无论先合并哪一部分子树，最终安全/越界分组相同。进入溢出槽后仍要累加之后所有事件的概率和费用，不能提前停止。

该压缩**仅聚合资源坐标**。原节点计数 \(m_i\) 继续用于 \(J_{ij}m_im_j\) 与历史交叉费用。若把两个溢出的节点计数也合并，会丢失边势而改变分布。若允许负资源，后续负增量可能把溢出状态拉回安全区，式 (3.2) 的吸收语义失效；当前入口必须拒绝负权重。

## 4. 树消息与多分量共享预算

记 \(\phi_i(m)=p_i(m)e^{-\bar\kappa_i m/\lambda}\)、\(\psi_{ij}(m_i,m_j)=e^{-J_{ij}m_im_j/\lambda}\)。删除边 \((i,j)\) 后，含 \(i\) 的子树为 \(T_{i\mid j}\)。定义有向消息

\[
\begin{aligned}
M_{i\to j}(m_j,k)
={}&\sum_{m_{T_{i\mid j}}}
\prod_{v\in T_{i\mid j}}\phi_v(m_v)
\prod_{(u,v)\in E(T_{i\mid j})}\psi_{uv}(m_u,m_v)\\
&\quad\cdot\psi_{ij}(m_i,m_j)
1_{\{\operatorname{cap}(\sum_{v\in T_{i\mid j}}v_vm_v)=k\}}.
\end{aligned} \tag{4.1}
\]

其递推是

\[
M_{i\to j}(m_j,\cdot)=
\sum_{m_i\in S_i}\phi_i(m_i)\psi_{ij}(m_i,m_j)
\operatorname{shift}_{v_im_i}
\left(\mathop{\star}_{h\in N(i)\setminus\{j\}}
M_{h\to i}(m_i,\cdot)\right), \tag{4.2}
\]

其中 shift 将槽 \(k\) 移到 \(\operatorname{cap}(k+v_im_i)\)，空卷积为单位质量。

**证明。** 叶节点的式 (4.2) 就是定义。固定 \(m_i\) 后，其他子树没有交叉边，费用权重相乘、资源相加。对各子树应用归纳假设，再用式 (3.2) 合并资源，最后对原始 \(m_i\) 求和，即得式 (4.1)。因此对任意有限森林成立。∎

分量根省去父边因子，得到分量资源向量。全部分量必须再作一次全局饱和卷积，得到 \(F_k\)。当前实现用分量层的前缀/后缀卷积，为每个分量生成其余分量的完整资源分布。预算罚项会在后验中耦合原本没有费用边的分量；不能给每个分量单独套同一个 \(\varepsilon\) 门后宣称满足原全局事件约束。

最终

\[
Z_{\rm safe}=\sum_{k=0}^{b}F_k,\qquad
Z_{\rm over}=F_{b+1},\qquad Z_0=Z_{\rm safe}+Z_{\rm over}. \tag{4.3}
\]

一般有环图不满足该叶消元证明。规范入口先检查有向输入所表示的无向图确为森林；自环、重复边、越界索引由原费用入口检查，环由森林布局检查。不能用“边数较少”代替无环性。

## 5. 固定根对偶、原目标与稳定二元熵表达

对固定有限 \(\delta\ge0\)，

\[
Z_\delta=Z_{\rm safe}+e^{-\delta/\lambda}Z_{\rm over},\quad
q_\delta=\frac{e^{-\delta/\lambda}Z_{\rm over}}{Z_\delta},\quad
V_\delta=g_0-\lambda\log Z_\delta. \tag{5.1}
\]

归一化律为 \(Q_\delta(m)\propto W(m)e^{-\delta1_A(m)/\lambda}\)。在原可实施性定理的条件下，它对应同一物理路径模型的匹配漂移控制，而非仅是一个终端计数表。

令 \(q=Q_0(A)\)。当 \(0<q<1\)、\(0<\varepsilon<1\) 时，若 \(q\le\varepsilon\)，根对偶为 0；否则

\[
\delta_* =\lambda[\operatorname{logit}(q)-\operatorname{logit}(\varepsilon)] \tag{5.2}
\]

使根风险恰为 \(\varepsilon\)。实现使用安全与越界的两个对数配分函数计算赔率，然后对实际保存的 binary64 对偶再求值；不能只检验舍入前的解析值。

\(q=0\) 表示结构安全。\(q=1\) 且要求 \(\varepsilon<1\) 时，任何有限等价倾斜都不可行。\(\varepsilon=0\) 是硬约束极限，需要另外证明支持、可达性和能量，不属于本有限对偶入口。

原业务目标不包含额外罚金：

\[
\boxed{J_C(Q_\delta)=V_\delta-\delta q_\delta
=V_0+\lambda D_{\rm Ber}(q_\delta\Vert q).} \tag{5.3}
\]

**证明。** 原 Gibbs 性能差给出 \(J_C(Q_\delta)-V_0=\lambda D(Q_\delta\Vert Q_0)\)。对偶只改安全/越界两组的总质量，组内条件路径律不变，链式法则将完整路径 KL 精确约化成二元 KL。另一方面从 \(Q_\delta\) 的密度直接展开即可得第一等式。∎

式 (5.3) 在任何固定条件状态上都成立；只有实际 \(q_\delta=\varepsilon\) 时才可将扣项写成 \(\delta\varepsilon\)。根处已越界和正在续接的已越界状态含义不同：前者可能使初始约束不可行，后者必须继续评估合法已执行历史。后者罚项成为共同常数，控制与原剩余费用的无额外罚项控制相同。

为避免微小对偶下 \(V_\delta-\delta q_\delta\) 的消去，令 \(a=\delta/\lambda\)、\(\ell=\log[(1-q)+qe^{-a}]\)、\(K(x)=e^xx-\operatorname{expm1}(x)\)，有

\[
D_{\rm Ber}(q_\delta\Vert q)
=(1-q)K(-\ell)+qK(-a-\ell). \tag{5.4}
\]

这是归一化密度比的熵核表达；由 \(E_{Q_0}e^L=1\) 直接展开可证。使用独立保存的安全与越界小侧概率，避免把一侧舍入成 1 后丢掉另一侧。式 (5.4) 是已有二元熵身份的稳定算术使用，不是新目标函数。

## 6. 全局 cavity 与零概率安全的解析导数

为对节点 \(i\) 求导，固定其原计数 \(k\)，合并所有邻居的 \(M_{j\to i}(k,\cdot)\) 和所有其他分量的资源分布。再乘本节点费用 \(e^{-\bar\kappa_i k/\lambda}\)，并加入本节点资源 \(v_ik\)，得到 \(C_i(k,r)\)。它**仅排除本节点被动概率 \(p_i(k)\)**，保留本节点费用、资源、所有相接边势及外部全部资源质量。这与规范代码 `cavities()` 的口径一致。

令

\[
C_{ik}^{\delta}=\sum_r C_i(k,r)e^{-\delta1_{\{r=b+1\}}/\lambda}.
\]

则对于每个节点均有

\[
Z_\delta=\sum_k p_i(k)C_{ik}^{\delta},\qquad
\mu_i^\delta(k)=p_i(k)C_{ik}^{\delta}/Z_\delta. \tag{6.1}
\]

所有边际来自同一个全局后验。若连续坐标 \(\xi_i\) 仅改变本节点被动律，而历史、预算、费用、终点及 \(\delta\) 固定，则

\[
\partial_{\xi_i}Z_\delta=\sum_k p'_i(k)C_{ik}^{\delta}.
\]

设尾概率 \(G_{ik}=P(M_i\ge k)\)，\(G_{i0}=1\)、\(G_{i,K_i+1}=0\)。由 \(p_i(k)=G_{ik}-G_{i,k+1}\) 分部求和，

\[
\boxed{\partial_{\xi_i}Z_\delta
=\sum_{k=1}^{K_i}(C_{ik}^{\delta}-C_{i,k-1}^{\delta})
\partial_{\xi_i}G_{ik}.} \tag{6.2}
\]

二阶导数用同一差分乘尾 CDF 二阶导数。此式没有除以 \(p_i(k)\)，因而零质量槽不出现 \(0/0\)，也不需要概率地板。它适用于局部完整支持和物理核可微的区域；支持切换处及首达/释放边界须使用原单侧迹与粘合合同，不能直接宣称全域普通二阶可微。

记 \(H=Z_\delta\)、\(N=e^{-\delta/\lambda}Z_{\rm over}\)、\(q=N/H\)。风险导数为

\[
q_x=\frac{N_x}{H}-q\frac{H_x}{H},\qquad
q_{xx}=\frac{N_{xx}}H-q\frac{H_{xx}}H-2\frac{H_x}Hq_x. \tag{6.3}
\]

代码在风险接近 1 时改算安全小侧再取补，以降低消去；数学上与式 (6.3) 等价。

价值导数及活动反馈为

\[
V_x=-\lambda H_x/H,\quad
V_{xx}=-\lambda[H_{xx}/H-(H_x/H)^2],\quad
u_i^*=2D_i\partial_{x_i}\log H,
\quad Z_i^{\rm BSDE}=\sqrt{2D_i}\,V_{x_i}. \tag{6.4}
\]

确定不应期的年龄导数来自释放后可用时长，但该阶段没有活动控制或 Brownian 噪声，故 \(u_i=Z_i^{\rm BSDE}=0\)。共同剩余时长导数是各节点自身时长偏导之和；若输入编辑还改变费用、资源、终点或其他节点的被动律，需要另计其导数，不能代入式 (6.2) 后忽略。

## 7. 固定根问题的因果续接与 reset 粘合

在活动相位，原匹配模型为

\[
dX_i=(-\beta_i+u_i)dt+\sqrt{2D_i}dW_i,\qquad
\text{运行费用}=\sum_i\lambda u_i^2/(4D_i).
\]

原绝对终点、reset 位置、确定不应期、事件顺序和滤过保持不变。对根 Gibbs 路径律，在时刻 \(s\) 观察完整状态后，正确未来密度是

\[
\frac{e^{-[\Delta C_{s,T_*}+\delta1_A]/\lambda}}
 {E_P[e^{-[\Delta C_{s,T_*}+\delta1_A]/\lambda}\mid\mathcal F_s]}.
 \tag{7.1}
\]

它只使用当前可见充分状态和解析条件期望，不需要未来样本。过去已支付费用的共同因子在归一化中抵消；未来配对费用仍依赖真实当前历史，资源仍从真实账本接续。实际已执行前缀不会因重算条件反馈而被改写。

有限时域、完整有限计数支持和有界费用/有限对偶，使 Gibbs 终端密度正且有界。将原可实施性证明和 Brownian 表示沿用到这一新的有界计数泛函，得到匹配活动漂移；还需原物理模型的存在性、真鞅及充分状态条件。完全观察下的首达是可预测事件，不能把它替换成独立 Poisson 跳。反向价值中的事件支付仍是有限变差跳项：

\[
dY_t=-\frac{\|Z_t^{\rm BSDE}\|^2}{2\lambda}dt
       +Z_t^{\rm BSDE}dW_t^{Q_\delta}-dF(n_t),\qquad
Y_{T_*}=g_0+\delta1_A. \tag{7.2}
\]

首达时 \(V_{\rm before}=\Delta F+V_{\rm after}\)，无额外支付的释放处价值粘合；相应密度过程依原证明连续。共享资源预算改变终端泛函，没有废除活动、年龄、首达或 reset 状态。

在固定 \(Q_\delta\) 下，\(r_s=Q_\delta(A\mid\mathcal F_s)\) 是有界鞅。根处风险为 \(\varepsilon\) 时，其期望保持 \(\varepsilon\)，但某条已观察历史可以有 \(r_s>\varepsilon\)，甚至为 1。每一步重新拟合 \(\delta_s\) 强迫条件风险回到原 \(\varepsilon\)，通常施加了新的逐历史约束，已经改变根问题。重启时长、补回资源、丢弃费用历史或改变初始路径原子同样不能冒充原控制律续接。

## 8. 数值合同：微小费用精度属于算术资格

上述消元在精确实数算术下成立。当前实现使用原物理 CDF、原导数和完整计数支持，消息及费用比在对数域计算，费用的原 binary64 输入先由唯一 `CountPotential` 精确转成有理数。森林 min/max 消元在完整根计数笛卡尔支持上计算费用跨度；超出原温度跨度合同、资源槽或工作预算时拒绝，不能静默截尾。

微小费用的普通 log-sum-exp 可丢掉单位质量附近的非零扰动，随后直接相减可能得到低于无约束最优值的假负能量。历史独立审阅记录在 [`review/README_ZH.md`](review/README_ZH.md)；其失败身份绑定修复前源码，不能当成当前源码结果。

当前实现将归一化费用跨度 `span` 与对偶比 `δ/λ` 中的最小正量记为 `small`；两者均为零时记为 0。普通非零费用不能遮蔽更小的对偶尺度。对 \(0<\text{small}\le2^{-12}\) 的分区算术启用克隆的 mpmath 上下文，十进制工作精度为

\[
\max(80,\ 40-\lfloor\log_{10}(\text{small})\rfloor).
\]

它保留原费用的有理比，使用解析单位质量身份处理 \(\log Z_0\) 的微小偏移，并使用式 (5.4) 计算原目标增量。输入物理概率和导数仍来自原 binary64 核；没有对返回的物理概率数组做截断、补地板或强制归一化。

这里使用的单位质量形式是 `H_corrected = 1 + Z − M`，其中 `M = product_i sum_k p_i(k)`。对真实完整概率律，M=1，故与原分区严格相同；存储的 binary64 质量通常只有舍入精度的单位和，因此不能把修正值与未经修正的浮点 Z 称为逐位等价。安全/越界赔率使用原浮点分区，cavity 分母使用修正值，相关质量与导数恒等式必须按已声明数值误差门核对。独立审阅见 `review/tiny_fee/INDEPENDENT_REVIEW_ZH.md`。

当前 mp 熵核在 \(|x|<0.01\) 时从二阶项开始评价

\[
K(x)=\sum_{k=2}^{18}\frac{k-1}{k!}x^k+\mathcal R_{18}(x),\qquad
|\mathcal R_{18}(x)|\le
\frac{18|x|^{19}}{19!\,[1-|x|/18]}.
\]

该界由尾部相邻绝对项比不超过 \(|x|/18\) 的几何级数直接得到。它避免先相减两个一阶小量；有限截断仍是有误差界的算术近似，不能因为使用 mp 就称其为无限精度结果。

若 δ>0 且安全、越界两组的对数配分函数均有限，真实二元 KL 严格正；计算得到零增量应明确拒绝，不能据舍入后的风险恰为 0 或 1 取消此检查。最终正增量低于 binary64 非零可表示范围时同样拒绝。可表示的次正规结果可以正确舍入但相对量化误差较大，需采用与输出格式一致的误差合同。普通费用配合极小对偶及大温度的定向修复复核见 [`review/underflow/FIX_REVIEW_ZH.md`](review/underflow/FIX_REVIEW_ZH.md)；其固定四例不替代全域精度证明。

提高消息算术精度不产生额外物理信息，也不能恢复已在物理 CDF 处损失的有效数字。解析单位质量身份、质量门、方程残差和有限数值比较，各自有不同用途；它们不自动构成全可达域浮点区间证明。工作精度与每次实际源哈希应随资格记录保存，不能把“使用 mp”写成任意输入上的正确性保证。

当前公开入口为 `initial_forest_state`、`evaluate_forest_feedback`、`solve_initial_forest_budget`。其显式资源合同包括：1–128 个根节点、非负整数资源权重、每个物理单元沿用原 `_prepare` 准入、根历史加合法新增历史、森林费用图、完整计数支持和有限非负对偶。默认资源槽门 257、系数相加门 10,000,000、缓存消息系数门 200,000；调用方可以在代码声明的有限上限内设定门。初始拟合再评价保存的对偶，使用 `5e-12` 数值风险门；这个门不是严格区间机会约束证明。

返回值中的原目标、含罚目标、风险、分量数、物理单元数、声明联合状态数、实际消息工作、算术精度及拒绝原因，应按其真实含义保存。评估函数没有采样轨迹、推进物理时间或写入外部 owner；它不能单凭计算出 `u_star` 声称动作已执行。

## 9. 当前实现复杂度与内存边界

记 \(d_i=K_i+1\)、\(L=b+2\) 为混合模式资源槽数，\(c\) 为分量数。当前所有有向消息与所有 cavity 的保守工作量含

\[
O\!\left(
L^2\sum_i d_i[1+\deg(i)^2]
+L\sum_{(i,j)\in E}d_id_j+cL^2
\right). \tag{9.1}
\]

原因是当前 `message(i,parent)` 为不同 parent 重新合并其余邻居；缓存消息数虽为线性，高度数星形中心仍有 \(\deg(i)^2\) 重复卷积。现有前缀/后缀仅用于森林**分量**组合，不等于已经为每个节点实现邻居排除的共享前缀/后缀。要获得去掉此平方项的复杂度，还需单独实现并验证邻居层复用。

式 (9.1) 避免完整联合状态数 \(\prod_i d_i\) 的枚举，但仍是相对资源预算数值的伪多项式算法，而不是相对预算二进制位数的多项式算法。gcd 与结构退化可减少实际槽数；稀疏字典也可能降低实际工作，但不改变所声明的最坏情况口径。

缓存消息系数规模约为

\[
O\!\left(L\sum_i d_i\deg(i)+cL\right).
\]

`max_coefficients` 仅限制**缓存的消息系数数目**。全局 distribution、outside、构造中的分量前后缀、临时 cavity、Python 对象及任意精度数值字长均不包含在此计数中。该门不等于峰值进程内存硬限额；`max_work` 计数系数相加，也不计物理核成本、任意精度一次操作的成本或墙钟时长。需要峰值内存或延迟保证时，必须增加实际测量或独立的完整资源管理合同。

## 10. 可验证结论与验收边界

本证明支持：在已声明物理与控制族、森林费用图、完整有限计数支持、非负整数资源和有限固定对偶下，饱和资源消息与完整枚举表达同一条件配分函数、风险、边际与解析反馈。树结构、整数格、全局分量组合和固定根续接分别是必要合同，不能任意删除。

正式运行结果应由独立参考、冻结输入、实际执行源码、输出与失败记录联合绑定。尤其应覆盖完整小图枚举、多分量、非整除 gcd、零权重、原历史与新增资源分离、历史 64→65、恰好预算边界、结构安全/已经越界、零概率、首达/释放迹、微小费用和纯微小对偶。大图参考不得复用同一候选消息 engine 作为独立真值。修复前失败必须保留其来源，修复后资格须重新取得。

本文没有把任何有限面板升级为全 HCSN 任务收益、原生设备采用、实际动作/费用回执、部分观察全模型或持续 RSI 闭环。是否更换现有主干的决策与同目标验收见 [`WORKSTREAM_DECISION_ZH.md`](WORKSTREAM_DECISION_ZH.md)；物理编辑与费用编辑的路径准入见 [`../path_edit_admission_20270102/THEORY_ZH.md`](../path_edit_admission_20270102/THEORY_ZH.md)。
