# 去中心化 Cell 持续学习：当前源码审计、方法与实验

日期：2026-12-27。本文是现有总体开发计划下的专题审计与实现记录，不建立第二份项目总计划。复现入口为 [本目录 README](README.md)、[实验协议](PROTOCOL.md)、[原生读出编译器](../../codex-rs/hepta-neuron/HEAD_RIDGE.md)。文中区分本次执行、既有研究回读与尚待检验的设计。

## 1. 结论与本次实质推进

可以建立“用户照常使用已授权接入的 Agent，同时本地 Cell 从可见轨迹持续学习”的系统。较稳妥的结构是共同表示契约下的专长 Cell、稀疏路由和版本化模型发布；训练、未来任务评估、实际模型消费以及结算各有独立事实。用户增长带来的有效新任务、新反馈和可用算力有机会提高系统能力，但用户数、Cell 数和已执行算力都不是能力增益的充分条件。把现有模型的所有长处无损压入新基础模型，也没有现成理论保证。

本次在真实 `hepta-neuron` crate 增加固定表示的岭回归求解、Q24 `CellHeadV1` 编译及共享查询批次；在 Chain 连接原先分离的 owned-cost 和完整 paired-performance 读回。公开任务实测覆盖精确分片聚合、同目标优化器、四台实际设备、有限残差 Circuit、逐簇在线 RLS、HCSN 同优化器的两种求导方向，以及实际训练 head 的原 owner／冷加载／FinalUse 消费。相应源码、全部失败对照、协议和运行证据均已整理；这些局部环节的闭合不等于基础模型目标已经完成。

对“权重编辑能否取代 BP”，答案按层次区分：固定表示的线性读出、可解的局部二次块可以直接求解而不反传；表示学习、长程信用分配、路由和组织共同学习还需独立算法与实验。把传统优化器的迭代移入编辑目标构造，不能算消除了训练成本。

## 2. 审计版本与范围

| 对象 | 固定审计版本 | 本次观察 |
|---|---|---|
| Hepta 主线 | `0629f1bed38265c4c9adeb2f5a62d3af7efe4b1e` | 21,240 tracked paths；其中 `codex-rs` 10,423、`research` 7,828、`tools` 1,222；远端 heads 5,915 |
| Hepta 主线执行期复核 | `67eb35aecc0f6878160b84f378fb83bc7749bbf7` | 21,300 paths；61 项 HCSN research/tools 变化，本次分支已正常合并 |
| Hepta 主线交付复核 | `0de78184cdf6892155b0ca6e9b15789409c3c99c` | 21,357 paths；另 64 项 HCSN 路径变化，无 Rust／build 变化，已正常合并 |
| 最新相关 Cell routing 研究 | `e828ef331cb7d99a1d19146be0e1f9329294f345` | `research/cell-routing-transfer-20261226-528c`；多教师、MASSIVE、四机、路由与直接编辑／BP 对照 |
| Cell system 首轮相关快照 | `fb4f2d505a8c58edb96bdec8c684ca86bce675c2` | `research/cell-system-20261226-3aaa`；Cell 系统审计、HIA 原生整数核与 mutation policy binding |
| Cell system 执行期复核 | `49252e9003648c8d6923136d78770a603a5b11d5` | 新 ordered head bank、Objective handoff、T3、Q32 refinement 与真实 consumer，详见 2.3 |
| Chain 主线 | `660e56ddb933c9a30740599d86ea932d07dc6f5e` | 41,872 tracked paths；远端 heads 434 |
| Chain 现有整合候选 | `66585be5b018df47fcc005ea9cb9ef544dd3e88d` | 42,515 paths；26 packages、39 procedures；本次修复在此延续 |

完整 Hepta 树与 heads 元数据在 [inventory](inventory/snapshot.json)。本次对完整目录和分支名做了盘点，对相关最新候选及学习、路由、owner、评估、会计和发布源进行了语义审阅。没有把路径盘点等同于逐篇读完数万历史文件，也没有把 5,915 个分支逐一证明为可删除。仓库正在并行变化，上述版本构成本报告的可复现观察边界。

### 2.1 Hepta：可复用的实现已经很多

| 层 | 当前真实实现 | 离目标仍差什么 |
|---|---|---|
| Cell 运行与更新 | `prepare_cell_step`、`infer_cell`、`decide_cell`、`commit_cell_step`、`propose_cell_update` 已导出；更新候选不可变 | 来自真实使用的持续数据、收益评估和生产 owner 的完整采用 |
| 统计量契约 | `HeadLearningContractV1`／`HeadStatisticsV1` 精确 Q48 矩、样本去重、action 显式重排、版本与表示绑定 | 本次补齐 native ridge 数值编译；远端统计提交的实际授权与生产 admission 仍需连接 |
| 权重编辑 | 仿射最小范数编辑、二次重正交化 QR、保留条件、秩与残差检查 | 一般非线性表示更新及跨层信用分配 |
| Circuit | native router 实际执行、margin／uncertainty abstention、选定子 Cell；V2 typed ports、持久执行和 bounded feedback | 自动拓扑搜索产生额外净收益，以及负载变化下的稳定路由 |
| Organ | 初始化／运行／fallback 图、SCC feedback profile，含 delay、jitter、queue、gain | 外部稳定性论证和真实反馈系统的验证 |
| 时序学习 | action／feedback 对齐、未来信息截止、eligibility 与 shuffled／scalar 对照；四种时间尺度 | 独立 owner attested 的反馈事实、深层时序任务效果 |
| 多模态 | bounded Q24 affine projector 与 missing-modality mask | 训练好的统一多模态表示及跨模态泛化 |
| 版本消费 | 既有 artifact owner 保存、冷加载、FinalUse fence 内实际 native forward qualification | 生产 issuer、受保护 clock／durable frontier、当前训练数据与未来评估的采用闭环 |

`docs/STATUS.md` 的大量 L0/N0 保守状态是静态能力政策，不能直接解释为这些源码不存在。反过来，类型、路由和结构验证存在，也不能解释为学习收益和生产部署已成立。本次修正了 `NEURAL_BIOMIMICRY_SPEC.md` 仍称已导出 Cell 方法“不存在”的文档漂移。

### 2.2 Chain：拥有评估和核算组件，尚未组成生产网络

当前整合候选的 M00–M17 模块均没有注册的 ordinary product entrypoints，`product_integrated`、`independent_accepted` 仍为 false。共识配置保留 `runtime_implemented`、`work_profile_qualified`、`public_testnet_ready`、`release_ready` 和生产激活 false。与此同时，完整 Cell 存储／传输、HEPLCP02/03 迭代读回、checkpoint／first-use 关联、NoUpdate、服务费与学习收益分账、owned CPU cost、paired rows 和 cluster-level sequential evaluation 均有真实实现。

本次发现 `owned_circuit_result` 的两臂总行数相等检查不能确保每臂恰好覆盖原任务。例如原应为 2+2 行，3+1 也满足总数。完整 `paired_performance` 已能拒绝这类错误，但原调用点只有测试。本次新增可运行组合 CLI，要求原 owned v3 检查与完整 paired reader 同时成功，并检查读取前后保留文件／源码／测量清单一致。它仍需要静止的 job 目录，前后哈希比较不等于原子文件系统快照，报告明确 `atomic_read_snapshot_verified=false`。详见 [Chain 审计](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/fix/chain-owned-paired-readback-v12-20261227/docs/audit/CELL_TRAJECTORY_CIRCUIT_AUDIT_20261227.md)。

### 2.3 执行期间再次核对的新提交

交付前再次读取远端 refs：Hepta main 已到 `67eb35aecc0f6878160b84f378fb83bc7749bbf7`，共 21,300 paths；相对首轮基线的 61 项变化全部位于 HCSN research/tools，未改变 `codex-rs` 或本次 native 接口。Cell-system 候选已到 `49252e9003648c8d6923136d78770a603a5b11d5`，有 124 项路径变化。Chain main 与选定整合候选仍为表中版本。完整差异名单保存于 [latest_delta.json](inventory/latest_delta.json)。

