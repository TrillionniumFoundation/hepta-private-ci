# g_z=0 的最窄递归 target：真实采集缺项与可复用数值核

范围：只读核对固定 L 提交 f736b280ced10b7ccdbf2df616cae32ebc12649d 的 owner/数据接口，并给未来采集契约。没有新源码、拟合、采样或执行。此处 b=g_z=0；完整伴随和一般路径目标沿用 general_ndu_parameter_edit_contract_zh.md，不再推一套新 solver。

## 1. 最小精确目标及一步标签

先固定 behavior/continuation policy、信息滤过、效用单位与有限时域，限定真实 driver 为

\[
g(s,y,z)=a_sy+c_s,\qquad a_s\le0,\quad |a_s|\le A,\quad |c_s|\le C.
\tag{1}
\]

这是一个明确的非 entropic affine-y 子类，不是任意非线性 NDU。a,c 渐进可测，终局 |ξ|≤M，全部成本在 c、ξ 或另行声明的事件算子中恰计一次。可以用固定时点，或有限个有界停止时点 τ_i；要求同一真实滤过、τ_i≤τ_{i+1}、终止总时长≤H，以及相应解/乘积可积条件。

给同一实际路径的完整一段定义

\[
D_i=\exp\!\int_{\tau_i}^{\tau_{i+1}}a_sds,\qquad
B_i=\int_{\tau_i}^{\tau_{i+1}}
\exp\!\left(\int_{\tau_i}^s a_rdr\right)c_sds.
\tag{2}
\]

则 0<D_i≤1。令 T_m=ξ，T_i=B_i+D_iT_{i+1}；逐段展开乘积正好得到整段积分因子回报，所以 U_{τ_i}=E[T_i|F_{τ_i}]。等价的一步式是
U_{τ_i}=E[B_i+D_iU_{τ_{i+1}}|F_{τ_i}]：D_i、B_i 对 F_{τ_{i+1}} 可测，条件 tower 给该等式。随机 duration、费用与 successor 不能拆成独立边际。

若用冻结 continuation \bar U，实际 selected-action 标签是 B_i+D_i\bar U(next information state)，与真实一步值的误差至多 E[D_i|\bar U−U||F_{τ_i}]。纯 terminal 段使用实际 ξ。下一状态必须是正确的信息态；不能以任意下一条 feature 代替。离散事件费用、reset 或 STOP 跳跃要用其声明的边界组合，不能无定义地塞进连续 c ds。

最窄常系数段 a=−δ、c=κ、δ≥0 有

\[
D_i=e^{-\delta\Delta_i},\qquad
B_i=\begin{cases}\kappa(1-e^{-\delta\Delta_i})/\delta,&\delta>0,\\
\kappa\Delta_i,&\delta=0.\end{cases}
\tag{3}
\]

δ 的单位是时间的倒数，κ 是效用/时间。该式需要真实 Δ_i 及既定效用时钟；把数据收件延迟代成 Δ_i 会换目标。若只有一个预先固定的确定时段和 terminal fact，(3) 只是对原终局标签的已声明 affine 转换，无需新 stochastic innovation；它尚未形成多步 transition/continuation 数据链。

## 2. 当前哪些字段确实存在

| 固定 L 的源码 | 实际保存/验证的内容 | 尚未表达的递归事实 |
|---|---|---|
| hepta-learning-ledger/src/model.rs，AuthenticatedDecisionRecordV2 | episode、policy/run/objective、所选 action/propensity、签署 support | 没有 Decision 开始时间、段结束或 successor 指针 |
| 同文件，AuthenticatedOutcomeRecordV2 | 当前 terminal value/units、观测与最终确认时间、延迟窗口、修订 ancestry | 没有与某个执行段配对的 B/D、生成时长、后续 state 或 continuation artifact |
| hepta-agentd/src/cell_decision_source.rs，Manifest | 原 Cell commit/admission、完整 semantic input、request_monotonic_micros、deadline、frontier | 没有真实结束段或起点→successor 的 typed 关系；旧 schema 拒绝未知字段 |
| hepta-agentd/src/cell_terminal_cohort.rs | 完整 Dataset、每个 Decision 的 Memory/Cell、同 episode 唯一当前 terminal Outcome | 明确拒绝同 episode 的第二个 Decision；多样本 cohort 不是多步 episode |
| hepta-ndu/src/recursive.rs | 纯函数 UtilityEvent.instant/discount，最多512步，序号/摘要/域检查 | 调用者提供数值；注释明确来源/动作/Observer 由上游认证，不生成该认证 |

