# HCSN 四类控制量与跨参数子细胞的最小合同

状态：静态数学推导与接口设计；没有新增运行、任务成绩或生产 API。
理论依据固定为 `770c35ce298cc06046ce1b9ce748aa5453f484e0` 的时钟／风险、Live Control 和动态随机扩展原文。[C1]、[C2]、[C3]；阅读范围见 [NDU 增量审阅](NDU_DELTA_REVIEW_ZH.md)。
本合同补充 Phase、Gamma、facts/program 与 typed owner；不同模型、数值后端和执行资格仍分别记账。

## 1. 四种接口必须分开

下表是拟议类型与字段责任，不表示当前已经有四套可调用的生产接口。

| 接口对象 | 必须声明的字段 | 对状态的影响 |
|---|---|---|
| 环境模型 `EnvironmentLaw` | latent schema、实际 F32／F64 参数身份、物理单位、有效时段、转移与发射合同 | 描述环境 X 的物理推进；修改模型描述不等于改变环境 |
| 计算服务 `ServiceAllocation` | 模式、份额 α、服务单位、实际生效区间、并发与容量限制、已发生消耗 | 推进内部计算 Z 的服务时钟；不隐式缩放环境 rate |
| 输出敞口 `OutputExposure` | 候选 artifact、输出类型、选择时刻、权重 w、组合语义、共同噪声与费用合同 | 选择／合成真实输出；若直接影响环境，另进入实际动作转移 |
| 观察动作 `ObservationAction` | 请求与来源、传感器、实际采样／到达时刻、返回值或缺失原因、条件发射、费用 | 改变可获得的信息；是否影响环境须显式建模 |

所有提案经原 owner 的合法动作、预算和期限检查，实际回执才更新已发生状态。
未执行的服务、未到达的观测或未交付的输出不能记为完成；同一费用与事件不得重复记账。
状态至少区分 `(p_X,t_physical,Z,A_service,facts,program,owner_frontier)`，单位和语义不因数组形状相同而合并。

## 2. 数值与时钟合同

### 环境物理率

采用实现中的行向量约定。已知四相环境生成元为 `Q_r=r(P−I)`，P 使质量从 i 到 i+1；r 的单位为物理秒的倒数。
两个观测时刻 τ≤t 之间，`p_minus=p_tau exp(Q_r(t−τ))`。暂停计算不暂停 X；恢复时仍使用实际物理时距。
真正的环境动作 u 若改变转移，应声明 `Q_env(u)`、实际执行时刻与回执；不能仅因编辑了 r，就声称环境实际改变。
非恒定生成元使用声明的非齐次传播，不能任意把积分平均率代入常数矩阵指数。若始终为 `Q(t)=r(t)(P−I)`，各时刻矩阵可交换，才可用 `exp((P−I)∫r dt)`；这里的累计物理率仍不是计算服务时钟。

### 计算服务份额

若 α_m 是相对同一物理时钟的无量纲份额，`A_m(t)=∫α_m(s)ds` 的单位是服务秒。
在非预见份额、存在性条件及正交通道噪声成立时，内部过程的漂移为 `α_m b_m`、扩散为 `sqrt(α_m)σ_m`，故

\[
\mathcal L_Z^\alpha=\mathcal L_Z^0+\sum_m\alpha_m\mathcal L_Z^m.
\]

证明来自二次变差 `d⟨sqrt(α_m)σ_mW_m⟩=α_mσ_mσ_m^Tdt`。共享噪声、拥塞及环境耦合须进入实际联合生成元，不能删除其交叉项后沿用此式。
服务若改用 FLOP、token 或离散 kernel step，应声明独立单位与转换，不直接填进物理 elapsed。

### 输出敞口

