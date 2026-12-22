# NDU 多模态输出组合：R19 研究、实现与实际验证

## 当前结论与新增结果

**encoder → 受控生成初值 → 全局递归 NDU → 动态输出资源分配，已有可继续检验的训练与推理实现路线。共同可行起点 θF 已存在；本轮 N6 的单 bias 编辑和 N7 的 207 个视频 bias 联合编辑，都已通过原 96 项质量门及独立 cold 重放，并得到严格正的 mean 与递归 NDU 增益。N7 的 NDU 增量下界约为 6.661384333605×10⁻⁷，是 N6 增量上界的约 244.4128 倍，达到事先冻结的 16 倍门槛。**

N6/N7 解决了固定训练银行、真实 codec 和固定动态分支约束下的非零可行更新问题。此前 N5 的三组九候选结果完整保留：六个非零候选仍不可采用，三个资源零方向仍复现 θF。后续两项编辑是有限参数集合上的局部改进；逐坐标收益都不下降的结果尚不能区分 NDU 与强均值基线的训练优势，也不构成全局最优组合。

当前实物仍为 827,123 参数、固定预编码训练银行上的四输出生成研究实现。原始 encoder 与生成器的联合训练、共同资源控制 w、在线 target-free critic、规模与未见数据泛化仍是实质开发目标。历史 encoder 银行的真实 forward 记录与本轮新增 0 次 encoder forward 分开保留。

R17 已提交 HNMF 独立参考 crate 的五个源码文件与独立 Cargo.lock 修复，其真实 14 项测试和旧过滤器反例已接收。F57 已验收修复继续保留；F60 完整 core gate、F61 原生验收及跨主机数值一致性仍开放。Guardian 接受器新增 10 项 Python 回归真实通过，原外层作业退出 1 的历史保留。B65-06 的旧实现三项反例均按预期失败，修复后的 116 项测试及 required just fmt 全部通过，格式化前后产品源码逐字节一致。

本轮已完成固定基线 9b849ab60cb26677831b3fcac409317093e9585e 到 main 快照 20b364bbb7d36da37a7d2015134468322d637412 的完整树比对：1,792 个新增路径、17 个修改路径、0 个删除路径。保留 3,326 个身份未变的已有阅读，重新审阅 17 个变化版本，再审 20 个新路径，得到快照 20b 的 **3,363 条正式语义覆盖**。其总分母 **14,428** 来自原 12,636 加完整新增 1,792 的推算，剩余 **11,065**；相同子树未重新做全量 census。随后观察到 main 133f1845c643736c132d989ab20350f460e41b5a 又前进 60 个提交，完整新增差异仍需接续。所有数字均绑定快照，不把旧阅读自动算到新版本。

B67 已实际验收 Git 环境隔离与 SQL 比较的 67/67 回归、技能排序与持久化计划绑定的 43/43 回归，两组均保留旧实现的三个指定失败及 required just fmt 结果。N7 warm 的 41 件原始内容与 cold 的 37 件原始内容已完整保存。N8 的四个固定策略目标、完整 I100 路径推理实现与载体已完成审阅，原生作业 1a29bd361a0-d253-791f 正在执行；候选是否实现、是否通过原质量门、是否需要进一步修复，以原作业结果为准。完整 R18 说明保留在 [R18_STATUS_PRESERVED_ZH.md](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/R18_STATUS_PRESERVED_ZH.md)。

## 1. 要优化的数学对象

初始条件应写为 s₀ = Eφ(x, m)，其中 x 是可用模态，m 包含缺失模态标记、时间对齐、任务条件和预算。encoder 输出共同语义状态及各模态状态，而不是已经确定的最终答案。生成状态 sₜ 至少包括共享语义、四模态生成进度、已形成的输出、剩余预算及使未来回报具有条件 Markov 性的历史摘要。若该摘要不充分，控制器应处理 belief state 或完整历史。

在连续时间解释中，可以研究

dsₜ = bθ(t,sₜ,aₜ,wₜ)dt + σθ(t,sₜ,aₜ,wₜ)dWₜ，

并按需要增加跳跃、首次到达、reset 和停止机制。这里 a 是生成或 refine/STOP 动作，w 是算力、时延或其他资源的连续分配。实际离散实现不必假定已经存在一个合法的连续扩散极限。尤其是把每一步任意噪声叫作 Brownian motion，不会自动给出正确的尺度或生成元。

全局递归效用可用带控制的 BSDE 表示：

dYₜ = −f(t,sₜ,Yₜ,Zₜ,aₜ,wₜ)dt + ZₜdWₜ，Y_T = G(s_T)。

在适当的状态充分性、可积性、比较原理及动态规划条件下，目标为最大化 Y₀。相应 HJB 形式为

∂ₜV + sup_(a,w) { L^(a,w)V + f(t,s,V,σᵀ∇V,a,w) } = 0，

终止、障碍和 reset 机制需要各自的边界或拼接条件。这是问题的结构表达，并未证明当前神经网络实例的最优解存在、唯一或全局可求。

有限生成树可以直接实现嵌套的条件风险调整。以收益的 entropic certainty equivalent 为例，α>0 时

CEα(X | h) = −(1/α) log E[exp(−αX) | h]。

逐节点折叠条件 CE 与事先指定的效用聚合器，才构成与该离散树一致的递归目标。只在最终输出分数上加一次风险罚项，通常是另一问题；预承诺风险与动态条件风险不能混用。

