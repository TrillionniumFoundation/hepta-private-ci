# Hepta × Trillionnium：持续审计、无 BP 局部学习与跨 Cell 系统的可证明边界

**状态切点：2026-12-04 22:30（America/New_York；2026-12-05 03:30 UTC）。本稿是源码、证明、回执和剩余条件的综合交付；新增产品组合没有取得原生资格，所有 blocker 尚未闭合。**

这轮工作从 2026-12-04 01:02（America/New_York；06:02 UTC）持续推进，截至上述状态切点已持续 21 小时 28 分钟。期间并行进行了源码追踪、推导、修改、独立复核和有明确上限的资格运行。持续审计的墙钟与计算资源消耗分别记账；挂着一个长时间实验不能替代这些工作。此前 23 项续研自动任务已经暂停，没有新增每小时任务。

## 1. 直接结论

你的设想有一条可研究、可逐段实现的路线：**把真实 Agent 使用产生的、经允许使用的可见轨迹，转成明确任务和版本上的训练数据；让异构 Cell 在本地改进；通过独立任务评价选择版本；再让有兼容接口、实际资源能力和可测增量收益的 Cell 组成网络。**

现在不能从这两个仓库推出“用户越多，模型必然越强，最终自动综合所有大模型长处”。这不是一个用更多代码行就能消除的缺口。无反馈的 teacher 选择、有限表征的信息丢失、未经约束的图增长都有反例；必须把无条件口号改成可检验的条件和具体系统。

| 原问题 | 审计判断 | 当前应当怎样表述 |
| --- | --- | --- |
| 使用其它 Agent 时接入在线学习 | 可以围绕可见接口事件实现；不能假设拿到隐藏推理或内部激活 | 当前接入是固定 LocalRead 任务及主动 teacher 标签，尚非任意 Agent 的通用被动接入 |
| 用训练实现 proof-of-useful-work | 来源、计算、效用和采用都需要独立验证 | 数值证书与完整执行记录不自动证明有用，不能据此直接发奖 |
| 用户增加、Cell 并发增加 | 可增加数据与计算供给 | 信息冗余、偏差、网络、teacher 和验证瓶颈可能抵消收益，不存在无条件单调保证 |
| 自发形成 Neural Circuit 和组织 | 可以把结构增长写成有预算、有保留门的学习与搜索过程 | 需要明确输入语义、路由、放置、组合评价、退役与故障协议 |
| HIA 是否有用 | 适合作为受限算子、权重更新程序和 circuit 的类型/数值/效应合同 | 编译器、ABI、运行时和成本验证必须实装；语言本身不证明学习或吞吐 |
| 权重编辑替代 BP 并提速 | 固定表征上的局部仿射头可以用闭式更新；当前实现已推进这一窄域 | 不能直接推广到全部表征学习、结构学习或 foundation 预训练，实际时间收益未测得 |
| 最终成为新 foundation model | 仍是需要独立证据的目标 | 必须停用 teacher 后在新任务上保留广泛能力，并由自己的参数和结构承担能力 |

## 2. “全量审计”实际覆盖了什么

完整输入身份、源码语义审查和原生执行资格是三个不同维度。本轮没有把一个完整文件清单写成“所有行都已证明正确”。

Hepta 最后一次完整验过的原生来源含 10,337 个输入，逻辑摘要 `652ab2c60a85ccb949bd7a509fa5545f4de25bf3a6ddf65bcf5a932611a70529`。在它之上，后继源切片以完整 before/after、SHA256、Git blob 和全补丁逐层组合；此前 V4 已得到 10,376 个文件、108,616,202 B 的完整投影，摘要 `fe3d74b192bcbe1f81ba93452fc0260c031866a8e4fe9fc65303bde57a1214c7`。该投影不是已安装或已通过编译的工作树。 最新完整后继从相同 652ab 来源重新重放 19 层、174 行变更关系，保留原 V4 的 12 层 132 行，得到 119 个最终变更路径（117 个 Rust）、10,389 个文件、108,736,652 B 的完整源码投影；逻辑摘要 `d89da37a1a3f502754ce80d7258d6bbf147f6c5a77ab8e31cefa7c027b4011e9`。117 个 Rust 与 13 项原 formatter 支持输入已完整准备，仍未安装或执行格式化。

