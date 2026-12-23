# Belief / NDU 新实验的独立审阅

日期：2026-12-22。审阅者：`weight_space_research`。此报告记录代码与数学审阅，不把解析反例或功能测试当作模型能力实验。

## 已完成的统计修正

`hepta_cohort_metrics.py` 的点估计是每输入行等权。独立区块只决定重采样单位，不会自动把每个 episode/world 改成相同权重。输出现在明确列出这一估计对象、所有区块行数与是否等权。一个差额为 10 的单行世界，和一个有九行、差额均为 0 的世界，逐行平均为 1；若每世界先计算完整效用，再一世界一行，等世界平均为 5。非线性 NDU 不能用逐步效用平均代替完整轨迹计算。

还修正了固定基线子群的区块采样：以前筛掉没有该子群样本的区块；现在所有子群复用完整面板区块集合及相同抽样序列。包含零子群质量的区块仍被抽样。若稀疏子群产生零分母，输出未定义次数、保留点估计、不输出置信区间。16 项功能测试通过，包括不等长区块、稀疏子群和对未修改官方 FCS 源码的 317 行协议样本对照。

128 世界接入规则为：每个 world/law/候选一条完整 expected-payoff 记录，同一 law 与 IID/OOD 域分别报告。全局 mixture-CVaR 与风险效用另行精确计算，不冒充逐世界可加目标。若所有基线都合法完成，`base-valid` 等于全集，`base-invalid` 为空；不能把低收益世界临时定义为无效世界。不同 law 是同一环境的不同模型化评估，不是额外的独立世界。

## 已核实的输入信息流

已独立读取被冻结的 `joint_deploy.py`。对当前 `renewal` 模型，`represent` 只使用 checkpoint 中的固定转移表、公开初始先验、公开未来时长与 drive，以及已完成的观测历史。预测库三个 horizon 各含阈值 `(-0.5, 0, 0.5)` 的正类概率；`bank[7]` 对应 deadline 6 的零阈值正类概率。末层 Belief 不反馈到 mass/bank。

因此，在物理参数与 continuation Q 保持不变的 Belief 编辑中，`bank[7]` 可作为模型自身 law 下的解析目标。它不是独立 truth-law 的 posterior。`bank[7] ± 1e-10` 至多是预声明的数值包络，不能被描述为未知环境下的统计置信区间。

原 loader 会载入 truth NPZ；载入本身不证明候选泄漏。正式实验还须通过调用流确认候选生成、拟合、选择与 runtime guard 不读取 evaluator 的 truth posterior 或结果。

## 找到并推动修复的 Brier / terminal payoff 反例

审阅版本 `belief_intervals.py` 的 SHA-256 为 `87c8001cd8a780ca987f60eaef635a4c47073057776e0c191eaccbabfad9ce66`。已实际调用该版本 `guard`，记录保存在 `results/guard_review_counterexample.json`。

取父 Belief `p0=0.4`，模型 posterior `q=0.48`，候选 `p1=0.55`，固定 Q 为 `[0,-1,-1,-1]`，六动作均合法。原 joint guard 允许 Put 改成 Call。期望 Brier 从 `0.256` 降为 `0.2545`，但终端 payoff 从 `+0.04` 降为 `-0.04`。停止类别没有改变，收益仍然下降。

Brier 差额的精确式为 `(p1-p0)*(p1+p0-2q)`。它允许候选越过 q，甚至越过 0.5。故 Brier 非劣与停止类别不变不足以推出终端收益非劣。

若希望额外保证整个 posterior 区间上的符号收益，Put → Call 必须满足 `q_lower >= 0.5`；Call → Put 必须满足 `q_upper <= 0.5`。边界取等号时只承诺收益相同，并沿用实际动作 tie-break。

此问题已即时通知作者与 root。作者随后加入 robust-sign 判据，保留 `joint_no_sign` 作为预定消融，并报告包含反例和双向翻转的 7 项测试通过。独立复核修复后 SHA-256 `d508643e20be33c4650f199d58aa5cfe4ca147481ea1fbd7bb816ea8fdfce4f6`：同一反例投影到 `0.49999999999999994`，保留 Put，Brier 降至 `0.25`、payoff 保持 `0.04`。修复回执已附在原反例文件内。

## 可以成立的分布级结论及前提

如果所有可达状态均保持原 continuation/STOP 动作、原 submission 仍在同一时刻终止，而且只有在整个有效 posterior 区间支持更优符号时才翻转 Call/Put，则两策略具有相同路径、终止时刻与费用。对每条终端路径，修改仅能将 payoff 质量从 `-1-fee` 移到 `+1-fee`，不能反向移动。每条路径的一阶随机占优在混合后仍成立。

在这些前提下，期望 payoff 不降，loss-CVaR 不升，calls/fees/completion 相同。对非负权重的 `mean - lambda * loss-CVaR` 也有非劣结论。若目标还含 Brier 项，需要另外成立的 Brier 非劣条件。该论证是条件保证：posterior 包络必须覆盖所评估 law，状态表示、转移和费用也必须不变。它不能自动扩展为独立 truth-law、真实市场或修改 continuation Q 的保证。

当前 `guard` 用同一个 `fixed_q` 计算父动作与候选动作。若 continuation Q 同时修改，就必须独立输入真实父动作或原父 Q；否则所保护的是用候选 Q 构造的虚拟父策略。已核对新 `experiment_base.py`：父策略是冻结 E6，旧 B49 与旧 gradient49 仅修改末层 Belief 的 49 个值，其余 147 个末层值逐 bit 相同。此次只改 Belief；joint 指共同施加多个约束，不意味着共同编辑所有头部。

