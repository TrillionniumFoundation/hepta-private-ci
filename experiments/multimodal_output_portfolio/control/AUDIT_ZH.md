# Hepta NDU 全模态输出组合：总审计与实现报告

审计始于 2026-12-13，执行与复核跨至 2026-12-14（America/New_York）。主线基准：`b49ecb2b7b88c95a855572b815bc514ac8413ca2`。
本报告区分固定仓库快照、历史运行资料、本轮新增执行和待验证研究假设；每项结果只在对应证据范围内成立。

## 1. 结论

用户提出的方向在数学上可以成立：encoder 初始化任务生成状态，由具有内生偏好与递归效用的主体，在真实资源约束下联合决定生成、精化、校验、模态分配和停止。
成立的对象是一个明确状态、明确执行动作、明确终值和信息结构的随机控制问题；“借用 Merton 的动态配置思想”不会自动给出全模态大模型的解析训练方法。

项目已有可用的 NDU 规格、递归算子、共享编码接口、多模态 stem、生成反馈 owner、Bellman 原语、Hepta 神经状态模型，以及历史训练和冻结权重资料。
把这些工作统称为“只有文档、没有训练或没有 Bellman”不准确；把它们统称为“已完成可训练的全模态基础模型和全局最优组合”也超出了证据。

本轮已闭合的受限问题包括：可分四变量组合的精确 LP/QP；已知有限模型的预算、反馈、递归 CE 与 STOP 联合求解；完整行动值经 Q32 送入实际 HIA 原生动作选择器的执行一致性。
本轮 Colab CPU 运行通过 15 项测试，并产生六组有限控制基准；HIA 原生核完成独立的 512 输入核验，另完成 978 个模型—状态对的 Bellman 桥接。
另完成九项精确代数/有限枚举 witness，涵盖 NDU 的局部 Merton Hamiltonian、执行时钟和特权未来标签等语义边界，见 [最新收据](results/semantics_v3.json)。它们不属于神经训练收益证据。
六组小型神经训练及六组冻结生成器上的因果 controller 重拟合均已在 Colab T4 完成。原反馈未胜强固定；因果修正相对匹配 privileged 两阶段主对照没有正收益，相对强固定的 IID 三 seed 全负，有限 OOD 正均值仅由 seed 23 驱动，详见 §6.3–§6.4。全部产物已核对、资源已释放。真实大模型、learned critic 的稳定任务收益、完整实测成本、递归风险与 Hepta 特异优势仍未闭合；下一步架构与有界验收见 [ARCHITECTURE_ZH.md](ARCHITECTURE_ZH.md)。

随后完成 12 组冻结初态的残差训练及因果控制，原始数据和 24 份新权重均已推送。固定文字细化在独立开发验证上 12/12 组净胜 STOP，但动态控制四组均未通过强固定对照门，封存 test/OOD 未打开，详见 §6.6。新四 u64 查询预算核另取得限定 Core/x86/ELF 模型内的全输入精化证明；这不升级旧 selector 的证明域，也不提供大模型效果或速度保证。

## 2. 清点范围与审计覆盖

| 固定范围 | 观察结果 | 准确含义 |
|---|---:|---|
| 主线 Git tree | 12,550 个 tracked blob | 完整树清点；不等于逐行语义审查 |
| 远端 heads 快照 | 5,803 个分支 | 完整引用清单；不等于逐分支构建和实验复现 |
| 不同分支 tip | 5,644 个 commit | 不同 tip 身份；不等于独立功能或完成单元 |
| HIA 命名 refs | 302 个 | 分支名匹配统计，不能写成 302 个 HIA 源码文件 |
| source-binding/module 登记 | 40 项 | 登记的模块边界，不是 40 项能力均已部署 |
| `production_implementation=true` | 2 项 | `objective.compiler`、`cognitive.store` 的登记声明 |

数据与哈希见 [审计范围](results/audit_scope.json)、[树和模块清点](results/source_inventory.json)、[完整远端 refs 快照](results/remote_refs.tsv.gz)。
“2/40”不能换算成项目完成 5%，文件数、分支数、测试文件名数量也不能换算成研究完成百分比。
固定主树的 `.hia` 扩展名计数为零，只描述该树及该扩展名；外部 HeptaRuntime 的 HIA 部署能力已由本轮独立实测检查。

相关深审覆盖开发与 readiness 规格、40 项绑定、NDU/P/U/Z 约定、共享 encoder/stem、Hepta QVI 状态、MP1 与反馈预算、Bellman 和 tabular world model、三个相关历史 tip，以及八份保留报告。
本文没有声称审读全部 12,550 个文件的每一行，没有运行全仓 Rust CI，也没有逐一验证所有 5,803 个分支。

相关分支必须与主线分开解释：

- `fix/rust-consolidation-ndu-output-portfolio-20261212-5905` 固定为 `5c4834fb92b10d0baa9f8ab05c43b9b11136ee0a`，相对基准已分叉，主线独有 3,140 个提交、该分支独有 4 个。
- `research/ndu-portfolio-candidate-20261109-4117` 固定为 `d13761500aba28634238ec23fb1d62eae5cf81ec`；`engineering/ndu-portfolio-04-bindings-20261109-4117` 固定为 `1484eace12d4d14001d7ff3c4dcb144d8fd3e020`，二者同样已与主线分叉。
- 新增 `control/` 参考实现和报告不能倒算为上述历史主线已经具备的能力；历史运行报告也不能倒算为本轮重新完成的训练。

### 2.1 审计期间的主线增量

最后一次 [07:38:52 UTC 复核](results/repository_status_at_delivery.json)显示 main 仍为下述 7c2c37af；blocking-ci/postmerge-ci 仍 queued，动态 Push on main 为 in_progress，不能宣称全仓 CI 已通过。该状态快照在最终报告提交之前采集，研究分支的后续报告提交由 PR 最新 head 标识。

[增量证据](results/main_delta_20261214.json) 记录截至 2026-12-14 06:02:07 UTC，主线已到 7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6。相对原审计快照 b49，仅新增 3 个可达提交，实际修改 shared_encoder.rs 及其测试两个文件；这是一次功能修改、重锚及合并历史，不是三项独立研究成果。

新实现增加私有成员索引，保持公开 Cell 顺序、第一次重复错误、验证优先级、一次编码和共享 feature 所有权。重复检查的比较次数由 O(n²) 改为 O(n log n)，成员查询由 O(n) 改为 O(log n)，增加 O(n) 索引存储；没有实际速度测量。NDU、Bellman、QVI、绑定及研究规格未改，原数学与模型能力结论保持。

