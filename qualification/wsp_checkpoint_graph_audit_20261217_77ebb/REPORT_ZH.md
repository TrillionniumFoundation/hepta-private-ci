# Hepta Weight-Space Programming：真实权重、解析结构与完整策略验证

日期：2026-12-17，America/New_York。本文汇总本次已执行的检查、数学推导、真实 checkpoint 副本实验、原生实现和失败结果。现场状态只代表注明的观测时刻；后续研究应继续沿用本目录中的原始冻结协议与曝光记录。

## 一、结论与实际进展

**直接编辑权重适合 Hepta Neuron，尤其适合可识别的低维参数子空间；目前的证据支持它减少求解与试错成本，尚不支持它已经普遍超越传统训练、提高 pocket4 实盘收益，或自动解决整个模型的能力缺口。**

本次工作已有以下具体结果：

- 核对 pocket4 真实基础模型、parent 和最新 adapter 的字节身份，确认实际图是 Laya PRICE+ACT，并区分服务存活与实际训练。
- 复现最新 WSP 工具库的数学原语、守卫、CLI/MCP 测试，开展 24-seed 受控算子对照。
- 对真实 ACT 激活、因子与有效矩阵推导选择性编辑的可达性边界。
- 审计 fit53 的解析状态转移，识别物理尺度自由度；在真实 checkpoint 副本定位并删除多余费用依赖，完整保留随之产生的价值损害。
- 求出一个在旧完整状态图上保值的 Q 补偿，并在事前冻结后检验它在新世界上的表现；泛化检验失败。
- 完成 16 train、16 validation、32 test 新世界的八臂实验。解析求解与 2,048 步 projected gradient 得到完全相同的策略和价值。
- 从保存的状态图和前向结果定位 READ−WAIT、终端 Belief 和后续传播的不同损失机制。
- 在 HeptaRuntime 新增实际编译、实际执行的 HIA 配对效用统计门；证明当前真实 Q32 NDU 聚合器的单调性。
- 为 HeptaTrader 新增显式 PRICE Brier 单位合同，完成 Python、真实 Rust native 和 Python→release binary 验证。原入口没有被静默重解释，也没有迁移生产默认调用。
- 完成联合 Q147/Belief49 的两版凸约束与精确不可行性分析；进一步证明旧固定提交方向选择存在 Gordan 矛盾，定位到约束选择而不是笼统归因于整个网络容量。
- 将必须提交方向的 Belief 修复改成最近父权重的凸 QP，取得全部 5,290 条固定 margin 约束的精确可行解；配套 Q 在 33 个设计世界的 13,452 个状态上通过完整双 law 验证，零状态退步、304 个状态改善。
- 将原生 cohort 编辑与原 Campaign/HIA 验证实际接通，在隔离合成任务上完成原生修改、完整 episode、拒绝、恢复与损坏响应重试；源码和原始失败均已推研究分支。
- 完成新一轮 64 IID + 64 OOD 独立世界、七个冻结方案的完整检验；四个主检验均未通过，完整修复仍有状态与根收益损失。
- 对保存的 Fresh128 价值完成 112,194 个精确逐状态分解与 256 个根占用恒等式核对；两套 law 共有同一组 9 个受损根世界，根动作均未改变，损失来自后续状态。
- 复现 WeightLoop 作者固定源码的 18 项测试与官方反馈示例，实际写出并重载 128 参数的输出层；区分其解析、L-BFGS 与代理程序选择步骤。
- 实际运行新的 HIA F32 参数字编辑内核 480 次，覆盖原字匹配、非法数、重叠与边界拒绝；新的 Rust owner 仍受构建及远端启动状态阻塞，不能把内核通过写成新 owner 全链已通过。

当前最有价值的路线，是把 GPT 用作结构诊断与程序规划器，再由真实张量、精确线性代数、完整策略验证和原生 artifact 管理执行。模型声称“理解了电路”不能替代因果干预或行为证据。

## 二、pocket4 上实际运行和保存的模型

### 2.1 训练服务存活，但当时没有梯度训练 worker

08:31–08:42 EST 的只读检查确认 feed、trainer、evaluator 服务存活。两次调度状态都是 COMPLETED=114、FAILED=2、RUNNING=0、ADMITTED=0，没有训练子进程、Torch/HIP 映射；GPU busy 的当次读取为 0。

直接调度状态为 HOLD_NEW_TRAINING_FORWARD_WINDOW，原因 TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT，停在 NEW_TRAINING_FORWARD_WINDOW_PREFLIGHT。这次新训练 admission 在窗口 preflight 阶段返回，未进入该轮训练的数据刷新或 source-check 阶段；独立 source-readiness 服务仍在运行。下一日历资格时刻为 **2026-12-17 17:15 EST**，并不保证届时启动训练。08:35 的资源检查没有内存压力阻塞，08:42 则出现 HOST_FULL_MEMORY_PSI_PRESSURE，不能把某个快照写成永久原因。

当前 lineage 说明每个 episode 从 configured parent 开始，并在 job 间重置 optimizer。因此 114 个完成计数不能直接解释为同一模型连续累计训练 114 轮。本次没有逐一审计全部历史 job 原件。

**下午复查：13:10:14–13:14:26 EST**，仍为 114 完成、2 失败、0 running、0 admitted；trainer/evaluator 没有训练子进程，瞬时 GPU busy=0。最新 adapter 和 configured parent 的完整 SHA 再次匹配，当前另有 `HOST_AVAILABLE_MEMORY_BELOW_8GIB`，不能用上午的 PSI 快照代替当前原因。候选实有 114 份，位于 116 个 job 目录的 artifact 子目录；首个脚本仅查根层得到 0 的原件保留，并已纠正扫描范围。大 base 只复查 header、size 与 mtime，没有再次读取 643 MB 计算全文件 SHA。详见 [下午只读追加快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8c6994883796993ee76a0d584cb0540187a28907/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/live_checkpoint/refresh_1310/)。

最新候选的 NO_FORWARD_TRIAL / NO_CONTINUOUS_OPEN_WINDOW_FITS 表示没有合适的前向窗口，不等于其模型质量已经失败。具体范围见 [现场证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/254173071bc5d342c3e4db177205869274a27321/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/live_checkpoint/)和 [lineage 追加说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/254173071bc5d342c3e4db177205869274a27321/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/live_checkpoint/TRAINING_LINEAGE_SCOPE_ADDENDUM.md)。

### 2.2 权重身份

| 对象 | 现场测量 | 解释 |
|---|---:|---|
| 基础文件 | 643,835,514 B；170 tensors；321,908,998 个 tensor 标量 | 包含 temperature 的 3 个 persistent buffer 标量 |
| 排除上述已识别 buffer 的基础标量 | 321,908,995 | 由 header 和实际 register_buffer 源码相减；没有实例化模型枚举 named_parameters |
| configured parent adapter | 9,572 B；4 个 F32 tensors；2,313 系数 | 磁盘 parent 不含 ACT 因子 |
| 最新完成 adapter | 9,988 B；6 个 F32 tensors；2,379 系数 | runtime 初始化 ACT A 和零 B 后训练 |
| ACT 有效编辑矩阵 | rank-one 的 2×64 矩阵 | 128 个有效矩阵坐标与 66 个因子系数是不同概念 |

基础模型使用 ModernBERT：22 层、宽 768、12 个 attention heads。最新 adapter 创建于 **2026-11-04 17:17:07.075 EST**，仍标记 REQUIRES_INDEPENDENT_FUTURE_EVALUATION。检查到的记录没有证明生产采用；这不代表穷尽了所有外部部署路径。

| 文件 | SHA-256 |
|---|---|
| 基础权重 | 9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204 |
| parent adapter | 52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73 |
| 最新 adapter | 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0 |
| 前一个 adapter | f8f71a43303e13208411ecfe340ee1f5e4b87c4fef33545b6deb5b530c452032 |

最新六个 tensor 的 F32 words 与历史 source_act_snapshot_4.npz 的 source factors 全部一致；parent 四个 tensor 也与历史捕获逐字一致。因此后述四态 ACT 数学分析适用于当前这些权重字节，但其输入仍是历史输入。

最新候选相对 runtime 六因子 parent 改变了 2,251 个系数；相对前一个候选，ACT A 有 19 个系数变化，ACT B 有 0 个系数变化。后者表示 B 没变，不表示当前 B 为零。参数变化数量也不等于模型质量变化。

### 2.3 当前新数据故障的具体原因

独立 readiness 为 HOLD_NEW_FUSION_WINDOW，24 项均不可用、usable=0。最后 authoritative quote 是 **2026-11-03 23:59:12.990 EST**，距读取约 43.36 天。

08:55–09:12 EST 的追加取证定位当前链条：

> 执行恢复缺少已接受命令的关联完成证据 → catch-up 拒绝 → gateway 无法就绪 → tools.sock 缺失 → feed 连接失败 → readiness 保持 HOLD。

当前一个采集段有 187 次失败、0 条报价，错误为 SOCKET_CONNECT_FAILED。实际 journal 共 47,519 行、53,092,563 B；恢复起点后 12 个事件中，恢复函数消费的是接受、发送和 PreSubmitted 三条，没有完整 execution 或规则要求的零成交终态。

将已部署版本的原 C++ catch-up 函数和真实捕获输入放入隔离 replay，得到 IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID，baseline 未改变。该函数的 Git blob 与本次最新仓库相同，所以没有证据说简单升级版本即可解决。

**缺少完成证据不等于订单仍有效、从未成交或可以重发。** 本次没有 broker 查询、交易命令、journal 改写、服务重启或在线模型替换。也没有逐日重放过去 43 天，不能将当前根因说成整个期间的唯一原因。

实际 readiness 消费当前 feed segments，旧 export 目录不是当前故障原因。历史 trainer 的资源 guard 本身不要求 live quote；未来 evaluator 则需要报价新鲜度、source proof 和完整窗口。因此数据故障、训练日历和主机资源须分别判断。来源与原函数 replay 见 [source_readiness_cause](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/254173071bc5d342c3e4db177205869274a27321/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/source_readiness_cause/)。

