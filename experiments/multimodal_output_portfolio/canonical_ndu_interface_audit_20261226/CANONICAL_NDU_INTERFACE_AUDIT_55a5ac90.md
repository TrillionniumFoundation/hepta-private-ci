# 当前规范与 finite natural400 NDU 研究接口的独立对照

## 结论与审阅范围

本研究线已有真实的有界递归效用、完整物理状态反向链、四模态硬输出和冻结候选验收。它与主仓规范的方向一致，但这些能力不能合并宣称为一般随机 FBSDE、四级主体原生接入或样本外学习闭环。最小下一步是给已存在的 episode 研究接口补一个明确的数值/条件矩/成本绑定，再完成已冻结新 cohort 的实际观测编码和三臂输出；不应重写已有物理反向器，也不应再运行已由源码证明无用的 16-tick 修复路线。

本次规范固定为 main 提交 55a5ac90006959b4e75610a5cd8814305b2b4076。完整读取 NDU_FBSDE_SPEC，以及 DEVELOPMENT 中第 7、8 节及其引用的本文件定义。对照实现是缓存的、已发表的 natural400/fresh V2 原文，提交 2d8e6e5cf45015a10f863017a2c2326cb463ebae，源码清单 2d7a0c1eba544116a1ce00bad1c5effdbc302061ceb8d4467a70b04b29146018。本审计没有运行模型、求解器、条件矩拟合、编码器或新数据；没有修改源码或 Git ref。它不是对上述 main 提交所有新增研究文件的全仓审查，也不根据这 15 个实现文件推断主仓其他模块不存在。[S1–S3]

源码结论与实验状态分开：本报告只静态确认下面的函数、信息边界和梯度接口。既有实验的实际通过、失败及指标以各自原控制和结果为准。资产下载/安装的成功也不自动证明新 encoder 输出、数据资格或训练收益。

## 1. 接口对照与具体缺口

| 规范合同 | 已有可复用实现 | 本范围内的精确差距 | 最小接线 |
|---|---|---|---|
| 规定目标 J 与独立外部结果 Y；生成端只读获准观测 | natural400 输入/头不接目标；fresh_generate 先关闭 16×3 完整生成，fresh_score 再开放私有目标 | 这些实验输入门不是 objective.compiler 的正式目标对象和授权端口 | 将固定目标/评分/硬约束的身份绑定到已有 episode 运行快照；不把目标加入 encoder 或 actor 参数 |
| 前向偏好 P 与后向效用 U；X/H/P/B/θ 有区分 | qvi_batch 的 400 维物理状态、固定状态系数函数、剩余预算及 owner θ | 400 维物理状态不是规范 ≤64 维偏好 P；没有据此证明 PreferenceFilter/Drift/Diffusion 已训练 | 声明本 profile 的物理状态和固定偏好系数语义；若新建 P 动态，另冻模型/数据/稳定域 |
| 条件矩 ZΣ=B，中心化与驱动约定显式 | weighted_driver 的单个固定 refine action、两点创新下，z=√pq(V+−V−) | 这是单位方差二点律的解析特例，不是一般协方差拟合，也不是完整 ConditionalZHead | 绑定一步 Σ=1、h=1、p/q、分支约定；保留浮点近似范围；一般多维驱动再新增真实条件矩训练 |
| 数值求解器有明确 profile、域和证书 | 固定有界隐式 cubic、显式费用、局部单调/VJP；QVI 前向和完整 carry 反向 | 规范所写 backward Euler、确定性折扣参考和当前隐式 C0 不同；不能把一个的验证转给另一个 | 保留独立 solver profile，并绑定 continuation box、导数/单调门、单位和精度 |
| U/Z 不等于参数梯度 | natural400_adjoint 给输入融合、head、actor、innovation 概率、全部状态与初态一次的 VJP | hard argmax/round/序列化质量本身没有该导数；传入 cotangent 的目标含义仍由调用者负责 | 明示提案估计器/代理或有限搜索；最终真实硬 payload、完整 CE/NDU 门继续验收 |
| 四级 subject：system/domain/agent/episode | 当前单个有界任务图可以作为 episode 候选 | tree 的时间父子不等于 subject 层级；没有在这些文件中看到四级注册/父修订冻结/边界消息端口 | 先接已有 episode 主体和 owner 协议；另外三层只通过原生 NduBoundaryCondition 接口扩展 |
| System 1 本地直觉，System 2 递归评价/控制 | 冻结 foundation embedding + 可训练融合/物理/头是快路径候选；离线全树、递归效用和梯度/候选评价是慢路径工具 | “有神经权重”不证明 Laya/N1 激活或现网消费者；全树评估不是单路径在线成本 | 复用现有 qualified 在线 prefix；本地行为接口接合法动作、OOD/abstain 与权限边界，不加新调度服务 |
| 连续/离散资源分配及联合效用 | 四头硬输出与联合质量已存在；actor E/A/B 为时间动作 | E/A/B 不分别代表文字/图像/音频/视频预算。A/B 改同一个物理状态，原全树每节点执行四头 | 真模态动作应指明哪个实际 block、启动/写工作、结束条件、联合质量和跨模态一致性 |
| 训练时间与推理深度分开；选定 θ 运行内不变 | Owner/输入/head/kernel/tape 身份与候选重建可复用；研究作业可保存完整训练/评价工作 | 实验 SHA 和本地文件不是原生 SelectedArtifact、撤销、迁移和原子发布接口的替代物 | 以已有候选副本和下一快照提交合同接入，运行内只允许声明的状态变化 |
| 独立结果、保留集、同预算基线与资源目标 | 硬目标、固定历史基线、同 owner static、付费工作有明确研究合同 | 已暴露 train8/eval8 不重新成为 held-out；离线 21 树性能不能推出 2ms/5ms/256KiB 目标 | 新 cohort 冻结后再取；实测输出/成本与 tariff 分列，部署指标需真实消费者测量 |

