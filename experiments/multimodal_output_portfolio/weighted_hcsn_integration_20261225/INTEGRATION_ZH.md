# 完整 HCSN 状态与 weighted implicit NDU 的最小适配

日期：2026-12-25。本片使用固定源码与显式合成输入，闭合 **原 400 坐标 QVI → 原 8 维偏好输入 → 非均匀 implicit driver → 原物理反向链**。它直接调用冻结的联合目标终端和 VJP，没有另写终端 solver。实际序列化媒体反馈、可部署的目标律估计和完整 actor 递归仍需后续接入。

## 1. 已实现的具体接口

`hcsn_weighted_adapter.HcsnWeightedAdapter(qvi_module, weighted_module)` 接受调用方已加载的原模块，逐 SHA 核对 QVI 与 weighted driver。适配器本身只导入标准库；原 QVI 仍使用既有 NumPy。本地资格导入完整原条件目标闭包，经过所有原 `conditional_dependencies`、`innovation_dependencies`、`base_dependencies` 的源码/资格检查，没有放宽旧 admission。

| 调用 | 输入与输出 | 梯度职责 |
| --- | --- | --- |
| `HcsnWeightedAdapter.forward` | 原 `q.State`；每行两个 child 值或合法 `None`；显式条件观测概率；声明 continuation box；当前确定性费用 | 原始完整状态先按原合同校验，读取八个边界并构造 frozen preferences |
| `HcsnWeightedAdapter.pullback` | 上述精确 owner 的 `StateStep` 与逐行 value cotangent | 返回 400 词局部状态 cotangent、两 child cotangent、概率 cotangent、当前费用 cotangent |
| `HcsnWeightedAdapter.qvi_cotangent` | 上述 cotangent 与原状态模板 | 按原字段次序返回真正的 `q.State` cotangent，直接用于 `q.pullback(..., terminal=...)` |
| `physical_chain.evaluate` | 固定形状的合成可见输入、小参数、原 frozen law provider 与 terminal 模块 | 执行真实物理推进、原 42 输出 head、原联合终端及完整链式求导；用于本片资格 |

单个批量状态必须保持 `boundary[N,8]`、`active[N,8,40]`、`age[N,8,8]`、`escape[N,8]`，全部为有限 F64。展平次序是 8+320+64+8=400。每 Cell 的 active+age+escape 质量为一；边界区间、非负容差和质量误差阈值全部由原 `State.validate()` 决定。没有把旧自然任务的 16 维 carry 填充为 400 维，也没有重新归一化状态概率。

原偏好输入准确为

\[
f_i(S)=2(b_i-\mathrm{LOW})/\mathrm{SPAN}-1,\quad i=1,\ldots,8.
\]

`weighted_implicit_feedback.coefficients_from_features` 使用原固定 8×3 权重和 sigmoid，随后 `implicit_bernoulli` 返回偏好输入梯度。适配器把该梯度乘 `2/SPAN` 加到父状态的八个 boundary 坐标；其余 392 个直接项为零。这只描述当前偏好网络的局部路径。两个 child 的完整 carry 梯度随后经原 `q.pullback` 汇入父状态，active/age 因此具有非零梯度；不能把局部零项解释成物理质量分布无关。

本片保留原节点信息结构：8 个 boundary readout、5 个 encoded input 和 2 个时间/预算特征构成原 actor 的 15 维输入。完整状态被物理算子保存，不等于原 actor 已观察全部 400 坐标或已证明 8 维 readout 充分决策。

## 2. 与原研究的实际调用点

