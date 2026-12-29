# 固定 28cb：Cell / neuron / HCSN 增量内容审阅

## 1. 结论与范围

本次指定的 **264 条变更路径已经全部完成相应内容审阅，未读路径 0**。固定基线为 `a809850338fd53a8474991415adb501df5b9981e`，固定被审头为 `28cb55193e2fb9373c293635dd464d9910f3790b`。264 条包含 hepta-neuron 32 条、Cell 研究目录 228 条、tools/hcsn 4 条，共 12,763,700 字节。

覆盖方式是 85 条全文源码/正文、5 条全文正文但外引实验限定、164 条完整保存数据结构与语义审阅、8 条 ELF/对象静态内容及来源审阅、2 条图像/PDF视觉与来源审阅。不是把二进制、图、压缩包都称为“源码全文”。逐路径身份、Git mode、Git blob、SHA256、字节数、审阅方式和结论在 `REVIEW_LEDGER.json`；其 `pending=0` 是本264路径集合的结论。

全树库存另有 1,755 条 a809→28cb 变化、1,363 个唯一新 blob、26,292 条被审头树路径。本次不把库存、目录清点、已保存包内的依赖元数据或既往 a809 的647项审阅，扩写成对上述全树全部正文的审阅。32+228+4之外的新增路径仍由 Root 分配的其他审阅负责。最新研究分支及 Root 同时推进的等半径/共享训练/FrozenJet 实际实验，不在本固定头资格范围内。

本轮没有 H、模型、native/VM候选、Rust/Python资格测试、编译或科学参考入口，没有普通 Git ref 写入。执行的本地程序只有我们自己的保存数据解析/字节连接、Git只读、readelf/objdump静态读取；没有导入或执行仓内 checker、模型、Core、ELF。六组保存数据检查共12,024项，不能计为12,024次科学验证。

**当前可直接复用的最强部分，是确切输入身份、已真实调用的受控推理接缝、原子状态与决策持久化、完整低位状态的 typed split 和 parent fence。当前还没有在这批生产 Cell 调用路径上闭合“外部质量锚定的公共条件矩 → 最优全局效用策略 → 同目标 actor/权重学习 → 全费用付费执行 → 下一请求采用”的链。** 这不是否认仓内已有真实训练或其他研究目标；是对本次明确读域和原资格原件的限定。

## 2. 当前32件 neuron 源码与原正常门的接合

独立逐字比对得到：parent-fence 已捕获的22件最终源码全部等于28cb；typed-genesis最终17件中10件仍原字保留，另7件由parent-fence后件替代。两个原字保留集合不交，22+10恰好是本次全部32件 neuron 变更。完整路径集合见 `PUBLICATION_SAVED_DATA_AUDIT.json/neuron32_source_lineage`，不以文件名相同代替源码相同。

这说明每个当前被审源文件的真实已保存来源，**不表示28cb整个workspace所有依赖已重新运行同一资格**。原TEST树与正常FIX/FMT后的源码分开：没有FMT后重跑TEST，未把分批发布的中间commit称为各自已编译。

| 原链 | 真正保存的执行结果 | 仍保留的失败/限制 |
|---|---|---|
| typed-genesis V1 | 原H退出1，26条E0659宏歧义，尚未运行mutant测试 | 原错误、stdout/stderr、包和恢复事实均保留 |
| typed-genesis V2 | 最小显式pretty_assertions导入后，原mutant1项断言失败退出100；恢复原源后380唯一测试PASS、0skip；两个真实OS进程1676538/1676544 | 立即/终尾重复打印不是760独立测试；FIX两处测试clone与FMT十件后不再测 |
| parent-fence | 原冷重放mutant编译成功、1项失败退出100/390skip；恢复22源后391唯一PASS、0skip，其中11新例；真实进程1793100/1793104 | FIX源变化0、FMT13件；原H/raw完整，早期32个派生文档与两个未发表工具封装缺失照记，不造旧读响应 |
| Temporal V2图实验 | 一次真实native107,996调用，33条trace、13,480完整行；原8项准备测试真实PASS | V1 wrapper把应有8项错写7而H1；V2沿原8结果继续FIX/FMT，没有借此重测。sharp独立574调用源码仍UNRUN |

Typed split 的数学与实现是完整Q61状态坐标投影，必须同一归一化drive、tau与时钟；仅“同原始输入”不够。输出Q24投影不能当完整状态，因为原mutant正显示低位0对8、2的损失。source→child的作用是影子快照，parent fence只关闭原分区的新工作。目标就绪、router切换、外部效果、唯一物理副本与整个lineage预算另有义务，不能由fence receipt推出。