由于没有文件增删，12,550 个文件的树计数保持；原先的远端分支/tip/HIA 命名统计没有重清点，不改标为当前引用数。新主线主要 CI 在上述时刻仍 queued；原 b49 的 blocking/postmerge 已 cancelled、CodeQL success。没有全仓 CI 全部通过的证据，也不能把取消解释为新增代码测试失败。此处只审读增量源码和测试，没有重新运行 Rust 测试。

[追加状态收据](results/final_repository_status.json) 记录 2026-12-14 07:09:14 UTC 主线仍为 7c2c37af…；blocking-ci 与 postmerge-ci 仍 queued，dynamic Push on main 为 in_progress，尚未全绿。这是后续观察，保留上面的 06:02 历史快照。

## 3. 主线已经具备什么

下列代码链接全部固定到所审主线 SHA；“具备”指可定位的实现或规格，不替代当前部署和真实任务效果证据。

| 组件与固定源码 | 已有责任 | 研究边界 |
|---|---|---|
| [DEVELOPMENT §7](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/docs/DEVELOPMENT.md)；[NDU FBSDE](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/docs/learning/NDU_FBSDE_SPEC.md) | forward 为内生偏好 P，backward 为递归效用；主体是 System/Domain/Agent/Episode；固定外部目标 J | 单个 neuron 不是 NDU 主体，生成 latent X 不能直接改名为偏好 P |
| [recursive.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-ndu/src/recursive.rs)；[sngr_affine_shadow.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-ndu/src/sngr_affine_shadow.rs) | 标量有限时域 Q32 递归，以及限定标量 affine FBSDE shooting reference | 前者是零噪声有投影基线；后者是限定 shadow 域，不能拼成一般随机 NDU 求解保证 |
| [conditional_moments.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-ndu/src/conditional_moments.rs) | 给定 conditioning stratum 下的居中矩估计 | 估计器存在不证明状态可识别、未来无泄露或样本外 covariance 正确 |
| [shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-neuron/src/shared_encoder.rs)；[multimodal_stem.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-neuron/src/multimodal_stem.rs) | 单次 driver 生成共享 immutable feature；stem 按模态做有界 Q24 affine 投影、拼接及 missing mask | stem 消费已有 feature vector；接口本身不是训练好的通用原始媒体编码器 |
| [modality_portfolio.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-ndu/src/modality_portfolio.rs) | 固定 MP1 下的四模态 refine/emit、预算与反馈握手 | 消费外部 value，不在此 owner 内求一般组合 Bellman 最优值 |
| [feedback_generation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-ndu/src/feedback_generation.rs) | Emit/Refine 选择、登记成本扣减、必须收到新执行反馈 | 登记成本的执行账本不等于跨 GPU/服务已校准的成本模型 |
| [Bellman lib](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-bellman-operator/src/lib.rs)；[reference](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-bellman-operator/src/reference.rs)；[world_model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-bellman-operator/src/world_model.rs) | 已有 `evaluate_bellman_reference`、`fit_tabular_operator` 和 action-conditioned 表格转移/结果原语 | 不能声称全仓没有 Bellman；已有原语也不自动构成真实多输出、递归风险和停止的完整链路 |
| [hcsn_qvi.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-neuron/src/hcsn_qvi.rs)；[continuous_time.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-neuron/src/continuous_time.rs) | 166 参数、8 cell 的研究 CPU 模型，保留 active/age/escape/boundary 状态；连续时间区间及 checkpoint 契约 | 具体神经动力学与协议，不是通用大模型或任意 QVI 求解器 |
| [weight_edit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-neuron/src/weight_edit.rs) | 冻结 feature 的 affine head 编辑与保留约束 | 限定线性子问题可直接求解，不意味着所有 encoder/decoder 参数都能免训练闭式求得 |

MP1 已登记总预算 351,232、初始化 3,584、最终 decode 330,240、一次 refine 8,704、最多两次 refine；这是具体 profile，而非开放规模的资源分配器。
从工程上可沿已有接口接入新控制器，保留 immutable 输入、执行反馈和资源账本，不需要重新发明这些责任边界。

## 4. 数学可行性、反例与新增解法

### 4.1 正确的控制对象

建议状态为 `S=(输入上下文, 生成 latent X, Hepta 完整状态 H, 偏好 P, 剩余预算 B, 风险/对齐状态)`。
encoder 给出 `h=E(x)`，再给出 `X0=I(h, noise)`；偏好 P 另有自己的状态演化，终局成功标准 J 保持固定。
对标量、Markov 闭合、满足比较原理和可积性的扩散 profile，递归效用对应：

$$
0=\partial_tV+\sup_{a\in\mathcal A(s)}
\{\mathcal L^aV+f_J(t,s,a,V,G_a^\top\nabla V)\}.
$$

STOP 给出终值障碍；first-passage 后的 reset 必须保留 continuation，等待与 refractory duration 必须计时和计费。
动作只能依赖当前已获信息；decoder 所需资源要预留。详证、必要假设和跳跃过程边界见 [THEORY](THEORY_ZH.md)。

Merton 常系数 CRRA 特例的 `π*=Σ⁻¹(μ-r1)/γ` 可作为已知答案，但依赖正财富、线性持仓收益和特定效用。
计算预算通常只消耗，语义输出一般不能线性交易或相加，因此该闭式权重不能直接当作全模态训练公式。
若 w 表示独立过程的计算时间份额，噪声缩放是 `sqrt(w)`；把它误写成混合增量的 `w`，会在两过程半对半时把方差 1 错算成 1/2。
多模态投入的内点最优应来自真实互补、非线性服务、并行硬件或约束，不能由错误的风险公式制造。

### 4.2 历史组合分支的两个具体问题

[5c4834fb 的 output_portfolio.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5c4834fb92b10d0baa9f8ab05c43b9b11136ee0a/codex-rs/hepta-ndu/src/output_portfolio.rs) 按分数排序、尝试满 cap，超限便拒绝该项，剩余权重 idle；没有状态转移和反向递归，其自身定位也是启发式。
单候选收益 1、单位权重成本 2、cap=1、预算 1、其他惩罚为零时，满额不合法而返回零；可行 `w=1/2` 的收益为 1/2。故连这一变量 LP 都不能给出最优保证。
其 covariance 接纳还要求对角占优。三维矩阵对角为 1、非对角为 0.9，特征值为 2.8、0.1、0.1，是严格正定，却会被该规则拒绝；这属于支持域过窄，不能称作矩阵本身不定。

