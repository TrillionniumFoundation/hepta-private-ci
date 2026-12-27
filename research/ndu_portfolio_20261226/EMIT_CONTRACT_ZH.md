# 将随机解码 Emit 纳入同一冻结联合动作表

## 1. 当前边界与本轮推进

`JointPortfolioValuatorV1::choose` 已把所有合法 refinement 放进同一个冻结 joint Bellman 动作表，执行 owner 只在整表成功后改变一次状态。
其 Emit 值仍由调用方通过 `PortfolioEmitValueV1` 提供。
本轮先修复了该旧接口的绑定缺口：除 snapshot、generation context、source 与 contract 外，`target_digest` 也必须等于估值器的冻结 target，因而不能把不同风险系数或 continuation 版本的声明直接混用。
这仍是数值身份绑定；digest 不证明输入数值确实由该风险目标算出，也不证明数据或效用来源真实。

新增的 `choose_joint_emit` 保留旧入口，并使 Emit 与每个合法 refinement 进入**同一模型、同一状态、同一 target、同一完整动作表**。
该入口限于 MP1 的一个明确研究 profile：四个 decoder 必须完成，输出质量可以随机；终端净效用可有随机质量和合同允许的随机软成本。
它没有引入 decoder 失败、超时或部分输出的终止协议，也没有把经验分布提升成人口分布保证。

相关代码为 [`joint_emission.rs`](../../codex-rs/hepta-ndu/src/joint_emission.rs)、[`joint_emission_tests.rs`](../../codex-rs/hepta-ndu/src/joint_emission_tests.rs)、[`joint_portfolio.rs`](../../codex-rs/hepta-ndu/src/joint_portfolio.rs) 和 MP1 owner [`modality_portfolio.rs`](../../codex-rs/hepta-ndu/src/modality_portfolio.rs)。

## 2. 随机 Emit 的数值合同

给定充分状态 \(s\)、冻结生成与解码条件 \(\kappa\)，令四模态联合解码为 \(Y\)，其终端净效用为

\[
X_E=G_J(Y_{\mathrm{text}},Y_{\mathrm{audio}},Y_{\mathrm{image}},Y_{\mathrm{video}};s,\kappa)-C_{\mathrm{soft}}.
\]

Emit 的固定正风险参数确定性等价应为

\[
Q_E(s)=-\frac1\eta\log\mathbb E\left[e^{-\eta X_E}\mid s,\mathrm{Emit},\kappa\right],\qquad \eta>0.
\]

四种输出的联合质量不能先拆开求边际效用再随意相加；质量与随机软成本的相关性也必须保留在同一净 outcome 样本中。
当前经验模型的每个 atom 储存 `(next_state_id, net_outcome, count)`；Emit 的 outcome 已是 \(X_E\)，不可在适配层再减一次相同软成本。
MP1 的物理 decoder MAC reserve 由 owner 独立保证和扣账。若任务目标还要惩罚计算，则该惩罚须在明确单位的净 outcome 合同中出现一次；物理扣账本身不是第二次效用扣除。
本接口沿用模型的 `FixedQ32` outcome 范围 \([-1,1]\)。若原始指标超出范围，必须预先固定变换与相应风险尺度，不能在动作之间各自归一化。

### 均值替代会翻转停止选择

设 Emit 等概率获得 \(+1\) 与 \(-1\)，\(\eta=1\)，某 refinement 的完整值为 \(-0.2\)。则

\[
\mathbb E[X_E]=0>-0.2,
\qquad
Q_E=-\log\cosh(1)\approx-0.4337808305<-0.2.
\]

把外部 Emit 均值 0 当成 CE 会提前停止；同表联合估值选择 refinement。
这不是旧接口所有调用都必然出错：若调用方已经算出同一目标下正确的条件 CE，旧接口可以表达它；问题是绑定检查不能证明调用方做过这一步。
只要净效用 \(X_E\) 不是几乎处处常数，Jensen 不等式给出 \(Q_E<\mathbb E[X_E]\)；\(X_E\) 为确定常数时两者相等，即使底层输出本身仍然随机。

### 相同边际不足以确定风险效用

取两个等概率二点质量／成本联合分布：A 为 \((G,C)=(1,0),(0,1)\)，B 为 \((1,1),(0,0)\)。两者质量与成本边际完全相同。
但 A 的净 outcome 为 \(\pm1\)，CE 为 \(-0.4337808305\)；B 的净 outcome 恒为 0，CE 为 0。
先计算 `CE(G) - E[C]` 会对两者都得到约 \(-0.1201145070\)，同时破坏了风险尺度下的净成本合同与相关性。

## 3. 专用终端的约束

令 \(\dagger_J\) 是由 net-outcome contract 派生的、与 ready-state 命名空间分离的终端 ID。
所有 Emit atoms 必须满足

\[
S'_E=\dagger_J,\qquad v(\dagger_J)=0.
\]

于是统一 backup

