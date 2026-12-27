# NDU policy regret → 参数训练：独立数学与源码审阅

## 结论与范围

审阅对象为 commit 20185d6f10923d1b577df05042c9e0a6faed4ce4 的 NDU_POLICY_REGRET_TRAINING_ZH.md，8984 B，SHA256 96c6b978c42ad14b6a5a5a323ab9ce2f423131627bad779a2e47abafb886d46f，原 blob 099bf20c4fe8f0a51945a767c07b18ae787c9c38。全文142行（含末尾空行）。原文和原 SOURCE_INPUTS.json 均保留；本审阅没有改写它们。

核心结果成立：在同一收费查询图、同一条件法则、同一终端评估及固定参数的确定性 selector 下，mean-before-flow 的 secant 展开、31/32 累计指数、support 占用上界、teacher 区间加权错误上界、物理风险的首次分歧界，以及原加性 Q24 算序下的 softplus 上界，没有发现确定的代数错误。它们不要求共享神经参数能实现点态 Bellman oracle。

需要补齐两项会影响实际保证的合同：
1. §5 的成本 c_s 未定义。若接入所引用的校准求解器，它必须包含全轮固定开销的摊销，并区分精确期望成本与成本上界；用成本上界作分母还须 Δ_lo≥0 和真实成本>0。否则“全轮每成本改善”的解释不成立。
2. §5 的 n 样本下降式需要条件于 pilot 后的新样本相互独立；只有 pilot 与 batch 独立不够。引用的校准原稿已有此条件，新桥接稿宜显式继承。

另有两项实施前提须写清，但不作为已经发生的数值错误：
- softplus 中量化裕量须是对本轮 θ 固定的上界；可直接使用由输入计算的 E_s^q=||X_s||_1/(2Q)+2≤402。不能将随 θ 变化的实际量化残差代入后，仍沿用文中的光滑常数。
- 下降式是精确梯度与精确未投影更新的数学结果。实际 F64 softplus、累加和参数写回尚无误差合同，不能仅因更新未投影就把该式标为实际浮点保证。

这些修订不改变原图、原目标、原 actor 算序或旧实际。完整建议替换块另存 PROPOSED_REPLACEMENTS.json；它是审阅建议，没有自动成为新的冻结实验源码。

## 1. 已全文核对的来源

| 原件 | bytes | SHA256 |
|---|---:|---|
| 待审主稿 | 8984 | 96c6b978c42ad14b6a5a5a323ab9ce2f423131627bad779a2e47abafb886d46f |
| 主稿 SOURCE_INPUTS.json | 924 | 80ffb0d6420aefc3525cdd24fb9ce885233540d293c4998a447ffe885bbf03d7 |
| POLICY_REALIZATION_THEORY_ZH.md | 12408 | 1ec2d576804e03caf79c3eae0840153413e7cf7dc93c14615870253998c2238c |
| COEFFICIENT_BOUNDS_ZH.md | 10906 | 5ab423d41f2339100427b0651928016d7a804dc3642084bd61e69568cbe53a72 |
| common_clock_reference.py | 18142 | 7d846af8c44807b65ebc9185abc0c7034b2476107347d1daf61f13d9ceafeeed |
| common_clock_graph.py | 15474 | 6f46367f0fbd8bf16b400dd514e427b93f53e1b9d88ecf3794c07f88518ed8df |
| task_rebuild_values.py | 18509 | d8d11459ee33d7e4db4487be67513173081b5326c494114d5e2c5e88135ac4af |
| english_pair_math.py | 7124 | 487f9f55e20cfb862b43979eed0df9f044b7ace49026e71005a34adda735f90c |
| english_pair_fit.py | 10797 | 6daad6bb2cff740ec70d4383c770e07ec0cc4a2e24c282e6c7bc4f39549a25b4 |

三个 flow/graph/value 源与主稿 SOURCE_INPUTS 的原字身份完全一致。它们以及原整数 math/fit 从已经接受的 provider bundle be6b5ede3e080c5fa07ecbd1c156c6b12e97933b 缓存取出，没有新增主机读。