同一 Brownian 坐标下真正同时施加的振幅 `D(w)=σ0+Σw_mσ_m` 才产生 `D(w)D(w)^T` 的二次协方差项。
它与服务份额的 sqrt(α) 模型不同。Merton 型局部二次解还依赖正确 continuation value、费用、可行集和曲率条件。[C1]
图像／音频加权需相容的实际输出类型与 renderer；概率 mixture 需明确混合潜变量；共同祖先后验融合需联合证据合同，三者不是同一种加权。
终端 w 若依赖当时可见状态、此前转移不依赖尚未选择的 w，且费用已计入，才可使用逐状态终端选择；它不同于提前固定 w 或全过程资源控制。[C3]

### 观察动作与时间

采样于 t 的观察 y 按 `p_plus(i)=p_minus(i)L_theta(y|i,a)/Z` 更新，`Z=Σ_i p_minus(i)L_theta(y|i,a)>0`。
采样与到达时刻分开保存。迟到的过去观测一般需要联合消息或历史重放，不能直接当成到达时刻的当前观测。
若观察选择仅依赖已见历史且机制已条件化，它本身不必增加隐藏状态信息；若到达／未到达率依赖隐藏状态，该事件及等待生存概率也属于 likelihood。
给定 latent 和共同条件后独立，是同刻 likelihood 相乘的一组充分条件；没有这种分解或其他已证等价关系时，使用联合发射。Gamma 现有资格要求外生观察时刻，不自动覆盖主动感知。
forecast 只读；计算 horizon 不消费观测、不推进提交时钟，也不表示环境已经到达预测时刻。

## 3. 控制器改进的最小边界

四类控制及参数编辑只能进入同一个已声明动作／转移／费用合同。简单服务模型的线性局部 Hamiltonian 在 simplex 上存在纯模式最优点；额外线性约束下极点可有多个非零模式。
不能为得到平滑分配而临时加入原目标没有的熵或二次费用，也不能把输出 covariance 自动当作计算份额的风险矩阵。
令旧策略为 π，`Q_n^π(s,a)=T_n^a V_{n+1}^π(s)`；新策略 π′ 在近似 Q 上距最大值不超过 ε_n。若有限 NDU 算子在共同完整函数盒上单调且有 Lipschitz 常数 C_n，全部相关状态／动作满足 `|Q_hat_n−Q_n^π|≤δ_n`，则 [C2] 的逐步比较给