\[
Q_a(s)=-\eta^{-1}\log\sum_i p_i\exp[-\eta(r_i+v(s'_i))]
\]

在 Emit 上恰好退化为终端解码 CE，在 refinement 上继续使用冻结 continuation。
终端 entry 必须存在且数值严格为零；`-0.0` 数值上也是零，target 的原始位模式身份保持不变。
若终端值错误设成 \(0.5\)，上例 Emit 被平移到约 \(0.0662191695\)，足以翻转动作；因此不能只检查 target 有这个 key。
如果 Emit 指向一个普通 successor，即使那个 successor 的 continuation 恰好为零，也要拒绝，因为它没有遵守停止语义。
反过来，任一合法 Refine atom 也不能到达专用 \(\dagger_J\)：本 profile 的 refinement 经实际确认后回到 Ready，仍需后续选择 Emit 并运行 decoder。错误地提前连接零值终端可能漏掉未来 decoder 的质量和费用，因此即使目标中终端值为零也必须拒绝。
专用 terminal ID 防止数据结构上的误配；它不是对实际 decoder 已经完成的证明。

## 4. 最小接口与原子顺序

`PortfolioJointContextV1` 仅包含确切 pre-decision snapshot 和非零 generation context，不再接收外部 Emit 数值。
generation context 声明 encoder／generator／decoder 版本、conditioning、缓存、belief 与随机状态等 owner snapshot 外的充分状态；其充分性仍是模型假设。
ready-state ID 继续绑定 latent digests、预算、计数、完整 policy 和任务目标，不能复用其他 committed plan 的样本。

`JointPortfolioValuatorV1::choose_joint_emit` 按下列顺序运行：

1. 检查 host work control、Ready owner、objective 和确切 snapshot；构造现有 exact-state ID。
2. 从 owner 获取合法动作。若 Emit 合法，验证专用 terminal entry 存在且为零。
3. 将**全部合法动作，包括 Emit**交给 `evaluate_joint_action_table_controlled_v1`，一次性检查整表结构工作预算。
4. 检查返回 Emit estimate 的每个 successor 都是专用 terminal，Refine 的每个 successor 都不是该 terminal；任何不支持的合法动作、缺 continuation、数值失败或取消都拒绝整表。
5. 用 owner 指定的五动作顺序构造值表，不合法动作保持协议零；做最后一次 cooperative checkpoint。
6. 调用一次 MP1 owner `choose`；返回 `JointEmissionDecisionV1`，同时记录完整估值表、before／after、generation context、模型／target／terminal 身份与 pending 动作。

所有可返回的错误都发生在 owner 状态变更前；失败时连 output digest 槽位也保持原样。
新错误型 `JointEmissionError` 包含终端合同错误，并包装现有 `JointPortfolioError`，避免把语义错误降格为零值动作。
如果 committed policy 当前禁止 Emit，则只估计允许的 refinement，不凭空要求不可选 Emit 的训练样本；当 policy 允许停止时必须提供 Emit 支持。
Clean 或已耗尽 refinement 次数的状态仍需估计一个完整的单动作 Emit 表，不能绕过解码 CE。

## 5. 停止选择与实际输出确认是两个事件

Emit 被选中时，owner 仍按既定成本扣除四 decoder 的物理预算，状态变为 `AwaitOutputs`。
估值表中的 terminal successor 是预测模型的语义；它不能把 owner 自动设为 `Sealed`。
调用方须实际运行解码，再用当前 session、version、joint latent digest 及四个非零 output digests 调用 `confirm_emission`。
缺失输出、旧版本或错误 joint digest 均不能完成确认；确认成功后才进入 `Sealed`。
输出 digest 是结果身份记录，不会认证质量、utility、评审正确性或真实算力消耗。

若未来允许随机 decoder failure 或 timeout，就必须扩展 owner：定义可确认的失败／部分输出终态、必要 reserve、已花费成本及后续恢复策略。
当前接口不能用伪造四个输出 digest 表示失败，也不能在估值中计入一种执行层无法确认的失败终态。
模型合约中声明“必完成”不等于证明实际 backend 不会失败；这是当前研究 profile 对执行 backend 的前提。

## 6. 验证范围与剩余问题

独立测试应同时覆盖排序翻转、缺 Emit 支持、缺／非零 terminal、Emit 错误 successor、Refine 提前到终端、整表工作预算、取消、snapshot／context 不相容、policy gating 与真实 pending→ack。
均值和联合 CE 使用同一个冻结数据模型、同一 target 与克隆 owner 比较，避免因随机 fixture 不同产生假翻转。
工作预算包含 Emit atoms；分别能估完各动作不意味着整表预算足够。
取消是 cooperative checkpoint 语义，最终检查与 owner 单次变更之间不提供新的跨线程原子取消协议。

本轮闭合的是**有限经验动作表内的终端估值路径不一致**，以及由此产生的具体 stop 误判负例。
经验支持不足、未见尾部、生成上下文不足、真实 rollout 数据来源、评审器误差、critic 误差和全模型非凸训练仍需各自证据。
数值估值仍为 F64 点估计，`population_error_bound` 与 `numerical_error_bound` 保持 `None`；不能拿本轮 anytime 实验的区间直接填进原生结果。
若把后续随时有效区间接到此入口，随机 Emit 必须登记为一个受全局 alpha 分配约束的随机动作，计入该决策的合法动作数与抽样预算。只有已知为确定常数的 Emit 才能使用零宽区间；不能把当前经验均值或经验 CE 当作已知常数。
对新的 state、target 或 decoder 版本需要重新登记目标和独立／合格条件抽样，不能因为终端 continuation 恒为零就复用旧分布的置信额度。随机解码用于估值的样本也有真实成本，不能只为最终交付的一次解码 reserve 计费。
有限预算的尾部辨识下界见 [`ANYTIME_ENTROPIC_ZH.md`](ANYTIME_ENTROPIC_ZH.md)，整体训练与推理设计见 [`MODEL_AND_TRAINING_ZH.md`](MODEL_AND_TRAINING_ZH.md)。