策略实现稿按所列 commit eb088f44da8c59c2f43b82c44a1881b68b724a70 全文核读；校准稿从本次完整 commit 20185d6f… 的继承路径全文核读，blob c7fc49b09bb513772cad45b09524618378018b91。校准稿 §4 已明确新 batch 条件独立，§5 已明确 k0、有效成本上界、Δ≥0 及真实成本正性。

本轮只定位了 profiled solver 的 commit 文件元数据，没有重审其完整实现或重复其 actual。本文确认数学目标如何接入已给校准合同，不给未全文重审的求解器增加新执行背书。没有运行 Python、Rust、H、模型、teacher、flow、actor、拟合、随机 pilot 或数值实验。原件哈希与文本联接不属于科学执行。

## 2. 非线性 performance-difference：成立

对于同一服务节点，记 m*=ΣpV*、mπ=ΣpVπ。两套值必须先分别作条件平均：
\[
F_E(m^*)-F_E(m^\pi)
=\frac{16E}{[4+(1-E)m^*][4+(1-E)m^\pi]}(m^*-m^\pi).
\]
在 [-4,0] 上每个分母属于 [4,4E]，E≥1，故 secant∈[1/E,E]。两均值相等时同一表达式有效，不能除以 m*−mπ。

选择节点以同一完整合法菜单定义 Q*(s,a)=V*(child(s,a))，于是
\[
d(s)=V^*(s)-V^\pi(s)=\delta_\pi(s)+d(child(s,\pi(s))).
\]
服务节点为 d(s)=κ_sΣp d(child)。同一 terminal gid 的 assessment/费用完全相同，故终端差为0。有限无环图逆拓扑展开，或先展开成路径树再合并所有 incoming，均得到主稿公式。

源码核对：
- common_clock_reference.late_backup 先 conditional_mean 后 flow。
- task_rebuild_values.evaluate_task_graph 的 service 分支沿 row.edges/count 使用该原函数。
- choice 的 oracle 使用所有合法 child 的 maximum_enclosure；固定 policy 只选择对应 child。
- physical risk 单独按 multiplicity 平均，没有乘 κ。
- prefix() 显式接两次 P0、duration1 的服务，并在各 I0 条件组之后作根平均。

V* 在这里应固定为该同图的点态 scalar Bellman 上界。即便其逐 cell 最大化无法被共享 θ 同时实现，它仍上界该图中的任意共享 actor；不能反向宣称共享 actor 类具有 Bellman pasting。若比较包含独立零-query cheap 程序的更大程序并集，应另取该并集的上界；不能把 queried 图的 V* 自动称为整个并集最优值。

主稿包含共同前缀是必要且正确的。after-prefix 的普通均值差不能直接替代 EP11 根差。

## 3. 指数、support 与 teacher 权重：成立

P0=(0,0) 时 a=1/64，两个 prefix 服务的 log E 合计2/16=1/8。后续时钟总量≤9，4a≤3/32，故任一路径
\[
\sum\log E\le1/8+27/32=31/32<1,\qquad \prod\kappa\le e^{31/32}<3.
\]
不需要把每个服务的最大值3相乘。common_clock_reference 的 DEADLINE=9、每服务 duration=1、true-P 范围和 prefix() 的两个时钟单位与此一致。

对每个 choice gid，有限 DAG 保证单路径至多到达一次。若到达事件蕴含原世界编号属于 S_s，则
\[
d_\pi(s)=P_\pi(\mathrm{reach}\ s)\le P(Z_0\in S_s)=|S_s|/64.
\]
support 是离线原子标识，不是 actor 特征。不可将240个状态误当等概率样本；主稿使用 support/64，方向正确。重新合并节点或引入新 law 后必须重证该蕴含。

令 L≤Q*≤U，a_s 为 max lower 标签。目标动作被选择时 δ≤U_s−L_sa=ε_s；其他动作被选择时 δ≤U_s−minL=G_s。因此主稿更松的 ε_s+G_s·1{mismatch} 成立。ε≤G≤4 依赖区间端点也在 [-4,0]，原 unpack_interval/phase.interval 正有此门。

最大下界、最小编号的标签规则不是 runtime tie 规则；它仅选择一个离线监督目标。对共享 θ 有冲突的重复公开输入不能偷偷按 gid 使用不同参数。当前 greedy_shared_policy 显式检查完整800+mask键互异；未来若不互异，应保留每个源 cell 的权重/目标或证明正确的合并，不得任取标签丢掉约束。