Decision 并不带一个可与 Outcome Unix 毫秒直接相减的已认证开始时刻。Cell 的 monotonic 微秒、Outcome 的 observed_at、以及 latest_observable_at 的成熟窗口也不是可互换时钟。现有 Cell receipt 中推理成本可作真实资源证据；它不会自动等于整个环境/生成段时长，或自动变成 (1) 的效用 κ。

## 3. 新采集必须在什么关系上落地

以下是待实现设计，不是已注册 API。一个私有 owner-derived Segment observation 至少应绑定：

| 项 | 最小内容与实际约束 |
|---|---|
| 起点 | 原 Decision event、对应 Cell operation/commit、实际选择前 frontier 与 feature profile，保留真实 selected propensity |
| 终点 | 同一 episode 的明确 successor observation/下一决策关系，或 terminal Outcome 的当前修订；不能从邻近序号推断因果 successor |
| 时间与费用 | 同一被声明 clock domain 的 start/end/Δ、过程实例身份、实际费用原件与单位；跨设备时钟须另有已验证映射 |
| 系数 | 事先固定的 a/c 或 δ/κ 目标 profile、参数版本及使用范围；观测-dependent coefficients 的路径配对来源 |
| continuation | 固定值函数 artifact、generation、policy、输入/normalization、目标单位；terminal 分支直接引用实际 Outcome，不假设一个零尾值 |
| 完整性 | 原全 Dataset/Memory sources、所有原签署关系、段顺序/非重叠/实际终止、明确 horizon caps；未知/未完成段不能从 receipt 中剪掉 |

可复用现有 Memory 发布、Generator/Observer 的签署接口及 J 的完整来源读取，但必须为未来新关系明确内容 schema、签署 domain 和 Replay parameter scope。D 的旧原始 manifest、签名与旧 grant 不包含这些新语义；后补一个摘要不使旧记录追认成已采集 transition。

首次实现可只允许一个明确 clock domain、一个固定 a≤0 profile、有限段数、terminal 完成、相同 encoder/behavior run；无需新增 Brownian 创新观测。真实 continuation 值阶段再加入 successor 信息态和独立 current-loaded critic 的匹配。新旧 policy/law 不能靠记录同一个 artifact 名称自动等同。

更正与撤回作用于整份 frozen source closure：同一个实际段更正 B/terminal 时，以同一稳定段 sample ID 替换旧样本内容，不能作为额外样本双计数；后续真实 Dataset 的合法重新冻结也不自动保留原 iid/可预测抽样假设。当前性复核仍须在实际来源 I/O 后取真实 clock。数值目标改善不产生使用或行为采用资格。

## 4. 现有递归数值核可以复用到哪里

evaluate_recursive_utility 的精确已实现语义是逐步
U[k]=project(instant[k]+discount[k]U[k+1])，有 Q32 乘法舍入；它要求 discount∈[0,1]。因此 (1) 的 a≤0 是一组方便的兼容充分条件；a>0 的一般线性 BSDE 可能 D>1，不能把 D 裁成1。该函数不计算指数/积分，也不验证连续时钟。

在冻结离散 target 明确采用这个 projection 时，它是该离散目标的数字实现；若目标是 (1) 的未投影 BSDE，必须另证明投影不改变结果，并计入 D/B 的编码、积分和乘法误差。源自 true path 的 |T_i|≤M+CH；当 M+CH 加统一数值余量仍≤8 时，可为当前 Q24 label 范围提供一个保守充分界。这个界不免除每个实际候选的 checked arithmetic 和参数/输出域检查。

该 M+CH 界只针对完整 true-path backward T_i；若标签采用 bootstrap B_i+D_i·barU，须另核 barU 对应剩余 horizon 的界，或显式加入统一 continuation 误差余量。仅 barU∈[-8,8] 不足以保证新标签仍在±8，正的段费用 B_i 就可能使其越界。

仅在某条路径回执 projection_count=0，不代表所有将来状态都不会投影。若路径越界，不可为复用旧数值器而静默裁剪；若有独立投影误差界，也须作为目标近似记账。空路径或已完成吸收分支应走明确 terminal 处理，不能绕过该纯函数当前非空 events 要求。

因此眼下最小工程缺口是“签署的执行段及其 successor/terminal 来源”，不是再写一个返回 instant+discount*value 的 wrapper。只增加数值函数、从日志猜 Δ 或把多个独立 episodes 排成一条链，都不能完成这个缺口。下一步若写源，应先闭合最窄段事实采集和冷读绑定，再接现有数字核与 matched target learner；本稿没有宣称该来源链或一般 NDU 学习已经实现。