这张表描述的是“有实现证据的研究部件如何接规范”，不是把规范中的所有接口另造一遍。DEVELOPMENT 明确要求沿现有 TaskFlow、原生 owner 和持久化边界推进，也明确不要求每个 cell 都是单独数据库、进程或一次完整 FBSDE 求解。[S1–S3]

## 2. 当前条件矩到底实现了什么

在固定可见历史和固定 refine action 下，设下一步仅有两条创新分支，概率 q=1−p、p，且 0<p<1。采用单位方差噪声

ΔM−=−√(p/q)，ΔM+=√(q/p)。

于是 E[ΔM|F]=0，E[(ΔM)²|F]=1。对两条 continuation 值 V−、V+，

B=E[(V−E[V])ΔM|F]=√(pq)(V+−V−)。

因此此特例的 Σ=1，规范方程 ZΣ=B 给出 Z=B=z。这个恒等式解释了 weighted_driver 的 z；无需把它称作神经网络参数梯度。在这个明确的二点条件空间中，中心化的一维随机量由该非退化噪声张成；不能据此推到多维未知环境噪声或任意 filtration 的 martingale representation。[S1、S3: ndu_weighted_driver.py]

如果使用有时间单位的噪声或改变缩放，应重新给出 Σ。只有 Σ=dt I 才可写 B/dt；一般协方差率 Q=Σ/dt 对应 ZQ=B/dt。whitened Z 与原坐标 Z 必须按所声明变换转换。当前 h=1 的逻辑递归步不是微秒时长，也不是把 16 次物理 tick 自动当成标准 Brownian 增量。p=0/1 时方差退化，旧有限 profile 的终止/退化分支可以继续保持原合同，但不能冒称满足规范的 full-rank pilot。[S1]

实现中的概率、平方根、bisection 和系数运算仍是声明的 F64 运算；上式是对应精确两点概率律的数学身份，不是对未归一化浮点质量直接套实数恒等式。自然 kernel 给出内部计算创新，其固定权重并不使对状态的概率导数为零。旧反向器已经把该概率对可见特征的 pullback 加回状态链，不应因“kernel frozen”删掉这条链。[S3: natural400_kernel.py、natural400_adjoint.py]

