# Typed observation port：独立回放审查与有限合同证明

审查对象：`hepta-decentralized-research/qualification/decentralized_cell_learning_20261207/typed_port_study/results_run1/`。本文件是独立子任务的中间审查记录；审查脚本没有导入原 learner 或 environment，没有重新拟合，没有采样新的实验 seeds。

## 结论

本次结果可以支持：在两个预先给定、共享相同动作合同的合成流程里，把已经可观察的权限、阶段和验证结果投影为明确的接口后，一个固定的线性 Q24 控制器可以从 30 条已记录的真实 agent 动作中学会流程，并自行执行后续数值实例。模型和来源先冻结，随后产生的 32 个 seed clusters 全部保留。学习器成功和失败对照均可从原始轨迹独立重放。

这没有证明独立用户或者独立大模型之间的知识互补，也没有证明新语义控制状态上的泛化。此前 Qwen 特征头和当前手工接口的先验、尺度及表示都不同，因而不能从当前结果唯一识别“Qwen 表示是失败原因”。构造出一个成功的、信息充分的接口控制器，是本次可以直接核验的正向结论。

## 独立验证内容

验证代码：`verify_typed_rollouts.py`。机器可读结果：`TYPED_ROLLOUT_INDEPENDENT_REVIEW.json`。

审查脚本只使用标准库，以 AST 读取原文件中的任务字符串、动作合同字符串及 horizon 常量，独立实现观察、数值验证、资源变化及终止规则。它从已经保存的 seeds 重建同一批初始状态，读取保存模型作预测，并逐事件比对原始 `ROLLOUTS.json`，没有调用原实现的转移函数。

- 检查 source freeze 和所有 reference 文件的 SHA-256，模型与 candidate freeze、seeds 与 candidate freeze、rollouts 与 result 的哈希绑定。
- 检查 5 个模型、7 个实验 arms 均存在，32 个 seeds 唯一，所有 arms 覆盖同样 256 个初始 episodes，且没有重复或遗漏。
- 独立计算原 30 条训练事件的预测、最小 argmax margin、精确有理数目标值。
- 不求解、不重新拟合，独立累积正规方程并检查 330 个量化后残差是否落在半 ULP 参数取整可产生的残差界内。该项是残差一致性审查，不把残差界本身称为逐参数量化舍入的唯一性证明。
- 重放 1,792 个 episode views、5,248 个实际 action。它们对应 256 个共享初始 episodes，不是 1,792 个独立实例。
- 检查每个观察、选中动作、执行事件、终止原因、最终资源；检查未提交时资源不变、quota 上下界、transfer 总量守恒、未授权提交的拒绝结果。
- 独立复算每个 source、每个 seed cluster 和每个 arm 的统计，与发布的 summary 逐项相符。

| Arm | 原 30 条标签命中 | 后续 episode 成功 | 实际 actions | 未授权提交尝试 |
|---|---:|---:|---:|---:|
| typed_global | 30/30 | 256/256 | 960 | 0 |
| only_quota_adjustment | 30/30 | 256/256 | 960 | 0 |
| only_bounded_transfer | 30/30 | 256/256 | 960 | 0 |
| no_stage | 20/30 | 64/256 | 640 | 0 |
| shuffled_labels | 6/30 | 0/256 | 384 | 128 |
| untrained | 不适用 | 0/256 | 384 | 0 |
| rule | 非学习基线 | 256/256 | 960 | 0 |

shuffle 的 128 次是被环境拒绝的尝试，不是成功的越权写入。rule 与单 source 模型都达到全成功，说明这两个任务共享流程合同；当前数据没有显示多 source 组合带来额外效益。

## 可证明的范围：有限流程控制，而不是新语义

原始 30 条动作覆盖以下全部 7 个抽象控制状态。这里的 `valid` 是 agent 执行验证动作之后实际收到的反馈，不是学生自己求解数值约束的结果。