这与 Merton 消费—投资问题共享“状态—受控动态—递归价值—预算—动态最优决策”的组织方式。经典 Merton 的 CRRA、同质性、可交易资产和线性财富动态并未在生成任务中成立，因此不能把其闭式资产权重直接当作多模态最优分配。理论参照为 [Merton (1971)](https://www.sfu.ca/~kkasa/Merton_71.pdf) 与 [Duffie and Epstein (1992)](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)；本仓实例需要自己的假设、状态、支付与误差分析。

### 1.1 区分三类控制

| 量 | 在生成系统中的含义 | 必须由什么确定 |
| --- | --- | --- |
| a / route | 选择生成、refine、分支或停止 | 条件价值、质量约束、实际可行动作 |
| q | 随机策略或输出分支的条件分布 | 概率单纯形、同一状态下的分支回报 |
| w | 对不同生成过程的资源份额 | 资源如何改变转移、质量、时延和协方差 |

q 的变化可以改变随机选择分支的概率，却不自动改变单个生成器的物理算力。w 的意义必须落实在实际转移核、费用和联合质量中。四个输出的公共语义与相关风险必须进入状态或联合支付；不能只分别优化四个局部评分，再把平均值叫作全局组合最优。

## 2. θF：原质量门下首次完成的共同起点

R4 v2 的 48 列方向受限于分散的 17 词写入，并具有正的受限 LP 缺口。R16采用明确的 top-8 方向集合 K = conv(B₁, B∞/8)。相应支持函数为 max(‖·‖∞, ‖·‖₁/8)。这改变的是可用方向几何；原质量下限、原参数半径、原候选步长菜单和最终实际输出验收保留。

有效数学上界与最紧整数界分开记录：ceil(√48)=7，8 仍是可用上界，相关 erratum 已随源码归档。精确受限 LP 模型达到零 primal/dual 缺口；这一局部模型事实与神经生成的实际质量验收分别核对。

### 2.1 完整固定菜单结果

| 候选步长 | 原质量坐标通过 | 最大质量缺口 H | 最终用途 |
| --- | ---: | --- | --- |
| 1 | 96/96 | 0 | 通过共同 θF 验收 |
| 1/2 | 95/96 | 2279/204550963200 | 保留未通过结果 |
| 1/4 | 93/96 | 2281/102275481600 | 保留未通过结果 |

完整步长还通过原文本、定义域、受保护参数、结构及严格 legacy CE 门。其相对原 θ₀ 的参数平方距离为

2370560502984563158905735403895464707 / 1361129467683753853853498429727072845824，

处于原 1/8 参数半径内。θF 有 3,308,492 字节、827,123 个 F32 参数字，完整 SHA-256 为 e151a213a5b01e1fff61efab01c8d55d5950d46142be8c8335728d5ee48ad8a1。布局完整 SHA-256 为 ea938b7b80035d45c1123d2db3f9879ff1e0e8f875f1cad67e41b21646d71b57。

R16实施 48 条新 F64 质量 VJP、2,304 次收缩、一次 LP、一个方向和三个固定步长。三个候选共 24 棵生成树、1,824 份媒体、288 个质量位置。每个方向支持上的实际新写入由旧方案的 17 词增加到 816 词。相对原 θ₀ 的完整检查覆盖全部 827,123 词；受保护 291,920 词保持，535,203 个可变词中实际变化 528,646 个。

warm 作业 1a29a185161-d253-5669 正常退出，输出完整持久化；全 cgroup CPU 86.879081 秒、墙时 90.5322172991 秒、峰值 RSS 464,777,216 字节。资源记账记录的是实际执行，未用作持续研究时长的替代。

### 2.2 独立冷重算

cold 作业 1a29a1de6ac-d253-56f8 从保存的三组完整权重重新加载并重新产生原始输出，复核 24 份树归档、三组评估、endpoint、invariance 和最终决策。决策与独立生成的对应对象相符，原 96 项门的通过模式保持为 96、95、93。

cold 内部执行 3,383,589 次检查，读取 2,481,369 个参数字，273 次文件读取共 207,512,360 字节。实际 CPU 50.348422 秒、墙时 51.7474359842 秒、峰值 RSS 393,801,728 字节。ROOT 另完整接收 24 份选定对象共 7,020,864 字节，并进行 10,502 次精确有理数和身份核对，覆盖 288 个质量位置。

θF 的接收解决了“在原门下没有共同可行起点”这一具体阻碍。它没有完成全局 NDU 最优性、端到端训练优势、held-out 泛化或生产部署的证明。cold 复核也没有重新证明所有梯度、Gram 或自动微分语义。

证据：[ROOT_ACCEPTANCE.json](experiments/multimodal_output_portfolio/control/continuation_20261217/full_theta_phase1_video_top8_v1/root_actual/ROOT_ACCEPTANCE.json)、[ROOT_CHECKS.json](experiments/multimodal_output_portfolio/control/continuation_20261217/full_theta_phase1_video_top8_v1/root_actual/ROOT_CHECKS.json)、[warm RESULT.json](experiments/multimodal_output_portfolio/control/continuation_20261217/full_theta_phase1_video_top8_v1/root_actual/RESULT.json)、[cold RESULT.json](experiments/multimodal_output_portfolio/control/continuation_20261217/full_theta_phase1_video_top8_v1/root_cold/RESULT.json)。

## 3. 同一 θF 的三组比较与随后单参数改进

N5 先修正目标导数收集范围：终端收益只对真正终端输出反传，动态费用与物理资源目标保持其实际定义。72 条 VJP 包括 48 条质量和 24 条目标；实际完整梯度审计覆盖 75 个梯度文件。终端资源目标的梯度为零，不能沿用旧的非终端代理梯度，或为得到一个非零方向而改变目标。

共同参数候选使用相同 θF、原 θ₀ 半径、质量门、数据顺序、三档固定步长和筛选规则。均值与 NDU 分别求解一次受限 LP；资源目标使用解析零方向，不额外求解不必要的 LP。没有按结果临时加候选或放松约束。

| 固定候选族 | 步长 1 | 步长 1/2 | 步长 1/4 | 完整可行性与最终选择 |
| --- | --- | --- | --- | --- |
| 均值方向 | 94/96 | 95/96 | 95/96 | 三个非零候选均不可采用，保留 θF |
| 递归 NDU 方向 | 94/96 | 95/96 | 95/96 | 三个非零候选均不可采用，保留 θF |
| 实际资源目标零方向 | 96/96 | 96/96 | 96/96 | 三个对照复现 θF |

九个候选的 864 个质量位置中 856 个通过。均值与 NDU 的方向逐字节相同，各档实际 checkpoint 也相同；本次固定模型和目标下没有 NDU 优于均值的结果。非零候选的原始 mean/NDU 虽上升，不能把违反硬质量门或固定分支结构的候选计为可实现收益。

完整步长、半步、四分之一步分别出现 40、12、4 处分支计数变化，具体表现包括 Hamilton 分配由 [3,2,2,3,6] 变为 [3,3,2,2,6]。四分之一步仍有视频质量缺口 3187/409101926400；该失败 context 的全部九个节点计数保持原值。因此分支跳变不能单独解释这个质量失败，也不能把缩小步长当作质量可行性的保证。

warm 作业 1a29b0cfd50-d253-69a7 退出 0，生成九组完整候选、72 棵树与相应评估。独立 cold 作业 1a29b2bdbab-d253-6b27 退出 0，从冻结的完整权重重新产生输出，九组 checkpoint、layout、edit、assessment、endpoint、structure 及 72 棵归档均与 warm 对应对象一致；cold 未新增 LP 或 VJP。cold 实际墙时 166.643 秒、全 cgroup CPU 162.931 秒，三个族均选择原 seed，strict_ndu_advantage=false。

ROOT 已完整接收此处链接的结果、候选选择和完整 cold receipt；大的原始权重/媒体逐字节 ROOT 独立接收仍须按清单继续，不能把 native 内部全量比对或一个结果摘要当成 ROOT 已独立收齐所有原始字节。

证据：[warm RESULT.json](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/common_theta/warm/RESULT.json)、[warm 独立复核](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/common_theta/warm/INDEPENDENT_REVIEW.json)、[cold RESULT.json](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/common_theta/cold/RESULT.json)、[完整重放比较](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/common_theta/cold/COMPLETE_COLD_RECEIPT.json)、[冻结选择](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/common_theta/cold/TRAIN_SELECTION_FROZEN.json)。

### 3.1 固定条件分布下的理论结果

对固定归一化概率 p 和 x∈[0,1]，设 R(x)=F⁻¹(μ−Varₚ(x)/4)，F(r)=9r/8+r³/64。局部算子逐坐标单调、凹，L∞ Lipschitz 常数可取 8/9。含直接 STOP 的两层递归可取曲率上界 Ktree=18700/19683。若整个线段内的条件概率、公共分区、拓扑、profile 与费用坐标保持固定，精确终端梯度 g 满足

ΔNDU ≥ gᵀδ − (9350/19683)‖δ‖∞²。

这是关于真实终端 payoff 变化 δ 的界。把 δ 写成 JΔθ+e 时还须扣除至多 (8/9)‖e‖∞ 的 chart 失配；浮点梯度和算术误差须另行控制。它不证明共享神经参数目标凹，也不覆盖条件分布已跳变的候选。原生 VJP 的一个小残差不能代替统一梯度误差界。

独立数学复核和有理数核算见 [FIXED_LAW_NDU_PROOF.md](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/theory/FIXED_LAW_NDU_PROOF.md)。N5 的六个实际非零候选均离开原固定分支单元，不能凭此定理宣布它们的更新已获接受。

### 3.2 N6：真实量化边界下的一个非零可行改进

N6 将 proposal 限制在共享视频 head 的一个像素行：16 个权重与 1 个 bias，共 17 个可写参数。先在冻结状态上选择一个有明确整数像素收益的事件，再解一次有限 LP，最后按实际 F32 写回并重新生成输出。实际只改变了像素行 3518 的 bias，即全参数字数组的索引 818353；该行其余 16 个权重和全部其他参数均未改变。此处的一次 LP 与 N5 的两次目标 LP、恢复 θF 时的 48 条质量 VJP 是不同阶段，本轮 N6 没有新增 VJP。

候选 checkpoint 的 3,308,492 字节 SHA-256 为 ffd7a46bc0ab600f674663cf056d32d3af7f7f74f3362a58edd715829503ac39。它保留 θF 的 policy 参数、原 θ₀ 的受保护字节和原 1/8 半径，实际相对 θ₀ 的参数平方距离为

2370661802725850990709009590134448899 / 1361129467683753853853498429727072845824。

固定 flow 与 policy 本身不足以固定后继状态，因为 head 输出会经 codec feedback 回到状态。本轮实际检查了 24 个内部视频 payload 的原字节不变、128 个终端视频 probe 的整数误差不增，再运行完整 8 棵树，核对内部公共 payload、policy 节点、条件 law、公共分区、计数与成员关系保持。584 个实际叶子 Q32 支付全部检查，其中 32 个正概率叶子严格提升；没有用连续 chart 通过来替代实际 codec 和整数门。

| 实际检查 | N6 结果 |
| --- | --- |
| 原质量下限 | continuous、fine64、legacy 三种 law 合计 96/96 通过，原下限不变 |
| 质量坐标相对当前 θF | 文本、图片、声音的 72 个坐标精确不变；视频 24 个坐标严格提升 |
| 参数变化 | 827,123 个 F32 参数中只改变 1 个 bias；policy 和全部其他参数按原身份保护 |
| 动态结构 | 完整条件 law、公共分区、计数、成员关系及内部反馈 payload 保持 |
| 费用和资源 | 三种 law 的期望费用精确不变；固定 law 下该资源目标的参数梯度仍为零 |
| 使用范围 | 8 个 train context；0 个 held-out context；0 次新增原始 encoder forward |

warm 的一次候选构造已通过完整门，随后 cold 直接重构同一 F32 候选。代码沿用的内部槽位名 `mean_lambda_1` 只是兼容原 evaluator 的标签，不是均值训练臂或新的三组对照结论。

证据：[N6 warm RESULT](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/02f9c23a3ef26d709088b52ee4293359e4853d3b)、[ROOT 332 项有理数与原质量位置核对](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/3b264815dc13a5a07c1f9f2139f5a754e13624c1)。

### 3.3 mean 与递归 NDU 的精确增益

以下增益均相对同一当前 θF 参考，来自实际完整输出及原递归效用定义。令

D = 9671406556917033397649408。

| 量 | 实际结果的精确区间 |
| --- | --- |
| 候选 mean | [25414665809995/35184372088832, 25414665809995/35184372088832] |
| mean 增益 | [119205/35184372088832, 119205/35184372088832] |
| 候选递归 NDU | [5740061807254495178937509/D, 5740061807254495178937523/D] |
| 递归 NDU 增益 | [26359074024482358/D, 26359074024482387/D] |

mean 增益约为 3.38800987265×10⁻⁹，NDU 增益约为 2.72546437474×10⁻⁹；严格正性由上述精确分数的下界确定。资源目标没有改善。这个量级支持“存在一个原门下可行的局部严格改进”，不支持实际可感知质量收益、规模化训练效率或 NDU 相对均值方法的优势。没有将它解释为全局最优、测试时策略已可用或自动生产采用。

### 3.4 N6 的实际独立冷重放

warm 作业 1a29b424a47-d253-6d88 完成后，cold 作业 1a29b5176f4-d253-6f0a 实际退出 0，并报告完整持久化结果。cold 没有重新选择事件，没有新增 LP 或 VJP；它从冻结事件与已保存的 LP 结果重构同一参数后，重新执行 baseline、candidate probe 和完整生成树。

原生冷重放 receipt 报告 **16 个完整科学对象逐字节一致**：checkpoint、layout、edit，8 份完整树 ZIP，assessment、structure、endpoint，以及 2 份实际 guard。原 96 项门再次全部通过，584 个 Q32 检查与内部反馈/law 不变门保留。cold 实际执行 912 次 model head 与 976 次 codec decode；后者包括 64 次银行接收 decode。它没有新增原始 encoder forward，也没有使用 held-out 样本或自动采用候选。

独立复核对完整 RESULT、MANIFEST、receipt、RUNTIME 和 operation counts 作了 104 项 JSON 与身份一致性核对。ROOT 随后已接收 warm 清单全部 **40 件原件、15,780,852 字节**，并完整回读正常 Git 对象：包括完整 checkpoint、8 份 probe ZIP、8 份完整生成树 ZIP 及全部文本原件。最后 6 份完整树通过固定 DEFLATE 无损传输收取，解码后的每个原件与冻结 manifest 的完整字节数、SHA-256 和 Git 对象身份一致；传输作业另做全部原件前后核对。probe 与完整树分别计数。cold 的 16 对象逐字节一致仍是独立原生重放的证据；未将它冒称为 ROOT 又从 cold 目录传输了全部大二进制。

证据：[N6 全部原件接收记录](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r18/n6/ROOT_COMPLETE_ORIGINALS.json)、[完整 warm manifest](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r18/n6/warm/MANIFEST.json)。

资源记录也保留观察时点：warm 的 prepublication 观测为 CPU 45.509207 秒、墙时 49.03873890917748 秒；cold 相应观测为 CPU 32.634602 秒、墙时 34.074510376900434 秒。已提供的原 H 终态没有暴露最终 CPU/墙时，最终字段保持 null；不拿发布前观测替代最终总成本，更不据此声称速度优势或持续研究时长。

证据：[N6 cold RESULT](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/b9566b6bec95b91682e4ecbaa7836ec3f23aef76)、[完整 cold receipt](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/9b2088490d0f223b50e8478d67b9e5472638273d)、[cold 独立 JSON 复核](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/808702caca7fd9006028b5f3e003c5660f331739)。N6 完成的是这个冻结单行候选的可复现性门；下一步仍需更广参数空间内的受约束更新、真正同预算的目标比较及未见数据验证。

### 3.5 N7：207 个 bias 联合编辑，warm 与独立 cold 均通过

N7 使用与 N5/N6 相同的 θF、原 θ₀、原 96 项质量下限和同一训练银行。它一次冻结每行一个实际 F32 bias 事件与有限菜单，形成唯一联合候选，之后执行实际 probe、完整树与独立冷重放。warm 新 LP = 0、新 VJP = 0、新原始 encoder forward = 0；cold 不重新扫描、排序或选择事件。

**联合编辑的数学条件。** 对互异坐标的实际表示增量 δ，有
\[
\|\theta_F+\delta-\theta_0\|_2^2
=\|\theta_F-\theta_0\|_2^2
+\sum_j\bigl(2(\theta_F-\theta_0)_j\delta_j+\delta_j^2\bigr).
\]
程序用 F32 的精确整数表示计算该式，并另遍历全部 827,123 个实际参数字重算相对原 θ₀ 的范数。若实际联合输出保留全部 early payload，且每个终端的每个修改坐标平方误差都不增，则联合 SSE 的减少是这些坐标的实际减少之和；公共状态、分区及条件 law 的保持由完整树再次核对。整体 F32 GEMM 的逐行独立性没有被当作前提自动授予，全部联合字节和整数误差门仍实际执行。

在固定条件 law、支付 φ∈[0,1] 和原两层递归 CE 下，已有导数下界给出
\[
\Delta\mathrm{NDU}\ge (32/75)^2\,\Delta\mathrm{mean}.
\]
这项条件定理支持固定 law 内的单调性；改变 q、资源分配 w 或状态转移时，需要重新分析对应控制问题。

| 实际项目 | warm / cold 结果 |
| --- | --- |
| 修改范围 | 207 个不同视频 bias；其余参数、head 权重和 policy 保持 |
| 原质量门 | 96/96；72 个非视频坐标精确相同，24 个视频坐标严格提高 |
| early / terminal | 24 个 early 完整 payload 保持；128 个 terminal SSE 全部下降，未选择坐标精确相同 |
| 完整生成树 | 8 棵；584 个 Q32 坐标核对，128 个有正概率的终端叶严格提高 |
| 分布和费用 | 原公共分区、条件 law 及三个 law 的期望费用保持 |
| mean 精确增量 | 29135079 / 35184372088832 ≈ 8.280687495699×10⁻⁷ |
| NDU 增量下界 | 805311951527147635 / 1208925819614629174706176 ≈ 6.661384333605×10⁻⁷ |
| NDU 增量上界 | 6442495612217181109 / 9671406556917033397649408 |
| 原 θ₀ 半径 | 实际距离约 0.05103096519，小于原上限 0.125 |
| 预先冻结的较大增益门 | N7 下界 ≥ 16 × N6 上界；独立于 96 项可行性门，实际通过 |
| 数据范围 | 8 个 train context；0 个 held-out context；本轮 0 次原始 encoder forward |

N7/N6 的精确增益倍数下界为 6442495612217181080 / 26359074024482387，约 **244.412819897746**。绝对增量仍只有约 6.66×10⁻⁷，应保留这个量级。207 个实际可用的有限 bias 候选全部被选择，K 上限、步长与原半径没有排除候选；因此仅增大 K 或重排现有同一菜单不会改变这一端点。下一步要引入真正有资源机会成本及跨模态取舍的控制问题，才能检验 NDU 相对均值目标的贡献。

warm 原作业 1a29b745aec-d253-71b6 成功退出，完整 stdout/stderr 为 1,758 / 434 字节。ROOT 对真实结果运行 1,840 项精确 JSON/有理数检查，另核原执行身份及固定 law 下界。warm 的 57.489407 CPU 秒、59.524470021016896 墙秒是发布前快照；最终 H API 没有暴露精确的最终 CPU/墙时，最终值保留 null。

独立 cold 原作业 1a29b83a219-d253-733c 成功退出，完整 stdout/stderr 为 1,489 / 434 字节。它从同一冻结 207 行记录重建 checkpoint，重新执行 912 次 head 和 976 次 decode，完成 **16 件科学产物全字节比较**：checkpoint、layout、edit、assessment、structure、endpoint、8 棵完整树及 2 份 guard。原 96/584 门、原半径和 16 倍增益门再次通过。ROOT 对原终态、完整日志、全部比较名及 warm/cold manifest 身份作了 31 项接收检查。cold 的 62.183225 CPU 秒和 64.01965175429359 墙秒也仅为发布前观测。

N7 的 warm 全部 41 件原始内容共 15,960,959 字节，cold 全部 37 件原始内容共 15,811,423 字节，现均保存为普通 Git 内容并完成完整回读。checkpoint 由完整 N6 原件与 207 个实际 N7 事件无损重建，全部 827,123 字及最终完整身份核对；这一路径明确记录为重建，没有假称重新下载 N7 checkpoint。cold 中 11 件完整内容复用已接收的 warm 字节，并与实际 cold manifest 的完整身份一致。8 份 cold probe ZIP 各少 4 字节，独立解包比较确认 152 个媒体成员、1,917,632 字节全部相同；差异只在 PROBE.json 的 proposal 计数由 warm 的 1/144 变为 cold 的 0/0。原生重算、内容接收和生产采用仍各自验收。

证据：[warm 完整原件](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/n7/warm/ROOT_COMPLETE_ORIGINALS.json)、[cold 完整原件](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/n7/cold/ROOT_COMPLETE_ORIGINALS.json)、[probe 媒体逐字节比较](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/n7/ROOT_COLD_PROBE_MEDIA_COMPARISON.json)、[checkpoint 重建过程](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/n7/ROOT_CHECKPOINT_RECONSTRUCTION.json)。

证据：[N7 条件定理与冻结计划](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r18/theory/N7_PROOF_PLAN.md)、[warm RESULT](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r18/n7/warm/RESULT.json)、[warm ROOT 精确检查](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r18/n7/ROOT_WARM_CHECK.json)、[cold RESULT](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r18/n7/cold/RESULT.json)、[完整 cold 比较](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r18/n7/cold/COMPLETE_COLD_RECEIPT.json)、[cold ROOT 验收](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r18/n7/ROOT_COLD_ACCEPTANCE.json)。

### 3.6 N8：动态策略的可实现性与推理路径

本轮从真实 N7 全树和完整 assessment 出发，重算 72 个 actor 节点、三种 law 的 1,752 个叶概率、96 个质量坐标、584 个终端 Q32 支付，以及九个 profile/law 组合的全部节点效用区间。ROOT 实际进行了 29,439 项精确检查；这里没有新增模型 forward，也没有把 entropic 超越函数区间重新计算一遍。

研究上的关键发现是：当前 8 个 context 的 root STOP 净支付都严格高于同一规则下理想完美 refinement 的上界。原隐式算子 \(F(r)=9r/8+r^3/64\) 还对确定支付产生层数衰减，因而目标会奖励减少不必要的继续步骤。质量下限和带探索下限的策略仍可能强制继续；共享参数又把不同状态绑在一起，因此这不意味着“全部 STOP”已被证明可行。

完整有限反事实菜单包含 441 个 root/child count 组合，其中 225 个满足原质量和费用条件。均值与 NDU 选中同一最优组合。虽然一对相同费用/深度的候选存在均值与 NDU 的偏好反转，它们不是该菜单的最佳候选，所以不能拿这对见证宣布 NDU 胜过强均值基线。解析物理工作前沿的 127 个预算断点产生 6 段最优区间，在这些区间内两目标仍选中同一候选。

真正还需跨过的门是：反事实概率表必须由同一网络的 115 个策略参数，在全部 72 个状态上共同实现。72 个调用只有 59 个不同特征元组；23 维策略特征的秩最多为 18。逐节点独立选择最优概率只是放松问题，不能直接赋值给共享策略网络。

N8 将 827,008 个生成器参数字全部保持，只提议一次 F32 策略写回；四个目标 J/A/B/R 事先固定，单个数值子进程逐个求解，失败不补零、不重试。每个实现成功的候选都重新生成 8 棵树，检查原 96 项质量、原 \(\theta_0\) 的 \(1/8\) 半径、三种 law 的原费用上限、完整媒体与状态结构。候选池统一包含当前零更新，比较保留所有均值并列最优者。

新的按路径推理入口只读取编码输入、状态和预定随机字，不读取目标答案。每个 context 的 9 条确定性覆盖路径包含立即停止、四种首次生成后停止、四种同模态连续更新；每条路径全部 \(4+d\) 次发射都与独立全树比较，包括后来被覆盖的输出。其实际 I100 外层与 N7 相同，保留内层 no_grad。原 source-only v2 对外层 inference_mode 的禁止已撤回，v2 没有执行。9 条路径覆盖不是全部 584 条路径的原生穷举，也不是生产时延测量。

最终原作业保持 900 CPU 秒、1200 墙秒工作预算和原 2 GiB 内存；预算用于回答具体假设，没有把运行时长当作连续研究时长。原生候选结果和独立 cold 尚待逐项接收。冻结的四源、数值子进程、请求和独立 peer 均已随本提交保存。

证据：[完整数学与方法修订](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/n8/math/N8_DYNAMIC_PORTFOLIO_METHOD.md)、[ROOT 原件精确复核](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/n8/math/ROOT_FULL_ASSESSMENT_RECONCILIATION.json)、[最终四源与执行请求](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/n8/v3/DELIVERY.json)、[独立 peer](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/n8/v3/INDEPENDENT_PEER.json)、[ROOT 执行前检查](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/n8/v3/ROOT_PRELAUNCH.json)。

## 4. 将它发展为真正的训练与推理实现

训练侧可以从完整有限树与可微生成器开始：encoder、Hepta cell/neuron 状态、跨 cell 共享表示、模态生成器、控制器及递归价值共同进入优化。在小规模上先保留显式树和精确折叠，比较自动微分、有限差分和局部方向模型，再引入近似 critic 与大规模采样。

若内层控制精确求解且满足合适正则性，可研究 envelope 型梯度；若控制器只是近似，直接忽略内层策略变化会产生误差，需明确估计对象和偏差。可微生成、离散 token、codec 截断和 STOP 有不同求导问题。当前实际输出验收已经显示：小步长并不必然保留质量，这需要由具体动态和边界分析解释。

推理侧应由当前输出、预算和可用状态驱动控制器；真实 target 不能作为运行时可见输入。监督 target 可用于离线训练和评估，在线则需要经过校准的 critic、约束检测和必要的回退。资源控制必须使用实测费用或时延模型，必要时对设备、输出长度与并发负载分别校准。

历史银行生产已经记录 64 次实际 encoder forward：16 个 packet，各含文字、声音、图片、视频四行，保存为 4×768 表示；当时模型参数未改变，银行 manifest 也明确没有建立自然总体或语义质量结论。这部分已有进度继续保留。N6 复用固定银行，新增 encoder forward 为 0；不能把 N6 的有限输出改进当作新一轮 encoder 联合训练。证据：[历史 encoder 银行 manifest](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/1c61fff70a9bb4362400984fae84118aee0fa431)。

原始四模态路径仍需把实际转换与编码、时间对齐、mask、batch、缓存生命周期及跨模态一致性评估接入同一训练与推理闭环。将固定 4×768 的预编码输入用于实验，不等于这些环节已经联训完成。基础模型目标也要求规模与泛化实验；小型训练银行的可行性结果不能代替它们。

### 4.1 时间尺度和组合扩展

既有归档包含 q、w 和全局语义的设计，以及离散步长一致性分析。若某步内的噪声方差是 O(h)，其连续解释不同于固定方差的逐步重采样；每步误差累积通常带有 T/h 因子，要求的误差尺度必须明确。带固定最小费用的 STOP 和“每步可重复免费决策”也可能对应不同的极限。

q 的混合、w 对实际资源的影响、联合语义状态与协方差结构需分别实现和比较。当前扩展菜单及时间轨迹方案是已审阅的设计，尚无新的原生执行结果。

设计见 [full_theta_q_resource_global_semantic_design_v1](experiments/multimodal_output_portfolio/control/continuation_20261217/full_theta_q_resource_global_semantic_design_v1)。

## 5. HIA 的作用与实际边界

HIA 可以承载状态更新、约束投影、效用折叠、资源计数、张量核及受验证的候选替换协议。其价值在于把模型运算、状态布局和执行前提变为可检查的明确契约，并在稳定算子上探索机器级优化。

现有 HIA 实证范围是局部数值核：固定 Q16 区间上的 F(u)=9u/8+u³/64 及相应 inverse 路径，3 块、284 操作、18 输入案例、1,304 次检查、288 次比较；36 次 VM 与 36 次 native 结果对应。此处的有限样本一致性不等于全张量语言、全树导数、GPU/NPU、原始编码器或整个训练环节已经闭合。

继续使用 HIA 需要分别补全张量与浮点语义、内存/别名、导数与优化器、控制流、设备调用、完整状态恢复及成本比较。应先把稳定的数值协议接通真实产品，再按实际瓶颈替换核；语言本身不会替代 NDU 建模、统计泛化或最优控制证明。

## 6. 已通过验收的生产修复：F57 内存导入

原实现存在清理旧目标早于新内容准备的失败窗口。生产修复将新内容先完整准备在同父目录的临时目录，再备份旧目标、发布新目标，并在可恢复失败时回滚；返回的同步状态与实际成功发布相符。错误路径保存必要的恢复位置，不把部分失败当作已同步。

四个生产文件为 memory_import.rs、memory_import_sync.rs、memory_import_sync_tests.rs 和该 crate 的 Cargo.toml。ROOT 对照固定基线、格式化后像及最终验收后像，确认R16 提交使用最终通过版本。

原五道门全部完成：

| 原验收门 | 结果 |
| --- | --- |
| bazel-lock-update | exit 0 |
| fmt | exit 0 |
| just fix -p codex-external-agent-migration | exit 0 |
| scoped clippy | exit 0 |
| crate 原测试门 | 191/191 通过、0 跳过，含 19 项内存导入相关测试 |

此前取消的 desktop fix 作业及首次 nextest 缺失保留在原执行历史；ROG 验收完成后才接受生产后像。该修复处理正常进程内的准备、发布及回滚失败，不将同父目录 rename 推广为跨进程事务或任意掉电后的恢复证明。

证据：[ACCEPTANCE.json](experiments/multimodal_output_portfolio/control/continuation_20261217/memory_import_publication_transaction_v1/root_final/ACCEPTANCE.json)、[POSTGATE.json](experiments/multimodal_output_portfolio/control/continuation_20261217/memory_import_publication_transaction_v1/root_final/POSTGATE.json)、[原测试输出](experiments/multimodal_output_portfolio/control/continuation_20261217/memory_import_publication_transaction_v1/root_final/GATE5_STDERR.txt)。

### 6.1 HNMF 参考实现：支持事件的有效性

R17 已提交 qualification/hnmf-adversarial-reference 的 Reference 类型适配及边支持过滤修复。扩展、settling 和 contradiction 三条路径均要求支持事件在当前时间可读、未过期且未被 tombstone；即使两个端点已经分别被选中，不可读支持也不能继续产生贡献。任意一个当前有效支持仍会保留合法关联与矛盾，不把整条边一概删除。

真实 native 最终测试为 14/14 通过、0 ignored、0 skipped。对照仅恢复旧过滤器，同一测试在成功编译后因过期支持仍贡献 39000 而失败，证明新增回归能覆盖该缺陷。最终与对照的完整 JUnit、stderr、格式化后像及完整源码身份都已接收；受保护工作区 1,663 个文件的前后原生身份记录一致。

独立 Cargo.lock 与该 crate 自身 workspace 的实际依赖对齐。ROOT 已核对 MODULE.bazel 的 Cargo 输入边界：本补丁的独立 lock 不在 codex-rs/tools 的 crate.from_cargo 输入中，因此未声称或伪造一次 Bazel lock 刷新。修复范围是这个独立参考 crate，不等价于主产品全测试或多模态训练完成。

证据：[HNMF RESULT.json](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/hnmf/RESULT.json)、[最终 JUnit](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/hnmf/final.junit.xml)、[旧过滤器对照 JUnit](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/hnmf/control.junit.xml)、[独立复核](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/hnmf/INDEPENDENT_REVIEW.json)、[ROOT 接受记录](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/hnmf/ROOT_ACCEPTANCE.json)。

## 7. F60、F61 与真实产品桥接

F60 的 UTF-8 文档字节上限候选已通过 fmt、fix、scoped clippy。原 core 测试在隔离临时目录后实际报告 3,799/3,822 名义通过、23 失败、9 排除；其中 24 个远端用例因前置条件提前返回，不能计为实际 body 覆盖。此前 ENOSPC 及超时失败历史保留。23 个失败尚未全部解决，完整 gate 仍开放。

选中的 guardian 网络审批用例在较短临时目录下用真实二进制独立执行：1 passed、0 failed、0 ignored、0 measured。旧外层接受器用宽泛的 test .*ignored 表达式误把“test result…0 ignored”识别成跳过，因而原 H 作业退出 1。原 RESULT failed、原外层退出 1 和原 child 退出 0 全部保留，未重新分类或覆盖。

新接受器已实际运行 10 项 Python 回归，10/10 通过、0 errors、0 failures、0 skips。测试覆盖原始反例、保存的真实成功流、实际 remote/sandbox skip、ignored 状态行、正 ignored 汇总、重复 case/summary、非零退出、错误 case/零执行以及源码身份变化。新作业实际退出 0，完整日志持久化。它执行的是接受器离线回归，product binary executions=0、model executions=0，不是又一次运行 guardian Rust 用例，更不是整个 F60 core gate 已通过。

这项局部修正不解释全部 23 个失败。Docker daemon 在当前用户下仍返回权限拒绝，远端 24 个 body 尚未执行。证据：[Guardian 接受器实际 RESULT](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/4b4b610b7a91c7221bfec19bf1c398d12cc95747)、[完整 10 测试日志](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/c3a86e41a37bfb2941b063e6b608ef7b7631729e)、[实际 H 终态](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/61c4b88a50625f6211ec1127ddfc47cd13691ed7)。

F61 对 thread resume 状态数据库读取错误的传递修改与边界测试已静态审阅；原生 fmt、fix、clippy 和 crate gate 尚未完成。B63/B64 后续 fd 泄漏与 rate-limit 候选仍按静态候选记账，未通过原生 gate 不计为已闭合生产问题。

真实产品桥接已执行，但 ROG 的固定训练银行保持 95/96。对 inference_mode、eval 和 inference flag 的 2×2×2 八格原始矩阵，64 次 initial 和 640 次 policy 已全部实际执行；未运行 head、advance 或媒体 decode，因此这项诊断未重新评估质量。相同环境八格的 fresh h₀、root policy 和固定 h policy 逐字节一致。三个开关没有解释跨主机的数值差异；具体 Torch/kernel/ISA 根因仍待识别，不能把这项排除实验算作 95→96 修复。

证据：[wrapper RESULT.json](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/wrapper/RESULT.json)、[34 份完整原始记录](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/wrapper/COMPLETE_ORIGINALS.json)、[wrapper 独立复核](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/wrapper/INDEPENDENT_REVIEW.json)、[guardian 原始结果](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/guardian/ORIGINAL_RESULT.json)、[guardian 原始 stdout](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r17/guardian/guardian.stdout)。

## 8. 全仓审计覆盖

ROOT 本轮正式接收 B65、B66、B67 各 50 条不重复固定路径，覆盖从 R17 的 3,193 增至 **3,343 / 12,636**，固定剩余 **9,293**。B65 完整语义阅读 656,874 字节、16,886 行；B66 为 984,005 字节、21,809 行；B67 为 816,948 字节、21,259 行。三批均对应固定 9b849ab60cb26677831b3fcac409317093e9585e 源码树。

### 8.1 B65-06 已完成产品修复与原生验收

修复将显式 productCallerBindings / productionWriterBindings 的 marker 路径纳入统一 evidence_paths，使既有 tracked-source、变更与 sourceObjects 检查覆盖这些实际声明的证据。产品代码增加 15 行，新回归覆盖 untracked writer、committed writer 漂移和组合 caller 的额外 marker 漂移。

原 launch_unknown 作业 1a29b5f8f3f-d253-704f 已由运行时执行 retire_unobserved，封住后续原启动；随后只读观察未见原 unit 和任务目录。其历史执行状态仍保留未知。新隔离目录的 V2 作业 1a29b674382-d253-70cb 得到真实旧实现三项预期 AssertionError、修复后 **116/116、0 failures/errors/skips**，并核对原物理仓库内容保持。初次 formatter 因缺 uv 失败，扩展 PATH 的检查仍失败；后续官方 uv 固定 wheel 选择器的错误也保留原记录。最终在任务私有目录安装完整摘要核对的 uv 0.14.0，作业 1a29b74d348-d253-71c7 的 **just fmt 退出 0**。格式化后两个产品文件与实际测试字节完全相同，格式化后没有重跑测试。

这关闭了 B65-06 这一功能问题。其余 B65 问题及整个产品的其他 crate/远端 gate 按各自证据继续处理。

### 8.2 B66 与 B67 的开放问题

B66 确认文档恢复流程的版本漂移，以及 279 条 sourceObjects 的 34 条固定树不匹配，涉及 12 份映射。另外，4 份映射的 40 个操作级旧 sourceBlob 位于默认 path_only 模式，属于导航与身份说明漂移；独立 exact sourceObjects 资格门仍应拒绝不匹配列表。文档重绑与原资格验收待按最终源码执行。

B67 的 50 个工程控制文件确认真实 SQLite、候选沙箱、worker 生命周期、队列与固定 counter 服务实现，同时记录七项源码问题：Git 环境选择器继承；SQL 比较误改大小写敏感字面量；多技能排序不一致；wrapper 在上限前耗尽 iterable；controller 总 wall deadline 缺口；preexec 失败被误计为 killed mutant；队列内容未绑定已存 plan。本轮已将 B67-01 的环境隔离部分、B67-02、B67-03 和 B67-07 变为真实原生验收的产品修复；B67-01 的先捕获再限长部分、B67-04、B67-05 和 B67-06 的剩余范围继续推进。这些实现是实验与产品执行支撑，不代替 encoder、NDU 优化器或完整 HIA 训练链。

| B67 范围 | 当前实际状态 |
| --- | --- |
| Git 环境选择器与 SQL 比较 | V2 原作业 1a29ba21656-d253-75dc：旧 3 个指定反例失败，修复后 67/67 通过，0 skip/error |
| 多技能顺序与持久化 plan/queue 绑定 | 原作业 1a29bbe8208-d253-777a：旧 3 个指定反例失败，修复后 43/43 通过，0 skip/error |
| 第一次 01/02 gate | 错误测试假设使 66/67，完整失败原件保留；修正测试依据实际 Git 行为，没有删除失败或放松产品条件 |
| required just fmt | 两个成功作业均退出 0，产品前后字节一致；输出明确没有选中文件，tools 下 Python 不在选择范围，不能宣称 Ruff 已跑过 |
| 输出捕获上限、wrapper iterable、总 wall deadline、mutant 启动归因 | 按各自精确范围继续修复/原生验证；未把整个控制栈宣称完成 |

证据：[01/02 最终 ROOT 验收](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/audit/B67_01_02/v2/ROOT_ACCEPTANCE.json)、[03/07 最终 ROOT 验收](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/audit/B67_03_07/ROOT_ACCEPTANCE.json)、[保留的第一次失败](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/audit/B67_01_02/v1_failed/ROOT_FAILURE.json)。

ROOT 完整接收 B67 的 64 个候选/原件对象，重新运行 887 项静态完整性与阅读范围检查，并重算 7 个完整 Git tree / 142 个条目；正式接收只增加 50 个实际新路径。完整语义阅读归属清楚的批次审阅者，ROOT 的源身份/区间/树/不重叠交叉核对不冒称再次逐行重审。

### 8.3 完整 main 快照迁移与后续增量

固定快照 20b364bbb7d36da37a7d2015134468322d637412 的树为 4a37ace6cb14131bc5e6a59a18c4cd26e6a0c448，比原基线前进 154 个提交。完整 Merkle 比对使用 804 个浅树对象，核对 8,038 个树条目，展开 266 个变化树对，保留 212 个相同子树切口。ROOT 实际重算 99,704 项身份/完整性检查，独立恢复全部 1,809 个变化路径，而非依赖被截为 300 条的 compare API。

原 3,343 个正式路径中，3,326 个同路径 blob/mode 不变，17 个变化版本已经完整重审。产品组共 18 份后像、440,004 字节、12,002 行，另有 19 个研究源码路径共 177,491 字节、3,842 行及必要依赖阅读。正式快照索引达到 3,363 个路径；这是身份迁移和有限新增语义阅读，不是整仓原生验证。

研究组发现 LM19-01：root-aware evaluate 用 zip(values, reference) 聚合时，非空但过短的 reference 会被静默截断。应要求两组长度均等于 world 的状态数；修复和旧失败/新通过行为回归正在推进。该缺陷不能推出当前保存的数据本身错误，也不能把源审当成已跑过新训练。

后续观察到 main 133f1845c643736c132d989ab20350f460e41b5a，树 25818b5f4d50837b92eef550e60d94f62f7a4516，又前进 60 个提交。其 compare API 返回 300 条，仍是截断观测；正式覆盖继续明确绑定 20b，后续完整差异单独处理。

证据：[完整树差异](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/audit/main_20b/full_tree/COMPLETE_DIFF.json)、[ROOT 独立迁移复核](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/audit/main_20b/ROOT_MIGRATION_VERIFICATION.json)、[18 份产品版本阅读](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/audit/main_20b/PRODUCT18_SEMANTIC_REVIEW.json)、[19 份研究路径阅读](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/audit/main_20b/RESEARCH19_SEMANTIC_REVIEW.json)、[3,363 路径正式索引](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/audit/main_20b/FORMAL_INDEX_3363.json)、[随后 main 观测](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r19/audit/main_133f_observation/COMMIT_API.json)。

## 9. 原目标的实际状态

| 目标 | 已完成的实质结果 | 仍需完成的实质结果 |
| --- | --- | --- |
| 原门下共同可行参数 | θF 原 96/96、严格旧效用、原半径及 cold 重算 | 新数据、新轮次的持续验证 |
| 同起点目标比较 | N5 九候选实际比较和独立 cold 完成；六个非零候选不可采用、三个零方向可行 | NDU 超过强均值基线的同预算证据、未见数据 |
| 可行非零训练更新 | N6 单 bias 与 N7 联合 207 bias 均 warm+cold 96/96；N7 实际 NDU 增益约 6.66×10⁻⁷，16 倍门通过；N6 全部原件收齐 | 更广参数空间、反复训练稳定性和未见数据质量；N7 全部 warm/cold 原始内容已保存 |
| 动态输出组合 | 四输出、refine/STOP、递归效用、完整有限反事实菜单；N8 动态策略与 target-free 路径原生执行中 | 联合资源 w、真实费用/转移/协方差、在线 target-free 控制 |
| 全模态基础模型 | 历史 64 次 encoder forward；固定预编码银行上的小型生成模型 | 原始四模态 encoder 与生成器联合训练、规模与泛化 |
| 产品推理 | 实际桥接、八格开关诊断完成 | 95/96 缺口、跨主机数值根因、在线 critic、时延与恢复 |
| HIA | scalar VM/native 有限范围一致 | 张量、设备、导数与全流程效果 |
| F57 / HNMF | F57 原五门与 191/191；HNMF 最终 14/14 和旧实现反例 | 各自范围之外的产品集成仍单独验收 |
| F60 / F61 | F60 三门与完整失败记录；guardian 单用例实际通过；接受器 10 Python 回归通过；F61 静态候选 | F60 完整 gate、远端 body、F61 原生 gate |
| B65-06 / 文档资格 | marker 证据修复、旧三反例、116 项测试和 required fmt 均已验收；B66 漂移已定位 | 按最终源码重绑 B66 并运行原资格门；B67 环境隔离、02/03/07 已原生验收，其余具体范围继续修复 |
| 全仓审计 | 20b 快照 3,363 路径正式覆盖，1,809 个变化路径已完整定位 | 20b 推算剩余 11,065 路径；后续 133f 的 60 个提交增量与 LM19-01 |

最新实际 Colab evaluate 显示 tomas 账号 CPU ready=true、active_runtime_count=0；qiqian 已有活动 runtime 需显式绑定、sunfo busy。该结果只证明当时就绪，不保证之后分配成功。ROG 的 hepta-compute 已具备 plan/execute/inspect/collect 路径；新私有输入任务须遵循其 CPU/60s 显式 contract，不能套用不兼容的 public-ML profile。N8 为同机 F32 一致性验证保持原 desktop 载体，后续实质数值优化优先接入 Colab。资源名称、排队时间和短作业耗时不代替持续研究时长。本轮未创建小时续研任务；未以短作业成本、累计计算或后台等待宣称已连续研究 20 小时。所有开放项按实际证据保留，未宣称全部 blocker 关闭。
