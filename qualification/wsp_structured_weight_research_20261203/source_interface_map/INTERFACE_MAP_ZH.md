# 实际源码接口、可编辑权重与未绑定的数学语义

这是一份**固定源码的接口核对**，没有新模型运行、图生成、数值回放、训练或参数编辑，也没有读取 fresh128 数据。对象是已经绑定完整 SHA `cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b` 的 fit11 renewal 研究模型。它与 pocket4 的 Laya/ACT 模型属于不同执行路径。

本文逐项说明：已有权重程序到底改变什么，哪些数学概念仍没有接到这个实际路径。不能仅凭 `renewal`、`belief` 或 `NDU` 名字推断能力已经实现。原始 Python 来源 manifest 为 `3e6b151f79d9517566a9ac6b6095804c8cabbf4ff8e08cc1d7840937bb8d29f6`；完整文件、SHA、函数范围与 Rust 对应源记录在 [SOURCE_EVIDENCE.json](SOURCE_EVIDENCE.json)。

## 1. 六类问题的具体接口表

| 作用 | 实际输入、函数和输出 | 当前 Q147 编辑能改变什么 | 尚未绑定或需要独立证明的接口 |
|---|---|---|---|
| 状态表示 | `joint_task.public_features` 调用 `legacy_task.public_features`，拼出 public43；`NumpyPolicy.represent` 产生 mass 与 bank；`value_graph.semantic_inputs` 的真实顺序是 `[public43, mass33, bank9]`。`strict_hidden` 再计算 48 维 tanh，加常数成为 H49。【S1–S4】 | 只改变三个读出在已有 H49 上的方向；不会增加遗漏变量、改变观察时间或恢复丢失历史。 | 固定图上的字节绑定不是全域 Markov 充分性。改 W1、状态构造、滤波或物理表后，旧 H49、safe 集和价值证书均需重新绑定。 |
| First-Passage / 物理 Reset | renewal 的 `NumpyPolicy.__init__` 读取 `core.tables`；`represent` 以 `(duration, drive)` 索引矩阵推进 mass。部署预测不从 raw、physical 或 generator 字段重新编译表。【S2】 | Q147 完全不改变这些转移表。只修改未被该路径读取的 raw 元数据，不会自动改变策略的物理表示。 | 尚未在这一执行闭包证明 raw→physical→generator 的编译、边界首次到达通量、重置映射及真实外部规律。已有 generator→缓存表一致性证书不能代替这些桥接。不要把下面的 REPAIR 或 GRU reset gate 当作物理 Reset。 |
| Call / Put 双通道 | `ACTIONS` 是 STOP、WAIT、READ、REPAIR、SUBMIT_0、SUBMIT_1。`predict/strict_scores` 输出 `[0,q_WAIT,q_READ,q_REPAIR,1−2p,2p−1]`。`evaluate_terminal` 按固定 deadline-six 符号是否答对给 +1/−1，STOP 为0。【S1、S2、S4】 | 可以改变继续行动与终止的竞争。固定 B/H 时，同一状态下两个终止通道的相对次序不变。 | 两个提交分数由同一个 p 反对称生成，不是两个独立的金融定价头。当前接口没有期权合约、执行价、保费、交割、头寸或产品 Call/Put 映射的认证。应先绑定真实收益和动作解释，再决定是否需要独立双通道。 |
| Belief | 有两个不同对象：`represent` 的 mass 是表驱动并按已完成观察更新的分布；`Oracle.posterior` / `bank[7]` 是固定第6个边界、阈值0的预测；第四个仿射头 B49 经 sigmoid 给出学习到的 p。【S1、S2、S5】 | 本轮 Q147 保护 B49，既不校准 p，也不改变解析 mass。可以改善使用这个固定 p 的决策，但不能称为修复了 posterior。 | 解析 posterior 与外部真实 posterior 的一致性、decoder confusion 的外部校准、观察信息集和数值执行必须分开验证。`WorldPolicy.scores(structural="P")` 已存在用 bank[7] 替换 p 的结构对照；它不是本轮新复现，也不是 Q147 权重修改。 |
| Continuation Q | 前三个输出各有48个系数与1个偏置，合计147参数。输出只用于合法动作 masked argmax。评价器独立用固定边、费用、终端值计算后果；它不把神经 q 分数当作实际收益。【S1、S2、S4】 | 可以通过共同价值 floor 规划动作，再用同一共享线性头实现分数不等式；实际序列化、原球、保护域、source49/RN 和端到端价值门仍要全部通过。 | 小 Q 拟合误差不能保证排名或根收益；一个动作查表改进也不保证共享 Q147 可实现。不能用浮点实测替代精确实数包络，也不能反向替代。 |
| NDU 价值控制 | 该图终止时取固定 payoff，继续时取 `Σ p_e(V_child−fee_e)`。Rust `Graph::action_integer` 实现同一存储 dyadic 加权递推。`decision_mass` 仅归一 MSE、regret 等诊断，未出现在根 utility 的分母。【S4、S5、R1】 | 当前证书能保护这个明确的有限加性图目标；GPI / bump floor 用此算子生成充分 safe 动作集。 | 真正 NDU 规范的 `R_J(S,u,Law(U_next|F))` 是更一般的接口，需固定 J、单位、风险状态、时序与条件信息。不能从本图的加性收益推出 ratio、非线性风险、循环 reset 或真实经济收益的保证。【N1、R2–R4】 |