新增 [portfolio_qp.py](portfolio_qp.py) 在至多四个可分变量、0≤cap≤1、总权重≤1、至多两条额外非负线性资源约束、严格 SPD 的域内，以 Fraction 枚举活跃 KKT，或在 gamma=0 时完整枚举 LP 顶点。
可行性、非负乘子和严格凹性给出全局证书；活跃法锥的独立生成集证明枚举完备。它解决上述半额反例，并接受合法的非对角占优 SPD 矩阵。
它未实现任意候选中选最优四项的基数约束、整件输出、固定启动费或一般非线性 NDU；证书针对声明的有理数输入，不替代参数估计误差。

### 4.3 预算递归与时间一致性

新增 [finite_control.py](finite_control.py) 将每模态进度、urgency、剩余整数预算纳入状态，对全部合法 refine 和 STOP 完整求解。
终值含平均模态质量及跨模态乘积；即时效用扣 urgency 定价的 refine 成本，条件 continuation 使用固定风险系数的 entropic CE。
decode 在每条路径上保留并计入物理成本，本版没有单独的 decode 效用价格；两种账目必须明确区分。
正整数 refine 成本使预算严格下降；单调、现金平移不变的 CE 允许反向归纳。理论最优性限定于给定转移、效用和状态；实现数值仍有浮点与小风险展开误差。
期望预算的 Lagrange 解不自动满足逐请求硬预算；有整数动作时，凸化对偶还可能有正间隙。[RELATED_WORK](RELATED_WORK_ZH.md) 给出主源审查和完整反例。

## 5. 历史实验：已有积累与正确解释

### 5.1 八份材料与 checkpoint 的证据身份

下表来自本次只读取得的 `legacy_reports.json`；SHA-256 前缀用于区别同名文件，完整哈希保留在原资料索引。
这些是已存在的历史记录，不是本轮云实验；保留记录的复核成功，也不能替代重新训练或独立的新样本评价。

| 编号 | 原资料标识 | SHA-256 前缀 | 能支持的事实 |
|---|---|---|---|
| H1 | `Hepta_NDU_Output_Portfolio_R11_20261212/result.json` | `7d51ac9c0aab` | 36 个方向的数值检查与四组比较；指标含义仍须与该实验源码一同读取 |
| H2 | `Hepta_OP13_a3246fc5/report.json` | `6e4adc077137` | 2/3/4 三种配置各 160 样本的多基线结果；未命名数组不能凭正负号猜测好坏 |
| H3 | `Hepta_Output_Portfolio_R11Q/frontier/README.zh-CN.md` | `aa7db6cffba7` | 冻结增量解码器、可分任务组合、校准/持出风险及缩量比较 |
| H4 | `Hepta_Output_Portfolio_R11Q/optimizer/README.zh-CN.md` | `d537825f7fa2` | 已知服务律、隐藏状态过滤、停止及连续时间控制的限定数值模型 |
| H5 | `omni-v10-human-1213/finalaudit1/summary.json` | `480f447e930a` | 历史 10 组资料、8,357 个字段的归档对比记录，报告最大误差 0 |
| H6 | `omni-v10-human-1213/genrun/summary.json` | `ce46a9a3776f` | 外部既有图像/视频候选上的反馈条件化选择结果 |
| H7 | `omni-v10-joint-13-b/dev_select.json` | `0998dc1bf2fb` | 87,012、60,452、62,052 参数配置的开发集选择；记录选中 projection=1 |
| H8 | `ndu-output-portfolio-46f2-frozen-v1/source/IMPORT_MANIFEST.json` | `3d1ebaf8dfa2` | 从 `b06697dcd64f41ab740f00a82ea3be3b0047927a` 冻结的 14 个源文件，共 89,269 bytes |

H3 明确使用种子 17、47、83 的冻结训练权重和独立增量解码器，并从保存权重/压缩输入恢复首增量数组；H4 使用训练头的校准终点。
H7 保留小型神经模型的开发选择，H8 包含 `network.py`、`train.py`、动态控制、knapsack、spend、Bellman 等源码。
本轮 runtime 审计还直接读取 `ndu-omni-v8-kernel-v5-r1-8c8834e` 的九个 `.pt` 实物：mean/ordinary/sampled 三种配置，各含种子 19931、22541、38371。
每个约 7.87 MB，均已全量计算 SHA-256、检查 ZIP 结构并识别 129 个 tensor payload 成员；详见 [legacy inventory](results/legacy_checkpoint_inventory_public.json)。
例如 `mean-19931.pt` 的 SHA-256 为 `28df9eb0223c668b880ccd8034917bf745d6298e51661259385525754817e57a`。
这证明历史神经权重产物实际存在；此次检查没有反序列化、重训或复验它们的任务收益，ZIP 成员数也不是模型参数数量。
因此不能把项目历史描述成“从未训练、从未保存 checkpoint”；同时不能把九个历史文件重新计算为本轮新训练九个模型。

### 5.2 R11Q：缩量的证据强于分散化

H3 在 384 个校准样本上估计三路首增量均值/covariance，在既有 27 人的 324 个样本上重估持出表现；36 组任务/种子共享样本。
权重是可分业务流服务份额，最多两项非零、步长 1/64；`wᵀΣw` 指共同场景条件平均增益的场景间方差，不是单个作品混合或单请求随机路由方差。
报告枚举的 6,241 项是该三维、最多两项非零的离散可行集，不是一般连续 portfolio 的全局枚举。

在 50% 方差限额档，报告结果为：

| 规则 | 分数 | 平均用量 | 持出越限组数 |
|---|---:|---:|---:|
| 满额尝试的贪心 | 0.186524 | 0.3611 | 1/36 |
| 允许缩量的单路 | 0.213904 | 0.7031 | 15/36 |
| 两路完整 covariance | 0.214018 | 0.8312 | 16/36 |
| 两路加 50% 风险余量 | 0.208695 | 0.7409 | 0/36 |

两路相对满额贪心提高 `0.027494 [0.024827, 0.030176]`；相对可缩量单路仅提高 `0.000113 [-0.000394, 0.000652]`，后一区间跨零。
区间由演员层面先平均种子/任务、再做 8,191 次配对重抽得到；36 组越限计数不是 36 个独立试验。
这些结果主要支持修正“满额不合则全拒绝”，没有建立样本外稳定分散化收益；不同方案的实际用量和持出风险也不相同。
加余量的零越限是有限样本敏感性结果，不是未来风险保证。另有一例 Q32 通过却超过原校准限额约 `6.96e-12`；不舍入判断可消除该例，不能消除分布转移下的 16 组持出超限。