新增候选值得计入进度：ordered sequence-reader head bank 可在同一 admitted sequence 上绑定 2–32 个数值 head，保留顺序、源码、执行体、预算及 FinalUse 绑定；其已有回执报告 worker 184 项通过。ObjectiveStart 的真实材料经 AuthBus、RunStart WAL 和 current trust 之后传递到 provider，已有 269 项 Agentd library 测试记录。这些是读取已有固定提交记录，未冒充本次重跑；numerical head 数量不等于已实现同样数量的认知职责，观察型 provider 仍返回未就绪。

HCSN 新增固定维度长时序方法：2 个外部输入维度、6 个共享控制参数，其中 4 个可编辑，64 步与 128 个残差；通过解析前向敏感度、阻尼 Gauss–Newton 和真实自由重放，8 次接受更新将平方损失从 4.115007701 降到 0.629692798，保留的零输入轨迹观测漂移为零。它消除了早先单纯依赖随时间增长的 one-hot 方向这一限制，范围仍是受控小参数合成系统。这是不用反向 sweep 的梯度优化，不能标成 gradient-free 或一般深层 BP 替代。

对最新 Cell-system 的专项复核还确认三项进展。T3 在 32 个受控任务中完成 128 次拟合、8,192 次更新和 16,384 次真 Q32 调用，精确伴随相对对角 eligibility 为 30 胜、2 负；但它仍使用完整反向时间伴随，HIA 执行的是宿主先算出的梯度乘法和 clamp。固定 `q32_mul` 导出的全 128 输入位返回／abort 一致性已有模型内证明；同一原始结果明确全 384 输入位 `plasticity_delta`、整个 ELF、检查器形式化健全性与执行授权尚未因此成立。真 HIA 服务 consumer 已有六次精确返回、两次预期 trap、release 和释放后拒绝的实际回执；其 `profile_binding_verified`、`learning` 和 `product_owner_adoption` 仍为 false。

本次独立复算 T3 原始行的均值及 consumer 八组整数调用，与保留结果吻合；没有把历史云训练或 SMT 查询写成本次重跑。详细计时边界、模型假设、来源和未闭合条件见 [latest_cell_system_review.md](latest_cell_system_review.md)。

最后一次交付复核读取主线 `0de78184cdf6892155b0ca6e9b15789409c3c99c`，截至纽约时间 2026-12-27 05:20 的已读快照为 21,357 paths。新增 64 项仍全部位于 HCSN research/tools，没有改动本次 Rust 源码或构建接口；已正常合并，具体清单见 [final_main_delta.json](inventory/final_main_delta.json)。本次另外实读新原目标几何下界、可达新目标、两种 Pareto 方法，以及独立的原 pullback 成本对照。其结果与本次两轮对照分别保留，不把并行研究冒称为本次重跑，详见 6.10。

依据：[ordered head bank](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49252e9003648c8d6923136d78770a603a5b11d5/research/cell_system_audit_20261226/ordered_head_bank/README.md)、[Objective handoff](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49252e9003648c8d6923136d78770a603a5b11d5/research/cell_system_audit_20261226/objective_canonical_handoff/REVIEW_HANDOFF.md)、[HCSN forward tangent](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67eb35aecc0f6878160b84f378fb83bc7749bbf7/tools/hcsn/forward_tangent_edit_20261227/THEORY.md)。

## 3. 系统如何从用户轨迹生长

### 3.1 接入单位与训练事实

接入点应放在用户授权的可见事件流：输入、可见答复、工具名称与结构化参数、工具返回、环境状态版本、人工修正和任务结果。教师的隐藏推理或内部激活不能作为默认可获得的数据。Exporter 需要冻结来源、允许用途、撤回边界、任务／episode 身份与版本；同一次任务被多个模型、语言转述或重放观察到，不能重复算独立贡献。

一个可学习样本至少关联 `episode_id / task_id / source_version / observed_state / action / next_state / outcome / encoder_version / permission_scope`。仅模仿“模型写了什么”容易继承错误；工具 schema 正确、参数有效、环境执行结果和未来任务价值是不同目标。先从可复核的局部工具选择和参数修复做起，再扩到长任务。离线重放先隔离副作用，真实运行仍沿既有 action owner、预算和 FinalUse 路径。

轨迹先留在贡献者设备，转成冻结表示和可验证目标后进入 Cell 候选队列。统计量分享减少某些数据移动，但并不自动隐藏原数据；小分片的矩同样可能泄露信息。需要额外隐私条件时，应集成成熟方案与访问控制，不能把哈希或“只发统计量”当作隐私证明。

### 3.2 快慢两条学习路径

**快路径**处理当前表示已经能表达的变化：局部读出、价值／风险估计、可解算子的系数与低秩残差；使用 ridge、RLS 或带保留约束的闭式编辑。每次编辑产生带源版本的候选，接受与否取决于未来任务和成本，发布失败不改现有在线 head。

**慢路径**处理表示缺失和结构变化：新模态、新工具、未见状态、深层时序反馈，以及专家／路由共适应。它可以使用蒸馏、局部目标、信用分配和已有分布式优化；是否需要 BP 取决于具体算子与目标，不能由“神经算子”四字推出闭式可训练。快路径产生的失败簇和残差可以成为慢路径的定向训练请求。

当某一 Cell 的残差持续聚集在可观察子域，系统才有依据分化新 Cell。让十倍数量的 Cell 反复看到相同 114 个样本，只增加副本或并行度，不增加监督信息。多个用户的有效新任务、互补覆盖和反馈才可能改善泛化；还需扣除噪声、偏差、重复与协调成本。

### 3.3 Circuit 与组织的形成规则

Cell 对外暴露 typed input/output、统一单位、版本、可用范围、拒答条件和成本。共享 latent 消息只有在 encoder、normalization、坐标基与单位一致时才能直接交换；否则使用可验证 adapter 或结构化任务消息。每个 Cell 维护少量候选邻居，采用 top-k 路由、局部缓存、背压、deadline 和明确 fallback。反馈环使用既有 SCC profile 的延迟、增益和队列约束；仅声明这些字段不会自动得到动力学稳定性。

边和组织应由**新增条件价值**驱动：在已有 Circuit 之上加入一个 Cell，是否解决了原本会失败的任务，代价是多少？评价包括同预算固定图、随机图、打乱消息对应关系和移除候选边。一个高分 Cell 未必是好邻居；它可能与现有节点完全重复，增加通信和排队却不改变答案。器官可以表现为稳定协作、共同服务某类任务的子图，不必事先按生物器官数量硬编码。

NDU 保持现有 System／Domain／Agent／Episode 主体层级。Cell 是执行与学习单元，不另造一个与全局 NDU 冲突的效用主体。局部竞价可以近似边的机会成本，但只有可归于全局目标的改善才应被采用；互相转移成本、抢占容量、旧任务退化都要计入。

## 4. 可证明的无 BP 子问题与边界

### 4.1 精确合并不是平均参数

固定共享表示，令 $z_s=[\phi(x_s),1]$，$W_0$ 为冻结先验，$\lambda>0$。本次实现的目标为

$$L(W)=\sum_s\|y_s-Wz_s\|_2^2+\lambda\|W-W_0\|_F^2.$$

每个分片只累加未正则化矩 $G_i=\sum z_sz_s^\top$、$H_i=\sum y_sz_s^\top$。全局唯一最优解满足

$$W^*\left(\sum_i G_i+\lambda I\right)=\sum_i H_i+\lambda W_0.$$

求导得 $\nabla L=2[W(G+\lambda I)-(H+\lambda W_0)]$；$G$ 半正定且 $\lambda I$ 正定，故目标严格凸、解唯一。矩的加法可交换、可结合，因此相同样本集合、相同表示与目标的任意分片在精确算术下给出同一解。先验只能全局加一次；样本重复、坐标不同或单位不同会破坏前提。

