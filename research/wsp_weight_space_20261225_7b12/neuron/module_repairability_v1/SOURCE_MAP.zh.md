# 当前 Hepta Neuron：可编辑参数、表示限制和控制合同

## 快照与结论

本次只读快照为 `hepta-private-ci/main@99c5fa684ee116d0ccda9149575d67d36910f9c8`。32 件当前源码/合同/旧研究证据逐件核验 Git blob SHA、字节数和 SHA256，见 `RETRIEVAL_RECORDS.json`。没有新的模型前向、梯度、DP、世界、参数候选、Rust 编译或 native 调用。

可做的工作是明确参数域内的解析编辑，配合固定解码器与完整策略验收。已有信息缺失、固定算子语义和全局风险约束不会因继续拟合同一个末层自动消失。本包复用而不重跑旧 159 不可达、费用别名、Schur、根彩票和 law 混合证据。

## 1. 不同实际模型

| 对象 | 精确源接口 | 范围 |
| --- | --- | --- |
| E6 数字控制研究模型 | `tools/hcsn/digital_joint_20261102/joint_native_policy.rs`：33 mass、9 bank、43 public、85→48 tanh→4 输出、6 动作 | 当前 Rust 研究前向；旧科学执行用固定 Python Actor，语义映射不等于后端逐位相同。 |
| HCSNQ001 | `hcsn_qvi.rs`：166 参数、8 cell、active40/age8/escape、10 类 logits | 独立 CPU 分类研究 profile，不是 E6/Pocket4。 |
| HCSNPD01 | `hcsn_pen_phase.rs`：24 cell、8 点 PenDigits、零初态 F32 | 独立时序分类模型。 |
| 固定 phase network | `fixed_upper_phase_network_20261222/README.md`：两状态 RK4，固定物理字段，仿射层可训练 | README 明确无 mass/reset/age/refractory；不能替代完整 renewal 验证。 |
| Q24 runtime | `runtime.rs`、`population_v2.rs`、`continuous_time.rs` | 有界状态、身份、checkpoint 和提交；时间 planner 不是数值核，digest 不是实际执行或激活。 |
| TaskHeadNative | `task_head_native.rs` | 另一套 zero-state multimodal gate/down/up/task，F32 I/O、F64 累加、自定义 erf，SHADOW_ONLY。 |
| Pocket4 | 旧独立 module mapping 和原 ROCm whole-head | ModernBERT/PRICE/ACT。此包无新 Pocket4 checkpoint，不套用 E6/166 的接口。 |

`IMPLEMENTATION_MAP.json` 的 canonical sourceBase 早于当前 main，本包重新 pin 实际文件；文档成熟度不替代 exact-head 资格、生产调用、选择和激活。

## 2. 状态表示

E6 `State::public_features` 已把 charges 放在索引3，另含 tick/budget/elapsed/pending/broken、未来 duration/price/drive。`Policy::representation` 传播完整33 mass，成功观测后归一化，并产生下一边界、两边界、deadline 的三个阈值 bank。它不是只输入一个胜率。

旧精确结构审计证明固定 public 下 W1 的 mass+bank 48×42 子矩阵有非零42阶子式，不能把 E6 全部失败归因于“只保留 p”。旧费用审计同时确认实际 E6 charges 列48个精确零：114846个存储状态中，242个旧世界有10783组其余字段相同而费用不同的别名，其中6835组在终端只允许 STOP/两提交。它们各有控制路径，不等于同一固定策略全部占用。

冻结表示后的末层不能区分相同 `(hidden, legal mask)`。修改 W1 费用列或新增显式 fee lane 可以恢复区分，但会改变表示合同，必须重绑前向和质量；原147/159域不能悄悄扩成任意 W1 编辑。完整物理 mass 不替代累计费用，也不自动闭合根预承诺 CVaR 的状态。

## 3. First-Passage / Reset

E6 的 `validate` 检查 generators/raw/physical 和 tables，但实际 `representation` 与未来 bank **只通过 `table(dt,drive)` 读取导出表**。在 tables/网络/观测合同相同时，单改 generator/raw/physical 元数据不改变该前向。有效编辑要原子绑定实际表及其生成来源。这里的 validator 检查行和/符号/近随机性，没有验证 `table=exp(dt*generator)`；这是导出闭包要求，不是在断言旧 E6 表已经错误。

独立 `digital_mechanisms_20261101/renewal_native.rs` 以 `−log(U)/rate` 产生 CTMC 绝对跳时，并保存 pending destination、RNG 和 event counters。单个指数 holding state 与固定正延迟不是同一等待律，单改 rate 不能将前者精确变成固定 τ；扩展 phase 空间是另一个模型合同。

HCSNQ001 保存 active40/age8/escape；`law_step` 从左端通量产生事件，推进 age 队列，再把 `state.age[0]` 按新边界 frame 的 B3 权重放回 active。MU/SIGMA/RESET/TAU/DT/网格/年龄数是常量，不在166参数写域。权重可以通过边界反馈间接改变概率流，却不能省略 reset 与相位传输的影响。

