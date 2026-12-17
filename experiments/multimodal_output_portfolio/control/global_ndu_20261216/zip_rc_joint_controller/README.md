# 条件 reward–cost 预测接入共享目标的 partition 控制

## 1. 主要结果与文献范围

ZIP-RC 可以提供一种有用的低增量成本预测接口，但预测对象、条件信息和决策目标必须对齐。本补遗给出两条不同的接法：最终只选一个输出时，预测条件指数收益即可得到精确的终端选择规则；多个输出共同产生质量时，使用包含共享目标的联合 law，或在全部合法耦合上求上下界。本文仅做公开正文核查与解析推导，没有模型执行、抽样、训练或 oracle 运行。

已实际阅读 Manvi 等 ICLR 2026 正式论文 [Zero-Overhead Introspection for Adaptive Test-Time Compute](https://proceedings.iclr.cc/paper_files/paper/2026/file/b22c5b6a87d259769fd186b016412f6a-Paper-Conference.pdf) 的 §4、§5 和 Appendix A.1–A.2。其预测是每个候选的 terminal verifier/expected score 与剩余长度的联合；A.2 的顺序统计使用跨候选条件独立评分的 CDF 乘积。§4 已明确区分可能相关的环境奖励，不能把本文的共享目标讨论说成论文忽略了这一点。§5 也说明控制计算仍有轻量 CPU 工作。其辅助预测不是一般递归 NDU 或多模态联合质量已经得到校准的证明。

下文属于仓内已声明的固定 root entropic 子类，沿用 [轨迹展平条件](../trajectory_ce_flattening/README.md) 与 [NDU 范围合同](../finish_hazard_reference/NDU_SCOPE_AND_BACKUP_ZH.md)。令 \(\eta>0\)，固定真实外部质量及全部费用，最小化
\[
 Z=E[e^{-\eta R}\mid\mathcal H],\qquad
 {\rm CE}=-\eta^{-1}\log Z.
\]
不同模态的 raw 输出仍是一个联合生成程序的组成部分，不是可直接相加的金融资产。所有比较使用同一信息、预算、费用和策略类。所有参与比较的 partition 及最优值均要求 \(0<Z_i,Z^*<\infty\)，所用条件期望与误差积分必须存在；(4)另要求其中 B 有限。涉及 Cauchy–Schwarz 的二阶指数/误差矩在独立 MSE 补遗中明列。固定预算下同时有界的真实质量与费用是这些积分条件的一个充分实例。

## 2. 一个候选的联合，与跨候选的联合

记当前合法可见历史为 \(\mathcal H\)，共享目标/环境 latent 为 \(\Lambda\)，候选完成物及其内部随机性为 \(X_i\)。真实质量可以是
\[
 Q_i=q_i(X_i,\Lambda).
\]
每个预测器给出 \(P_i(Q_i,C_i\mid\mathcal H)\)，已经比两条独立的质量/成本边际更丰富；但它仍只是整个候选池联合 law 的第 i 个边际。

若给定 \((\mathcal H,\Lambda)\) 后候选对 \((Q_i,C_i)\) 条件独立，正确的池 law 是
\[
 P(dq_1,dc_1,\ldots,dq_m,dc_m\mid\mathcal H)
 =\int b(d\lambda\mid\mathcal H)
       \prod_{i=1}^m P_i(dq_i,dc_i\mid\lambda,\mathcal H).       \tag{1}
\]
通常它不等于
\[
 \prod_i\int b(d\lambda\mid\mathcal H)
              P_i(dq_i,dc_i\mid\lambda,\mathcal H).
\]
所有共享因素都须进入 \(\Lambda\) 或保留在联合 kernel 中；共享 decoder noise、工具结果、实际资源干扰不能因为使用独立 token seed 就被删除。

这里需要区分三种情形：

- target 是固定环境常数时，“控制器不知道它”本身不会在概率论上自动创造相关性。给定该常数，独立 generator seeds 可产生独立质量样本。
- 若目标定义确实把随机目标、用户偏好或 Bayesian 不确定性纳入当前 root 的条件 law，则必须先按共享 \(\Lambda\) 取乘积，再混合。
- 固定可观测 verifier 分数 \(\widehat V(X_i)\) 是另一种对象。若 \(X_i\) 在当前完整条件下独立，确定函数的这些分数也独立；这并未声称真实环境奖励独立。

实际自然评估还须选择：对每个固定 caption–target 对只在生成噪声内计算 CE 后平均，还是在同一个 root 的指数期望内对 target latent 积分。这两个目标一般不同。新 latent 合同不能静默替换已冻结任务的目标。

## 3. 精确桥：只选一个最终输出

### 3.1 条件指数值是正确的终端评分

设候选池已经生成，可见信息为 \(\mathcal O\supseteq\mathcal H\)，共同生成成本 \(C(\mathcal O)\) 已知。最终只选择一个候选 \(I\)，且选择发生在尚未见到隐藏真实质量之前。定义
\[
 a_i(\mathcal O)=E[e^{-\eta Q_i}\mid\mathcal O].              \tag{2}
\]
对任意 \(\mathcal O\)-可测选择器，由条件期望塔式法则，
\[
 Z_I=E[e^{\eta C(\mathcal O)}a_I(\mathcal O)\mid\mathcal H].
\]
候选集合有限且非空时，固定 tie-break 给出可测最优选择
\[
 I^*(\mathcal O)\in\arg\min_i a_i(\mathcal O),\quad
 Z^*=E[e^{\eta C(\mathcal O)}\min_i a_i(\mathcal O)\mid\mathcal H]. \tag{3}
\]
证明只用正的共同成本因子与逐点最小化。因此，这个终端决策不需要恢复所有潜在 \(Q_i\) 的 copula。计算已经可见池中的 argmin 与在生成前预测整个(3)是两件事：后者仍需 \((a_1,\ldots,a_m,C)\) 的正确联合 law，只有下一节等条件满足时才能用乘积。

若终端选择还有候选特定的已知 emission 费用 \(c_i(\mathcal O)\)，改比较 \(e^{\eta c_i}a_i\)。若 emission 费用/质量尚随机，则直接预测其完整净收益的条件指数值；不能把随机费用的均值放到指数外。

这里的最优性只针对已生成候选池的合法终端选择。它没有证明前面的候选生成、预算调度或共享神经策略达到了全局最优。

### 3.2 什么时候仍可用逐候选乘积预测

一个足够条件是：

1. 给定 \(\mathcal H\)，整个向量 \((X_1,\ldots,X_m)\) 与 \(\Lambda\) **联合独立**；
2. \(X_i\) 彼此条件独立；
3. \(\mathcal O\) 除 \(\mathcal H\) 外只含这些 \(X_i\) 及其确定函数，单候选成本 \(C_i=C_i(X_i,\mathcal H)\)。

这时
\[
 a_i(\mathcal O)
 =\int e^{-\eta q_i(X_i,\lambda)}b(d\lambda\mid\mathcal H)
 =f_i(X_i,\mathcal H).
\]
所以 \((a_i,C_i)\) 在给定 \(\mathcal H\) 后独立。可用其逐候选联合分布计算(3)，例如共同费用是 \(\sum_i C_i\) 或事前固定的 latency 函数时，对完整 product law 积分即可。真实 \(Q_i\) 仍可能因共享 target 相关。

“每个 \(X_i\) 分别与 \(\Lambda\) 独立”不够：取独立公平 bit \(X_1,X_2\)，令 \(\Lambda=X_1\mathbin{\rm XOR}X_2\)。每个单独 bit 与 \(\Lambda\) 独立，但整池揭示 \(\Lambda\)。例如 \(Q_1=1\{X_1=\Lambda\}=1\{X_2=0\}\)，其条件指数值依赖另一个候选。独立 seeds 与 latent 的**整个联合向量**独立，且观察中没有额外 latent 信息，才支持上述化简。

### 3.3 不能把平均质量直接指数化

一般只有
\[
 e^{-\eta E[Q_i\mid\mathcal O]}
 \le E[e^{-\eta Q_i}\mid\mathcal O]=a_i.
\]
严格正风险下，非退化质量通常严格不等。直接把一个平均质量 head 的输出取负指数，会乐观低估 partition；这不是校准了均值就能消除的误差。风险中性 \(\eta=0\) 应单列为最大化条件平均质量，不能从恒等于1的 partition 恢复排序。

因此，ZIP 风格的接口可选择预测 terminal 条件指数值及剩余成本的联合，或预测足够细的真实质量–成本分布再进行带误差的积分。不同 \(\eta\) 需要完整分布或明确覆盖的风险参数族，不能任意复用一个标量均值。

### 3.4 近似评分的选择损失

若非负误差量 \(e,\epsilon\) 在整个当前候选池上同时满足
\[
 |\widehat a_i-a_i|\le e(\mathcal O),\qquad
 \widehat a_{\widehat I}\le\min_i\widehat a_i+\epsilon(\mathcal O),
\]
则逐点
\[
 0\le a_{\widehat I}-\min_i a_i\le2e+\epsilon.
\]
所以
\[
 0\le Z_{\widehat I}-Z^*
 \le B:=E[e^{\eta C}(2e+\epsilon)\mid\mathcal H],\quad
 {\rm CE}^*-{\rm CE}_{\widehat I}
 \le\eta^{-1}\log(1+B/Z^*).                              \tag{4}
\]
用合法共同下界 \(Z^*\ge z_{\min}>0\) 可得到可计算的更松界。这里的 e 必须覆盖所有参与选择的候选，\(\epsilon\) 是实际 selector 的目标误差；梯度接近0或平均 calibration error 不是这些量的替代品。

## 4. 多输出质量的不可识别性

如果真正终端质量是整个输出 portfolio 的函数 \(\Phi(Q_1,\ldots,Q_m)\)，(3)通常不能化简。即使每个候选的真实质量–成本联合都完全已知，跨候选依赖仍可能改变最优动作。

取两个零成本的 Bernoulli(1/2) 质量，\(\eta=\log2\)。两种 law 为：

- 同向：\((Q_1,Q_2)=(0,0)\) 或(1,1)，各1/2；
- 反向：\((0,1)\) 或(1,0)，各1/2。

它们的每个质量/成本边际完全相同；还都能表示成给定共享公平 latent 后的条件独立退化分布。直接计算得到：

| 联合质量 \(\Phi\) | 同向 partition | 反向 partition |
|---|---:|---:|
| 至少一个成功，\(\max(Q_1,Q_2)\) | 3/4 | 1/2 |
| 两模态都成功，\(Q_1Q_2\) | 3/4 | 1 |
| 声明的加性质量，\(Q_1+Q_2\) | 5/8 | 1/2 |

这同时说明 best-of 价值、模态互补价值，以及加性质量在非线性风险下都不能只由边际识别。设 STOP 的 partition 为2/3，在第一行两种环境要求相反动作。错误地采用独立 coupling 会得到5/8，从而在同向环境中错误偏向 continuation。

这里第一行的 max 是返回候选集合后“至少一个成功”的真实 bundle 指标，或具有真实质量信息的 oracle 指标。若部署最终只选一个、没有 latent 信息且固定选择第一个，则两种 law 下选中输出的 partition 都是3/4。不能把不可观测的 max 奖励宣称为可执行的选择收益。

这些是解析不可识别例，不是自然模态试验。条件独立必须在正确的 sigma-algebra 下成立；在 \(\Lambda\) 下独立不代表在只见 \(\mathcal H\) 时独立。

## 5. 只有边际时，构造耦合鲁棒界

### 5.1 有限边际耦合线性规划

固定一个完整候选计划或终端 bundle 动作 a，定义完整净收益 \(R_a=\Phi_a(q,c)\)，以及正的 partition payoff
\[
 k_a(q,c)=e^{-\eta\Phi_a(q,c)}.
\]
令 \(\Gamma(P_1,\ldots,P_m)\) 是满足已知每候选质量–成本边际的全部联合分布。则真实 coupling 在其中时，
\[
 \underline Z(a):=\inf_{\gamma\in\Gamma}E_\gamma k_a
 \le Z(a)\le
 \sup_{\gamma\in\Gamma}E_\gamma k_a=:\overline Z(a).        \tag{5}
\]
在有限 joint-bin 网格上，这是一个经典边际运输线性规划：联合单元概率非负，针对每个候选求和必须等于其边际单元概率，目标是这些概率乘以 k 的和。它不假装从边际恢复了真实 copula。

可以直接给可审的弱对偶证据：若一组单候选函数 \(\varphi_i\) 对所有联合单元满足
\(\sum_i\varphi_i(x_i)\le k_a(x_1,\ldots,x_m)\)，则
\(\sum_i E_{P_i}\varphi_i\) 是合法 lower；反向不等式给 upper。求得一个可行对偶函数便能提供界，不必先宣称数值优化已达到精确极值。

如果外部 scorer 产生额外一致性约束，应缩小 \(\Gamma\)。例如同一非零 target 的 cosine 质量必满足
\[
 |Q_i-Q_j|\le\tfrac12\|\overline y_i-\overline y_j\|,
\]
因此可排除违反该约束的 joint cells。这使用已合法支付并可见的输出几何；没有让 predictor 读取隐藏 target。

### 5.2 一个可手算的 max 界

若 \(Q_i\in[L,U]\)，边际 CDF 为 \(F_i\)，令 \(M=\max_i Q_i\)。事件交集界给
\[
 F_-(x):=\max(0,\sum_iF_i(x)-(m-1))
 \le F_M(x)\le
 F_+(x):=\min_iF_i(x).                                  \tag{6}
\]
对已知共同费用 c，
\[
 E[e^{-\eta(M-c)}]
 =e^{\eta c}\left[e^{-\eta U}
   +\eta\int_L^U e^{-\eta x}F_M(x)\,dx\right].             \tag{7}
\]
将 \(F_-\) 和 \(F_+\) 代入即得 lower/upper。证明是
\(e^{-\eta M}=e^{-\eta U}+\int_M^U\eta e^{-\eta x}dx\)，再取期望。
这些是逐点有效的 envelope，不宣称任意多个不同边际下两个完整极端函数都由同一个 coupling 同时达到。

若费用本身随机且与质量相关，不能把 \(e^{\eta c}\) 替换为 \(e^{\eta E C}\)，也不能忽略相关后直接乘上 \(E e^{\eta C}\)；应在(5)的联合质量–成本 law 中计算。

### 5.3 如何交给 STOP gate

对同一完整 root 目标，如果
\[
 \overline Z({\rm STOP})\le
       \inf_{a\in\mathcal A_{\rm cont}}\underline Z(a),  \tag{8}
\]
就得到 HIA 所需的方向正确界。所有真实可行 continuation 都必须被 a 的集合覆盖，或有额外的全 suffix envelope。只验证若干固定 complete plans，不能推成所有未来适应策略的全局界。

若想逐阶段使用耦合歧义集做 robust Bellman，须定义完整因果 law、共享 latent 的持续性和允许的条件更新；逐节点任意重新选 coupling 会改变问题。阶段间可独立拼接的矩形歧义集是一种另外声明的模型，不等同于一个全程固定的未知 target。也可直接使用完整 history-law 歧义集，代价是计算更大。单步边际 LP 不自动闭合这一动态问题。

producer 的查询、预测、LP/对偶检查、缓存与控制计算都进入真实成本账本。先支付、再重算预算/support；已经算出的未来输出不能继续按未计算状态收费。

## 6. 误差预算应当约束 joint law

如果完整净收益固定在 \([r_{\min},r_{\max}]\)，记
\(k_{\min}=e^{-\eta r_{\max}}\)、\(k_{\max}=e^{-\eta r_{\min}}\)。
对 TV 约定 \(\|P-\widehat P\|_{\rm TV}=\sup_A|P(A)-\widehat P(A)|\le\delta\)，
\[
 |Z-\widehat Z|\le(k_{\max}-k_{\min})\delta,\qquad
 |{\rm CE}-\widehat{\rm CE}|
 \le\eta^{-1}\log\!\left(1+\delta(e^{\eta(r_{\max}-r_{\min})}-1)\right). \tag{9}
\]
这是 joint law 的界。第4节已有每个边际误差恰为0、joint law 仍不同的例子，故不能用边际 calibration 自动代替 \(\delta\)。

若确已准入(1)的条件乘积结构，并且
\[
 \|b-\widehat b\|_{\rm TV}\le\delta_b,\quad
 \sup_\lambda\|P_i(\cdot\mid\lambda)-\widehat P_i(\cdot\mid\lambda)\|_{\rm TV}
 \le\delta_i,
\]
则用乘积 coupling 与三角不等式可得
\[
 \|P-\widehat P\|_{\rm TV}
 \le\min(1,\delta_b+\sum_i\delta_i).                     \tag{10}
\]
这是真正能把局部 predictor 误差接到 joint partition 的充分条件。它依赖完整共享 latent 与正确条件结构；遗漏共同噪声或只拟合边际时不能使用。

有限 bins 也有量化误差。应给每个 joint cell 的净收益区间 \([\ell_{\bf b},u_{\bf b}]\)，分别以 \(e^{-\eta u_{\bf b}}\) 和 \(e^{-\eta\ell_{\bf b}}\) 构造 lower/upper LP。边际概率若只在同时置信集合内，则对全部这些合法边际及耦合再取极值。这样概率误差、bin 宽度、模型差异和浮点外包络各自可追溯；一个被拟合的 softmax 表并不自行成为置信区间。

置信事件必须覆盖实际参与候选选择的全部项。候选/critic 依同批数据自适应选择时，只能使用事前固定有限族的联合事件、已证 uniform 类界或新的独立评估批次。一个采样路径内数个 query 的点态区间不能升级为完整部署策略保证。

## 7. 最小可测状态与 encoder 的任务

抽象的最小充分信息态可以用等价关系定义：两个历史在当前合法动作、费用相同，而且对每个可实施后续策略具有相同的未来 observation–reward–cost 联合 law 时等价。这个预测等价类足够控制，但定义不等于一个已学会的低维 encoder。

构造上，一个足够状态包括：

- 当前所有相关模态/候选 prefix、当前 physical 状态、已付缓存、时间及实际剩余预算；
- 共享目标、环境和隐藏物理状态的正确 posterior，或经过证明保持所需未来 law 的表示；
- 固定 generator、scorer、风险日程和调用合同的身份。

相同的一组 reward–cost 边际不保证属于同一个等价类，第4节已经给出区分。只在某个固定终端池内做选择时，可以压缩到足够的 \((a_i,c_i)\)；一旦后续观察还会更新 target/环境知识，这个终端压缩不自动保持动态充分性。

若已发生的 reward/费用都可观测，过去指数权重是当前已知共同因子，普通 posterior 与完整可观测状态可用。若有隐藏的累计中间质量，则沿用 [risk-sensitive belief 合同](../risk_sensitive_belief/README.md)：需要成本/奖励指数加权的信息态；真实观测采样还需正确 ordinary posterior 的预测 law，不能把 tilted law 当实际 law。这里不把“终端偏好隐藏”本身误说成所有既有已观测费用模型都必须更换 filter。

[已学 filter 的 regret 桥](../risk_sensitive_belief/LEARNED_FILTER_REGRET_ZH.md)只在其声明的完整可拼接观察策略类及共同域中适用。共享神经策略的可表示性误差、critic误差、优化误差仍要另列；新增联合 predictor 不消除这些项。

## 8. 对实际自然任务的实现合同

当前 MUNI FINISH 链在固定 caption/context、初始 noise、field 后只有一个确定 CONTINUE 前缀。不同 FINISH 位置共享同一世界及前缀，不能当成 ZIP-RC 中独立生成候选的 IID 样本。要做多候选生成，必须显式选择新的独立初始 noise/生成计划，并记全部真实费用；要做该链的停止控制，保留已有 exact hazard 边缘化。

可实现的 predictor 层有两个分支：

1. 终端单输出选择：从合法已观测特征预测(2)，或预测其 terminal 分布及成本；用(3)/(4)接风险目标。
2. 多输出共同质量：预测足够的共享 latent–conditional law、直接对声明的完整 bundle 预测其条件 partition，或采用(5)的耦合鲁棒界。

一个直接 bundle partition critic 可以省去显式高维 copula，但只对其实际拟合并验证的动作/后续策略范围有效；没有未来 observation kernel 时，它不是通用 Bellman 充分状态。

监督时 target 和真实外部 scorer 可以生成标签，但部署特征只能使用当时合法已付费的信息。训练 joint 依赖应把同一 prompt/target 下的多个候选保留为一个 group；逐候选重新抽取 target 会训练成不同的 coupling。反过来，如果定义要求 IID 完整世界并把 target 纳入世界随机量，就应在世界层抽样，不能把共享一个 target 的 noise 复本宣称为跨 target 的 IID 样本。训练/评估 split、有限样本接受和回滚沿用既有 fresh actual-law 合同。

若只是固定 field 的 policy-only 控制，外部 world law不因改变 hazard 参数而改变；exact action marginalization 后不能再重复加 action score。若联合训练 generator/encoder，需使用同一个完整 law 的一次 joint score 加正确的 payoff path 项；共享 latent/噪声的因子只计一次。预测 head 的自评分不能替换冻结外部质量，更不能靠提高预测分数宣称质量提高。

MUNI 当前 field 没有可直接照搬的 reserved vocabulary logits。增加 head、读取中间特征、预测/校准与控制计算的实际费用必须记账；“不再调用一个大 backbone”不等于数学计算或内存成本为0。另一个区别是 ZIP-RC 的 pruning/cap 规则不能取代本项目的 FINISH：FINISH 必须真实完成剩余时间区间并完成输出变换。

最后，所有公式先在固定 root 下成立。对提示集合优化平均 conditional CE 时须保留逐提示的 log；不能用 pooled partition/平均 J 替换。若任务明确采用包括 prompt 的联合 root，则才在该共同 law 下积分。一般 nonlinear recursive NDU 仍需其已声明的 Bellman/BSDE backup、单调性与 joint transition 条件，不能由这个 entropic predictor 接口自动继承。

## 9. 验收范围与下一步

本补遗提供了终端选择的精确接口、边际不可识别例、有限耦合上下界和其误差/状态合同。下一步自然接线应先冻结外部质量、可见信息、完整收益、候选与 target 的共同 law，再决定预测头的监督对象。真正校验应包括 heldout group 上的联合事件/partition 预测和 fresh actual-law 候选接受；单头均值拟合、固定历史梯度验收或论文报告的提升都不能替代它。

本文没有更改已冻结模型、hazard、数据 split 或运行计划，也没有发起新试验。数学的条件独立、耦合 LP 与充分状态构造是经典概率/控制机制在当前 Hepta 接口上的整理，不声称发明了新的通用全局深网优化理论。

### 主要原件

- 正式论文：Manvi et al., ICLR 2026，前述 [proceedings PDF](https://proceedings.iclr.cc/paper_files/paper/2026/file/b22c5b6a87d259769fd186b016412f6a-Paper-Conference.pdf)；实际核查 §4、§5、A.1、A.2，未运行论文代码。
- 作者公开 [项目页](https://rohinmanvi.com/ZIP-RC/) 与 [官方仓库](https://github.com/rohinmanvi/ZIP-RC)，仅核身份/接口来源，不声称已适配或复现。
- 本仓自然训练补遗 cd0a2bad6e4f022cbda34831284cea8455c5c8a3；NDU scope da7f8776dbcb2ce75bbb576e074f0286c6e9e048。
- 本仓 belief README 89b3e224caa1f643319df6f4d9f7ad1b420db682；learned-filter bridge 33e4b4f4c99a1287f76f47c3bf3aaa958a9bb3a9。