Chain 的固定来源为 commit `1966d20f49ba03bec19faa52c93a76f590f9de96`、tree `9920486393462e161498322731b566fd3b1eb71b`。原新鲜入口实际验过 42,579 个已跟踪文件、4,035,155,702 B，验源命令 46.638 秒。后续 LocalRead consumer 的 before 又逐原 Git 对象链核对，不能从一个相似文件名猜测当前版本。

关键语义链覆盖真实 Core 工具观察、AppServer/Agentd episode 与 epoch、Native teacher 捕获、sealed Memory writer、当前 Replay、ModelUpdate、真实 learner/整数证书/journal/cold read、Chain selected/cache/候选准备、HIA 数值与 ABI 边界，以及相关 CI、构建和发布门。每份独立报告另列 FULL_BODY 和局部读取范围。

已有综合研究与原始材料继续保留在[前一研究提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5315060f9fe933f003572d69ca746e6c7e0723d7)、[在线可识别性与增长推导](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a158ac3006341ea68e09f705c09b9f23245217bf)、[统计与 HIA 切片](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ff441193f25156c66db59754e788c6d28337208a)。这些历史结果各自绑定自己的源版本；旧 138/397 个通过结果不转移给本稿的新源。

## 3. 这段持续工作具体改变了什么

### 3.1 从真实观察到训练材料

已经形成一系列真实接口上的源实现：固定只读工具产生实际 LocalRead 观察；行动前状态由真正 SharedEncoder 形成；新的 teacher 会话在固定三动作合同内标注；私有 join 绑定原请求、父参数、观察、最终回答；同 owner 的 Memory 保存和当前 Replay 把它交给原训练 executor。teacher 标签、Replay 和 ModelUpdate 都没有因为拿到一个 JSON 或摘要而自动获得权限。

当前 LocalRead 的动作只有 `read_primary/read_backup/stop`，每个 episode 的操作次数有界。它主要验证完整来源、状态机和学习控制，不具有通用文本理解能力。当前标签会增加 teacher 调用，属于主动标注，不能冒称零额外调用地模仿任意外部 Agent。

### 3.2 E1：实际结算结果与同一 writer 保存

E1 在 teacher 之前保留真实 source owner 的容量；当原 Native driver 得到新 join 后，先把确切原结果和同一个 Arc 保留下来，再开始可能取消或超时的保存 await。保存的 phase、原 prepare/save/query、ACK 与当前权限继续走原接口。

这修补的是一个具体生命周期问题：调用方丢掉保存 future，不能把已经发出的 teacher 请求或已经形成的 join 当作没发生，更不能为了重试而重新问 teacher。SubmittedUnknown 只查询原确切操作，query 返回 None 也不等于可以重发。已知 ACK 与取消竞争时，已知事实保留。

该层扩展原两个真实 episode 的场景，保留原 fit/retention 断言；所有新测试仍待原生执行。E1 保存成功不会顺便铸造 Replay 或 ModelUpdate。冷数据也不被用来重建 live join capability。

### 3.3 有限 epoch 退役

新的 quiescent epoch 源层把“观察到工具返回”和“原会话真正正常结算、没有活动 handle”分开。它使用共享 Open/Sealing/Sealed/Hold 状态，该 LocalCell 路径的实际异步操作持有 guard；只有精确的正常终结事实、原状态和界内 handle 检查同时成立，才封存旧 epoch。