H4 已经研究过 12 类任务、27 种进度、隐藏服务状态后验与可停止控制；主合同动态值 0.22522329，最佳锁定 0.22483768，报告差值数值界 `[0.00036761, 0.00043397]`。
这是固定训练头均分、已知模拟服务律与规定过滤的结果，说明历史工作并非只做过静态均值–方差。
其内点分配来自 `λ*sqrt(u)` 服务强度；换成线性服务强度时会退化为最大边际单路。报告误差界不包含浮点外包、模型误差、抽样误差或 GPU 成本。

### 5.3 genrun 的负差是损失下降

本次直接审读 `generated.py`（SHA-256 `a1522dec8bd4d344c26cd91295356aabaaac03cd518d1bd40cafa94e8d7e2671`）和 `human_law.py`（`24a5b796f8439eb460970842359e531833af2543124f0b57eb81c27068a5cc91`）。
对 1–5 的人工评分 r，代码先取损失 `ℓ=(5-r)/4`；图像和视频损失 a、b 合成为：

$$
L(a,b)=\frac{a+b}{4}+\frac{\max(a,b)}2,
\qquad
R_\eta(L)=\frac1\eta\log\mathbb E[e^{\eta L}],
\quad R_0(L)=\mathbb E[L].
$$

实现先计算 `expm1(ηL)/η` 的期望，再用 `log1p(η*cost)/η` 还原风险分数；终端与树选择明确使用 `argmin/min`。
所以这个表越低越好，与本轮有限基准“效用越高越好”的方向相反。`adaptive-fixed<0` 应解释为损失改善。

| 风险系数 | fixed 损失 | adaptive 损失 | adaptive−fixed | 提示 bootstrap 95% 区间 |
|---|---:|---:|---:|---|
| η=0 | 0.4596048513 | 0.4380189315 | −0.0215859198 | [−0.0351902794, −0.0089832882] |
| η=1.5 | 0.5032842896 | 0.4851468169 | −0.0181374726 | [−0.0305456560, −0.0067614649] |

这两组负差、负区间是该实验内的正向结果。不能把它们归为“adaptive 失败”，也不能由它们声称胜过全部强基线。
例如 η=0 的 adaptive 比 neutral 损失高约 0.007534，区间 `[0.0000378, 0.0156267]`；相对 single、both、threshold 的相关差值区间跨零。

输入是相同英文提示下**六个图像模型、四个视频模型已经生成的候选及其评分**，每候选三条人工评分；不是在这个脚本里训练或调用新生成器。
原表含 1,600 个图像提示和 800 个视频提示，交集 743，完整记录 741；固定提示哈希分组得到 457 个训练提示、284 个测试提示，共 22,230 条评分。
adaptive 先观察一模态候选的一个评分，据此选择另一模态的先导候选，再依据两个评分选择最终图像/视频；控制树只从训练组估计，测试组用于积分评价。
同候选的先导/最终评分使用无放回经验律，不同候选和图像/视频间使用每提示内的乘积分布，然后才跨提示平均；这些是有限经验概率模型假设。
`paired` 在此接收提示索引，做 9,999 次提示 bootstrap；没有据此证明共同评审者独立，也没有把未来用户的联合分布校准问题解决。
该版约束了先导评分的观察结构，未计评分查询时延、生成 GPU 时间或逐请求 GPU 硬预算；其他 budget/coupling 实验的约束不能无依据地移植到这一组数字。

## 6. 本轮实际执行与强基线

### 6.1 HeptaRuntime 的 Colab 运行

[Colab 收据](results/cloud_finite_receipt.json) 记录真实 provider job 成功、结果已收集、资源释放确认；请求 CPU，实际分配 accelerator=`NONE`。
源 bundle 哈希固定，执行 15 项测试并全部通过；[finite_results.json](results/finite_results.json) 与收集的 stdout 具有相同内容哈希。
这是实际 Colab CPU 计算，不是 GPU 训练；有限基准记录计算时长约 15.26 秒，不能将环境启动或排队时间记成模型训练。

六组模型均有四个模态槽，风险系数 0.4，总预算 7 含 decode=1，最多六次单位成本精化。
下表从结果文件转录，效用越大越好；“优先级”穷举 24 种顺序且允许完成反馈，“短计划”穷举长度 0–6 的 5,461 个列表。

| 成功率情形 | 联合项权重 | Bellman | greedy | 最佳优先级 | 最佳短计划 | 相对优先级增益 | Bellman 期望成本 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 均衡 | 0 | 0.908073 | 0.908073 | 0.908073 | 0.820417 | 0 | 5.853120 |
| 均衡 | 0.75 | 0.844117 | 0.844117 | 0.844117 | 0.574325 | 0 | 5.853120 |
| 不均衡 | 0 | 0.869474 | 0.869014 | 0.869017 | 0.803031 | 0.000456 | 6.133956 |
| 不均衡 | 0.75 | 0.723284 | 0.722784 | 0.722792 | 0.546669 | 0.000493 | 6.133956 |
| 视频槽较难 | 0 | 0.830120 | 0.829786 | 0.829786 | 0.767124 | 0.000334 | 6.343900 |
| 视频槽较难 | 0.75 | 0.577501 | 0.577038 | 0.577038 | 0.468689 | 0.000464 | 6.343900 |

均衡两组与强基线相同，另外四组相对最佳优先级只有约 `3.34e-4` 至 `4.93e-4` 的效用增益；不能用相对弱固定日程的大差额代替这个比较。
短计划免费跳过已完成项，因此长度六不覆盖所有六次实际执行内可完成的更长预承诺列表；5,461 也不是互不等价策略数量。
这些方法共享硬预算上限，实际消耗另记；本表有成本统计的 Bellman、greedy、优先级三种策略在每组内恰有相同的期望成本，不构成所有模型都等成本的定义。
最大模型声明成本均不超过 7；这是抽象成本单位，未测神经 kernel 的真实 GPU/FLOPs/能耗。
独立的延迟互补例中，Bellman 值 0.8、一步 greedy 值 0，验证了“当前单路无收益但组合完成有价值”的机制；它没有证明真实数据存在同幅度提升。

