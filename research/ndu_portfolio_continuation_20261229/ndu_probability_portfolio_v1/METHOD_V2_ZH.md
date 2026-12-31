# 固定条件律下的概率输出组合：递归凹性与实际调用费用（V2）

状态：数学方法稿；V2 采纳独立复核的连续性和梯度作用点补充，原 V1 blob aaf05abbb2569bb93e36938bc218d733f60e2930 保留。本稿没有执行新模型、训练、数据重评分或数值优化。有限模型的全局解不等于全部 HCSN 权重或完整自回归生成系统的全局最优。

## 1. 既有结果与新增接口

仓库 [输出组合 law V2](../output_portfolio_law_v1/OUTPUT_PORTFOLIO_LAW_THEORY_V2_ZH.md)、[配置语义 V2](../output_allocation_semantics_v1/THEORY_SOURCE_ONLY_V2_ZH.md) 和 [包络梯度](../output_allocation_envelope_v1/THEORY_SOURCE_ONLY_V1_ZH.md) 已建立联合矩 NDU 的凹性、线性情景组合与配置导数。本稿使用这些已知结构，补充两个接口：逐情景凹叶值在完整递归中仍保持凹性；按实际调用集合收费后，可把小型概率组合问题分解为有限个凹优化问题。

概率组合用于输出决策。物理条件律须由独立预测接口提供；风险 NDU 最优的报告概率一般不是校准的真实概率，见 [预测与决策角色分析](../ndu_predictor_actor_roles_v1/METHOD_ZH.md)。

## 2. 固定数学对象

给定有限有向无环价值图；每个内部节点 v 的固定条件概率满足 \(p_{vj}\ge0,\sum_jp_{vj}=1\)，且不依赖优化变量 w。共享子节点允许被多个父节点引用。同一个 w 属于非空紧凸集 W，可以影响多个叶值和费用率。

节点 profile 固定为 \(\Delta_v>0,\rho_v>\lambda_v\ge0,\beta_v\ge0\)。所有子值在 \([-M_v,0]\) 内，且 \(\beta_vM_v\le1\)。费用率 \(r_v(w)\) 凹。每个可行输入满足原不变域条件，故所有递归值都在已声明盒内。定义

\[
m_v(y)=\sum_jp_{vj}y_j,\quad
s_v(y)=\sqrt{1+\operatorname{Var}_{p_v}(y)/\Delta_v},
\]
\[
F_v(y,w)=m_v(y)-\beta_v\Delta_v(s_v(y)-1)+\Delta_vr_v(w),
\]
\[
h_v(u)=(1+\rho_v\Delta_v)u+\lambda_v\Delta_v\log\cosh u,\quad
U_v(w)=h_v^{-1}(F_v(U_{\mathrm{child}(v)}(w),w)).
\]

保留原实现的 \(\operatorname{Var}/\Delta_v\) 时间尺度。本稿是离散递归命题，没有删除该尺度后另称连续极限。

## 3. 递归凹性定理与证明

**定理。** 若各叶值 \(Y_\ell(w)\) 在 W 上凹，则所有节点值和根值 \(J(w)\) 都凹。根值连续时，在 W 上取得全局最大值。

固定节点，令 \(P=\operatorname{diag}(\sqrt p)\)、\(A=P(I-\mathbf1p^\top)\)。风险项满足

\[
\beta\Delta\{\sqrt{1+\|Ay\|_2^2/\Delta}-1\}
=\beta\sqrt\Delta\,\|(\sqrt\Delta,Ay)\|_2-\beta\Delta.
\]

它是仿射映射的欧氏范数乘非负常数，因而凸；F 关于子值向量凹。在子值盒内，

\[
\partial_{y_j}F=p_j\left(1-\frac{\beta(y_j-m)}s\right)\ge0,
\]

因为 \(y_j-m\le M,s\ge1,\beta M\le1\)。所以 F 对各子值坐标单调不减。零概率坐标导数为零。