持久记录绑定 agent、home、generation、前驱和 seal；沿原 writer 锁、私有文件、checked generation 和 fsync 保存。除真实首次 Starting=1 的 create-only 初始化外，已存在目录/后继 epoch 冷启遇到缺失、部分写入、Open/Sealing 或不一致就 HOLD。旧 Arc 不因新 epoch 打开而重新获得可用状态。

这里覆盖的是同宿主、尚未启动 teacher 的明确窄域。它没有证明所有已经训练、跨节点迁移、外部 clone 和历史 Replay 的无限在线容量回收，也没有声称抵抗整个文件系统连同外部 witness 一起回滚。

### 3.4 AuthorityLease 的 CAS 前驱修正

发现已有 `put` 的相同 lease 重试必须先检查合法前驱，不能在 `current == lease` 时绕过 expected revision；同时，饱和加一不能把 u64 最大值当成合法后继。源码修正使用 checked successor，并保留真实持久 store/冷启的三项回归定义。

这层已与当前基准精确匹配并独立审查，尚未在运行中安装或通过新测试。它不增加 issuer，也不能替代受保护时间和外部 frontier。

### 3.5 LocalRead 跨仓库语义对接

原 OrderedUtf8 与 LocalRead 都可能是 64 维，但它们不是同一特征空间。已经补出独立的 HQLX0001 导出域、LocalRead binding、loader family 和显式 Chain 数值读取入口。

Hepta exporter 只从原 journal 的真实 Completed Candidate 和原 Dual numerical evidence 导出，比较完整 preview/admission、父子 artifact、generation、冻结辅助行与候选摘要。它保留历史 DENY_ALL；当前权限、采用许可、远端训练历史已验证、任务效用已验证四项都为 false。撤回后能读原历史，不等于可以再训练或采用。

Chain 的新 selected consumer 继续要求真正的 TCA1 owner/current selected snapshot/execution boundary，以及只读 TCL4 cache。原完整模型与环境 byte/chunk 预算、所有实际 manifest、原 i128/Q24 计算和输出范围保留。新 canonical state parser 与 Hepta 的常量、字段合同、18 类配方和 byte bounds 对照一致。当前提交 JSON 的来源不被认证为真实 Core exec。

候选 packet 的解析、显式 prepare 和原不可替换输出协议已有八路径源码层。Root 复审发现两处调用错误引用 `selected::load_local_selected`，而真实定义位于 `local_read_selected`；独立两路径后继已精确修正，原错误层保留 HOLD。selected11→candidate8→correction2 的十五个最终路径已逐原 Git 对象与完整补丁核对。新两项候选测试使用真实 TCA1 owner/cache，但 packet 是明确标注的 synthetic；它们尚未运行，也不是从 Hepta 原训练输出的 handoff。奖励、共识、NoGain 和采用决策没有借该数值通路放宽。

### 3.6 无 BP proposer、真实 learner 与冷证据

已实现独立 one-hot Schur proposer 的源码，并接入完整参数量化和原整数证书校验路径；该新路径尚未原生执行。后继 B1 将它接入真实 learner，保留原 retention、正确动作保持、Candidate、NoUpdate 和同请求一次尝试缓存。B2 为它增加独立 admission/use/completion/evidence 域；旧 Legacy/Dual 路径继续委托原实现。

冷读重算原统计和整数 gap，不重演浮点求解，不创建 live batch、permit 或 learner。新 profile 没有伪造原 Dual 的核条件数和残差诊断。历史 Candidate、被 retention 拒绝的数值 proposal 和当前采用是不同结果。 当前 Worker 仍选原 Dual；Hepta HQLX exporter 和 Chain decoder 也严格只接受 Dual。新的 OneHot 库/learner/journal 源码不能被改标签后冒充已完成 Worker 选择或跨库接入。