## 2. 三种容易混淆的 “reset” 必须分开

`joint_task.successor(action=REPAIR)` 只把传感器 `broken` 标志设为 false、增加 repair fee，并照常推进 tick、elapsed 和 latency charge。它没有清空 history、恢复 read budget、重新采样 prior 或重置潜在状态。READ 的观察时间是 `due_tick`：延迟为2时，不能在请求时使用完成时才到达的观察。STOP/SUBMIT 只是终止任务并清除 pending。【S1】

`NumpyPolicy.represent` 另一个 `family="gru"` 分支中的 `reset` 是 GRU 门。当前对象是 renewal，执行的是表推进分支；这个局部变量既不是本对象的物理重置，也不能作为 First-Passage/Reset 已验证的证据。【S2】

潜在物理规律的 renewal/reset 是否正确，必须检查生成矩阵的边界行为、再注入分布、时间单位及编译依赖闭包。当前读取缓存表的代码并不独自证明这些性质。这里的结论是**缺少相应源到业务语义的认证**，不是声称整个仓库不存在任何物理 Reset 实现。

## 3. Belief 的现成解析信息与学习读出并不相同

在同一个固定表、相同 prior、相同已完成观察和相同 confusion 的实数定义下，源码执行的是

\[
m^-_{t+1}=m_t P_{\Delta t,d},\qquad
m_{t+1,j}=\frac{m^-_{t+1,j}E_{j,y}}{\sum_km^-_{t+1,k}E_{k,y}}
\]

其中 `E` 来自公开 reliability 噪声矩阵与固定 decoder confusion，按坐标正负选行；无观察时不做这一步条件化。随后 bank 对三个 horizon、三个 threshold 求尾概率。因此第三个 horizon（固定 tick6）、第二个 threshold（0）的扁平索引确为 `bank[7]`。【S1、S2】

`OwnTableLaw` 使用的就是该父模型的缓存表，故在上述同表实数条件下，bank[7] 与其 `Oracle.posterior` 有相同定义。B49 则另外计算 `sigmoid(theta_B·H49)`，两者不是同一个函数实现。这个源码对应关系可指导诊断 B 读出，但不能推出外部真实概率校准，更不能省略实际 F64 算术顺序与后端的验证。【S1、S2、S5】

源中已经有 structural P 对照：保留神经 Q，把终止通道的 p 换成 bank[7]。若以后采用该分支，必须将其标为结构性策略变化、重新登记计算成本和保护条件；不能把旧的固定 B49 证书直接沿用，也不能把这项既有实现算作新实验。【S5】

## 4. Rust 当前已经接通的数学边界

`Graph::new` 认证六 tick 无环拓扑、合法动作、有限存储字、非负边权及规定的质量误差范围；`action_integer` 将终端 F64 payoff 或每项 `p*(child−fee)` 解释为精确 dyadic，**没有重新归一化概率**。所以当前值是固定存储图的代数值；概率、物理及外部收益解释是另一层义务。【R1】

`compile_gpi` 从两套已绑定策略内部求值，取 `L=max(V_baseline,V_component)`；`compile_bump_floor` 从内部求得的基准值构造 `L=V_baseline+z`。随后均用同一个动作算子比较 `T_a L>=L`。这使 agent 提供的目标改进量不能替代底层价值计算，但**safe 集存在仍不证明共享神经头可实现**。bump floor 中的空行也仅表示该充分动作族不可用，不是全权重空间不可能。【R2、R3】