冷重放确实按原definition、独立witness和全记录重新核验，再读预期结果；多数新增用例使用RawEncoder/Echo，不能作为自然媒体模型证据。反过来，完整hepta-neuron suite还运行了真实HCSN parity/训练诊断，不能说“整套测试0模型”。原HCSN704步误差小于2e-11、量化比较0argmax差异，但原held MSE 0.0436195121差于基线0.0266419549；这个负结果不删除。

实际持久化原件证明的是正常进程退出/重开及特定故障注入语义，不是实机断电保证。

## 3. 真实共同输入与执行边界

### 3.1 可以复用的输入路径

`codex-rs/hepta-infer-worker-host/src/cell_sequence_input_v1.rs` 是真实的有限canonical decoder。它把**已获准的Q24 sequence**的原值、mask、坐标、expiry和encoder identity编码为HCSQ0001，再按固定身份重建并与原immutable sequence作完整相等比较。尺寸限为rows1..256、width1..512且cells≤512，在分配前检查；完整消费输入、拒绝尾部与不匹配。它不是text/image/audio神经encoder，不能把一次canonical解码记作新的encoder forward。

同目录 `cell_sequence_bridge_v1.rs` 真正连接staged Sparse Cell与已经分配的 `InferenceControl`/sequence host：先durable admission，再获得原请求执行；实际同步backend边界取时钟，在错误路径也保留已测成本，并只允许原请求的只读恢复。该桥的source、scope、NDU identity检查可直接复用。

但是这条函数没有自己建立普通生产reservation、认证原始source或安装Agentd路由。在固定codex-rs完整callsite搜索里，相关桥符号的使用是定义/导出和行为测试；未见普通Agentd调用方。它当前是Sparse专用，不是泛化的所有TemporalV2/role typed host适配。

### 3.2 Cell真实决策，而非已训练全局actor

`cell.rs` 的真实顺序为prepare→输入encoder→模型request→typed kernel step→信号calibration→合法候选确定性选择→owner提交。当前选择是canonical次序破同分的**正activation argmax**；非法mask不会入选，无正合法activation、校准abstain或超资源/时间门则abstain。返回概率是固定one-hot。`ndu_snapshot_digest`进入SparseTick/语义身份，不在这里求解全局NDU值或其cotangent。

`CellDecisionReceiptV1`保留实际模型输出digest、immutable drive/prediction表示、checkpoint前后、policy、deadline与成本。`Arc`读历史/读回共享不可变表示；需要编辑的调用方会detach自己的副本。这个same-source/journal接缝适合接后续共同输入实验，但不认证真实物理law或外部质量标签。

### 3.3 七族角色的准确含义

| family | 当前绑定的role | 实际现成机制 |
|---|---|---|
| Perception | Representation | 已有kernel/representation的身份封装 |
| Memory | MemoryRead | 原state/journal/history机制 |
| Prediction | Predictor | 原prediction channel与信号身份 |
| Control | Value、Decision、Planner、Router | 原kernel/readout和合法activation策略 |
| Action | ActionProposal | 有限建议，非外部效果许可 |
| Verification | Evaluator | metric/profile/owner身份一致性 |
| Learning | Plasticity | 有界candidate proposal接口 |

Communication可绑定任一具体family，共形成17种允许组合；没有无family的重放通配符。11种role和7种family不是7个独立训练器，也不是同一个已学习HCSN状态机的生产实现。`cell_mixed.rs`当前数值variant为Sparse、TemporalV1、TemporalV2；role wrapper保持原kernel/checkpoint/calibration。`cell_role.rs`严格核scope、objective、bundle、profile、独立evidence owner，验证的是绑定一致性，不能认证评价数据的真实性。

## 4. actor、权重更新与条件矩校准

### 4.1 已有训练/编辑接口的复用界

- `cell_head.rs` 是原共享feature artifact上的immutable Q24 affine action/value/uncertainty readout，核generation与identity，有uncertainty abstain；没有该文件内的backward、optimizer或full-NDU目标。
- `cell_update.rs::propose_cell_update` 是有意义的受限learner port：InferenceOnly预拒绝，exact base/source/generation、dataset/credit/mask及最多1024参数身份检查，调用前后writable/source/epoch核对，candidate必须在请求mask内、步骤/耗时/working bytes受帽、authority不授予任何权限。返回的是下一代**候选**，不改live weights，不adopt。
- 上述真实调用消费的 `credit_profile_digest` 与dataset digest由调用者提供且只校非零/一致；该包装没有从完成的全局任务图导出credit，没有在它自己里面证明训练内容或外部效用改善。实际训练资源所有者也必须保留Err/预算拒绝后的费用前缀，不能仅以成功candidate的reported counts代替整个学习过程账。
- `weight_edit.rs` 是有限冻结affine QR编辑：在调用方给定的rows上求候选、核floating residual/trust与decoder family/identity。它不认证target，不是全局NDU credit生成器，不直接改live weights。固定codex-rs callsite为exports/tests；本批没有一个真实生产optimizer/adopt/下一请求消费链。