## 能力与成本结论的边界

在线区间投影是 controller，需要预测库、mask 和当前状态；逐状态可行区间不证明一个固定的 49 维权重向量能同时实现所有投影。实际比较必须区分纯参数编辑、参数编辑加 runtime guard，以及解析 bank 替代。后两者的额外推理与 guard 成本不能从 weight-edit 账本中省略。

若守卫使实际动作完全不变，而 NDU 改善只来自显式 Brier 惩罚下降，应表述为校准项改善与阻止策略退化，不应表述为实际 payoff 提升。实际结果应同时报告 payoff、CVaR、calls、completion、Brier 与总 NDU。

LP 和梯度对照须同一数据、参数 box、约束与目标；固定 8192 步 Adam 仍需预先声明学习率/选择规则并报告目标 gap 和约束违例。LP 对代理目标的全局最优不等于实际 NDU 最优。实际计算账本须包括预处理、拟合、候选选择及在线 guard。

已经分析过的 Fresh512 必须归入已见历史；新世界与已见历史按内容签名核对，而不只比较重命名后的 ID。64 开发世界与 128 确认世界也应内容互斥；候选、超参数、选择规则必须先于确认世界熵的取得而冻结。

## 实际 128 世界接入状态

实验作者正在准备冻结协议、64 开发世界和 128 确认世界。已核读 `experiment_base.py` 的抽样、原始 Actor 调用、147 值保护、物理可达支撑和 guard 信息流，未在这些候选路径发现 truth-law posterior 读取。完整 runner 和 history6032 来源尚待核验。尚未填写实际模型提升数值，也未据此作 promotion 决策。

## 权重可实现性与 LP 的准确含义

对固定 hidden 特征 `h(s)` 和只可改的 49 维 Belief 行 `theta`，概率为 `sigmoid(h(s) dot theta)`。由于 sigmoid 单调，一个有限状态上的闭合概率区间 `[l_s,u_s]` 可以转换为 logit 上下界，再变成线性不等式。端点 0/1 对应无穷界；严格 argmax 边界要求按实际浮点与 tie-break 单独处理，不能凭空用任意 epsilon 声称等价。

同一状态允许多个终端动作时，可行概率集合可能是两个不相交区间。例如正的 continuation Q 会把 Put 和 Call 的可选区域隔开。任意逐行选一个投影，再去拟合一个共享 theta，不保证全体行可以同时满足。即使每行区间非空，重复或线性相关的 hidden 特征也可能要求冲突的 logits。LP 应报告共享权重可行性、最大约束违例、slack 与原参数是否仍是可行点，不能只报告逐行投影成功率。

Brier 的 robust 区间还给出一个明确的信息限制：若父概率已位于不确定区间内部，那么对区间内所有 posterior 都不劣的唯一候选就是父概率本身。若要求对所有 `q in [0,1]` 都有保证，则不存在非平凡 Belief 改善。已知解析 bank 或独立校准数据提供了额外信息，才使非平凡安全方向成为可能；直接读取权重不能消除这个信息条件。

对固定数据、固定分支和 box 内 hinge/L1 代理目标，LP 解的全局最优只指这个明确的凸问题。它不是全部未来世界上的状态表示修复，也不是自动求出了全局 NDU 最优策略。Adam 对同一目标的 gap、预算与约束残差有助于区分优化器差异；未见世界的完整 NDU 才是端到端质量证据。

## 冻结前新增的两项统计问题

第一，初版 `sample` 将每个新确认世界的 signature 加入 `seen` 后排除，导致当前 128 世界为依赖的不放回抽样。即使每个 RNG stream 独立，也不能由此声称最终接受世界或区块相互独立。已建议确认阶段固定排除集为历史加开发集，保留确认内部重复并计数；否则应说明不放回依赖及相应推断限制。

第二，`directed_mixture_512.py` 评估的是全世界均匀混合 payoff 分布的 CVaR。它不同于每世界 CVaR 的平均值。例如两个等权世界，payoff 分别确定为 +1 和 -1；平均单世界 loss-CVaR 为 0，全局混合分布的 loss-CVaR 为 1。故 `mean payoff - kappa * mixture CVaR` 不能由本模块的逐行均值分解替代。

实际 cohort 将分析可加的 expected payoff 分量；全局风险效用使用完整混合 PMF 的独立结果。代码已有 `production_NDU_claimed=False`，应保留。若要声称实际生产 NDU 改善，仍需真实生产目标定义及全量成本，不得把固定风险系数网格改名为生产 NDU。

## 冻结版本复核

已在最终冻结源码核实：每proposal独立128-bit种子；phase内固定排除集并保留peer重复；确认排除history6032与开发集；SOURCE_IDENTITY外层pin在加载前核验；封存physical/forward payload在评价前读回核验；constraint rows按512行压缩分片；协议明确OOD相对原E6训练域而非本轮编辑的零样本OOD。历史6032由原Fresh512记录生成，旧fixture资格回执重建原JSONL的193024字节mirror且SHA一致。静态候选路径未见truth-law预测或结果读取。

这些修正关闭的是已指出的输入、统计口径和封存一致性问题；实际质量仍待唯一冻结运行的完整结果。LP与Adam是同数据、同49坐标、同box和同代理目标的对照，不是matched-compute；未定价的Agent/物理成本和全网络训练能力比较仍不能补零或外推。


## 正式确认完成后的独立结果

原科学作业成功后，独立核验完成 48 项真实 cohort 比较与 1,280 项精确 CDF 比较。结果与负例见 RESULTS_REVIEW_ZH.md、results/actual_confirmation/；本文件以上内容保留冻结前审阅的时间与范围，不能当作仍未取得结果。
