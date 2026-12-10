# 真实 CellHead 的受限编辑、量化和冷加载合同

本补丁把精确求解器给出的有理数更新写入实际 `CellHeadV1` 的完整参数，再运行该类型的实际 `evaluate`。它提供一个可拒绝的候选生成环节，不赋予发布、采纳、奖励或原始观察者权限。实验使用已经暴露过的 16 个开发状态，所有新结果必须保持这一证据身份。

源合同基于 `7b19b2269f57776d464d0f5364dd601a2765ba2b` 的 [CellHead 实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-neuron/src/cell_head.rs)和[共享编码器 owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7b19b2269f57776d464d0f5364dd601a2765ba2b/codex-rs/hepta-neuron/src/shared_encoder.rs)。Circuit 数值桥和动作语义来自 `34b75b02f2846d37e6dc871722a379c20afd660a` 的 `qualification/cell_circuit_route_20261208/native_profile.rs`、`native_driver.rs` 和 `native_inference_port.py`。合并构建使用的实际基线、源 SHA 和终态必须另附构建收据，不能以这些参考 commit 代替实测身份。

## 1. 实际 head 的布局和身份

`CellHeadV1` 是 Rust 不可变参数对象，没有一个可被默认假定为通用的序列化字节格式。旧的 `hepta.native.cell-circuit.v2` 是研究 JSON profile；本补丁的新 JSON candidate 和 evaluator 的二进制 policy codec 都是另行命名的传输合同。它们加载时都必须重新调用 `CellHeadV1::new`。

| 项目 | 实际合同 |
| --- | --- |
| 数值单位 | Q24，`Q = 16,777,216`，整数 `v` 表示实数 `v/Q` |
| 行布局 | `action_width` 个 action 行，然后 value 行、uncertainty 行 |
| 权重布局 | row major，索引 `row * input_width + feature` |
| bias | 每行一个 Q24 整数 |
| 输入宽度 | 1–4096；本次真实归档 head 为 3072 |
| 动作宽度 | 1–16；本次 router 为 2，两个 child 各为 4 |
| 参数和输出范围 | 每个权重、bias、实际输出均在 `[-8Q, 8Q]` |
| 共享特征范围 | owner 接受 `[-8Q, 8Q]`；旧语义实验的输入还受其更窄的 `[-Q, Q]` 合同约束 |
| U 和阈值 | 实际 U 必须非负；阈值在 `[0, 8Q]`；仅 `U > threshold` 触发 native abstain |

head digest 的 SHA-256 preimage 依次为：ASCII 域 `hepta.neuron.cell-head.v1`；cell id 的 UTF-8 字节长度（u64 大端）和字节；generation（u64 大端）；32 字节 encoder digest；input width 和 action width（各 u64 大端）；threshold（i64 大端）；权重数量（u64 大端）及每个 i64 大端权重；bias 数量（u64 大端）及每个 i64 大端 bias。该 preimage 的规范性用于身份校验，不表示本补丁另造了一个默认二进制加载器。

每行实际 forward 先用 i128 累积：

\[
S_r = b_{r,Q} Q + \sum_k w_{rk,Q} x_{k,Q},\qquad
z_{r,Q}=\operatorname{trunc}_0(S_r/Q).
\]

只有最后一次除法，方向为向零截断。逐乘积截断、Python 对负数的整除向下取整、浮点 dot 后再四舍五入都不是等价实现。实际 [重放驱动](scripts/run_native_repair.py) 的独立整数 oracle 按相同明确合同计算，并与原生程序输出逐项比较。

action digest 绑定 head、encoder、generation、输入及特征 digest 和全部输出，但不包含 request id。相同特征可以产生相同 action digest；episode 和 step 的身份仍须由上层收据绑定。digest 也不证明谁生产了特征、任务结果是否真实、编码器是否刚刚运行。

## 2. 受限编辑 API

接口在 [cell_head_edit.rs](patches/materializer-formatted.patch)：

```rust
pub fn materialize_cell_head_edit_v1(
    parent: &CellHeadV1,
    plan: &CellHeadEditPlanV1,
    guards: &[CellHeadEditGuardV1<'_>],
    targets: &[CellHeadEditTargetV1<'_>],
) -> Result<CellHeadEditCandidateV1, CellHeadEditErrorV1>
```

mask 是所有 action 行共用的有序坐标集合，最多 32 个：feature 索引递增，若包含 bias，bias 必须在最后并占一个名额。更新矩阵为 `action_width × mask.len()`。不允许编辑 value/U 行、threshold、encoder、generation、cell id 或维度。