下午 source readiness 仍为 HOLD、0/24 可用，最后 quote 未变，age 约 43.549 天；tools/supervisor socket 仍缺失。Execution 当时 auto-restart、退出状态 6；Gateway 进程 active 只说明进程状态，不能据此宣称报价入口已就绪。下午没有重读 journal 或重跑 catch-up，上午的精确拒绝回放仍按其原时间和范围引用。

### 2.4 最新主线与冻结研究来源

本轮再核上游 main 为 `76b8786461a4e63ea1aca1c279d16a79f3677e2b`。相对本研究原分支基点 `07c9e395975298ac25d63885cd376c6a5548d489`，主线前进 12 个提交，API compare 只有 `codex-rs/hepta-learning-artifacts/src/test_support.rs` 的 9 行变化，未出现新的 HCSN 数学源变化。

本组 fit53 原 Python Actor/转移代码来自明确绑定的历史提交 `5669aa349fde9eb0b6692dbfaa55a1b9897f6e69`。当前主线的对应 native 目录没有该历史 value_edit 树；恢复历史原件使 checkpoint 实验可复现，不代表这些 Python 文件仍存在于最新 main。各条当前 Rust HCSN 系谱、pocket4 Laya 图与此历史数值模型的范围继续分开。

## 三、最新 Weight-Space Programming 成果及采用方式

本次检索截至 2026-12-17。部分工作是刚公开的预印本；下表严格区分作者报告、上游软件复现和本项目实测。