本包没有发现或实证新的 First-Passage/Reset 数值缺陷。算子正确不保证目标、表示、控制权重正确；不应为取得某动作而把校准物理表当作任意旋钮。

## 4. Call/Put

E6 两提交是数字 payoff 的 `±(2p−1)`；QVI 的 phase observations 是 Call/Risk；He–Xiong 参考返回 equity/hit/discounted-hit/debt。它们不是同一个接口。

当前 `boundary_channels_20261221/DERIVATION.md` 明确原金融模型没有一个独立 vanilla-put 与 equity 共用两个边界条件。Equity 边界值/一阶导数为零，first-passage 风险一侧导数一般非零；延拓为默认区常数会产生导数不连续。读出加权不能把错误的共同边界假设修成原风险算子。

原 E6 解码器 `STOP=0, SUBMIT_0=1−2p, SUBMIT_1=2p−1` 在两提交合法时，除 p=1/2 平局外不能让 STOP 严格最优。这与 continuation 宽度、训练轮数或半径无关。

## 5. Belief / Continuation Q

E6 posterior mass 由转移表与混淆矩阵按 observation-at-due 更新；最后网络 logit 的 sigmoid p 是学习读出，源码明确不是 privileged posterior。修改该读出、转移表、W1 或观测合同是不同编辑域。旧49参数逐状态 Brier 的 identity 结论不重做，校准误差也不等于根NDU。

`hcsn_shadow_readout.rs` 显式区分 `LegacyStepInitialActiveRisk` 和 `PhysicalStepFullPopulationRisk`，feature origin 绑定具体 law。换 ridge 权重不能自动修复一个不同的特征生成语义。

E6 三 continuation 输出依次 WAIT/READ/REPAIR；bias、legal mask、strict `>` tie 都属于实现合同。当前 main 的3b67既有证据：节点389/tick6目标STOP，固定SUBMIT_0却为 `593601072100493/2251799813685248>0`；此时三个editable动作都非法，任何原159向量都不能实现该目标，甚至与半径无关。它只否定这个目标在这个合同内的可实现性，不否定全部159策略。

3b67 `risk_control_eta1` 已另换 η=1，并以单READ bias `13987603566343/2^48` 实现既定正支持八行。原η不可达与新η可实现同时成立；后者不回写前者，也不是其他世界或独立确认。此包没有再次运行八行或原Actor。

## 6. NDU 与原生编辑范围

本研究目标是 `J=E[R]−CVaR95(−R)/4−E[N]/100`，另有 mean/CVaR/calls 三硬预算。当前 `hepta-ndu/src/recursive.rs` 是512事件以内、零噪声标量 `clip(instant+discount*U_next)`，discount∈[0,1]，Q32 ties-even；一般 learned FBSDE 的系数识别、条件协方差、因果效果、生产选择仍需独立证据。不能把本研究J包装为任意非线性NDU已优化。

交易父级与质量基线分开：本线Q48根彩票以safe为事务父、E6为质量锚点；旧全θ审计对E6过四门，却不支配safe，相对safe的J只在θ>0.9331108687852582增加。θ只是两law模型参数，未校准为真实概率。3b67的Q32根彩票是另一条续行/另一参数，其secondary相对立即提交父级在全部q>0下降。两条结果的K、PMF和量词不能混合。

两law端点CVaR通过不一般推出其分布混合通过。旧law-mixture用候选/父双方完整阈值包络解决固定彩票全区间问题，没有推广到全部权重或鲁棒最优。

`weight_edit.rs` 是冻结特征F64仿射等式编译器，row-QR两次重正交化，width≤256/rows≤512/outputs≤16。数值残差/半径不是精确秩或全轨迹质量证明。E6 H49/53可落入范围；Pocket scorer768不可直接塞入，rank-one/prefix64因子耦合也不是该通用仿射接口自动保证。Sibling独审 `RUNTIME_READONLY_REVIEW.json` 保留选定文件中未建立生产调用的范围，不声称全仓absence。

## 7. 下一项

下一项保留episode固定但隐藏的law身份，把它与33隐状态联合保存为66 mass，并保留费用/horizon。block-diagonal观测核和共同动作可直接编译max/sum价值电路，避免逐步重抽law或让策略偷看law。`JOINT_LAW_MASS_THEORY.zh.md` 给出精确递推；有限两步方案将先恢复/冻结完整输入、源码和预算，再运行。它是明确架构扩域，不是原147/159球内修复，不重新命名旧fresh256/fresh512。

全部当前源身份见 `RETRIEVAL_RECORDS.json`；本会话旧证据见 `LOCAL_EVIDENCE_PINS.json`，仅复制结果与推导，不重跑。任何未测量前提保持未建立。
