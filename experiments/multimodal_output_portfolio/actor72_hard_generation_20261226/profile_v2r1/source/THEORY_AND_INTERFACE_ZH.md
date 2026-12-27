# Actor72 v2：真实硬终端缓存与外部 CE 路由入口

## 交付范围与原件恢复

这是独立的源码候选，不是实际硬生成或训练成功。旧 actor72 v1 的三份自写源码与聚合包在工作区切换后没有可核实的完整原字副本；本目录的 `actor72_support.py`、`actor72_hard_cache.py`、`actor72_external_ce.py` 因此明确使用 v2 身份，不能引用旧 SHA 充作恢复。历史丢失身份另列 `LOSS_AND_RECOVERY.json`。旧 v1 没有执行科学任务。

六个 actor24 模块来自已发布 445 commit `03253e0cebc3ce2bc28dc5c6e1d28ad0b205c8b3`，其原字恢复来源为 `root_adaptive_actor_published_v1/source`。其余继承代码来自同 commit 已完整恢复的 learned22 闭包。逐文件长度和 SHA 在 `DEPENDENCIES_RECOVERED_445.json`；所有 vendor 文件保持原字。本包不修改 root 六模块、learned22 研究、旧 Bank 入口、生产权限或 Git ref。

本次最小核心实现包含三项实质接口：

1. `a72g_study.run_generation(output, source_manifest_sha256, meter)`：一个新 actor24 N2 动态 21 节点树、一个同 owner 静态根，共 44 个四模态实际输出包。输出全部生成、封口、完整读回后，才释放原 train 索引 8、9 的两个目标 quartet；调用原 `terminal.score_tree` 得到真正的 hard G/M。
2. `actor72_hard_cache.prepare_hard_cache(tree, emitted, hard_score, *, admission_bytes, expected_admission_sha256, retain)`：只接受上一步完成正常运行、整个归档和源身份均由外部核验后的实际新 Tree/输出/硬评分。普通 provenance 不是防伪能力系统。生产者还未退出时不能自行声称这种 normal 成功。
3. `actor72_external_ce.evaluate_actor72(cache, owner, *, retain)`：只重新求 5 个非终止节点的 actor 输出和完整路径外部 CE，返回 72 个 actor 参数的解析 bar；不重新生成、读取目标、求 C0 或执行物理反向。不进行优化步骤、选择或采纳。

两阶段完成状态不能合并：G 科学函数返回后仍须 finalizer、outer、normal 与全部原件成功；C 才可消费真实完成 admission。本快照提供 G/C 核心及精确旧依赖，完整命令行 outer/最终归档 consumer 正在独立接线，尚不能据此启动科学任务。

## 固定输入与真正的新硬质量

只从已经成功的 C0 compact 原件读取原 17 参数块、32 个 kernel 词、两行 embedding/missing 及原 observed Memory。原 NPZ 全文件作不透明完整性读取，但 42 个原叶 G/M 数组不解码、不使用。原 17 参数 owner 必须为 `d891bc232a5294c4893e0bc287456efb90b9fe3f1de5fb9c35e45ffdff82f9d3`，两行是原 train 的 8、9，不新增样本或 eval。

Walsh 三块只取原成功 NPZ 的 `fwd_002_input_gain/bias/mix`，不重跑初始化，不换成零混合的 fwd_001，也不挑方向差分中的参数。另加先验固定、无目标依赖的 readout potentials `((arange(3136)%9)-4)/8`、mix=1/2 和 actor_mass=0。得到 829287 参数、23 块的新 owner。这些新 readout 改变了实际 head 输入，所以不能复用旧 owner 的硬 M；这正是新实际硬生成的必要性。

原 Bank 的 `reward_targets` 仍要求 exact old `natural400_core.Tree` 与完整八行 Observations。新 gate 不调用、替换或放宽这个入口，也不把新对象重封成旧 Tree。它沿原 Bank manifest、文件 descriptor、`_take`、decoder、corruption check、postcheck 使用同一原目标来源；但用独立新 profile 明确准入新的 N2 actor24 图。这个新受权来源门必须随完整源码审查与 publication 才能执行。