一维、无 bias 的反例：两条 $(x,y)$ 分别为 $(1,1)$ 和 $(3,3)$，零先验、$\lambda=1$。两个局部解为 $1/2$ 和 $9/10$，平均为 $0.7$；全局解是 $10/11$。即使把正则强度按分片样本数分配，参数平均也一般不等于全局解，因为矩阵求逆是非线性的。本次真实任务保留两种负对照。

Q24 样本的 Q48 矩在受限尺寸和幅度下用 `i128` 精确累加。转换 binary64 后，本次求解器先缩放再 Cholesky 求解，检查 pivot 与正规方程残差；数值拒绝保留原 head。参数越出原生允许区间时拒绝，不用截断伪装原目标最优解。它只改 action rows，原 value、uncertainty、abstention 和版本发布职责不被训练接口接管。

### 4.2 在线更新与成本

在先验固定、无遗忘、单位样本权重条件下，令 $P=(G+\lambda I)^{-1}$。新样本 $(z,y)$ 的 RLS 更新为

$$k=\frac{Pz}{1+z^\top Pz},\quad W'=W+(y-Wz)k^\top,\quad P'=P-\frac{Pzz^\top P}{1+z^\top Pz}.$$

这是同一二次目标的解析增量，不需要反向传播。它需要 $O(d^2+md)$ 的更新和 $O(d^2)$ 缓存，单次 SGD 的读出更新可为 $O(md)$；因此免 BP 并不推出任意维度、任意样本数都更快。遗忘因子会改变先验与历史权重，不能仍声称求的是原累计目标。样本撤回需要保留可扣除贡献并检查 downdate 后的可解性，跨版本累积不能忽略语义漂移。

从头构造 Gram 的成本为 $O(nd^2+nmd)$，分解约 $O(d^3+md^2)$；用 $n\ll d$ 的对偶解、结构化矩或稀疏近似时，要重新记录代价与误差。比较 BP 必须给双方相同冻结特征、缓存、样本、质量门槛和调参预算。缓存 inverse 只给编辑法会人为放大优势。

### 4.3 输出量化与表示瓶颈

对 $d$ 个满足 $|\phi_j|\le8$ 的特征，参数就近量化及原生最后向零截断相对连续候选的单 action 输出误差可由

$$\epsilon_q=\frac{8d+1}{2\cdot2^{24}}+\frac1{2^{24}}$$

控制。若连续前两名间隔大于 $2\epsilon_q$，成功执行时量化不会翻转最优 action。它不是泛化、完整求解误差或输出永不越界的保证。

表示瓶颈有直接反例：$x$ 等概率为 $-1,+1$、目标 $y=x$，但共享表示恒为 $\phi(x)=1$。任意仅依赖该表示的预测器，其平方风险至少为 1。复制更多 Cell、在丢失信息的相同表示上精确编辑、把教师答案平均，都不能恢复输入中已被丢弃的区别。需要更新表示或引入新的可观测信息。

### 4.4 从残差决定新增 Circuit 边

设旧 Circuit 的输出 $f_0$ 冻结，训练残差矩阵 $R=[y_s-f_0(x_s)]$，候选 Cell 的可观察消息为 $H=[h(x_s)]$。仅学习新增边的读出 $B$，目标

$$\min_B\ \|R-BH\|_F^2+\lambda\|B\|_F^2.$$

令 $A=HH^\top+\lambda I$，则 $B^*=RH^\top A^{-1}$。配方得到

$$L(0)-L(B^*)=\operatorname{tr}(RH^\top A^{-1}HR^\top)\ge0.$$

这个量给出可精确计算的**训练目标**改善，可用于候选边的提名。网络通信、执行开销、其他任务退化以及未来分布都不在该恒等式内；把它当作未来净收益会产生系统性过拟合。

若需要保持一组冻结锚点消息 $H_A$ 的输出不变，约束为 $BH_A=0$。取 $Z$ 的列为空间 $\ker(H_A^\top)$ 的一组正交基，则所有可行 $B$ 均可写为 $UZ^\top$。用 $T=Z^\top H$ 得

$$U^*=RT^\top(TT^\top+\lambda I)^{-1},\qquad B^*=U^*Z^\top.$$

证明来自上述参数化与 $\|UZ^\top\|_F=\|U\|_F$，归结为同一严格凸子问题。如果锚点张成整个消息空间，则 $Z$ 没有列，唯一允许更新是零。保留全部既有行为与任意新增能力不能同时无条件实现。锚点仅保证被约束的有限点，不保证邻域或全分布；数值实现还需检查 rank、残差和量化后的保留误差。

若全部 Cell 都是同一 $\phi$ 的线性映射，而边仍是线性的，组合输出可合并为单个线性映射；增加这些边没有扩大函数类，只改变参数化与正则。非线性门、不同可观测信息或有状态动态才可能扩大可表达行为，仍必须用同预算基线检验。新增 Circuit 实验据此预先固定候选集，不把“图变复杂”当作新能力。

### 4.5 有限改进与自组织的条件

对固定任务分布、固定成本定义和有限候选图集合，设全局目标 $V(G)$ 有上界；每次只接受真实改善至少 $\epsilon>0$ 的结构变更，则接受次数不超过 $[V_{\max}-V(G_0)]/\epsilon$。这是势函数的直接望远镜求和结论，支持带全局评估和成本的稀疏增边／剪枝。

各节点只提高自己的局部得分不满足这个前提：一条边可能抢占别人容量，改变输入分布、引入排队或损害旧任务。用户和任务持续变化、Cell 参数也在更新时，$V$ 不是固定函数，上述有限停止结论不再适用。需要带新评估的滚动控制，不能宣称一般自组织必然收敛到最优组织。

有效信息量也有简单的定量边界。假设 $K$ 个独立任务簇、每簇 $m$ 条观测，观测方差均为 $\sigma^2$、簇内任意两条的相关系数均为 $\rho$，则展开协方差之和得到 $\operatorname{Var}(\bar X)=\sigma^2[1+(m-1)\rho]/(Km)$。当 $1+(m-1)\rho>0$ 时，对应独立样本等效数量为 $n_{\rm eff}=Km/[1+(m-1)\rho]$。在 $\rho=1$ 时，复制到任意多 Cell 仍只有 $K$ 个等效观测。这是显式等相关假设下的计算，不是对本次数据估计了一个相关系数。

### 4.6 多教师不等于最佳教师的并集

对同一状态，以非负、归一化权重 $\alpha_j\geq0,\ \sum_j\alpha_j=1$ 最小化各教师分布的加权交叉熵，其无限容量最优学生分布为 $q^*=\sum_j\alpha_j p_j$。若使用未归一化的非负权重，则须再除以权重总和。它是混合分布，并非逐任务知道哪个教师正确的 oracle。教师相互矛盾、答案不可执行或缺少恢复轨迹时，平均模仿可以变差。

对只在教师轨迹出现过的状态做行为克隆，也不能决定学生偏离后如何恢复。两种环境可以在已观察轨迹上完全一致，在学生新访问状态要求相反动作；这时现有数据无法区分它们。必须增加学生 rollout、独立反馈或教师纠正，再验证持续学习效果。DAgger 的经典结论正是此类分布偏移的依据之一。

### 4.7 非线性算子也有不用反向 sweep 的局部路线

对可微的 Cell 转移 $s_t=F(s_{t-1},u_t)$、共享参数控制 $u_t=u_t(\theta)$，前向敏感度满足 $S_t=A_tS_{t-1}+B_tD_t$，其中 $A_t=\partial_sF$、$B_t=\partial_uF$、$D_t=\partial_\theta u_t$。对隐式算子，需要根的唯一性与非退化导数；若特征也依赖状态或参数，其额外导数不能省略。HCSN 最新方法已对一个明确离散算子实现这一过程。

令 $e$ 为完整自由轨迹的输出残差，$J$ 为上述敏感度组成的 Jacobian，$Z$ 为保留约束的正交零空间。求

$$\delta=\arg\min_d\|e+JZd\|^2+\lambda\|d\|^2,\qquad\Delta\theta=Z\delta.$$