Λ=0 分支不除法是正确的。在全部正质量 cell 上 λ=0 时 G=0，亦有 ε=0；文中“由数值项控制”虽较弱但仍正确。风险约束不随效用权重为0而消失。

## 4. 两风险首次分歧界：成立，参考类须同图

在固定 θ 后，原 selector 是确定性的。用同一底层世界及同一条件服务随机性耦合两个同图策略。若从未发生动作差异，操作轨迹和终端每个错误指标相同。对任意输出 j，
\[
|r_j(\pi)-r_j(\pi_0)|\le P(D).
\]
首次分歧在 s 的事件包含于“π0 到达 s 且两策略在那里动作不同”，求和得主稿上界。首次分歧事件互斥；到达事件可以重叠，因此这里是合法的 union 上界，而非声称它们互斥。

该论证不要求左右错误独立，也不把 κ 当风险权重。它要求 π0 和 π 在同一操作图中，仅改变收费查询完成后的动作。独立零-query、零-P cheap 程序不能直接代入该式；两者在第一条模型动作之前就可能具有不同服务/clock/cost。若要与 cheap 比较，按各自完整程序另评估。主稿开头的同图限定足以支持其公式，建议 §3 再明确引用，避免实际接线误用。

若风险预算为0且 r(π0)=0，保守式只有在全部参考可达动作不变时直接给零风险。候选有动作差异不代表它实际违规；文中要求重新评价该候选的同策略风险正确。风险小也不能单独推出值高。

## 5. 原3次RNE、clip与slot3：上界成立

已核原算序：
1. 每侧 head 的 query/key=0、value/local 同一权重，side bias=0；输入≤Q且整数权重L1≤3Q，使 ±8Q side clip 不激活。
2. 每侧返回各一次 RNE 点积。
3. control 的 bias·Q 与32项乘积相加后执行第三次 RNE；不能把 bias任意移出 ties-to-even。
4. 三部分求和为 raw mixed S_a；最终 clip 到 ±Q/16，再共同乘256×64得到 Q32 utility score。

原 quantize 读取 F64 精确比值后作整数 RNE。相对该实际 master 的每个系数量化误差≤1/(2Q)。故固定输入
\[
|S_a-Qz_a|\le
E_s^q=\frac{\sum_{j=1}^{800}|X_{sj}|}{2Q}+2\le402.
\]
其中2=控制bias半tick+三次算术RNE的3/2tick。此式不包含新的 encoder/F32输入误差；不能把402 ticks直接当最终Q32单位。

若所有合法动作均满足 |Qz_a|≤Q/16−E_s^q，raw分数落入clip区间。若目标a的实际分数严格大于所有合法竞争者，原 selector 必返回a。因此错误选择蕴含至少一个合法b的 S_b≥S_a，进而
\[
z_a-z_b\le 2E_s^q/Q.
\]
这包括目标3，也包括“其他两个动作并列最高而slot3自身不在最高集合”的回退；不需要假设原 selector 为最小索引 argmax。

sigmoid-softplus 在 margin≤2E/Q 时至少log2，故一项归一loss≥1。对合法b求和给错误指示的上界。禁止对非法动作填伪Q标签；若实现额外加入非法竞争者，虽可能得到更保守的数值loss，但 k_s/Hessian和计划乘法计数必须随之改变，不能冒作原公式。

**须固定的前提：** E_s^q应是本轮对θ不变的上界，可使用上述逐行表达式或统一402。更紧但随θ变化的“实际量化误差”含RNE阶梯；代入softplus之后不能无条件继续使用下节梯度/Hessian。主稿目前未显式写此冻结条件，建议采用确定输入上界，亦避免与服务乘子E_s同名。

## 6. 光滑性与整Θ梯度：常数正确

令 v_sb 在目标参数块放φ，在竞争块放−φ，其余为0，则 ||v_sb||²=2||φ||²。对固定量化裕量及τ，
\[
\nabla^2\ell_{sb}=
\frac{\sigma(1-\sigma)}{\tau^2\log2}\,v_{sb}v_{sb}^{T}.
\]
因0≤σ(1−σ)≤1/4，每项谱范数≤||φ||²/(2τ²log2)。对k_s项求和得原L_s，梯度三角界亦正确。φ有800个[-1,1]坐标和一个1，故||φ||²≤801。可取 L_F=Σp_s^train L_s。