\[
V_0^{\pi'}-V_0^\pi\ge-\sum_{n=0}^{N-1}\left(\prod_{j<n}C_j\right)(2\delta_n+\varepsilon_n).
\]

此式要求共同目标、实际可见信息、合法动作、全部成本和同一终值；有限样本平均误差不是 δ_n。Phase／Gamma 的有限数值检查不能自动提供模型或 critic 的统一误差，更不保证严格净收益。

## 4. 不同参数子代：追溯改模与未来采用

### 追溯解释同一历史

令 H 为已发生的输入、观察、动作与时间历史，`B_θ(H)` 为参数 θ 下所需完整 belief；系统只保留摘要 `S(H)`。
存在精确确定性迁移 `T(S(H))=B_θc(H)` 的充要条件是：在允许的历史域上，

\[
S(H)=S(H')\quad\Longrightarrow\quad B_{\theta_c}(H)=B_{\theta_c}(H').
\]

必要性来自 T 是函数；充分性是在每个可达摘要等价类上定义其唯一目标值。这是存在性判据，不提供可计算实现、F64 误差或 owner 准入。
来源标识可定位实际保留的历史，但标识本身不补回未保留的输入；不要把记录身份与保留充分统计量混为一件事。

Phase 的四个数通常不是新发射模型的充分统计量：取均匀 prior，父模型每相的正、负发射均为 1/2，同刻一个正读数和一个负读数分别都留下 `(1/4,1/4,1/4,1/4)`。
若子模型的正／负相判别准确率为 9/10，两段历史的子后验分别为 `(9/20,9/20,1/20,1/20)` 与 `(1/20,1/20,9/20,9/20)`。
这是数值 p4 摘要不足的反例，不声称完整来源记录相同。重置名称、代际或新 genesis 不会使错误的目标后验变正确。
追溯改变 rate、prior、发射、encoder 或缺失机制时，需要真实历史重放或已证明的充分统计量迁移；新 encoder 所需原始输入若未保留，应明确列为信息缺口。

### 从声明时刻开始采用新未来律

若过去继续按父模型解释，latent 的完整含义不变，且切换时刻 t* 没有额外观测或状态重置，则 `p_c(t*)=p_p(t*)` 是一个分段模型的合法初始 belief。
此后使用新未来律；这不等于“新参数从历史起点就成立”时的后验。若存在已知重置／映射核 K，则采用 `p_c=p_p K`；未知 K 不得用任意复制或清零代替。
采用记录必须绑定生效时刻、父后验、过去／未来模型身份、状态映射及实际版本采用回执。
**物理环境没有改变时，编辑 belief 模型不能自动称为环境已实际切换。** 可以声明新的未来预测假设或近似 warm start，但其正确性、校准和任务收益需要独立证据。
若真实干预确实改变物理转移，须有相应动作语义与执行回执；仅修改模型内存不能证明干预已经发生。

### 可直接证明的一组有限状态迁移条件

设 M 为行随机矩阵，父子初始行分布、生成元和每种实际观察的对角发射矩阵满足

\[
M\mathbf1=\mathbf1,\quad M\ge0,\quad
\mu_pM=\mu_c,\quad Q_pM=MQ_c,\quad D_p(y,a)M=MD_c(y,a).
\]

以上条件在全部相关动作、时段和观察上成立，且每步 evidence 正，则每段共同历史都有 `p_c=p_p M`。
证明：生成元交织逐幂给出 `exp(Q_p t)M=M exp(Q_c t)`；发射交织使未归一观察更新可交换，`M1=1` 保持 evidence；对事件逐步归纳即可。
潜变量重命名的置换，以及满足这些条件的聚合，属于这组充分条件；不能把它写成所有合法迁移的必要条件。
同形状数组、相同均值停留时间或可相互转换的参数文件不提供这种关系。该证明也不保证有限精度位相等，更不表示当前 Phase API 已支持此迁移。

## 5. 哪些状态可继承

下表描述数学与系统要求；任一数学上的许可都不能绕过现有生产接口的更严格拒绝规则。

| 变化 | 可保留内容 | 额外要求 |
|---|---|---|
| 同模型影子子代 | 完整 p4、物理时间、模型内 sequence；不可变参数可共享 | 子 scope、代际与 lineage 单独建立；可变状态独立，共享祖先证据仍相关 |
| 仅角色读出、终端效用或只读 forecast horizon 改变 | 若过去的过滤律和完整 latent 语义不变，可复用 belief | 丢弃不再有效的价值／动作／读出缓存；接口仍须明确接受，不能继承任务成绩或新增执行权限 |
| 追溯改变 rate、prior、发射或 encoder | 可保留有来源的真实输入与事件 | 对子模型重放，或提供上一节判据下已验证的统计量迁移；不能仅换旧 p4 的身份 |
| 从 t* 采用未来律 | 满足同 latent、无额外信息／重置条件的父后验可作初始分布 | 声明分段模型；有状态重置时给出 K；模型采用与真实环境干预分别取证 |
| facts／原始观察 | 来源、单位、时间、作用域和撤销规则仍有效的记录 | 旧模型推导出的事实保留模型版本，不能改称新模型的原始独立证据 |
| program／连续记忆 | 状态转移语义未变的状态，或已有验证映射的状态 | 指令语义、时间常数或隐含状态变更时通常重放，或声明新初始条件并承担信息丢失 |
| Gamma／参数联合后验 | 参数空间、联合意义与过滤律不变的完整统计量 | 改先验、参数域或状态定义需迁移证明／重放；截断尾、丢弃证据及数值误差界不可盲目复制 |
| owner、时钟与去重 | 已发生的外部事实、已消费前缀及实际回执 | 子代提交身份单独建立；旧回执不授权新的外部动作，不抹去已经执行的历史 |

“足够历史”包括该模型需要的初始条件、输入、缺失事件、动作／观察时刻及有效模型版本；经证明的充分统计量可替代部分原始历史，但不是任意日志摘要都足够。
回退参数不等于回退状态。应恢复该版本合法 checkpoint 并按适用历史重放，不能把新语义的状态直接交给旧模型。

## 6. 当前 Phase owner 的真实边界

本节静态依据为 [I1]、[I2]、[I3] 的本轮保留源码；不把下述源码性质当作新测试成绩。
`prepare_phase_clone_genesis` 要求可写 owner 的当前 witnessed checkpoint；旧 receipt 在父状态前进后不能重新取得当前 checkpoint 的准备资格。
子代验证保留相同 numeric、model、runtime、clock、normalization、schema 与角色语义，只对获允许的身份、scope、代际和 lineage 字段重新绑定。[I1][I2]
numeric 包含 forecast horizon 和 max-gap，因此即使某项改变在数学上不改变过去 belief，当前接口也不会自动接受。
这条生产路径是**同模型的两个影子子代**，不是不同权重的状态迁移；也没有通过此 API 完成父代 fencing 或路由切换。

已提交的子 genesis 与“再次从父准备一个新 genesis”不同。子 genesis 提交后，父可继续推进；子代重开使用可信宿主保留的原 source／target 定义、identity、lineage 和自身实际文件，不要求父仍停留在原 checkpoint。
`read_retained_payload` 先检查头、长度、identity 与首帧 anchor；独立 witness 和完整日志的一致性由随后 `open_with_bootstrap/recover` 检查，不能只调用前者便宣称完成恢复。[I3]
identity、lineage 和 digest 是绑定材料，不单独构成认证能力。保留完整状态与回放合同，也不自动建立真实 daemon、设备、跨平台或异常断电的资格。
新的进程级回归须等其实际执行与原始日志；本合同不预授予未执行测试的结论。

## 参考与固定身份

- [C1] [计算时钟与输出风险](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/770c35ce298cc06046ce1b9ce748aa5453f484e0/research/ndu_portfolio_continuation_20261229/hcsn_compute_clock_risk_v1/COMPUTE_CLOCK_AND_RISK_V1_ZH.md)。
- [C2] [在线输出与权重编辑控制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/770c35ce298cc06046ce1b9ce748aa5453f484e0/research/ndu_portfolio_continuation_20261229/ndu_live_control_theory_v2/online/NDU_LIVE_OUTPUT_AND_WEIGHT_EDIT_CONTROL_V2_ZH.md)。
- [C3] [动态输出随机扩展](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/770c35ce298cc06046ce1b9ce748aa5453f484e0/research/ndu_portfolio_continuation_20261229/ndu_live_control_theory_v2/dynamic/basis/NDU_HCSN_DYNAMIC_OUTPUT_RANDOM_EXTENSION_V1_ZH.md)。
- [I1] [Phase journal 接口](../../../codex-rs/hepta-neuron/src/cell_journal_phase_clone.rs)，本轮 SHA256 `eb3c22d80297892c7bf6c2263ae9b1e006db48756ccc4d8ad05d0c49ec6d30ae`。
- [I2] [Phase clone 校验](../../../codex-rs/hepta-neuron/src/phase_belief_clone.rs)，本轮 SHA256 `abf04e19f74f312da4e4397a535478d7df5a8b710baf4b45b69b0af60b92a0c9`。
- [I3] [retained genesis 与读取边界](../../../codex-rs/hepta-neuron/src/cell_journal_genesis.rs)，本轮 SHA256 `0d327be4c9122cc36dfde986b3c2b400b5bffe7bf8fe861ef7bba23927f42276`。