以 $g=Z^\top J^\top e$ 记缩减梯度，正规方程给出

$$2g^\top\delta=-2\bigl(\|JZ\delta\|^2+\lambda\|\delta\|^2\bigr)<0\quad(g\ne0).$$

在光滑性、实际数值精度与足够小步长条件下这是下降方向；实现仍需用原始初态和候选共享参数做真实重放。该路线既可修改非线性动力学参数，也不需要 BPTT 的反向 sweep。但敏感度列数随参数数目增长，不能从六个参数的结果推出十亿权重的成本优势。本次另按固定协议比较这一合成系统的 forward-GN 与显式 reverse-sweep 基线，结果须按同质量与完整工作量读取。

### 4.8 有条件地综合多个教师的长处

可以给出比“用户更多就自动更强”更具体的充分条件。先在训练数据上拟合有限个候选路由／Circuit，随后冻结集合 $\mathcal G$；用与这些训练独立的 $n$ 个未来任务簇评价。设每个候选的任务损失与归一化成本之和，即本节 $L$ 对应的单任务净损失，按预先固定的共同尺度整体落在 $[0,1]$；任务簇独立同分布，且每个候选的反事实输出都得到真实、同义的评估。允许同簇不同候选的结果相关。

令 $\widehat g$ 最小化该独立面板的经验损失。对每个冻结候选应用有界变量尾界并对 $|\mathcal G|$ 个候选取并集，以至少 $1-\delta$ 的概率有

$$L(\widehat g)\le\min_{g\in\mathcal G}L(g)+2\sqrt{\frac{\log(2|\mathcal G|/\delta)}{2n}}.$$

证明是：所有候选的经验／真实损失偏差同时不超过根号项时，依次使用 $L(\widehat g)\le\widehat L(\widehat g)+\epsilon\le\widehat L(g^*)+\epsilon\le L(g^*)+2\epsilon$。因此，当观测上下文足够区分教师各自擅长的任务，而且候选路由类包含相应选择器时，可以逼近“按任务选择教师”的损失；候选类不包含该选择器时，只能保证逼近类内最优。

再考虑将路由得到的教师策略 $q_{\widehat g(x)}$ 蒸馏成独立学生 $p$。若在同一评价状态分布上，以自然对数定义的期望 $D_{\rm KL}(q_{\widehat g(x)}\Vert p(\cdot\mid x))\le\kappa$，则对任意落在 $[0,1]$ 的单次动作损失，由总变差控制有界期望差、Pinsker 不等式及 Jensen 不等式，学生的额外动作损失至多 $\sqrt{\kappa/2}$。蒸馏模型的执行成本不能由动作分布总变差控制；比较净目标时还需另加同分布下的真实期望成本差，沿用冻结候选的相同归一化尺度。若成本差来自有限样本测量，则需使用有效上置信界，并把额外失败概率计入总预算。由此得到选择误差、蒸馏误差和真实成本的充分条件。

这是标准集中不等式与策略逼近的组合，没有宣称新发现的学习定理。它明确了实现目标需要什么：可辨识上下文、互补教师、独立反馈、可表达的学生，以及受控计算成本。只有实际调用过一个教师的轨迹，通常没有其他教师的反事实结果；缺失这些评价时不能直接套用上界。候选或成本尺度如果根据这份验证面板反复更改，也不再满足冻结条件。

该结论限定同一状态分布下的单步损失。长任务中学生会改变后续访问状态；要扩展到闭环轨迹，必须控制学生自身状态分布下的误差，或增加 rollout／纠正数据，不能把教师状态上的小蒸馏误差直接当作长任务成功保证。局部闭式编辑可以承担满足其模型假设的拟合子问题，但以上界并未证明一般蒸馏都能免 BP，也没有证明网络会自行找到最优表示。

## 5. Proof-of-useful-work 应该核对什么

计算执行、学习改善和实际消费是不同命题。一个任务可以正确执行、收费服务可以完成，同时本轮没有模型更新；已有 HEPLCP03 NoUpdate 和服务／学习分账应当保留。训练小时数、loss 下降、提交权重数量、同一任务被复制的 Cell 数，都不能直接兑换学习收益。

建议沿现有 owner 接口形成以下顺序：当前任务和样本来源 → 原模型／候选版本 → 在前瞻冻结的任务簇上成对评估 → 完整成本 → 候选发布与冷加载 → 独立下一次真实使用 → 根据既有结算规则记账。链记录版本关系、预算与已核验消费，不放原始私人轨迹，也不承担每次 forward 或矩阵聚合。这里没有把有用学习自动等同于生产共识安全。

### 5.1 相关轨迹、重复试验与净收益

同一请求的多语言版本、同一用户的一串依赖步骤和重放应进入预先定义的 cluster，而不能当作独立样本。净收益同时计算原／新输出的任务损失和新增成本，保留 candidate 输给 parent 的结果。先前研究已经发现仅按每次正边际贡献支付会把最终 8 个任务的改善算成 26 个；有重叠与撤回时，增量贡献不能简单正部相加。

现有 Chain cluster ledger 使用保守的增益下界、可预测赌注与固定混合。写 $Z_g\in[-1,1]$，在条件零假设 $E[Z_g\mid\mathcal F_{g-1}]\le0$ 下，$\eta_g\in[0,1/2]$ 由过去决定，从 $M_0=1$ 开始，则

$$M_g=M_{g-1}(1+\eta_g Z_g)$$

为非负超鞅。固定权重混合仍保持此性质，事后挑最大的一条账户不保持同样保证。以首次达到 $1/\alpha_j$ 作为该候选的拒绝阈值，非负超鞅的最大值不等式给出全时域错误概率至多 $\alpha_j$。候选 $j\ge1$ 分配 $\alpha_j=\alpha/[j(j+1)]$，再对所有候选取并集，总风险不超过 $\alpha$。这些结论依赖前瞻采样、测量区间确实包住实际值、所有尝试归于同一预算 owner 且不能重置漏记；字符串、摘要和本地数据库不能自行证明用户独立、数据真实或成本完整。

本次新组合 reader 补上每一原始任务的两臂覆盖、输出重新评分和 aggregate 对应关系。它输出观察到的差值，仍不直接授权 reward、adoption、settlement 或共识 credit。下一步要把真实 evaluator job 的该读回接到当前 owner，完成真实下次使用和全成本测量。

## 6. 新实验与原有研究分别支持什么

![固定特征学习、Circuit 与完整拟合耗时](figures/cell_learning_results.png)

图中的时间点是实际重复测量，横线为中位数；不同轮次共享环境的波动完整展示。

### 6.1 本次执行：完整 60 类任务的原生接口

数据来自固定研究提交的 MASSIVE 派生缓存：3,504 个实例、63 维冻结特征、60 个 intents。以原训练划分和已核验教师成功示范选出 114 条，四语言非 IID 分片为 37／25／25／27。测试剔除两条已知 train/test 重复，保留 2,318 条。选择成功示范使用公开基准的正确标签；真实在线系统需要可靠结果反馈，不能假设无标签轨迹都已知道正误。缓存编码与教师前向没有在本次重新执行，历史测试面板也不是新隐藏评测。

| 方法 | 同一测试面板正确数／总数 | 含义 |
|---|---:|---|
| 集中 ridge | 530／2,318 | 固定目标的参考解 |
| 四分片 exact moments 后 ridge | 530／2,318 | 矩与集中计算逐整数一致 |
| 调参后 GD | 530／2,318 | 相同数据、目标与预定 objective-gap 门槛 |
| 调参后 Adam | 530／2,318 | 同上，全部调参成本保留 |
| 局部 head 等权／样本数加权平均 | 425／2,318 | 参数平均不是全局解 |
| 按分片样本数分摊先验后再平均 | 413／2,318 | 差异不只是重复正则化造成 |

移除 email／transport 的训练示范后，相应未见语义域得到 0／320。这一结果保留，直接说明零先验读出没有凭空产生未见 action 的能力。