这也定位了 conditional moment training 的真正下一步：当前两点律的 B/Σ 是解析已知量；若要学习一般 ConditionalZHead，必须另有同一 pre-boundary 条件下的中心化噪声/continuation 样本、支持域、协方差和训练/验证分组。不能把某个 head 的普通反向传播或一个任意 embedding 命名为 Z，就认为条件矩训练已完成。

## 3. 当前递归 NDU 与规范求解器不应混同

当前固定 C0 一步方程为

(1+ρ)u+κu³ = qV−+pV+−A tanh²(z)，

其中 z=√pq(V+−V−)。ρ、κ、A 由固定 8 维可见状态特征函数产生，范围分别为 [0.05,0.125]、[0.02,0.0625]、[0.10,0.25]。原继续值域、有限性、正尾可表示性和单调裕量属于这个 profile 的准入；当前边费用在隐式求解输出之外扣一次，future fee 已在子值内。Stop 不应为了接口统一而多穿一次 cubic。[S3: ndu_weighted_driver.py、natural400_core.py]

规范的 backward Euler 候选、确定性折扣参考以及一般 fφ 的 FBSDE 并没有由这个方程自动实现。正确接法是登记独立的 implicit-h1 profile，绑定它的终端评分、固定参数函数、驱动/条件律、费用时序、边界、误差和失败行为；不能沿用另一个求解器的证书或声称一般 FBSDE 收敛。[S1]

现有 finite recursion 也不是“效用必须不断提高”的保证。若 continuation 没有产生足够的硬质量增益，当前费用和非线性惩罚可以使继续更差。仅重分配固定低收益叶的动作概率，不会创造新的生成质量。低成本有效计算应改变实际 terminal payload/payoff，并与同信息、同新算子的直接静态实现比较，而不是把 16 ticks 本身当作收益来源。

## 4. driver_raw、固定偏好函数和完整梯度的边界

natural400_core.SHAPES 明确包含 body(76)、adapter(8,6)、driver_raw(2,5)、actor_w(15,3)、actor_b(3)。driver_raw 进入

offset[a,s] = 0.25 tanh(driver_raw[a−1]+s·DELTA)，

然后改变 q.rollout 的物理输入。它不是 weighted_driver 的 WEIGHT/BIAS/BASE/SCALE，也不是把 ρ、κ、A 直接作为可调的“评分惩罚”参数。把这个名字解释为可自改效用标尺，会误报本线的训练合同。[S3: core、weighted_driver]

另一方面，θ 改物理轨迹后，固定 ψ(state) 的系数值可能改变。这是规定的状态依赖评价函数，不等于固定每个节点的数值系数。必须保持 state→ψ→implicit utility 的完整导数与固定语义。若未来允许训练 ψ 本身，跨 owner NDU 将需要新的校准/固定评价合同；单有外部 CE 底线不能让任意两个不同 NDU 函数的数值可比。[S1、S3]

natural400_adjoint 已要求每个保留节点的四类完整 cotangent map，累加所有 child→parent carry，逐物理 segment 回传，再对初态只执行一次 initial_pullback。它返回 input fusion、body/adapter/driver、actor、四头的梯度，以及 embedding/missing 的输入敏感度；文件明确 foundation_encoder_updated=false、hard_codec_derivative_claimed=false。故本线不能被缩写成“只有 head 更新才能反向”；但同样不能把返回 embedding cotangent 宣称为已训练 foundation encoder。[S3]

应保留两个独立问题：

1. 计算图的 VJP 是否完整且与给定 cotangent 一致。
2. 这些 cotangent 是否是所声称外部硬目标或无偏估计器的导数。

第一项已有具体实现。第二项对 round、argmax、硬 codec 及观察到的外部结果要另有估计器/代理/有限提案定义，并由实际 hard payload 与固定接受门验收。普通可微前向/反向不能替代这个学习合同。[S1–S3]