这些是对四个参数列组成的同一 whole Θ 的联合导数。目标动作列在多个pair中共享；不能逐pair独立更新后把得到的结果当作同一次该梯度更新。原上界未依赖错误的列独立假设。

未裁剪仿射z上的平方/softplus与实际clip不同。本文使用未裁剪仿射softplus并把clip条件单列，因此没有把非凸clip loss冒称全局光滑凸目标。该目标在固定输入/标签/权重/裕量/温度时确为凸函数，但约束actor能否实现目标仍是另外的问题。

## 7. F1：成本分母需要完整定义

主稿第118行只写 nΣq_s c_s；c_s 没有在此前定义，也没有把校准、求解、导出、调度开销接入。若它只表示更新样本成本，公式只能比较更新批次，不能直接宣称本轮实际训练的每成本下降。

所引用 COEFFICIENT_BOUNDS §5 的精确接法是：
\[
\widetilde c_i=\overline c_i+k_0/n,\quad
\overline C(q)=\sum_iq_i\widetilde c_i,\quad
D_{\rm actual}=E[\mathrm{cost}_{whole\ round}\mid pilot]\le n\overline C(q).
\]
k0是在选择q、η前冻结的本轮已付pilot成本与求解/导出/固定调度有效上界；所有成本使用同一单位。若用有界计数代替墙钟，就应标明该单位，不能冒作测得物理时间。

