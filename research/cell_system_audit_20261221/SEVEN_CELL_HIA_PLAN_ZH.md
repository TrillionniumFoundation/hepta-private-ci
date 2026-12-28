# 共同干细胞与七类细胞的 HIA 开发计划

截至 2026-12-21。本文是待实现、待检验的开发方案；下列候选核名不是已发布的 HIA 指令，也不表示已获得收益。现有实现与拟议变化分别说明。

## 1. 先固定共同干细胞的计算合同

研究版 [population.py][S1] 已区分 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN，支持 7–128 个实例，默认最多两个可塑实例、可配置上限三个；四个实现家族是共享语义、状态时序、确定性、持久记忆。这证明了配置和生命周期的组织方式，不证明七种能力均已学习。已有 [time contract][S2] 规定可用性时间、缺失掩码和真实时间间隔；[原生时间核][S3]、[持久 pair][S4] 和 [ring][S6] 可作后续组件的基础。连续执行的范围与原 FAIL／修正版 PASS 见 [RESULTS_ZH.md](native_gate_pair/RESULTS_ZH.md)。

先实测当前 encoder 的部署、共享关系与资源占用，再把**共享冻结 421M 编码配置**纳入实测对照；小 encoder、私有小头和受控解冻分别比较。设计文档不能代替运行拓扑证据。共同 stem 采用共享表征入口、私有有界状态和受控更新合同；无需每个实例复制基础模型。[现有共享方案][S14]

扩展 [CellStep 合同][S9]，绑定 owner、epoch、request、前驱状态、encoder／核／参数版本、可用性时间与预算；返回输出、状态提案、不确定度和成本。连续 profile 控制状态及信用时间尺度、学习率、稀疏度、门控偏置、回放比例和连接扇出；改变状态布局须另发版本并定义迁移。七类职责约束读写与效果权限，profile 不得绕过这些边界。

## 2. 把论文机制转成可干预设计

| 一手研究与机制 | 本项目的可检验干预 | 不能据此推出 |
|---|---|---|
| 2026 Nature：树突向量教学信号 [R1] | 分开前向特征、局部有符号反馈与全局效用；打乱反馈对象、符号或延迟 | 局部反馈就是精确梯度，或一个标量 NDU 足以分配所有信用 |
| GLE，2025 年在线／2026 年卷期 [R2]：时序信用近似 | 比较 eligibility、前瞻／回顾状态与截断 BPTT；统一参数、状态和运算预算 | 无梯度、精确连续流、任意任务必然更快 |
| 2026-12-08 E/I 局部误差模型 [R3] | 分开复现解析反馈和局部离线反馈学习，并扰动反馈通路 | 模型已证明真实脑实现该算法，或离线阶段没有成本 |
| 2026 人类海马回放与规划研究 [R4] | 无回放、随机回放、任务相关回放；同预算破坏回放次序 | 神经关联已证明软件回放的因果收益 |
| 2024 持续学习可塑性丧失 [R5] | 固定单元、低利用单元刷新、重新分化；同时测新任务适应与旧任务保持 | 重置免费，或增加细胞即可消除遗忘 |
| 2026-12-18 临界动力学研究 [R6] | 记录扰动增益、饱和及可塑性，把动力学约束作为独立消融并计探测成本 | 临界性普遍最优，或最大奇异值足以证明全系统稳定 |

E/I 论文默认解析反馈依赖 network Jacobian／全局权重；Fig. 7 另给无 Jacobian 的局部离线实验：降低前馈活动，向抑制群注入 OU 噪声，由 controller 维持输出，反馈更新与 `-highpass(u_i) × highpass(c_j)` 成比例。可提出 `feedback_hp_corr_q24`，显式保存两路滤波状态；分别计离线拟合、controller 和推理成本，不把两条证据混为一条。

## 3. 七族下一步可交付核

以下接口均先声明维度、数值范围、舍入、溢出和时间语义，再对独立参考实现验证。收益阈值、允许回归和总预算须在未来评估前冻结。

### PERC：可溯源的表征

候选 `feature_project_q24`：输入 encoder 表征、mask 与版本，输出有界特征和观测质量；状态只保留声明过的慢统计量。信用来自实际消费这些特征的已提交预测／任务误差。[现有 head][S5] 作基线，先比较冻结投影与可训练小头，再换 encoder。通过标准是缺失／越界处理、量化误差界及未见任务质量门槛；打乱质量信号检验下游是否真的利用它。依赖稳定的 encoder ABI 和独立校准；任意分数不能直接称为概率。

### MEM：按未来效用读写与回放

在现有 pair／ring 外提出 `memory_select_q24`：候选值、有效位、年龄和读预算进入，选中索引、来源及回放提案输出；checkpoint、游标、提交序号归 owner。信用绑定实际被读取的记忆及后续任务结果。同读取次数比较均匀选择、任务选择与打乱排序。通过标准同时含状态／来源精确一致、冷恢复不重复结算，以及未来查询误差与保持率；不能只验分类准确。依赖 PRED 的可用预测、CTRL 决策和 owner 提交。

### PRED：带真实时间的预测与校准

在 [rot2 backward-Euler][S3]／[参数接口][S7] 上增加候选预测头：特征、MEM 读出、mask、真实 `dt`、隐藏状态进入，多期限预测、区间和下一隐藏状态输出；保存时钟及快慢状态。残差只能在目标可用后释放。对照 GRU、对角 SSM 和冻结核，并消融不同时间尺度。通过零时间间隔、缺失、长间隔及恢复语义检验，再比较未来误差和校准。现有状态演化输出不能直接算作已学习的预测。

### CTRL：有状态的风险决策