## 5. System 1/System 2、四级主体及四模态 portfolio

### 5.1 两系统是职责，不能靠模块名自动认定

DEVELOPMENT 把 System 1 定义为低延迟、局部、可学习的感知/直觉基底，把 System 2 定义为有界递归评价、分配、验证和控制。两者不是“两个大语言模型”；也不要求每个内部 cell 都执行完整 FBSDE。[S1、S2]

本线可复用的 System 1 候选接口是四路 768 维可见 embedding，四个 learned stems 和融合到 5 个 QVI 输入，再经 full400 readout 和四个输出头。冻结基础编码器不排斥训练融合层、控制器或输出头。System 2 可使用已保留树的递归效用、完整信用链、有限候选和外部约束门。在线 prefix 与离线 21 节点全枚举必须分开收费；前者不应先建全树挑缓存。

这些源码没有自动提供 N1 完整运行身份、生产 OOD/abstain、授权执行端口、2ms/5ms 延迟或 Laya consumer 激活证据。最小集成应沿现有端口补真实绑定，不另造协调框架。

### 5.2 四 subject 与树深度是两个轴

规范限定 system/domain/agent/episode 四类 subject；cell 不是第五类。当前每棵二层 refinement 树的 parent/child 只是一个 episode 的时间历史，不能据此声称实现了 domain→agent→episode 层级偏好回传。16 个样本或 8 个 context 也不是 16/8 个已经注册的主体。[S1、S2]

第一片接 episode 即可，记录固定 objective、父修订/预算来源、自己能调整的参数、边界消息和停止规则。以后跨层使用既有 NduBoundaryCondition 的有界 continuation/uncertainty/residual/expiry；父候选和子候选不得同代互相选择。无需把当前树每个节点注册成主体。

### 5.3 现有 E/A/B 不是四模态预算向量

原 actor 的输入是 boundary8 + encoded5 + clock2，输出 Emit/A/B。A/B 对同一状态施加不同驱动，创新仍是该物理图的两支；离线每节点四头都执行。因此现有代码可以产生四模态联合结果，也有联合硬质量，但不直接实现“把一份额外算力分给文字还是视频”的 portfolio。[S3: core、heads、terminal]

真正的模态分配接口需要动作的实际 block、允许写集合、运行前状态、终止条件、完整收费和联合效用。现有 visible video repair 的 block ABI 是可复用起点；它的资源价格仍是声明 tariff，不是未经测量的 CPU 秒。图像/视频两个竞争块、更多动作或不同 budget 必须各自冻结合同，不能把当前 E/A/B 的资格迁移过去。

## 6. Training/inference 合同与当前最小前进路线

规范要求 run 内 selected θ 不变，更新作用在候选副本，获准下一快照才替换；J、硬约束和 observer 不是可优化坐标。训练、推理、评价、迁移均进入预算一次。现有 owner/tape/hash 使这个研究侧边界可实现，但生产的 selected pointer、原子发布、撤销、回退、删除传播仍应接原生基础设施，不由实验 JSON 重新定义。[S1、S2]

建议把下一片限制在下列四个具体产物/执行边界，复用现有代码：

1. **数值接口绑定。** 使用既有 run/owner 身份记录：episode subject、固定 J/硬质量函数、父/候选修订、implicit-h1 solver、F64 profile、一步二点创新、Σ=1 的坐标约定、continuation 域、当前/子费用时序、停止语义、参数允许集、提案梯度估计器。若主仓 consumer 要求 Q32/Q24，必须另给检查过的转换/误差合同；F64 数组不能静默充作这些类型。
2. **完成现成的新 cohort 编码/输出。** fresh V2 已把 16 个新 participant 的观察/私有目标分开，encoder 只接 observed，使用固定 15 个模型资产、39 包锁和 10 个 transformer 源身份。当前资产恢复是前置工程；只有环境和模型实际完整通过后，才可形成明确 desktop encoder 执行 profile。不得删除 V2 的旧锁门冒称同一环境，也不因通用模型文件存在就重用旧 64 行 embedding。
3. **执行已有三臂合同。** 固定不修、固定修、付费可见 router 在同一新 cohort 和同一个 owner 上运行。源码要求先保全全部 48 个完整 bundle/192 个硬 payload，再读 private targets。它实际执行 0 个 QVI tick、actor、innovation、C0；Hepta 同决策昂贵路线仅做已保存 payoff 的解析费用比较，明确没有执行。这个设计可检验 conditional repair 的真实价值，不把其收益冒充 NDU/16tick 的贡献。
4. **之后才提出有用 continuation。** 必须先冻一个实际受物理状态/计算历史影响的输出算子，以及同信息、同算子、同训练参数预算的直接静态强对照。只有它在完整费用下有局部/全局递归优势并通过独立外部 CE 门，才能讨论动态计算带来的新增价值。需要一般条件矩模型时，再在同一观测/结果界面加入真正的 Σ/B 数据与独立验证，而不是仅改命名。