单个 native head 最多 16 个 actions。本实验按平方目标的输出可分性构造 16+16+16+12 四个 head，保留所有 60 类，使用相同特征与统一 score 单位。真实 Rust 的集中／分片共 8 次调用，均对 3,504 个查询执行 `CellHeadV1::evaluate`：全部 Q24 权重与分数逐位一致；与独立整数点积一致；对 binary64 参考参数的最大差为 $2.36\times10^{-16}$，最大 scaled normal-equation residual 为 $4.86\times10^{-17}$。观察到的输出量化误差 $3.11\times10^{-7}$ 小于对应上界 $1.51\times10^{-5}$；argmax 零翻转。完整输出、二进制身份与各阶段耗时在 [native receipts](results/native_summary.json)。

`just test --release -p codex-hepta-neuron --locked` 实际执行 7 个 binaries 中的 329 项测试，329 通过、0 跳过，包含新增 7 项 ridge 测试。`just fmt` 与 scoped `just fix` 也执行；后者对 4 处既有代码提出自动 lint 修改，经基线字节匹配后恢复，未混入本次功能。没有把这称为整个工作区 strict Clippy 已通过。

实际 native 包级测试、计时实验和后续 owner qualification 使用 ai395 上明确指定的 Rust／Cargo 1.99.0。仓库工具链 pin 为 1.96.0；交付前确认该版本已经安装，并用它在新隔离 target 中完成 `--locked --release` 的 library、`head_ridge_fit` 和 `head_ridge_batch` 构建，exit 0、外层耗时 12.185 秒。没有安装工具链、改变默认版本或修改依赖，八个 native 最终源文件仍与原 manifest 匹配。该补充只证明 1.96 编译兼容性，未把 1.99 的测试和计时改写为 1.96 结果，详见 [固定工具链构建回执](native_batch_validation/pinned_toolchain_check.json)。本次没有在 1.96.0 下另跑整套测试，也没有运行整个 Rust workspace、Bazel 测试或全部平台发布门。最终 `just fmt` 再次成功且未改变任何文件，八个 native 源文件在本地、远端和测试 manifest 间身份一致。源代码进入正常 PR 后，受保护 CI 的结果仍须独立读取。

### 6.2 不能只报告求解内核加速

原始参考轮与带 native qualification 的第二轮均保留。共同成本包括本次载入并核验缓存、量化、构造精确矩，仍不包括过去的教师与 encoder 成本。

| 中位耗时 | 第一参考轮：完整固定特征拟合 | 第二轮：同定义完整拟合 |
|---|---:|---:|
| 集中 ridge | 49.872 ms | 105.006 ms |
| 四分片 ridge | 47.430 ms | 107.797 ms |
| GD | 65.421 ms | 152.092 ms |
| Adam | 77.237 ms | 139.059 ms |

两轮共享运行环境存在明显时间波动，不能挑其中最快一轮推导稳定生产速度。第二轮缓存解算 median 为 ridge 0.232 ms、GD 59.317 ms、Adam 51.075 ms；加入共同数据处理后差距大幅收窄。调参和 GD 谱范数准备另有明确成本。objective-gap 监测使用已知参考最优解，是本实验的验证 oracle，不能直接推广为部署优化器的停止方法。

第一阶段四个中央 native 进程合计 aggregation 8.006 ms、fit 1.113 ms、查询 194.501 ms；本地 subprocess wall 391.559 ms、JSON 构造 320.687 ms、解析 54.561 ms，请求 7,628,772 bytes。四个 head 重复传递同样 queries 的开销明显。因此本次继续验证共享查询批次的多 head 入口；其结果另列，旧协议成本仍完整保留。

### 6.3 本次执行：四设备统计量回传

在 `main`、`ai395`、`desktop`、`pocket4` 四个已配置 host 上，实际运行同一标准库 Python worker，接收冻结 Q24 分片，计算 Q48 moments 并传回完整压缩结果。保留回包来自 ARM64 macOS 与三个 Linux 环境。

| Host | 样本数 | worker 聚合时间 | 应用请求／回包 bytes |
|---|---:|---:|---:|
| main | 37 | 16.313 ms | 29,687／42,577 |
| ai395 | 25 | 7.352 ms | 20,494／40,445 |
| desktop | 25 | 26.861 ms | 20,494／40,554 |
| pocket4 | 27 | 10.630 ms | 22,056／40,890 |

所有回包经请求身份、表示契约、完整样本集合、精确矩与独立 NumPy object-integer 计算核对；合并后矩与集中结果完全一致，参数差为 0。重复样本、越界值、boolean 冒充整数、错误维度四个控制均拒绝。复现命令：`python3 research/decentralized_cell_learning/remote_shards.py --verify research/decentralized_cell_learning/results/remote`。

该 transport 是公开数据研究实验，同一操作者拥有这些 host，不等于独立用户。生产 native solver 目前没有直接消费此研究 wire；native 对相同样本的统计契约另有实际验证，不能把两个实验写成一个已部署网络入口。总应用回包 164,466 bytes 大于原分片请求 92,731 bytes，小样本任务没有显示统计量传输的带宽优势。表中不是完整网络吞吐或费用测量，未计 SSH／工具 framing。

### 6.4 既有最新研究的关键结果

以下是对 `e828ef3` 研究文件的回读，未冒充本次重跑：

- 在更晚的六个新语言共 1,194 个实例上，同类保护条件下的直接解完成 568 个，残差 BP 完成 595 个；整体 1,990 个任务分别为 1,012 和 1,042。
- 双方共享相同历史缓存的 30 对在线比较中，BP／直接法时间比中位数约 1.006832，不支持稳定 1.10 倍优势。
- 相同 114 条示范拆成 64 个 Cell，集中解不变；这是相同信息的分片，不是能力增长曲线。
- 四机竞价对 24 个到达顺序形成 12 种稳定图，只有 8 个顺序到达全局 dev 最优。新语言相对同预算随机图的平均改善约 0.344 个任务，旧语言约退化 0.067 个，未通过预声明门槛。
- 既有 native ridge 研究使用局部整数聚合与 host 浮点求解；脚本化教师、同一操作者四机和内存／文件系统恢复不能替代独立用户、通用 agent 和实际支付。

这些结果要求下一阶段提高可学信息和选择质量，并减少真实系统成本。单纯增加 Cell 数不能跨过这些差距。

### 6.5 本次执行：闭式残差 Circuit 的最小增边实验

按 [独立协议](CIRCUIT_PROTOCOL.md)，冻结 base 与四个语言局部读出。候选发送者只在 top-two margin 达到 0.05 时发送 top-action ID 和置信幅度；这是明确的非线性消息变换。接收者在 240 维分块消息上用 ridge 拟合 base 残差；这部分 NumPy 研究解算不在 64-feature native 合同范围内。所有候选仍计算四个本地读出，不宣称节省 forward FLOPs。

开发集仅选图、fallback threshold 和预声明的逻辑消息成本。固定两轮增边，改善至少达到 1／472 才接受；所有 9 次 receiver 拟合、候选和拒绝均保留。最终接受 de-DE 对应的一条边，拒绝第二条；模型、系数、门槛在测试前冻结。完整结果在 [circuit_growth.json](results/circuit_growth.json)。

| 固定后的图 | 测试正确数／2,318 | 平均逻辑消息／query |
|---|---:|---:|
| 无消息 base | 530 | 0 |
| 开发集选择的一条边 | 540 | 0.6415 |
| 四潜在邻居、每 query 最多两条消息 | 543 | 1.7821 |
| 固定 seed=41 的随机两条边 | 540 | 1.2420 |
| 一条边的消息对应关系打乱 | 531 | 保留同一消息分布 |
| dense 消息向量整体打乱 | 534 | 保留同一消息预算 |

