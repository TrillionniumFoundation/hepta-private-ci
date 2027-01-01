# NDU 架构 V5 / Approximate Inner Gap：对 Cell 的增量审计

固定主线：`8774b736d7b4a78eee98dd594f6e3f24c14e17d9`。本次只读原文件与已有记录，不导入科学源、不运行候选/参考/模型，不创建 provider 请求；Stage11 R0 保持冻结。

## 结论

这批增量推进了**固定目标下的数值控制理论、显式误差预算和研究接口**，没有证明全局 NDU 已接入普通 Agentd，更没有闭合持续 RSI。最有价值的新结果是：完整可行模型 P0 即使不是当前最坏律，其同点超梯度仍可用于稳健目标的全局上界，但必须显式支付内层误差。当前 Gap 核消费已给定的可靠界，不产生这些界，也不执行 NDU 求根、真实生成或学习。

截至固定主线，原 `cell.rs::decide_cell` 仍按允许候选的正激活值选一个输出，再赋予该项 1,000,000 PPM；`ndu_snapshot_digest` 进入来源和 tick 身份，不代表调用通用 NDU。当前 `research_joint_portfolio.rs` 也仍是明确 opt-in 的 entropic 研究入口，没有安装到普通 dispatch。两份源码分别与架构说明所引 blob `6d73fd5a3aca796a641265f447b0e9567698573d`、`c17db24407659289285e2c3fc6e6def03346a70f` 精确同身份。[Cell 原入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-neuron/src/cell.rs)；[研究组合入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-agentd/src/research_joint_portfolio.rs)。

## 1. 到了哪一层

| 层次 | 固定来源中的真实状态 | 不能由此推出 |
| --- | --- | --- |
| 架构与模型合同 | 共同状态包含真实隐藏状态、生成历史、预算、时间、信念、模型/缓存 owner 和随机状态；区分分配量、选择概率与内容融合权重；明确单次 decoder 必须 terminal | 编码同维不等于跨模态语义对齐，Cell one-hot 不等于连续资源份额 |
| 近似内层数学 | 固定非空模型集合 C、凸紧 W、凹的同版完整模型目标及共同值域下，保留 `U0-L`；原独审为 32 项人工检查通过 | 真实 P0 可行、自然数据覆盖、真实梯度盒、全神经联合训练凸性 |
| 精确 Gap 小核 | `compute_gap(value, work)`、严格 Fraction、K=1..4、512-bit 输入/8192-bit 中间门、128 逻辑操作帽、绝对期限；完整有符号顶点计算，返回 DENY_ALL | NDU 根或梯度已经求出；标签认证 law/fee/model；合作式 5 秒门等于抢占/物理成本保证 |
| Gap22 资格封装 | 45 原件的 source acceptance；计划 22 候选（8 返回、14 拒绝）及其后 8 独立参考；119 原件先封存，正常 180 文件 | 22+8 已经运行或通过 |
| 已有实际元数据工作 | 原 job `1a2cdc5cd63-13a23-5976` 终态 exit 0；16 旧核逐字一致、13 新 Python AST、清单/patch 检查 | 候选导入或数值资格。该记录明确 candidate/reference/source imports/fixture 都是 0 |
| 其他有限数值分支 | 架构文件记录 M20、Unsmoothed32 及两个普通核已有实际结果；它同时保留其他待执行/未知分支 | 本次未重新核这些科学归档，不能把架构汇总代替本轮原始结果验收 |

以上范围直接来自 [架构说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/research/ndu_portfolio_continuation_20261229/CONTROL_ARCHITECTURE_V2_ZH.md)、[Gap README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/research/ndu_portfolio_continuation_20261229/approximate_inner_gap_qualification_v1/README.md)、[源码接受](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/research/ndu_portfolio_continuation_20261229/approximate_inner_gap_qualification_v1/reviews/ROOT_SOURCE_ACCEPTANCE_V1.json) 与[实际元数据记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/research/ndu_portfolio_continuation_20261229/approximate_inner_gap_qualification_v1/reviews/ROOT_METADATA_REVIEW_V1.json)。元数据通过与数学独审是各自有限的事实，不重标为科学执行。

## 2. 新数学结果解决的具体错误

设同一冻结目标为 f(w)=inf(P in C) V_P(w)。给定可靠 L<=f(w)、真正可行的完整 P0、同点上界 V_P0(w)<=U0，以及包含某个有效完整超梯度的盒 G：