不能因此说整个仓库没有encoder backward：既往已读main的真实HCSN/InitialState/训练研究已有整模型BP与独立实验；当前结论只说它们尚未通过本Cell production port构成同一受控全局任务闭环。文档中的另一个f778视频V2实验报告HCSN外部MSE略优于copy、MLP更优且便宜约9–10倍；其完整训练矩阵不在本264清单，报告已全文读，原件未被本次独立重新资格化。它与Root较早residual实验的COPY负结果是不同profile，不能相互覆盖。

### 4.2 条件矩目前验证到哪里

在本次完整264内容与明确补读依赖中，**没有发现已实际完成的、以相同公共历史与真实动作/费用/时钟为条件的联合矩预测校准实验**，尤其没有把其全协方差/不确定性上界接入当前Cell策略，并用独立外部质量outcome验证。

`calibrate_kernel_signal`在`cell.rs`接收prediction_error、active_fraction、projection_count和sequence，产出confidence/OOD/abstain。这是运行信号门，不能由名字“calibration”推出已估计或校准了条件均值、条件方差、共享噪声协方差或真实continuation law。

当前能够核实的是：模型实现的forward parity/量化误差、外部重建MSE（包含负结果）、typed state/replay身份、精确整数gain和对人为受限驱动/调度的收敛界、有限输入与符号模型下的Core→native refinement。这些证据各自有效，但没有自然产生物理条件law。

供下一步复用的最小数据接缝已存在：用已认证sequence/其public frontier以及实际time/receipt固定共同输入；同一决策时刻保留整个合法action菜单与真实可见信息；质量标签只能来自预声明的外部assessor与真实完成结果。不得用hidden target、groupID或未来时钟改写公共root；不得把内部预测误差当外部质量真值。这个数据/assessor/admission接合是当前剩余实现工作，不需要重造Q24 decoder、journal或参数proposal类型。

## 5. 成本、时钟与付费规划摊销

`CellExecutionCostV1`当前保留model latency、queue age、resident bytes、transient allocation、checkpoint bytes、consumed/truncated input bytes。shared inference调用由durable pending先记录；clock-aware路径把admission到实际dispatch的queue等待计入，后续settle再检查deadline并转abstain。未知sampled cost不伪造成0，错误也保留已产生的观察。`CellStateOwnerV1`和独立witness保护重复请求，重放不再调用模型。

这些边界可以复用为任务账的原始receipt，但不是完整全球费用账。encoder生产、candidate搜索/优化、critic/条件矩训练、外部生成/工具效果、对外ACK和失败/清理的真实时间或费用，必须由它们实际owner接入；本Cell receipt没有一个把这些全部合成同一NDU效用的函数。`CellUpdateBudgetV1`是请求与返回候选的帽，不能替代被调用训练器自己的逐步实际收费。

Graph HIA成本原件尤其说明为什么不能偷算摊销：本次完整读取6,680条cost rows，其中只有8条带本context，6,672条是不能唯一归因的未标context前缀；序号有空洞。8条context wall合81,430,416,269ns，未归因prefix合2,338,720,249,816ns。native child wall45,935,218,548ns嵌套在evaluation wall54,019,744,487ns中，不能再相加。模型/发现成本未知、未来调用数0、adopted=false，因此不能给出付费规划净收益或每未来请求摊销值。

最小剩余接线应保留已发生的一次planning费用，明确成本归属和被采用版本，只有真正完成且使用该版本的后续调用才可进入摊销分母。相同二进制self-baseline或重复打印不能充当新增未来调用。全stop/COPY、未采用、负收益、未知成本都必须保留为合法结论。

## 6. Graph / HIA原件的完整实际界

| variant | 最后模型检查结果 | native实际 |
|---|---|---|
| linear | final lowering refinement UNKNOWN，约60.833396s；22Core/399machine paths | evaluate因missing exact proved claim拒绝，0 |
| guarded | UNKNOWN，约60.104188s；11/138paths | 同样拒绝，0 |
| masked | UNKNOWN，约60.151441s；11/74paths | 同样拒绝，0 |
| CMOV | caller可行SAT，四独立义务UNSAT；11/11paths、283decoded instructions、291 symbolic steps | 固定512unique inputs，两次self-baseline arms各399return+113abort；合798return、226abort |

