# Hepta 细胞系统：当前判断、七谱系路线与验收计划

本报告回答三个核心问题：能否以 cell 为基本单位，如何选择 stem 与分化数量，以及现有框架如何演进。完整源码覆盖、历史失败和数学推导分别见 [AUDIT_ZH.md](AUDIT_ZH.md) 与 [EXECUTION_EVIDENCE_ZH.md](EXECUTION_EVIDENCE_ZH.md)。本报告中的“建议”是设计判断；“已完成”只引用已有实际记录。详细HIA实现与实验合同见 [HIA_SEVEN_LINEAGE_IMPLEMENTATION_PLAN_ZH.md](HIA_SEVEN_LINEAGE_IMPLEMENTATION_PLAN_ZH.md)。当前MEM产品已推0709c7d3，core为102190b0；普通门与最终源码静审分别记录。

## 1. 总体判断

**Hepta 具备构建细胞式持续学习系统的基础，适合继续沿现有框架做针对性重构。真正 RSI 与超越现有 agent 仍须通过独立实验建立。** 最值得推进的能力是私有持久状态、多时间尺度、局部可塑性、可恢复外部行为，以及由实际后果约束的组织演化。

执行和恢复骨架已经存在：cell 生命周期、参数发布与读取、持久 owner、journal、readback、学习协调与原生 HIA bridge。本轮也把若干原本独立的组件接到了真实消费者，取得具体资格。关键欠缺集中在持续闭环的任务收益、全成本、跨代采用与改进器自身演化。

建议结构是：

> 一套共同执行 stem；四种初始内核家族；七个功能谱系；由任务与预算决定的动态实例数。

该结构把四个不同问题分开：共同执行规则是什么、内部计算是什么、承担什么职责、需要多少实例。七个职责既不要求七个大模型，也不意味着只运行七个小对象。

## 2. 基本 stem 应该选择什么

### 2.1 选择一个可执行、可恢复、可分化的合同

共同 stem 的最小结构如下。

| 成分 | 必须表达的事实 |
|---|---|
| 身份和谱系 | cell identity、parent/children、role/profile、出生/退役版本 |
| 计算身份 | kernel/state ABI、参数完整版本、更新规则、定点与时间语义 |
| 私有状态 | 当前状态、前驱状态、owner epoch/revision、状态容量及迁移规则 |
| 输入与通信 | 实际读集、消息来源、可用时间、读取版本、带宽/扇出上限 |
| 可塑性 | 可改参数、局部敏感度/eligibility、反馈来源、更新预算 |
| 采用与恢复 | pending、原返回、独立评估、选择、下一版本真实读取、失败恢复 |
| 资源和效果 | wall time、CPU、状态字节、模型调用、允许工具及外部效果 |

内核提出输出、候选状态或参数候选；owner 与既有发布、选择路径分别承担其权限范围内的合法性、持久化和采用。当前 MEM 信用通路可以提交记忆状态并形成有来源的参数候选，但不会自动把参数候选发布为 CURRENT。持久 MEM 还需记录原 WRITE 的参数版本，以及未完成 READ/损失/后代依赖。日志中只有一个版本名称，却没有能重建原数值依赖的材料，不足以完成迟到信用。

### 2.2 初始四种计算家族

1. **语义小头**：冻结共享 encoder 加私有 readout，优先用于 PERC 与部分 CTRL。共享权重、加载和缓存必须在运行中真正共享，单独统计冷启动与内存。
2. **时序状态核**：对角/块 SSM、GRU 与已有 HCSN profile，用于 PRED、快态与局部 eligibility。先明确离散语义，再扩展复杂动力学。
3. **持久记忆核**：WRITE/HOLD/READ/RESET，保留写入来源与精确保持语义。它的目标包含长期保真，不能为套用统一收缩证明而强行衰减。
4. **确定性服务**：版本判定、预算、日志恢复、效果提交与独立检查。其价值来自可靠执行，无须全部变成可训练网络。

具体 encoder 或模型不能凭“干细胞”名称预先指定。仓库旧 421M 方案属于历史候选，不能当作当前部署事实。选择要比较未见任务质量、迁移、状态预算、总推理/训练成本和真实端侧约束。

### 2.3 分化数量如何确定

初期保留 PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN 七个职责接口。每一谱系允许连续 profile：时间常数、head rank、稀疏度、eligibility 长度、回放比例、更新频率、通信扇出。成熟之后才让受约束的 split/merge/retire 决定实例数量。

