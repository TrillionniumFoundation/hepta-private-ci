# Hepta 去中心化轨迹学习、权重编辑与 Neural Circuit 审计

R2 研究与开发续进版 · 2026-12-31 · 用户时区 America/New_York

## 一、结论和本次完成范围

**近期可行路线是：经授权的 Agent/MCP 可观察轨迹 → 版本化 Cell 局部学习 → 独立任务验证 → 当前 owner 采用 → 真实后继使用 → 分布式保管和工作资格。当前证据尚未证明用户越多就会自动形成更强 foundation model，也未证明权重编辑可以全面替代 BP。**

本轮已完成九臂冻结读出消融、同权重双算子实际前向、轨迹因果条件、表示迁移推导、Circuit 通信误差和切换条件，并实际完成两版真实特征消息编码。最新完整 Hepta 清单固定到 7600a0be；新上游发布与冷进程消费、当前候选的真实边界及未闭合接口见下一节。公开 MCP V2 的原 243 项资格和并行 callback-history 的 64 项资格各自保留，不合并成当前整个系统的通过数。

所有状态按实际证据记录。完整文件清单不等于每一行都经过语义审查；来源绑定不等于实际 scorer 消费权重；同机冷进程不等于独立 operator；推送不等于 CI 或生产资格通过。本文中的前序实验均标明，没有把旧运行重复计为本轮新实验。

本次续进实际始于 08:33:04 纽约时间（13:33:04 UTC）。未把尚未发生的 20 小时记为完成，没有设置每小时自动任务替代持续推导、实验和修复。

## 当前核验结果：2026-12-31 18:10 纽约时间

本节接续上一版的实际运行，更新完整目录、真实字节编码、Circuit 推导、原生接线与执行状态。其后的旧截面作为历史保留；同一运行没有重复累计。新增工作分别记录实际执行、上游固定源记录与独立源码候选。

### 1. 双仓最新进展与完整范围

Hepta 第二次完整目录固定到 main=7600a0becdf68f7afebb9ccc8baf6b96f397ffc5。在原 Git 对象上执行禁止 lazy fetch 的递归 listing，得到 41,932 个 blob、6,767 个子 tree，计 root 共 6,768 个 tree。相对完整 325d 截面，1,125 个 blob 新增、38 个修改、0 个删除；codex-rs、research、tools 分别有 27、734、402 个变化路径。完整 CSV 7,248,437 字节，SHA256 为 3d1de44f580fcb19bd602291beddcaae686cdae9922d651dc3d88d4a4d477c37；原件已写入本地工作目录，第二次执行器离线后尚未上传这份新清单。目录覆盖不是全树逐行语义审阅。其后观察到 main=18c4d411533fcf830e0476c0336cd1433847732a，不把它当作第二次完整审计的固定版本。

进一步完整阅读 27 个 Rust 增量、17 个旧依赖、8 个上下文文件及 6 份记录。21 个 authored stopping 源和 6 个双时钟源与其固定身份相符。普通 worker 经同一 Agentd、学习 owner、artifact owner 实际发布，再由另一个冷进程读取持久参数与历史；这段工程已经存在。上游记录为 87 passed、0 failed、820 skipped、4 个二进制，属于有范围的资格，本轮没有重跑。之前 82/4、86/1、取消和 PATH 非运行等记录保留。见[27 个 Rust 变化的语义审阅](R2/latest_7600/RUST27_REVIEW_ZH.md)及[逐源索引](R2/latest_7600/RUST27_SOURCE_INDEX.json)。

新的 1,226 字节 lattice candidate 和 1,230 字节 three-step baseline 确实经过原格式解码和 owner 发布，但当前发布函数仍硬绑定 three-step baseline。固定 loader 要求九个 belief、既定观察概率、canonical head/transitions 和预先证明的参数范围，不能直接接收任意 Python rebase 或重复 lattice generation 2→3。Generator publication 不等于 Selector 采用，DatasetIndependent 也不等于消费了真实训练 dataset。双时钟桥的上游记录有 162 项通过；本次调用点审查只找到 wrapper/export/test，没有发现新的生产调用者。

另一个完整读取的 rebase 包有 121 个案例。所有案例的数值权重、shape、完整 linear_head 和动作均保持相同；105 个任务身份变化，新 initial 等于旧 current。它支持条件化的来源重绑定等价性，不能计作学习增益或低成本 PoUW。静态路径每例至少五次 field 构造/重建，合计至少 605 次；原 5.395986409 秒只覆盖入口到 RESULT 读回，不含完整清理、manifest 和后继采用。见[rebase 审阅](R2/latest_7600/REBASE_REVIEW_ZH.md)及[证据索引](R2/latest_7600/REBASE_EVIDENCE.json)。

Chain main 固定为 660e56dd；实际集成在 PR #1120。C30 的 source=e415a434 与 metadata=720d318e 已普通 Git 推送，34/34 publication 与 44/44 source 控制通过；旧 57 项学习方法没有重复运行。HOLD_NO_GO 与原 16-worker、4 秒压力确认失败保留。并行 R3 进一步定位原失败涉及 History 页的本地重放与资源等待，而非七个 submission ACK 缺失；最后独立 confirmation 调用没有执行。新诊断不构成压力目标通过。来源：[C30 PR](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1120)、[R3 双仓审计](R3/AUDIT_REPORT_ZH.md)。

### 2. 快速 feature codec：实际节省字节，完整成本分别记账

旧 codec 原件保留。新快速编码器仍固定相同 166 个参数与全部已曝光的 5,249 行，三档 delta 均在观察前冻结，先封存四条发送流和四条接收流，再读取旧 oracle。没有新 body forward、训练、参数改写、native 编译或科学脚本网络消息；不是新样本泛化实验。

| delta | 压缩 / 原 64B 回退行 | 新完整流字节 | 相对新 raw 579,100B 节省 | 编码 CPU 秒 | 接收 CPU 秒 | 编码+接收 CPU 秒 | 动作变化 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1/4 | 4,084 / 1,165 | 349,534 | 39.641858% | 0.273082 | 0.199027 | 0.472109 | 0 |
| 1/16 | 4,948 / 301 | 310,183 | 46.437058% | 0.279367 | 0.171809 | 0.451176 | 0 |
| 1/64 | 5,170 / 79 | 308,322 | 46.758418% | 0.262166 | 0.242869 | 0.505035 | 0 |

21 组控制通过，三臂全部 15,747 次最终决策一致。实际计数为 41,992 次 binary64 head、19,451 次 exact head、15,747 次量化、29,949 次重建，均在预冻结边界内。新的浮点误差界约 2.38944e-14；三个最大实测误差为 0.127472129368、0.031671347920、0.008092724614，分别小于 delta。完整流已计身份/context/padding/回退；与旧版相差的 raw 17B 和压缩约 1,039–1,040B 来自版本元数据。

新快速编码 CPU 约 0.26–0.28 秒，旧版约 1.33–1.35 秒；精确 Fraction 审计还分别花费 2.229540、2.705056、2.814561 秒。包含审计的新完整 CPU 分别为 2.701649、3.156232、3.319596 秒，不能宣布全路径已变快。科学 worker CPU=11.558469 秒、wall=21.689928583 秒、RSS=83,623,936 字节；wrapper wall=22.006378834 秒且子进程已回收。由暖态串行 CPU 与字节差计算的约 5.31/6.63/5.72 Mbit/s 临界带宽只是成本模型，未在真实网络测量。见[原始完整 RESULTS](R2/feature_message_codec_fast/RESULTS.json)、[冻结方法](R2/feature_message_codec_fast/METHOD_ZH.md)及[源码清单](R2/feature_message_codec_fast/MANIFEST.json)。

### 3. Circuit 临界性、切换与直接编辑

已完成一次精确 Fraction 控制：15/15 组、2,164 个断言，CPU=0.449832239 秒，wall=0.461204795 秒，原始 RESULT 为 172,368 字节。它检验有限的代数实例与反例；理论部分另外给出一般条件。0 模型训练、0 native 编译、0 网络实验。完整 27 个原文件加清单的 89,758 字节原件包已经保存：[Hepta_Circuit_Criticality_Original_20261231.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-7f377af4e8b8819191a4aaeaa88b9a59_8da960a3c0b48191a74898256d846263&account_id=personal)。

固定版本的绝对比较矩阵满足收缩时，逐步消息误差有几何包络；接近临界会同时增加记忆长度、恢复轮数与通信精度成本。谱半径小于一仍可能有大的非正规瞬态；分别稳定的 Cell 图切换后也可能不稳定。版本切换需要同一物理状态下可比较的范数、明确的状态映射、状态/基准漂移，以及足够停留时间。实际两矩阵例的精确最短稳定停留为 5，所给范数充分界为 8，二者不能混写。见[完整推导](R2/circuit_criticality/CIRCUIT_MEMORY_COMMUNICATION_ZH.md)和[原运行摘要](R2/circuit_criticality/ORIGINAL_RESULT_SUMMARY.json)。

进一步把直接编辑写成固定电路的目标问题。对 x=A x+b+Uδ，固定 C、目标 r 和 λ>0，若绝对加权行范数 q<1，则令 R=(I−A)^{-1}、Z=CRU，唯一无约束解满足：

\[
(Z^\top Z+\lambda I)\delta^\star=Z^\top(r-CRb).
\]

这是固定仿射电路的标准二次优化结论，允许直接解线性系统；它不处理任意可学习表示或变拓扑目标。若只求少量参数的信用，仍可用伴随方程 (I−A^\top)g=C^\top(Cx−r)；省掉时间展开 BP 不等于省掉全局信用计算。非线性 Cell 需要保留线性化余项、可达域与实际目标验收。直接编辑的八组新控制已完成全文和独立静审，源码与协议固定；本地 wrapper 写入失败发生在科学程序启动前，因此本地新执行数为零。

随后单次有限 GitHub job 已随提交 4e92960317ec8499e994da4d99f7ea12fc239522 推送，run=53053205769、job=164280278094，当前 observed=queued。程序限制 CPU 软/硬 20/25 秒、wall 30 秒、内存 512 MiB；包装器等待子进程上限 40 秒、超时后回收，整个 CI job 上限 5 分钟。验收显式要求正确 RESULTS schema、八组全通过和五个科学零计数。没有预填通过，也没有定时任务或失败自动重试。详见[推导](R2/circuit_direct_edit/CIRCUIT_DIRECT_EDIT_ZH.md)、[冻结协议](R2/circuit_direct_edit/PROTOCOL.json)、[主审记录](R2/circuit_direct_edit/ROOT_STATIC_REVIEW.json)。

### 4. 轨迹、参数写入与真正采用的剩余接口

| 新成果 | 已完成的具体工作 | 本截面的实际执行资格 |
| --- | --- | --- |
| MCP cohort candidate004 | 原 Core response 所有者形成有界可见成员集合，经同一 AppServer 接收流传递；21 路径固定 | 9 个新方法待原生执行；旧 243 项不能借用为新通过 |
| positive owner candidate002 | 原 Cell receipt、Decision/Outcome、dataset、四种 owner payload、非零 proposal 和历史查询的同链 fixture | 源码与 native plan003 已审，未启动新原生 job |
| Memory control adapter001 | 原 HMCELL3 整数执行进入原 NeuronInferenceControlPort，再产生原 Cell frame | 源码完成；两个新方法未执行 |
| HMCELL3 materializer002 | V2 提案与完整实际层范数 → 精确 Q12 字节 → 原 decoder → 完整逆 patch | 三个源码文件及五个方法完成独立静审，执行数为 0 |
| R3 callback-history | 同一 request future/receiver/dispatch 上冻结可观察回调前缀 | 并行分支记录 adapter 64/64 原生通过；本根线程未重跑 |

cohort 的模型输入消费仍为 Unknown，不能把可见工具结果自动等同于下一次模型实际输入。撤销定义为后续接收者选择截断；已经选中的旧帧可能在 unsubscribe ACK 后排入队列，不声称 ACK 就排空所有在途帧。R3 的 callback-history 按 observer invocation order 记录前缀，明确 transport delivery、model input、decision cohort 三项绑定为 unknown；新 TrainCausalPolicy accessor 对缺失输入绑定拒绝，旧 raw accessor 仍存在，不能称全系统强制训练隔离。

materializer 的新地址合同为 memory.q12.input/output 及 canonical rROW.cCOLUMN，C-order、bias 最后一行。它从完整源字节计算两层真实范数，要求每个 Q32 delta.raw 都是 2^20 的整数倍，用 checked 加法拒绝 i16 溢出，保持其余字节，再通过原 decoder。逆变换要求精确候选字节与摘要匹配并恢复完整源摘要。该纯函数返回不可变数据，不提供 current-owner 或版本采用权限。见[完整候选](R2/memory_materializer_002/FULL_SOURCE_REVIEW.json)和[主审](R2/memory_materializer_002/ROOT_REVIEW.json)。

新发现的具体接口缺口是：原 V3 更新器没有 Q12 格点门。e=1/2、m=1、lr.raw=2^20、scale=1 可以产生合法 delta.raw=2^19，可能通过原信任域，却无法写入 Q12。下一候选必须预先固定可表示 profile，并对全候选编码失败明确拒绝；不能提交后舍入、删除不便表示的坐标，或把失败叫作 NoUpdate。真实评价、原 ArtifactOwner 发布、独立选择以及冻结 Cell definition 的合法版本转移仍需同链完成。原 Temporal split genesis 不能直接借用于 Sparse/HMCELL3 升级。

### 5. HIA 的具体作用与当前限制

HIA 适合把 Cell 合同落实到确定的 ABI、数值内核、状态/参数布局、消息 codec、预算和 patch/verify/rollback。它解决执行与可检查性，不自动解决目标、表示、有效样本或跨来源收益。此前已存在的 clock/lattice 小模块 native 资格继续有效于它们自己的固定输入和 profile；不把这些旧计数用于新 decoder。

新 midpoint decoder 的完整 51 文件源包已恢复并保存：[Hepta_HIA_Midpoint_Decoder_Candidate_20261231_Recovered.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-7d1e0a142ee08191bb8df4911d876b01_8da960a3c0b48191a74898256d846263&account_id=personal)。原 50 个成员字节及原 BUNDLE 均核对，新 archive 为 156,354 字节，SHA256 f63f82d286faf99ea507aed73ad585215544910a62296abba96ebd685d0832dd。

候选从固定端点得到 136 个精确域，整数 midpoint 及 nearest-ties-even 转换；第一轴模块为 58/59 个操作、3 个基本块、1 个函数。不同精度档的最大中间整数需要 62/64/66 bit，安装 profile 没有 i128，不能因第一轴成功想定其他轴也成功。本轮对该候选的新 HIA admit、compile、native 执行均为 0。

在执行器短暂恢复期间还固定并检出 Hepta 编译器源 83f8b04d。当前源与先前安装 H profile 的 compiler/helpers/worker 身份不同；没有清空 owner selector 来强制选择 fallback，也没有启动新编译。即使未来本地直接 emitter 执行成功，也应单列其源、ABI、linker、运行边界，不能继承原 MCP profile 的资格。

### 6. 最新方法与 BP 替代范围

新增一手资料阅读把“更新公式是闭式”与“整个训练链不用梯度”分开。

| 方法 | 固定一手材料的实际内容 | 对本项目的含义 |
| --- | --- | --- |
| COLA，ICML 2026 | 官方 optimizer/autodiff 实现仍有局部 autograd、proxy loss 和 Adam/SGD；旧状态可 detach | 可研究局部在线学习和时间信用，不是全面无梯度 |
| Forward Projection，Nature Communications 2026 | 官方 MLP 路径以 no_grad、投影目标和 ridge 求解构造层；需要标签；Gram 求逆异常有 identity fallback | 可比较局部表示构造；fallback 不能冒称同一目标已解 |
| DISCO，2026-09 预印本 | 六个视觉域、冻结 DINOv3、LoRA/router 和辅助 KV，仍有内部 BP | 是协作单元的具体证据，不是开放语言 foundation model 已涌现 |
| M-ORE，ICML 2026 | 论文存在；所读官方固定仓只有 README/LICENSE/.gitignore | 当前无法以该仓声称复现算法 |
| RLSEdit | 递推写入前的 compute_z 仍使用 Adam 与 backward | RLS 写入不等于目标生成全过程无 BP |