[九项精确 witness 收据](results/semantics_v3.json) 另行覆盖 CRRA Merton 特例、递归偏好局部 Hamiltonian、时钟/混合区别、满 cap 拒绝、SPD 接纳域、逐路径/期望预算、反馈价值、encoder 混叠与 privileged lookahead。新局部 Hamiltonian 例给定 V 的导数后得到唯一极值 1/68；它没有解出 V，更不证明生成模型全局最优。旧收据保留，精确代数与上述 Colab 15 项测试、神经实验分别计数。

### 6.2 HIA 512 输入与 978 状态桥接

[HIA 原生收据](hia/native_receipt.json) 和 [核说明](hia/README_ZH.md) 记录 `direct-linux-x86_64.v1`、`self_hosted=false` 的实际部署工具链。
完成 Core admission、`hia-direct` 直接机器码 shared emission、encoding check 和 512 个冻结输入的 native evaluation；未用 LLVM codegen/外部 assembler，使用了 linker。
512 项由 480 个有限掩码/二值分数组合及 32 个边界/固定种子输入组成，并在另一进程加载同哈希 shared image 复验零差异。
baseline 与 candidate 使用相同 image，所以 `unchanged` 是预期行为结果，不是速度提升。该 11 参数、含 signed 比较的核不在部署版至多六参数 unsigned acyclic 独立 refinement 域内，不能声称全域机器码语义已证明。

[Bellman 桥接](results/hia_bellman_bridge.json) 把完整浮点行动值量化成 Q32，再调用同一真实 native 核。
六个模型各遍历 163 个全部可达状态，共 978 个模型—状态对；量化 oracle 动作差异 0，未量化浮点 Bellman 动作差异 0，六个初态计算效用差均为 0。
非法/完成模态通过不可负担成本屏蔽；两端保留相同 STOP、预算预留和 tie-breaking。512 输入与 978 模型状态是不同核验对象，不能相加冒充独立统计样本量。

同一合法动作集上，若每项完整行动值误差最多 ε，则量化 argmax 的单步 true-Q regret≤2ε；单调且现金平移不变的 CE 非扩张，H 阶段累计≤2Hε。
本例最近邻 Q32、H≤6 的纯量化项为 `6/2^32≈1.3969838619e-9`。它不包含 critic、转移模型、浮点 Bellman 或小风险展开误差；完整证明见 THEORY §3.5。
HIA 在此只执行整数/布尔预算过滤与动作选择，Python 求 Bellman；本次已验证 profile 没有执行浮点、tensor、GPU 或生成器训练，也没有执行 native adoption。

### 6.3 新训练的四输出神经原型及负结果

[完整结果](neural/results/original/result.json)、[Colab T4 收据](neural/results/original/cloud_receipt.json)、[配对汇总](neural/results/original_summary.json) 和 [独立复核](neural/ORIGINAL_RESULTS_REVIEW.md) 保留了全部结果。冻结源码 SHA-256 为 9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804；实际设备 Tesla T4、PyTorch 2.14.1+cu130，六组正式运行完成，脚本计算 28.753629537 秒。六份 checkpoint、六份样本和结果均与原 manifest 核对。这与 §5 的九份历史权重观察是不同实验。

生成器直接产出四个位置的八类符号 logits、32 个波形采样、6×6 图像像素及三帧 6×6 视频像素；合成 renderer 只创建数据。这是实际神经输出，但不能称为自然语言、自然语音、真实照片或现实视频。Hepta 与普通门控模型均有 11,512 个生成参数，原 critic 有 1,661 个参数；三种子 11、23、37，生成训练 80 步、critic 训练 120 步。普通消融替换事件/重置公式；相同参数量和 dense MAC 不等于相同特殊函数或真实执行成本。

质量为 0.55*mean(exp(-loss))+0.45*product(exp(-loss))，净值扣 0.01*MAC/18336。这是风险中性终局效用实验；生成器仍按初态与两次随机 refine 的归一化重建损失训练，没有实施一般递归 NDU/FBSDE 的联合权重训练。在线接口不接收目标。ID 只有 60 种 clean 因子组合，OOD 只有 (3,3,c) 的四种 clean 组合；64 个带噪例子不能当作 64 种独立语义任务。

| 核与数据 | 最佳固定净值 | 原反馈净值 | 反馈−固定，三种子均值 |
|---|---:|---:|---:|
| Hepta / test | 0.58907014 | 0.58818009 | −0.00089006 |
| Hepta / OOD | 0.52366598 | 0.52280480 | −0.00086119 |
| ordinary / test | 0.58811047 | 0.58722045 | −0.00089002 |
| ordinary / OOD | 0.52210108 | 0.52121105 | −0.00089004 |

六组验证集均选中空固定日程。常规 test 的 384 个反馈请求全部立即 STOP，质量与直接交付相同，却额外付 1,632 MAC，恰好解释净值下降。OOD 仅 Hepta seed37 的两例执行一次图像 refine；反馈在两种核的三个种子中均未胜最佳固定。对比均匀轮转的正差主要反映避免无益精化，不能改称超越强基线的反馈价值。

Hepta−ordinary 的反馈净值差在 test 三种子为 +0.00253564、−0.00076741、+0.00111067，OOD 为 −0.00254720、+0.00550121、+0.00182724，未建立稳定结构优势。第一组训练还包含未隔离的初始化/预热影响；三次单请求计时不是 p95，也不支持架构速度结论。

独立复核 3,072 个策略—请求记录，轨迹成本、forward-hook 汇总与预算无差异。初始工作 10,368 MAC，四种 refine 为 2,352/2,352/2,448/4,176，critic 每次 1,632，总上限 18,336。反馈策略两次 refine 只能容纳 text/audio 组合，固定日程可容纳更多组合；这是控制开销造成的可行集差异。账本不包含特殊函数、内存、标量操作或完整 FLOPs。

原 teacher 按训练样本真目标取未来最大，再回归可见特征，属于 privileged lookahead 蒸馏。它不是测试标签泄露，但也不是可执行未来策略的 Bellman target。THEORY §9.6 给出精确反例；另行冻结的 [因果修正协议](neural/PROTOCOL_CAUSAL.md) 使用冻结末步策略、独立 root 标签样本和相同容量/初始化/批次的 privileged 对照。原始负结果保留。

### 6.4 完整因果修正版：语义修复没有带来匹配主对照收益