- 在 epsilon-simplex 的所有顶点上计算有符号支持上界 S_G。
- 全局上界为 U=min(0,U0+S_G)。
- 返回 gap 为 Delta=U-L，内层误差 E=U0-L 单独保留。

这里 P0 可以不是最坏律，但必须真正属于同一完整 C。分别合法却违反共享参数约束的行不能拼成上界见证；不同点或不同模型的梯度坐标也不能拼成有效向量。原解析反例中，非活跃的乐观模型产生 S=0，但稳健目标仍有正 regret；E 正是不能删除的部分。提高数值精度不能修复这一模型错误。

源码确实实现了上述消费端：保留负方向的 lower 梯度、所有乘积与累计、首个最大顶点、未截断 U0+S_G、E 和 Delta；只有具有共同值域依据的最终上端使用 min(0,·)。反序或不一致界直接拒绝。输入中的五个标签与 epoch 仅是调用者声明；physical_model_feasibility、calibration_coverage、physical_cost 仍为 None，execution_permission 为 DENY_ALL。[原理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/research/ndu_portfolio_continuation_20261229/approximate_inner_gap_qualification_v1/core_source/basis/APPROXIMATE_INNER_GAP_THEORY_V1_ZH.md)；[原独审](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/research/ndu_portfolio_continuation_20261229/approximate_inner_gap_qualification_v1/core_source/basis/INDEPENDENT_MATHEMATICAL_REVIEW_V1.json)；[核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/research/ndu_portfolio_continuation_20261229/approximate_inner_gap_qualification_v1/core_source/science_repo/approximate_inner_gap_v1/kernel.py)；[输入/输出合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/research/ndu_portfolio_continuation_20261229/approximate_inner_gap_qualification_v1/core_source/science_repo/approximate_inner_gap_v1/contract.py)。

## 3. Control、Value、Decision 的具体分工

当前代码已有七个 family 和十一种 role；Value、Decision、Planner、Router 都属于 Control family。角色 wrapper 将 scope/objective/bundle 与原 typed kernel、原 journal 绑定，`step` 仍委托底层 K；改 role 名字不会自动换成 NDU 算法。本增量不要求再增一组固定细胞类型。[当前 role 实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8774b736d7b4a78eee98dd594f6e3f24c14e17d9/codex-rs/hepta-neuron/src/cell_role.rs)，blob `fd0229f19f01c224867160fd4e90edfcca3c3108`。

| 现有责任 | 可落实的新内容 | 必须保留的边界 |
| --- | --- | --- |
| Prediction / Predictor | 估计执行时可见状态上的完整联合后继、质量、时长和费用；给 Value 提供同版统计来源 | 预测校准与风险偏好分离；边际均值不能代替联合律，未知覆盖不填 0 |
| Control / Value | 固定目标版本，产生 L、可行完整 P0 的 U0、同点有效梯度盒，以及数值/模型/统计误差账；再消费 Gap 核 | 值区间和证据来源要比标量激活更丰富；当前 Gap 核不会自动生成任何前提 |
| Control / Decision | 对原 owner 的完整合法动作表消费向外价值区间，比较可接受 gap/成本，再输出明确的离散选择或资源方案 | one-hot PPM 不当作资源份额或效用梯度；选择概率与校准 propensity 仍各自有合同 |
| Verification / Evaluator | 核同一 P0、点、完整候选、误差和实际结果；把独立观测绑定原已提交 receipt | 不是把自声明 CallerScope 当认证，也不是自评得分替代真实结果 |
| Action / ActionProposal | 由实际 backend 执行 initialize/advance/readout/terminal，回送原身份 ACK 与真实成本 | 预测表、NDU 值和 digest 都不能作为已执行 ACK；签名或 Cell tick 不当物理 effect clock |
| Learning / Plasticity | 将真实 outcome 送回更新，形成新模型身份并重新估计/回归/比较 | 旧目标/模型/校准上的 gap 不自动迁移到新权重；失败回滚和最终采用是独立决定 |

现框架的 typed state、sealed kernel、预算与原 owner/CAS/重放可继续承载这些责任；主要缺口是**数值证据与真实执行端口的合同和组合**。不应为了展示一个全局控制器而另开 writer 或绕过原 pending/ACK。若要在 Cell 内承载新的 NDU state/interval 算子，需要显式 kernel/profile/port 版本和有界编码，不能无声改写既有 Sparse/Temporal 状态含义。