在校准有效事件、Δ_lo≥0且D_actual>0时，才有
\[
\frac{E[F(\theta)-F(\theta')\mid pilot]}{D_{\rm actual}}
\ge\frac{\Delta_{\rm lo}}{n\overline C(q)}.
\]
若c_i本来就是精确全轮摊销期望成本，可直接用相等分母；不得同时把它说成上界却省掉上述符号条件。

两个纯代数反例说明这不是标签问题：
- 配置A改善1、更新成本1；配置B改善2、更新成本3。忽略固定开销会偏好A；加入相同k0=100后，1/101<2/103，排序反转。
- 改善下界−1、真实成本1、成本上界2时，实际比率可以是−1，不能由“上界成本”推出其≥−1/2。

另外，同一proposal优化中 \widetilde c_i 必须固定，或作为对整个proposal类有效的统一上界。若采样器/缓存维护/组批开销本身随q改变，当前线性成本份额模型不是其精确优化问题；应另计真实C(q)或明确采用保守固定包围。

用 H=Σt_i/\widetilde c_i、t_i=\widetilde c_i q_i/\overline C、z=ηH，原目标变为
\[
\frac{m_{\rm lo}}{n}z-
\frac{L_F}{2n^2}
\left[\sum_i\frac{A_i\widetilde c_i z^2}{t_i}
+\frac{(n-1)m_{\rm hi}z^2}{H}\right],
\]
与校准原稿一致。修正仅补成本身份与适用条件，无须修改performance-difference。

## 8. F2：n样本下降式的独立性不可省

条件于本轮pilot，冻结θ、q、η及全部目标系数。令 I_1,…,I_n 是从同一q独立抽取的新样本，各层内部随机性也须按固定law条件独立；Y_j=(p_{I_j}/q_{I_j})H_{I_j}。于是
\[
E\overline Y=g,\qquad
E\|\overline Y\|^2=
\frac1n\left(\sum_i\frac{A_i^{true}}{q_i}+(n-1)\|g\|^2\right).
\]
把A和M换成同时有效的上/下界后，smoothness得主稿Δ。旧校准稿 §4 已有这条条件，新桥接稿只明写pilot/batch独立，宜补上batch内部条件独立。

反例：n=2，当前θ=0，两个等概率层
\[
f_0(\theta)=\theta^2/2+2,\qquad
f_1(\theta)=\theta^2/2+2\theta+2.
\]
F=θ²/2+θ+2，g=1，L=1，S=E Y²=2。取η=1。如果batch只抽一次层并复制成两个样本，每个样本仍单独无偏、batch仍可与pilot独立，但 \overline Y 为0或2。更新θ'=0或−2，两者F均为2，真实期望改善0；主稿的独立样本公式却给1−(2+1)/4=1/4。缺失协方差项造成错误。

这不是要求新增测试，而是说明必须沿原校准合同实施。若采用无放回、相关批次或复用pilot，应独立证明对应二阶矩上界，不能默认使用(n−1)M这一表达式。

## 9. 至多4组的接法：成立

令p_s=π_s^train，固定组i，p_i=Σ_{s∈i}p_s>0。先按q_i选组，再按p_s/p_i选组内状态。有效状态采样概率q_i p_s/p_i；完整梯度权重正是p_i/q_i，而不是再次乘p_s。
\[
H_i=\nabla f_S,\quad
E H_i=\sum_{s\in i}\frac{p_s}{p_i}\nabla f_s,\quad
A_i^{true}=p_i\sum_{s\in i}p_s\|\nabla f_s\|^2.
\]
该A通常不等于p_i²||E H_i||²，也不等于简单相加原A_s；文中要求重新校准二阶矩正确。可用G_i=max_{s∈i}G_s作确定支持界，组内抽样/梯度/实际返回成本均计入该组。

分组与组内law应在pilot前冻结。零权重组可以不采样，但其源图节点及风险/部署验收仍在原问题中；不能借此删掉反事实合法动作或移除风险检查。N≤4是引用实现的既有限制，不在本审阅中扩大或重跑。

## 10. 数值更新、安全步长与校准

原稿明确未投影及全部线段在合法域内，方向正确。按固定floors可取
\[
B=\max_i p_iG_i/l_i,\qquad \|\overline Y\|\le B.
\]
ηB不跨每个约束边界，是保持实数参数几何和全部合法行clip裕量的充分条件；若当前点在某边界，不能保证正步长。原integer export门仍应实际逐项核，不能只检查理想参数。

**当前不能给实际F64更新套用精确Δ。** 若真实写回
\[
\widehat\theta'=\theta-\eta\overline Y+e,\quad \|e\|\le\rho,
\]
且所有相关线段仍满足L_F，则一种足够的修正为
\[
E[F(\theta)-F(\widehat\theta')\mid pilot]\ge
\Delta_{\rm lo}
-(\sqrt{m_{\rm hi}}+L_F\eta B)\rho-\frac{L_F\rho^2}{2}.
\]
这是将g·e、交叉项和||e||²分别包围；安全距离也应使用ηB+ρ。ρ必须覆盖softplus/梯度计算、importance乘法、batch累加和参数写回相对理想更新的全部误差，不能只计算最后一次加法。

若没有这样的包围，可将数学Δ保留为理想参考，实际源另外以合法前后目标包围核下降；它仍不能自动取得上述期望下降数值下界。此处是未来实现缺口，未宣称已有更新错误或要求重跑旧拟合。

当前θ的pilot身份、同时系数事件、独立新batch、多轮δ_t预算均与校准原稿相接。参数变化后，不能仅因encoder/law未变而复用旧m_lo/m_hi。确定性支持界可以在已证明的统一域内复用。

## 11. 候选接受与最终边界

训练降低的是上界，实际NDU可以不增；主稿已经明确，不能把它改写成策略改进定理。每次候选须先冻结完整参数与原整数consumer，再评价同一个完整策略的EP11值和各输出风险。

原有限law有理包围可确定性核新值lower>旧值upper；若以后改用抽样置信区间，必须有覆盖数据选择候选及多轮接受的同时/条件保证。不能用当前batch误差率替代真实风险，也不能把训练期望改善当每个候选通过。首次分歧风险界是可用的充分保证，不是风险最优性证明。

本次原源码引用仍是名义固定成功服务law；没有新encoder/模型/真实运行数据。原1920 Reader、960 scores等只是在完整240行和原8组件成立时的计划数量。没有推断新joint96已经归档成功、其240行可表示、pilot校准有效或新权重已导出。

建议在开展新实际前补齐F1/F2及固定量化裕量语句；实际数值入口必须选择并记录浮点误差处理方式。其余已核核心推导可保留，不需要新增SMT、重跑oracle、改变风险预算或修改原selector。
