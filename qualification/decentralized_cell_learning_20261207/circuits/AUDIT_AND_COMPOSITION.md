# Hepta Neuron、Cell、Circuit 与 HIA：主干和近期研究的分别审计

本轮审计读取 GitHub 当前主干、七个具体研究/集成 PR、相关本地完整源码以及此前封存报告，随后增加端口对齐与循环组合的精确实验。main 固定为 `494689d10dde0883f9140b9ed6c42f1c97833fac`。Git 树共 11,575 个文件，10,170 个位于 codex-rs；这是完整路径盘点，深审集中在本目标的实际执行链，并不声称每个历史证据文件或第三方代码都已逐行复核。

**结论：已有组件足以继续实现可运行的多来源在线 Cell 系统。主干、实验分支、真实任务收益是不同的状态；不能从任一状态直接推出整个 foundation model 已经形成。** 最新分支已经具备真实数值训练、原来源权限、耐久日志和多代发布，不能再把它们描述为只有接口。与此同时，当前研究的语言任务和部分 Cell 实验仍存在明确负结果，跨用户组织、共享生成表示和独立任务收益仍开放。

## 1. 主干与最新研究不能混为一个版本

| 能力 | main 上实际实现 | 近期分支与实跑记录 | 尚未解决的目标 |
|---|---|---|---|
| Neuron 动力学 | Q24 稀疏 recurrence、top-k、侧抑制、homeostasis、eligibility，纯机制与 durable journal | 已有 HCSN FP32 全步/有限闭环/量化消息独立误差复算 | 任意新编辑后的闭环增益、长期行为与任务效用 |
| 共享表示与 CellHead | 一个共享 encoder forward；不可变 feature artifact；CellHead 为 action/value/uncertainty 仿射映射；输入最多4096、动作最多16 | #8114 高维 action-only dual ridge：n≤256、d≤4096、k≤16；#8124 真实 Qwen 缓存特征与同目标 BP 对照 | 表示质量、生成能力、独立正收益 |
| 在线训练与来源 | 三因子参数组统计和参数工件/版本基础 | #8128 真实 Current/Memory/ModelUpdate owner 下的高维严格训练，453 Neuron 单元测试及8 owner 集成测试；#8123 gen4 保留 A/B/C 三源 | 任意递归来源、完整跨进程高维发布/下一代使用、真实独立用户 |
| Circuit | `CircuitDefinitionV2` 的 typed ports、同轮 DAG、显式延迟反馈、SQLite 顺序 activation | 6144 个独立合成 episode 的原生稀疏通信；后续另有3072个新 episode 验证延长接收 deadline | 真实主机网络、负载拥塞、自适应长期拓扑、多领域收益 |
| 性能 | 共享 immutable slice，存在具体本地优化接口 | 认证观察缓存两个固定任务 CPU 比约4.10/4.05；#8126 clock frontier 精确缓存降低指定 owner 边界耗时 | 真实用户并发/完整生命周期成本；部分通信压缩实际变慢 |
| HIA | 当前 main 无独立 HIA 迁移目录 | #8068 native44：44模块、41 opt-in links、10 build owners；许多解析/dispatch/retry决策已执行 | 通用浮点/张量训练算子、全产品迁移、真实任务收益与完整成本 |

实际主干代码入口：

- [CellHead](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-neuron/src/cell_head.rs)：16–40 行定义维度、动作与参数；138–185 行执行实际 Q24 affine。内部乘加用 i128，输出除法朝零截断。
- [SharedEncoder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-neuron/src/shared_encoder.rs)：11–12 行设4096 Cells/feature限制，35–91 行共享同一 `Arc<[i64]>`；143–149 行是具体 backend 必须实现的边界。共享 slice 的事实不能扩展成端到端所有输入零复制。
- [plasticity](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-neuron/src/plasticity.rs)：1–6 行、96–128 行、156行起。这里生成受限参数组统计，实际选择/发布仍属于其他 owner。
- [Circuit V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/494689d10dde0883f9140b9ed6c42f1c97833fac/codex-rs/hepta-automation/src/circuit_v2.rs)：1–7 行明确 durable sequential runtime；24–29 行限制256节点/1024边/64 ports/1024轮/65536激活；309行起 `compile_plan`；约453–580行检查端口schema、延迟与同轮无环。690行起的 decision receipt 绑定选择但不把策略决策本身变成学习事实。

