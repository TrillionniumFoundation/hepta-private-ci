# 冻结自然生成树到 typed joint law

本实现补一个表示和输入合约接缝：把已经独立核验的自然生成树转换成不可变的枚举模型 law，并保留原始树字节。它没有修改 Rust、原自然科学程序或任何既有 reader；没有读取真实自然 bank 或训练结果，也没有执行新的模型、梯度或训练。

## 1. 实际缺口及复用范围

精确主线 `8ff72549f6972c29fa4466e1b77be918ad353b83` 的 `WorldModelSampleV1` 含 sample/state/action/next_state/outcome/evidence。`fit_joint_transition_model` 按真实 source 行建立不可变 `JointWorldModelV1`，拒绝重复 sample/evidence；atom 的 `count` 等于 sources 长度，`sample_count` 等于该条件单元的观测行数。`evaluate_joint_entropic` 只接收该不可变模型，使用 `count/sample_count`，没有枚举模型分数质量的构造入口。对外预测副本不能重新作为可信模型输入。

自然树的 73 个叶子来自一个固定生成器及固定策略的完整枚举，1024 是概率分母。把某个叶子复制 `count` 次并发明不同 evidence ID，会把概率质量冒充观测数量。当前适配器不产生 `WorldModelSampleV1`；`law_origin` 明确为 `enumerated_frozen_generator`，`empirical_observation_count=null`，不声称统计独立。

已有 `audit_v1` 已完成媒体解码、目标质量、公开历史、树拓扑、动作整数化及 CE 区间核验。本实现绑定同一个通过审计的原始树字节，继承其范围；不再造 codec 或区间求解器。H33 的 source-only law capsule 是另一种模型和状态协议，不代替本自然树的接口。具体 Rust 接缝见本目录 `RUST_MODEL_LAW_SEAM_ZH.md`；六份精确 Git 源身份在 `INTERFACE_SOURCES.json`。

## 2. 三种概率对象保持分开

`EnumeratedMass(units,total_units)` 是正整数的精确比。当前单树 V1 上限为 1024，但没有要求分母必须是 2 的幂，`1/3` 也可无损表示。这个上限不是未来任意公开历史后验商的通用界；该商尚未实现，不能把新条件分布静默舍入或截断为 1024 格。

当前原树有三个不同的概率对象：

|对象|表示|含义|
|---|---|---|
|节点策略|原五项 `integer_counts/16`|固定 actor 的选择概率|
|给定精修动作后的模型核|两个原创新分支各 `1/2`；STOP 为 `1`|动作条件下的生成器 law|
|完整终结轨迹|原叶子的 `count/1024`|策略选择与条件生成核相乘后的路径概率|

转换器从原 F32 策略 words 精确恢复有理数归一化和 16 格整数化，检查原计数；不会混用 Q32 概率近似。Q32 只保留原 terminal reward 的既有量化值。

## 3. 完整条件图和费用位置

每个原树保留 9 个决策 occurrence、73 个终结 occurrence、45 个有序条件动作 law 和 81 条条件分支。动作顺序保持自然源的 text、image、audio、video、STOP，并按名称标识；这与其它 owner 的不同模态编号不能直接按数组位置混接。

81 条分支由根 STOP 一条、根精修创新八条、八个 child 各九条分支构成。每个决策 occurrence 保留全部五个合法动作。精修减少一个 `remaining_refines`，STOP 保留未花费预算并终结；最后一次精修以预算耗尽终结。源没有保存最后一次输出之后的 hidden state，适配器在终结 occurrence 明确使用 `actor_observation=None`，不虚构一次神经状态更新。

采用同一 terminal-payoff 合约：所有非终结边的 reward 为 0；STOP 或预算结束的最后一条边，才支付完整原 `G−fee(depth)`；所有 terminal continuation 固定为 0。每个终结边同时保留原 (G)、完整 fee、精确有理数 reward、原 Q32 reward、四个输出 slot 和叶子索引。因此不会把 episode 总得分当成每步 reward 后又加 continuation，也不会再减一次 fee。

这里的费用仍是原协议的 10/64、15/64、19/64，未加入 phase 的计算成本。物理预算扣除和 utility 减费属于不同的账目；正确扣除一次剩余 refinement 预算，不等于重复扣 utility。

## 4. occurrence 与可观测控制状态

`SourceBinding` 保存 context、target 原件 SHA、checkpoint、entry/core、原 audit/archive/tree 身份。这些字段用于来源追溯和离线评价，不是 actor 输入。`OccurrenceState` 允许区分原图中的不同源位置，以便保持每一条路径和 reward/successor 的配对。

`ActorObservation` 则只包含原 public-history digest、实际 16 个 state F32 words、四个 mask F32 words、剩余精修预算，以及可见输出的动作、字节身份和反馈。它没有 context ID、目标值、目标 SHA、隐藏创新符号或 occurrence ID。隐藏创新仅保留在条件 atom 的 provenance 字段，不能用来选择 actor。