研究 PopulationPlan 的 7–128 与默认2/最多3个可塑实例，是当前实验资源合同；主线另一生命周期最多1024实例，是另一层资源上限。两者都不是经验得出的最优规模。

建议固定四臂比较：通用计算体承载七个端口；固定七谱系；谱系内连续 profile；连续 profile 加受限结构演化。同信息、同总预算、同工具边界，报告职责数、逻辑实例数、独立参数化数与进程数。不要为凑预算执行无用计算。

## 3. 现有 framework 如何改

保留 AppServer 的任务与工具执行链、NDU 的目标/资源控制、owner/journal/readback、参数发布与 HIA 后端。重点重构如下。

| 当前约束 | 应落实的改造 | 验收重点 |
|---|---|---|
| CellDefinition/状态提交曾与 SparseConfig、SparseCheckpoint 强绑定 | 共同生命周期下的异构 kernel/state codec | 真实 Sparse、MEM、temporal 各自语义保持，旧编码仍能解释 |
| 类型存在但消费者可能仍用旧参数或旧结果 | 完整参数版本与当前发布物沿 Reader/Agentd/评分接通 | 修改参数后，下一代真实调用消费新版本 |
| 多细胞组合只记录局部摘要 | 记录实际因果读集和原提交材料 | 过期状态不能进入当前评分，跨细胞信用来源可追踪 |
| 有原子写文件却没有跨日志事务 | 明确 pending、确认、恢复与缺返回状态 | 同一个外部效果不因恢复重复发生；未知不能变成零调用 |
| 每 phase 重审全前缀、频繁启动进程 | 增量已验证前缀与可论证的有界复用 | 冷进入/终态仍完整审核；完整成本和固定期限保持 |
| 在线结构/参数改变忽略动力学变化 | 版本化迁移、明确共同度量或驻留条件 | 条件、量化、延迟与状态保持分别核对 |

CJ04 已形成真实 Sparse/MEM 状态与原结果读取路径，CJ05 已完成10→5+5的有界分化安装。它们解决结构与生命周期问题；拆分是否有收益，必须由独立任务比较决定。

目标中的持续回路是感知/记忆/预测支持控制，动作产生原后果，学习把信用分配给原状态和参数版本，独立验证后由下一代实际采用。当前应先完成可恢复的有界串行 macro-step，再比较异步并行的额外吞吐与协调成本。

## 4. 七谱系的实际进展与下一 HIA 切片

| 谱系与角色 | 已核实的实现基础 | 下一片研发与验收 |
|---|---|---|
| **PERC：Representation** | Q24小头、missing mask、版本合同；SequenceReader进入真实owner/Agentd，完整head读取已接线 | encoder输出ABI；冻结表示/私有小头/受控解冻对照；计共享加载、缓存和未来任务收益 |
| **MEM：MemoryRead及持久核** | 持久状态、因果读集与原head信用；三核21、exact-loss14及新N=1前缀消费各有独立资格，150文件复核PASS | 原路径中断后连续macro-step/pending恢复、后续参数采用、迟到信用与依赖退休；新进程冷开已完成副本的历史读取已完成；记忆保留/干扰/遗忘同预算比较 |
| **PRED：Predictor** | GRU/BPTT、对角SSM；HIA rot2 backward-Euler及temporal consumer | 显式dt、可用时间、多horizon、缺失与延迟标签；与GRU/SSM/冻结核/完整历史强基线比较校准和成本 |
| **CTRL：Value/Decision/Planner/Router** | joint belief、风险核、有限rollout；h=0/1/2核1531次native，公开H12消费者53 native/40 VM分别验证 | 让真实MEM与动作后果进入预测和控制；完整belief同预算比较；保留高折扣未决及失败成本 |
| **VERIFY：Evaluator** | live/cold纯转移共用判定；独立数值/owner checker，采用链38和成本31各自资格 | live admission与独立终评保持分工；合法边界/故障同时验；增量成本审核与冷全量审核一致 |
| **ACT：ActionProposal** | host invoke/readback、请求身份、pending、replay/reconcile | 真实授权任务的效果/后果闭环；重试和重启不重复执行；反馈归因与打乱反馈对照 |
| **LEARN：Plasticity** | 完整/对角eligibility、Q24更新、有限直接编辑、确定性缓存、版本迹与真实MEM信用 | 修复正式学习接口/成本路径，完成真实两代采用与未来E，再分别开放表示、局部规则、结构和改进器更新 |