本轮 GitHub readback 确认下列 PR 均 OPEN+DRAFT、未合并，记录在 `GITHUB_READBACK.json`：

| PR | 具体 head | 本轮核对对象 |
|---|---|---|
| [#8068](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8068) | c51d6b43e34fcad84dede68f4824ed89780e31b4 | HIA native44迁移与公开范围 |
| [#8107](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8107) | 5e618b2f0655233e2e7411aaa859bce3352d421f | 新deadline通信实跑 |
| [#8114](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8114) | fecfbe0218c8da230e23ed6182e382733b1de733 | 高维dual-ridge API |
| [#8123](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8123) | 8e098f84f0c4c135f83d89412012861afc9ef29e | 真实gen4三来源 |
| [#8124](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8124) | a498467fba50b0ac40c4ebd85815404099bff342 | Qwen head/BP与精确验证成本 |
| [#8126](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8126) | 66b7bd7204054166ed4d27c801082bfac50fed1b | clock/observer优化 |
| [#8128](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8128) | 2c17ffd4ae6ce17d2914b42ed4c9190d6e66ba63 | 高维严格训练链 |

这些原生测试数是本轮核验的既有执行记录，不冒充本轮重新执行了同一原生测试。新运行的是第4–5节的独立数学探针。

## 2. 近期结果改变了后续优先级

### 无 BP head 已完成了实质验证，下一步应抓真正瓶颈

[实际 dual-ridge 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2c17ffd4ae6ce17d2914b42ed4c9190d6e66ba63/codex-rs/hepta-neuron/src/cell_head_dual_ridge.rs)使用

\[
Z=[X,1],\quad U=(ZZ^T+\lambda I)^{-1}(Y-ZB_0),\quad B=B_0+Z^TU.
\]

它对应包括 bias 正则的 SUM 平方目标。代码实际构造 n×n Gram、受 payload/dot-term 预算约束，仅改动作行，再量化回原 Q24 工件。源码也明确指出浮点计算路径变化可导致不同 Q24 舍入，故不能把实数等式当实际bit一致性。

[真实严格训练模块](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2c17ffd4ae6ce17d2914b42ed4c9190d6e66ba63/codex-rs/hepta-neuron/src/cell_head_dual_training.rs)采用原 two-frame attempt owner，`CellHeadDualTrainingPermitV1` 是实际 original-owner callback 的 live borrow。冷读是历史事实，不生成当前使用权限。单纯导出一份“成功”JSON不能替代这条真实链。

现有 Qwen3-0.6B 同目标实验保留了全部24个候选，已见验证仍均为2/12正确且两个denied状态都错。它支持“固定目标可以更快精确求解”，并不支持“更快求解已经改善教师或表示”。另一个内部权重编辑实验的原新鲜集baseline为6/36，选中direct-edit和BP均5/36；不能把旧fresh重新当新面板。[#8124](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8124)；[内部编辑记录 #8125](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8125)。

### 端口、期限和完整费用需要合在一起设计

近期 Circuit 已有正确的 low-message 合成任务，但 delay3+first-event-loss 在原deadline39为6/12，新deadline41为12/12；新deadline属于新SLA。后续HCSN grid18量化路径节省的whole-wire字节约4.63%/8.33%/13.89%，却在每布局11个matched trials均比原路径慢。前者是信息时序问题，后者是编解码/认证成本问题；它们不能只靠更快head solver消失。

现有缓存后的672 fits总wall为3.3708秒，其中solver仅0.0005705秒，比例约0.0169%；移除solver本身的条件速度上界约1.000169倍。这是已记录的特定小Cell工作负载，不应推广成大模型全参数训练的结论。

### 跨 Cell 参数组合已有严格前提

此前 `online_edit_algebra_results@c88b03c…` 已用精确有理数验证固定prior/基底/目标下的来源顺序不变性，且已有局部权重平均、重复prior、重命名事件和错误标准化的反例。新系统需要把共同表示、目标、prior、单位、量化、样本权重与来源去重绑定成可执行接口，再接真实owner和持久化；不应重复把矩阵加法当新成果。

## 3. HIA 有用，但应负责明确的编译与执行任务

HIA #8068 的44模块是具体的迁移工作，包含解析、文本、patch、retry、SSE/WebSocket控制等。其实际 [migration.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c51d6b43e34fcad84dede68f4824ed89780e31b4/hia/migration.json)仍有 `whole_codex_rewritten=false`、`production_dispatch_migrated=false`；15 capability groups中12 pending、3 partial。Rust继续拥有HTTP/TLS、异步运行、许多浮点计算及资源效果。

对当前训练系统，合适用途是：

1. 将 operator、state、edge、schedule、update 的确切语义编译为可检查的执行程序。
2. 绑定端口表示版本、数值profile、encoder/adapter artifact、generation和消息deadline；禁止形状相同但语义不一致的裸连接。
3. 验证有界整数/Q24更新、消息与资源条件，并把需要浮点/张量的部分交给有明确定义的原生kernel。
4. 在候选图发布前核对整个图的依赖和增益约束，而不只核对单个Cell的输出shape。

此前固定版本HIA的Core实际支持整数、bool、buffer、CFG；一般FP32/FP64/tensor/GPU训练操作仍没有相同资格。47-op多字整数方案与23-op固定profile native精化也有不同证据范围。新图的小增益不等式可以研究转换为定点/有理数检查，但仍须把实际kernel的增益上界正确绑定进去。语言不能由用户自报的gain或任意digest推导真实语义。

## 4. 本轮新增：端口锚点拟合正确仍不足以识别未见语义

源文件 `composition_probe.py` 与预先写入的 `PROTOCOL.md` 构成独立探针。输入维度8，完整枚举256个 ±1 向量，receiver任务为

\[
y=x_6+2x_7.
\]

三个sender使用不同signed permutation。适配器只读取前r个坐标的训练anchor pairs，不读取未观测方向的排列/符号；在正交anchor profile下，最小范数映射为 \(A=T S^T\)。每个anchor的输出都精确匹配。

| 接线方式 | sender0 MSE | sender1 MSE | sender2 MSE | 逻辑payload |
|---|---:|---:|---:|---:|
| 只因shape相同直接复制 | 6 | 10 | 10 | 32 bytes |
| rank2/4/6 anchor adapter | 5 | 5 | 5 | 32 bytes |
| rank7 anchor adapter | 4 | 4 | 4 | 32 bytes |
| rank8 anchor adapter | 0 | 0 | 0 | 32 bytes |
| 声明任务语义的x6/x7端口 | 0 | 0 | 0 | 8 bytes |

最后一行是人工明确任务语义后的程序化接口，传输两个观测而非标签；它展示task-sufficient port的潜力，并不声称系统自动发现了这种语义。字节仅是int32 payload，未包含header、认证、网络或调度成本。

**不可识别性证明。** 令两种允许的目标语义分别为 \(T_0=I\) 和 \(T_1=\mathrm{diag}(1,\ldots,1,-1)\)。它们在前七个基向量上完全相同，故仅这些anchor不能区分。对于任意由相同数据得到的预测器g，两世界标签分别为 \(y_0=x_6+2x_7\)、\(y_1=x_6-2x_7\)。逐输入都有

\[
\tfrac12[(g-y_0)^2+(g-y_1)^2]=(g-x_6)^2+4\ge4.
\]

因此 \(\max_w\mathbb E[(g-y_w)^2]\ge4\)。这是两个可辨性相同世界中至少一个的风险下界；并非每个世界的每个预测器都必须有风险4。完整256点验证也确实得到4。该反例没有证明任何实际LLM存在这套特定hidden排列，而是阻止从有限anchor插值直接推出全域语义对齐。

`PortProfile`另外实测拒绝相同维度但encoder、generation、feature顺序或units之一不同的四种连接。声明身份检查本身不证明两端如实声明语义；真实实现仍须具备来源和算子实现绑定。

## 5. 本轮新增：局部完美编辑可以破坏整个循环

两个Cell的确切线性规律为

\[
\begin{pmatrix}h'_1\\h'_2\end{pmatrix}=
G_b\begin{pmatrix}h_1\\h_2\end{pmatrix},\qquad
G_b=\begin{pmatrix}1/4&b\\b&1/4\end{pmatrix}.
\]

每个独立Cell的内部pole一直是1/4。局部教师在给定邻居输入时要求b=1；单独拟合邻居系数可以完全消除局部误差，却把循环最大特征值变为5/4。

| 图 | b | 本地教师MSE | 最大非负增益q | (1,1)起始80步第一状态 |
|---|---:|---:|---:|---:|
| baseline | 1/4 | 9/8 | 1/2 | 8.2718e-25 |
| 局部精确fit | 1 | 0 | 5/4 | 56,597,994.24 |
| 显式图约束候选 | 1/2 | 1/2 | 3/4 | 1.0113e-10 |

这里b=1/2是预定比较候选，不宣称在所有稳定候选中最优。新增的图门使用更一般的非负增益矩阵G、正权重v和

\[
Gv\le qv,\qquad q<1.
\]

使用加权无穷范数 \(\|e\|_v=\max_i|e_i|/v_i\)。若更新节点满足

\[
|e_i^+|\le\sum_jG_{ij}|e_j(t-d_{ij})|+\eta_i,
\]

则在历史误差上界M内，新的误差至多qM+\(\|\eta\|_v\)。因此

\[
\sup_t\|e_t\|_v\le
\max\{\sup_{s\le0}\|e_s\|_v,\ \|\eta\|_v/(1-q)\}.
\]

未在当前tick更新的节点保持旧值，所以同一不变界适用于异步更新。要进一步声称无扰动渐近收敛，需要有界delay和公平更新；仅通过有限轨迹不能替代这些前提。

探针执行delay=0/1/2与同步/交替两种schedule，在三种可接受矩阵上总计18项精确扰动检验，全部满足上界。另一个非正规矩阵

\[
G=\begin{pmatrix}1/4&2\\1/8&1/4\end{pmatrix}
\]

虽然最大行和为9/4，取v=(4,1)后q=3/4仍被正确接受，说明简单禁止所有row-sum>1会过度拒绝可稳定的图。若用于非线性HCSN，G必须来自实际状态域、reset、adapter和scheduler的可靠增益包络，不能直接套用这里线性矩阵的数值。

## 6. 独立审查、成本和下一实现位置

编辑研究代理独立审查了两个证明，并指出两个需要更清晰的地方：最坏世界下界的量词，以及adapter不得接收完整未见坐标映射。后者已改成仅接收anchor pairs；保留首轮源码/完整结果，并逐项比对最终全部预测、Fraction轨迹和准入结果完全一致。

最终源码SHA256为 `74496fc16653519d9e61d7d10a7ae2b53d13c168fa6e81a2cda2b9a21aabfb23`。本次探针实际运行约0.0784秒，0 BP、0 provider calls，结果JSON保存完整21个port arms和24套循环轨迹（18 accepted checks及6 rejected-graph轨迹）。这只是精确数学探针的执行时间，不是训练速度、程序发现成本或真实网络时序。

建议将这些检查分别接到三个实际位置：

- **Cell artifact身份**：保留现有encoder与generation绑定，加明确输入/输出semantic profile、归一化、units和action ordering；跨profile必须指定adapter工件与评估范围。
- **Circuit候选编译**：继承现有typed ports与delay图检查，增加经过验证的任务信息依赖和gain witness；修改cell/edge/adapter后重新检查整个受影响强连通分量。
- **独立任务检验**：将本地训练误差、旧任务保持、全图性能与完整费用分别记录；本地更新精确不等于图被采用。节点或用户增加只有在新增净效用通过时才成为有价值的增长。

这闭合了两个具体数学反例和有限可执行检查的复现，不把真实跨模型语义、真实互联网拓扑、开放参与信用或foundation model目标标为完成。HIA各分支未作任何修改或合并，main亦未修改。
