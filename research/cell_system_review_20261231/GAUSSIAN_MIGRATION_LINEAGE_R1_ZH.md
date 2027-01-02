# Gaussian 模型迁移：原 owner 的版本化接面与 lineage R1

会话日期：2026-12-31，America/New_York。固定已读生产树为 8d0c5cf27e6dd7dbb8096cdcc20f1ff969467c87，codex 树是 failure49 实际源码；source-pair 六源仍等待原首次资格。本报告按原代码给出具体开发约束，尚无新的 owner 迁移执行。

## 1. 已核的五处接面阻断

CellGaussianKernelV1 的完整模型、generation、normalization、runtime、worker／archive 身份共同进入 kernel digest、definition 和 checkpoint。直接替换模型改变原状态含义。

CellGaussianCheckpointV1::decode_retained 要求完整模型等于原 kernel、frame generation 等于 kernel、checkpoint sequence 等于 numeric sequence+1、numeric sequence 等于 cursor。previous checkpoint digest 为零当且仅当 cursor=0；原观察 clock 必须非零。

CellPartitionOwnerV1::check_parent_fence 走普通 lookup。Gaussian operation 保存在独立 receipt 集合，普通 lookup 对它返回 OperationConflict，不能沿普通 Temporal fence 取得交接权。

cell_journal_genesis 的现有 retained reader 要求至少两个目标。旧格式服务于 split／clone，单 Cell 模型升级不应伪造第二个目标。

CellOwnerJournalV1 的头固定绑定初始 definition 表，replay 使用同一 specs。改写头中的模型会改写既有已确认历史。

因此需要 Gaussian 专用来源、数值返回、冻结、单目标 genesis 和恢复语义。现有 Seed／Observe、普通 receipt 以及旧多目标 genesis 的约束应继续各自成立。

## 2. 新发现：迁移父节点不等于观察前驱

进一步完整核 source-pair 候选 c314a0e515e33a55421e07892d43f50fa964436f 中的 cell_journal_gaussian_source.rs：当前方法只收集实际 RETURN_TAG 对应的 Committed Gaussian receipt，并要求前驱 cursor+1=当前 cursor、sequence+1=当前 sequence、完整模型摘要和 definition 相同。这是正确的观察链合同。

一次 prior 迁移保持 cursor／history／numeric sequence，而改变完整模型和 generation。若将旧当前 checkpoint 直接放进“前一观察”字段，会同时违反 cursor 严格加一和同模型条件；即使字节 codec 接受，也不能通过原来源重放。

因此正式版本须区分三种关系：

| 关系 | 指向 | 数值时间变化 |
| --- | --- | --- |
| observation predecessor | 上一次真实观察的完整状态 | cursor 增一 |
| migration parent | 该次迁移之前的完整当前状态 | cursor 不变 |
| owner transaction predecessor | 上一持久事务及原 route 选择 | 按 owner revision 推进，与观察次数无相等要求 |

不要把迁移返回伪装成 Observe，也不要在旧日志中补造新模型下的历史 worker receipt。可以为新的 genesis 定义显式 Migration origin，保留完整旧当前、原真正观察前驱、完整新模型、全部迁移输出及原操作身份。后续来源读取按 origin 分支验证，V1 观察配对的严格条件保持。

当前 one-edit 数值核只需要完整旧当前 frame 和两模型。为满足旧 DTO 而额外重算过去状态，不应被当作必需算法步骤；如果未来确需重表达历史前驱，应单独计真实调用、费用和来源，不能写成它在过去已经执行。

## 3. 状态不变量与双时钟

把一个 Gaussian 状态记为 (Θ, μ_t, H_t, t, τ_obs, E, lineage)。Θ 是完整参数字节，μ_t 是完整2178质量字，H_t 是原观察历史，t 是cursor，τ_obs 是最后观察的原时钟字，E 是持久计数的真实参数编辑次数。

Observe 消耗一个新观察，推进 t、H_t、numeric sequence 和 τ_obs，E 不变。Migrate 改变 Θ 与 μ_t，保持 t、H_t、numeric sequence、τ_obs，E 增一；generation 严格增加不代表 E 的数值。lease、fence 和 route 的控制时刻另保管，不覆写数值输入中的原 τ_obs。