又有 \(h'(u)\ge1+\Delta(\rho-\lambda)>0\) 及
\(h''(u)=\lambda\Delta\operatorname{sech}^2u\ge0\)，故 \(h^{-1}\) 递增且凹。从叶向根归纳：先用坐标单调的凹 F 组合凹的子值函数与凹费用，再用递增凹的逆函数组合，仍凹。共享子节点不改变这个点态关系。连续性和紧性给出取得性。证毕。

不由此宣称严格凹性或唯一性。候选相同、情景零概率或导数退化都允许多个最优解。可微时，全局最优点的必要且充分条件为

\[
\nabla J(w^*)^\top(w-w^*)\le0\qquad(w\in W).
\]

必要性来自可行线段方向导数，充分性来自凹函数的切平面上界。不可行驻点不是解；KKT 表述仍需对应的约束条件。

## 4. 同一输出空间的概率组合

固定历史 h、有限字母表和候选分布 \(q_i(y\mid h)\ge\epsilon>0\)，每个 q_i 归一化。对 simplex 权重，

\[
q_w(y\mid h)=\sum_iw_iq_i(y\mid h),\qquad
Y_y(w)=\log q_w(y\mid h)\in[\log\epsilon,0].
\]

每个真实结果情景 y 上的叶值凹，故适用定理。评分对象是完整组合分布 q_w；不是随机抽一个模型后只评分该模型的报告。

对于真实配对的多模态结果，可分别在各模态自己的标签空间组合：

\[
Y_\omega(w)=\sum_m\eta_m\log\!\left(\sum_iw_i^{(m)}
q_i^{(m)}(y_m\mid h_m)\right),\qquad\eta_m\ge0.
\]

模态权重、历史、候选预测、配对情景 law 与效用单位均事前固定。各 simplex 的乘积及合法凸约束保持凹性。文字词表、图像像素与声音密度不能直接逐坐标相加；连续密度的参考测度和尺度须另行声明。

同一标签空间内可保留 HCSN 与简单统计基线。候选架构不同不影响该命题；其实际预测语义与费用必须一致。

## 5. 按实际调用集合收费

共有 K 个候选。S 是真正调用并付费的非空集合，定义闭 simplex

\[
W_S=\{w\ge0:\sum_{i\in S}w_i=1,\ w_i=0\ (i\notin S)\}.
\]

S 中允许最终权重为零：它表示模型已经运行并付费，随后没有使用其输出。这是实际可执行的计划，并保证各 \(W_S\) 紧。不能因为权重为零事后退还已尝试调用的成本。

固定费用 \(r_v^S\) 包含初始化、推进、读出、缓存读取及组合费用。权重变小不自动减少已经执行的计算；\(\sum_iw_ic_i\) 不是同时运行全部模型的实际费用。硬预算、峰值内存、权限和延迟先决定 S 是否合法。若某项费用确实依赖 w，必须验证实际实现，并要求它在 W_S 上连续且凹。

本节使用第 4 节的连续 log 叶值。每个合法 S 内，固定费用或连续凹费用保持递归值连续且凹，因此可以求解

\[
J_S^*=\max_{w\in W_S}J_S(w),\qquad
J^*=\max_{S\ \mathrm{legal}}J_S^*.
\]

有限非空合法目录中取得全局解。枚举上界 \(2^K-1\)，K=4 时为15；这不消除大型 MoE 的指数目录成本。

各 S 必须对应同一外部任务与效用尺度。如果少调用一个 cell 会改变其他 cell 的动力学、信息或联合 law，就不能复用固定 q_i 与条件树；应先建立该真实反馈模型。

## 6. 可停止的全局误差界

每个 S 的实际可行点 \(\widehat w_S\) 有有效根区间
\(J_S(\widehat w_S)\in[\ell_S,u_S]\)。若该点可微，令 \(g=\nabla J_S(\widehat w_S)\)。其近似满足已验证的
\(\|g-\widehat g\|_\infty\le\delta_g\)，令
\(D_{1,S}=\sup_{w\in W_S}\|w-\widehat w_S\|_1\)，则凹性给出

\[
U_S=u_S+
\max_{w\in W_S}\widehat g^\top(w-\widehat w_S)+
\delta_gD_{1,S}\ \ge J_S^*.
\]

普通 simplex 的 \(D_{1,S}\le2\)，线性最大化取最大梯度坐标；其他凸约束下须真正求解对应线性问题。精确梯度是 \(\delta_g=0\) 的特例。

选取下界最大的 \(\widehat S\)，返回同一个实际可行点，得到

\[
0\le J^*-J_{\widehat S}(\widehat w_{\widehat S})
\le\max_SU_S-\ell_{\widehat S}.
\]

没有上界的集合不能默默删除；使用事前有效的盒上界继续有限搜索，或返回未闭合。这里沿用凹切平面与候选上下界方法，不声称新求根算法。普通浮点 autograd 不自动提供 \(\delta_g\)；数值根与导数须绑定同一图、概率和费用。

## 7. 在线信息与实际规划成本

离线冻结矩阵里全部 q_i 已可见，定理可以直接使用。部署时，看到 q_i 可能已运行对应模型，不能只向最终非零权重收费。

合法在线语义可以是：已缓存输出及其身份、读取费用均绑定；或者在额外调用之前决策，对尚未知的 q_i 使用独立校准的预测模型，把获取信息、调用和失败纳入动态控制。后一种情形可能改变未来信息与动作集合，不自动满足固定条件律假设。

规划成本须按实际时点进入同一 NDU。\(\lambda\log\cosh U\) 不具平移不变性，不能事后随意从分数减一个常数，便声称计入同一递归费用。

## 8. HCSN、Hepta Cell 与 HIA 的接线

接口须绑定：条件历史、模型/checkpoint、输出空间、probability-link 类型、联合情景、profile、调用集合、权重、费用与数值界。PRED 提供物理条件律，ACT 提供风险偏好下的输出组合；ACT 的报告分布不得写回 PRED 冒充校准。

HIA 可实现概率组合、数值算子、调用计费与状态身份传递，不替代配对数据和条件律校准。概率 link 必须与训练目标绑定，CE logits 不能送进仅对 centered target regression 正确的仿射逆映射。

Teacher-forced 固定历史及同条件单步报告是直接应用场景。完整自回归采样改变后续前缀，动作相关动态可能随 w 变化；其全局最优仍需完整动态模型。一般权重训练、所有模态一致性及全训练分布的最优性不由本稿取得。