这一有限实验表明消息对应关系会影响预测，开发集选择能得到较稀疏的图；但所选图没有超过固定随机图的测试 accuracy，test MSE 从 base 的 0.01839247 略变差到 0.01839655。没有独立隐藏任务、统计显著性或规模曲线，不能据此宣称自组织策略优于已有方法。消息计数是逻辑 traffic，不是物理包、字节或端到端网络延迟；dense 与稀疏图的实际参数覆盖也不同。

首次运行在最后保存 artifact 时发生键重名；仅修复序列化前缀后重跑，所有校准系数和选择身份与第一次完全相同。失败记录保留，未用测试结果更改候选或门槛。

### 6.6 根据实测瓶颈继续完成共享查询批次

第二阶段新增 `head_ridge_batch`，复用既有求解器与 `SharedEncoderOwnerV1::encode_for_cells`。一份查询特征服务四个独立原生 head；每个 head 仍遵守原容量，契约不兼容、重复 Cell ID、越界请求与未知 JSON 字段被拒绝。旧单头入口兼容保留。该阶段包级测试为 **333 项通过、0 跳过、8 binaries**，新增四项 batch 回归覆盖实际编码调用计数及输入边界。随后仅将测试 helper 的 `expect` 改为错误传播，并通过最终 scoped Clippy 编译；生产源码在测试后逐字节未变。该差异与执行顺序均在 validation manifest 中保留，遵守仓库不为格式／lint 修复重复测试的要求。

按独立 [BATCH_PROTOCOL.md](BATCH_PROTOCOL.md) 比较四串行、四并行和一个 batch；两种分片布局各一轮预热、三轮交错测量。所有权重、digest、3,504 个查询的每个 head 分数均与第一阶段完全相同。batch 实际记录 3,504 次 supplied-feature 编码和 14,016 次 head evaluation；旧单头路径的编码次数 14,016 根据其循环计算，没有冒称旧二进制内置计数器。

| 输入布局 | 四进程串行 | 四进程并行 | 一进程共享 batch |
|---|---:|---:|---:|
| 集中样本 | 379.519 ms | 321.410 ms | **208.328 ms** |
| 四个非 IID 分片 | 286.656 ms | 184.660 ms | **164.057 ms** |

这是 JSON 构造、process wall 与 JSON 解析合计的中位数。请求量由约 7.629 MB 降至 2.155 MB，减少约 71.76%；回包仍约 1.304 MB。相对四并行路径，两个布局分别约为 1.54 倍和 1.13 倍速度。完整重复值、原始语义核对与压缩 receipts 在 [batch_comparison.json](results/batch_comparison.json)。

非 IID 布局中，batch 的 process 部分中位数为 95.999 ms，略慢于四并行的 94.865 ms；合计收益主要来自 JSON 构造和解析减少，不能写成 native 求解本身加速。

共同 fixture 准备和额外核验另有计时，历史教师／真实 encoder 不在此次进程输入中。这是缩小重复传输和查询编码成本的工程收益，不是一次真实大模型 forward 快了四倍，也不证明全模型训练取得同样优势。

### 6.7 继续执行：先预测、后反馈的在线解析更新

按 [ONLINE_PROTOCOL.md](ONLINE_PROTOCOL.md)，把 2,318 个历史缓存实例按 232 个 source task 分簇。同一任务全部语言先预测，然后才释放结果和教师提案，避免同簇翻译之间的即时标签泄漏。从原 114 条示范开始，用 RLS 进行更新；五个预声明模拟到达顺序全部保留。

| seed | 冻结初始模型 | 仅接纳验证通过的示范 | 未验证教师多数提案 |
|---|---:|---:|---:|
| 7 | 530 | 522 | 164 |
| 19 | 530 | 526 | 152 |
| 41 | 530 | 538 | 124 |
| 73 | 530 | 507 | 147 |
| 101 | 530 | 504 | 137 |

表中为当前任务反馈释放前的正确数。验证分支新增 423 条正确示范；未验证分支新增 2,318 条提案，其中 2,246 条错误。该缓存的多数提案很弱，不能把这个比例推广为主流 agent 的错误率。即使接纳的示范全对，平均 prequential 正确数仍为 519.4，低于冻结模型的 530；更多示范、精确最优化和越来越好的未来风险是不同结论。

RLS 无 inverse reset、BP 或表示更新，所有周期性 batch 解核验最大系数差为 1.5821e-15。预先指定的 seed 41 最终两个候选经真实 batch binary 编译，全部原生整数输出与独立核算相同。旧 dev 面板上，冻结／验证／未验证分别为 133／168／13 个正确结果（472 项）；该观察不作为新隐藏评估，replay 面板已提供训练反馈，不能再作未见最终测试。

本次完成的是历史公开数据的在线顺序数值回放及最终原生候选核验，没有把模拟顺序当作用户真实时间线，也没有逐事件激活生产版本或发放收益。全部事件、回包、分项成本和四点二秒外层执行回执见 [ONLINE_RESULTS.md](ONLINE_RESULTS.md)。这一结果要求系统保留 outcome 验证、候选评估及 NoUpdate，而不能把“新增轨迹”直接计作正收益。

### 6.8 HCSN：把优化器差异与求导方向分开

第一份独立协议固定相同的 64 步、2 个外部输入维度、6 个存储／4 个可编辑参数、初值、目标和零输入保留轨迹，质量门槛为平方损失不超过 0.63。运行 3 种方法各 5 次，另做 5 组相同初值的完整标量梯度比较。所有有限差分、前向／反向梯度、保留轨迹与独立 step ledger 核验通过。

前向 Gauss–Newton 每次在第 5 次接受更新达到 0.6296943986；相同 L-BFGS／Armijo 分别使用前向或真正反向伴随时，两者都在 32 次接受更新后因无法找到可分辨的自由重放下降而停止，损失约为 1.0240992276，均未达质量门槛。该结果不能把 GN 对失败 L-BFGS 的时间比解释为“去掉 BP 的同质量加速”。首轮相同点的完整标量梯度中位耗时前向 60.37 ms、反向 57.84 ms，也没有给出稳定的前向优势。

为解决这个具体混杂，另行冻结第二份协议，保留首轮结果不变。第二轮双方使用完全相同的原始 `tangent.update`、GN、Armijo 与门槛，只分别通过前向敏感度和显式 128 输出列反向伴随构造完整 Jacobian。两路均实际执行 5 个交错重复，10／10 达标；最终损失仅相差约 2e-16，保留轨迹观测漂移均为零。

| 同一个 GN 优化器 | 前向 Jacobian | 反向 Jacobian |
|---|---:|---:|
| 每次接受更新／训练 rollout | 5／10 | 5／10 |
| 每次训练求根方程评估 | 7,456 | 7,471 |
| 训练 wall 中位数 | 4.495 s | 4.900 s |
| 训练 process CPU 中位数 | 0.976 s | 1.008 s |
| setup、训练与必需重放合计中位数 | 5.000 s | 5.320 s |
| 训练 wall 实测范围 | 2.358–5.786 s | 2.676–5.557 s |

求根次数的小差异来自浮点线性化／更新路径，两个独立工作账均完整。反向组没有偷偷构造前向敏感度：其 forward tangent column 计数为零；每次反向 Jacobian 使用 128 个残差 seed 列，具名数组和传播工作量均单独记录。数组缓冲区记录不等于峰值 RSS。

这轮比较闭合了“小参数 HCSN 同优化器、同质量、真实前向／反向路线”的验证缺口。共享环境的时间区间高度重叠，wall 与 CPU 也存在明显差距，**没有获得足以主张稳定训练加速的结果**。六参数下前向构造完整 Jacobian 可行，不意味着大规模标量损失的反向传播可被普遍淘汰。两轮协议、全部失败、原始工作量与新源码在 [HCSN 对照](hcsn_comparison/README.md)。

### 6.9 实际训练候选接入原 owner、冷加载和 FinalUse