4件canonical Core、完整workflow、构建/证明/读页、512case四观察（两native、两VM）、全部成本row、所有失败均已读并交叉连接。19个输入word大于2^53，用整数解析，未走JSON浮点损失。四gzip各compressed/raw身份、31个measurement页及23个cost页连续性和EOF全部核到原字节。

八个ELF/对象没有执行。完整静态header/section/dynamic符号、disassembly和指令delta已读；对象仅有两个预期PC-relative relocation，按保存地址应用后text与.so逐字一致。CMOV六处select保持flags和严格threshold，输出存储在所有guard之后；abort唯一外部import。static检查不是自己重做SMT或硬件证明。

资格的固定函数是六个unsigned u64参数上的
`ceil(((4+mode)*x + (2-mode)*y)/8) + noise`，有明确u32/quotient/mode/noise/remainder前提。它不是浮点Hamiltonian、神经网络、完整seven-family图、borrowed-buffer TemporalV2生产ABI或训练器。三失败variant的未知永不改为成功；CMOV证明也不授予执行/发布authority。完整SMT query正文没有在本264件里，保留的是query pin/result、模型和checker身份及来源假设；本次没有再次运行solver验证。

32条旧Pythongraph trace的53,760updates只用于同schedule/history/clock/noise下的数学composition；不能冒成额外native图执行。Temporal native107,996调用是另一个真实原job，不能与CMOV六word profile混计。

## 7. 当前实际剩余实施项

| 优先项 | 已有可复用部分 | 尚缺的具体接合 | 不能偷换的证据 |
|---|---|---|---|
| P0 外部质量与条件矩 | immutable sequence、source frontier、typed state、真实inference receipt | 预声明外部assessor；同public root下的动作/结果/全成本/共同clock数据及独立条件矩校准；共享协方差进入实际策略 | internal confidence/OOD、已知toy law、forward parity不是物理law校准 |
| P0 全局效用learner | shared model控制、head和bounded update proposal、有限weight edit | 真正credit生产者与实际learner同任务/同forward/同账户接合；candidate评估、adoption以及下一次真实request消费 | credit digest非零、mock learner、role名不是真实NDU训练 |
| P0 生产调用与effects | stagedSparse桥、durable pending/原请求恢复、parent fence | 普通Agentd/root-owned reservation和source授权调用方；typed HCSN状态codec/恢复；合法输出decoder及效果ACK | 建立typed snapshot/fence不等于路由cutover或外部完成 |
| P1 付费规划账 | 已测queue/model/checkpoint成本、全失败H/ledger | planning/训练/encoder/decoder/effect owner总账、同版本真正采用次数与摊销记录 | self-baseline unchanged、unscoped prefix和未来0不能报净收益 |

本轮未发现一个必须未经Root协调立刻改动这些264原源的新确定漏洞；上述是经过当前正文/实际接合后仍明确开放的实现义务。原bounded readback仅支持legacy CJ03而非CG01是现有接口范围，需要typed-genesis只读caller时才新增明确后继，不能把它改写为已有支持。

## 8. 交付文件与复核方式

- `REVIEW_LEDGER.json`、`PATH_COVERAGE.tsv`：264精确路径与每件语义结论；0pending。
- `MATERIALIZATION.json`、`SOURCE_INVENTORY.original.json`：原固定Git身份；正文原件可由path+Git blob无歧义取得。
- `notes/01..14`：逐批完整审阅记录；早期“待核”的项由`REVIEW_COMPLETION_ADDENDUM.json`明确闭合，不删除历史观察。
- `DEPENDENCY_IDENTITIES.json`、`DEPENDENCY_INPUT_IDENTITY.json`、`DEPENDENCY_REVIEW.json`：补读真正执行/输入/学习接口；不混入264计数。
- `GENESIS_SAVED_DATA_AUDIT.json`416、`PARENT_FENCE_SAVED_DATA_AUDIT.json`1421、`TEMPORAL_SAVED_DATA_AUDIT.json`851、`GRAPH_SAVED_DATA_AUDIT.json`8105、`BINARY_STATIC_AUDIT.json`184、`PUBLICATION_SAVED_DATA_AUDIT.json`1047：保存数据接合及原失败。
- 所有publication记录仅是历史原记录。读到过去successful CAS不等于本次更新ref；嵌入其他路径的hash/清单不是其他路径正文审阅。

不存在由本次审阅新增的科学PASS，也没有用环境/运输失败改写历史科学结果。对于已明确保存的失败、部分结果、未知费用、未运行源及不可恢复派生文档，正文与ledger全部保留各自范围。