初版只支持同一个原单调时钟域内的交接。新进程冷启动和主机重启不是相同条件；主机时钟域改变后的恢复须显式记录 clock-domain／epoch 关系，不能直接比较两个不同域的 monotonic 数值。

已证明的多编辑条件是每个前缀 5E_s≤12+3s。只有可信 lineage 的真实 E 能准入，用户填写一个小计数或把 generation 差当 E 都不成立。初版 one-edit 应从没有迁移 origin 的原 Cell 开始；重复采用返回同一原结果，不增加 E。多编辑版本需新增持久预算资格。

## 4. 具体交接顺序

### A. 原 owner 只读取得来源

先核原 owner 可写条件，再完整重放已锁 File 和独立 witness。取得完整当前 checkpoint、真正观察前驱、当前 head、writer epoch、revision 和当前 operation／semantic identity。pending 拒绝。七源 typed-prior R0 仅完成这一只读来源与完整数字请求的接合，尚未写 owner。

### B. 隔离执行固定 HIA 数值提案

输入21072 B=64 B信封＋旧1712 B模型＋新1712 B模型＋旧17584 B frame；输出17648 B=64 B迁移信封＋完整候选frame。节点与动力学固定、实际RN prior-product ratio逐字落在[1/4,4]。除新tag、generation、三个metadata字和质量数组外，其余frame字保持。

正常拒绝必须保持caller输出不变；trap、丢失及原终态缺失保持UNKNOWN。完整正常返回及原worker身份必须另行核，公共parser不能提供这种来源权威。offset128不是累计Z，offset136不是下一时刻forecast，offset144按新模型重算。

### C. 独立选择与源重新核对

在冻结源之前做候选评价，保留独立保持集、新任务集、原outcome和参数credit的完整绑定。原源可在评价期间推进。最终准入须再次比较原 owner 的完整当前来源，发生变化则拒绝此提案，不把过去读取的DTO升级成当前性许可。

### D. 持久冻结与单目标 genesis

先准备完整可恢复内容，再由 Gaussian 专用 fence 冻结原 committed 状态。单目标 migration genesis 保留原来源、原选择、完整新definition、完整请求与输出、实际cost及新Migration origin。源冻结只表明源停止推进，不代表目标ready或effect授权。

一个有用的明确状态序列是 Prepared → SourceFenced → TargetReady → Routed。每次转移必须持久绑定同一migration identity和完整前身；不同identity冲突拒绝，同identity对账已保存字节。源已冻结但目标未确认时，保持可恢复pending；不能静默解冻或启用未确认目标。

### E. 原 route owner 提交与未来使用

目标genesis经独立witness确认后，由原route owner持久CAS同一migration identity。两文件加route不构成一次普通内存写入的原子事务。冷恢复分别核source fence、target genesis和route选择，并从已有记录继续，不再次计算数值或重复计费。

正式验收需要另一个未来任务冷读新模型、以迁移后的joint继续观察并实际改变输出，随后检查全成本净收益。固定T64迁移仍是T64，不会因为generation变更而获得第65个观察槽。

## 5. 采用后的回滚也必须保留新历史

如果目标采用后尚未消费新观察，可以根据明确的未使用状态处理撤销。若目标已消费新的观察，再直接恢复采用之前的旧checkpoint会丢掉新历史和已发生的数据依赖。

这种回滚需要新的版本化迁移：在当前cursor与完整新历史上回到旧参数内容，或者使用已明确验证的状态恢复机制。它不能因研究catalog支持revision回退，就继承为Gaussian状态回滚资格。generation、lineage、实际费用和route都须保留新的事务身份。

## 6. 可执行的资格边界

先完成78-call固定数值面板和正式HIA工具链，再把typed/native桥接到原隔离worker。随后分别覆盖原 source freeze、单目标 genesis、route CAS、exact retry及每个持久化边界的崩溃恢复。固定故障点至少包含源append／目录同步后ACK前、目标确认前后、route CAS前后，以及采用后新观察再回滚。

UNKNOWN成本保持未知；业务effect与状态采用仍是两个接口。上述改动支持渐进重构：保留原已经资格化的观察与失败终态链，在明确的Migration origin和持久交接处扩展。单独完成数值核或一份genesis结构不能宣布RSI已闭合。