Communication 是跨谱系功能。原 joint_continual_support.py 构造的七个 frozen dot 只有 MEM/PRED 被实际学习模块替换，不能由七对象清单推断七谱系共同学习。

每个HIA核明确形状、定点格式、舍入、溢出、时间、状态codec及允许修改范围。原生数值相同、实际消费者正确、未来收益三层分别验收。避免用opcode数量或测试总量替代任务能力。

## 5. 最新神经科学与计算学习结果如何改变设计

下表只引用原论文。生物结果提供机制约束；映射到 Hepta 的部分是待检验的工程假设。

| 原研究 | 与本项目直接相关的结果 | 研发落点 |
|---|---|---|
| [Continuous cell-type diversification，Nature 2025](https://doi.org/10.1038/s41586-025-09644-1) | 小鼠视觉皮层发育过程中持续出现更细的细胞类型，具有时间与谱系结构 | 七职责保持清晰接口，允许受约束的后续细化；连续参数 profile 是另行检验的工程假设，数量通过实验选择 |
| [Vectorized instructive signals，Nature 2026](https://doi.org/10.1038/s41586-026-10190-7) | 局部树突教学信号与神经元的因果贡献相关，干预可破坏学习 | 全局 NDU 加局部 eligibility 与结构化教学信号，不能只广播同一个标量 |
| [Generalized Latent Equilibrium，Nature Communications 2026](https://doi.org/10.1038/s41467-025-66666-z) | 用特定局部动力学近似跨空间和时间的学习 | 作为 LEARN/PRED 的有条件候选，与完整 BPTT 和简化迹作成本及误差对照 |
| [BrainTrace，Nature Communications 2026](https://doi.org/10.1038/s41467-026-68453-w) | 特定脉冲网络结构与编译器支持线性内存在线学习 | 先匹配 HIA kernel 的结构假设，逐项核算真实 trace 存储与计算 |
| [Loss of plasticity in deep continual learning，Nature 2024](https://doi.org/10.1038/s41586-024-07711-7) | 持续学习可能损失可塑性，选择性重初始化是研究路线之一 | 测激活多样性、有效秩、旧技能保持；只重置受约束子空间并评估后代影响 |
| [临界动力学、持续学习与模型坍塌，Nature Communications 2026](https://doi.org/10.1038/s41467-026-79645-9) | 在论文所测模型中调节临界动力学改善持续学习表现 | 作为表示和动力学正则候选，与普通正则/回放比较；不把临界性直接当 RSI 证明 |
| [E/I networks learning without backpropagation，Nature Communications 2026](https://doi.org/10.1038/s41467-026-79423-7) | 兴奋/抑制结构可以支持特定局部误差信号与学习规则 | PRED/LEARN 的局部误差电路候选，保留收敛域和任务条件 |
| [Darwin Gödel Machine，ICLR 2026](https://openreview.net/pdf?id=pUpzQZTvGY) | 自修改代码与 archive 搜索已经构成强对照 | 与同预算 archive 搜索比较，不能把外部代理写补丁登记成 Hepta 自主改进 |
| [Huxley–Gödel Machine，ICLR 2026](https://openreview.net/pdf?id=T0EiEuhOOL) | 区分当前解的表现与产生优秀后代的能力 | 评估改进器的后代分布，记录版本谱系与独立未来任务 |

这些结果支持“异构状态、局部学习、连续分化和多时间尺度”的研究方向。上述论文没有建立“一种通用干细胞加七个固定类型即可实现无限 RSI”的结论。

## 6. 本轮推导所确定的约束

### 6.1 全局目标不能独自提供局部更新方向

考虑 $U_+(\theta)=-\|\theta-a\|^2/2$ 与 $U_-(\theta)=-\|\theta+a\|^2/2$。在 $\theta=0$ 两者给出相同标量值。若只靠这一标量选择同一更新 $v$，两种情形的收益之和为 $-\|v\|^2$，因此无法保证两者都改善。

NDU 可以统一长期目标与资源分配，但每个可塑单元还需因果相关的状态、局部敏感度和教学信号。结构化信用让总目标能影响正确的参数。当前 MEM 信用与 exact-loss 约束的是固定 direct-write profile 和已绑定 outcome 的局部平方代理；同一历史集合上的损失下降不推出全局 NDU、未来任务效用或改进器能力提高。

### 6.2 完整 eligibility 有真实成本

对 $x_{t+1}=f_\theta(x_t,u_t)$，完整参数敏感度满足

$$E_{t+1}=A_tE_t+B_t.$$

当输入 $u_t$ 也来自其他可塑 cell，还必须纳入其参数依赖。完整迹可随状态维数和参数数相乘；对角或块近似需要记录遗漏项，不能把局部迹自动称作全网精确梯度。本轮精确有理资格完成 9,916 项检查，其中保留 384 个“简化迹为零而真实梯度非零”的反例，具体定义和程序见审计原记录。

### 6.3 持久记忆与快态分别处理

WRITE 后持续 HOLD 的记忆，旧参数影响可以永久保持。其联合 Jacobian 含恒等记忆块；年龄大不意味着信用可删。版本退休应依据真实 READ、消息、未完成损失和后代参数依赖。

快态若在整个合法域满足收缩系数 $q<1$、原点增长界 $c+L_0M$，则

$$\|x_t\|\le q^t\|x_0\|+(c+L_0M)\frac{1-q^t}{1-q}.$$

这是快态幅值界。对记忆反馈的实际闭环，还需证明小增益条件；逐个冻结 kernel 稳定也不能推出任意在线切换稳定。已构造稳定核交替形成二周期的反例，并验证共同度量和驻留时间的有限实例。

### 6.4 累计 credit 与精确候选损失

固定同一 parent 的 $N$ 个合格 use，平方损失总和的曲率随 $N$ 增长。把每项信用直接求和、保持原步长，不保证下降；原两个 nearest-ties-even 阶段也不能合并。已核实的连续反例与定点反例均保留。

令参数 $k_q,k'_q\in4\mathbb Z$，实际 direct writer 输出为整数 $m_q=k_q/4,\ m'_q=k'_q/4$；$m_q$ 与目标 $y_{i,q}$ 无须是四的倍数。对同一固定 use 集合，定义损失总和 $F=\sum_i((m_q-y_{i,q})/Q)^2$。新 HIA 核精确返回

$$Q^2\Delta F=(m'_q-m_q)\left[N(m'_q+m_q)-2\sum_i y_{i,q}\right].$$

它完成实际 B3 构建、独立机器码检查及 14 次原生数值资格。新增Core A将真实owner前缀和完整head decoder接入，Caller B又实际消费一次历史N=1前缀，得到ΔQ48=−532575944704；独立原件检查重算一致。该人工outcome的固定集合损失从1/64降为225/16384，候选采用仍为0。训练代理改善还需独立未来任务检验。

## 7. 实验结果与成本怎样解读

当前最有价值的结论包括机制验证、失败与反例：

- 新Core A完整600通过/1 ignored；Caller B完整197通过/2 ignored，另一次真实前缀native及150文件独立原件检查通过。A/B final分别经完整源码差分静审，fix/fmt后未重测；Clippy成功仍有warning。不同阶段测试不相加为一次全仓资格。

- 相同训练信息下补强 Gaussian/Uniform 对照后，早期 belief 优势消失；部分尺度混合增加成本却没有优势。
- 已有 HCSN 例子为 $81.33\pm1.01\%$，同条件 reservoir 为 $86.17\pm1.22\%$；只能在原实验条件下比较，不能据此宣布新神经元整体优越或无效。
- A1 人工 bias 修改改善 label1、恶化 label0；它证明参数真实进入消费者，不能充当学习收益。
- 正式两代 V4 以 exit1 结束：88/112 代闭合，55 REJECT、16 NO_UPDATE、17 FAILED_NO_CANDIDATE、0 ACCEPT，未来 E 未释放，其余24代未闭合。它没有完成预定七方法、八种子、两代研究，未闭合阶段不能补成成功或零成本。
- 增量成本 V2 对原 8,052 条聚合记录完成 94 个边界的全字段比较及 12 组异常检查。原失败和 INCOMPLETE 保持；这证明固定聚合的语义一致，未证明 live 接线或提速。
- tokenizer 的 14 次真实调用 burst 为 3.258258953 秒，两个宿主校验阶段占 93.5781%。核执行很快并不能抵消频繁启动、加载和字节核对的成本。

tokenizer 的现有三文件路径绑定没有提供不可变内容能力，不能直接删 hash 或改用 mtime 缓存。合理方向是构造真正由原调用持有、不可被原写句柄或 mapping 修改的内容对象，让子进程消费相同对象；Python 运行时闭包另行处理。该优化尚未实施，不能登记提速。

每个结果的计数只属于各自原作业。Rust 测试、native 案例、代际闭合和独立任务样本不是同一单位；内核、child、宿主的嵌套耗时不能相加。

## 8. 怎样把“学习”推进到可识别的 RSI

令 $M$ 是被改进系统，$I$ 是改进器。固定 $I$ 训练出更好的 $M$ 是学习。递归增强还要观察 $I_g$ 通过自身机制实际产生 $I_{g+1}$，并使后者在相同预算下更善于改进未来系统。

对每个未来任务批次 $b$，从相同克隆 $M_b$、相同合法信息与资源预算 $B$ 出发，比较

$$G(I,M_b,B)=Q(M'_{I,b})-Q(M_b),$$

$$D_{g,b}=G(I_g,M_b,B)-G(I_0,M_b,B).$$

保留四个对照：冻结原改进器 $I_0$、标准再训练、同预算 archive 搜索、新改进器 $I_g$。后代谱系、失败提案、评估、恢复、表示提取及 orchestration 均计费。训练/提案、选择、停止条件和最终 E 分开；多 seed 的完整 meta-run 是统计聚类单位，不能把同一 run 里的数百个 target 当独立重复。

先取得实际 $I_0\to I_1\to I_2$ 的有限多代证据，并报告迁移、新任务收益、遗忘与成本分布。两代成功也不是无限增长保证。若元改进主要由外部 GPT 人工编写和挑选，所得补丁属于外部研发，不能算 Hepta 的自主 RSI。

## 9. 下一阶段按依赖推进

| 次序 | 具体开发 | 完成出口 |
|---|---|---|
| 已完成片段 | 精确损失核接真实 retained accepted-prefix、完整 head decoder；一次N=1实际调用 | 原前缀、候选、native返回与独立整数差值一致；旧owner和参数树未变，0采用；A/B源已推 |
| 2 | 成本增量审核接入 live fsync 路径，验证冷进入和终态全量检查 | 正常/失败/unknown 与 full auditor 等价；完整实际成本，原期限保持 |
| 3 | 修复 BVLS 字段接口及live成本后，另冻原固定表示/25参数两代协议；可与新七谱系接线并行 | 全56单元/112代有原终态；E按原规则释放，所有失败计入比较；不等待新PERC/PRED/ACT |
| 4 | 在同一 owner 上形成 MEM→PRED→CTRL/ACT→后果→LEARN 连续 macro-step | 新参数被下一代真实 Reader 消费，迟到信用落在原版本，独立进程恢复后不重发 |
| 5 | 加入受控表示学习、局部规则与组织分化 | 强基线、四臂结构比较、预算匹配及未来任务增益 |
| 6 | 让改进器本身进入受约束版本谱系 | 自主生成后代改进器，配对比较其改进能力，满足预先定义的可复核条件 |

原有产品骨架可以支持这些步骤。重构的优先级由真实消费者、成本与任务收益决定；增加细胞种类、扩大 HIA opcode 列表和长期运行本身不能替代这些出口。

## 10. 交付入口与审计覆盖

- [研究与持续实现 PR #8781](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8781)
- [基础产品修复 PR #8792](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8792)
- [MEM 参数与消费者 draft PR #8795](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8795)
- [HIA tokenizer 修复 draft PR #8796](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8796)
- [HIA tokenizer 分段诊断 draft PR #8797](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8797)
- [HIA_SEVEN_LINEAGE_IMPLEMENTATION_PLAN_ZH.md](HIA_SEVEN_LINEAGE_IMPLEMENTATION_PLAN_ZH.md)
- [真实保留前缀与tested/final源映射](mem_conditional_credit_v1/accepted_prefix_public_v1/)
- [精确损失数值源与派生结果](mem_conditional_credit_v1/exact_loss_public_v1/)
- [S1 原聚合回放源码与派生结果](learn_cost_prefix_s1_public_v2/)
- [完整结构审计](AUDIT_ZH.md)与[分阶段执行记录](EXECUTION_EVIDENCE_ZH.md)

本轮全仓结构盘点的初始主线为 18,174 路径，深入审阅七谱系、HIA、owner、参数读取、学习采用与相关 CI。5,878 历史 heads 和分支清单用于范围、版本与重叠分析，没有据此宣称逐行读完所有历史内容。正式环境、默认部署及未完成的平台门按各自原提交独立验收。

原科学执行、异常与资源记录保留其原身份，公开文件只含相应源码和派生摘要；不以当前无法重新取得的历史路径伪造原件。研究与产品分支已分别推送；draft PR 不是已合并主线或默认生产部署。