fresh_score 的 16 行等权结果是该预定样本的经验 CE/NDU；源码明确 strict_interval_certificate=false、population_guarantee=false、automatic_deployment_or_training=false。因此“新样本第一次评价”也不直接满足规范要求的总体置信门或长时持续学习。若实际编码器宿主改变，应记录真实 CPU/Python/依赖及精度；三臂必须共享同一实际环境，兼容性与旧机器完整复原是不同陈述。[S1、S3: fresh_model_admission、fresh_encode、fresh_generate、fresh_score]

过去已暴露的 train8..15/eval0..7 可做开发和失败诊断，不能在新协议中改名为未见确认集。新样本按预定 registry/组排除/许可、窗口选择与 target-release 合同获得；不能看到 target 后替换 episode、位置、算法或菜单。当前没有为此审计读取任何新目标或启动编码。

## 7. 下次结果解释必须保留的七条边界

- 条件矩解析特例成立，不等于一般 ConditionalZHead 已训练。
- complete VJP 可用，不等于 hard codec 可微或基础 encoder 已更新。
- fixed state-dependent ψ 可以随状态取不同系数，不等于自由改变评价标尺。
- 时间动作概率不是四模态资源 portfolio。
- 时间递归不是四级 subject 递归。
- 同一策略的实际部署路径成本、离线完整树评价工作和声明 tariff 三者分别报告。
- 当前已暴露任务、一次 fresh cohort 评价、正式跨 episode/out-of-time 学习证据逐层区分；任何一层成功不能追认其他层。

本审计未提出修改已冻结科学源，也未要求重跑已完成资格。上述接口绑定和下一执行顺序可直接沿现有 frozen 源、正常作业及原生生命周期设施推进。

## 证据索引

[S1] [NDU_FBSDE_SPEC.md，固定 main 55a5ac90](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/55a5ac90006959b4e75610a5cd8814305b2b4076/docs/learning/NDU_FBSDE_SPEC.md)，Git blob d7ecc62df03eb1cf9456787b5cc7d916c414b258。状态是文档闭合；第 2–6 节定义数值、条件矩、训练与协议，第 7–13 节定义运行/验收与实现闭合规则。

[S2] [DEVELOPMENT.md，第 7/8 节，固定 main 55a5ac90](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/55a5ac90006959b4e75610a5cd8814305b2b4076/docs/DEVELOPMENT.md)，Git blob 52697aa3ff59984986b95711d79cc139cc57147f。根目录 DEVELOPMENT.md 的首次 404 原响应保留；实际规范路径为 docs/DEVELOPMENT.md。

[S3] [natural400/fresh V2 固定源码目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2d8e6e5cf45015a10f863017a2c2326cb463ebae/experiments/multimodal_output_portfolio/natural400_visible_video_residual_20261226/acquisition_execution_v2)。本报告伴随 SOURCE_IDENTITY.json 给出 15 个实际对照成员的完整字节数与 SHA256；其中 inherited natural400/core/adjoint/weighted-driver 原字在新 acquisition 目录中保留。本报告不把 inherited 源的存在当作本次 fresh V2 已执行。