采用本次真实 ridge 输出的第一个 63-feature／16-action 子头，固定四个输入位置，不重新拟合或按效果挑样本。独立 Python caller 从冻结实验声明重新构造 prior、semantic contract 和 numeric head 的 canonical framing，均与原生 receipt 一致。随后复用未经修改的原始 qualification Rust 和真实 workspace crates，实际执行 `prepare → artifact owner → binding 冷加载 → 原独立 test issuer → resume 冷加载 → claim_final_use → with_verified_effect → native forward → registry revalidation`。

原有 fence tests 4／4 通过；另执行 27 次 process qualification。有效路径实际进入 encoder 4 次，四个完整 action／value／uncertainty／abstain 输出逐项一致；16 类拒绝路径全部在 encoder 进入前拒绝。重启重放返回 `AlreadyClaimed`，action 顺序、encoder、generation 和损坏 payload 的检查保持有效。整体 qualification 为 28.778 秒，包含进程与持久化操作，不作为训练速度。

首轮四个原测试曾因 `/tmp` 用户配额耗尽返回 `Unavailable`，诊断的非空写入明确得到 `EDQUOT`。仅修改新 Python caller 使其遵循 task 专用 `TMPDIR` 后重跑；失败与成功之间三个 native binary 的 hash 完全一致，原测试和权限条件没有修改或跳过。失败证据、构建、全部回包和 84 个传回文件身份均保留，私有 runtime 已删除且未进入证据包。

因此，“实际 ridge 数值 head 尚未连接已有保存／冷加载／受限消费路径”已在本次 synthetic-owner qualification 中闭合。生产条件仍按真实范围记录：发布为 Candidate／`DENY_ALL`；研究 artifact 域仍为 `NOW=20`，FinalUse 使用系统时间且没有外部持久 anti-rollback frontier；原 manifest 的训练源码字段指向 probe、数据字段指向 trusted fixture。独立 provenance 补上数值来源，但没有替代生产训练／数据权利 lineage 或独立 Evaluation。原 value／uncertainty 行仍是未训练的模板值。详见 [owner integration 实测](owner_integration/RESULTS.md)。

### 6.10 最新主线：目标可达性、通道取舍与另一项求导对照

主线 `0de78184` 新增研究给出重要诊断。对固定 margin 目标 $m^*$，Risk 的物理可实现值属于区间 $I(m^*)$。令 $\delta$ 为目标 Risk 到此区间的距离；在声明域内、空间 Lipschitz 常数为 $S$ 时，联合误差满足

$$(m-m^*)^2+(P(m,b)-p^*)^2\ge\frac{\delta^2}{1+S^2}.$$

这个界允许预测同时改变 margin，而不是把单个 Risk gap 的平方误当作联合损失下界。保留数值给出 $S=0.1316871451$，原 64 步目标的下界求和约 0.08451644。原八步 GN 损失约 0.62969280；因此该下界识别了部分不可消除误差，却没有证明当前解接近全局最优。数值只是 binary64 对精确实数不等式的求值，没有外向舍入区间保证。[固定目标几何下界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0de78184cdf6892155b0ca6e9b15789409c3c99c/research/hcsn_audit_20261227/TARGET_GEOMETRY_BOUND.md)

随后 feasible-target 实验构造了**新的目标轨迹**，逐时刻物理控制见证的实际自由重放最大误差约 3.33e-16。但原六参数共享仿射控制类的 raw-control range 残差 L2 约 3.4884，不能由逐时刻可达性推断该小控制类也能零误差实现，更不能把新目标损失与旧目标损失作同任务继续优化比较。[Feasible-target 理论与结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0de78184cdf6892155b0ca6e9b15789409c3c99c/tools/hcsn/feasible_target_control_20261227/RESULT.md)

在**同一个新目标**上，三个已保留的八次更新实验为：

| 方法 | Margin SSE | Risk SSE | 总 SSE | 主训练候选重放 |
|---|---:|---:|---:|---:|
| 初始值 | 3.894750 | 0.040424 | 3.935174 | — |
| Aggregate GN | 0.221717 | 0.071342 | 0.293059 | 8 |
| Euclidean Pareto | 3.892693 | 0.035746 | 3.928439 | 61 |
| Common-curvature Pareto | 3.442388 | 0.030167 | 3.472555 | 8 |

Aggregate GN 明显降低总误差，同时恶化 Risk；两个 Pareto 门均保护这两个记录通道，却呈现不同的拟合／工作量取舍。曲率方法使用共同 SPD 度量、Cholesky 白化及真实双通道重放；八次混合系数均为零，实际落在预条件 Risk 梯度端点，不能把它写成已证明内部复杂梯度混合更优。三者的零输入保留漂移均为零；这些单次不同优化器结果没有构成受控速度基准、一般 NDU 或真实任务泛化证明。[Euclidean Pareto](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0de78184cdf6892155b0ca6e9b15789409c3c99c/tools/hcsn/pareto_shared_control_20261227/RESULT.md)；[共同曲率 Pareto](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0de78184cdf6892155b0ca6e9b15789409c3c99c/tools/hcsn/curvature_pareto_control_20261227/RESULT.md)

另一项并行提交使用原始 `MovingImplicit.pullback` 与相同 Step tape，对原固定目标比较完整标量梯度及相同的三次 projected-gradient 更新。五次完整梯度中位数前向 50.269 ms、反向 45.555 ms；三步损失路径数值一致，最终约 2.38324。已有 Step 缓存有利于该反向实现，完整训练样本和共享环境仍不足以作普遍加速判断。这项实验未使用 GN，与本次同 GN／固定质量对照互补，时间窗口与线程设置也不同，不能合并耗时或覆盖任一方失败记录。[独立主线成本对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0de78184cdf6892155b0ca6e9b15789409c3c99c/tools/hcsn/forward_reverse_cost_20261227/README.md)

## 7. 最新公开研究与 HIA 的定位