| 层 | 固定文件及函数 | 精确形状与语义 |
| --- | --- | --- |
| 输入编码 | `all_boundary_core.prepare`；`controlled_qvi.SHAPES` | masked `N×64` → affine/tanh `N×5`；encoder 参数 `64×5` 和 `5` |
| 初态 | `qvi_batch.initial_state` | body `76`，输入 `N×5`，adapter `8×6`；边界初始化与 B3 active deposit 同时建立 |
| 持续推进 | `qvi_batch.rollout` / `step` | 原 8 Cell、40 active bins、8 age bins；每个被声明的 refinement 正好 16 ticks；从已有完整 state 继续 |
| 偏好输入 | `all_boundary_core.readout`；`innovation_driver.preferences` | 当前八个 boundary 的固定归一化，不使用 hidden innovation sign |
| 原 actor | `innovation_core.forward`；`innovation_objective.actor_pullback` | `actor_w[15,3]`、`actor_b[3]`；动作是 Emit/A/B，原 floor-softmax score 链必须保留 |
| 物理创新 | `innovation_core.forward` | 同一 action 的 `OFFSET*tanh(driver_raw[action-1]±DELTA)`；两条真实后继，不是两个 actor action |
| 原输出头 | `features @ head_w + head_b` | `head_w[8,42]`、`head_b[42]`；10 个 token logits 与 32 个缺失像素 logits |
| 联合终端 | `conditional_terminal.terminal` | logits `N×42`、可见图像 `N×64`、联合律 `N×K` 与 image support `N×K×64`；未知实现 target 不进入生成器 |
| 联合终端 VJP | `conditional_terminal.pullback` | 返回 output、copy、law logits、support image 四条 cotangent；原函数只接受对负效用的非负 loss credit |
| 条件律输入链 | `target_law.FrozenAffineLawMap.bind/pullback` | 明确的合成可见输入律映射；不等于拟合或校准过的真实 posterior |
| 物理回传 | `qvi_batch.pullback` → `initial_pullback` | 前者返回 body、逐 tick 输入和完整起始 carry；后者单独回传 initial deposit、初态 adapter 与输入 |

上述 HCSN、actor、innovation 源码固定在 `887c7e8139cacac1f154e58485311b3a47608164`。联合目标 source 为 `d062b73b645cf53987694813db3e3afd94c9e99c`，其资格结果为 `0b110a34dcca4b2c84946009edd80248f28f5914`。本片保存并核对后者的完整 57 项依赖闭包；`REFERENCE_CLOSURE.json` 沿用新 finite solver 已发布的清单。

## 3. 完整 VJP 如何汇合

对当前 parent 的 weighted value，局部回传分为三类：偏好输入 `features`、两个 `children`、以及 `probability_plus`。父物理状态的最终 cotangent 需要合并

\[
\bar S= Df(S)^\top\bar f+Dp(S)^\top\bar p
       +\sum_o D_S\Phi_o(S)^\top\bar S_o.
\]

第一项由本适配器提供；第二项只能由实际概率提供者回传，不能默认概率与状态无关；第三项通过每条真实 QVI segment 的 `q.pullback` 返回并相加。对初态还要调用原 `q.initial_pullback`，它包含 boundary 到 B3 deposit 的链，不能只把 boundary cotangent 传到初始 sigmoid。

本片物理资格把两条 child 的原 42 输出头送入 `conditional_terminal.terminal`，对一个明确的三原子联合目标律积分。该函数的 `pullback` 返回负效用的非负 loss credit VJP。为了核对有正有负的线性微分探针，本片对 utility cotangent `b` 使用

`loss_vjp(max(-b, 0)) - loss_vjp(max(b, 0))`。

它严格复用原函数，没有给原接口传负 weight，也没有另写一套 token/image 终端导数。得到的 `output_bar` 回到 `head_w/head_b` 与 child readout；`copy_bar` 直接加到输入；law logits 与 support image cotangent 经原 `FrozenAffineLawMap.pullback` 回到真正可见输入。冻结偏好权重不参加训练，但偏好输入仍必须求导。

本片的观测概率来自显式合成函数 `sigmoid(features @ signal_w + signal_b)`；两条后继都是同一 action A 的原 ±DELTA 物理创新。它不是 A/B action probability，也不是拟合的媒体观察核。合成目标律只依赖初始可见输入，因此这两条内部创新并没有产生关于未知 target 的新信息；不同后继可以改变可达输出，但不能据此宣称获得了真实信息收益。