公开组的键是 **固定 model scope 加原 public history**。model scope 绑定 checkpoint、生成入口和 core 版本，防止不同模型下的相同 history digest 被错误混合；它是模型版本域，不是一个新训练特征。同组必须有相同可观测状态、可见历史、原 F32 actor words 及整数动作 law。不能仅因为两个 h1 向量相同就丢掉其它公开历史与当前输出缓存。

本阶段保留的是完整 occurrence 图及其公开组约束，**尚未构造跨 context 的公开后验商**。在同一公开 history 下，若多个 context/sign occurrence 合并，正确的条件分布一般可能出现 `1/3`、`M/(2m)` 等非 dyadic 比；不能直接复制某个 occurrence 的两分支核。后续公开控制器必须显式构造这些后验核，并保留评价 reward 的隐藏来源混合。

## 5. 固定 actor 下的无损递推

令终结状态 (M=1)，每个非终结 occurrence 的固定 actor 为 π。对同一个风险参数 η=1、无折扣的原模型，有

\[
M(s)=\sum_a\pi(a\mid\operatorname{observable\_group}(s))
      \sum_j p_{s,a,j}e^{-\eta r_{s,a,j}}M(s'_{s,a,j}).
\]

本 profile 的非终结 reward 为 0，终结边为完整净 reward。展开两层有限乘积，根 STOP 的质量为 (k_{\mathrm{STOP}}/16)；一次精修后 STOP 为 (k_a\ell_{\mathrm{STOP}}/512)；两次精修为 (k_a\ell_b/1024)。写成总分母 1024，恰为原代码的 (64k_{\mathrm{STOP}})、(2k_a\ell_{\mathrm{STOP}})、(k_a\ell_b)。

`flatten` 从条件图实际逐边相乘，检查所有 73 个原叶子的正质量、完整动作/创新路径、输出 slot、净 reward 和 Q32 word 均一致；没有生成 1024 条重复样本。因此该递推展开后与原树的 terminal law 完全相同，根 \(-\log M\) 与原 73 叶 CE 在相同 reward 表示下相同。这里是有限求和的代数恒等式，不是新的浮点准确性证明。实际数值区间继续使用已经独立审计的原 reader。

如果放开公开组共享约束，允许每个 occurrence 各自选动作，策略集合会扩大；若再允许纯 argmax，还放开原 16 格全正支持约束。因而这种逐 occurrence Bellman 最优值至多提供一个更大策略类的 relaxation 上界，不是已实现的可执行 actor。即使完成公开后验商，逐公开状态独立选择仍不等同于共享神经参数下的全局训练最优性。本实现不执行任一种最优化。

## 6. Bellman 输入合约

`from_audited_tree(audit_raw, expected_audit_sha256, tree_raw, prefix, position, expected_checkpoint_sha256)` 是绑定入口。它要求外部预先固定的完整独立审计 SHA；按原 batch schedule 区分 initial/proposal/final checkpoint，并要求 caller 另给的期望 checkpoint SHA 相同。原树完整字节直接保留，可从导出的 hex 字段逐字节恢复。哈希绑定不替代 owner 身份认证、质量实验或模型执行重演。

`validate_law` 从绑定的原始树确定性重建，逐项比对全部 typed 数据。各 dataclass 同时检查内部实际类型；冻结的外壳里不接受可变 list 或 bytearray，F32/反馈 words 必须有限，预算和完整类型尺寸有界。

`bellman_inputs(law,state_id,target,actions)` 只产生输入表。它要求完整五动作、同一 law digest/奖励合约/风险参数、所有合法动作所需的 successor continuation，拒绝未知状态、未知动作、缺失续值和非零 terminal continuation。continuation 的精确 F64 words 纳入目标身份；没有计算 `eta*(r+V)`，没有执行 exp/log，也没有数值误差界或统计误差界。未来数值 consumer 仍需自己的有限性、溢出、正质量丢失和稳定计算检查。

当前接口不是 Rust `JointWorldModelV1` 的构造器，不绕过其 opaque admission，也不将可改 prediction 回灌。后续原生实现需要单独的枚举模型来源类型和受控 consumer；不能重解释已有 empirical V1 的 `count/sample_count`。

## 7. 本轮资格及明确未闭合项

首次 12 项功能资格使用实际标准库生成的八个完整异质合成树；先调用既有独立媒体/树 reader，再检查全部 45 条件 law、81 分支、73 路径的重构、公开组一致性、模型版本、未知/缺失支持、双重费用、内部可变对象和非有限 words。archive/checkpoint/runtime 的 provenance 外壳明确使用合成 mock，没有冒充一个真实完整训练包。

本轮未读取真实自然 bank 或结果，未导入生产者、Torch 或其它 ML 库，也没有训练或质量提升实验。尚未闭合的接入工作包括跨 context 后验商、实际 Rust 枚举 law consumer、owner 物理预算及真实执行确认，以及真实已审自然产物上的后处理资格。它们不能由这些结构合成测试代替。