[完整结果](neural/results/causal/result.json)、[T4 收据](neural/results/causal/cloud_receipt.json)、[完整性核验](neural/results/causal/integrity.json)、[四行汇总来源](neural/results/causal_summary.json) 和 [独立结果复核](neural/CAUSAL_RESULTS_REVIEW_ZH.md) 已齐备。冻结源 3dd126ff…在原六个冻结生成器上重拟合 controller，没有重训生成器；实际 Tesla T4、PyTorch 2.14.1+cu130，六组 complete，脚本计算 24.574041076 秒。原 manifest 中 19 个成员——结果、六份 controller checkpoint、六份 samples、六份 preview——均完成字节数与 SHA-256 核对；provider succeeded、结果 COLLECTED、资源释放确认。

下表为三个配对 seed 的平均净效用，已扣实际 dense MAC；IID/OOD 使用新噪声 505/606，不能把与原 303/404 的绝对均值差解释为方法提升。

| 核与分割 | 强固定 | matched privileged 两阶段 | causal 两阶段 | causal−privileged | causal−固定 |
|---|---:|---:|---:|---:|---:|
| Hepta / IID | 0.60716802 | 0.60635984 | 0.60634563 | −0.00001421 | −0.00082239 |
| ordinary / IID | 0.60664364 | 0.60589975 | 0.60589975 | 0 | −0.00074389 |
| Hepta / OOD | 0.51490273 | 0.51598612 | 0.51598612 | 0 | +0.00108339 |
| ordinary / OOD | 0.51333014 | 0.51534003 | 0.51532696 | −0.00001307 | +0.00199682 |

预声明的匹配主对照没有正收益：768 个请求中只有四条轨迹不同，四次 causal 净效用都较低。相对强固定，IID 两种 core 的三个 seed 全部为负；OOD 正均值均仅由 seed 23 驱动，另外两个 seed 为负。IID 的小幅质量改善未覆盖成本。causal 在 712/768 个请求立即停止；新旧 controller 容量与训练量不同，因此相对旧反馈的改善不能归因给标签修正。语义修复成立，不等于此次实验已建立性能或 Hepta 特异优势。

[独立账本复核](neural/results/causal_independent_analysis.json) 检查 4,608 个策略—请求：超预算、轨迹与 MAC、MAC 与 forward hooks、净效用重算均零不一致。[397 条真实 native 回放](neural/results/causal_hia_replay.json) 则把 causal IID 的已记录 critic 分数送入冻结 HIA shared image，量化动作不一致与相对原浮点动作变化均为零。前者验证本实验的 dense MAC 会计，后者验证记录上的量化与选择实现；两者不证明完整硬件成本、Q 准确性、全局最优或延迟收益，也不是替换策略后的新 rollout。

数据仍只有 60 个 IID、4 个 OOD 干净组合，目标仍为风险中性终端联合质量减成本。每个新策略有 3,322 个 critic 参数、240 拟合步，配对实验共享 terminal 后实际为 360 步；标签构建费用单列，不能把相同部署容量写成相同训练总费用。更详细的逐 seed 数值和成本去重公式见独立复核。

后续 [残差协议](neural/PROTOCOL_RESIDUAL.md) 与 [独立源码](neural/run_residual_refinement.py) 在执行前冻结推送，源码 SHA-256 为 ad5069bf236ee16b103a0def0dea2654886e0de7d7d24cfa521fc1cc6d67603e：固定原初态、比较 latest/initial-only 交换，并设预声明失败停止门。实际结果及未通过的门见 §6.6。完整状态、收费 query、外层训练与真实全模态验收见 [ARCHITECTURE_ZH.md](ARCHITECTURE_ZH.md)。

### 6.5 新 HIA 预算 guard：局部合同闭合与条件成本节省

新增四参数 u64 核 can_refine_after_query 判断 remaining 是否足以支付 reserved_emit、query_cost 与 min_action_cost；加法合同按无界非负整数解释。源码通过模减法与比较合取避免求和溢出，三种情况的代数证明覆盖全部四元 u64 输入。调用方仍须从非空、满足其他限制的动作集合取真实最小成本，并单独保证终局输出可行；返回 0 本身不授权 emit，返回 1 也不证明查询有价值。[合同与证明范围](hia/QUERY_GUARD_ZH.md)

[原生收据](hia/query_guard_receipt.json) 与 [证据清单](hia/query_guard_proof/manifest.json) 绑定具体 Core、object、最终 shared ELF 和独立 Core/x86/ELF machine-model refinement。后者得到 proved，五项 SMT 义务为 sat/unsat/unsat/unsat/unsat，第一项确认调用合同非空。证明限于本函数所处的无环、无符号标量域，依赖合规 SysV 调用、存活且不回绕的栈、所检查 loader 字节、abort 绑定、检查器/语义模型与 Z3；不是完整硬件 ISA 或任意 HIA 程序的证明。旧 11 参数、含 signed 比较的 selector 不继承此全输入保证。

公开包清单内 15 个成员的 SHA-256 与 gzip 解压后的原始 measurement 字节均已独立核对。另完成 512 个冻结边界/随机样例：无界成本谓词、baseline/candidate 两份 VM 与两份 native 结果逐项一致，完成与终止均确认。baseline/candidate 是同一映像，unchanged 不是速度提升；有限样例也不是全输入证明的来源。公开 build 收据标明其删改投影身份并保留原始哈希。

[神经轨迹短路复核](neural/QUERY_SHORTCIRCUIT_REVIEW_ZH.md) 覆盖 3,072 个请求，实际调用新 native guard 3,191 次，参考不一致与原账本错误均为 0。其中 119 次查询付费后只能 STOP；在当前 emit=0、query_cost=1,632、min_action_cost=2,352 的合同下，可提前结束请求，每次少 1,632 dense MAC，固定价格下净效用增加 kappa×C，约为 0.000890052356。

这仍是固定生成轨迹的条件反事实：critic 不改变生成/偏好状态或随机源，查询耗时和共享资源不改变终值，合法集合与原 runner 一致，省下预算不再用于新动作。guard 的整数/分支工作不在 dense MAC 口径内，不能称零延迟；也未执行改写后的 GPU runner 或 native adoption。短路后 causal 的 IID 净效用仍弱于强固定，OOD 正均值仍只由 seed 23 驱动。因此闭合的是预算判断与限定模型内的原生实现，没有闭合模型收益、全局 NDU 控制或端到端性能问题。

### 6.6 冻结初态残差实验：动作已有开发验证收益，动态控制仍未胜强固定