若未来观测确实携带目标信息，必须提供联合的 `K(o | Y,S,a)`，先得到可见 outcome 质量，再更新条件目标律。旧 `innovation_core.identical_public_state` 可在其“同 parent、action、clock、共享输入/goal”假设下检测完全相同的物理后继；新增 belief 和输出缓存以后，结果类还要包含这些公开状态。不能只保留两个不同的私有 sign 标签，就给同一可见结果赋两个不同 continuation。

### 费用与停止

当前 edge 的确定性费用仍在 implicit driver 之后扣 `17×PRICE`；child 自己的 Emit 已扣 `3×PRICE` 后才进入 parent。适配器还返回当前费用 cotangent `-value_bar`，供有明确依赖的费用提供者继续回传。不能重复扣 child fee，也不能借用 entropic CE 平移性把 child fee 挪到非线性 cubic parent 外。

本片执行的是 **generation 1 的 continuation 微分探针**：剩余 20 单位恰好覆盖当前 17 单位与 child Emit 3 单位。最开始的一段 held-input QVI rollout 用于构造合法的 parent 状态；它属于合成物理 fixture，不被说成已执行原 21 节点 actor 树中的某条选定路径。其实际计算仍完整计入资格调用数。此前已经发生的 encoder 和阶段费用不在这个 continuation 中重新计入；本片没有构造从最初输入开始的完整两层递归 root。

`row_bars=(0.7,-0.3)` 是为检查 VJP 线性性而固定的标量探针，不是 pooled CE 的上下文权重。真正接入全局目标时，应让原根算子产生 value cotangent，再进入这个适配层。

## 4. 原 actor 是否可以直接使用

**参数形状可以保留；求值与训练函数不能直接替换。** 原 `innovation_core.forward` 仍能产生 `15→3` 的 actor logits，但新的值计算需要一个明确的新 connector/profile。

| 差异 | 现有接口 | 必须显式处理的变化 |
| --- | --- | --- |
| batch | 原 `implicit_pair` 接受 `N×2` 和 `N×8`；新核是 scalar | 本适配器逐 row 返回 batch 结果与同次序梯度 |
| action 与 observation | 原 actor 是三个动作；原物理创新概率各 1/2 | 每个动作单独提供二结果条件律；不从三动作概率直接取一个数充当 observation law |
| reach | 原 forward 每条创新边减 `log(2)` | 非均匀新 profile 必须用实际 outcome 质量；零质量事件不得生成 ghost child |
| 端点 | 原固定 21-node 图包含两条创新 | `p=0/1` 时 absent child 必须 `None`，概率 VJP 为 `None`；需另定可变支持的 rollout，不可伪造零梯度 |
| monotonicity | 原均匀核有其固定条件 | 新核显式检查 continuation box 与 `2*A*R<1`，不能夹断 child 值来通过 |
| actor VJP | 原 floor-softmax `actor_pullback` | 该 score 链仍需保留，并在旁边增加 observation-law VJP；本片没有训练 actor |
| 状态可见性 | 原 actor 只读八个边界与公开 context | 如需全状态最优策略，须补足 belief/质量分布等信息或限定策略类；本适配器没有证明充分统计量 |

因此不能把 `weighted_implicit_feedback.implicit_bernoulli` monkey-patch 到旧 `innovation_driver.implicit_pair`，保留原 profile 名和 checkpoint 身份后就称为同一研究。旧路径应继续可回放，新路径另行冻结数值域、信息合同、概率支持和成本。

## 5. 与已经存在的 finite terminal solver 对接

新 `finite_terminal_solver_20261225` 已有 `joint_law_adapter.from_joint_law`、`finite_solver.solve`、`settle_emit`、`solver_adjoint.finite_pullback`。应直接使用这些接口；本片没有重复实现 solver。