原生报告和 owner checker 明确保留 `shared_q147_realizability_proved=false`、`graph_generation_or_law_proved_here=false`、`production_eligible=false` 等范围字段。其数值域文字明确排除 Q32、循环 reset 和一般 NDU 聚合。源码存在及通过静态接口核对不等于当前 MCP 服务已部署。【R4、R5】

NDU 规范要求 `objective.compiler` 提供不可变外部目标、合法集和硬约束；`utility.ndu` 提供登记的递归价值投影；运行中的选定 theta 保持不变，修改作用于候选后继快照。它也明确“文档闭合不意味着实现闭合”，不能从本表推进生产能力等级。【N1】

## 5. 下一步应绑定的最小接口，而非继续盲目训练

| 待解决问题 | 可检查的输入/输出契约 | 不能沿用的旧证书 |
|---|---|---|
| 物理参数或 Reset 改动 | 完整 raw/physical/generator/table 编译器与版本；边界/重置规则；固定外部评价 law；同单位的状态转移输出 | 旧图、旧 mass/bank、旧 H49、旧 safe 集 |
| Belief 校准或双通道重构 | 已完成观察的信息集、prior/confusion/表身份、真实标签与奖励规则；p 或双价值输出的定义 | 固定 B49 与原终止赢家保护 |
| 仅 Continuation Q 改动 | 固定 X/H/B、合法 mask、原范数锚、所有动作余量、source49 数值 profile、共同 floor 和全状态验收 | 不能把单点查表反事实当作可部署的共享权重因果效果 |
| 一般 NDU 或循环过程 | 固定递归聚合器、风险/资源/时间单位、停止与删失、条件状态；单调性或适用的收缩/transience/平均回报证书 | 六 tick additive DAG 的归纳与 PDI 不能无条件移植 |

本表没有提出新参数、执行新候选或使用 fresh 图拟合。它把已实现的有限图控制能力与仍需认证的语义接口分开，使后续工作能定位到具体缺口。

## 来源定位

- **S1**：[joint_task.py](sources/joint_task.py)，`ACTIONS`、`due_request`、`successor`、`Oracle`、`evaluate_terminal`；完整 SHA `51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5`。
- **S2**：[joint_deploy.py](sources/joint_deploy.py)，`NumpyPolicy.__init__/represent/predict`；完整 SHA `c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26`。
- **S3**：[legacy_task.py](sources/legacy_task.py)，`PUBLIC_NAMES`、`public_features`；完整 SHA `d8e88364932bb344e4df811f40163550e9c198b8e34778b5664c72367f4bde06`。
- **S4**：[value_graph.py](sources/value_graph.py)，`semantic_inputs/strict_hidden/strict_scores/build/evaluate`；完整 SHA `a668aacd64cd11b5642387f8eab26e647187329079f32e8fabede5b7dd86b118`。
- **S5**：[planning.py](sources/planning.py)，`OwnTableLaw`、`WorldPolicy.feature/scores`、`evaluate`；完整 SHA `2fbd9b00861d3ff932c81b975b60e39dc9d4e9138e160a99222e6fdc6eb0a687`。实际 AST 装载边界见 [own_context.py](sources/own_context.py)。
- **R1–R3**：[graph.rs](sources/rust/graph.rs)、[graph_gpi.rs](sources/rust/graph_gpi.rs)、[graph_bump_floor.rs](sources/rust/graph_bump_floor.rs)，均逐文件核对 [SOURCE_BINDING.json](sources/rust/SOURCE_BINDING.json) 中的字节数和 SHA；该 manifest 自身明确不是完整执行闭包证明。
- **R4–R5**：[full_network_bump_floor.rs](sources/rust/full_network_bump_floor.rs)、[weight_program_bump_floor.rs](sources/rust/weight_program_bump_floor.rs)，原生范围声明及 owner checker 的字段核验；完整 SHA 在 SOURCE_EVIDENCE。
- **N1**：[NDU_FBSDE_SPEC.md](sources/NDU_FBSDE_SPEC.md)，特别第3节 joint action and parameter control、第5节 circuit controls 与第13节闭合规则。本次从 Git commit `787a04eb551ae7935381401de653f58eb3c4b03b` 读取，blob `d7ecc62df03eb1cf9456787b5cc7d916c414b258` 与此前登记的 `5cc8d01c1dd5f5db0b0672222de42b30f725a972` 版本一致，文件 SHA256 `199c18d5cbee45434128b0511e4f5a1de103a85e39d1ada44849f920621d9c17`。