候选 `memory_risk_q24`：输入 PRED belief、两槽状态、合法历史和剩余预算，输出 H/W/R、路由及三动作代价区间；状态记录切换与保持。信用采用实际记忆／任务损失加成本。对照固定 centroid、[旧 affine／margin][S8] 和强有状态策略；消融状态输入与区间。按 [门控研究方案](GATE_CONTROL_RESEARCH_ZH.md) 检验未来总代价、尾部损失和预算。新增状态特征须使用新 ABI，保留旧冻结四特征核；NDU 接入前先统一时域、归一化与效用定义。

### VERIFY：可独立核验的提交条件

候选确定性 `transition_check`：类型化输入输出、前驱、预算和提案进入，接受／拒绝及原因输出；规则固定、序号由 owner 管理。信用只能来自独立注入的错误和已确认结果，不能自己修改评分标准。隔离环境比较仅诊断与实际阻断，检验预注册坏状态拒绝、合法边界接受、误报漏报和成本。依赖完整合同及独立证据；无需为仿生而引入可学习核。

### ACT：动作与结果的真实闭环

候选 `action_proposal_q24`：获准选项、CTRL 选择、上下文进入，有界效果意图输出；待决请求及真实结果由既有执行 owner 保存。信用绑定动作 ID、结果可用时间与成本；同调用预算打乱结果归属，验证信用是否依赖正确对应。通过重试、unknown、重启与真实工具结果检查；先接隔离工具，再接获授权的产品动作。依赖 CTRL、VERIFY 和 [现有产品消费路径][S10]，核输出本身不授予外部效果权限。

### LEARN：有来源的局部更新

候选 `eligibility_step_q24`、`bounded_delta_q24`：已提交轨迹、局部有符号信用和冻结规则进入，参数提案输出；保存 eligibility、优化器及版本。小系统用真梯度检验方向，对照全局广播、打乱局部信用及 E/I 离线反馈。通过方向／量化误差、未来质量、旧任务保持和失败搜索成本门槛，才允许采用。依赖完整来源链、版本采用和回退；先维持现有可塑实例限制，不把 [MEM/PRED 联合学习][S11] 扩称七族全部可学习。

## 4. 最小纵向切片与生产边界

先冻结 encoder、工具及评价器，接通“观测→PRED belief→CTRL→MEM 提交→后来查询→PRED／LEARN 反馈”。每条消息保留来源、版本和可用性时间。之后逐项加入 PERC 适应、回放及 ACT，每次有对应消融，避免同时改变所有模块而无法归因。

主线 [CellDefinition／snapshot][S12] 仍直接包含 `SparseConfig`／`SparseCheckpoint`；[cell owner][S13] 的生命周期不能仅靠改名获得多核支持。引入有版本的 kernel／state 合同，保留 Sparse 适配，先让第二种真实状态布局穿过原 Rust owner 和产品消费者。HIA 只返回有界提案，Rust 负责准入、预留、调用与结算；head、PRED、MEM 绑定同一复合意图。CPU 调用不受 SQLite 原子事务覆盖，须逐阶段保存 attempt／return，unknown 保留意图和预留。验证重复请求不重计、旧 epoch 拒绝、迁移来源与冷恢复；Python 资格作为对照，Rust 路径须另行实际执行。

继续推进整套 HIA 原生化时，owner、账本与恢复模块也可逐项替换；新实现须履行同一状态与效果合同，并通过与原 owner 的迁移、崩溃和重放对照。当前先采用已有 owner 是接入与验证次序，不能据此宣称整套框架已经 HIA 原生化。

## 5. 分化与 RSI 的独立验收

训练 T、校准 C、选择 S、未来评估 E 分开；旧八 seed 和当前原生执行只作诊断／回归。匹配总预算比较通用 cell、固定七族、七族内连续 profile、允许 split／merge 四臂。单 cell 对照须独立实验适配，不能假称当前 7–128 schema 已支持。总成本包含 encoder、通信、迁移、回放、搜索、失败、评估和采用。

每代给改进后的改进器、冻结初始改进器和强外部／archive 基线同一目标快照、数据与预算；在新任务批次比较其产出后代的收益、成功率与成本，固定评价器和任务抽样。多代模型变好不足以证明改进器更会改进；具体统计门槛依 [RSI 协议](RSI_DIFFERENTIATION_PROTOCOL_ZH.md)。本计划的完成条件是可复核的接口、因果对照和未来结果，不是新增七个名称。

## 固定源码与论文

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/scripts/hepta_cells/population.py
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/scripts/hepta_cells/stem_contract.py
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/scripts/hepta_cells/native_temporal_component.py
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/scripts/hepta_cells/native_persistent_pair.py
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/scripts/hepta_cells/semantic_component.py
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/scripts/hepta_cells/native_ring_delay.py
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/scripts/hepta_cells/parameterized_native_temporal.py
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/research/cell_biomimetic_20261221/continuation_v2/learned_gate/reference_v1/gate.py
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/scripts/hepta_cells/component_types.py
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/codex-rs/hepta-agentd/src/intelligence_product_runner.rs
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbae9bf26407225452148539dc1cacf6b4ceea1c/scripts/hepta_cells/joint_continual_support.py
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/codex-rs/hepta-neuron/src/cell_types.rs
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/codex-rs/hepta-neuron/src/cell.rs
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/95db28a351a65fe6b274d38c3eac8ad2213c71f8/docs/design/shared-stem-multimodal-ndu-fastpath.md
[R1]: https://www.nature.com/articles/s41586-026-10190-7
[R2]: https://www.nature.com/articles/s41467-025-66666-z
[R3]: https://www.nature.com/articles/s41467-026-79423-7
[R4]: https://www.nature.com/articles/s41593-026-02291-3
[R5]: https://www.nature.com/articles/s41586-024-07711-7
[R6]: https://www.nature.com/articles/s41467-026-79645-9