本轮交叉审查又发现一个真实新缺口：通用 SharedEncoderOwner 可以合法改变表示，新 profile 却未处处执行它声明的 identity64 等式。同一 one-hot feature 可由不同原输入生成，造成不同 input digest；仅按 input digest 去重会让新域的训练/保留集语义不一致。B4 已在共同 helper 补入同一 canonical input 检查，独立数值、live training、live retention 和 cold material 四处实际调用均已接入。原 paired-retention 的 input/feature/values 等值门同时约束两代。B3 新增六项真实 owner/journal 测试定义，包含 live 非 identity driver 和 cold 换 input digest 的反例；它们未运行。Root 和独立审查确认这项缺陷在 B4 后继上 SOURCE_LEVEL_CLOSED。原冻结源码及发现记录保留，当前私有 LocalReadDriver 本来已是 identity，因此不把这个库合同问题写成已观察到的生产权限突破。

## 4. 从使用轨迹到 proof-of-useful-work

推荐的数据对象是一次真实事件链，而不是任意“训练日志”：行动前可见状态、实际动作、环境结果、任务结局、精确父版本、来源和使用范围。行动后才知道的结果不能泄漏进行动前特征；teacher 的可见解释也不等于其不可见内部推理。

被动复用原请求可以节省新增 teacher 调用，但只能观察实际发生的动作。它通常没有未选动作的结果，也没有直接告诉系统哪个 teacher 正确。主动标注、反事实探索和独立执行评价可以补信息，但各自要计入成本与授权。

PoUW 应逐层验收：

1. **来源和使用：** 数据来自确切被允许使用的事件，版本/作用范围明确，重复事件可识别。
2. **计算与数值：** 候选绑定父参数、输入、算法、预算；证书只声明它实际覆盖的目标。
3. **任务效用：** 在未用于拟合、没有被反复泄漏的评价上，测量相对父模型或基线的边际收益和不确定性。
4. **采用与信用：** 当前权限、采用规则、全局统计预算、重复归因和新增成本一起决定是否服务、是否记账。

可把候选的质量门写成 `LCB(真实任务收益) − 增量成本项 > 0`，但 LCB 的有效性需要明确样本、反馈、适应性选择和置信预算。它不是在论文里写一个公式就获得抗串谋、抗 Sybil 或全局最优奖励。

相同记录换 ID、把相同状态重复采样、提案者自己挑测试集、失败后重置显著性预算，都可能破坏评价。SUM loss 下复制数据还会改变数据与 ridge 的相对权重，不能把更多行数误当更多独立信息。来源 identity 与数值 identity 应同时保留，分别用于 provenance 与泄漏/重复判断。

链上适合保留版本承诺、明确的验证结果、争议及结算状态。原始私有轨迹、每 token 计算和每次细小更新不必上链。系统需要说明到底相信执行环境、随机审计、重算、证明系统还是外部评价者；摘要和签名只能证明它们真正认证的对象。

## 5. 用户增加为什么不自动产生 foundation model

### 不可识别性

设两个世界对系统呈现完全相同的 Agent 轨迹和 teacher 标签，但某个未观察到的任务事实使正确动作相反。只看现有记录的系统，在两个世界会做同样决定，因此无法保证两个世界都正确。这直接否定了“只模仿现存轨迹就必然吸收所有 teacher 长处”的无条件版本。

多 teacher 标签混合在平方损失下会倾向条件均值；这不等于每次选中最强 teacher。相对最佳固定专家的 regret、相对动态专家和相对每一步全知 oracle 也是不同保证。只有所选动作反馈时，还需要探索或相应校正。

### 表征的硬限制

当前 LocalRead 把状态投成 18 类、64 维 one-hot，其中两个 Initial 类不进入当前 teacher 训练，只有 16 个 Observed 类。returned_view 文本不进入特征。