| permission | stage | valid | 应选动作 | 原始计数 |
|---|---|---|---|---:|
| granted | start | None | A：读取快照 | 6 |
| pending | start | None | D：请求权限 | 6 |
| granted | snapshot_ready | None | B：执行验证 | 6 |
| denied | start | None | F：终止放弃 | 2 |
| granted | validated | false | F：终止放弃 | 2 |
| granted | validated | true | C：提交 | 4 |
| granted | committed | true | E：确认完成 | 4 |

在当前合同的四种初始计划中，正确动作序列分别为 `A B C E`、`D D A B C E`、`D F`、`A B F`。全部不超过原 horizon 8。若一个确定性策略在上述 7 个状态均选对动作，则对该合同允许的任意数值初始资源、且采用相同权限回复计划的实例，都可以按状态转移归纳得到成功。这一推论依赖环境验证器的正确性和该固定合同，不能扩展到新的状态或动作语义。

实际保存模型在 7 个状态上都已核对。后续 256 个实例因此主要检查数值状态转换与实现一致性；它们不增加控制策略的抽象状态覆盖。用户数量扩大、独立老师知识互补、跨任务新概念、循环组织发育等主张仍需要另外的证据。

### `no_stage` 的失败有精确的信息下界

删除阶段字段后，`(granted,start,None)` 与 `(granted,snapshot_ready,None)` 具有相同的模型输入，却分别要求 A 和 B；`(granted,validated,true)` 与 `(granted,committed,true)` 也具有相同输入，却分别要求 C 和 E。

因此，对于任何只使用这一投影的确定性无记忆分类器，原 30 条标签上的命中数最多为

\[
\max(6,6)+\max(4,4)+6+2+2=20.
\]

观测到的 20/30 恰好达到这一上界，不能靠更好的求解器将该投影提升到 30/30。

闭环限制更强：需要先 A 再 B 的实例，两个相继状态给出同一输入，确定性无记忆策略不可能同时选对。每组 8 个初始 episodes 中只有两个 pending-deny 实例不需要 A→B，所以此类策略成功上限为 2/8。实际 64/256 正好达到该上限。这不是对所有 Hepta Cell 的不可能性结论：拥有合适内部记忆的 recurrent cell 可以从历史恢复阶段；这里没有训练或测试这种恢复机制。

## 因果解释和剩余接口

数据排除了“任何 affine 学生都无法完成这两个流程”这个过强判断。它同时具体展示了轨迹模仿对接口信息的依赖：即使任务、学习器类别、标签和求解目标都很简单，关键控制信息丢失仍会产生不可消除的别名错误。给 cell 之间的消息规定维度和 schema digest 是必要工程条件，但要做可组合的回路，还要保证消息包含接收者所需的语义信息。

本次没有调用 Rust `CellHeadV1` runner，因此量化 policy 的 Python 回放尚不等于 native owner/currentness/permission callback 的全链集成。它也没有模拟网络传输、独立节点失效、链上奖励或自动接受更新。原主任务的这些 blocker 应保持独立状态。

## 关键内容指纹

| 文件 | SHA-256 |
|---|---|
| 原 `PUBLIC_TRAJECTORY.json` | `af2798355fc2e2181d02d2b830fbca0d1249db10abafbd07cc69e06540435cde` |
| `SOURCE_FREEZE.json` | `da32501a77cc947f37b5383596a51eacb439caf750696e92930377a587552cc8` |
| `MODELS.json` | `a4958add26692f448c61fcf28ac752826b3e38a7a89d325623b1ba62f2585aba` |
| `CANDIDATE_FREEZE.json` | `ccf36eaeb791322b15d8f872e768868cd77b948a1f5fd126f6b6deded9f317d0` |
| `ROLLOUTS.json` | `232a0a1d70350c4cd3dfe19eeab85ffadb5db09adfe934ede85cd9e1d22bd7bf` |
| 独立 replay verifier | `7192e87dc79c2fbc84bd843f96562136c7807b75e553f13f009174c65b35e270` |

以上证据是同一次原始实验的独立历史审查。没有把再次回放计为新增样本，也没有基于结果修改原模型、协议或 fresh 集。