每个 delta 的 `numerator/denominator` 表示**实数权重增量**，分母必须为正。先把 `delta × Q` 四舍六入五成双到整数，正负半点都采用 nearest-even，再加到父参数的 Q24 整数上。它不是先把父实数参数与 delta 相加再取偶数；二者在父整数奇偶不同的半点处可能不同。本次 LP 提案的分母就是 Q，故已经位于整数参数格上，不再引入参数量化误差。

i128 的乘法、加法和最终转换都有检查；超出计算范围表示此次实现没有给出结论，不能据此声称数学问题无解。量化后全零改动被拒绝。任何参数越界、原生 forward 输出越界或身份不符都被拒绝。

至少一个 target，guards 加 targets 最多 96。guard 在**最终实际 Q24 forward**上同时要求：

- native abstain、value、U 不变；
- strict unique winner 不变；tie 与 native abstain 不自动转化为一个可用动作；
- 每个 action logit 的整数变化不超过调用者明确给出的容差。

target 要求原生不 abstain、指定动作是唯一最大值、相对每个其他动作的整数 margin 至少达到给定正整数。这样先量化再验收，避免把浮点或有理数空间的 guard 通过误报为真实 head 通过。[七个 Rust 测试](patches/materializer-formatted.patch)包含一个精确实数 guard 为零、量化后却改变一个 Q24 最低位的反例，以及半点、范围、mask、全零变化、abstention 和 margin 检查。

这个 strict-unique guard 合同不自动等于任意 router 的 first-maximum tie 行为。本次 16 个旧 router 状态的父动作均为严格唯一；实验另用真实 Circuit 的 first-maximum 路由重验。对其他策略或含 tie 的历史状态，调用者需要制定并验证对应的 policy 合同。

## 3. 编码与冷加载

[研究 CLI](patches/materializer-formatted.patch)提供：

```text
cell_head_edit materialize REQUEST.json CANDIDATE.json
cell_head_edit replay CANDIDATE.json OBSERVATIONS.json REPLAY.json
```

每次输入最多 16 MiB；未知 JSON 字段拒绝；有理数使用规范十进制字符串；输出 create-only 并 fsync。candidate 包含完整真实 head、父 head digest、原请求字节 digest，以及实际 guard/target 输出。它明确写入 `authority_claimed=false`、`fresh_encoder_forwards=0`。

独立 replay 进程从 candidate 重新构造 head，核对 expected head digest，重新通过 `SharedEncoderOwnerV1` 接纳既有特征，并实际 evaluate。这个 recorded-feature driver 没有执行原始 Qwen 或其他基础编码器。原始 encoder digest 保留了引用身份，不能被解释成一次新编码器计算的证明。

进一步的 `run_native_repair.py` 把同一个完整 candidate head 放入实际 v2 Circuit profile，分别对 parent 和 edited profile 运行独立 OS 进程 `prepare`、`resume`。prepare 写入实际 AutomationStore/SQLite 的 route；resume 重新打开存储、验证恢复的 route，并执行被选中 child 的实际 head。所有进程退出码、超时、stdout/stderr、文件 SHA、输入源和结果都保留，失败不会被成功汇总覆盖。

## 4. 这次实际数据的范围

输入来自旧 commit 中 `SEMANTIC_ROUTER_DEVELOPMENT_V1.tar.xz`，归档 SHA 为 `5a11a7adb965efaa9478e6569d61d288cd2cc4c0e60118d505f5bb7539a49dac`。完整数据文件 `router-study-v1-INPUT.json` 的 SHA 为 `f2747bda8f716d4ad374aa83b16dbbefb97dfc6efb93cfc391a3faa6399b77c1`。参考 profile 的 SHA 为 `d7b21f9fbdac55d6b9a389f57e014f9b96854a9536a80b870a1ea00a687e4f98`。

router 的两个动作是专家路由 A、B；child 的四个动作是补丁选择 A、B、C、D。二者不是同一 action namespace。新实验使用 schemafix 已规定的结构化 child-action contract，并把有序 route edges 保存在结果里。更新 output schema 会改变 Circuit policy 的身份，不能冒称与旧的 opaque schema profile 完全相同。

此次反馈 target 是已经观察过的 `router_select-sql_counts-01`：旧专家 A 失败、B 成功。其余 15 个既有状态作为 parent-action guards；31 个 feature 加 bias 共 32 个坐标。成功统计只做**历史结果查表**，不会生成新的任务完成证据。新任务、未来用户效用、长期抗遗忘、全模型训练速度和去中心化奖励资格均须另外验证。

该路径可以关闭“一个有理数编辑结果无法变成实际可冷加载 head”的实现缺口。它不能单独关闭固定特征是否足够、盲测是否改善、多 cell 协作是否提升真实任务、或是否可以普遍替代 BP 的研究问题。