[完整结果](neural/results/residual/result.json)、[云收据](neural/results/residual/cloud_receipt.json)、[37 项清单](neural/results/residual/artifact-manifest.json)与[独立复核](neural/RESIDUAL_RESULTS_REVIEW_ZH.md)绑定同一冻结执行。真实 Tesla T4、CUDA、PyTorch 2.14.1+cu130，12 组完成，每组 256 adapter 步和 120+120 critic 步；合计 3,072 与 2,880 步，实际脚本耗时 72.622661181 秒。全部 12 adapter、12 controller、12 预定 gate 预览和原结果的 size/SHA 核验通过，资源已释放；没有追加训练或改动冻结源。

原始生成器的 11,512 个注册参数冻结，新增 5,280 个残差参数；每个 critic 255→8→5，两阶段共 4,186 参数。两臂分别读其他分支最新 latent 或初始 latent，初始参数、batch、路径日程及单动作前向矩阵相同。预算为 25,184，允许全部两步路径连同两次查询；绝对价格仍 κ=.01/18,336，没有通过扩大预算降低单位费用。这仍是风险中性、小型合成生成机制，不是递归 NDU 或真实媒体基础模型。

固定路径先由 val-select810202 选出，再在独立 val-gate810303 检查。下表是三个配对 seed 的开发 gate 均值，正数表示净效用更高，已扣该策略的实际 dense MAC。

| core / arm | fixed−STOP | causal−STOP | causal−fixed | causal−fixed 正 seed |
|---|---:|---:|---:|---:|
| Hepta / latest | +0.00142070 | +0.00038189 | −0.00103881 | 0/3 |
| Hepta / initial_only | +0.00142747 | +0.00040164 | −0.00102584 | 0/3 |
| ordinary / latest | +0.00146524 | +0.00089544 | −0.00056980 | 1/3 |
| ordinary / initial_only | +0.00147124 | +0.00083111 | −0.00064013 | 1/3 |

12/12 组的固定细化平均净增为正，范围 +0.000720918 至 +0.002378464；这是应保留的开发验证正证据，不是逐请求改善保证。全部最优固定路径都是文字：seed11 细化一次，seed23/37 细化两次。其余三个模态在这些路径中未更新，因此固定路径双臂差不能证明部署中的跨模态迭代交换有益。相对 STOP 的控制器门条件四组均满足；失败来自相对强固定的四组均值全负，且正 seed 数不足。ordinary seed23 的两个正结果保留，不把它们外推为整组通过。

程序终态为 controller_gate_failed_test_not_opened：封存 test810404/OOD810505 没有创建或评价，没有根据 gate 结果继续调参。新的噪声并未扩大原 60/4 干净因子支持。不能用新旧轮不同噪声、预算与模型的绝对均值差声称算法提升。

causal 的 latest−initial_only 在 ordinary 三 seed 均正，均值 +0.000064333；其平均质量略降约 0.000007013、平均少 130.896 MAC，净增主要来自费用下降。Hepta 对应均值 −0.000019749，两个 seed 为负。动态 latest 的两步跨模态请求为 Hepta 28/768、ordinary 30/768，确实执行了交换机会，但整体训练/推理配对还不是同一固定权重的交换因果干预。

训练成本也有实质区别：latest 每组 adapter 的 256 步为 450,428,928 dense contractions，initial_only 为 436,273,152，差 14,155,776 来自额外跨分支输入梯度传播。单动作前向 MAC 相同不意味着总训练成本相同。全部 12 组训练、树、选择、评估和 serial 的去重账本为 10,205,398,656 dense contractions，仍不含特殊函数、内存及优化器，不是总硬件 FLOPs。

[只读分析数据](neural/results/residual_independent_analysis.json)独立检查 12,288 个策略请求、1,080 项 dense 账本、所有选择/tie、门、配对哈希及 24 份预览效用，均无不一致。没有在本地重载 PyTorch checkpoint；新 runner 没有保存 raw critic scores，不能独立回放 argmax；serial 只有成本组合核验，没有逐次轨迹。上述边界不影响已记录的门判断，也不能省略。

## 7. 训练与推理应怎样实现

### 7.1 训练路线

首先冻结任务合同：给定哪些输入、必须交付哪些输出、何时算完成、联合一致性怎么衡量，以及每次请求的资源上限。
“文字/声音/图片/视频都有接口”不足以证明全模态能力；验收需要实际可解码作品、语义正确性、时间对齐和输入条件一致性。

| 阶段 | 实施内容 | 必须产出的可检查证据 |
|---|---|---|
| 真实底座与联合状态 | 接入现有训练头/冻结专家，建立共享上下文、生成状态和各 decoder；先让同一任务实际产出两种模态，再扩展四种 | 固定数据/模型哈希、真实输出样例、输入充分性与模态缺失消融；将模型能力与调度收益分开 |
| 转移与 continuation 学习 | 收集真实执行轨迹，记录状态、合法动作、成本、执行后观察及固定终值；拟合 action-conditioned 转移或 Q/U，按 actor/提示族/时间隔离评价 | 持出校准、长时域误差、OOD 行为与相同观测下的 tabular/MLP/GRU 基线；不能给在线策略喂测试终局真值 |
| Hepta 控制适配 | 让 Hepta 完整状态预测 continuation，区分 P 与 X；在相同参数容量和预算下比较普通控制器、Hepta、去记忆、去反馈、去联合项、去 reset continuation | 结构收益的独立消融；小模型能精确求解时记录与完整 Bellman 的 gap，而不只记录训练损失 |
| 联合后训练 | 控制收益成立后，解冻指定 encoder/adapter/动力学/decoder 参数，保持目标和评估器固定；比较冻结、局部适配与联合更新 | 留出任务收益、遗忘、训练成本和端到端推理成本；每次更新对应可恢复的模型快照 |

对固定 CE profile，critic 的训练目标可以由真实转移上的 `r+CE(V_target(S'))` 构造，但必须处理 bootstrap、分布偏移与部分观测；训练 MSE 小不建立 uniform true-Q 误差界。
生成参数仍需适用的似然/重建/flow、路径导数、adjoint 或 likelihood-ratio 学习信号；解析状态推进或 affine 编辑不消除一般非线性网络的训练问题。
训练时间与推理时间分别记账，偏好更新不允许修改外部成功标准。冻结 evaluator、交叉拟合和保留独立终局观测，是阻止控制器只优化内部代理分数的具体做法。

### 7.2 单次推理的执行顺序