目标前顺序是：核原 observed bytes/F32 embedding → 两棵实际 forward → 44 次 compose/176 次 serialize 及生成 decode → 四个完整 tree/emission 返回 capture → 原 recorder fsync/全读回 checkpoint → 完整 emitted bytes/decoded/visible 对照 → 封口证书 → 八份原 target 文件 → 原 score_tree。任何目标前失败都不能进入目标读取；目标读取尝试一经开始，本实例不能重试。所有请求、实际返回、异常和已完成前缀保留。

目标 gate、Bank、Path 不作为 generic Meter 对象参数。入场调用显式保存完整 fixture、原 bank 绝对路径、manifest、每次文件原字和实际返回的 serializable binding；gate 实例本身仅是私有阶段状态。目标释放调用则保存完整两树、输出、封口 binding 与返回 targets。没有省略决定数据身份的输入来规避记录器类型限制。

## 费用：独立规范性合同

此首候选采用 `UNIT_PRICE=1/2000`，原 terminal 的 static15 与 dynamic16/34/52、setup=1/1024、visible sample copy=1/2^24 均原样执行；另为新的初值/readout/routing 共同预付 3 单位。新声明的路径单位是 static18、dynamic19/37/55，抽象预算55。core 的 clock 特征仍是旧52参考，未声称该参考就是本 profile 的预算状态。

3 单位是待审的规范性研究惩罚，不是硬件实测，也不是每次新增矩阵的实测时间。研究时离线生成全部路径的实际工作量另完整报告，不把离线总工作误当一次部署路径费用。R=0 具有原源的跳过 residual matmul 分支，其本次实际新增 residual matmul 为零；未来 R 非零的 actor 计算会变，不能称它在真实硬件上免费。

原 `score_tree` 的 M 已含原整条路径费用，故缓存 CE 不再次扣 setup、emit、refine 或原 init。只在每行物理路径 CE 后扣一次新 upfront fee，再做共同 context CE。实现使用实际保存的 F64 fee 字，名义精确 3/2000 与该词的转换区别保留；普通浮点 exp/log 不充作严格实数区间证书。

旧 `core.work()` 和 `evaluate_actual()` 拒绝保持；这个新研究合同没有自动授予它们实际 NDU/硬件 tariff 的语义。历史 N8 baseline 不自动成为本 N2 新费用合同的 B。当前没有采纳门或性能结论。

## 72 参数缓存不变量

允许变化仅为 actor_w(15,3)、actor_b(3)、actor_mass(8,3)，合计72，原盒 ±16。其余20块829215个词、initial mode、kernel32、输入 embedding/missing/原 observed bytes、完整 readout/head/driver/ψ 源、目标 law、路径费用全部固定并绑定。

本 core 的条件节点 state 只依赖固定父 state、body、输入及 driver offset；kernel 输入是 boundary8+encoded5+clock2，head/readout 也不依赖 actor 的 W/b/R。完整离线树不按 actor 的选择删分支。因此在这个严格子类，所有条件状态、可见 f/u、event law、实际硬 payload 和条件 M 均可缓存。变更 readout、head、initial、body、input、driver、kernel、ψ、目标或费用后，缓存必须拒绝。这不声称新 readout 的 hard G/M 可从旧连续叶扩展得到。

新缓存含完整实际 source Tree、21 路径×2 行的原 terminal scoring return、四模态硬 bytes/identity、每行恒定 target identity、每个节点 state/readout/head identity、kernel identity、原 actor 参数及完整 post-normal admission。其字身份是普通内容溯源，不能代替独立 normal/source/archive/capture 核验。