来源：[COLA](https://proceedings.mlr.press/v306/wang26be.html)、[COLA 官方源码](https://github.com/Criticality-Cognitive-Computation-Lab/COLA/tree/837b945db9dbb599d03a27bc0745d81d80182ceb)、[Forward Projection 正文](https://pmc.ncbi.nlm.nih.gov/articles/PMC12988171/)、[FP 官方源码](https://github.com/robertoshea/forward_projection/tree/29ea819e1661db8d3e4e683fe0beec5ffb321fc7)、[DISCO](https://arxiv.org/pdf/2609.36770)、[M-ORE](https://proceedings.mlr.press/v306/li26ji.html)。COLA 本轮读到论文摘要和完整相关官方代码，未声称读到不可取得的全文；以上新方法本轮均未做外部模型复现实验。

### 7. 内部算子权重与下一条证明路线

直接改 A 的 rank-one 方向已准备独立理论和九组精确控制源码，尚未执行。固定 A、b，令 R=(I−A)^{-1}、p=Ru、α=v^\top p、β=v^\top x₀；对 A_t=A+tuv^\top，在明确的稳定区间内：

\[
x_t=x_0+\beta\,\frac{t}{1-\alpha t}\,p.
\]

用 z=t/(1−αt) 重新参数化，固定多输入和输出目标可化为一维二次问题，并把保护任务的约束变成 z 区间交集。原始 t² 正则与 z² 正则是不同目标，不能相互替代。多输入共享的正则只计一次；若原驻点多项式恒零，则目标为常数、可选零编辑，而非声称有限个隔离根。

多边同时编辑仍有交叉耦合。即使 V^\top R U 为对角矩阵、状态响应解耦，共享输出目标、保护约束和稳定预算仍可能耦合，不能让各 Cell 各自最优后直接相加。修订后的明确反例、完整旧版、逐处修订、理论与九组控制源均保留，见[源级完整包](R2/operator_rank_one_edit/FULL_SOURCE_REVIEW.json)。原 R18/R19 的 Q1=1 导致 I−Q 不可逆，不能直接套严格收缩公式；有限 Markov 平均报酬的单独扩展正在推导，尚无新执行资格。

### 8. 发布、原件与仍需闭合的验收

独立 CI 修复 PR #8906 已正常推进到 62cbdff79c51f5aecba8b5dc0ff5bdc813d1797b，并保留 main=7600 的完整内容。实际 Codespell 2.4.3 复现固定 145 文件的 552 条诊断，原 exit65 保留；15 个窄边界控制通过。接受记录绑定完整源文件身份、精确行号/token/建议/次数；新错误、变化源、缺失记录和未知工具错误仍拒绝，未扩大一般忽略词。完整 tree 检查重算 145 个 pin 全部匹配，Ruff 实际通过；它们不替代全仓 Codespell 或 GitHub required checks。最后读回的 blocking、architecture、v8-canary 仍排队。旧 Mac 完整 checkout 作业终态 UNKNOWN，没有用新 key 重跑。

并行 R3 的 callback-history、统计推导、确认诊断、组合候选和报告已保留在同一研究分支，本根线程的新提交以实际当前 head 为父、使用 expected_sha 和 force=false。R3 新 draft PR #8917 的组合对象不是 main 合入，也没有借用组合后未执行的资格。研究的单次 CI 与完整仓库 CI 分开报告。

执行器短暂恢复时已逐字恢复并上传两份完整原件：criticality 原始执行包、HIA midpoint 全源包；随后执行器再次返回 exec-server 502，H 通道仍没有客户端。源已同步 GitHub 的部分可继续审阅，旧远程 job 必须沿原身份取终态，未知状态不当成失败或未启动。

| 剩余对象 | 需要实际闭合的条件 |
| --- | --- |
| 真实输入与 cohort | 模型输入所有者绑定实际消费前缀，覆盖并发、乱序、缺失及撤销边界 |
| 提案到模型字节 | 原 V3 真实输出、明确数值/address profile、完整候选 materialization 与实际 decoder 同链通过 |
| 参数采用 | 独立评价与 Selector、原 current owner 发布、合法 Cell definition 版本转移、后继任务实际使用 |
| useful work | 独立来源/任务群、全成本净收益、持久风险预算与唯一实际消费，不能按 ACK 或记录条数付款 |
| Circuit 组织 | 固定图/学习图/删边/集中模型同预算对照，状态切换稳定、通信与恢复成本全部计入 |
| HIA 新内核 | 本候选自己的 admit/compile/native 和完整 ABI/profile 绑定，再接实际 consumer |
| Chain 压力 | 原 16-worker、4 秒目标下独立确认成功，保留真实资源条件与完整阶段成本 |
| foundation 能力 | 教师关闭后的时间外、组合新任务及跨来源保持；用户数和 Cell 数不能替代此证据 |

当前能给出的结论是：可实施的局部直接学习、实际参数读写与通信内核正在逐段连接，且已取得可复核的新结果；“全面无 BP 优势”“自发汇聚所有模型能力”和“全部 blocker 闭合”仍没有充分证据。本轮始于 13:33:04 UTC；此截面未达到 20 小时，不把排队、离线等待或一个长时计算当成已完成的持续研究。

## 历史核验截面：2026-12-31 16:36 纽约时间

### 最新主线与代码进展

最新完整 Hepta 目录核验固定到 325d08350a779e25d7b0089fd6dd7ace603ce958（主线提交时间 15:52:54 纽约时间），root tree 为 4a30161eae3be10463fd4e60a0b14702ad7140c8。共有47,375项、40,807个blob、6,569个含root的tree、981,639,138个Git声明字节。45个新目录查询均非截断，复用670个身份相同子树，全部tree按Git编码重算一致；相对79313增加381个文件、修改18个、删除0个。新增79份固定文件做完整字节身份核对，具体语义审阅范围另列。完整库存与逐行语义审计分别记账，原79313原件未改。来源：[目录回执](R2/latest_325d/INVENTORY_RECEIPT.json)、[范围与增量审阅](R2/latest_325d/OWNER_DELTA_REVIEW_ZH.md)。

普通原生CLI已能实际调用同一Agentd、当前artifact owner及完整参数载荷。新的hcsn-stopping-comparison将两个真实停止头在同一时钟、同一完整episode目标下比较，固定理想观察律中值差为253/3584。上游80 passed / 820 skipped的资格有28/28份源和依赖与325d一致；早期71项资格的24份源只剩10份相同，不能沿用为当前全树资格。两条调用仍为DENY_ALL、无新learning ledger、无独立经验选择/采用。依据：[原生比较原文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/325d08350a779e25d7b0089fd6dd7ace603ce958/research/hcsn_stopping_pair_consumption_20261231/README.md)、[实际资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/325d08350a779e25d7b0089fd6dd7ace603ce958/research/hcsn_stopping_pair_consumption_20261231/QUALIFICATION.json)。

HIA已有新的有限原生资格：clock memory为153 owned +6 build=159 native，另6次Core VM；lattice stopping为103 owned +12 build=115 native，另12次Core VM。不能继续把这些模块概称为只在解释器运行；也不能把这些固定ABI例子扩大为任意Cell、持久belief恢复或自然任务收益。根已独立读取固定README和账目；未重跑上游资格。依据：[clock账目](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/325d08350a779e25d7b0089fd6dd7ace603ce958/research/clock_memory_native_qualification_20261231/ACCOUNTING.json)、[lattice账目](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/325d08350a779e25d7b0089fd6dd7ace603ce958/research/lattice_stopping_native_qualification_20261231/ACCOUNTING_ADDENDUM.json)。

### 本轮实际完成的消息编码实验

从Circuit误差与精度分配推导，已前进到真实checkpoint的body→head字节协议。固定同一166个参数和全部已曝光5,249行特征，三种delta预先固定；编码器只使用特征、权重及固定规则，不用原预测或标签选位数、选回退。四条流先完成flush/fsync及ENCODING_SEAL，再独立读取原logits/预测核验。

| delta | 八维位数 | 压缩行 / 原64B回退 | 完整消息字节 | 相对raw少 | 决策变化 |
| --- | --- | ---: | ---: | ---: | ---: |
| 1/4 | 6,6,6,6,7,7,7,7 | 4,084 / 1,165 | 348,494 | 39.819680% | 0 |
| 1/16 | 8,8,8,8,9,9,9,9 | 4,948 / 301 | 309,144 | 46.614907% | 0 |
| 1/64 | 10,10,10,10,11,11,11,11 | 5,170 / 79 | 307,283 | 46.936277% | 0 |

raw完整流579,083字节；上述成本包括每行46字节身份头、完整context、padding、压缩payload和全部回退。更小delta增大单个压缩payload，却降低昂贵回退，因此完整流在本次更小。这不是包括CPU/未来分布在内的全局最优证明。

统一二进制浮点舍入界约1.0922e-14，包含次正规数项和中间值上界。压缩head用精确Fraction，只有严格margin>2delta才压缩；否则发送原64字节，接收方按原顺序binary64 head重放。原5,249行logits逐位匹配，三个方案各自没有误差界违反、身份变化或预测变化。十二组控制覆盖端点、零bit、padding、非法mask/来源、超范围、非有限值、严格等号及数值边界。

CPU代价必须一起计入：raw pack与unpack+head共0.086690秒；三臂各自规划、编码与解码核验分别2.287649、2.485301、2.573491秒。科学worker wall8.618763792秒、CPU8.606049秒、峰值RSS69,353,472字节。总47,241次head求值等于冻结9N上限；0新body forward、0训练、0参数写入、0native编译、0网络消息。当前实现明确有字节收益及CPU劣势，还不能声称端到端加速。后续快速decoder将单独冻结和验收。

完整48成员原件2,858,653字节，SHA256 debea5deecae517420f1852efef5fa5b494ef27f403bd65513e9567eb6679e37；包括源、12份固定输入、四条真实流、逐行核验、控制与原始日志。[完整结果](R2/feature_message_codec/publication/RESULTS_ZH.md)、[原件](R2/feature_message_codec/FEATURE_MESSAGE_CODEC_V1_ORIGINALS.zip)。

### 普通MCP V2已实际资格并发布

[PR #8913](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8913)正常CAS追加到b3b23882307b27cf3c343dc3ac80190b40ab0c89，父为受测候选72eeecfc749ac1487dff26bcbc9858fb8d5199d5。adapter 53/53、host library 190/190，共243个独立方法；2个真实HTTP控制先单独运行，随后已包含在190项内，不重复相加。旧model-only driver对真实MCP的拒绝保留，正向控制经过公开trace API与同一原始事件流。

新增控制包括typed start/source关联、同流序号、元数据预算、未poll future丢弃、撤销/取消和首次poll不延长deadline。原任务退出0、日志完整；4GiB峰值触及上限，memory.max事件12,693，OOM/kill为0，不能说没有内存压力。按照原AGENTS顺序测试后做scoped fix/fmt，未在fmt后重测；六文件变化经独立词法差异与对应块审查，保留格式化前/后的不同身份。

这是显式Remote client库入口与受控实际HTTP资格，生产TUI默认安装、真实完整cohort和每次动作的实际输入消费仍未完成。本轮生产cohort/input-consumption测试数为0。正在由原Core采样所有者生成有界、完整性明确的可见response批次，再沿同一AppServer监听器和普通接收流传递；缺少合法final-use回执的输入消费保持Unknown。[固定资格全文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b3b23882307b27cf3c343dc3ac80190b40ab0c89/research/decentralized_cell_learning_20261231_ed6d/ordinary_mcp_trace_native_001/README_ZH.md)。

### 最新权重编辑技术的关键区分

对RLSEdit官方固定commit6688b89e1ea03a9e788ec8f940f4b658e36d1848的源码核查，递归小矩阵权重更新之前仍调用compute_z：该函数对delta创建梯度、用Adam，并执行loss.backward与opt.step；Llama3-8B配置为25步。因而其RLS更新不能被概括为整条编辑链无BP。本文没有执行该大模型复现。[论文](https://arxiv.org/abs/2601.15686)、[固定compute_z](https://github.com/Euphoria040201/RLSEdit/blob/6688b89e1ea03a9e788ec8f940f4b658e36d1848/RLSEdit/compute_z.py)、[固定配置](https://github.com/Euphoria040201/RLSEdit/blob/6688b89e1ea03a9e788ec8f940f4b658e36d1848/hparams/RLSEdit/Llama3-8B.json)。

2026-12-30的Weight-Space Programming实验证据也应按具体任务解释，不能升级为任意表示或全面训练优势。针对Hepta，解析局部字段、固定特征读出和受约束的小参数更新是已能严格推进的对象；encoder/新表示、缺失反馈、跨来源泛化和teacher脱离能力仍需独立数据与比较。[一手稿](https://arxiv.org/abs/2612.48142)。

### CI与采用链的下一实际门

Codespell最新真实GitHub失败为固定a65下145个文件的552条finding。已用实际2.4.3逐字复现；恢复原配置skip后仍是同552条，原exit65和所有输出保留。窄位置审阅修复的14项行为测试与同源扫描首次通过，只有完整Git blob、路径、行号、token、建议及次数全匹配才接受；新词、新位置、变化源和未知工具错误继续拒绝。当前仍待独立审阅、完整仓库扫描与远端CI，没有将局部通过写成required CI通过。

PR8914仍只关闭了原live owner历史参数查询的有限工程门：58项owner测试与另11项registry检查。旧签名seed得到NoAdmissibleUpdate，不能算成功采用。325d新的两个参数头consumer也没有改变这点：其ArtifactKind=Parameters及实际读值，不等于从同profile新参数提案物化到模型字节、独立选择、升级Cell并在下一任务消费。正在沿原writer、当前历史、同profile对象与真实consumer逐段推进。

Chain C30已正常推送，根独立回读PR #1120当前head为720d318ed183b0fd8cc5da7d19731a9f8021a954。同一source e415a434daf35d42f0e1a63e5c94e6c169b36250通过34/34 publication方法及44/44 source方法；真实metadata、staged、clean、pre-push和structure-only门完成。普通native Git保留原hook、无force，精确source→metadata对由代理逐字核验；此前57学习方法未重跑，四个相关源文件身份保持。HOLD_NO_GO、旧KeyError29、资源失败、UNKNOWN和原始压力期限失败保留。远端全CI及真实多operator收益仍分别验收。[PR #1120](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1120)。


## 历史执行补充：2026-12-31 20:43:36 UTC

### 从稳定性推导推进到通信精度合同

本轮新完成 Circuit 通信误差和整数精度分配：同一固定 epoch 上，消息误差经非负比较矩阵传播，稳态包络为 R d，其中 R=(I-A)^{-1}；量化映射允许周期，不能把误差稳定写成状态必然收敛。实际有限任务使用真正消费的状态版本递推误差上界，再以严格分数间隔判断是否保持动作。异步渐近结论需要公平更新与最终新鲜性，没有虚构统一时延界。

把输出敏感度和反馈合并为 a_e=(c^T R P)_e kappa_e，才能分配消息精度。连续分配由精确水位式求解；整数向上取整保持误差门，费用差有明确上界。同成本、独立几何衰减时最大边际收益贪心最优；异成本比例贪心有费用6对最优4的反例。HIA可执行这个已明确的数值子程序，当前新增包仍是数学和标准库参考。

15项方法已首次实际通过：81个profile在1165个预算上分别核KKT、取整和完整整数枚举；另有60事件有限版本界及200次异步控制。外层wall0.594166958秒、CPU0.435784秒、child RSS15335424字节，冻结源不变。完整16文件包23385字节，SHA256 5eb184145c919fc5018bac18a288f375179b527aa8ca8b88bd50bd5d258937e3。合成例13对18只是可变payload bit算术，不是实测网络优势。源码与原件在 R2/circuit_communication/。

实际5249行冻结特征上的codec切片已开始准备，计划固定权重、固定三种误差目标、真实pack/unpack、完整头部和fallback成本；尚未执行，不能将其计入上述结果。

### 原生发布与准确接线状态

masked-value内核现已正常CAS发布：[PR #8915](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8915)，commit a46a393ff990bb9210ed8160ad4ada7f4853e1d0。其10/10属于固定cab48候选上的5项新增和5项原合同控制，391未选择；没有新增solver、owner接线、训练或参数采用。完整原件145987字节，SHA256 27ddc67f5fd572af96617380727c21d4c39ee46b9f059c6ce8cc0e0716f3a80b。历史查询#8914的233861字节原件也已双机核对并纳入本分支，两份包不重跑原生任务。

公开ordinary trace V2的P4资格已真实准入并开始冷构建，原job为1a2cdc7d2aa-13a23-5991；4GiB/CPU1限制，源6ad1+已发布72ee的7个overlay。当前尚无测试终态，不能借用V3的189项通过。

请求观察器还需更准确区分：固定6ad1的EncodedRequestBodyObserver是trait与transport接缝；对该截面codex-rs下Rust源码的符号搜索未找到具体实现或安装调用方。setter会禁用该turn的WebSocket，observer返回Err会拒绝原请求。因此不能把已有接口写成普通client已装好输入消费owner。这个搜索不排除外部嵌入、生成代码或后续main实现；补充原件见 R2/trajectory_causality/INSTALLER_PERMISSION_ADDENDUM_ZH.md。

Chain同一3ede源码转到有空间的Mac后实际完成32/32 publication-boundary和44/44 source-contract，0skip；此前57学习功能组未重复。真实metadata pre-commit随后以exit2和“project boundary failed: 29”拒绝，尚未生成或推送C30元数据。原ROG配额错误、严格缺blob拒绝及unknown/fence状态全部保留。当前是具体提交路径的来源映射阻断，不能用有限套件通过代替最后这道门。


## 上一固定续进状态：固定到 79313c58，实际结果截至 2026-12-31 20:16:46 UTC

本节覆盖下文较早截面的进展状态，较早记录继续作为原始证据保留。GitHub 已有普通 Agent 观察路径 V3（PR #8912）、公开 trace API 候选 V2（草稿 PR #8913）、原 live owner 历史查询（PR #8914）。其中 V3 的 HTTP 正向/负向 2/2 和 host library 189/189 已实际通过；V2 尚未启动新 Rust 资格；历史查询的 58/58 原生检查实际通过，随后完成限定 fix/fmt 并发布。三者不能相互借用资格，历史查询尚未执行成功的新参数采用和后继收益。

### 最新全量清单与研究进展

79313c58a6dddcc25b03d75fa4f9ce24b2ecb639 的完整清单含 40,426 个 blob、46,947 条 tree/blob 项、970,633,330 字节。328 个非截断查询重建全部目录，6,522 个 Git tree 的对象身份逐一复算一致；清单 gzip 为 1,737,642 字节，SHA256 88289882516187554fd7c7eb9723936e046fb91fdcc53457a548203a49523a7f。相对 d532 多 776 个文件和 24,314,343 字节。compare API 只返回 100/127 个提交及 300 个文件，不能据此声称差异完整；这里的全量覆盖来自完整树清单，语义审查范围仍另外列明。

最新 Direct13 已从源码方案前进到一次合成 binary64 数值与留存资格：13 组、14 次公开候选调用、24 次评价进入/21 次完成、3 次返回接受更新，13 次独立参考调用中 12 次返回、1 次预定停止。原结果明确 neural_model_forward_calls=0、full_stem_updates=0，strict_global_gap、natural_law_calibration、net_utility_improvement 均为 null。本次读取其固定接受记录，不把这些合成更新记成新的 foundation model 训练。R15 金融五矩核及其外层 wrapper 仍是 source-only；该截面的 SOURCE_STATE 明确尚未执行新的矩/参数字段计算。


固定 79313 的生产增量还新增了 ordinary worker 的真实 opt-in CLI 调用方：shared-learning descriptor 绑定原 owner、完整 Decision、现有 ContextAttached 和 WitnessAcknowledged 历史，然后复用同一 runtime handle 运行 durable learning。上游原件是 TEST04 的 540 通过/4 失败/6 skipped，再对同源四项残留执行 TEST05 的 4 通过/546 skipped，不能改写成一次 544/544。完整新 CLI 成功任务、新权重选择和消费仍未执行。原映射与身份复核随 R2/latest_79313 一并保存；这是并发上游的进展，不计成本代理新写代码。

### 同权重、不同算子：实际 10,498 次前向

完整结果在 R2/profile_function_comparison/。全部 166 个参数按 f64 位模式相同，分别执行原吸收型和反射型函数，共 5,249 个配对输入、10,498 次前向、839,840 个 body steps，零训练、零参数写入。所有划分以前均已曝光，因此这次回答函数身份和机制问题。

| 划分 | 行数 | 吸收型正确 | 反射型正确 | 决策变化 |
| --- | ---: | ---: | ---: | ---: |
| fit | 256 | 195 | 195 | 0 |
| development | 1,495 | 1,135 | 1,135 | 1 |
| official_test | 3,498 | 2,522 | 2,520 | 3 |

反射型全部 5,249 行特征/logits 与前序读出实验 CSV 逐值差为 0。官方正确数只差 2，约 0.0572 个百分点；两者仍有 976 行共同错误。这闭合了旧 CSV 的数值互操作疑点，却没有把主要性能缺口定位为这一处 profile。两个 profile 的完整观测和场定义不同，不能称为单独改变上边界的因果实验。官方平均 CE 从吸收型 0.9728119840 到反射型 0.9726134551 略降，正确数却减少，再次要求优化目标与实际任务门一致。

实际成功科学执行为 ROG job 1a2cd7e00c0-13a23-5637：wall 6.004777506 秒，整个受控组峰值 274,079,744 字节、1 GiB 上限、OOM 0。Colab 不具备 ready account、Kaggle 401、Mac RLIMIT_AS API 拒绝的原件均保留；这些失败都没有科学前向。后续只读比较耗时 0.296323646 秒，没有重跑模型。最终 74 文件证据 ZIP 为 2,738,031 字节，SHA256 96a3647b207b2c3c7809cbc4e495aea662918b4e7b57eca1eefbeb64247e2307。

### Cell 表示迁移与轨迹因果条件

表示迁移的 11 组 Fraction 控制已实际通过。若新特征在所需域上满足 phi=Tz，原数据摘要变为 G'=TGT^T、b'=Tb；可逆 T 下，同一 ridge 目标还要求 w'=T^{-T}w、w0'=T^{-T}w0、Lambda'=T Lambda T^T。只给统计量换坐标 ID、继续使用原 lambda I 会改变目标。新增非线性特征与 outcome 的交叉信息不能从旧 G,b,c,n 自动恢复；完整推导、反例及近似迁移误差界见 R2/feature_migration/，原源码与实际控制 ZIP 已在 Library 固定保存。

轨迹因果性 V3 完成首次实际运行：14/14 方法、1,296 个精确有限 MDP 情形，wall 0.414217875 秒；零真实 Agent 事件、零模型前向、零原生编译。V1/V2 仅作执行前审阅，未运行。其结论给后续接线明确约束：

1. 模仿误差界需要相同、与策略无关的“下一完整历史及成本”条件核。若教师使用记录外的信息，仅匹配记录中的动作分布可能仍有真实回报差。
2. 一个 response 产生多个工具调用时，动作必须按整个联合决策批次处理。两个系统逐调用边缘分布完全相同，联合分布仍可 TV=1，任务结果差为 1。
3. 设教师历史下第 t 步联合动作 TV 误差为 epsilon_t，H 步每步成本在 [0,1]，则总成本差不超过 sum_t min(1,sum_{s<=t} epsilon_s)。即使逐步误差很小，也可能累积成二次量级；不是无条件 H epsilon。
4. 只观察一个动作，两个未观测动作回报相反的世界仍可产生相同日志。任意规则在其中一个世界的 regret 至少 1/4；增加相同覆盖的用户不能消除这个信息缺口。
5. 工具结果被交付，不意味着生成当前动作的模型曾消费该结果。同批动作共享生成时输入引用；之后到达的 reply 不能倒填成另一动作的先验上下文。

以上是有明确假设的数学推导与有限控制。模仿分布漂移的基本问题沿用 Ross–Bagnell 2010、Ross–Gordon–Bagnell 2011 的经典分析，不把其优先权归于本项目。

### 真实来源接口与本次已发布的工程修复

固定 6ad1 的 EncodedRequestBodyObserver 处于 canonical JSON 编码后、传输压缩/签名前，原 Completed terminal 可关联 response_id。源码中已有真实请求入口，不必另建模型服务。但它属于原 owner/provider-policy 合同，开启 observer 会改变 WebSocket/HTTP 路径；不能默认普通外部 MCP 拥有该权限，也不能把完整 body 当可公开的全部训练内容。

现有 SamplingResponseCompleted 只汇集前 256 个调用 ID，且没有完整性或实际消费输入标识。后续应在原流上形成有界、获准可见的输入引用和完整 cohort 关联，保留 request attempt、连接/来源代次、session/thread/turn/response/call 身份。信息缺失继续保持 Unknown。只读源码映射在 R2/trajectory_causality/READONLY_COHORT_SOURCE_AUDIT_ZH.md。

| 工作 | 固定发布对象 | 实际资格与剩余边界 |
| --- | --- | --- |
| 普通 Agent 的私有 MCP 观察 V3 | PR #8912；6ad1febc0f6c619de5faa1c130caeec5300cc27f | HTTP 2/2，host library 189/189；model-only 身份不变；普通捕获为 DENY_ALL |
| 公开 ordinary trace V2 | 草稿 PR #8913；72eeecfc749ac1487dff26bcbc9858fb8d5199d5 | 完整静审和字节发布读回；0 新 Rust 资格；延迟首次 poll 的 deadline 修正已在候选中 |
| 原 live owner 历史查询 | PR #8914；2448f2b538120938a0441955357dc4666dc6ae40 | 原生 58/58，registry 另一次 11/11；限定 fix/fmt 后未重测；成功参数采用仍未执行 |
| CI 身份与执行分片 | PR #8906；a65a4efb155a68c9187d55fd825eafd967f4e9ef | 83 个本地方法通过；截至本次检查 9 个 check-run 仍 queued，不能记整体 CI 通过 |
| Q24 prospective owner 转换 | C30b 未发布候选 3ede121713c007a568abca37075a4bc607cdb464 | 原 57/57 功能控制通过；新来源套件 31 方法通过，1 方法因磁盘配额有两个错误；后续 44 项尚未在新源执行 |
| masked-value 原生统计内核 | 独立 cab48 候选，待发布 | 新增5项及直接相关旧5项合计10/10通过；391未选择；test/fix/fmt实际完成，原始回执待发布读回 |

历史查询冷编译与测试 wall 1,077.6071 秒，测试体 11.621 秒；4 GiB cgroup 峰值达到上限，memory.max 事件 9,289 次、OOM/kill 0。不能把“无 OOM”写成“无内存压力”。原编译失败、资源入场拒绝和 cargo-nextest PATH 失败均保留。C30 的未来启动 fence 与当前进程是否静止是不同状态；原未知请求没有被重放或改写为成功。HIA tracking 的原请求仍 UNKNOWN，尚无新的 Core/native 执行。

新结果进一步支持一条具体路线：观察与输入因果关系先合格，Cell 局部编辑保留表示/目标合同，再由既有 owner 验证采用和后继消费，最后评价独立任务的净收益与通信成本。Circuit 拓扑、更多参与者和链上登记均不能替代这些环节。一般性 BP 替代和全新 foundation model 仍需真实跨任务、教师断开、长期保持与同质量全成本证据。


## 二、固定源码、清单覆盖和项目状态

| 截面 | Commit | 文件数 | Git blob 总字节 |
| --- | --- | ---: | ---: |
| hepta-private-ci 本轮研究基线 | `6cfe32e45411b6d7b7e9c7492ea76f368d882252` | 38,039 | 882,661,147 |
| hepta-private-ci 第一追加截面 | `8f002e40209b849d55f56a33a35f3e006a63bf70` | 38,563 | 912,828,170 |
| hepta-private-ci 第二追加截面 | `e06730e5416b708598fc3e6968afcb005a75b6a5` | 38,858 | 919,992,430 |
| hepta-private-ci 第三追加截面 | `11be353d9d636efbe2f99703c68902706542cc8f` | 39,000 | 925,186,102 |
| hepta-private-ci 第四追加截面 | `8bf1d53bdd155854133e27a27fab1b52ae7d106e` | 39,400 | 930,535,415 |
| hepta-private-ci 第五追加截面 | `7721ce6f8a0ddc3fc8286633bf3eadd7547b5b18` | 39,554 | 937,578,440 |
| hepta-private-ci 第六追加截面 | `d532d363df85d02505830fe5dc215fbbf6f97ca9` | 39,650 | 946,318,987 |
| hepta-private-ci 最新固定截面 | `79313c58a6dddcc25b03d75fa4f9ce24b2ecb639` | 40,426 | 970,633,330 |
| Trillionnium-Chain main 审计截面 | `660e56ddb933c9a30740599d86ea932d07dc6f5e` | 41,872 | 3,981,513,006 |
| Trillionnium-Chain 学习续接 | `ee99419a7c773f9d1ca1d940faf5bd7b0031915a` | 42,715 | 4,053,849,903 |

原三个基线清单分别由 285、424、435 个完整查询构成，保存每条路径、Git blob 和大小。Chain 学习截面的文件数和总字节与远端 CI source.json 一致。三树重复 blob 分组分别为 1,824、2,247、2,258；重复内容不自动意味着可删，因为路径可能属于不同版本证据或独立消费者。

第二追加截面相对 8f002 有 34 个提交、296 个改变文件（新增295、修改1、删除0）。以60个非截断新 tree 查询和608个已核对、SHA相同的子树恢复全量清单，共45,143条树/文件项。清单原件为 `Hepta_Repository_Inventory_e06730e5.json.gz`，1,676,517字节，SHA256 `793deda6aa898841041016b54b2d59d5ecfec2497ba65f00e376d0774c2b310e`。Chain 后继 C29 的17个文件另有逐文件发布读回，不将其误写为 ee994 原清单。

Chain main 的 evidence 占 3,785,561,898 字节，学习截面占 3,790,292,929 字节；仓库体积主要来自证据，不能把体积增长视为能力增长。这两个固定树的 `.hia` 文件数均为 0，结论不覆盖其他分支或外部 HeptaRuntime。本轮没有删除其他任务的材料或 HIA 分支。

Hepta 已有原生 Cell、候选类型、分区状态、日志回放、checkpoint、owner、HeadLearningContract、统计合并和 typed circuit/router。上游七族、十一角色、十七绑定可继续使用。e067 已把显式 Cell 历史 descriptor 接入真实 Agentd 进程 bootstrap；本轮独立 robust 分支修复了真实 scorer 的来源身份。剩余缺口应准确写成外部可见事件到学习 owner 的生产组合、延迟 outcome、真实采用与后继使用、跨来源净效用，不能继续笼统写成完全没有进程入口。

Chain 已区分运行、学习、发行与工作资格。前序 C28 checkpoint 长度/锁生命周期修复、90 项 Rust 检查和独立 fork 控制已发布；前序 native V2 的 21/21 与受控 QR→candidate→冷评价链条有原件。这些不是本轮重跑，也不是多 operator 网络证明。PR #1120 的 base 是 `fix/chain-owned-paired-readback-v12-20261227`，不是 main；prospective merge 与 head 具有相同源码树，旧 `cell.rs` 来源 pin 拒绝不只发生于 merge commit。

## 三、新的九臂实验与独立复核

### 精确对象和来源边界

本轮运行的是 **reflected operator**。归档 `native_original/network.rs` 声明 `hepta.hcsn.reflected-network.fixed-physics.8cell-166parameter.research.v1`，step 明确调用 `reflected_law_step`。166 个初始数值来自 seed 271、20 epoch、480 次 Adam/BP 更新的 absorbing-profile 训练结果；原训练使用 BP，不能把冻结其数值后的局部编辑称为从零无 BP 训练；固定来源 `tools/hcsn/reflected_network_20261221/fixtures/SOURCE.json` 明确声明这不是一个新的兼容 checkpoint。

本轮新增静态核对直接读取原 NPZ，七组 float32 参数逐项精确扩展为 float64 后的 1328 字节，与 initializer 和 trained_raw.hcsnq 参数段完全一致；selected 与 epoch20 的 NPZ 本身也同字节，SHA256 为 c896435c592be5eab59f12d0045c684af2dae93dc6b34a7f454ae5dc67bbfaa2。核对没有模型前向、拟合或再次读取官方 test。原 initial 归档的整体失败来自随后 anchored 模型超时，不能把已完成的 raw 20 轮误判成未完成。[精确来源报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/374530b68b91d97407bcd56e4b655951ff2723bf/research/readout_objective_alignment_20261231/profile_compatibility_001/README_ZH.md)

因此，前 608 字节是从 absorbing 训练数值导入 reflected 运算的 76 个 body 参数。九臂之间这些数值、reflected 执行函数、8 个特征及 bias 全部冻结，仅改变后 90 个读出数值。**实验验证迁移数值初始化下的冻结 reflected 表示之读出目标；不证明原 absorbing checkpoint 被修复或保持，也不比较两个 profile 的同等训练效果。**

固定使用 256 条训练记录；历史开发集 1495 条已曝光；前 128 条保护记录仍是训练记录。所有候选在 08:57:33.032708 纽约时间封存，随后先核对旧 fixture 和原生特征，才下载完整官方 test。3498 行保留原序，无筛选、重采样或 seed 搜索。全仓更早历史是否使用过官方 test 未被证明，因此只称本轮未用于候选构造/臂选择的单次确认。

最终协议 SHA256 为 `3dbf84851d8437f6a6cdcfbd39bbd55c2ad0824154e4f240c761b7fed777a4f8`；审查前协议原件保留。两版均预先声明展示九臂描述性官方 test 分数，且只有 protected-margin 是主候选，禁止依据结果换臂。

### 所有结果，包括失败

| 方案 | 训练正确 /256 | 历史开发正确 /1495 | 官方 test 正确 /3498 | test mean CE | 修复 / 退化 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 原数值起点 | 195 | 1135 | 2520 | 0.972613 | 0 / 0 |
| 复用 one-hot ridge | 181 | 1019 | 2333 | 1.875852 | 128 / 315 |
| 中心化 one-hot | 181 | 1019 | 2333 | 1.875852 | 128 / 315 |
| ridge 正温度 | 181 | 1019 | 2333 | 1.218609 | 128 / 315 |
| 训练 RMS 尺度目标 | 175 | 1001 | 2216 | 1.300626 | 118 / 422 |
| one-hot，λ=256 | 180 | 1066 | 2303 | 1.076603 | 49 / 266 |
| 无硬保护边际投影 | 196 | 1136 | 2514 | 0.972437 | 24 / 30 |
| **预指定：边际投影加保护** | **197** | **1135** | **2524** | **0.970122** | **25 / 21** |
| softmax CE 最后迭代 | 200 | 1127 | 2506 | 0.981068 | 67 / 81 |

CE 最后迭代未通过预定数值门，原样保留诊断结果，没有追加训练或放宽门。主候选准确率从 72.0412% 到 72.1555%，净增 0.11435 个百分点，通过的是预定“正确数严格增加”的弱门。`production_adoption_or_reward_authorized=false`。不能据此声称显著、无偏、跨任务或扣除成本后的生产收益。

在固定结果公布后的描述性复核中，仅对25修复/21退化进行 exact paired 二项算术，双侧值为 0.6587380770。其解释需要不一致配对结果可交换的零假设，本次没有证明真实数据满足该假设。它不是新的采用门，没有新数据或再拟合；这个结果不能支持常见5%门下的显著改进，也不能证明真实效应为零。

重编译固定原生源码后，256 条拟合记录与 1495 条开发记录的旧特征/旧 logits 最大差均为 0，排除了本次数据顺序或参数布局实现错位。共同平移类别目标和正温度均保持每条 ridge 预测，却改变 CE；它们不能修复排序错误。有限控制支持“平方目标与分类决策错配”的具体诊断，不识别全部因果机制。

### 有限保护的推导与复算

将旧 logits 欧氏投影到真实类别对所有竞争类的边际至少为 1 的闭凸集合，得到 T；令 R=T−XW₀，求解：

\[
\min_\Delta\ \tfrac12\|X\Delta-R\|_F^2+\tfrac\lambda2\|\Delta\|_F^2.
\]

主候选对 92 个原正确训练锚点施加 828 条线性约束，保留至少原正边际的一半。λ>0 使目标严格凸，Δ=0 可行。对有限严格正边际集合，0<ρ<1 时，半径

\[
r=(1-\rho)\min_{i,k\ne y_i}\frac{m_{i,k}}{\sqrt2\|x_i\|_2}
\]

内的 Frobenius 球全部可行。因此，即使保护特征满秩，边际保护仍允许一个非零可塑邻域；它不同于要求所有旧 logits 完全不变。本数据 rank=9，充分球半径 0.01424831605；实际编辑范数 1.593301221 虽在球外，但全部约束通过，92 个原正确分类保留。

独立代码从固定权重和特征重新构造目标、约束与逐行预测，复现目标 98.01138419894724、最大约束违反 6.24e−14、最小实际保护边际 0.05821138480，以及官方 25 修复/21 退化和开发集 10/10。没有重新拟合候选，没有新增 body 前向。重建非负 dual 只用于固定 primal 验证，不伪称恢复原 SLSQP 内部乘子。

独立 stationarity 无穷范数 6.56e−7，以自身 3.55289 归一化后为 1.85e−7；原求解器使用不同归一化，两种 scaled 数不能混同。原始微小浮点约束违反和负 signed gap 保留，不能声称区间算术意义的精确最优。

另一个 Fraction 构造有 10 条精确条件核对：有限保护允许非零严格改进，但未受保护输入仍可能退化。它是一个构造，不是 10 个任务，也不声称新优化算法。仓库已存在二类动态边际保护，本轮增量是十类目标错配的固定消融和一次确认。

### BP 对照与完整成本

CE 使用 HIPS Autograd reverse-mode 与 L-BFGS-B，47 次迭代、54 次梯度求值；最终 scaled gradient 6.69e−7 未达原门 1e−7。独立解析梯度二范数约 5.16e−6，λ=1 强凸性给出的数值目标差距上界约 1.332e−11。原资格仍失败，但不能据此说 CE 远离最优或 BP 没有充分优化。

主 QP 使用 SLSQP、解析梯度和常量约束 Jacobian，57 次迭代、142 次目标求值；没有 body BP，仍有数值优化。单次完整子进程约 0.356 秒，CE 约 0.448 秒；未做重复稳定计时，不能据此给出全面速度优势。原 ridge 是复用解，其本次加载时间不是原训练成本。

候选构造新增 body 前向/反向均为 0；官方确认另做 3498 次原生前向、279840 步，约 2.152 秒；完整确认含下载和旧输入验证约 21.156 秒。特征、编辑计划、失败、通信、存储、部署和后继使用成本不能忽略。

## 四、最新文献与上游研究增量

2026-12-30 的一手预印本 [A Systematic Study into Weight-Space Programming](https://arxiv.org/abs/2612.48142)展示权重解释和部分特征构造潜力，但所测最强视觉/语言程序仍依赖数据拟合，且未胜过 BP。它不是普遍不可能性定理，也不是全面替代证据。[When Agents Can Rewrite Model Weights](https://arxiv.org/abs/2612.44245)说明必须控制截断、重试和生成行为修复，避免把释放既有能力直接解释为新推理能力。其余已核方法和官方梯度步骤见后面的完整文献分析。

固定 6cfe 的上游增量也保持原成功与失败：数值 belief 面板 1536 条记录中基线/候选同为 1362 正确，8 个修复/8 个退化，若干预定分组门失败；新增 95 次 native 调用是算子资格与集成检查，不是 95 个用户任务。单 Cell rate-control 原件有真实闭环，但不能替代多 Cell 质量。barycentric 面板 12 个场景的所有最终 T=1.2 检查失败，原负结果保留。上述为本轮读取的上游证据，未重复执行或冒称新增成功。

适宜继续推进的是任务分工：解析参数反演、固定表示回归、局部程序修复可直接编辑；表示学习、开放域能力和长期控制保留梯度及混合路线。是否替换某个环节，以同数据、容量、质量门和全部成本为准。


## 审计期间追加的 main 增量：8f002e40

本轮开始后的 main 又前进 82 个提交。最新固定增量截止 `8f002e40209b849d55f56a33a35f3e006a63bf70`，root tree 为 `ae046234e2d10aff4a9f1a4c23c769aff8696939`。完整清单为 38,563 个文件、912,828,170 字节；相对 6cfe 新增 524 个文件，修改 15 个既有文件，没有删除。根节点加上 78 个新增完整 tree 查询，与已有完整树的不可变子树身份共同恢复全部路径。清单压缩原件另存，不以 GitHub compare 的前 300 项代替全量覆盖。

以下是本轮读取并核对固定 Git blob 的上游成果，不计为本轮重新运行的实验。

| 方向 | 已取得的结果 | 仍保留的边界 |
| --- | --- | --- |
| CTMC 状态生成元 R5 | 原定 12 案例、36 检查点全部通过；15 个顶层检查通过。细网格对原参考的误差上界最大约 0.00143437；所有 36 点的 CTMC 上界严格低于对应旧 R4 下界 | 原 R4 的 15 个失败保留。R4 还计算新参考，R5 复用参考，不能用总耗时相除宣称加速。全空间/全时间扩散误差仍单列 |
| R9 两 Cell 静态构造 | 实际 F64/F32 字段均通过原门；q 约 0.162918；固定点分量误差上界约 1.06e−12 / 1.26e−6 | 保存字段的条件构造，没有运行新的耦合网络或异步消息面板 |
| R10 活动时钟编辑 | 实际存储 c 保持，分别计算时钟 s，使物理 rate 接近 2/5；F64/F32 原误差门通过 | 不应期 h 没有随 s 缩放；不是直接把旧 rate 除以 s。无新 ODE 或网络执行 |
| R9/R10 独立复核 | 282 项整数/Fraction、字节与回执检查通过；保留第一版哈希转录失败 | 复核原保存数据，不是重新证明原 ODE 或解析 Lipschitz 条件 |
| R11 双观测识别 | 固定金融场的 12 项检查通过；m=1.8、v≈5.60262，J=m v_c−2v m_c≈24.13842>0，Jacobian determinant≈1.00893 | 一个 rate 不能区分漂移和活动时钟；增添长期 Fano 后得到局部双参数可识别性，不等于所有参数或有限窗口观测可识别 |
| R11 有限逆域 | 独立保存算术七项门通过，正漂移半径约 3.33e−6；有精确可读入的目标域 | 后续固定半径 1/5000 只完成静审，尚不计实际资格；实际准入使用精确 Fraction 端点 |
| R12 rate/Fano 联合编辑 | 固定目标、最多 18+2 次 solve、F64/F32 实际存储复算和 owned-process 包装合同已冻结 | 当前固定树无科学结果，新科学记录为 0；预算上限不是已做的次数 |
| HIA 64-hypothesis numeric bank | 完整 896 个 F32 数值进入实际 x86_64 HIA kernel，81 次 owned native 调用，独立 Fraction 整数差异 0；最大 F64 分量差约 1.58e−6，过预定门 | Python 为宿主，数值更新无 Python fallback；整流程 49.56 秒含两次 build，不能作为 kernel 速度。零 redraw 下被 Q30 舍为零的正 prior 不会恢复，不保证全时域误差 |
| typed Cell 历史 eligibility resolver | 9 个源文件（含测试）已进入 main；原历史动作、权重、generation、NDU action subject 经既有 governed resolver 重新核对 | 113 个 Neuron scoped 检查与 reduced workspace 的 7 个相关测试；另 6 个后续 bootstrap 检查未随本次源码发布。普通 Process JSON 仍走 legacy Sparse 路径，host 须显式选择 typed route |

rate/Fano 的核心关系是

\[
r=\frac1{h+s m(c)},\qquad F_\infty=s^2v(c)r^2,
\qquad \frac{F_\infty}{(1-rh)^2}=\frac{v(c)}{m(c)^2}.
\]

当右端对 c 严格单调，先解 c，再由 s=(1/r−h)/m(c) 解时钟。这是解析算子结构能够支持直接参数编辑的具体路径；它仍受模型、域、存储格式和实际求解误差约束，不能跳到一般语义权重可直接反演的结论。

R6 已给出离散吸收角点的严格反例，否定当前核对所有 x 与所有趋零时间的统一旧推断；不否定固定 36 点。R7 的全时间积分资格核目前为冻结源/静审阶段，科学执行 0。HIA 金融值场 R11 已实际构造并独立检查 Q58 表，但其 source 登记为 UNKNOWN，尚无该算子的 native 面板。新增 numeric-bank 的原生资格不能转授给这个值场或整套训练框架。

准确的一手入口（全部固定到本次 main 截面）：

- [CTMC 与原 R4 全部 36 点比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/research/hcsn_free_boundary_audit_20261230/figures/ctmc_r5/RESULTS_AND_COMPARISON_ZH.md)。
- [R9/R10 独立保存结果复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/research/cell_system_review_20261231/r9_r10_saved_review/R9_R10_SAVED_RESULT_REVIEW_ZH.md)。
- [R11 双观测实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/rate_variability_20261231_r11/RESULTS_ZH.md)及[有限逆域](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/rate_variability_20261231_r11/finite_inverse/run_v1/RESULTS_ZH.md)。
- [R12 固定资源与执行合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/joint_rate_fano_edit_20261231_r12/RESOURCE_CONTRACT_ZH.md)。
- [完整 numeric-bank 原生 HIA 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/numeric_bank_native_20261231/README.md)。
- [typed Cell 历史动作 resolver](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/research/hcsn_rsi_continuation_20261231/cell_resolver/README_ZH.md)。
- [R6 静态审阅及角点边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/ctmc_first_passage_bound_20261231_r6/ROOT_STATIC_REVIEW_ZH.md)、[R7 当前状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/ctmc_uniform_bound_20261231_r7/README.md)、[HIA 金融值场状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/hia_feedback_field_20261230_r11/README_ZH.md)。


## 第二追加的 main 增量：e06730e5

以下是对固定 [e06730e5](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e06730e5416b708598fc3e6968afcb005a75b6a5) 的独立源码和保存结果审查。上游实验计数属于原执行，不重复计入本轮新增模型运行。

### 进程级 Cell 历史来源已接入

真实调用链现在是：成对 CLI descriptor/digest → 有界 JSON 与身份检查 → neuron/cell_history 恰选一个 → 原生 journal 与独立 witness 恢复 → 原历史动作动态 resolver → AgentdConfig → compose_plasticity_runtime_v1 → 常驻 plasticity-owner → 原有提案/验证/唯一 writer 路径。新 descriptor 只支持 native Sparse，不能投影 Temporal/ProgramCell 为相同 eligibility。

本轮读取25个固定源文件；其中15个逐一匹配上游 qualification 的字节数与 SHA。上游记录为原190-member workspace、基线305348a5加15文件overlay，17 passed、267 skipped；本轮没有重跑这17项，也没有把筛选外测试计作通过。恢复 owner 可按现有 witness 协议恢复尾部，不是整体只读操作。[上游资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e06730e5416b708598fc3e6968afcb005a75b6a5/research/hcsn_cell_history_bootstrap_20261231/QUALIFICATION.json)

descriptor 每次固定一条原历史动作；恢复的 owner 由 resolver 闭包持有，没有交给实时推理宿主继续 Cell step。producer 仍接收已构造的 typed product request。因此显式 process bootstrap 的源码接线已闭合，自动轨迹→目标→更新→采用→新任务收益仍未闭合。本轮 PR #8908 的 robust consumer 属于独立分支，固定 main 尚未含该文件，不能合并计算两者资格。

### NDU 与整数 belief：具体构造成功，任务质量仍有失败

上游直接构造了896个 F32 belief 参数与11,784个 F32 NDU参数（11,776个 alpha 参数和8个效用/成本/折扣参数）。有限策略树使用精确有理 Bellman 构造，没有 SGD 或样本拟合；费用由1/64改到1时，10,241个参数字变化，原对称 prior 下的动作由继续观测转向终止。它展示目标驱动的有限参数构造，不是目标不变条件下的能力提升。[NDU 构造说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e06730e5416b708598fc3e6968afcb005a75b6a5/research/hcsn_rsi_continuation_20261231/ndu_exact/README_ZH.md)

旧 Q30 belief 有真实支持集丢失：p=3/4、h=0，24次正观测再25次负观测，精确后验为1/4，Q30却为1；负分量在第19次正观测时已经归零。后继使用有界正整数递推，无中间除法、截断或重缩放；113个前缀与 Fraction 一致。独立 native kernel 记录143次调用及22次拒绝；这些与后续整合运行的计数分开。

整合 run02 记录142次 owned native 调用：116次递推（含1次容量拒绝）、24次主要 NDU、2次冷进程；另有10个机械控制、16次进入调用前的拒绝。保存的113个旧前缀载荷与证据逐一一致。整数位数随历史增长，有限容量必须拒绝，不能宣称恒定空间下的无限历史精确记忆。[原始整合结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e06730e5416b708598fc3e6968afcb005a75b6a5/research/hcsn_rsi_continuation_20261231/ndu_exact/EXACT_CELL_RUN02_RESULT.json)

另一个 dense64/look512 质量面板在10,240条记录、5,120个镜像配对上**四项预定门失败**：

| 门 | 保存的结果 | 原要求 |
| --- | ---: | ---: |
| forced_iid 对 fast 基线准确率差 | −11.328125 个百分点 | ≥−2 个百分点 |
| regime_markov_to_static 对基线差 | −2.1484375 个百分点 | ≥−2 个百分点 |
| 总体准确率差 | −0.95703125 个百分点 | >0 |
| 新四族平均 NLL 改善 | −0.00478931763 nats/observation | >0 |

该面板使用 F64/log，不能将失败全部归因于 Q30 归零。在 forced_iid 子集中，116例是 dense错/fast对，0例反向；76例动态似然聚合仍正确但静态候选压过它，40例动态聚合本身错误。1,024条重放的最终分数差为0，支持这是保存模型/目标的实际表现。新 renewal 候选需新协议和新确认，不能覆盖这些失败。[完整 dense64 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e06730e5416b708598fc3e6968afcb005a75b6a5/research/hcsn_rsi_continuation_20261231/ndu_exact/DENSE64_LOOK512_RESULT.json)

### 联合 rate/Fano：原二分实验超时，解析提案已取得有界结果

原 R12 科学执行在180.043066612秒首次触发固定预算：完成9次 solve/query，第10次完成132步；1,546次步骤尝试、1,545次完成。实际 observation、stored-format 点、参数文件写入和 qualified copies 都为0，runtime_adopted=false。原14项资格未全部执行。记录中 science约180.576秒、worker约181.004秒，owned worker 已回收；不能把新源码合同记作原 R12 成功。[R12 原失败](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e06730e5416b708598fc3e6968afcb005a75b6a5/tools/hcsn/joint_rate_fano_edit_20261231_r12/run_v1/RESULTS_ZH.md)

后续已有两组真实保存算术资格：

- 固定半径1/5000：10项门通过；半径约扩大60.064倍、共同 rate 窗口中的归一化目标宽度约扩大63.153倍。
- 利用固定场单调性，半径1/200：10项域门及6项 Newton 门通过；半径约扩大1501.605倍、共同 rate 窗口中的归一化目标宽度约扩大2020.167倍。统一 J 下界约16.8708，归一化 Fano 导数下界约2.78316。

这不是整个二维目标域包含关系；只在已写明的共同 rate 区间比较宽度。两者都是保存原始点区间的精确有理数推导，没有新 ODE、forward、oracle 或完整网络实验，原点构造成本仍存在。[1/5000 原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e06730e5416b708598fc3e6968afcb005a75b6a5/tools/hcsn/rate_variability_20261231_r11/finite_inverse/sharper_fixed_box_20261231/run_v2/RESULTS_ZH.md)、[1/200 与 Newton 原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e06730e5416b708598fc3e6968afcb005a75b6a5/tools/hcsn/rate_variability_20261231_r11/finite_inverse/monotone_fixed_box_20261231/run_v1/RESULTS_ZH.md)

Newton 提案保持原 R12 的唯一目标和原小域，使用已保存的 C=v/m² 与 C'=J/m³ 区间，构造一次 c_new=c₀+(C*−Cbar)/C'bar。对实际编码而非理想实数，Taylor 上界为

\[
|C(c_{\mathrm{stored}})-C^*|
\le \epsilon_C+\epsilon_{C'}|h|
+|\bar C-C^*+\bar C'h|+\tfrac12 M h^2.
\]

上游实际 F64/F32 漂移编码的归一化残差上界分别约6.34625e−11和1.99032e−8。但上游这一步没有在这两个编码点重新求 m/v，没有据实际 m 构造并存储时钟，也没有联合 rate/Fano 参数文件。**本轮继续执行的两点完成验证专门补这一缺口**：输入从原4,011,107字节 R11归档直接恢复，FIELD的6,858,811字节/SHA、旧小域、原 core/editor均精确保留；新实验的执行和结果单独记录，绝不覆盖旧 R12 超时。


## 后续 main 截面、实际 Newton 完成与参与规模条件

### main 的后续变化已经按完整树补齐

本轮继续核到 `11be353d9d636efbe2f99703c68902706542cc8f` 和 `8bf1d53bdd155854133e27a27fab1b52ae7d106e`。前者有39,000个文件、925,186,102个blob字节；后者有39,400个文件、930,535,415个blob字节。11be相对e067新增142、修改9；8bf相对11be新增400、修改17，均无删除。后一次GitHub compare只返回300个文件，完整非递归树遍历补齐实际417个变化文件，没有将截断列表当成整仓清单。

8bf的完整45,793条树/文件项由101个非截断新tree查询和641个已核相同子树组成。其压缩清单为1,675,623字节，SHA256 `5d1dea602a19648bcfc79a5f56cda5518098bc23e682178ca9879c461bb3924c`；全量原JSON的Git blob为`488c6248ef30bfe3a5e3bb2f439388b52f808b14`。这是路径、对象和大小的完整覆盖，核心运行与研究语义按下述明确范围审查。Chain main再次回读仍为660e56dd，C29的后继分支发布另列。

### 同一个 live writer：Credit 与参数 producer 的桥已经进入 main

11be中的Credit确实复用生产intuition host的同一 `IntuitionPolicyLearningSink`，并在其原 `Mutex<LedgerWriter>` 下完成准入、真实时钟和原追加调用；HistoricalCredit只返回历史结果。该截面的snapshot core是原算法的提取，尚未接入live参数producer。根团队读取27份原件，10份资格源码的长度和SHA256全部匹配；两组上游过滤资格分别38/249和42/246，存在范围重叠，不能相加为80个独立测试。[Credit与snapshot发布](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11be353d9d636efbe2f99703c68902706542cc8f/research/hcsn_live_ledger_20261231/README.md)

8bf随后接通了 `AgentdState → LearningPlasticityProducer → SharedTerminalRuntimeOwner → ProposeParameter`。显式嵌入配置通过 `with_parameter_plasticity` 提供原proposal writer、独立anchor和resolver；提案在同一个writer锁内读取snapshot、witness和时钟，核对当前artifact owner，再调用原snapshot core。legacy/shared两种参数配置互斥，现有默认路径保留。该桥的11份资格源与实际源码逐字节匹配。[实际桥接及资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8bf1d53bdd155854133e27a27fab1b52ae7d106e/research/hcsn_live_ledger_20261231/SHARED_PARAMETER.md)

上游记录为44 passed、246 skipped、1 binary；它实际测试了owner启动、当前artifact拒绝、witness写失败、超大请求及既有范围。`native_successful_parameter_proposal_exercised=false`必须保留。普通worker触发、CLI shared bootstrap、成功的新参数提案、真实model/parameter身份、resolver前沿刷新、历史参数查询与changed-model后继使用仍分别需要实际验证。这个最新状态取代“完全没有参数producer”的旧笼统说法；已有facade、terminal训练/加载/预测及模型端口不能被误报为空壳。[资格原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8bf1d53bdd155854133e27a27fab1b52ae7d106e/research/hcsn_live_ledger_20261231/SHARED_PARAMETER_QUALIFICATION.json)

### HIA 数值路径与任务质量的实际分界

新Cell projection原件记录40次真实native调用：20次projection、18次alpha与2次精确recurrence，另有2次原始输入拒绝及一次冷进程两阶段查询。11项机械测试、24次调用前拒绝和原return buffer、payload、image身份均有上游独立复核。这里闭合有限投影与执行合同；完整episode仍须冻结任务效用、策略、剩余horizon、实际费用与观测后的child row。将费用从1/64改到1而改变参数和动作，是更改目标后的解，不构成原固定目标性能提升。[Cell投影原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11be353d9d636efbe2f99703c68902706542cc8f/research/hcsn_rsi_continuation_20261231/cell_projection/README_ZH.md)

与此同时，B24+R128 renewal候选在冻结首个128-pair确认中失败。实际2560条记录、1280独立配对；基线2158正确、候选2148正确，所有13项统计门未通过。固定协议因此停止，没有追加更大样本后改写首轮。后续644个状态前沿和8份终端checkpoint的逐字节回读，是这批固定数据的事后诊断，新增独立样本为0。[原确认](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11be353d9d636efbe2f99703c68902706542cc8f/research/hcsn_rsi_continuation_20261231/renewal/README_ZH.md)、[失败机制与回读](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8bf1d53bdd155854133e27a27fab1b52ae7d106e/research/hcsn_rsi_continuation_20261231/renewal_failure/README_ZH.md)

这个失败已有具体结构解释：在固定B/R模型中，当前隐藏状态query的signed mass为S=Σmᵢ，下一观测forecast为μ=Σcᵢmᵢ。只有合适的相同正系数条件才能普遍保持符号。r=1的一对正负状态拥有完全相同的转移列，可以构造严格正belief，其全部未来观测分布相同而当前query相反。该构造未证明从规范初态的历史可达性；它证明forecast摘要一般不足以保留当前目标信息。于是观测log-loss界、Q61实现误差界和实际动作收益必须分别验收。[固定数组定理和反例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8bf1d53bdd155854133e27a27fab1b52ae7d106e/research/renewal_failure_diagnosis_20261231/QUERY_FORECAST_THEOREM_ZH.md)

R128分支本身另有Q61整数更新误差推导：最小正质量1/507904、Hilbert收缩8128/8129，在原精确更新条件下全有限历史L1界小于9e−10。18个Fraction前缀与4096个固定模式更新是4114个CPU参考步骤，未构成新native或手机资格；含零项的完整B/R系统不能直接继承分支的统一正性条件。[数值原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11be353d9d636efbe2f99703c68902706542cc8f/research/hcsn_rsi_continuation_20261231/renewal/RESULT.json)

### NDU 与解析算子：有限资格继续推进

FixedLaw20 V2完成固定20次候选调用与25次独立参考调用，10个正常返回、10个预期拒绝；原GAP_REACHED、EVALUATION_LIMIT和RESERVATION_LIMIT分别保留，`every_search_gap_closed=false`。完整原件已持久交付。Categorical residual第二cohort完成固定15例，4正常、11拒绝；真实14次fit入口、5次probability入口。两个有限下降搜索耗尽和一个迭代预算终止没有被改称严格最优，第一cohort的归档遗失也未抹去。这些推进的是有限目标求解与材料完整性，尚不能代替自然encoder、critic、校准和真实在线规划费用。[FixedLaw20](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8bf1d53bdd155854133e27a27fab1b52ae7d106e/research/ndu_portfolio_continuation_20261229/fixed_law20_qualification_v2/README.md)、[分类残差](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8bf1d53bdd155854133e27a27fab1b52ae7d106e/research/ndu_portfolio_continuation_20261229/hcsn_categorical_residual15_qualification_v2/README.md)

CTMC有号逆变换补充给出保留相位的有限频格积分、Taylor余项、时间Lipschitz覆盖、高频尾和出口误差组合界。8bf的STATE仍是源码冻结，完整输入和runner尚未就绪，新科学执行为0。R13从保存矩直接编译F64/F32字段的路线也仍在静态资格，compiler/ODE/字段写入均为0。它与本轮下面的“两次新严格点求解”是不同请求及不同成本，不能混记成功。[CTMC状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8bf1d53bdd155854133e27a27fab1b52ae7d106e/tools/hcsn/ctmc_signed_time_bound_20261231_r8/STATE.json)、[R13状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8bf1d53bdd155854133e27a27fab1b52ae7d106e/tools/hcsn/joint_rate_fano_compile_20261231_r13/SOURCE_STATE.json)

### 本轮实际闭合：同一 rate/Fano 目标的 F64/F32 参数生成

针对e067保存Newton候选尚无实际点解和clock写回的缺口，本轮冻结独立请求 `hcsn-joint-rate-fano-newton-completion-20261231-ed6d-v1`。原22份源与输入逐字节固定，保持原小域、r*=21/50、原Fano目标和精度门。两种已指定drift编码分别调用原严格solver，使用各自新mean生成clock，实际写入、fsync、读回后重算联合观测区间。

**2次严格点求解、18/18运行检查通过、31/31独立只读检查通过；42份完整发布文件已经推送并逐一读回Git对象。**实际execution为`acdb1ef4-a362-43ea-aefa-0dfe4ad4aef3`，科学段22.107343319秒，完整包装23.070394865秒。

| 项目 | F64 | F32 |
| --- | ---: | ---: |
| 实际drift | −0.4317997145901804 | −0.4317997097969055 |
| 实际clock | 1.2116379889405353 | 1.2116379737854004 |
| rate严格误差上界 | 7.558725562054165e−13 | 7.476104563803157e−10 |
| Fano严格误差上界 | 1.957189927213646e−11 | 1.619262866392822e−8 |
| 各自原联合门 | 1e−9 | 1e−7 |

科学计数为314 steps、36,267 field-transform terms、40,192 coefficient rounds、911,856 recurrence products、1,554,300 residual products、2 queries、2 observations、4次写入尝试和4次完成。独立验收读取全部516个事件，逐项核对314步成本、22份冻结文件、17份实际运行/资源原件和精确Fraction误差。没有再次拟合或重跑solver。

原R12的超时失败保持不变。新方法沿用历史导数和初始化，原四状态r,z,w,t仍真实计算；当前22秒不包含历史R11与失败R12成本。运行验证了原场、原域和指定目标的结构编辑优势，生产采用仍为false。[PR #8910](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8910)、[不可变完整结果与源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8d1dd4dbd400b7e1bb4f6c20127d0a36065eca91/tools/hcsn/joint_rate_fano_newton_completion_20261231_ed6d)

### 更多用户和 Cell：可证明的是有条件的信息增益

本轮补齐固定共同表示、Gaussian线性观测和正定共同先验下的完整推导。每个Cell交换似然精度J_c和自然参数h_c，而不直接平均任意网络权重：

\[
\Lambda=\Lambda_0+\sum_cJ_c,\qquad
h=\Lambda_0\mu_0+\sum_ch_c,\qquad
\Sigma=\Lambda^{-1},\quad\mu=\Sigma h.
\]

真实去重、共同坐标与正确条件噪声模型成立时，分片合并精确等于集中结果；共同先验只计一次。新增独立观测y=zᵀθ+ε，对同一查询q的后验方差下降为

\[
\boxed{\Delta v(q;z)=\frac{(q^\top\Sigma z)^2}{\sigma^2+z^\top\Sigma z}\ge0.}
\]

严格改善当且仅当qᵀΣz≠0。同方向独立观测能够提高精度；重复转发同一个随机观测不增加信息；不同基底或共享教师误差需要对齐或联合噪声模型。固定维数下，累计似然信息最小特征值趋于无穷是后验协方差趋零的充分条件，人数增长本身不能保证它。

18项精确Fraction控制一次通过，0模型调用、0真实用户。相同数据分成1、2、4、7个Cell均得到相同后验；复制同一观测错误计数会把正确方差1/2写成1/3；相关系数1/2的双观测正确方差是3/7；基底未对齐会捏造从未测量的方向信息。另有实际MSE与argmax变差的明确反例，以及风险改善1/6、成本1/4、净值−1/12的合成成本例。后验风险下降因而不能直接充当实际任务utility或工作奖励。[完整证明与原件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/feature/hepta-decentral-learning-20261231-ed6d/research/decentralized_cell_learning_20261231_ed6d/R2/participant_scaling)

工程含义是明确而有限的：先把可共享的表示、动作语义、目标单位和来源合同固定，传递有来源的充分统计与版本化局部修改，再用真正的任务结果支付收益。Foundation model仍需表示学习、跨域组合、教师断开后的独立能力和长期保持；上述定理没有把这些阶段自动补齐。

### 4.13 联合编辑：从两点资格推进到明确的可达目标内域

对固定 FIELD、reset 和 refractory，写 \(m(c)\) 为 active-period 均值，\(v(c)\) 为方差，\(h\ge0\) 为固定 refractory，\(s>0\) 为 clock。原源码的 rate 和渐近 Fano 满足

\[
r=\frac1{h+s m(c)},\qquad F=\frac{s^2v(c)}{[h+s m(c)]^2},\qquad C(c)=\frac{v(c)}{m(c)^2}.
\]

本轮完整推导得到

\[
\det\frac{\partial(r,F)}{\partial(c,s)}
=\frac{s^2m(c)^3 C'(c)}{[h+s m(c)]^4}.
\]

因此 \(C'\ne0\) 给出局部可微逆；在连通漂移区间与共同非退化 clock 开区间的完整笛卡尔积上，\(C\) 连续且严格单调，恰是联合全域单射的条件。目标的构造是先算 \(a_*=F_*/(1-hr_*)^2\)，再取 \(c_*=C^{-1}(a_*)\) 和 \(s_*=(1/r_*-h)/m(c_*)\)。归一化目标进入分支像、clock 进入合法区间必须同时成立；严格单调有零导数点时，并不自动有良态的一阶逆。

由保存的统一小域界，精确分数运算核出下面的联合安全内域：

\[
\frac9{25}<r_*<\frac{12}{25},\qquad
\frac{17153}{10000}<\frac{F_*}{(1-r_*/5)^2}<\frac{17431}{10000}.
\]

这是原 \(\rho=1/200\) 单调域的保守内域，不是原始整个漂移盒的资格。没有落入这个充分内域的目标，只能说该界未覆盖，不能直接判为全模型不可达。更宽的归一化窗口伴随更窄的共同 rate 窗口，所以新二维域不宣称完整包含旧二维域。

编码后，必须用实际存储漂移 \(\widehat c\) 的均值/方差区间和实际 clock \(\widehat s\) 重建 rate/Fano 的完整包络，并同时比较最坏端点误差。新的推导区分理想逆误差、clock 量化与均值包络误差，以及归一化残差经 \(F=C(1-hr)^2\) 传播的误差；不能拿显示小数相同或区间与目标相交作为通过条件。

本轮在原固定结果上完成11项Fraction控制、2份保存域的代数核对和2个既有Newton点的区间复算，全部通过；没有导入执行科学模块，没有新的ODE、训练或模型调用。纯算术进程wall为0.371666625秒，原件和一次Python3.9兼容启动失败均保留。原F64/F32联合门不变，新增误差界也通过。固定目标的两次实际求解仍是PR #8910的原两次，不能加算成四次。

完整推导、机器可读准入合同、源码和完整分数结果在 [joint_target_geometry](R2/joint_target_geometry/README.md)。这一推进解决的是可判定的结构编辑条件；任意新目标的数值求解包络、编码可达性、生产采用与任务收益仍分别验证。


## 五、普通轨迹接入、异步 Circuit 与跨分支集成

### 5.1 可见轨迹已有入口，普通训练链路仍有断点

对固定 8f002 的39个源文件逐项读取后，已确认真实 MCP 完成事件、opaque App Server 观察、Memory Replay 权限、唯一 LedgerWriter、terminal-value 目标生产器、共享特征和 CellUpdatePort 都已存在。该截面的普通 worker 仍调用 run/run_intelligence；未调用 learning/durable-learning wrapper，也未安装 observation owner。[固定源码审计和逐文件索引](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/374530b68b91d97407bcd56e4b655951ff2723bf/research/observable_agent_mcp_cell_audit_20261231/README_ZH.md)

后继 e067 已补齐 CLI descriptor→原生 Sparse Cell history owner→动态 resolver→真实 plasticity-owner task 的进程入口，15个已发布源文件逐一匹配上游资格表。它仍固定一条原历史动作，producer 接收已构造的 typed request；没有自动从新的外部 MCP 事件形成训练样本、target、proposal 和独立评估。两项进展应接在既有 owner 流程中，而不是另建并行 writer 或把 opaque 事件投影当作授权。[后继上游 bootstrap](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e06730e5416b708598fc3e6968afcb005a75b6a5/research/hcsn_cell_history_bootstrap_20261231/README.md)

本轮已发布三文件、610行新增源码的窄MCP完成投影，复用原 RemoteAppServerObservedEvent 与 connection/version/home/request 绑定。它区分 pre-action 引用、可见 action 和 outcome；只接收 ItemCompleted(McpToolCall)，不投影隐藏推理，输出权限保持 DENY_ALL。参数编码最多 16 KiB，累计结果文本最多 16 KiB，最多 64 块，错误最多 4 KiB；超限拒绝。这里的容量界只约束新投影，不能冒充整个上游事件的内存界。实际Rust资格43/43通过，其中9项新增；随后fix/fmt成功且未按AGENTS重跑。完整提交为 b2e4f4340975a5fce2855752779f0abf408b49c5，唯一父为8f002，远端三文件逐字回读一致。[PR #8909](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8909)。后继同owner显式scope候选已形成：前置原TurnStart request、原事件spine上的start/completion关联、bounded pending与原durable settlement后发布；新host集成资格尚在执行，不写成已经生产接入。

owner 提供的摘要彼此一致，并不证明上下文确实在选择动作前采集，也不自动证明 admission/generation 的真实性。还需由原宿主保留前置上下文、原事件关联、当前 Replay 许可，以及撤销、去重和数据完整性。完成事件的可见参数也可能不同于工具执行前改写后的实际参数。工具返回 Completed 只表示该传输未报告失败，不能直接作为任务 reward。

### 5.2 模仿标签与动作价值不是同一个目标

有限动作分类中，观察老师选了 a，可以生成 one-hot 标签 e_a；它表示模仿目标，不证明动作正确。若只观察到选中动作的实际 reward r，未选动作的价值是缺失值，不能补零。现有 dense HeadStatisticsV1 为所有输出共用一个 Gram；偷偷补零会将任务改成抑制所有未选动作。

选择性反馈的线性价值统计应按动作分别累计：

\[
G_a=\sum_{i:a_i=a}h_ih_i^\top,\qquad
b_a=\sum_{i:a_i=a}h_ir_i,\qquad
q_a=\sum_{i:a_i=a}r_i^2.
\]

再按明确的 prior/正则合同解每个动作的目标。分片只合并观测统计，prior 只加一次；无样本动作必须明确为未知或 prior-only，不能伪装成观测值零。统计可加不保证跨策略的因果无偏性；还需要覆盖、选择机制及噪声条件。现有 owner_terminal 的 action_id+target 保留了这种缺失语义，可先用于其已有有限 terminal-value profile。[现有目标生产器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-bellman-operator/src/owner_terminal.rs)、[现有 dense 合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-neuron/src/head_learning_contract.rs)

这也解释了为什么“收到了更多轨迹”与“增加了有用训练信号”不能画等号：时间泄漏、错误 target、重复样本、不同 encoder/profile 混合都可以让本地损失看似改善而真实任务退化。

本轮新增参考实现已经实际运行5组 Fraction 控制，全部通过。100条合成记录中，A有90个reward=1，B有10个reward=2，λ=1：错误补零得到A=90/101、B=20/101，排序反转；按动作观测统计得到A=90/91、B=20/11。三分片的六种排列及不同结合顺序，与集中统计和原始逐行完整目标精确相等；每分片重复加入prior的负控产生不同解。缺失 outcome 与观测值0分开，无观测动作返回 unknown。另有4类重复、7类合同错配、3类坏输入被拒绝且输入不变。目标能量 q_a 的控制展示相同 Gram、RHS、样本数和解仍可对应不同绝对目标值。全部是合成算术控制，模型、BP、外部数据和生产 Rust 修改均为0；尚无真实策略收益结论。

### 5.3 移动固定点：在线编辑必须承担漂移成本

当前 CellCircuitRoutePolicyV1 是冻结稀疏数值路由；CircuitDefinitionV2 管理同轮 DAG、显式延迟边、owner、lease 和有界恢复。每次 completion 最多生成一个 next_activation，现有类型本身不能证明已运行分布式递归数值网络。[数值路由](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-intelligence/src/cell_circuit_route.rs)、[Circuit V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/codex-rs/hepta-automation/src/circuit_v2.rs)

本轮给出完整条件性推导：在共同完备乘积域、共同加权无穷范数、共同收缩常数 q<1、每 B 个事件覆盖全部坐标、消息年龄≤D、数值扰动≤ε 下，若相邻完整映射的全域差≤δ，且一次更新使用的完整参数版本最多陈旧 P 个事件，则渐近误差满足

\[
\limsup_k\|x(k)-p(k)\|_w
\le \frac{\varepsilon}{1-q}
+\frac{[B+qD+(1-q)P]\delta}{(1-q)^2}.
\]

正文还给出初始瞬态项、整数事件索引、初始历史和有限窗口归纳。参数版本延迟 P 与消息延迟 D 分开；一次调用混读不同层版本的情况需要额外界，不能直接代入 Pδ。δ 必须包括实际输入、路由和同时编辑带来的完整映射变化；裸权重范数或有限锚点残差不够。

Fraction 控制实际检查了 300 事件的三坐标仿射系统，其中 298 个适用时点全部满足递推和包络；B=3、D=2、q=1/2、ε=.001、v=.01 时上界为 .082。三个标量条件分别精确达到 .022、.042、.072 的界；另一个完整参数延迟条件精确达到 .072。删除目标移动项的 q=0 控制立即失败。这些是公开构造的算术核对，模型前向和真实用户任务均为零；独立审查通过的是条件和推导，不是原生异步网络资格。

该推导细化经典异步收缩与时变固定点跟踪思想，不主张新的普适收敛理论。[Bertsekas 1983 原文](https://www.mit.edu/~dimitrib/Distr_Comp_Fixed.pdf)、[Bernstein 与 Dall’Anese 2018 CDC](https://doi.org/10.1109/CDC.2018.8619430)

### 5.4 HIA 的实际作用与本轮运行边界

HIA 可承担数值 Cell 的执行合同、固定精度算术、显式版本和 ABI、编辑后验证及回滚边界。它并不自动提供正确监督、全域收缩、独立 outcome 或价值信用分配。本轮使用已发现的 v8 Core 和直接 x86-64 后端合同，写出 q≤1/2、B=3、D=2、P=3 下的预算谓词：

\[
R\ge 2\varepsilon+22\delta.
\]

两份源码为 15/9 个 Core 操作，使用 u64 checked 算术；175 个执行条件在导入前冻结，包括 8 个溢出条件。ε/δ 向上取整、R 向下取整，trap 必须作为拒绝；这仍仅是渐近界的充分条件，不消除初始瞬态。

截至本次原请求观察，首次 artifact 操作返回 UNKNOWN，重复同一请求仍返回原 job 身份；权威 process_status 未找到对应远端工作目录。host health 确认当时可达且已认证，但不能据此确定原请求是否执行。分页恢复先返回 pending cursor，随后报 durable inventory source row bound exceeded；没有提高后台读取上限或以新 key 重放。原请求与恢复原件保留。原生发射、全输入机器码关系和175例执行均尚未取得结果，采用数为0。

### 5.5 分支数量和旧资格必须与 main 状态区分

本次完成开放 PR 的区间元数据清点：Hepta 38 页，共 3,798 个唯一开放 PR，其中 3,455 个 draft，497 个以 main 为 base；Chain 2 页，共 167 个开放 PR，其中 142 个 draft，34 个以 main 为 base。Hepta 查询前后搜索计数均为 3,798。它不是一个原子时点，也不是全部 PR 代码审查或独立 blocker 计数。

Chain #1120 的 base 依次经过 #1119、#1118 才到 main；HIA #1121 经 #949 到 main。该映射来自 head/base 名称，不代替 Git 祖先、冲突和 CI 检查。因此不能把任一分支的进展直接当作 main 已交付，也不能把 main 固定树没有 .hia 文件解释为所有 HIA 分支不存在。

另读到 HIA worker-clock 旧固定报告：两个 profile 合计 829 次通过记录（410 与419），52 对时钟条件；当前报告是保存和一致性复核，非本轮重跑，whole_worker_native、production_activation、package_retirement_accepted 仍为 false。[固定 worker 报告](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ff420320b9eff08d343a00f651722eb3c4fc9b57/hia/qualification/worker-clock-consumer-20261219/report.json)

Razr 026 固定状态有 791 项 host 检查及 unsigned APK 构建，phone_model_execution、phone_business、NPU、新 HIA 设备资格和 foundation/RSI 均未通过；026 手机操作计数为0。这些 host 测试不能替代真实端侧任务。[026 STATUS](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7c4a0ac333f504d440ef6eba67894510e57a8e1/tools/hcsn/mobile_razr_20261227/candidates/026/STATUS.json)

全量路径清单、核心源码语义审计、分支元数据、原生资格和真实任务结果是五种不同覆盖，本报告分别记录。

## 前序追加：生产接线、保存字段编译、统计功效与图增长

### 固定截面与完整清单

追加覆盖7721ce6f和d532d363两个完整树。7721有39,554个blob文件、937,578,440字节；d532有39,650个blob文件、946,318,987字节。8bf→7721为21提交、160改变路径；7721→d532为23提交、98改变路径。两轮分别使用38个新非截断tree查询，并继承555/641个精确相同子树；所有新tree对象均按Git格式重新计算一致，改变路径与compare完全一致。d532清单gzip为1,729,556字节，SHA256 `4555962c5f0ddfd9ed68e10cdb933c22e503fb5df0466e3d1c19f3a28ceb0861`。

语义和结果审查另固定7721的38文件、333,182字节，以及d532的16文件、125,158字节，逐一匹配Git blob。完整清单不等于39,650文件逐行审阅。Chain main再次读回仍为660e56dd，学习续接和C29发布单列。后续移动main不能覆盖这里的固定资格。

### 生产接线的实际进展

| 上游能力 | 已读的实际变化 | 资格边界 |
| --- | --- | --- |
| 共享学习日志 | 有界固定descriptor、独立ACK frontier、同一writer和live memory组合；不隐式回退到genesis | 已有进程级代码；恢复可处理原合同允许的未ACK尾部，不能称完全只读 |
| Artifact生命周期 | 明确区分已有空根的Genesis与独立CURRENT的Resume | Resume失败不创建替代Genesis；原owner与trust规则保持 |
| Agentd CLI bootstrap | 显式成对descriptor/digest，组合真实runtime、共享memory、激活handle和每请求readiness | 最新52 passed、246 skipped；普通worker handoff和参数resources仍未由该入口自动接入 |
| 原Decision无损交接 | 原predecessor、完整候选集合、Q32 propensity、原Generator evidence字节 | 54 passed、246 skipped；与52项重叠，不能相加为106。四个源SHA逐一匹配d532 |

原Decision编码上限262,144字节、128候选，严格版本、未知字段拒绝和历史owner核对均保留。它解决普通调用方不能从简化snapshot重建原intent的问题；编码/解码不制造当前授权、真实outcome或模型采用。[bootstrap来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7721ce6f8a0ddc3fc8286633bf3eadd7547b5b18/research/hcsn_live_ledger_20261231/SHARED_PROCESS_BOOTSTRAP.md)；[Decision资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d532d363df85d02505830fe5dc215fbbf6f97ca9/research/hcsn_live_ledger_20261231/ORIGINAL_DECISION_HANDOFF_QUALIFICATION.json)。

本轮same-owner HTTP MCP候选首次真实lib运行188项：187通过、1个新HTTP集成失败，0 skipped。实际工具路由拒绝 `mcp__observed_fixtureecho`，sidecar调用数为0。进一步源码定位发现：原hepta-infer-worker为model-only、deny-only身份，其既有工具路由故意为空；不能通过改client_name、reload或放宽审批把它变成工具Agent。该原driver路径应保持拒绝负控；正向观察者接线须使用本来支持工具调用的普通Agent/AppServer入口，且不能冒称原driver执行了MCP。当前正向集成仍未闭合。历史参数查询003的registry资格11/11通过、77项未选；owner组被实际内存门拒绝，0 owner测试。资源门与语义失败分别保留。

### 保存字段编译与直接求解相容

上游R13固定原目标、物理field和reset，用已有矩与二阶曲率界包围实际编码漂移点。F64/F32各一个字段、15/15原门通过；新ODE、FIELD求值、root/Newton、BP/GD均为0，实际4次字段写入包含两个qualified副本，runtime_adopted仍为false。科学算术0.0980609秒、wrapper0.235565秒；此前离线求解及失败成本保留，没有同硬件重复速度基准。[R13原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7721ce6f8a0ddc3fc8286633bf3eadd7547b5b18/tools/hcsn/joint_rate_fano_compile_20261231_r13/run_v1/RESULTS_ZH.md)。

根侧从本轮PR8910直接求解的原始区间独立核对R13实际编码点，30/30 Fraction检查通过，wall0.235151秒，没有新增ODE、拟合、观测或参数写入。

| 格式 | 漂移比较 | 时钟比较 | 用直接矩区间复核R13字段的误差上界 |
| --- | --- | --- | --- |
| F64 | 完全相同 | R13比直接字段大 `7207/4503599627370496`，约1.6003×10^-12 | rate≤1.2640×10^-12，Fano≤1.9894×10^-11，均小于10^-9 |
| F32 | 完全相同 | 时钟和完整字段字节相同 | rate≤7.4762×10^-10，Fano≤1.6193×10^-8，均小于10^-7 |

文本连接器曾把非法UTF-8转换后返回，16/8字节变成32/14字节，根侧拒绝使用。此次字节检查从原RESULTS的hex重建，再验证Git blob恰等于提交对象；这与直接下载原二进制不同。d532上游另有7原件、18检查的独立保存算术复核，实际读取字段、0新ODE；它不被计为本轮新求解。[上游独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d532d363df85d02505830fe5dc215fbbf6f97ca9/tools/hcsn/joint_rate_fano_compile_20261231_r13/saved_review/run_v1/REVIEW_RESULTS.json)。

这支持“解析算子可避免某些重复求解”的具体路线。有效范围仍是同一个已验证局部场和固定双参数目标，不能扩展成从任意Agent轨迹直接得到整网权重。

### 新研究的成功、失败与未执行项

精确NDU行约简在20表280行中保留106行、去掉174行，配置95,296→38,464字节。18个冻结查询的policy、动作、包络、regret及稳定性检查相同；真实HIA调用为18次查询加6次构建资格，共24次。相同动作支配、原tie顺序与保留索引共同约束删除。尚未被严格worker采用，没有新模型或自然任务收益。[结果与条件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7721ce6f8a0ddc3fc8286633bf3eadd7547b5b18/research/ndu_exact_row_reduction_20261231/RESULTS_ZH.md)。

IntegerMass Bellman的240个固定条件中，直接递归/剪枝节点1276→656、核心备份1036→416，112次上界停止；完整比较17,904个alpha向量、89,520次点积。它保持精确未量化策略，不能沿用旧F32赢家；rank位数仍可能随horizon指数增长。证据为V8参考，非新增HIA资格。[理论范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7721ce6f8a0ddc3fc8286633bf3eadd7547b5b18/research/ndu_mass_bellman_20261231/THEORY_ZH.md)。

CTMC v3完整6行、1252节点、2504个transform jet、581次切分均完成。细网格6个通道界通过1/100；粗网格6个固定majorant下界超过1/50，原整体状态保持 `bound_method_rejected`。这是所用绝对值包络方法不足，不能推出真实误差必超门。后续只读复核确认完整树覆盖及原区间。wrapper的shape=false包含了全门通过条件，不能误读成6行缺失；provider身份与release仍以外部正式回执为准。[保存复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d532d363df85d02505830fe5dc215fbbf6f97ca9/tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/replication_v3/results/SAVED_ARITHMETIC_REVIEW.json)。

R14已补充六阶参数Taylor场、三角残差传播、部分面板积分与联合L1读出半径。联合系数误差在查询时只计一次，不是每个系数重复加同一总误差。固定截面仍为设计/推导；四次系数求解、42个常漂移系数检查和15目标的30个实际编码字段未完成。[R14读出推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d532d363df85d02505830fe5dc215fbbf6f97ca9/tools/hcsn/parameter_taylor_field_20261231_r14/TRIANGULAR_READOUT_ZH.md)。

直接NDU头训练V2证明固定条件law、固定特征、有界log-softmax头的递归凹性，给出同点梯度全局gap。头与混合权重联合优化不凹，另用相切下界实现有条件单调改进及驻定。该方法显式使用头/NDU梯度，新头类也不完全满足旧M9概率floor，不能继承旧资格。多模态V2的20案仍为源码和计划，没有该20案实际运行。[直接NDU稿](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d532d363df85d02505830fe5dc215fbbf6f97ca9/research/ndu_portfolio_continuation_20261229/direct_ndu_residual_joint_theory_v2/DIRECT_NDU_TRAINING_V2_ZH.md)；[多模态计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d532d363df85d02505830fe5dc215fbbf6f97ca9/research/ndu_portfolio_continuation_20261229/fixed_law_multimodal_optimizer_v2/QUALIFICATION_PLAN_V2_ZH.md)。

### useful-work 检验的有效性和检出能力

新增证明直接对照Chain已有clustered-usefulness实现。它按预承诺cluster聚合、完整cluster更新一次，使用可预测投注和8账户等权混合，候选预算α_j=α_total/[j(j+1)]。源码位于学习分支，尚非Chain main。完整推导、六组控制与独立审阅见 [SEQUENTIAL_USEFULNESS_POWER_ZH.md](R2/sequential_usefulness/SEQUENTIAL_USEFULNESS_POWER_ZH.md)。

诚实下界L≤真实配对净收益D，条件零假设E[D_t|过去]≤γ，且X=(L−γ)/(M+γ)∈[-1,1]时，资本是非负超鞅，Ville界允许实际观察过程中停止。固定来源/类别全部通过的交集门可控制整体错误批准，不能将其改成对各分层分别作同时显著性声明。全候选风险求和受总预算约束；单个本地数据库尚不能提供全网owner和去重语义。

无限预算、IID有界正均值δ时，原可预测自适应投注趋于δ/2，渐近log增长至少δ²/4；足够小的正δ却能使七个固定投注账户的平均log增长全部为负。这个无限预算结论不覆盖当前4096个cluster上限。

对水平α的任意有限停止检验，若观测为IID ±1、均值从0变为δ，其他元数据不额外区分两种law，精确似然比二阶矩给出

\[
P_\delta(\text{批准})\le\alpha+\frac12\sqrt{\frac{N\delta^2}{1-N\delta^2}},\qquad N\delta^2<1.
\]

N=4096、δ=1/10000、α=1/40时，上界≤0.028201。它是明确观测模型下的功效上界，不是实际任务收益估计；增加Cell名字、复制轨迹或反复查看同一数据不能补足这种信息。另一δ=1/16例子在16384样本时满足95%功效的一个充分条件，4096时该充分条件未满足；后者本身不等于实际功效低。

6/6精确控制一次通过，wall0.138419秒，0 ledger执行、0数据库修改、0模型/训练。独立审阅后补充观测law条件及“前20正收益、后100负收益”的历史门解释。过去首次通过不保证未来分布漂移后的收益；撤销和再验证须绑定新数据epoch。

### Neural Circuit 边与组织的反馈预算

新增 [CIRCUIT_GROWTH_V2_ZH.md](R2/circuit_growth/CIRCUIT_GROWTH_V2_ZH.md) 在同一完备不变域上，以A≥0约束全域Cell增量。ρ(A)<1等价于存在w>0、q<1满足Aw≤qw；完整映射偏移d引起的逐坐标固定点误差不超过R d，其中R=(I−A)^−1。

增加j→i边、比较增益γ时，严格稳定的精确比较矩阵条件是γR_ji<1。加入新Cell，旧到新耦合c、新到旧耦合b、自反馈a的条件为a+c^TRb<1。组织内部块D稳定时，跨组织C还须满足ρ((I−D)^−1C)<1。这些使用经典正系统与块逆原理，不宣称新数学优先权；对具体非线性系统是有前提的充分条件，不通过不等于实际系统一定不稳定。

快速路径保持共同w/q并检查受影响行；只有精确旧行和已缓存且绑定同版本，单边核验才为常数算术，否则为O(degree)。新Cell权重区间须与(0,∞)相交，独立审阅补上了“区间只有{0}”的边界。冻结V1、修订V2及审阅保留，8组Fraction控制一次通过，0模型/训练/native。通用稠密逆不因此变成免费的在线操作。

这些条件明确允许哪些连接、如何留反馈余量和分组织检查。实际异步运行还需原B、消息/参数年龄及完整映射漂移界；图是否提高任务质量，仍需同预算结构消融。

### 最新权重编程论文与HIA分工

2026-12-29的一手稿 [Weight-Space Programming as Compilation](https://arxiv.org/abs/2612.46094) 将已知程序编译为权重/网络结构。正文同时包含通过冻结planner反向传播训练视觉部分，以及在前向网络中实现优化器的情形。“调用时只有forward”不等于内部算法不用梯度，也不意味着未知任务知识无数据产生。死槽/剪除槽的无干扰拼接条件不能仅凭槽位范数小而移用。

[MapWSP](https://arxiv.org/abs/2612.45923) 区分流畅度与知识转移；[Closed-Form Last Layer Optimization](https://arxiv.org/abs/2510.04606) 区分闭式最后一层和仍使用梯度的backbone。结合R13与九臂消融，优先把有解析可达域的编辑做成低成本子系统，保持表示学习和任务质量独立验收。HIA承接类型、布局、增益/数值界和确定执行；语言本身不提供新任务能力证明。

### CI 第三次修复已推送

[PR #8906](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8906) 的新提交 [`be599e56`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/be599e560f470963cfc46d4157b75a823cd1e082) 正常CAS快进，合并原PR head与d532，保留其余主线。新增不可变PR事件merge对象、有序base/source父、重算merge-tree，以及最终required job的实时base新鲜度检查；原矩阵门及只读权限保持。

最终43/43控制、锁定Ruff0.15.13、diff-check通过。Mac首次42/43的临时目录别名失败保留，仅用canonical任务目录对同源重验；执行器重启丢失的早期Linux原日志明确标记，保留当时计数和SHA而未重造。新Architecture53012069978、blocking53012069992、v8-canary53012070040已触发，发布回读时queued；推送成功不等于远端必需CI通过。

## 六、完整架构、理论与 HIA 分析

以下保留已经核对的理论与架构；前序测试本次未重复运行。新增实验及 profile 来源边界以本版第三节为准。新 HIA 和 typed resolver 资格见前两节。

### 三、轨迹接入与系统分层

可实现的近期路径是：经授权捕获可观察输入、输出、工具调用与结果，形成版本化轨迹；将它们映射到固定表示和明确监督目标；在预算内产生 Cell 候选；独立验证未来任务和旧能力；由当前 owner 采用；记录真实后继使用。可见行为能监督工具选择、参数构造、局部预测和技能组合，不能假设有权读取其他 Agent 的隐藏推理，也不能凭有限轨迹唯一复制其内部权重。

推理、学习和发行应采用不同节奏。快路径执行 Agent 与私有状态更新；中路径做局部 Cell/organ 适配和候选评价；慢路径做 base release、版本资格与发布。每次 token 或工具动作等待链确认，会把通信与确认成本放在最敏感的交互路径上。Chain 的既有 operating boundaries 已区分这些节奏。依据：[执行与学习边界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/specs/pon/HEPTA_OPERATING_BOUNDARIES_V1.md)。

来自不同 teacher 的轨迹需要共同可观察目标、来源版本、任务上下文和真实 outcome。相同维度、相同模型名称或相同 action 标签，不能证明隐藏表示坐标兼容。初期应优先共享固定 encoder 与 feature contract，在小型可塑参数块上累积信息；异构表示适配、长期状态、策略目标变化和普通入口接线应分别验收。

相关一手先例包括[Agent Lightning](https://arxiv.org/abs/2608.17528)的harness/训练分离与[Fed-SE](https://arxiv.org/abs/2512.08870)的异构Agent轨迹学习。这些机制为接入架构提供参考；其中使用梯度训练的收益仍应按其实际方法记账。

### 四、固定表示下为什么可以无 BP 学习

令固定特征含 bias 为 x_i∈R^d，目标为 y_i∈R^p，读出矩阵 W∈R^{p×d}，先验 W₀ 固定。一个具体目标为

\[
J(W)=\sum_i\|Wx_i-y_i\|_2^2+\lambda\|W-W_0\|_F^2,\qquad\lambda>0.
\]

定义 S=Σ_i x_ix_iᵀ，T=Σ_i y_ix_iᵀ，则

\[
W^\star=(T+\lambda W_0)(S+\lambda I)^{-1}.
\]

同一个表示、目标、单位、先验和版本合同下，不相交分片的 S/T 直接相加等于集中统计，正则先验只加入一次。现有 HeadLearningContractV1 已绑定 encoder、feature schema、normalization、target units、objective、prior、generation 和 action IDs；精确去重与明确 action permutation 也已有接口。不同合同不能静默合并。依据：[native 合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-neuron/src/head_learning_contract.rs)、[既有 QR 摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/tools/parameter_field/MERGEABLE_READOUT.md)。

实际应解线性系统或使用 QR/SVD。标准 RLS 在固定目标下与批量解等价，不需反向穿过 encoder。直接平均本地权重一般错误：两个仅含bias的合法样本 (x,y)=(1,1)、(1,0)，λ=1、先验0，本地解1/2和0，平均1/4，正确全局解1/3；重复加入先验则错误地得到1/4。

完整数据损失还需要逐动作常数项 c_a=Σ_i y_{i,a}²：

\[
L(W)=\operatorname{tr}(WSW^\top)-2\operatorname{tr}(WT^\top)+\sum_a c_a.
\]

原始特征为零、增广偏置坐标恒为1的两个样本，目标(+1,−1)与(0,0)的 Gram/RHS 相同，最小残差却为2与0。前序研究轮次 native 补丁补齐这项；Q24 单位权重、最多2¹⁶行、每目标绝对值≤8×2²⁴时，每动作能量≤2⁷⁰，i128足够累积。它不是所有后续权重乘法的自动溢出证明。

保护旧 key K₀ 时，令 N 为 K₀ᵀ 零空间正交基，将编辑限制为 Δ=ZNᵀ，即 ΔK₀=0。当旧 key 满行秩，可塑空间耗尽，完全保留要求下只能零修改。表示缺失也无法靠 readout 补足。encoder 变化后，旧 key 保护范围和统计量含义都要重建；只有明确线性传输等特殊结构能直接搬运旧摘要。

Q、reset 或 NDU 的目标依赖策略时，上式只求一个固定快照的回归子问题，不等于整个策略迭代已经收敛。完整公式、RLS 推导和反例见 [权重编辑研究附件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ba82576e0edd5ba975faaeca48975f9369d46c5/research/decentralized_cell_learning_20261231_ed6d/appendices/weight_editing_review.md)。

#### 固定策略的无 BP critic：进一步明确了可用合同

经典 LSTD 提供另一条具体路径。对固定策略转移 P、0≤γ<1、stationary 分布 d、D=diag(d) 和 C=ΦᵀDΦ≻0，定义 A=ΦᵀD(I−γP)Φ。Jensen 与 stationarity 给出 ||Px||D≤||x||D，进而

\[
\frac{A+A^T}{2}\succeq(1-\gamma)C\succ0.
\]

因此固定策略的投影 Bellman 方程可直接求解。分片统计为 Σφ(φ−γφ′)ᵀ 和 Σφr；它们可以相加，但前者一般不对称，不能静默复用现有监督 Gram，亦不同于普通 Bellman-residual least squares。总体矩阵可逆不保证有限样本经验矩阵可逆或数值稳定；经验矩阵仍可能奇异或不满足相同正定界，需要另设采样、条件数与求解残差要求。

前序研究轮次精确核对一个 off-policy 反例：P=[[0,1],[0,1]]，D=diag(0.99,0.01)，Φ=(1,2)ᵀ，γ=0.9，投影迭代增益909/515>1。该 D 非 stationary，所以不满足定理；其直接线性方程仍有唯一解。这个反例只否定“γ<1就自动收缩”，不否定所有 off-policy 解。

固定 f7/cd0 的 codex-rs 源码中，Bellman train 目前是 target builder/兼容别名，另有 tabular target 均值和完整状态 moment-NDU backup；未发现明确的 LSTD 接口。以上合同也不自动适用于非线性 NDU、actor、混合用户策略或变化 encoder。完整源码核查与推导见 [固定策略审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ba82576e0edd5ba975faaeca48975f9369d46c5/research/decentralized_cell_learning_20261231_ed6d/research/lstd_review/fixed_policy_review.md)；经典来源为 [Bradtke 与 Barto，Machine Learning 1996](https://all.cs.umass.edu/pubs/1995_96/bradtke_b_ML96.pdf)。

#### 在线运行：时间对齐与固定先验

具有相同表示、目标、逻辑时刻单位与遗忘因子beta的来源，若在t_c形成统计，合并到T时应将Gram、RHS和目标能量都乘beta^(T−t_c)。逐样本指数相加得到集中权重beta^(T−tau_i)，因而在互不重叠样本条件下严格等价。该逻辑时刻需要明确定义，不能直接混用各机器墙钟。

若H_t=G_t+lambda I、C_t=B_t+lambda W0，固定先验的递推必须包含：

\[
H_t=\beta H_{t-1}+x_tx_t^\top+(1-\beta)\lambda I,\qquad
C_t=\beta C_{t-1}+y_tx_t^\top+(1-\beta)\lambda W_0.
\]

直接衰减H/C会连同先验一起衰减，求的是另一目标。一维例子lambda=1、W0=1，初次样本x=1,y=0；下一时刻无新观测、旧数据衰减beta=1/2时，固定先验解为2/3，遗漏刷新会得到1/2。前序研究轮次7项Fraction精确控制一次通过，包含时刻对齐、重复事件拒绝与该反例。它是合同层等式与构造控制，没有改变原生V1单位权重接口。见[推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ba82576e0edd5ba975faaeca48975f9369d46c5/research/decentralized_cell_learning_20261231_ed6d/research/online_decay_merge/THEORY_ZH.md)与[原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ba82576e0edd5ba975faaeca48975f9369d46c5/research/decentralized_cell_learning_20261231_ed6d/research/online_decay_merge/RESULT.json)。

### 五、最新权重编辑成果如何解释

官方实现确认 ROME 的 compute_v、MEMIT 和 AlphaEdit 的 compute_z 在目标向量构造中使用 Adam/backward。最终权重写入的闭式解不代表整条编辑流程没有 BP。MALMEN、GRACE、WISE 也有各自训练或梯度步骤，完整成本应计入。已核一手实现与引用见 [文献审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ba82576e0edd5ba975faaeca48975f9369d46c5/research/decentralized_cell_learning_20261231_ed6d/appendices/weight_editing_review.md)。

| 一手来源 | 核对结果 | 对 Hepta 的意义 |
| --- | --- | --- |
| [Sparks of WSP](https://rikiyat.github.io/blog/weight-space-programming/) | 某 Qwen 小模型通过少量权重修改大幅改善循环；Gemma 小模型对照改善很小 | 优势依赖模型与故障，必须加生成修复对照 |
| [WeightCode](https://arxiv.org/abs/2611.25476) | 从规则/少量演示生成可复用权重程序，安装新计算 | 不能断言 WSP 只能修旧能力；结构化计算安装值得推进 |
| [SELFWRITE](https://arxiv.org/abs/2611.29513) | 五代自写低秩编辑有有限测试改进 | 支持有限递归编辑探索，不证明无限 RSI |
| [ALTER](https://arxiv.org/abs/2612.16706) | 先梯度 LoRA 学新任务，再无梯度编辑缓解遗忘 | 表示学习与编辑可以互补 |
| [When Agents Can Rewrite Model Weights，v2](https://arxiv.org/abs/2612.44245) | 48个匹配会话；重试截断响应可解释部分既有提升 | 同预算比较解码、重试和 harness 修复 |
| [MapWSP](https://arxiv.org/abs/2612.45923) | 困惑度改善未可靠迁移，四个编辑中三个准确率下降 | 代理分数改善不能替代跨任务效果 |

近期条目按作者报告处理，前序研究轮次没有独立复现这些完整大模型实验。Hepta 应分别测量解析估计、程序安装/修复、一般表示学习和长期控制，不用一种任务的结果为其他类别关单。

普通 RLS 每样本一般需要 O(d²+pd) 工作和存储；线性层 SGD 每样本可为 O(pd)。解析解可能减少迭代与反向存储，但单步并不自动更便宜。encoder 前向、编辑规划、保护空间维护和全部失败尝试同样要计成本。

### 六、前序研究轮次64组数学控制

两种分布各32种子，6客户端、24维特征、3输出、672条训练记录、2,048条合成评估输入。第二分布特意让各客户端仅观察不同特征子块，是异质性反例，不是对所有联邦学习方法的排名。

| 指标 | 实际结果 |
| --- | ---: |
| 合并统计与集中批量解最大差 | 1.5543e−15 |
| 在线 RLS 与批量解最大差 | 1.4433e−15 |
| 给定保护 key 最大变化 | 4.164e−16 |
| 16维全部保护后 | 编辑为0，相对新编辑残差1 |
| 仿射特征拟合 XOR-sign | MSE 1.0 |
| 加乘积特征后的同一问题 | MSE 6.25e−18 |

| 分布 | 合并统计求解平均测试 MSE | 本地权重平均 | 按样本数平均权重 |
| --- | ---: | ---: | ---: |
| IID | 4.0239e−6 | 4.0918e−5 | 9.4012e−6 |
| 分离特征支撑 | 4.0288e−5 | 0.69380 | 0.71085 |

这是标准 NumPy float64 数学 oracle，不是新算法。native Q24 由独立 Rust 测试验证。本节没有运行 BP、网络或真实用户训练。全部种子与验收条件保存在 JSON 中，移除不符合仓库风格的 future import 后根线程重新运行，7项验收仍全部通过。


### 七、高效 Neural Circuit 与组织形成

每条边需要明确表示版本、端口维度/单位、事件时序、reset 规则、可用状态、拒答语义、成本与副作用权限。向量长度相等不能代表语义一致。

已有原生 router 与 typed graph 可以作为执行层。高频耦合边优先本地，远程边使用稀疏事件或批量统计；路由器应能拒答、回退和记录因果引用。专家划分与新边应由实际任务误差和成本决定，不能以增加 Cell 数或连接数本身当作进步。依据：[CellCircuitRoutePolicyV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-intelligence/src/cell_circuit_route.rs)、[typed circuit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-automation/src/circuit_v2.rs)。

循环连接需要额外稳定性条件。若非负影响界 G(t) 对所有允许图都满足同一个正权重向量 v 与常数 q<1：

\[
G(t)v\le qv,\qquad v>0,
\]

则相应加权无穷范数给出共同收缩界。对相同输入、模式与更新/读取调度的两条轨迹，它控制的是增量误差，不要求所有模式具有共同固定点。若要进一步证明到同一个静态点收敛，还需要共同固定点。不同输入、读取时刻、reset分支或参数编辑引起的差异须单独纳入有界扰动。各图单独谱半径<1不足以保证任意切换稳定；已有2×2反例保留在原证明中。

具体令0≤q<1，事件t将状态t更新为t+1，读取延迟为0至D，每个滑动B事件窗至少更新每个坐标一次，初始历史包含−D至0，归一化扰动不超过R。设S=R/(1−q)，M0为初始完整历史中归一化误差超过S的最大正部。仓库已有完整历史证明给出

\[
H(t)=\max_{t-D\le s\le t,i}\frac{e_i(s)}{v_i}
\le S+q^{\lfloor t/(B+D)\rfloor}M_0.
\]

q=0时约定0^0=1。一个B窗覆盖全部当前坐标，再经过D事件才能让旧历史退出，所以不能只检查当前状态便宣布整个历史已经收缩。这个速率用逻辑事件数计量，尚不提供墙钟时延或吞吐保证。显式B+D与扰动形式归于仓库既有推导；经典背景为[Bertsekas 1983](https://www.mit.edu/~dimitrib/Distr_Comp_Fixed.pdf)。

前序研究轮次新增六个精确控制：B=1,D=2,q=0时当前状态在t=1归零而完整历史到t=3才归零；共同q=1/2但不同固定点可产生4/3↔2/3；reset两分支导数均1/2而跨边界增益无界；同一初始历史的不同合法读取时刻产生1/2新差；向上Q16系数量化会把严格小于1的乘积推到1；持续偏置1/8在q=1/2下达到1/4误差半径。六项一次执行通过，用于检查适用边界，没有替真实运行系统测出全域增益或网络调度资格。

若编辑相对冻结参考映射在整个合法域的归一化差异不超过ε，可在上述条件下取R=ε，得到ε/(1−q)半径。动作保持还需相同action语义及读出误差界η，并要求原最佳动作间隔大于2η。有限样本残差不能建立全域界，隐藏状态稳定也不保证任务收益。精确Memory恒等坐标的增益为1，应作为具有独立不变量的记忆子系统处理，不能为套用严格收缩式擅自添加遗忘。

执行记录分开保留：早期固定f7的gain_bounds单测11/11；上游Colab morphology原面板15项；前序研究轮次新增精确控制6项。前序研究轮次没有复跑上游15项面板。依据：[固定f7 gain_bounds](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/tools/hcsn/cell_graph_20261229/gain_bounds.py)、[28份原件及完整独审](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ba82576e0edd5ba975faaeca48975f9369d46c5/research/decentralized_cell_learning_20261231_ed6d/research/circuit_delta_review/CIRCUIT_DELTA_REVIEW_ZH.md)。

组织形成应具体化为可撤销的建边、分裂、重复子图提取、低贡献边移除与保性能压缩。持续的误差集中且已有专家无法低成本覆盖，可以触发一个 Cell 拆分候选；独立任务确认新增效用和旧能力保留之后，再由 owner 更新路由。固定图、随机图、学习图需要在相同任务和总预算下比较，记录真实时延、通信和失败成本。

共享表示下的可加统计可以支持并发学习；不同策略、异构 encoder、不同单位和不同目标的统计不能直接混在一起。来源增加只有带来新的可靠信息且系统能表示和利用它时，才可能形成质量增长。

#### 复用七族，按任务决定可塑结构

| 族 | 主要任务 | 优先更新对象 | 验证重点 |
| --- | --- | --- | --- |
| Perception | 多模态与工具状态表示 | adapter、schema projection、必要时stem | 区分度、漂移与下游迁移 |
| Memory | 检索/写入/遗忘 | key/value、索引和写门 | 冲突、过期、回放、权限 |
| Prediction | 状态/失败/首达预测 | 解析状态参数与局部读出 | 校准、时间和reset语义 |
| Control | continuation value、NDU与预算 | 固定目标epoch下的Q/value模块 | 长期结果、目标变化、费用 |
| Action | 工具选择/参数/技能 | 策略head和程序块 | 真实协议与环境成功 |
| Verification | outcome和保留评价 | 校准器与评价规则 | 与编辑器隔离、泄漏与去重 |
| Learning | 编辑、分化与压缩 | 结构化编辑程序和资源分配 | 独立验收和失败回滚 |

不必预先固定一个永久最优的细胞种数。共同stem按版本稳定，局部plastic blocks可并发学习，再经较慢的压缩或表示迁移吸收知识。旧统计在新表示中的含义必须重新建立。HCSN的状态/首达/reset归纳偏置适合哪些具体任务，由实际比较决定。

### 八、Proof-of-Useful-Work 与规模收益

服务完成、能力改进和工作资格是不同判断。按合同完成评估的 NoUpdate 也可能获得基础服务费；额外改进奖励必须依赖冻结的未来对照、旧能力保护和成本。执行算子正确、生成新权重、退出码为零或重复投票，都不足以直接证明新增有用能力。Chain 原始学习 join 对完整 PoN-funded evolution cycle 仍记录 HOLD_NO_GO；采用与结算必须由各自当前 owner 确认。依据：[学习 join](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/specs/pon/CELL_LEARNING_ITERATION_JOIN_V2.md)。

可以把配对净收益写成

\[
D_j=U_j(candidate)-U_j(baseline)-\beta\Delta C_j.
\]

当 D 在 [a,b] 中且独立性等前提成立，针对固定采样分布平均期望净收益，一次确认的一侧 Hoeffding 下界为

\[
\bar D-(b-a)\sqrt{\log(1/\alpha)/(2n)}.
\]

反复自适应尝试、重复看同一保留集、复制轨迹时，不能照用同一 n 和 alpha。持续风险账本应保存暴露、来源分量、依赖、失败和预算。不同 ID 不证明独立用户；记录摘要不能证明老师标签真实。

完整成本包含 teacher/工具结果、encoder 前向、编辑规划、失败候选、统计/子空间维护、验证、CPU/GPU、存储、网络、部署和后继服务。只测冷进程 CPU 不足以证明净收益。现有 Chain 已区分这些对象，但本地账本和有限 source 配置尚无真正多 operator 全生命周期证据。依据：[工作边界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/specs/pon/HEPTA_OPERATING_BOUNDARIES_V1.md)、[来源与效用](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8ec1f0edb1258f0a66386e58aba0ddc1a3df585c/scripts/dev_clustered_usefulness.py)。

更多用户可能增加独立经验，也会增加重复、相关性、冲突与验证成本。HeadLearningContractV1/HeadStatisticsV1 最大64维输入、16动作的 Gram/RHS 为84,240字节，目标能量最多加256字节；65,536个 Digest32 裸 ID 另需2MiB，集合和来源元数据还有开销。既有宽词表 QR 摘要约51.6MB。应实测网络和有效覆盖，不能声称摘要所有部分均与样本数无关。

轨迹学习应获取可观察功能和技能，而非假设唯一还原老师权重。可逆 A 给出 Wφ(x)=(WA⁻¹)(Aφ(x))，内部坐标不唯一；有限轨迹以外更有未识别行为。缺失知识、隐藏状态和反事实动作效果需要额外覆盖。

新的 foundation model 需要在断开原老师的推理中处理跨来源、跨工具族、跨时间和未见组合任务，保留旧能力，学习新表示，并具有扣除通信/验证/路由成本后的规模收益。专家并列和教师蒸馏可以是中间形态，最终称谓由能力证据决定。

### 九、HIA 的作用与实现优先级

HIA 适合统一端口 ABI、确定性数值、资源预算、机器身份、版本切换和回滚。优先对象是矩统计、稳定 QR/Cholesky、低秩投影、范围/范数检查、候选编码、状态迁移及路由核。解析结构使这些对象更容易检查与编译，但不会自行产生监督信号或解决表示缺失。

当前不能把所有 HIA 能力一概记为未执行。新 fixed-gain CMOV 已有 scalar refinement 与冻结 workload 的真实 native 调用：798次返回和226次 abort probes。它也明确 adopted=false、outcome=unchanged、net_optimization_benefit_proved=false。Q24 field/phase、borrowed-buffer 与该 scalar 候选的资格范围不同。

488f的新26-op radius-switch已有21,087个唯一输入的独立u64解释器与独立Fraction oracle对照：4,576次返回、16,511次trap、0不一致；512个冻结输入已包含其中，1,024项组合检查另计。native_admitted、native_executed、agentd_qualified、universal_equivalence_proved均为false。此前19-op affine的17,112例解释对照复用了builder的期望规格，不能称两份独立规格；其原生尝试亦未取得成功资格。CMOV的native证据不授予这些新算子相同资格。量化后的增益乘积、输出再次输入的范围，以及真实消息队列和owner均需独立检查。见[HIA增量核查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ba82576e0edd5ba975faaeca48975f9369d46c5/research/decentralized_cell_learning_20261231_ed6d/research/circuit_delta_review/CIRCUIT_DELTA_REVIEW_ZH.md)。

前序研究轮次目标能量补丁属于现有 Rust 模块，不冒称 HIA 重写完成。迁移应保留同语义参考和失败门，测完整消费者路径，再决定采用；单算术核速度不足以推断训练框架整体优势。依据：[HIA CMOV 原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/research/cell_system_review_20261229/continuation_7ecbb/graph_gain/hia_fixed_gain_cmov/README.md)。


## 本次实际修复与发布记录

### 九臂研究：已发布并独立读回

独立研究分支 `feature/hepta-readout-objective-20261231-ed6d` 的九臂科学结果发布为 [`f659b930b90670ae7411a67f9e21f108ba2a056f`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f659b930b90670ae7411a67f9e21f108ba2a056f)。固定父基线为6cfe，四个可审提交分别保存协议、方法、确认/复核和完整结果。后续精确 NPZ/profile 来源及39文件MCP接入审计发布到 [`374530b68b91d97407bcd56e4b655951ff2723bf`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/374530b68b91d97407bcd56e4b655951ff2723bf)，没有改变冻结科学实验。原102文件归档独立保存；root核对科学提交compare、后继两提交九文件，以及主参数原SHA。

### CI 修复：PR #8906

[PR #8906](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8906) 先发布下表两个修复，后正常推进第三个提交be599e56；其43项最终控制与新远端运行身份见前述最新追加。下表保留原两轮资格。

| 提交 | 修复 | 实际验证 |
| --- | --- | --- |
| [`d6fad47b48f63e8f2d6a85afd294cafff2801ae8`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d6fad47b48f63e8f2d6a85afd294cafff2801ae8) | 完整/增量 Starlark 使用同一选择函数；排除误入的 JSON/log；空列表不启动等待 stdin 的 buildifier；Windows checkout 前设置 core.longpaths | 新增 3 项原失败回归修后通过，原 32 项通过；完整清单 251→245，恰排除 6 个非 Starlark 文件；固定 Ruff 与 6 个 workflow job 的 YAML 检查 |
| [`d2ab3bfd541bb2c07c84a686a71428ed0ec1c7dc`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d2ab3bfd541bb2c07c84a686a71428ed0ec1c7dc) | native test/clippy 选择 codex-v8-poc 时启用 sandbox feature，与既有校验过的 sandbox 库一致；保留 linked-library 断言和双变体 canary | 48 个依赖选择测试通过；新增回归含 4 个子情形；固定 Ruff 通过 |

本地未运行原生 Windows。V8 原生资格尝试在 staging 阶段先后遇到缺失对象、wrapper 环境变量、临时目录配额和下载连接重置，原失败均保留；最后使用独立 TMPDIR 后仍在下载阶段连接重置，6 个 native V8 测试和 clippy 没有执行。远端 canary 总状态成功，但展开记录发现此次只执行 metadata，两项原生构建 skipped；blocking CI仍queued。后来读取的architecture run 52981120701实际source-head通道通过，固定tested/source为d2ab3bfd、tree为3adf14c004af073236c1b0367c9b7874411e9c79；原生前置、锁检查、实际边界测试和源不变均通过。base-merge通道在测试前发现event base a1828050与实时merge base eec777cf不同而拒绝，所以Architecture required仍失败。应对新的精确source/base组合重新资格；不能放宽身份门，或把旧事件重跑当作新基线验证。完整两个job日志和分项回执本次保存。

### 原始 Cell 操作来源：PR #8907

13 文件增量已推送为 [`fbf9eacdde38cb38e25299cc312661ca800f697b`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/fbf9eacdde38cb38e25299cc312661ca800f697b)，tree `24b28415d311c9c931f3a13c100d4ec71896d1e7`，分支 `feature/cell-operation-provenance-20261231-ed6d`，打开 [PR #8907](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8907)。远端 compare 读回为 identical，ahead/behind 均为 0。

旧风险是把当前共享 journal head 用作原操作身份：另一分区推进后，同一操作的来源会漂移。新实现按 scope、operation、request 对完整有界 journal 重放，返回原 commit frame；从原冻结 definition 和 Cell 输入重建 request。Agentd 显式绑定完整一一候选映射、Action/Abstain 语义、原 frame/definition/epoch/request/checkpoints/model_output/objective/run/episode，再在现有唯一 writer lock 内重新验证来源并沿原提交路径写入。

验证包括跨分区推进、原操作重放、改变 request/映射、旧签名、冷重开、损坏后缀、source reset 和丢失 ACK。Neuron 417/417、Agentd 6/6，均 0 skip；Agentd 是 1 个新增集成测试加既有 fixture/boundary 检查，不能说 6 个新测试。第一次 tuple-variant 编译错误和 TMPDIR 配额失败原件保留；成功运行使用进程专属 TMPDIR。

随后限定 `just fix -p codex-hepta-neuron -p codex-hepta-agentd` 与 `just fmt` 均 exit 0。按 AGENTS，fix/fmt 后没有重跑测试。13 个测试前源哈希逐一匹配原件；最终 13 个源文件逐一匹配 ROG 哈希。9 个文件字节变化为格式、等价表达式布局、re-export 排序及新增测试中两处末次使用的冗余 clone 删除；断言、条件和签名字段未变。额外 Clippy 的 compaction 文件改动已另存后恢复，剩余 diff 恰好 13 个路径。

完整 patch 57,115 字节，SHA256 `5c59cc9aa4eb0ee961c4d1e5e71cf9680e0628ad84198987b1095080a2b2dc38`。该来源绑定保证已选择 Decision 与原 Cell 选择一致，**并不单独证明生产 scorer 消费了这些权重**。现有 robust 普通消费者的来源修复在独立目录推进，没有借用这里的测试资格，也没有新建平行 daemon provider。

### 普通评分消费者的原 frame 身份：PR #8908

独立 robust 分支以 f564ad39 为父，10文件补丁已发布为 [`044caa58cf4edc12cd10182e7dcf0d67ca94f89a`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/044caa58cf4edc12cd10182e7dcf0d67ca94f89a)，tree `ecbe0f76d0780e731209bdcbe6490444e350f75e`，[PR #8908](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8908) 的base是 `research/seven-cell-robust-credit-f6484b50`。它还未进入main。

真实缺陷是普通 scorer 用共享 journal 当前 head 标识历史操作：另一分区推进或冷恢复后，原决定的身份变化，合法 retry 被拒。补丁按原操作 commit frame 与精确 feature identity 绑定；其他分区可继续前进，同一分区出现更晚状态仍拒绝。完整损坏后缀在评分前拒绝，不额外推理或修理日志。它使用已有真实普通 consumer，没有把来源恢复测试冒充权重消费测试。

保留两轮原失败：第一轮因测试中未声明 pretty_assertions 编译失败，不能叫语义红灯；第二轮编译后确为0 passed、2 failed、398 skipped。修复后 Neuron455/455、Agentd80/80，后者另323项未选；随后限定 fix/fmt均exit0，按AGENTS不在格式后重跑。最终额外改动仅格式和冗余Send父约束删除，所有10个最终Git blob逐字匹配；独立compare为1 ahead、0 behind。39份原日志与源码身份保存为73,932字节gzip包，SHA256 `91e269d15c3146dbeacd49f6a93f42b16c27ba0ed8cc30942f3654ddc7e61fb5`。这些资格与PR #8907的417/6分开计数，远端必需CI也单列。

### Chain C29：有限工程资格与精确提交对已发布

已核 158 个唯一输入、174 项声明、146 个闭包文件和 6 个可达 Cargo crate；相比旧合同仅主 Cargo.lock 身份变化，没有扩展 crate/path 范围。旧合同/roster 保留，新版本明确列出遗漏和新增控制。某完整命名 runner 包含本次未执行的研究模块，因此不声称其整套 roster 已通过。

fuzz lock 正常依赖维护先离线失败，随后在线 workspace 更新成功，仅新增 socket2、checkpoint-store、checkpoint-types 和一个既有依赖记录；原 `cargo fetch --locked` 和 `metadata --locked` 成功。主 lock 未改，没有开展模糊攻击或密码学攻击研究。

原 key `chain-c29-source-commit-and-functional-gates-ed6d-v1` 同参数协调恢复为 job `1a2cc87c8d2-13a23-4e1d`，`reused=true`、`launch_state=launch_unknown`，错误为 Remote launch outcome unavailable。正式 status 返回原远端 helper 目录缺失；首次 Mac 只读 scp 时 source-commit.json 和 source-validation.json 尚不存在。未知不等于未执行或已执行，不能捏造新 source SHA 或测试通过，恢复必须保持原身份及历史效果的不确定性。

随后通过正式 process_retire_unobserved 在原 launch lock 下保留不可变 fence，状态 retired_unobserved、future_original_launch_fenced=true；历史执行和效果仍为 unknown，不能据此说从未执行。先只读核对 HEAD 仍为 ee994、index 空、恰 15 个候选路径且 SHA 全部匹配冻结清单，再启动一个新的明确任务，原退休请求不重放。

新source为 [`3a73a665400a33dfbb79c9168b548c4dbb6cc405`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/3a73a665400a33dfbb79c9168b548c4dbb6cc405)，父为ee994。实际限定门为22/22当前输入、15/15完成协议、44/44来源、206/206项目边界，合计287项全部通过；原fetch --locked、两个Cargo metadata、pon-node fmt、diff和preflight通过。85/30项roster仍是静态清单，不是完整研究runner执行数。精确metadata子提交为 [`f47dd87a23cb8ab9793c5afcb94f21e2d468a70f`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/f47dd87a23cb8ab9793c5afcb94f21e2d468a70f)。6项metadata结构门通过，状态保持PASS_STRUCTURAL_CURRENT_SOURCE_HOLD_NO_GO。

同一源码的owner Clippy最终exit0，191字节原日志SHA256 `7c15ab6ddd28a1b281d40a6e47a049f803d1b9ecbbad350e650e7f89825f0dd9`。此前C编译临时目录配额、两轮literal include缺失、一次错误revision fetch的失败均保留；补齐的是已冻结原输入，没有修改Rust或放宽lint。没有运行密码分析、研究预算或模糊攻击runner。

2026-12-31 11:09:50纽约时间（16:09:50UTC），原生Git正常快进成功，force=false；额外pre-push要求只更新原单一ref，远端旧SHA必须为ee994。原API在首tree创建时超时，尚未进入commit/ref阶段，失败原件保留。最终root独立回读PR #1120及两个Git commit，确认ee994→3a73a665→f47dd87a、tree分别145addba39e0c1cdfda6fd4b250992facba7da62与6b477441670820c5623ecda432df8595e67f5286，author/committer原15:02:09UTC未变；发布代理另核17个完整blob。完整工程原件ZIP为115成员、3,765,457字节、SHA256 `f844671429720f48864749069aa81b568f70050fa06a6db18f90d5280e6d1fa1`。推送完成没有授予生产、全工作流或科学效用资格。

## 剩余 blocker 与关闭标准

| 优先级 | 工作 | 当前状态 | 关闭需要的实际证据 |
| --- | --- | --- | --- |
| P0 | 必需 CI 与环境资格 | Hepta后续修复a65已推、83本地方法通过；本次回读9个check-run仍queued；Chain新C30b来源门有磁盘错误 | 固定提交上必需job真正执行通过，不能以queued、metadata或skip替代 |
| P0 | 原 Cell 操作来源 | 13 文件已推，有限验证完成 | 保留本次提交/测试/格式原件；远端 required CI 单列 |
| P0 | 普通消费者使用指定权重 | PR #8908闭合所修身份漂移，455/80通过；尚在独立robust分支 | 受审集成及必需CI；保持真实scorer、原RunStart/receipt与后继使用语义 |
| P0 | C29 source 与验证配对 | 本次有限工程目标已闭合：287项、Clippy、6结构门、精确提交对已推 | 原失败/历史未知保留；全工作流和生产资格另列 |
| P1 | 真实 Agent/MCP 轨迹闭环 | V3普通Agent观察2/2 HTTP及189/189已推；公开V2候选0新Rust；历史查询58/58已推；实际输入/cohort、outcome、成功采用和后继收益仍需组合验证 | 授权可观察轨迹、真实outcome、既有owner组合、撤销、采用及后继使用 |
| P1 | 联合rate/Fano实际参数生成 | PR8910两点直接求解通过；上游R13零新增ODE编译通过，根侧30项保存区间交叉检查通过 | 生产producer、实际采用与任务收益独立验收；原R12失败保留 |
| P1 | 任务效用与遗忘 | 九臂主候选仅小幅净增；5,249配对算子前向确认函数差异但不解释多数错误；14组轨迹控制明确覆盖和因果条件 | 新冻结来源/任务、与本次选择隔离的确认、保留和全部成本 |
| P1 | 多 operator 演化 | 同机/冷进程不能代替 | 独立保管、发现、加载、权限、撤销和持续服务联合记录 |
| P1 | Circuit 自组织质量 | typed executor、移动目标与反馈预算已有；通信精度15项实际通过、1165预算三条独立核对；真实codec实验尚未执行 | 同预算固定图/随机图/学习图，真实质量、时延、通信与结构贡献 |
| P1 | HIA 完整消费者资格 | 局部算子范围不同；新预算谓词原请求UNKNOWN，175条件未执行 | 先恢复原请求身份，再验证同语义源、量化、native与完整消费者成本 |
| P2 | 一般性替代 BP | 仅特定子问题可替代 | 包含表示学习、多任务、同质量和全成本的强基线 |
| P2 | 新 foundation model | 尚未成立 | 教师断开、未见组合、跨域迁移、长期保持及有效规模曲线 |

同一官方 test 已曝光，后续不能继续在其结果上调参后再称独立确认。真实轨迹采集和多 operator 的授权、效果与结果也不能用合成 fixture 冒充。代码测试、任务收益、参与者独立和结算完成各需自己的证据。

## 证据、源码与阅读入口

新九臂原件包有 102 个文件，3,458,698 字节，SHA256 `60cdab3f89908ec1072982919b196b4d19bf4a1bf9b53e3b4dcd024b05879fc5`，ROG 与 Mac 原件已一致。包括全部九臂、失败资格、固定权重、原生特征、官方源数据、逐行预测和实际回执。后续 dual/CE 诊断与报告独立保存，不伪称包含于较早封存包。

根独立结果 4,712 字节，SHA256 `9cda5ac669f6ea1bcacc7d996fc8148efbbb49270bcfb8dbef7ba7d4add4160c`；原确认 RESULT.json 为 53,596 字节，SHA256 `0f85bc74698fe70d21f1f927eb526a92496466ce47fbcdae863f2de2882f695c`；主候选完整参数 SHA256 `6a7e4caa00bb7445f42b061ad976107f414d2271a1c8f0ee455de2c41fe28d96`。根验证 0.061 秒是脚本内 wall，不是完整进程成本。

详细九臂报告、理论、协议历史与精确来源在 `research/readout_objective_alignment_20261231/`；总体续进证据包保存七个固定源码截面清单、CI/来源/消费者发布与原日志、有限边际和选择性反馈Fraction控制、移动固定点推导与独立审查、最新main增量和新Newton完成验证。完整Chain工程日志独立保存。原件、修改、解释与资格分别保留，后续更新不覆盖原实验失败。



## 2026-12-31 18:35 EST 增量：内部秩一编辑已实际执行

此前 V10 的源码状态在本次执行前冻结。现已完成一次独立 Linux 执行：9/9 组、330 个断言通过，完整进程约 0.166 秒，全部冻结源码身份未变。解析固定点、带权投影、并发耦合、矩阵顺序与陈旧逆拒绝均有原始结果。模型、训练、真实用户、原生编译、owner 变更为零，生产采用仍未闭合。八组 additive CI 仍是另一项排队任务。

完整解释、逐组统计及原件见 [内部秩一编辑实际结果](R2/operator_rank_one_edit/ACTUAL_READOUT_ZH.md) 与同目录 execution_001。后续 Markov、Q12 profile、生命周期适配和 CI 调度候选仍按各自真实资格推进。