1. `from_joint_law(observed, law)` 创建联合律问题。原 32 missing pixel 桥的候选数 C=10，输出初值形状 `N×C×32`。若初值来自现有 `head_w[8,42]` 的 32 sigmoid 输出并复制给所有候选，必须将 `FiniteBars.initial` 沿候选维求和，再乘原 sigmoid 导数，回到 head 与完整 QVI 链。
2. `solve(problem, plan, initial)` 执行原定有限迭代和全部候选计费；`settle_emit` 返回已完整扣费的 `terminal_value[N]`。它应成为 weighted parent 的 child，不能先送入 driver 再从 parent 外扣 solver 费用。
3. `EmitSettlement.cotangent` 已绑定 solver 自己的均匀-context entropic 根损失。把 solver 当作某个非熵递归节点的 child 时，不应直接复用这份根权重。应取上游实际 child utility cotangent `b[N]`，建立 `N×C` 零矩阵，在所选 candidate 填入 `-b`，调用原 `finite_solver.cotangent(result, value_bars)` 后再 `finite_pullback`。负号来自 `terminal_value=-(F+fee)`；常数 fee 无参数导数。
4. `JointImageBridge.pullback` 返回复制项、law logits 和 support cotangent；若采用其真实声明的 frozen input map，再调用 `bridge.total_input`。这些链与外部初值回传并列，不能互相替代或重复加根 CE 权重。

候选并列时继续使用原 unique-branch 守卫。solver 的扫描、迭代、比较与渲染 tariff 可能远大于当前 QVI cap38；新预算必须容纳新增费用，不能把整个 solver 计成旧 head 的两个单位，或删掉未选候选的费用。原 cap38 不在本片中变动。

本片资格实际调用原 `conditional_terminal`，没有执行 finite solver 的新迭代；上述是根据已发布函数签名给出的下一项直接接线方案。

## 6. 自然四模态实际 feedback 还差什么

自然 memory 的实际调用路径已经存在：`memory_rollout.generate/_generate` 调用 `model.head`，经过 `memory_codec.compose` 或原 `codec.emit/decode`，再由 `codec.feedback(mode, decoded)` 得到16个 F64反馈数，调用 `StatefulPhaseMedia.observe(..., kind="serialized_feedback", payload=raw)`。target 只在后续评分出现。这些调用点可以复用，但对象不能直接交给当前 HCSN adapter。

| 自然字段 | 现有合同 | 与 HCSN 的接口缺口 |
| --- | --- | --- |
| encoder | `embedding[4,768]` F32、`mask[4]`，旧 stem 产生 `h[16]` | HCSN 接受 `N×5` 与 `8×6` adapter；需新增有版本映射 |
| carry | `physical[1,2,4,2]` F64，共16词 | HCSN是400词质量律；owner/type/layout不兼容 |
| heads | 文本 `64×257`，RGB3072、PCM16000、video12288 | 当前小任务头只有42输出；复用自然head需新16维decoder readout与checkpoint绑定 |
| actor | 4种 refinement 与 STOP，共5动作 | 当前HCSN是 Emit/A/B，共3动作；参数尺寸和语义不兼容 |
| feedback | actual decoder 导出的16词和独立payload字节 | 需声明如何更新belief、cache与HCSN的5维held input |
| 当前投影 | 16state+5action+16feedback+3remaining+4mask=44，投影到单个held input | HCSN有5维drive，旧44权重不能无定义地重用 |
| 终止 | 首次反馈推进4个旧macro step；最后输出不再推进 | 新QVI时域要绑定原16tick计价；最后输出不得加无用physical step |

下一 owner 可定义为显式的新 `NaturalHcsnOwner`：保留媒体、codec与可见内容复制，新增输入→HCSN初态、HCSN→原16维decoder输入、公开feedback→5维drive的映射，以及匹配四模态动作的controller。HCSN的8/40/8物理维数可以完整保留；改变的是外围接口与训练参数合同。旧 `StatefulPhaseMedia` 保留原owner/type检查，新owner不伪装成旧carry。

实际codec含argmax、整数计数和量化，不能自动获得连续反向导数。现有 `memory_soft.decode` 用15段归一化均值加常数形成16词 differentiable feedback，是明确surrogate；其梯度与actual serialization质量要分别核对。真实feedback核还需绑定actual payload、可见结果类、条件质量/目标律及费用，本片合成signal不能替代。

自然科学源为 `a20f39b0358bfd516f9cd217b08cdde7f583448b`，原owner来自 `bfffb444e74313430427877dc5c433e64942b266`。本片只读相关源码，没有执行自然模型或读取私有bank。