| 工作 | 本项目可采用的部分 | 证据边界 |
|---|---|---|
| [Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/) | GPT 读取源码/激活、定位低维编辑、生成可重放程序 | 作者报告 Qwen3.5-0.8B 编辑约 0.016% 权重，MATH-500 7.9%→48.1%；本次没有重跑其大模型成绩 |
| [Weight-Space Programming Needs a Standard Library](https://arxiv.org/abs/2612.22773) 与 [wsp-toolkit](https://github.com/Exorust/wsp-toolkit) | 编辑原语、守卫、CLI/MCP/SDK | 固定源码并复现原语/测试，没有重跑论文全部 222 个 agent runs |
| [WeightLoop](https://arxiv.org/abs/2611.07319) | 共同 parent 上汇集反馈、交叉验证、refit、原生写入与重载 | 作者 18 项 CPU 测试及官方反馈示例实际复现；未重跑四个真实科学任务；部分路径使用 L-BFGS |
| [WeightCode](https://arxiv.org/abs/2611.25476) | 保存可复用权重程序与诊断逻辑 | v2 主协议的参数构造不使用标签，标签用于程序选择；本项目 supervised ridge/value QP 不是它的协议复现 |
| [REA 官方项目](https://github.com/morluto/rea) | 借鉴其通过 MCP/CLI 向 agent 提供逆向分析与可核验证据的工具架构 | 该项目实际面向软件、二进制、应用等对象；神经网络电路和权重编辑是本项目提出的类比扩展，不能冒充 REA 已提供的专用能力 |
| [DriveSurgeon](https://arxiv.org/abs/2612.16385) | 同时评价失败修补和保留行为 | 未重跑其自动驾驶任务 |
| [Edits Without Abilities](https://arxiv.org/abs/2611.39858) | 区分已有表示的可提取能力与缺失能力 | 用于检查代理指标和能力边界，没有借用作者成绩 |
| [Exploring Weight-Space Programming](https://arxiv.org/abs/2611.09382) | 保留完整 agent 轨迹、失败和 no-edit | 不能只保存成功 delta |
| [Weight-Space Programming Doesn't Need Transformers](https://arxiv.org/abs/2611.22055) | 让可编辑结构、事实行与局部干预更显式 | 作者主要研究从头写权重的架构选择；本次未复现 ARC/GPU 成绩，不能直接转移到预训练 Hepta 模型 |

“无梯度训练”需要明确对象。本次解析编辑不做神经网络反向传播；凸 QP 求解器可以使用其解析目标/约束梯度。Adam、projected gradient 的对照也只优化同一个低维子空间，不能代替完整基础模型重训对照。

### 3.1 WeightLoop 官方最小工作流的实际复现

固定作者仓库 `limengran98/WeightLoop@cbd76b57e6ecfc0be0fda3c797146cb06e82f7be` 的 17 个文件，执行前后全部 Git blob、大小和 SHA 保持一致。官方测试 **18/18 通过、0 skip**；官方示例使用 75 个反馈样本、3-fold 选择与 150 个 query，选出 `output_lambda0.1_radius1.0`。对 128 个输出权重实际写入、重载；重载后的 150 个 query 预测 `np.array_equal=true`、最大预测差 0，这不是对权重字逐位相等的直接断言。示例 query MSE **0.00464080645→0.00195880605**。全部测试加示例的墙钟约 1.32 秒。

这复现了作者发布的 CPU 工作流。没有调用新的 LLM 编辑器 API、没有重跑四个真实科学数据任务，也没有进行现实实验采集闭环。上游测试中还包含解析/Adam 合成拟合；不能把全部 18 项都描述为无优化运行。MSE 可解析求解，smooth-MAE 路径使用 L-BFGS，多层扩展还涉及有限差分。完整原源码、协议、日志、示例报告及方法边界已推 [方法审查与官方复现](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/203de0064e353637621dcfb77a945c13bc05f118/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/latest_method_integrity/)。

## 四、哪些权重问题能精确求解，哪些目标不可达

### 4.1 冻结 SwiGLU 子空间中的有限编辑是精确线性的

固定门控 W_g、下投影 W_d 和方向 v，只改上投影 ΔW_u=u vᵀ：

$$
f(x)=W_d[\mathrm{SiLU}(W_gx)\odot W_ux],
\qquad
\Delta f(x)=(v^\top x)W_d\operatorname{diag}(\mathrm{SiLU}(W_gx))u=A(x)u.
$$

这是有限编辑的恒等式，不是小扰动 Taylor 近似。失败残差、背景保持和二次正则给出

$$
\min_u\sum_i\|A_i u-r_i\|^2+
\beta\sum_j\|B_j u\|^2+\lambda\|u\|^2.
$$

可用线性系统求解，球约束可通过谱分解与一维乘子求解。本次有限扰动 replay 的最大误差为 3.1642e-15。最优性仅属于该冻结子空间和二次目标，不推出整个模型或未知任务的最优性。

### 4.2 真实 ACT 的保留约束非常强

四态激活 H 为 4×64、秩 4、条件数约 2,835。固定 A 只改 B 时，margin 变化只有一维；四态投影都非零，保留任何一个其他态 margin 就排除这种非零 margin 编辑。允许 A/B 一起变时，四个捕获状态的 margin 对 A/B 参数的 Jacobian 在 source 处秩为 4，在 parent 的 B=0 初始点秩为 1；这不是整个参数空间或有效矩阵切空间的维数。

进一步放松成任意 2×64 矩阵编辑，保留其他三态的两个完整 logits，在 parent-centered ACT 半径 0.00413920695 下，四个状态各自可增加的 margin 上界为：

| 状态 | 上界 |
|---|---:|
| 0 | 0.03563884 |
| 1 | 0.05065436 |
| 2 | 0.01631156 |
| 3 | 0.01290603 |

所以单态增加 1 的请求在这个更大的可行集合里仍不可达。该结论将存储 F32 数值看作精确实数，并使用有向区间计算；没有覆盖整个未合并 FP32 图的任意重参数化。

温度 T=2753449/1024，5/6 概率门要求 raw margin 约 4,327.64。raw logit 增加 1 不能解释成接近该概率门，也不能证明 ESCALATE 决策错误。详见 [neuron_act_audit](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/254173071bc5d342c3e4db177205869274a27321/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/neuron_act_audit/)。

### 4.3 解析结构中的冗余尺度

fit53 包含 4,324 个神经权重及 8 个名义物理参数，图为 85→48→4。CTMC 有 31 个内部状态和 2 个边界不应期状态；边界会经 recovery/reset 回到内部，并非永久吸收态。

三种 drive 的生成元行和残差约 1e-16，重建转移与保存表的误差约 2.5e-14。数值 Jacobian 在本次检查中秩为 7；另外可解析证明一个尺度自由度：

同时缩放边界 b、扩散 σ、gain、drift bias，保持无量纲 reset 比例不变，会保持 σ²/Δx²、μ/Δx、reset/b 等比值。真实 Actor 使用归一化坐标、先验、转移表与公开状态，因此该等价性扩展到实数预测函数。本次四个尺度因子在旧 368 状态上没有动作变化，Q/Belief 差异约 1e-14。

这里没有给出 Jacobian 秩至少为 7 的符号或区间证明。可以确定的是：沿冗余尺度方向改变原始参数，不会自动增加行为能力。编辑应使用可识别的比值坐标，并单独处理浮点 tie。

## 五、六个模块的权重级诊断

pocket4 Laya PRICE+ACT、历史 Current100k、HCSN 源码和 fit53 属于不同图，不应拼成一个生产模型的共同成绩。

| 模块 | 已核验的问题或结果 | 合理的编辑对象 |
|---|---|---|
| 状态表示 | ACT 满秩但病态；Current100k 表示相似；fit53 有多余费用依赖与表示合并 | 区分信息缺失、弱方向、压缩碰撞、无关量泄漏 |
| First-Passage/Reset | fit53 生成元、边界、恢复/reset 和转移表一致 | 保留非负率、概率归一化、边界语义；没有证据先修改正确算子 |
| Call/Put | fit53 两通道由同一 Belief 硬编码为 1−2p 与 2p−1 | 它们没有独立的两套 head；终端选择受 Belief 符号控制 |
| Belief | 会受已支付费用影响；终端错误不能由 Q147 修复 | 校准、信息条件、logit 符号和终端安全动作 |
| Continuation Q | 小预测余量对应很大的真实动作后果 | READ−WAIT 行差、偏置差和父策略继续优势 |
| NDU | 当前 pocket4 消费 PRICE Brier；fit53 是有限任务净奖励 | 先统一目标、时间、单位和完整后果，不能换名称代替适配 |

历史 Current100k 的 54 行还给出一个表示边界：parent MAE=16.786469，预测标准差=.005976，表示中位余弦=.996844、有效秩约13.485。绝对读出范数≤.1时，解析解 MAE=16.345895，充分迭代 SGD 在显示精度上相同；固定表示和约束给出的 RMSE 下界约22.910840、MAE下界约15.813725。这仅是该旧样本和编辑族的界。

## 六、真实 fit53 的结构编辑：成功和失败均保留

### 6.1 删除多余费用连接会伤害控制价值

旧 368 状态中存在 40 个等价类：未来 Markov 控制问题相同，仅过去已支付 charges 不同；其84个其他输入坐标逐字相同。Oracle future-net-utility Q 类内差异约1e-16，神经 Belief 跨度却达 .00190203，合法 Q/动作差跨度达 .00927365。

这是该未来净价值目标的诊断。财富依赖的非线性 NDU 可能需要过去费用对剩余财富的影响，不能直接照搬删除规则。

在 checkpoint 副本把 W1[:,3] 的48个权重清零，L2改变 .49292910，确实把 Belief/Q 的类内费用依赖降为0。但原完整 Actor 在 state68 从 READ 改为 WAIT，两套 law 的该状态价值分别下降 .346044835/.346809938；root 不变。

同列、同范数固定随机对照改变11个动作，25个状态改善、无状态退步，root仍不变。随机对照通过该旧世界的保留检查，不意味着没有价值变化或实现了费用不变性。

state68处于tick5、budget1。原网络预测READ−WAIT仅 .000725254，真实继续价值差约 .346。局部预测误差可以很小，决策损失却很大。

### 6.2 旧动作全保留不可行，旧世界价值保留可行

固定65个步长α=k/64，最大已测安全点是5/64，首个失败点6/64，此后所有已测点失败。5/64仍有非零费用依赖。这不是连续全局安全步长的证明；实数 Lipschitz 另外给出保守 α<.004691。

完全删除费用列后，state68与101的新48维hidden加常数1的49维增广表示、Belief、终端分数和mask逐字相同，但父动作分别为READ和WAIT。共享Q不可能同时满足READ>WAIT与WAIT≥READ。对应线性约束左端相反、右端和严格为正，构成精确不可行性证明。

于是改为保留真实价值，而非机械保留旧动作。对每个状态和每套law，用父策略继续值定义

$$
\mathcal A(s)=\bigcap_\ell
\{a:Q_\ell^{\pi_0}(s,a)\ge V_\ell^{\pi_0}(s)\}.
$$

若完整有限DAG上新策略实际动作都属于这些集合，反向归纳得到新价值不低于父策略。这里必须用父策略 continuation，不能换成最优Oracle Q。

368状态形成122个新表示组，冲突组[68,101]的共同安全动作是READ。将动作排序编译为531个可编辑约束和452个固定约束，最小范数QP两次迭代得到 Q补偿范数 .00285190479。数值stationarity残差约3.14e-19；最终通过真实FP64 Actor与完整状态值验证，而不是用优化器残差声称严格实现可行。

结果：费用依赖全为0，仅state101从WAIT变READ；两law均0个退步、1个改善，改善+.346044835/+.346809938，root仍0。总CPU约1.50秒，QP内核约.0106秒。父原件未变，失败副本与不可行约束也完整保存。

这项结果解决了**旧完整状态集上的结构修复**，不是新世界、一般NDU或实盘提升。

## 七、直接编辑和梯度法：严格比较的实际结果

### 7.1 最新工具库与24-seed算子实验

固定 Exorust/wsp-toolkit@ca2afba7a241038b22952af3921e6131fb4e285f，19个源文件身份核对。复现覆盖7类数学原语、5组guard、14项CLI、9项MCP测试。

24个固定种子1729–1752的SwiGLU实验使用16输入、32隐单元，固定rank-one方向。损失J包括失败残差和背景漂移；未编辑基线.25。各方法验证检查次数相同，总CPU/wall/LLM成本不匹配。Adam优化同一个u子空间。

| 方法 | 测试J均值±SE，低为好 | OOD J | 背景约束失败 |
|---|---:|---:|---:|
| 上游rank-one | .184589±.004463 | .233337 | 0/24 |
| 无背景项 | .185626±.004431 | .233690 | 0/24 |
| 精确二次解 | .160044±.003876 | .222942 | 2/24 |
| Adam256 | .158999±.004111 | .224344 | 3/24 |
| Adam2048 | .167648±.006514 | .225755 | 2/24 |

精确解在24/24种子优于上游近似，配对改善 .024545±.002992 SE。相对Adam256的差为+.001045±.001254 SE，没有质量优越结论。

上游所谓nullspace默认取背景协方差最低35%特征方向，实际是低方差空间。在满秩8维、真正nullity=0的例子仍产生.111702背景Frobenius漂移，不能作为严格零影响投影。

精确内核约.0002146秒、Adam256约.02733秒，未含数据、完整前向、验证和agent开销。来源与结果已在[运行库复现提交](https://github.com/TrillionniumFoundation/hepta-runtime/commit/8d2cb6168d03ab03a3a0fc525342efef29c478e8)保存。

### 7.2 新世界八臂实验

固定协议 SHA d0b4157de4a61f76666688727ba96c1de401ceec5ae01d7addddca5bb58411aa，父checkpoint gzip SHA f08c9cf21a819ab3b666447533caa3cfbc022a3da2da4ea11df07d8268513edd。去末尾换行的canonical JSON SHA为a8ee86a325ff01069177f33b3c7f617d5d2fa7135336779d99a261e43a1a3ea2，不能与解压原件混用。

每个候选修改一个全局共享4×49头，共196坐标、Frobenius半径4。训练和验证各8IID+8OOD，测试16IID+16OOD；每个方法族8次验证机会。先冻结协议和训练/验证熵，再冻结候选，最后抽测试熵。

**OOD沿用原checkpoint任务标签，编辑器train/validation都包含该域；independent law也参与选模。** 因此这是新物理世界检验，不是对编辑器完全未见的域或law的检验。新物理签名排除已知3376历史项及本轮其他分区，未掌握的外部历史不在排除证明内。

真实执行原完整Actor，重算特征、解析状态、hidden、四输出和六动作argmax，再用完整DAG求两law价值。候选于09:29:05.562 EST冻结，测试熵09:29:06.253产生。32测试世界共14885状态，八臂119080次Actor调用、64张law图、512次价值递推。

下表均为independent law根价值变化，每列16世界，±是SE：

| 方法 | IID Δ±SE | OOD Δ±SE | 根退步 | 状态退步 |
|---|---:|---:|---:|---:|
| no-edit | 0 | 0 | 0/32 | 0/14885 |
| exact | +.046764±.036094 | −.003471±.040875 | 7/32 | 564 |
| validation-gated exact | +.046764±.036094 | −.003471±.040875 | 7/32 | 564 |
| projected-gradient2048 | +.046764±.036094 | −.003471±.040875 | 7/32 | 564 |
| upstream-nullspace | +.006899±.006701 | 0 | 0/32 | 115 |
| same-norm-random | +.015322±.015407 | −.007550±.012779 | 2/32 | 139 |
| Q-only | +.047719±.035950 | −.017212±.044631 | 9/32 | 590 |
| Belief-only | +.000783±.000441 | +.000322±.008222 | 3/32 | 314 |

验证门通过，raw与gated是同一权重，八个名称只有七种权重。exact与gradient均选λ=1，目标值.0905881956332451；14885动作和两law全部状态值完全相同，Q差≤4.44e-16、Belief差≤2.22e-16。

**解析求解替代了同子空间的迭代求解，但没有提高相对梯度法的策略质量。** IID平均改善、OOD平均下降、状态退步同时存在。

八个exact候选拟合CPU总计.0164秒，gradient总计.1709秒；不能据此声称全流程十倍加速。全实验本地CPU外层wall68.043秒。成本细分漏序列化已通过future-only补丁修正并用旧fixture验证，原计时与结果未被回填。

优先尝试过Colab，provider assignment在科学提交前消失；Kaggle此前三账户401。没有云端科学提交或抽取世界，实际为同冻结包的本地fallback。provider inventory无runtime，原native ledger仍RECONCILIATION_REQUIRED，未声称release完成。

64个新世界现已全部曝光。后续排除目录应使用3376+64=3440项。结果见[fresh_results](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/254173071bc5d342c3e4db177205869274a27321/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/fit53/fresh_results/)，实际环境见[cloud_attempt](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/254173071bc5d342c3e4db177205869274a27321/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/fit53/cloud_attempt/)。

### 7.3 第九个事前冻结的结构修复泛化失败

第六节的旧世界修复候选于09:23:58.670 EST冻结，并在新数据生成前推Git。它没有使用本轮train/validation重新拟合；之后只在同一批32测试世界运行一次完整Actor。

| 分层 | 根Δ±SE | 根退步 | 状态退步 | 最坏状态Δ |
|---|---:|---:|---:|---:|
| IID independent | +.000630795±.009348906 | 2/16 | 199 | −.551972120 |
| OOD independent | +.001849476±.004315641 | 1/16 | 212 | −.530072358 |
| 合计independent | +.001240135±.005065928 | 3/32 | 411/14885 | −.551972120 |
| 合计stored | +.000637529±.005400490 | 3/32 | 400/14885 | −.528484336 |

289个状态改动作，29770次Actor调用，约8.645 CPU秒。父模型前向/动作/价值与原八臂逐位匹配。

该候选不通过新世界安全检验。旧世界证明仍成立，但不能推广到未覆盖世界。保留parent不是已经执行生产native rollback。详情见[extension_results](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/254173071bc5d342c3e4db177205869274a27321/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/fit53/extension_results/)。

## 八、进一步把损失定位到权重与决策关系

本节只读保存数组，没有新Actor、seed或权重修改。用父策略优势 A₀(s,a)=Q^{π₀}(s,a)−V^{π₀}(s)，验证全部256个world×候选×law的占用恒等式：

$$
V^{\pi_1}(s_0)-V^{\pi_0}(s_0)
=\sum_s d_{\pi_1}(s)A_0(s,\pi_1(s)).
$$

| independent law | 退步总数 | 本地父优势为负 | 动作不变、后续传播 | 改动作、本地非负、后续拖累 |
|---|---:|---:|---:|---:|
| 联合exact | 564 | 346 | 216 | 2 |
| Q-only | 590 | 351 | 238 | 1 |
| Belief-only | 314 | 173 | 141 | 0 |
| 第九修复 | 411 | 254 | 157 | 0 |

第九修复三个根失败的根动作都未变，所以单步/根动作检查会全部漏掉。

### 8.1 根收益优先定位READ−WAIT

联合exact全部负根贡献为每世界−.053759707，WAIT→READ贡献−.039484041，占73.4%。101个此类切换中，40个父继续优势为负，37个最终状态退步，另3个被后续改善抵消。

这40个本地劣动作：父网络余量中位数.00779，READ−WAIT分数位移中位数+.01555，真实父优势中位数−.09724、最坏−.58153。直接对象是

$$
Q_{READ}-Q_{WAIT}=(w_{READ}-w_{WAIT})^\top h+(b_{READ}-b_{WAIT}).
$$

这定位到权重行差与边界，不等于找到唯一负责的隐藏神经元。只按退步状态数量排序会优先看到SUBMIT_0→WAIT，按实际根损失则应先查WAIT→READ。budget3仅224/14885状态，却贡献联合exact的94.75%负根贡献。

### 8.2 终端Belief错误无法由Q147修复

7552个tick6状态中WAIT/READ/REPAIR均非法，合法分数为0、−tanh(z/2)、+tanh(z/2)。固定hidden和Belief后，Q的147个参数对合法动作没有控制权。

| 候选 | 终端翻转 | stored退步 | independent退步 |
|---|---:|---:|---:|
| 联合exact | 128 | 40 | 32 |
| Q-only | 0 | 0 | 0 |
| Belief-only | 128 | 40 | 32 |
| 第九修复 | 70 | 55 | 61 |

第九修复70个终端翻转全是SUBMIT_1→SUBMIT_0。这些终端反例在当前候选根占用为0，证明全状态保留失败，不是本次根损失的来源；根损失发生在更早的动作。

因此下一轮至少要研究Belief49和Q147的联合约束，也要区分raw输入碰撞与hidden压缩碰撞。若相同输入和合法集对应不相交的安全动作集合，当前确定Actor无论怎么改读出都无法同时保值；仅Q不同本身还不足以推出控制不可行。

### 8.3 两个模块的价值改善不能直接相加

分数严格满足 q_QB−q_Q−q_B+q_parent=0，但策略价值交互不为0。independent根交互均值+.005840602±.006018000 SE，32世界5正3负24精确0。110个状态在Q-only和Belief-only下均不改动作，合并才改动作。

非线性发生在argmax及之后的状态占用。独立编辑的局部残差改善不能直接加成全局NDU收益。完整代码和分层见[posthoc_mechanism](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/254173071bc5d342c3e4db177205869274a27321/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/fit53/posthoc_mechanism/)。

## 九、NDU目标：单调性、单位修复和适用边界

### 9.1 当前实际消费的是PRICE路径

当前native.py把−Brier_i/n与exp(−max(0,Δanchor_ms)/3600000)送进evaluate_recursive_utility，最后一行Δt=0。旧记录的utility约−.2492727675，不是本轮新评估。

旧episode记录32条PRICE、64次PRICE更新，40条closed ACT、80次ACT更新、wall100.904秒；候选/parent Brier .9829791/.9836790，都是训练内统计。固定PRICE输出、行和时间等数值输入，只改ACT不会改变该PRICE路径的数值效用。完整请求与receipt的身份还取决于数据、目标、结果摘要及其他上下文。

### 9.2 包括Q32舍入的单调性证明

现场source pin为78fdb0cf8537e3a84fc6e0a849707559c80881e8，其recursive.rs/fixed.rs与CI基准相同blob。实际递推为

$$
V_n=T,\qquad
V_k=\operatorname{clip}_{[L,H]}
\left(I_k+\operatorname{RNE}(D_kV_{k+1}/2^{32})\right),
\quad 0\le D_k\le2^{32}.
$$

非负乘法、signed nearest/ties-to-even、平移和clip均保序，因此对continuation非减。舍入平台、零折扣、饱和使它通常只有弱单调。i128容纳允许域内的乘积与加法。另有2310边界顺序对和50000固定种子精确整数/有理数检查；全域结论来自证明，不来自有限随机检查。

若完整有限DAG使用同一目标与对后继各坐标非减的G，且每态实际候选动作满足G(s,a_new,V_parent_successors)≥V_parent(s)，反向归纳可保留全部状态价值。必须固定共同状态、legal set、law、单位、终端与舍入位置。当前scalar API本身没有分支图。若控制状态递归含环，要使用上述有限DAG定理，须在明确有限时域建立无环展开；一般含环问题需另立不动点及比较证明。已经包含在单步解析转移核中的内部CTMC Reset，不要求逐次展开微观跳变。clip(EV)与Eclip(V)不能互换。

对固定PRICE行和时间，逐行Brier不增加足够保证路径效用不降；平均Brier下降不够。两行一小时的反例：

| | 父 | 候选 |
|---|---:|---:|
| Brier | [0,2] | [.75,0] |
| 平均 | 1 | .375 |
| Q32首值 | −1580030169 | −1610612736 |
| 效用 | −.3678794412408024 | −.375 |

候选更早犯错，折扣后效用更差。该反例已通过实际新release binary的Python调用复核，但它是合成实现验证，不是checkpoint新质量成绩。证明见[ndu_monotonicity](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/254173071bc5d342c3e4db177205869274a27321/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/ndu_monotonicity/)。

### 9.3 修复PRICE的单位身份，保留历史receipt语义

旧bridge接收负Brier，却使用fixed-discount-huber-units-v1和return-divided-by-100bps生成单位相关摘要。数值单调性不依赖标签名称，但业务目标身份不匹配。

新增price_brier_utility_v1及NativePorts.predictive_utility_v1，显式绑定：

- PRICE多类Brier、行数1–512、允许loss[0,2.00001]。
- 原−loss/n、指数时间折扣、terminal0、bounds[−8,8]及Q32舍入。
- signed-i64毫秒时间、提交顺序、负相邻间隔归零。
- 原始binary64 loss bits、事件顺序、数据/目标/单位及Q32映射。
- Rust重新计算映射并要求与Python逐Q32整数相同，分歧拒绝，不用浮点容差隐藏差异。

新入口是opt-in，旧utility和predictive_utility保持原语义，没有生产默认迁移。实测15个旧函数逐字保持、14个Python测试通过。ROG隔离环境按176个真实源blob补齐闭包，保持139个core.rs与Cargo.lock不变；首次offline缺cache失败保留，官方锁定依赖按checksum补齐后7个native测试通过，并完成release构建。

release ELF为972192 B，SHA d6753ed6419004d378de89f0caf0ed526e1cd2df3f34e4bc97d374e99e2c8383。实际Python→release的两条路径得到上表值；篡改instant_q32的请求exit2并拒绝，无receipt。没有neuron、proposal、broker或生产调用。

源码已推[HeptaTrader 6a447c7b](https://github.com/TrillionniumFoundation/heptatrader/commit/6a447c7b41c984fb6b3dc6c43a4622e793b2ec67)。完整构建与调用证据已进入[HeptaTrader PR #543](https://github.com/TrillionniumFoundation/heptatrader/pull/543)。该版本修复的是目标身份入口，仍需把ACT、信息成本、Continuation Q与终局后果接入共同NDU目标。

### 9.4 纯 ACT 编辑不能改变当前 PRICE-only NDU

实际 Laya 图先产生 PRICE logits，再把四个 PRICE 置信特征与冻结 pooled hidden 拼接送入 ACT。源码使用 `softmax(logits.detach())`：scorer 改动可以前向影响 ACT，但 ACT loss 不会通过该置信特征路径反传到 scorer。

只编辑 `act_head.2.A[1,64]` 和 `act_head.2.B[2,1]`，固定 PRICE 参数、编码输入、样本顺序、标签、anchors 与合法确定的求值语义，PRICE 子图的全部输入和计算保持相同，因此逐行 logits、Brier 和当前数值 NDU 严格不变。这是有限编辑的功能依赖结论，不局限于某点梯度为零；它也不意味着改变 ACT 后的未来采样、执行或交易收益不变。

相反，联合修改 scorer 时必须重算 PRICE 和 ACT 的置信特征，不能沿用旧 ACT hidden 作为新候选的证据。ACT 接口本身是 ACT/ESCALATE，不是 Call/Put 或 BUY/SELL；Laya 图和 fit53 的 projected-belief 图不能混为同一模型。八份固定源码、六个现场张量和 legacy caller 逐字保持的实际核验，见 [PRICE/ACT 目标边界附录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/254173071bc5d342c3e4db177205869274a27321/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/price_act_objective_boundary/PRICE_ACT_OBJECTIVE_BOUNDARY_ZH.md)。

### 9.5 测试发现修复与实际 CI 启动阻塞

实际仓库测试脚本只自动发现 `laya_cell/tests` 中的相应模块。新增测试最初放在外层 `research/neuron_learning/tests`，已移到正确目录，并调整一处导入根路径；14 个测试方法的 AST 保持不变，移动后实际再运行全部通过。原 CI runner 未修改。

GitHub 首次 job 154428845768 与同一提交的一次重试 154442463696 均未启动。实际 annotation 指向账户付款失败或 spending limit 需要提高，不能据此区分二者。没有测试步骤或日志并非本次源码失败的证据；本次未读取或修改 billing，也未修改 workflow 掩盖失败。原始 annotation、克隆传输失败和精确发布回读已保全，见 [CI 启动诊断](https://github.com/TrillionniumFoundation/heptatrader/blob/72b99a805d59e93dfb0ea01bfe56ae702896af3a/research/neuron_learning/qualification/price_brier_contract_v1_20261217_77ebb/ci_startup/CI_STARTUP_DIAGNOSIS_ZH.md)。

## 十、HeptaRuntime已实现什么

### 10.1 固定样本的原生 HIA 配对效用门

运行库原来已具备artifact patch/restore、cohort编辑、ridge/trust-region规划、固定行guard、native journal恢复与HIA Bellman组件。本次新增的是完整episode配对效用门，实际HIA整数内核与研究编排位于[0231e929](https://github.com/TrillionniumFoundation/hepta-runtime/commit/0231e929547583929f8a9d1bf488068773b73d97)。

HIA经Hepta直接机器码后端生成x86-64、GNU ld链接；使用Python汇编器，没有称为自举全HIA。真实.so为13712 B，SHA 6b364aeda8469bb1c5d7f6cc60177af93bd32bf82cb5deffcf6fd234f4213d18。完成18项行为/对抗检查、11007个native/reference比较和pass/noop/harm三组实际ctypes编排。

对第j个先冻结的候选，用独立配对完整episode差D，分配m_j=b+ceil(log₂(j(j+1)))，错误预算和不超过2^−b。取q_i=floor(sD_i)、B=ceil(s(Umax−Umin))、g=ceil(sδ)、S=Σq_i−ng，HIA只在

$$
S>0,\qquad 2S^2>n(2B)^2m_j
$$

时通过。条件独立、完整支持界和真实评价器成立时，Hoeffding给出误接受≤e^−m≤2^−m。失败和超时消耗名额，精确重试不再评估。SHA不能证明评价器诚实或全支持覆盖。

fit53实数任务支持界是IID[−1.525,1]、OOD[−2.05,1]；binary64实现还需向外包络。按28比较总体1/32预算取m=10，即使每个差都最大，该严格门仍需n>20；本次每域n16不足。这是这个保守门的必要条件，不是所有统计方法的普遍样本下界。结果因此保持描述性，不变成质量准入。

当前部署工具目录只暴露部分weight能力。源码存在、隔离运行、MCP可调用、生产采用是不同状态。整个“自主理解—规划—编辑—验证—回滚”全HIA系统尚未闭合。

### 10.2 可选停止的 HIA e-process 内核

另一个独立、面向未来协议的 HIA 内核已经实际编译并执行。设整数观测 q∈[−B,B]，阈值 G∈[0,B]，初始资本 C=2^k、接受阈值 T=2^(k+m)，递推

$$
S_0=C,\qquad
S_i=\min\!\left(T+1,\left\lfloor\frac{S_{i-1}(B+q_i)}{B+G}\right\rfloor\right).
$$

在条件均值原假设 E[q_i|历史]≤G 下，这是非负超鞅；第一次 S_i≥T 的概率不超过 2^−m。完整整数域为 1≤B≤4096、0≤G≤B、k≥0、m≥1、k+m≤49，已证明全部允许域内整数乘法不溢出。精确枚举核验 224 个自适应原假设配置、45,308 次转换和 74,228 条条件期望不等式；实际 ELF 又完成 68,264 次 native/reference 对照，全部匹配。

该内核没有普遍功效优势：q=−B 会永久归零，整数取整也可能阻滞小资本。其结果没有用于重新接受旧 checkpoint，更没有修改原 Hoeffding 协议。它只是统计算术组件，还需要认证完整 episode 流、既有 alpha 账本和真实评价器。证明、实现、边界反例及原生记录已推 [Runtime 4c68a0c9](https://github.com/TrillionniumFoundation/hepta-runtime/tree/4c68a0c961904d57d6d3366e8f9126486b28594e/qualification/ndu_paired_mean_eprocess_20261217_77ebb)。

### 10.3 原生 cohort → Campaign → HIA → 恢复已实际接通

新研究入口直接调用原 Rust cohort patch/restore、原事务与 artifact store；只新增只读 evaluation subject 和薄 CLI。Python adapter 绑定 operator 安装、全量基线/候选、目标和原 Campaign 计划，在原账本内保留 handoff，不创建第二份 alpha 预算。示例还正确转交原私有 `rea-model-worker` 入口，保留原 parser 限制和 framing。

最终 v4 实测八组检查：46 次真实 owner 调用、3 次真实 HIA 调用（结果 [1,0,0]）、384 个固定配对比较、768 个完整策略 episode、1,024 次 F32 forward。五种在真实恢复已执行后损坏的响应，均按同一 restore 请求恢复确认，没有重新抽 seed 或评估。初始缺 fixture、受限内存编译失败、Cargo hard-link 安装拒绝、缺少私有 parser 入口等失败原件均保留。

这些运行使用明确的六参数合成 provider，检验的是软件链路。当前 subject/transport 上限是 64 MiB，provider 自身还限定六参数映射及 8,192 B 输入；不能据此声称已支持现场 643 MB 的基础模型。它也没有公共 MCP 注册或生产激活，外层 `statistical_admission_passed` 恒为 false。源码已进入 [Runtime 研究 PR #477](https://github.com/TrillionniumFoundation/hepta-runtime/pull/477)，112 项远端 Git blob 和字节数已逐项核对。

恢复语义必须精确：只有取得未通过或 `unknown_consumed` 的 gate 结果、且原 subject 回读稳定后，才执行确定的原生 restore。若 Campaign、持久化或 subject 回读直接抛异常，当前调用没有 finally 保证已经恢复；它不返回准入或恢复成功，必须按原请求和账本恢复确认。候选与恢复对象均为独立不可变 artifact，没有覆盖在线 incumbent。完整例外边界见 [RECOVERY_BOUNDARIES.md](https://github.com/TrillionniumFoundation/hepta-runtime/blob/ea660eb7ab4fa0d5da88c728e6cb8288c4ef876b/experiments/weight/cohort_ndu_integration_20261217/RECOVERY_BOUNDARIES.md)。

Rust 两项 subject 测试、no-default 示例构建和三个被改 Rust 文件格式化已完成。仓库要求的全部 fmt/check/clippy/nextest 双 feature、release bins/examples 和其他 CI 测试仍单独跟进，不能用局部测试替代。该实现仍由 Rust owner、Python 编排与 HIA 算术共同构成，全 HIA owner 与真实任务 provider 仍是明确的实现距离。

完整 dev 验证的访问阻塞已实际核查：当前 Runtime 配置的七个主机别名没有 dev；Mac 和 ROG 各自的既有 SSH 配置均保留字面 hostname=dev，使用严格 host-key 检查的只读连接均在 DNS 阶段退出 255。没有接触 dev 工具链或开始全量 gate，也没有修改 SSH/主机配置。原始回执已推 [dev-gates-ea660eb7](https://github.com/TrillionniumFoundation/hepta-runtime/tree/ffc70f39139c82578228cac5d5272d9a4d6a4bc8/experiments/weight/cohort_ndu_integration_20261217/dev-gates-ea660eb7)。

### 10.4 HIA F32 参数字编辑内核与新 owner 的分别进度

固定 Hepta `0ff780faf809fc111aaa89a6531c34a2171e429a` 的完整 52 文件编译读取闭包，直接生成 x86 ELF。新内核接收 borrowed byte ranges，按预声明偏移验证旧 F32 原字、目标原字有限性、跨度、排序与不重叠；最多处理 1,024 个参数字，并在整批检查通过后才写出。它使用 HIA 整数/位运算，不假装语言已经具备原生 F32 算术。

**480 次真实 native 调用全部通过**，覆盖正常补丁、NaN/Inf、非法偏移/跨度、重复/重叠、±0、边界大小与 alias 情形；拒绝案例没有部分写入。内核执行约 0.351 秒、总监督约 0.466 秒。主 ELF 为 22,248 B，SHA `3328b2689f05799479ad4f46ca501cf2d65038ce2d0747432cda6d7f2264420b`；ROG 用同一闭包构建，两个 ELF 和两个 profile 全部逐字相同。原 native 运行证据已保存 Library。

外层完整 checkpoint 解析、哈希、范数、journal、持久化与恢复仍由 Rust 管理。新 owner v1 的真实构建暴露 sha2 0.11 的 LowerHex 不兼容；v2 已改为明确 byte hex，并修复 `F_GET_SEALS=-1` 被错误位掩码解释成全 seals 的分支。格式检查通过，但 v2 cargo 在编译 hepta-runtime 时超过 600 秒，尚没有新 owner 的 15 项实际资格结果。

typed Campaign 接线保留旧严格 2-argv schema，增加固定 5-argv/profile/ELF pin 的显式 opt-in；10 项 metadata 资格通过，包括任意外层/内层 argv、错误 pin、cross-kernel 与资源 profile 改写的拒绝。这些是解析和绑定检查，**不是**新 owner/native/Campaign slot 执行。接线文件哈希变化会改变完整 Campaign 闭包，旧 v4 slot 必须使用原冻结闭包，不能凭 schema 兼容宣称可透明重放。

原 v3 续编请求处于 launch_unknown，不能认定编译已开始或未开始。同一 job 与 request digest 的一次正式 retirement 返回 **retirement_unknown，尚无确认的 future-launch fence**；旧请求仍不能重放，也没有用另一个 key 在别处重复 build。完整但非原子的一次 611 条进程清单没有观察到 compiler 进程，这不能证明历史无执行。最新 ROG MemAvailable 约 10.006 GiB，低于冻结的 14 GiB，swap 也几乎用尽。前文 v4 合成链成功仍成立，新 F32 owner/native/Campaign 链的资格调用仍是 0。详见 [原身份对账附录](https://github.com/TrillionniumFoundation/hepta-runtime/blob/937aeeb40f9cea652bf7577a0eddc6d8e3ec2e8a/experiments/weight/hia_f32_cohort_patch_20261217/HIA_OWNER_V3_RECONCILIATION_ADDENDUM.md)。

### 10.5 当前 Agent 工具入口与完整子系统的距离

本轮在 13:54:24 EST 捕获当前会话的 9 个模型/权重工具和 11 个 HIA 工具的完整公开合同；这次是目录审计，没有调用这些入口打开模型、修改权重或运行 HIA。

已暴露的模型工具可以有界读取 tensor 目录、身份绑定的参数字节和 immutable snapshot；权重工具可以产生单 tensor 的 F32/F16/BF16 精确字节编辑 artifact、反向恢复 artifact，以及有界单层 F32 CPU forward。单 tensor patch 最多 1,024 项、文件最多 2 GiB，但没有共同多 tensor norm、完整 episode、NDU 目标或 alpha slot 参数。restore 生成父字节的独立 artifact，不切换在线模型。

HIA 工具覆盖程序发现、上下文、Core/程序修改、验证、生成、评估和版本采用/回退。HIA program-generation rollback 与 checkpoint reverse-patch 是不同操作；程序 slice 不是神经电路因果证明。当前 h_hia_verify 的公开 refinement 范围为受限 unsigned-scalar、acyclic profile，本次 buffer/loop 字节内核没有取得该工具的机器码 refinement 回执。

因此可以基于现有入口构建 REA 式 agent 工作流，但还需把全模型图、真实 episode、目标单位、一次性统计消费和异常恢复接在一起。当前工具目录没有专门命名的 cohort/NDU/Campaign 入口；这只描述本会话的暴露范围，不代表仓库无实现。完整合同与实现对应见 [MCP 能力映射](https://github.com/TrillionniumFoundation/hepta-runtime/blob/937aeeb40f9cea652bf7577a0eddc6d8e3ec2e8a/experiments/weight/hia_f32_cohort_patch_20261217/MCP_WEIGHT_CAPABILITY_MAP_ZH.md)。

## 十一、联合 Q/Belief 修复：如何把不可行诊断变成更小的编辑

### 11.1 两版凸约束都没有产生设计集候选

共同变换是将 W1 的 charges 输入列置零；随后仅编辑 Q147 与 Belief49，共 196 个 head 参数，head 增量半径为 4。该半径不包含共同的 W1 列删除。全部设计数据为 old 368 状态加先前 16 train、16 validation，共 33 世界、13,452 状态、8,202 hidden+mask 组，没有再次使用原 32 test。

第一版对 continuation 与 terminal 比较使用全局 Lipschitz 上包络，第二版改为有向保守计算的 tanh 切线上包络；固定提交方向、tie 规则和其余约束保持。两版 Phase I 松弛分别为约 0.03019056、0.01969065，均取得半径内精确不可行证明。若线性约束为 Cδ≥d，存在 λ≥0 使

$$
L=\lambda^\top d>0,\qquad L^2>16\|C^\top\lambda\|^2,
$$

则半径 4 的任何 δ 都不可能满足该组约束。这里所有二进制系数按精确有理数校验，求解器状态本身不作为证明。该结论首先否定的是各自固定的凸内近似，不是全部非线性模型。

数据诊断没有发现额外 hidden 碰撞：raw84+mask 与 hidden49+mask 分组数相同，且各组的两 law 共同安全动作交集均非空。因此，现有证据不支持把失败直接归咎于一定缺少某个新输入字段。来源见 [joint196_v1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/254173071bc5d342c3e4db177205869274a27321/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/fit53/joint196_v1/) 与 [joint196_v2](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/254173071bc5d342c3e4db177205869274a27321/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/fit53/joint196_v2/)。

### 11.2 固定动作选择本身存在无半径限制的矛盾

在旧 chosen-action 规则下，5,887 条被选择的提交方向形成 signed-hidden 矩阵 A。精确重建找到 50 个严格正的 λ，满足 Σλ=1、Aᵀλ 的 49 个坐标全部为零。因此，将缓存 binary64 系数视为精确实数时，不存在使所有 Ab>0 的实数仿射 Belief 头：若存在，λᵀAb 必须为正，又必须等于零。

这个 Gordan 矛盾与半径大小、正 margin 大小和 tanh 近似无关，直接否定原固定方向标签。50 个支持中有 24 个状态组允许其他安全动作，说明“固定选一个看似合理的安全动作”可能给共享 head 引入无谓矛盾。它没有证明所有安全动作选择都不可能，也没有证明模型整体缺乏所需能力。独立检查重新核验了 hash 绑定的矩阵和全部精确等式，见 [joint196_gordan](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/254173071bc5d342c3e4db177205869274a27321/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/fit53/joint196_gordan/)。

### 11.3 符号可行性与概率校准是两件事

仅保留全部状态中只能安全提交一个方向的 5,290 个组，严格线性可分。第一份代数缩放的存在性向量距离父 Belief 为 1.206896，满足必要方向，却把概率范围压到约 [0.499786,0.500181]。设计集 independent law 的 Brier：train 从 0.215666 退到 0.249972，validation 从 0.221229 退到 0.249975。

固定这份 Belief 后，Q147 的一次真实尝试完成 26,904 次 parent/carrier Actor 前向，但 19,801 条约束不可行。更强的精确 Farkas 重建得到 λ≥0、Cᵀλ=0，连去掉全部正 margin 后的加权右端项仍为正。这否定原 frozen-B、原 witness、固定系数按精确实数解释的线性系的任何 Q 解；没有产生 Q 候选或候选全图收益。Gordan/Farkas 结论没有未经舍入误差分析就扩张为任意浮点 dot 实现的执行证明。

这一轮还修正了一个重要动作次序问题。若安全集合为 {STOP₀,SUBMIT₀,SUBMIT₁}、最高提交分数为 c、严格 margin 为 m，则对 unsafe continuation 的预声明 margin-witness 并集是 q≤max(0,c−m)。当 0<c<m 时，STOP 比最高分提交提供更弱且仍安全的约束。包含 6,083 个 singleton 组及 359 个固定安全动作组的必要子集，仍然只针对这份正 margin-witness 族；它不包含所有真实安全策略，例如 c>0 时，原 argmax 还可能在 c−m<q<c 处安全。该子集数值 Phase I 为零，但 61 行精确检查失败、范数也未通过；结果保持未判定，不能写成已证明可行。完整负结果和校准诊断见 [safeset_diagnostics](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/254173071bc5d342c3e4db177205869274a27321/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/fit53/safeset_diagnostics/)。

### 11.4 最近父权重的 Belief49 QP 已取得可验证的解

对同一 5,290 条 signed-hidden 行，求解

$$
\min_b\frac12\|b-b_0\|^2,
\qquad Ab\ge4m,\quad m=2^{-20}.
$$

约束保证提交分数超过指定 margin，因为 tanh(2m)≥2m−8m³/3>m。真正必要的方向条件仅为 Ab>0；这里的 4m 是一个更强的充分余量条件。一次凸 QP 两步迭代得到 ΔB 范数 **0.01619648035**，全部约束和半径按精确有理数通过。对任意 λ≥0，对偶下界为

$$
D(\lambda)=\lambda^\top(4m\mathbf1-Ab_0)
-\frac12\|A^\top\lambda\|^2.
$$

原始固定 QP 的精确 primal-dual gap 上界约 **2.9681×10⁻¹²**，目标约 0.000131163。它证明该固定正 margin 问题的近最优可行性，不是整个安全策略族或全局 NDU 的最优性。源码、输入、向量 SHA 及冻结时刻在首次实际 Actor 求值前保存。

该阶段总 CPU 约 3.39 秒，没有 Actor 调用、新世界或神经反向传播。更小参数距离不能代替校准改善；实际浮点 dot/tanh/argmax、配套 Q 和完整双 law 控制价值都由下一阶段单独检查。

独立检查重新绑定全部 5,290 行及其 9,180 个成员状态、四个非零对偶乘子，并逐 Fraction 复算原始/对偶目标和 gap 分解，全部通过。强凸性还将候选到该固定 QP 唯一最小点的距离限制在 2.437×10⁻⁶ 内。数值求解使用的额外 2⁻³² tightening 并非严格全部满足，其最小 slack 约 −4.08×10⁻¹⁷；这不影响已精确通过的原始 4m 约束，但不能把辅助紧化也写成精确满足。方法、冻结和独立检查见 [closest_belief](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/254173071bc5d342c3e4db177205869274a27321/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/fit53/closest_belief/)。

### 11.5 四格设计消融首次通过完整双 law 验证

随后冻结 2×2 消融，分别改变 Belief 选择和 safe-witness 规则。旧失败格直接引用原件，新三格各最多一次 LP 和一次 QP；只有原始约束与半径的精确检查通过，才冻结完整候选并运行完整 Actor 和双 law 全状态价值。

| Belief | witness 规则 | 结果 |
|---|---|---|
| 原存在性向量 | 最高当前分数 | 复用原精确不可行结果，没有重跑 |
| 原存在性向量 | 按动作次序与最坏余量选择 | 仍取得剩余半径内精确不可行证明 |
| 新近父向量 | 最高当前分数 | 精确约束、真实 Actor、全部状态与两 law 均通过 |
| 新近父向量 | 按动作次序与最坏余量选择 | 同样通过，最终完整候选字节与上一格完全相同 |

因此，本轮可行性的变化来自固定 Belief 的改变，动作选择规则没有改变最终候选。按预声明同值排序选 `closest_highest`，其候选 SHA 为 `b7a831c5cf7f0e76c0e4cbe87735ca7af134d35451d1aa9ebf9245cf94656870`。它与父模型的 head 增量范数为 **0.10591779846**；共同 W1 charges 列删除另计。

两格成功候选各自实际改变 156 个动作。在全部 13,452 个设计状态中，两 law 都是 **0 个价值退步、304 个价值改善**；33 个起始状态中都是 **0 个退步、9 个改善**。设计世界等权的平均 root 增量为 independent +0.04697042645、learned +0.04594129714。两次验证运行不等于两份独立模型或统计样本。

校准并非全指标改善：independent train Brier 从 0.21566606559 轻微退到 0.21567993132；validation 则从 0.22122933784 改善到 0.22119823995。完整结果保留该微退，且这些描述性校准指标未参与本轮候选选优。

本轮新增 13,452 次 carrier 前向、26,904 次候选前向、198 次全图价值计算（80,712 次状态值更新），CPU 51.48 秒、墙钟 52.49 秒。旧 parent 和旧 carrier 使用原 hash 绑定缓存，未计作新增前向。输出约 15.20 MB，资源监督正常退出；没有新 seed/world，也没有原 32 test 读取。**这是设计集上的完整通过；其后独立 Fresh128 检验已完成，结果见第十二节，不能再据此宣称泛化保值。** 冻结协议、源码、全部三格 solver 结果和汇总见 [四格消融完整公开证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/254173071bc5d342c3e4db177205869274a27321/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/fit53/factorial_safeset/)。

### 11.6 配套 Q147 也取得独立原始—对偶误差界

对已经冻结的 `closest_highest`，独立核验固定 Belief、固定 witness、原始 19,801 条线性约束的最小距离 QP。全部原约束用 Fraction 重算通过；冻结候选的 Q147 与 Belief49 参数字逐项匹配。一次 NNLS 在预声明的 38 个近活跃行上构造非负对偶乘子，不改变候选。

原始目标为 0.005478127027423062，对偶下界为 0.005478126203503294，精确 gap 约 **8.2392×10⁻¹⁰**，约为原始目标的 1.5040×10⁻⁷。gap 恒等分解和全部输入绑定经过独立检查；强凸性给出到该固定多面体唯一最优点的距离向外上界 **0.000040593589858116376681**。

这证明求解器已经接近这一个固定 QP 的最优解；改变安全 witness、Belief 或输入层会改变可行域，因此不能将其当作联合 196 参数、所有安全策略或 NDU 的全局最优证明。本核验耗时约 8.34 秒，没有新 Actor、world、熵或训练。原源码、冻结、结果与独立审阅见 [Q147 对偶界](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e78c168250bf740ac515b98352dcf2bf80972036/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/fit53/q147_dual_bound/)。

### 11.7 所有安全动作并集的下界仍然很松

为避免把固定 witness 的近最优误写成更大可行域的最优，又做两种必要约束下界。逐组安全 witness 检查覆盖 8,202 组、11,664 个选择，得到固定 Belief 下 Q 距离下界 **0.02302964846**；实际候选 Q 距离为 **0.10467212645**。下界平方与候选平方的比值只有约 0.04841，说明当前可验证下界很弱，不能解释成优化已完成 4.84%。

另一组全局必要 dual 只保留可证明适用于所有允许安全选择的行，去除正 margin 之后，用精确 ray 缩放获得目标下界 0.0001303876396358134，对应距离 0.01614853799，反而弱于前述逐组下界。候选原始目标仍为 0.00547812703，gap 约 0.00534773939。该结果保留，没有挑选较好表述掩盖弱界；也没有得到所有安全策略或联合 NDU 的全局最优证明。

## 十二、Fresh128 独立检验：完整修复仍有泛化损失

### 12.1 事前冻结、原始执行与四个主结论

完整源码、模型、七个 arm、样本数、世界定义与检验规则先推 Git 并逐字回读，再于 **12:49:15.516 EST** 获取唯一熵，12:50:55.929 完成科学输出。排除原有 3,440 个已知签名后，128 个 proposal 全部接受，无旧签名或相互重复；64 IID、64 OOD。实际覆盖 56,097 个状态，调用原 Actor 392,679 次，构造 256 套 law 图，执行 1,792 次固定策略价值遍历、785,358 个状态值更新。科学 CPU 约 100.78 秒，外层墙钟约 101.69 秒。

以下 mean 是完整修复相对 parent 的根价值差，SE 仅作描述。每个主检验 α=1/128，四项合计不超过 1/32。统计单位是独立世界，不是相关状态。

| 分布与 law | 根差均值 | 描述性 SE | 根损失/相同/改善世界 | 预声明 Hoeffding 下界 | 通过 |
|---|---:|---:|---|---:|---|
| IID / independent | +0.00189690 | 0.00907170 | 6 / 47 / 11 | −0.98131731 | 否 |
| IID / learned | +0.00319860 | 0.00924392 | 6 / 47 / 11 | −0.98001561 | 否 |
| OOD / independent | +0.03383762 | 0.01351534 | 3 / 49 / 12 | −1.15380726 | 否 |
| OOD / learned | +0.03328031 | 0.01396178 | 3 / 49 / 12 | −1.15436457 | 否 |

四项主检验均未通过。宽下界反映该预先选定有界检验在当前样本数与效应尺度上的分辨率；它不能解释成均值被证明为负，也不能因均值为正而宣称已经证明提升。任何一套 law/任一状态发生损失的世界共有 **IID 45/64、OOD 32/64**。同样，这不是实盘收益数据。

### 12.2 直接编辑、旧训练对照与模块消融

下面是 independent law 的描述性根差均值，所有方案均在产生这批世界之前冻结。旧 exact/gradient 来自不同目标和既有选择预算，表内不能把它们与新的结构修复称为预算匹配的求解器比较；两者在这批保存状态上仍具有完全相同的动作与价值。

| 方案 | IID mean ± SE | OOD mean ± SE | 任一 law/状态受损世界 IID / OOD |
|---|---:|---:|---:|
| 仅 charge 清零 | +0.003797 ± 0.003367 | +0.006946 ± 0.007535 | 64 / 53 |
| charge 清零 + 新 Belief | +0.003812 ± 0.003402 | +0.007867 ± 0.004776 | 62 / 51 |
| charge 清零 + 新 Q | +0.001214 ± 0.009125 | +0.031040 ± 0.013518 | 56 / 43 |
| 完整结构修复 | +0.001897 ± 0.009072 | +0.033838 ± 0.013515 | 45 / 32 |
| 旧冻结 exact | +0.016121 ± 0.013936 | +0.020013 ± 0.014086 | 62 / 36 |
| 旧冻结 projected gradient | +0.016121 ± 0.013936 | +0.020013 ± 0.014086 | 62 / 36 |

完整修复的 Belief Brier 在四个分布/law 汇总上均略低于 parent；例如 IID independent 0.2196265720→0.2195843896，OOD independent 0.2229541895→0.2228905539。校准均值的这一小幅改善没有消除策略损失。

Belief×Q 的根效用交互 `full−B−Q+charge_zero` 在 IID independent 为 +0.00066711，在 OOD independent 为 +0.00187619；这只是保存结果的描述性分解，没有追加显著性宣称。分数的模块可分离并不意味着完整策略价值可线性相加。

### 12.3 损失的精确位置

保存的奖励和概率以原 binary64 值转为有理数并按原协议归一化。事后分解验证 128 个外层 archive、640 个内层数据文件身份、256 套 law、121,332 条合法动作边，完成 **112,194 个逐状态恒等式与 256 个根占用恒等式**。

| 分布/law | 受损状态 | 当前动作有负优势 | 动作不变、仅后续传播 | 动作改变且局部非负、后续致损 |
|---|---:|---:|---:|---:|
| IID / independent | 289 | 130 | 159 | 0 |
| IID / learned | 288 | 131 | 157 | 0 |
| OOD / independent | 267 | 173 | 93 | 1 |
| OOD / learned | 265 | 170 | 92 | 3 |

两套 law 的受损根世界集合相同，共 9 个（6 IID、3 OOD）；**全部根动作未变、根局部优势为 0**。IID 的负占用贡献主要来自 READ→WAIT，OOD 则包括 WAIT→READ、WAIT→SUBMIT1 等。贡献汇总覆盖全部世界，不能误写成仅来自净根损失世界。

截止状态禁止 WAIT/READ/REPAIR，因而在隐藏表示、mask 与 Belief 固定时，Q147 无法改变三个终端分数。IID independent 的 14,490 个截止状态有 63 个动作变化、32 个价值受损，其中 1 个在候选根分布下可到达；OOD independent 相应为 14,574、63、36、0。这是处理终端 Belief 的必要线索，不是声称这些局部计数就是根损失的全部原因。

### 12.4 原件、独立审计与恢复边界

原科学实验完整输入/结果 ZIP 为 24,756,948 B，SHA `fbb3bdd25f13dac45b2c2db8907d0cb640affe2a1de5250b35625fce5b4b2548`，已保存 Library。独立结果审计逐项核对全部七 arm、两 law、128 世界、精确统计与 B/Q 参数分离。原 `RESULT.json` SHA 为 `f3b00a9fc5bf584fab96abdb621de413664f5b4473ac3e23892cc8120853f17a`。

事后分解首次执行已 exit=0，其原 stdout 和回执已推 Git；之后临时环境重置使尚未归档的完整事后输出丢失。从上述原科学 ZIP 进行一次明确标注的确定性审计重建，全部保留科学字段与原 stdout 相同。原科学 Actor、世界、优化或检验没有重跑；重建程序含占用递推。重建完整包另存 Library，SHA `4fbbb6eae95ba8dfe6f9348e68cdcacd9a0d5937b92ba44312bf3fa9d72f4f3b`，不冒充原完整输出字节。

公开结果见 [Fresh128 完整汇总](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e5156772fe932e5fa88e26cb65a8a3b0b298b28e/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/fit53/fresh128_results/)，分解与重建说明见 [机制审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8c6994883796993ee76a0d584cb0540187a28907/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/fit53/fresh128_mechanism/)。这 128 个世界已经曝光，不能再次作为后续调参的独立测试。

## 十三、把权重变化、控制价值与 NDU 目标分开

### 13.1 固定策略区域内，继续改参数可能没有收益

对固定完整有限 DAG、奖励、转移与合法动作，如果所有状态的 argmax 不变，则全部状态价值都不变。固定 49 维 hidden 后，可用各动作分数间隔与 Lipschitz 常数计算明确的 head 动作不变半径。continuation–continuation 的常数为 √2‖h‖，continuation–terminal 为 √5‖h‖/2，两个相反 terminal 为 ‖h‖。这解释了连续拟合改善与离散策略收益的脱节；不适用于直接消费概率值的 PRICE Brier。

对于一般坐标单调的递归 NDU，在完整 DAG 上选择使父 continuation 下递归值不下降的动作，逆拓扑归纳可证明新完整值不下降。该结论只给弱改善，不将 clip(E) 与 E[clip] 混淆，也不把加性占用恒等式推广到任意非线性 NDU。一步保值约束只是充分内近似；后继改善可以补偿当前负一步优势。

完整推导与独立数学审阅已推 [策略区域及单调递归目标](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/372d48fe31a09b368dbd2301f5d44e5ad3c98a56/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/policy_geometry_ndu/)。审阅纠正了“安全交集空等于完整策略不可能保值”的过强陈述，并保留修改记录。

### 13.2 一次联合曲率求解的实际结果

新方法在同一 33 设计世界、196 个 head 参数、半径 4、逐组 Belief logit 信赖域 |d|≤1 中，同时求解 Belief 与 Q。使用 `tanh(z/2)` 的严格整数区间、误差项及全局 Taylor 上界 d²/10；两个相反 terminal 使用系数 2。固定 safe witness 后得到凸 QCQP，目标仍是最小化离 parent 的 head 距离。

源、协议、输入与 numeric profile 在求解前远端冻结于 `03a24f9aa2851af72c3e0fca88e0771598ca7e7d`。唯一 SLSQP 调用用 5 次迭代、约 7.05 秒；总监督约 49.84 秒，峰值 RSS 438,940 KiB。head 范数从参考的 **0.10591779846 降至 0.07585931486**，下降约 28.38%。两方案还共同包含范数 0.49292910014 的 W1 编辑；合计范数实际是 **0.50418020369→0.49873212591，仅下降约 1.08%**。head 改善不能冒充全参数编辑范数下降 28.38%，也不表示修改坐标数减少。独立 192-bit 区间审计与 Fraction 核验覆盖全部 8,202 个中心、19,801 条比较、16,404 条 trust 与一条半径约束；38 个非负乘子给出该固定 QCQP 精确计算的原始—对偶 gap 上界 **1.68976640927×10⁻¹¹**，并非直接知道真实最优值后的误差。

冻结候选后实际调用原 Actor 13,452 次，完成双 law 132 次全图价值遍历（66 次父基线、66 次候选）、53,808 次状态更新。全部动作位于共同 safe 集，各状态相对 parent 均不退步；122 个动作变化，470 个 state-law 改善。后者不是 470 个独立样本，也不是新分布检验。

**新候选相对既有修复 reference，在每套 law 下有 2/33 个设计世界根收益下降、31 个相等、0 个上升。** 每套 law 改善状态由 reference 的 304 个降为 235 个。这是最小修改量目标允许的收益回退，不能把更小范数包装成质量更优。因此下一步的明确新问题是以 reference 完整价值为下限，再最小化参数距离，而不是继续只保 parent。原 v1 的源码、结果、负比较与一次执行身份全部保留。

逐状态相对 reference，每套 law 均有 94 个退步、16 个改善、13,342 个相同；全 33 根均差分别为 −0.0078964655、−0.0082959769。只读缓存分析中的总体 Brier 略有改善，旧 368-state 世界则略退；参考 p 未单独保存，因此由原 q5 分数反推带 binary64 RN 假设的误差包络，没有追加 Actor，也不把重建概率说成原始 p 字。完整结果、负比较与独立证明检查见 [联合曲率 v1 证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8a74670883350c097a27c40892ebb6b12c7772d8/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/joint196_curvature_v1/)。

### 13.3 参考价值下限的精确预检已完成

针对 v1 允许损失既有修复收益的问题，v2 改用 reference 完整价值定义共同安全动作，并固定 reference 实际动作作为 witness。原 source、131 个实际输入文件、numeric profile 和协议先冻结于 `49c8ebba27428446bdb634e5a50a18d387d93b9f`。原始预检在 60 秒硬上限下完成，墙钟约 **23.76 秒**，**0 solver、0 Actor、0 新 world/seed、0 test 读取**。

预检覆盖同一 33 设计世界、13,452 状态、66 套 law 图，26,904 条 reference Bellman 等式全部通过；8,202 组共同安全集合没有空集，组内 reference 动作均一致。新矩阵有 19,943 条比较约束，计入 trust 和半径后共 36,348 条。reference 在原始精确约束下可行，最小余量约 **2.32829393×10⁻¹⁰**。15 个组出现旧 parent 安全集合外的新安全动作：reference 后继改善使 continuation 动作更有利，安全集合不必单调缩小。

原 18,970,360 B 预检完整 ZIP 已构造并记录 SHA，但随后执行环境断线，Library 上传失败。原 source/input 包已保存，原终局回执和汇总已在 Mac 与 Git 保留；没有将尚未恢复的完整矩阵说成已交付原件。新 fit 源码已修复并独立审过“先验全部输入字节，再 import vendor”的顺序，仍待实际环境资格和最终冻结。**目前 v2 尚未调用求解器、尚未产生候选。** 后续若原临时矩阵丢失，应把从已保存输入重建矩阵明确记为新的派生产物，不能冒充原原件。

上述预检只证明 reference 满足这一个固定问题，不证明新最小范数候选一定改善 NDU，更不产生独立泛化结论。预检原件保留范围见 [终局回执与恢复说明](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/273f433afc6237e0bfaa2f7d9e2b34502c9ca0bd/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/joint196_curvature_v2/offline_retained/)。

### 13.4 先区分最优值、信息障碍与共享参数障碍

对有限 DAG、有限合法动作和逐坐标单调的固定递归算子，可以逆拓扑求每条 law 的完整状态最优值 V*。它是已知图中无参数限制的基准，不是模型已经达到的值，更不是未知市场最优值。

若同一实际输入组必须输出同一个动作，把组内所有状态及 law 的 oracle 最优动作集合求交。交集为空可严格排除“同时实现全部状态、各 law 的无约束最优值”。这不排除改善 parent，也不排除该参数族的折中最优。若同一个状态在不同 law 下已经冲突，应归因于目标/信息条件，不能全归因于表示容量。所有组交集非空后，还需判断同一套共享权重能否同时实现各组动作；局部分组兼容不保证共享线性 head 可实现。

进一步定义一步 oracle 缺口 d(s,a)=V*(s)−Φ_a(V*)。单调性给出任意策略的实际 regret 至少为其所选动作的 d。同组不可避免的最坏 regret 下界为 min_a max_(s,law) d。只有加性递推才有根 regret 等于候选占用权重下的非负 d 之和；不可达状态冲突不阻断根最优，不能把全状态排除直接移作根值排除。

对合法 reference 策略，其实际动作在所有规律的弱安全集合中；若分组完整且组内实际动作一致，共同弱安全交集必非空。这不能保证正 margin、曲率内近似或 norm cap 的 QCQP 可行，故仍需要上一节的精确预检。

这些是本轮新推导，尚未执行 oracle 数值诊断。完整条件、反例和 regret 推导见 [最优值与表示障碍](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5113c1787e73fbe3d53225a798326e56105405d6/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/policy_geometry_ndu/Optimal_Value_And_Representation_Obstructions_ZH.md)。逐轮全状态/全部 law 不下降、至少一个值严格改善，在固定有限纯策略集合上只能接受有限次严格值改善；这并不限制失败提案次数或保证当前共享参数族的全局最优。只缩小权重范数而值不变的平台可以无限延续，应显式停止或检查已见策略。

### 13.5 F64 科学结果不能直接迁到 HIA F32 编辑

若隐藏表示和 head 同时改变，点积误差必须包含 |h|·ε_q、|q|·ε_h 和 ε_h·ε_q，再加实际乘加误差。Belief 的理想 tanh(z/2) 是 1/2-Lipschitz，但还须计入原、目标激活实现的误差；两个相反 terminal 的差需要两倍共同激活误差。

因此目标动作 margin 要预留双方分数误差，且须重新固定 mask、tie、dtype、累加、FMA/TF32/FTZ 和激活语义。当前 F64 原约束约 10⁻¹¹ 的小余量不能由“F32 内核测试通过”自动保护。本轮没有实施目标 dtype 转换，没有用 F64 半字伪装 F32 元素，也没有让尚未资格的新 owner 消费该科学候选。目标部署前仍需目标真实 Actor 和完整递归值复核；PRICE Brier 的连续预测质量不能由 argmax 保持推出。

## 十四、下一步研究与阻塞

| 事项 | 已完成 | 剩余条件 |
|---|---|---|
| 真实checkpoint与训练身份 | 字节、图、历史lineage范围核验 | catch-up缺完成证据、gateway/feed/readiness仍需恢复确认；新未来数据与完整评估窗口 |
| 解析算子 | CTMC/Reset数值核对、尺度自由度证明 | 更广域实现与浮点边界 |
| 权重可达性 | ACT范数/保留界、固定动作或witness族的Gordan/Farkas精确排除、近父Belief QP与配套Q | 新分布、其他可编辑参数族及更广域执行语义 |
| 结构修复 | 旧世界保值、Fresh128 七臂及四项失败检验、精确机制审计 | 独立分布仍有状态/根损失，未来检验需新世界与延续的显著性预算 |
| 质量比较 | 同子空间exact/gradient、随机与模块消融 | 完整训练基线及充分资源/未来任务对照 |
| NDU | scalar Q32单调性、PRICE单位显式入口 | ACT/成本/终局统一目标与分支适配 |
| HIA运行库 | 两个机器码统计内核、v4原生链、480次新F32内核调用与10项typed metadata资格 | 新F32 owner构建/实际链、dev全量发布测试、真实episode provider、大checkpoint与全HIA owner |
| 云资源 | 尝试、失败链与fallback如实保存 | Kaggle认证、Colab原ledger reconciliation |

研究重点已从“多训练几次”转为明确的目标与约束：对设计集要求至少保留已有 reference 的完整价值，联合编译 Belief/Q，独立核对数学界与原 Actor，再冻结新的外部检验。原 3,440 个已知签名与新增 128 个无重复签名合计 3,568 个已曝光身份，必须完整保留；不能把已曝光 32 或 128 测试世界再次当成独立证据。

新 196 维编译器只编辑固定 hidden 上的 head；输入层更广的修改需要重新声明可写族、信赖域和 head×hidden 交叉误差界。公开方法中“可解释稀疏表”的架构启发也不能代替当前网络的因果验证。更大规模训练应在目标、可达性与实际数据就绪之后再做。

## 十五、发布与证据

研究目录位于qualification/wsp_checkpoint_graph_audit_20261217_77ebb；[CI PR #8604](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8604)保持完整增量与负结果。各次公开发布均按 manifest 核对远端 Git blob、字节数或逐字内容。原始 checkpoint、states/graphs、激活和候选 delta 保留在私有证据，不在公开文件中。[Trader PR #543](https://github.com/TrillionniumFoundation/heptatrader/pull/543)保存单位合同及真实 native 验证，[Runtime PR #477](https://github.com/TrillionniumFoundation/hepta-runtime/pull/477)保存原生编辑与完整 episode 验证的接线实现。

执行环境多次中断期间，使用此前 Library 原件、Git 固定提交和 Mac/ROG 持久副本保全。原始文件恢复按 SHA 核对；确定性审计重建另标来源和新时间，不冒充丢失原件，也不将已有实验重复计作新科学结果。v4 原生闭包的 656 份源内容已全部核对保存，原压缩 tar 字节未恢复这一边界仍保留。

本次完成的是上述可复核研究与实现增量。本文不把实验运行时间当作持续研究时长，也不声称已经持续完成20小时、获得生产收益或关闭全部科学与部署阻塞。
