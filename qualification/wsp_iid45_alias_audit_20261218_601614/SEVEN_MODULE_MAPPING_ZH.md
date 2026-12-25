# 七个模块的证据层级与 head 编辑边界

这里区分三个模型：Fit53 是冻结 85→48 body 加 Q147 / Belief49；HCSNQ001 是166参数的动态双通道原型；Pocket4 当前模型是 Laya / ModernBERT 加 PRICE 与 ACT/ESCALATE 适配器。三者的参数名、动作含义和质量指标不能互换。

| 模块 | 当前证据能定位的层级 | head 编辑的能力与边界 |
|---|---|---|
| 状态表示 | Fit53 已有 charge 输入列的因果编辑与固定 hidden49 审计。相同 hidden 和合法 mask 强制共享 head 的分数与 tie-resolved 动作相同。 | 可调整可见特征的读出；不能从丢失的信息中还原状态，也不能让完全相同的表示产生相反标签。charge 在 future-net-utility 定义下可能是无关的已发生费用；若全局目标依赖财富或历史，它未必可删除。当前 iid45/state23 的有限恢复未发现另一个同字节别名，不能套用一般别名障碍。 |
| First-Passage | HCSN 的有限网格、active/escape 质量与边界通量有原生实现和资格检查；不是从端到端损失倒推出算子有错。 | 固定 body 的末层编辑不能改变首达时间、质量传输或状态维度。有限离散算子的通过不等于对任意连续 PDE 和分布的误差为零。 |
| Reset | `law_step` 中 age 队列、释放质量及新边界坐标的存入属于动态系统语义。 | readout 无法修改 reset 时钟、释放位置、FIFO 过程和 escape 账本。若这些语义错误，需要更改 operator/body 并重新求值，不能用旧 hidden 的 head 证书遮盖。 |
| Call / Put 双通道 | Fit53 两个终止分数为同一 Belief logit 的 `-tanh(z/2)` 与 `+tanh(z/2)`；HCSN 内部则是 Call/Risk，Pocket4 是 ACT/ESCALATE。 | Fit53 的两个终止分数不是可独立修改的两个自由 head。STOP=0 不可能以正 margin 同时超过这对相反分数。这个局部 witness 不可行性不等价于根价值 floor 无解；其他策略或零间隔 tie 可以不同。 |
| Belief | 可以检查固定表示上 logit 的校准、信任域和终止价值依赖。Pocket4 训练温度与部署概率作用域已核清。 | 修改49个读出参数可改变 logit；不能补出输入没有的信息。冻结 BP4 Belief 的 Q147 子问题也不能修复 Belief 本身。training-only 温度2688.915不等于已部署概率校准，base温度buffer实际为1。 |
| Continuation Q | 真实设计161保存证据给出 iid45/state23 的 WAIT→READ 首次分歧，两个 law 到达质量均为1；固定任一端点后缀，后缀差精确为0。 | 已定位到此处动作选择造成全部该世界的 A3/BP4 差值。只改这个策略状态即可恢复 A3 根值是一个精确策略反事实；共享147权重能否实现、对其他状态有何影响仍需单独证书，不能把策略反事实当成已完成权重修复。 |
| NDU / 全局价值控制 | 设计161通过 floor 的 A3/BP4 在此前独立生成的128世界上分别有16/12个世界低于 max(P,R)；两种 law 是同一世界的配对评估。当前 Laya PRICE-only utility 对固定数据上的纯 ACT 末层有效编辑保持数值不变。 | 设计约束成功不是新分布保证。若 ACT 改善应获得全局奖励，需要绑定真实结果来源的新 utility / episode 合同；现有 head 编辑不能凭空把 ACT 成本写入 PRICE-only 目标。数据时效、未来评估窗口和服务资源也不属于权重可修复对象。 |

## 相关数学边界

固定表示 h 与 Belief 后，学习动作1/2/3的分数为三行线性读出。给定一组希望保持的动作与固定 witness，分数间隔可写成 Q147 的线性不等式，因此可以用凸可行性或最小修改问题验证。完全相同表示是其中最便宜的一种必要检查；没有相同表示不证明所有线性不等式同时可满足。即使一组逐状态标签有 Farkas 不可行证书，根价值 floor 只要求总价值，允许其他动作组合，所以也不能据此宣称根价值问题无解。