| 研究 | 对当前任务的支持 | 范围 |
|---|---|---|
| [Test-time regression，JMLR 2026](https://www.jmlr.org/papers/v27/25-0903.html) | 用回归统一关联记忆、attention 与 fast weights，支持局部记忆／读出在线学习 | 内层回归不等于外层表征训练消失 |
| [StableEdit，ICML 2026](https://proceedings.mlr.press/v306/ma26f.html) | value-gradient 稳定化与 ridge whitening 改善连续编辑 | 目标构造与连续编辑条件仍需计成本、做任务验证 |
| [NeuralDB，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/73cadd87a4070ad4d836e9cacac22670-Abstract-Conference.html) | 结构化 key/value 记忆、非线性检索与大量事实更新 | 事实条目编辑不等于同样数量的长任务策略 |
| [MoEEdit，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/da8abfd153886b745278b40b5df0be93-Abstract-Conference.html) | 专家编辑与路由分布互相影响，需按专家处理保留空间与求解 | Cell 更新需与 Circuit 联动评估 |
| [M-ORE，ICML 2026](https://proceedings.mlr.press/v306/li26ji.html) | 模态分离统计、固定低秩编辑子空间与 Sherman–Morrison 递推 | 每次成本不随历史长度增长，仍依赖维数、秩与目标构造 |
| [EGGROLL，ICML 2026](https://proceedings.mlr.press/v306/sarkar26a.html) | 低秩扰动的进化策略；报告整数循环语言模型预训练 | 证明值得研究非 BP 路线；相对朴素 ES 的收益不能写成对 BP 的普遍加速 |
| [Memory Savings at What Cost?，ICML 2026](https://proceedings.mlr.press/v306/panchal26a.html) | 在同内存下比较 BP、checkpointed BP、前向 AD 与零阶方法 | 减少 activation memory 可能增加收敛时间，必须保留强 BP 基线 |
| [AlphaEdit 原实现](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py) | 可查阅实际编辑目标构造 | `Adam([delta])` 与 `loss.backward()` 表明该步骤仍有反传 |
| [Decoupled DiLoCo，2026](https://deepmind.google/blog/decoupled-diloco/) 与 [Streaming DiLoCo／MaxText，2026](https://developers.googleblog.com/distributed-llm-training-across-metros-streaming-diloco-in-maxtext/) | 异步训练岛、跨地域通信与训练解耦 | 仍有优化与聚合，不证明任意开放参与者都带来净收益 |
| [Branch-Train-MiX，COLM 2024](https://proceedings.colm.cc/paper_files/paper/2024/hash/91c92f3ba9fbdf945ad92b6b97f404b3-Abstract-Conference.html) | 共同种子的并行专家训练再组合为 MoE | 路由与整合有额外成本，专家数不是质量保证 |
| [DAgger，AISTATS 2011](https://proceedings.mlr.press/v15/ross11a.html) | 覆盖学生自己诱导的状态分布 | 教师顺利完成的轨迹不足以覆盖纠错与恢复 |

HIA 适合已经有明确语义的高频路径：Q24/Q48 聚合、Cell heads 批量执行、稀疏路由、状态更新、边界与预算检查、版本化 ABI。它应让学习者产生的数值计划在受控本机高效执行，并使回放与原生路径一致。

相关研究分支已有原生整数核、拒绝／trap 和不同机器运行记录。但部分浮点求解、表示计算和 host admission 仍在宿主侧。要证明加速，必须在相同输入、质量、错误边界和资源下比较 HIA 与已有 native 路径，包含编译、数据移动、编码和评估成本。矩阵求解器改用 HIA，不会改变目标是否有解析解、数据是否足够或全网能否学会新表示。

本次采用现有真实 Rust Cell 接口补数学与运行链缺口；后续可把已通过独立参考的聚合／head kernel 作为 HIA machine plan 的明确目标，保留当前参考和同义负例作为迁移边界。

## 8. 从当前代码到原目标的验收顺序

不以文件数、测试数或历史分支数量计算一个虚假的项目完成百分比。当前进度是：Cell 数值与运行原语较完整，若干受控闭环已有研究执行，生产独立参与与基础模型层仍有关键缺口。

| 工作 | 本次状态 | 下一项可验收结果 |
|---|---|---|
| 固定表示下分片 ridge → 原生 head | 已实现，包测试与真实任务通过 | 接入实际当前 dataset/evaluation/selection 与 candidate owner |
| 实际 ridge head → 原 owner／冷加载／FinalUse | 本次 synthetic-owner qualification 已闭合，4 tests／27 processes／16 拒绝 | 生产 issuer、时间与 frontier、完整训练数据 lineage、独立采用事实 |
| 按任务簇先预测后反馈的 RLS | 五种缓存回放与最终原生候选已验证；未稳定优于冻结基线 | 真实在线 outcome、候选采用规则与未来独立任务收益 |
| 非线性 HCSN 的前向／反向训练 | 同 GN、同质量的两路线 10／10 达标；未建立稳定加速 | 更大参数与真实任务下的质量、内存和完整成本 |
| 四设备统计量计算／回传 | 已执行，合并等价；研究 wire | 用现有语义契约实现生产 transport admission 与版本撤回 |
| Circuit 候选边与闭式 residual learner | 已执行最小开发集选图；未胜固定随机图 | 新任务、同预算、独立 episode-cluster 上稳定超过固定／随机基线 |
| owned cost + 完整 paired semantics | 新组合 CLI 与 161 项相关测试通过 | 实际 owned evaluator 生产调用及完整训练／GPU／教师成本 |
| 来源发布 | Chain 正常 v12 checkpoint 与 metadata child 已推送并精确读回，Draft PR #1119 | 受保护合入门禁、生产采用分别验证 |
| 用户可见轨迹 exporter | 源码组件可复用；本次未采集真实在线用户 | 当前可用来源与撤回规则，真实任务／修正／结果形成数据 lineage |
| 多教师能力互补 | 有公开缓存对照，未构成所有大模型能力并集 | 同任务强教师、检索、蒸馏、固定图与学生独立执行比较 |
| 表示与时序信用学习 | 局部方法／受控研究存在 | 未见模态、状态与长程工具任务的可重复改善 |
| 用户／Cell 增长规律 | 相同样本扩副本不变；无独立用户规模律 | 控制总计算、数据质量与重复率后的有效样本增长曲线 |
| 新 foundation model | 未验收 | 自有可加载权重、教师断开后独立运行、跨域跨模态隐藏任务、强基线与全成本 |

第一阶段产品应是范围明确的持续学习系统：从一个可复核工具域的旁路轨迹采集开始，完成快路径学习、candidate 评估、冷加载和下一次授权任务。每个环节的失败都回到原安全版本，保留 NoUpdate。通过后再增加参与者、模态和长任务；组织结构的增加必须带来可测的新任务能力或成本收益。

对增长实验，应分别操纵有效数据量、参与者数、Cell 数和总计算预算。保持数据不变只增加 Cell 测并行与协调开销；保持计算不变增加独立任务测信息增益；增加教师种类测互补与冲突；移除一个贡献者测撤回和脆弱性。这样才能判断所谓自发生长究竟来自新信息、更多算力还是重复计算。

不能从已有材料推导“所有 blocker 已闭合”。独立未来用户、完整训练经济性、自动组织稳定性和基础模型能力需要新的、相应层级的事实，不能由这次数值等价或结构门禁替代。

## 9. 仓库整理与复现入口

本次新研究集中到稳定目录 `research/decentralized_cell_learning/`，入口是 README；固定来源、协议、代码、原始结果、negative controls、运行日志和 inventory 分开存放。没有新增另一份全项目开发计划，也没有把旧研究的失败结果清掉。主线、最新候选与新增实现建立显式引用，避免把历史状态文档当作当前代码能力。

重要复现入口：

- `run_experiment.py`：固定 public fixture、独立整数参考、全部优化器配置、原生 8 调用；原生 binary 必须与 validation manifest 对应。
- `circuit_growth.py`：预声明有限候选、开发集增边／fallback、最终测试结果与打乱控制。
- `remote_shards.py --verify .../results/remote`：读保留远端回包并核对精确合并；`--requests` 可生成相同公开数据请求。
- `native_validation/manifest.json`：工具链、源文件身份、329 项测试、失败／成功日志及格式化范围。
- Chain 的 `dev_circuit_usefulness_readback.py`：真实可调用的组合读回；历史 reader 保持原字节。

5,915 个 Hepta heads 和 434 个 Chain heads 中包含大量未合并工作。删除需逐个判定相对当前目标主线的独有提交、未交付研究与关联 PR；单看文件名、日期或相似标题不能证明冗余。本次保留这些历史并提供完整 heads 索引，先把当前交付整理为可审查提交。未来集中分支时须正常合并和验证，不能为得到“只剩一棵分支”的外观而丢失未合入源码。

主要仓库依据：

- [Hepta 固定基线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0629f1bed38265c4c9adeb2f5a62d3af7efe4b1e)
- [既有 owner／FinalUse qualification](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0629f1bed38265c4c9adeb2f5a62d3af7efe4b1e/qualification/head_learning_contract_20261208/README.md)
- [最新相关 routing 研究决策](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e828ef331cb7d99a1d19146be0e1f9329294f345/research/cell_routing_20261226/SYSTEM_DECISIONS.md)
- [该研究 MASSIVE 对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e828ef331cb7d99a1d19146be0e1f9329294f345/research/cell_routing_20261226/MASSIVE_GUARD.md)
- [该研究 native ridge 记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e828ef331cb7d99a1d19146be0e1f9329294f345/research/cell_routing_20261226/NATIVE_RIDGE.md)
- [最新相关 Cell system 研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49252e9003648c8d6923136d78770a603a5b11d5/research/cell_system_audit_20261226/README.md)
- [Chain 固定整合候选](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/66585be5b018df47fcc005ea9cb9ef544dd3e88d)
- [Chain 本次 v12 已推送并读回提交](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/7036395693dc3d8512d6fe15b41281c0254c8afe)

原始 MASSIVE 派生数据归 Amazon.com, Inc. 或其关联方，CC BY 4.0；本目录保留 [原项目](https://github.com/alexa/massive) 与固定源文件身份。最终远端提交与 PR 状态应以交付回执为准，不能从本地 Git 对象存在推断已发布。