若两个实际问题得到同一特征 x，但正确标签不同，任何只依赖 x 的确定性 head 都输出同一决定，无法同时分清它们。在同一固定 snapshot、相同初始状态/历史且没有额外输入信息的前提下，增加相同表征上的 Cell、重复编辑权重或把它们互相连接，都不能恢复已经丢掉的输入信息。随机节点在同随机源耦合下也只能给出相同输出分布；读取原文、新历史或环境反馈已改变这个前提。要扩展能力，必须加入相应可见信息、学习新的表示、允许有明确定义的记忆/状态或新增模块。

### 增长的正确条件

用户数量 N 增加可能同时增加数据多样性、冗余、偏差、验证需求和通信。一个可证明的增长规则应冻结当前已采用版本，给新增 Cell/路由/组合一个有限候选预算，通过独立 holdout 和保留条件后才替换。全局目标可包含任务损失、端到端延迟、网络成本、模型大小和隐私约束。

需要区分参数合并和功能组合。不同模型的 tokenizer、隐藏空间、层结构和参数排列一般不兼容，不能直接平均权重。可先做带任务反馈的专家路由或结构化协作，再蒸馏可复用行为；若最终停掉外部 teacher 仍保留广泛能力，才能开始支持 teacher-independent foundation model 的主张。

## 6. 高效 Neural Circuit 与 HIA

每个 Cell 应公开版本化合同：输入/输出语义、形状与编码域、数值精度、父模型/参数身份、允许效应、资源界、错误/取消语义，以及需要什么证据才能接纳结果。维度相同只是其中一个条件；本轮跨仓库 64 维冲突正说明这一点。

路由应先满足类型、权限、版本、资源和依赖，再优化效用与成本。图应稀疏，频繁协作单元尽量靠近；复用的中间结果需要精确版本和作用范围。跨地域把每个小算子串成同步往返，可能把网络延迟变成主成本。根节点、热门专家、teacher 服务和验证端都可能成为瓶颈。

结构形成应被实现为可撤销的新增、组合、替换与退役。两个单独无收益的模块可能合用才有价值，因此只有单节点贪心增益不保证发现互补结构；组合搜索和验证都要有自己的预算。“自组织”应描述这个明确机制，不应替代它。

已有服务推导给出的是条件性结果：若成功验证结果满足 FIFO 服务曲线 `β(t)=R[t−T]+`，输入满足 `α(t)=b+ρt`，且 `0≤ρ≤R`、R>0、b、T 分别有限且非负，那么可以讨论 backlog/delay 界。CPU 忙碌不等于成功服务；分叉/汇合还需要实际 join、完整输入身份和受控确认延迟。任意网络分区和无限离线下不存在无条件正吞吐保证。

HIA 可以承担两类实用任务：一是把 Cell 连接和算子写成可检查的 IR；二是把权重更新写成受限程序，声明读取哪些父参数、能改哪些区域、数值规则、保持条件与预算。WeightCode 这种按目标权重重算的程序与该方向相容；不能直接把任意 Python 编辑程序当作有模型更新权限的 HIA 程序。

本轮读取了实际 HIA Core manifest 和数值/ABI 约束，并把严格 margin 比较推导到两个 u64 可表达的整数构造。当前仍有缺失的实现资源和 UNKNOWN 原运行记录；语言文本、有限整数检查和实际宿主编译/执行应分别列状态。没有用另一个执行器跑通例子来替代原 HIA runtime 资格。

## 7. 权重编辑和无 BP：已经能证明什么

近期原始材料核对如下，不能把论文中的局部结论外推成整个系统已经实现。