1. 编码当前真实输入并保存必要上下文，初始化 X、Hepta 状态 H 和主体偏好 P；不注入未知最终答案。
2. 为初始化、refine、校验、通信、最终 decode/emit 登记资源；硬预算使用可执行上界或可中断的有界操作，保留终局资源。
3. 根据当前状态和已返回反馈建立合法动作集合；先检查无需查询即可确定的终止条件，需查询时支付 controller 费用，再计算包括 STOP 的完整 Q/U。不能免费隐式计算同一个 critic，也不能把未来实际质量直接当预测值。
4. 对真实可分控制使用受约束连续解，对整件/离散操作使用有限动作、整数方法或明确限定的近似策略；不混用两种成本与方差公式。
5. 将统一单位的完整行动分数与合法性送入选择器，执行被选操作，读取真实结果；共享物理工作只计一次。
6. 更新预算、生成进度、偏好/风险和对齐状态，重新求值；选择 STOP 后实际 decode、校验并交付，记录终局指标与总成本。

若系统只观测到局部生成状态，需显式 belief 或有误差证据的历史表示；把所有过去压成一个未经检验的向量不能自动建立 Markov 性。
并行生成的延迟、显存峰值和能耗具有不同聚合方式，不能统一成各模态成本的加权平均后仍声称所有硬约束成立。

### 7.3 HIA 的近期作用

现阶段可以继续用 HIA 承载已核验的有界控制核：整数预算、合法性、固定点分值比较、确定性派发和状态机。
浮点神经动力学、批量 tensor、自动微分和 GPU kernel 需要对应运行 profile、算子覆盖及端到端测量；本轮 profile 不提供这些能力的执行证据。
先固定与 Python/Rust 相同的算法和精度，再比较吞吐、内存、同步与总延迟，才能判断 HIA 是否带来收益；同 image 自比较不回答这个问题。
HIA 的价值是让已定义的计算更直接地执行与核验，不是用语言本身替代状态充分性、NDU 数学条件或模型训练。

## 8. 已闭合与仍未闭合的 blocker

| 问题 | 本轮状态 | 下一次可宣称闭合的条件 |
|---|---|---|
| 分支贪心不能给可分组合最优解 | 在新增 ≤4 变量 LP/SPD-QP 参考域闭合 | 若替换实际 Rust 路径，需完成对应接口迁移、域检查及一致性验证；当前未声称已替换历史分支 |
| 生成路径缺少完整预算/CE/STOP 参考 | 在已知有限 Markov 模型闭合 | 扩大到真实生成后，重新验证状态、转移、效用和成本，不继承 toy 的无条件最优性 |
| continuation 进入实际 native 选择器 | 旧 11 参数 selector 在六模型完整可达域桥接闭合 | 该 selector 未获全输入机器码 refinement 证明，不能继承新四参数 guard 的证明 |
| 付费查询后只剩 STOP 的预算判断 | 四 u64 合同、限域独立 native 证明及样例验证局部闭合 | 接入须保持非空合法集合、输出预留及成本合同；新 GPU runner、部署采用与实际时延收益仍需另证 |
| 真实四模态生成与共享语义状态 | 未由这些控制实验闭合 | 同任务真实四模态输出、固定独立评价、条件一致性和缺失输入测试 |
| 残差动作的可支付净收益 | 在有限合成独立开发 gate 上有 12/12 固定文字路径正均值 | 封存泛化、非文字模态收益及真实任务条件尚未闭合 |
| 动态 output portfolio 胜强固定 | 新 12 组中四个控制组均未通过；ordinary seed23 两个正结果保留 | 独立任务上稳定超过同信息、真实成本的强固定/廉价策略，不只超过 STOP 或等轮换 |
| 真实任务上的 learned critic/world model | 已完成小型冻结生成器上的因果重拟合；真实任务稳定收益未闭合 | 持出预测误差、策略 gap、分布外处理、因果状态与无未来泄露证据 |
| 逐请求真实成本与约束 | 模型账本已核验，跨真实生成执行未闭合 | 实际 kernel/服务成本、终局预留、并行资源规则与逐路径预算审计 |
| 样本外风险约束 | 未闭合；R11Q 有 16/36 持出越限 | 独立校准及持出覆盖，变化条件下的风险边界；有限样本零越限不能替代保证 |
| Hepta 特异优势与训练方法优势 | 未闭合 | 同信息、同容量、同训练/推理成本击败强控制器，置信区间和消融支持结构贡献 |
| HIA tensor/GPU 及速度收益 | 当前实测标量核范围之外 | 真实算子/profile、数值一致性、硬件执行和端到端成本证据 |

“思想可严格定义”“某个有限问题可全局求解”“真实模型有效”“真实运行更快”是不同结论，分别需要上述证据。
历史报告中有效的正向结果应保留，负向或不确定结果也应保留；不能用新增小模型测试抹去已有训练，也不能用历史 checkpoint 存在抹去当前泛化和成本缺口。
本报告的运行时长和执行范围以收据为准，没有把短任务、读取历史材料或计划中的工作称为已经完成的 20 小时连续研究。

## 9. 交付与复核入口

- [THEORY_ZH.md](THEORY_ZH.md)：完整模型假设、HJB、执行语义反例、QP/KKT 与量化界证明。
- [ARCHITECTURE_ZH.md](ARCHITECTURE_ZH.md)：完整状态、联合 latent、收费 query、外层训练与未闭合验收门。
- [RELATED_WORK_ZH.md](RELATED_WORK_ZH.md)：论文主源、已有方法及本项目可检验的新意边界。
- [有限结果](results/finite_results.json)、[Colab 收据](results/cloud_finite_receipt.json)、[九项精确 witness](results/semantics_v3.json)、[早期语义收据](results/semantics.json)：本轮控制参考及其执行身份。
- [HIA 源与实测说明](hia/README_ZH.md)、[native 收据](hia/native_receipt.json)、[Bellman 桥接](results/hia_bellman_bridge.json)：标量真实原生执行范围。
- [残差结果审查](neural/RESIDUAL_RESULTS_REVIEW_ZH.md)、[原始数据](neural/results/residual/result.json)、[执行与释放收据](neural/results/residual/cloud_receipt.json)：完整 12 组开发结果、失败门及未打开的测试集。
- [新预算 guard 说明](hia/QUERY_GUARD_ZH.md)、[原生收据](hia/query_guard_receipt.json)、[15 工件清单](hia/query_guard_proof/manifest.json)、[条件短路复核](neural/QUERY_SHORTCIRCUIT_REVIEW_ZH.md)：四参数核的证明域、样例与轨迹成本反事实，分别保留证据身份。
- 历史资料的身份、分数方向和实物 checkpoint 观察见 §5；历史结果与新增运行分别记账，不把文件存在当作新的效果实验。