## 4. 剩余接口，按真实依赖顺序

1. **固定控制问题的来源对象。** 将目标版本、效用尺度、费用单位、时间合同、完整模型集合/参数耦合、模型/encoder/缓存/RNG 版本、当前原 owner 状态和完整合法动作统一绑定。架构的方差率缩放、未缩放方差和随机持续时间半 Markov 是三种不同目标；不能共用一个未区分的 ndu digest。
2. **真实 NDU 值与梯度生产者。** 在同一个原始输入/点/完整 P0 上输出可靠 L、U0 与 gradient box；稳健下界需来自有效外包最小化或已证向外递推。当前 GapInput 只有声明标签和给定有理数，缺上述来源证明和实际消费适配。
3. **P256/宽联合律到原 owner 候选表。** 架构记录的 P256→Q32 与最小 NDU→MP1 包仍是源码独审/待普通测试。还需实际运行、跨 Python/Rust 上下文解析、完整合法目录及转换误差账。Q32 gap 增宽不能省略；scope 字节相同不能替代 owner 当前认证。
4. **普通调用路径的明确接入。** 现 `ResearchJointPortfolioV1::decide` 固定 entropic profile，外部提供 emit value；它没有成为 P256 隐式 NDU 或普通 Agentd 默认 provider。真正接线要由既有配置/调用者选择明确新版本，继续原 deadline/cancellation/currentness/签名与 receipt 保留语义。
5. **真实后继与成本闭环。** 原 owner 扣费记录 pending 后，backend 真正推进或终止，按原版本和原 pending 回 ACK，才更新统计。预测的后继、预估费用、逻辑计数与真实时间/RSS/能耗分别留存；不免费重试失败。
6. **新模型采用与持续更新资格。** 固定训练/验证/测试与独立效用基准，更新后建立新身份、重新校准联合律和误差，再在共同预算下比较、采用或回滚。当前固定有限模型的条件最优性不覆盖 encoder/HCSN/decoder/偏好共同变化的非凸训练。

因此，较近的可验收目标是“一条固定目标、固定模型、真实 owner、真实 generator 和有界误差的控制回合”；全局 NDU 的广义系统主张与持续 RSI 需要随后由真实任务收益、变化模型下的再资格和长期闭环支撑。

## 固定来源身份

| 原件 | Git blob |
| --- | --- |
| CONTROL_ARCHITECTURE_V2_ZH.md（本次架构增量） | 267cc00fba07c4d465b5c99d584b00bdf044c660 |
| approximate_inner_gap_qualification_v1/README.md | d723f36dd351d865bfced7a2839c05ee6e6309e8 |
| reviews/ROOT_SOURCE_ACCEPTANCE_V1.json | 12c05d64e8682a4f02b94154d3434038f5c8e38f |
| reviews/ROOT_METADATA_REVIEW_V1.json | bcc3d0c6113f62f1f2c1e01b8919b6d46e380d2d |
| core_source/METHOD_AND_BOUNDS_V1_ZH.md | 7a232c1d7487b5cca39df8b1f2a975c7367547cc |
| core_source/basis/APPROXIMATE_INNER_GAP_THEORY_V1_ZH.md | ad849889d6ccf4b30141063b6334831131387f3e |
| core_source/basis/INDEPENDENT_MATHEMATICAL_REVIEW_V1.json | 9edd7dee380697ca2139f08868ad8f2cbbdd354d |
| core_source/science_repo/approximate_inner_gap_v1/contract.py | 3e6e3618a7cbe0779220357cd5c7ea41aead442c |
| core_source/science_repo/approximate_inner_gap_v1/kernel.py | 2abd3c32ebdb1ca14c7e042d776d9ee5d71bbff9 |
| codex-rs/hepta-neuron/src/cell.rs | 6d73fd5a3aca796a641265f447b0e9567698573d |
| codex-rs/hepta-neuron/src/cell_role.rs | fd0229f19f01c224867160fd4e90edfcca3c3108 |
| codex-rs/hepta-agentd/src/research_joint_portfolio.rs | c17db24407659289285e2c3fc6e6def03346a70f |

本次没有替既有数学独审重新计数，没有运行其他线程的科学计划，没有将源码接受升级为运行接受。