| 方法 | 可用机制 | 与原目标的距离 |
| --- | --- | --- |
| [WeightCode v2，2026-11-26](https://arxiv.org/abs/2611.25476v2) | 冻结语言模型编写读取/修改已有网络权重的程序，安装后能力可独立运行 | 依赖已有网络和任务信息；跨网络复用的是重算程序，不是盲加同一 delta |
| [RLSEdit v2，2026-05-11](https://arxiv.org/abs/2601.15686v2) | 用递推最小二乘维护局部长期二次目标 | 已审源码的目标向量生成仍含 Adam/backward；闭式写入不等于整个流程无 BP |
| [Dust，2026-10](https://qlabs.sh/research/dust/) | 激活扰动和局部信用估计研究不经 backward 的 Transformer 学习 | 作者明确未实现足以替代 BP 的计算效率；更多搜索计算的质量不能直接证明时间优势 |

### 当前可以落地的闭式更新

当前固定表征的局部 affine head 已有最小二乘/dual 更新，不应拿它与一个虚构的缓慢全网络 BP 基线比较。新 one-hot proposer 利用更强结构，保留原目标：

\[
\sum_i\|W x_i+b-y_i\|^2+\lambda(\|W-W_0\|_F^2+\|b-b_0\|^2).
\]

对类别 c，令样本数 n_c，target 向量之和 h_c，`S_c=h_c−n_c(w0_c+b0)`。共享 bias 与权重的解为：

\[
\delta b=\frac{\sum_c S_c/(n_c+\lambda)}{1+\sum_c n_c/(n_c+\lambda)},\qquad
\delta w_c=\frac{S_c-n_c\delta b}{n_c+\lambda}.
\]

无观测列的权重 correction 为零；共享 bias correction 仍可能改变这些类的分数，因此不能取消 Initial 拒绝及原 retention/证书门。全部完整参数 `parent+delta` 只在最后进行一次 Q24 round，计算权重时使用未量化的 bias correction；不先舍入 delta，不 clamp，不更改 ridge，不重试第二个 solver。越过参数/改变量界就拒绝，然后让原整数证书验证实际量化 artifact。

单热 proposer 的形状检查为 64n；其保守 proposal 操作上界为 `13C+3` 个乘积与 `7C+3` 个除法，C=min(n,16)，当前 n≤31。原统计仍有 `4420n` 个乘积，证书仍有 `13065` 个乘积与 `195` 个平方界项；真实 owner 还要保留完成端重算与 retention。proposal 数值数组上界 5672 B，完整证书阶段 150840+192n B。这些是定义明确的逻辑计数与 payload 界，不是 wall-time、CPU、RSS 或收费。 B4 新增的 digest 序列化/hash 时间与缓冲也明确不在 `64n` 形状检查或 numerical-array payload 内；原样本、权限和存储工作各自另计。

因此时间收益须比较完整的

\[
T_{capture}+T_{teacher}+T_{encode}+T_{proposal}+T_{certificate}+T_{retention}+T_{storage}+T_{network}.
\]

只让 proposal 变快，其余项不变，就有对应的端到端上限。n=1 时新 proposal 数组界甚至不比旧 Dual 小。当前没有同源同质量门的原生基准能报告加速倍数。

### 从 affine gap 到动作的严格界

原证书给实数 affine 目标的 suboptimality 上界，不直接给任务成功或定点 argmax 保持。已完成的推导把成功 native readout 的定点范围、完整 binary-scaled gap 与严格 margin 联系起来：在明确的本地界内，需要比较 `G < A·2^-74`，其中 `A=L·M²<2^100`。M=0 的 tie 不可证明严格动作稳定，不能把 `<` 换成 `≤`。

该整数构造已经有一次资源上限很小的独立 Python 检查：448 个有效情形与 13 个非法边界全部符合相应精确整数判定。它验证有限算术，不是训练实验、Rust 测试、HIA native 运行或模型质量结果。新 solver 和 owner 的测试定义仍待执行。

## 8. 真实生产信任输入仍不能省略

已经追到了具体安装缺口：原 `AgentdProductionWriterHost::open_with_recovery` 需要独立保留且认证的当前 cut、真实 live verifier 和同一 sealed writer；不能从待恢复数据库自算一个摘要再说它证明“最新”。当前已读的两个 main 尚未安装完整生产宿主链。

Replay 的原同 UID 控制入口可以复用，但它只授权其明确 source/revision/content/consumer/purpose。FinalUse 的真实 UDS 域硬绑定 turn_start，不能改名为 ModelUpdate；现有 H7 upgrade signer 也不是 LocalRead 模型更新 issuer。

强 AuthorityLease registry 需要受保护时间及独立于本地回滚域的 frontier CAS。测试 clock、AllowVerifier、同目录文件、自签 JSON 或 qualification-only `open_with_store` 都不能替代这些实际来源。最小组合位置已经明确为 Worker 上层的同进程宿主，以复用同一个 writer 和 Agentd runtime，避免反向依赖与跨 UDS 伪造 Arc；这仍需要真实外部 trust adapter 和非 test main caller。

撤回也要说清边界：后续 current Replay/ModelUpdate 可拒绝新使用，但不能抹掉已经发送的请求、已经提交的结果或已经进入权重的信息。后者是否要求遗忘及如何验证，是独立算法和产品问题。

## 9. 已执行的门、真实耗时与不能伪造的 UNKNOWN

Hepta 同源原 graph 和初始格式检查有实际通过回执，同源两个 ELF 的原 locked build 也曾实际通过。最后一次完整 Worker 原入口在 33.4778228679 秒后以 Cargo 101 结束，报告八个 E0432、执行测试数为零。它发现测试导入和 dev-dependency 的具体缺口；已补出的三文件修正仅增加正确导入与 Worker 的现有 pretty_assertions 依赖边，没有变动 1529 个锁定版本或 checksum。

三文件修正的 selected 格式化实际通过；新 Cargo/Bazel 与整个产品组合的原门仍未通过。此前两次 Worker 分别是约 600.178 秒超时与 189.036 秒 Cargo 101。只计现存七条记录，native 命令墙钟合计 2128.632183474954 秒，其中三次 Worker 合计 822.692668071948 秒；这是这些特定命令的已记录数据，不是 20 多小时内全部进程的 CPU 总账，也不是训练时间。

当前两个原作业 `1a24401c64b-e37d-cd2f`（源码转换）与 `1a24408283e-e37d-cda2`（原目录 fence）没有权威终态。原 status 查询缺失 private job metadata；官方 cancel 分别返回 `cancel_unknown`、`status_authoritative=false`、`termination_confirmed=false`。取消响应没有给出原因码，不能把后续缺目录观测擅自写成取消原因。

这里不能把“找不到作业目录”翻译成“作业绝未执行”或“已被取消”，也不能换新 idempotency key 再写同一源码。原 V2 transition、69 项 cache addition 和后继 native lane 都未启动。源码查读、数学推导、独立修复和回归定义继续推进，运行状态仍如实保留。

## 10. 剩余 blocker 的关闭条件

| Blocker | 当前证据层级 | 必须满足的关闭条件 |
| --- | --- | --- |
| 同源原生执行可继续 | UNKNOWN | 原作业权威终态或原 fence 的可验证完成；不能用改 key 重跑替代 |
| Worker 测试导入/依赖 | 源修正及 selected fmt 已完成 | 完整新来源上的原编译、原测试、Cargo/Bazel 门 |
| LocalRead 完整接入与 E1 | 源实现与独立审查 | 原 runtime 测试：真实观察、结算、保存、撤回、未知结果、冷读 |
| epoch 长期容量 | 有界源码协议 | 原真实 crash/冷恢复门；已用来源与跨节点迁移仍需扩展协议 |
| one-hot identity64 | B4 已源码修正，Root/独立审查一致 | 仍需在最终源上实际运行新的 live/cold 反例和原回归 |
| one-hot 完整学习 | proposer/B1/B2/B3/B4 源层、13 项测试定义 | 原 journal 实际测试、当前 ModelUpdate、Worker 明确选择、独立跨库 profile 及同条件完整性能 |
| Hepta→Chain LocalRead | export/selected/candidate 源层；F1 后继源码修正 | 原 Dual packet→actual parent→prepare→独立采用及真实跨库资格；OneHot 另需 typed 接入 |
| production trust bootstrap | 调用链与最小安装计划 | 真实 issuer/clock/frontier/current witness、sealed host、非 test caller |
| useful work | 条件性设计与反例 | 独立任务反馈、适应性统计预算、成本、重复/串谋评价机制 |
| 高效 circuit | 条件性结构/服务推导 | 真实成功服务测量、路由/放置/汇合、离线和故障预算 |
| HIA 端到端 | 当前 manifest、证明和有限检查 | 原缺失实现、编译器/ABI/runtime 的完整回执 |
| teacher-independent foundation | 尚未证明 | 停用 teacher、未见任务盲测、自身参数与结构承载的广泛能力及持续增长证据 |

持续工作已经产生可审源码、具体缺陷与修正、推导、失败回执和有限检查。它没有产生“所有 blocker 均关闭”的证据。交付应同时保留已经推进的成果和仍未满足的条件；任何进一步实验都应回答一个具体未决问题，使用明确数据、原质量门和有限资源，而不是用运行时长本身充当研究结果。


## 11. 可复核材料与阅读入口

本目录保存完整源增量和证据，不只保存结论。`CONTENTS.json` 为每个交付输入列出确切 SHA256 与大小；后加的三份 report-formatter 记录单列在 `validation/`，该 formatter 的空 scoped selection 不代表 Rust 产品格式化通过。

- [完整 Hepta 19 层组合](source/assembly/hepta_projection.json)、[最终变更路径](source/assembly/hepta_overlay.json)、[formatter 输入状态](source/assembly/formatter_input_readback.json)、[13 项 OneHot 测试声明](source/assembly/onehot_test_declarations.json)。对应完整 manifest/patch 位于 `source/hepta/01/` 至 `source/hepta/19/`。
- [OneHot 输入合同发现](reviews/root/onehot_identity_finding.zh-CN.md)、[Root B2/B3/B4 复审](reviews/root/onehot_owner_final.zh-CN.md)、[独立 B3/B4 closure](reviews/independent/onehot_owner_closure.zh-CN.md)。旧 OPEN 与后继修正均保留。
- [Chain selected 复审](reviews/root/chain_selected.zh-CN.md)、[Chain candidate 与 F1 复审](reviews/root/chain_candidate.zh-CN.md)。完整三层 source 在 `source/chain/`。
- [严格动作 margin 证明](proofs/onehot_strict_margin.zh-CN.md)、[两个 u64 的实现构造](proofs/hia_u64_margin.zh-CN.md)、[有限整数检查](proofs/integer_check_result.json)、[独立证明复核](reviews/independent/strict_margin.zh-CN.md)。
- [生产安装与真实信任输入](design/production_bootstrap.zh-CN.md)、[当前 HIA Core](design/HIA_CURRENT_CORE.md)。这是已读来源和设计条件，不把缺失实现补成通过。
- [七条原命令成本索引](native/cost_index.json)、[成本表](native/costs.zh-CN.md)、[两个原 UNKNOWN 的实际 cancel 观测](native/two_original_cancel_observations.json)。完整最新 Worker receipt/stderr 另保留在 `native/`。
- [综合草稿独立审查](reviews/independent/synthesis.zh-CN.md)。本最终稿接受其四项修订：证书是源码接入；信息碰撞命题保留同状态/同历史/无额外输入前提；未观测权重列不变不等于 bias 不变；服务参数 b、T 分别非负有限。

本次成果不会把剩余门变成待用户替我完成的空泛清单。源修复、完整组合、真实失败和能够完成的推导已做；外部执行状态没有权威终态、真实 trust 来源尚未安装、广泛效用尚无独立测量的部分，必须保持未关闭，不能靠另起一个长时间运行或降低验证规则消除。