Fit53 中若 t=tanh(z/2)，STOP 正间隔要求同时满足 `0−t≥m` 与 `0+t≥m`。相加得 `0≥2m`，与 m>0 矛盾。这是参数化的确定限制，不是梯度优化器失败。

HCSNQ001 共166个参数，其中前76个改变动态 body，后90个是8→10带 bias 的读出。90参数读出补丁无法改变动态body的局部流、边界或初态。AGE=8、RESET=0.2、DT及FIFO移位属于算子代码中的固定配置/语义，不应暗示前76个权重就能修改这些规则。已有算子检查只能支持相应离散配置和输入的结论。

Pocket4 ACT 的固定初始化为随机非零A、B=0，父模型缺少ACT张量意味着有效BA=0，并不构成两个因子同时零初始化。最新两行B互为相反数；有效更新只改256输入维度的前64列且rank为1。这个受限结构是可行编辑空间，不能说任意128个有效坐标都可独立设置。

## 当前源码与证据路径

- `qualification/wsp_checkpoint_graph_audit_20261217_77ebb/fit53/methods/charge_causal_intervention.py`
- `qualification/wsp_fit53_matched161_autograd_20261217_2a7_v2/source/reach_constraints.py` 的 `compile_choices`
- `codex-rs/hepta-neuron/src/hcsn_qvi.rs` 的参数布局、`law_step`、`phase_observations` 与读出
- `codex-rs/hepta-ndu/src/scoring.rs` 的 Pareto / Q32 规则
- `qualification/wsp_saved_first_divergence_application_20261218_601614/RESULT_ZH.md`、`ONE_STEP_RESULT_ZH.md` 及各自原始 RESULT / receipt
- `qualification/wsp_matched161_fresh128_recovery_20261218_6016/README.zh-CN.md`：此前已完成原实验的恢复核对，没有新生成128世界
- `qualification/wsp_checkpoint_graph_audit_20261217_77ebb/price_act_objective_boundary/PRICE_ACT_OBJECTIVE_BOUNDARY_ZH.md` 与 `SOURCE_BINDINGS.json`
- Trader `research/neuron_learning/laya_cell/resident_model.py`、`resident_train.py`、`native.py`、`price_brier_contract.py`；实际安装 `resident_model.py` SHA256为 `5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb`

本映射没有新 Actor、优化器、世界或候选；它汇总已定位的层级与证明适用范围。源计数已独立更正：BP4原最终输入是272组、981条score比较、544条belief-trust与1条radius，共1526条约束。它没有把别名v1失败或v2状态未知算成完整实验成功。

## 2026-12-18 后续冻结证据补充

已有另一项完整 Q147 对照现在确实用共享权重把 iid45/state23 从 READ2 改为 WAIT1，两 law 根增益精确等于上述 one-step 反事实；该候选却同时伤害 validation_00、ood_09、iid_21、iid_05 四个世界，被逐根不劣 BP4 门拒绝。因此“此状态能否通过权重改变”已有肯定实例，“能否同时保全所有设计根”仍是不同的问题。该候选 SHA256 为 `a9324c360dba72b18e30fd30175176ed5b7b85b1d3937fcec6e28005b44b8e9f`；它是已执行的固定 Belief / 向 R 收缩结果，不属于后续新 BP4 中心修复。

新 BP4 中心准备工作已从同一冻结完整图构造 π* 的两 law 分别正概率闭包后并集，得到1387保护状态、3423含Q比较、1138固定比较。目标 WAIT 新增5个旧BP4未达后继。独立 HIA322次闭包和保存图实现的完整策略 SHA均为 `63b13d6f1d823560011194862fd22baaf0c7faf5b8ed8120d4fcafafa76101ad`。当前平台保护输入的1387个 H49+mask+固定终端word key全部唯一；没有精确别名冲突仍不保证线性内域可行。此补充只引用已经完成的0 Actor/solver预检，尚不把新的最小距离修复或匹配2048-step训练算成完成。

实际 Actor 的终端score以 clipped sigmoid 与 FP64运算形成；`±tanh(z/2)`表示未触发clip时的理想数学关系。所有部署证明仍应使用原实际word或经过证明的误差包络，不能把理想解析关系当作未经核验的浮点字节相等。