缓存不重新调用 decoder 或 quality。它用实际保留的四个 Fraction quality 检查 joint=sum(q)/8+min(q)/2、原 path tariff、net、singleton probabilities=(1,) 及实际 M 的返回关系。真正 target/codec 正确性仍来自经过认证的新 G 执行，不靠仅检查标量来制造证据。

## 外部 CE 的完整物理路径导数

令路径 h 包含祖先动作及内部创新分支，M_ih 为固定的真正 conditional hard external moment，d_i 为额外 root fee，context 先验固定 μ_i=1/2。理想规范化数学式为

`S = Σ_i μ_i Σ_h reach_ih π_ih(Emit) M_ih exp(4 d_i)`，`J_ext = -log(S)/4`。

路径的原费用已在 M_ih 中，随深度变化；不能用一个共同 d_i 替代它们。d_i 只表示独立的新根费用。实现复用 published `_ce/_context` 的两层 stable logsumexp；每个节点的 event log 重新按原 `np.log(p)` 或 `np.log(1-p)` 求出并完整保留，仅20次向量 log，要求同源 actor 时逐字复原保存的每条 reach。原 F64 路径质量和只有原3e-14数值门，不把它宣称精确归一化实数律；相应保存 log 字图的数值根和解析表达式范围单列。

全局后验 `ω_ih = context_tilt_i * path_tilt_ih` 必须跨全部 context×21 terminal 共同归一。节点动作 a 的 logπ bar 为

`β_i,s,a = -(1/4) Σ_{h descendant of (s,a)} ω_ih`。

Emit 只对应本节点终端；两个 refine 动作分别包含其两个 sign 子树的所有后代终端。非终点原 policy `π=1/16+(13/16)s`，s 为softmax，故

`r = (13/16) s ⊙ [β/π - Σ_a s_a β_a/π_a]`。

然后 `barW=Σ fᵀr`、`barb=Σ_rows r`、`barR=Σ uᵀr`。R=0 保留旧正向算术，却不令 barR 自动为零。depth2 强制 Emit 不消费 actor logits，bar 为零。全局 root fee bar 是负的对应 context 后验。

源码只重新调用5个有效 actor batch、1次完整M log、1次path CE、1次context CE、1次path mass exp、5次floor pullback和1次三块汇总，合15个命名返回。准备阶段20个 event log，共35个命名新数值返回；这些不是新的 full-tree VJP、FD、native 或模型前向。最终回调还保存两个总返回；计数以外层真实 ledger 为准，编号上界不得冒称函数数。

这个导数仅是固定硬 moment 的路由目标导数，不是 hard codec 关于 head 的梯度，也不是 recursive NDU 的 C0 credit。若后续另做 NDU actor 优化，新的 action values 依赖新的下游路由，必须重新做 C0 primal 和对应 factor；不能复用旧 implicit step/handle。这里没有实现那个 consumer。

## 固定最小工作矩阵与尚未闭合项

G：2行；1dynamic21+1static1；22 batched nodes；20物理edge×16tick=320批tick=640 example tick；44硬bundle/176payload；176生成decode+8target decode+176评分decode=360；44score_leaf/44conditional_actual/44exp/44log/88fsum；0 encoder/native/C0/fullVJP/FD/update/eval。主要包装计数1340，加 input_gate_admission 和 bank_postcheck 各1，共1342。上面的算式是静态计划，尚无实际计数。

G 单次候选资源：180秒science、188秒childwait、300秒normal，1CPU、2GiB地址空间、768MiB原始记录、3GiB准入；C另60/68/150秒、384MiB原始记录。完整stdout/stderr、RETURN-before-assert、失败前缀、close和归档上限由待交完整执行器落实，不承诺这些预算足够完成，更不会在失败后自动放宽。

目前只完成源码与AST/compile准备，未执行硬生成、目标读取、缓存准备或CE函数。后续尚需：两级正常执行器和publication；实际 G 成功；独立全归档/typed return核验；post-normal root admission；冻结独立C请求；C真实返回检查。任何阶段未完成不得称完整科学闭环、CE收益或可部署最优。
