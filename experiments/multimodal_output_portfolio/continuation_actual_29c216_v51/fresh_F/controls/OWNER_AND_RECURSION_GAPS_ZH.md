# Fresh encoder → N1 之后的递归与 owner 边界

## 这次已经给出的可运行最小候选

新的 forward provider 使用原媒体/模型/库算子，真实再做一行四模态 foundation forward。其新 normal 和完整原票据进入独立 N1 consumer；N1 实际执行原 input→initial→common4，以及选择后的单分支与codec。两进程均有独立完整原件和成功门，既没有将旧 H/mask 缓存称作 fresh F，也没有把 N1 的局部 return 叫作 Agentd commit。

当前最小矩阵为一行 F 加一条 N1。四 tower/四 Linear/四 pooling 全部实际计算；N1 的新条件分支至多1个，不生成另外7个 child，不读取全hard table或未来target。Common4仍完整执行，不能从“只生成一个条件分支”减去它。F 的墙钟、CPU和原件I/O与 N1 的数值/采样/codec费用分栏报告。

## 已读的真实调用边界

本次未运行下列任何函数。路径在冻结N1的 provenance 内有原源码，最新实际58b6仍应按其完整manifest准入。

| 接口 | 当前作用 | 递归所需的下一项 |
|---|---|---|
| `ep_projection.LiveProjection.forward` / `seal_forward` | 四个原始payload产生新的unit-F32票据及完整typed图 | 多步内可保留本次实际输入身份，但不能把另一个raw包套用该票据 |
| `ep_boundary.admit_for_ndu(ticket, packet)` | 核同raw/packet并将固定F32词提升给NDU | 新媒体形状须另外准入，不能默认继承02/03布局 |
| `execution.prepare_root` / `common_static` | 每次从新embedding建立初始400状态和common4 | 递归不能再次调用它并称作延续旧selected状态 |
| `gc_forward.root_parent` / `carried_parent` | 组装原parent，或只换physical/cache且独立carry旧raw/output | 后继应显式消费上次完整state/raw/output/cache及其ACK，不能只传identity字符串 |
| `core.actor` / `FrozenInnovationKernel.evaluate` | 当前N1在depth0计算actor和选中mode的event law | 需定义真正step/depth/remaining clock；现depth0、`remaining(0)`、CAP不可随意改成路径余额 |
| `ActiveStep.forward` | 一个mask只计算一个实际candidate，非选中raw/output保持原alias | 后继必须保持同一owner/currentness与完整carry，不能退回四candidate全枚举再选 |
| `lazy.complete_selected_transition` typed ACK | 保留state `(8,320,64,8)`、四raw/output、parent/physical/flow身份、action/event | 这是可审state proposal，未携带Agentd generation/fence/journal predecessor或commit receipt |
| `natural400_media.compose` | 只填missing，assert_visible，生成四完整payload | 后继输出策略需明确多槽/Stop语义；当前只新增一个已知待补文本槽的94类抽样 |

当前N1返回的 state、raws、outputs 仍是原数学对象和完整typed保全，不由16维head或HIA八atom代替。HIA局部资格不自动取得这条完整400-state链的所有权。

## Agentd 已存在的生命周期约束

本次静读的是已恢复 R4 来源中的 `intelligence_product.rs` 和 `intelligence_product_runner.rs`，文件pin随本包的 `OWNER_READ_SCOPE.json` 保存。它们不是新的 Cargo 执行结果。

`AgentdIntelligenceOwnerInputsV1` 中 legacy入口是 `SparseConfig / SparseTick / Option<SparseCheckpoint>`；有 configured owner 时该入口被忽略，真实调用转为 `prepare_owned_neural_signal`。因此不能把 Python N1 的400个词塞进legacy tick来绕开owner。

真实runner把 owner preparation 放在受slot约束的worker内，持有 `neuron_prepared / neuron_failure / neuron_abstention`；只有 canonical Ready 后先验证current snapshot，再调用 `commit_neuron_for_ready`。commit后再次核snapshot与deadline；如失效，保留已commit输出的明确错误，不能把它隐藏成未执行。Abstained必须来自该次实际preview和owner/snapshot匹配，且期限/过期拒绝优先；无journal/state/witness推进。`prepare_and_admit` 再把真实结果绑定Agentd run/context。新N1进程没有这些opaque token或权限。

要接通递归owner，最小后继应是一个明确的新full-state runtime backend，而不是写一个“passed” JSON：

1. **Prepare输入**：真实 input/encoder ticket、完整current selected-state图、weights/kernel/critic身份、generation/fence、expected journal predecessor、clock和预算，以及本轮已声明entropy来源。
2. **计算返回**：保存真实action/event/RNG字、一个selected新state/raw/output/cache、codec输出、实际费用/资源和完整ACK，生成只归属该owner/snapshot的opaque prepared token；prepare不写journal/witness。
3. **最终使用**：接现有 canonical currentness与deadline检查，再做一次commit。普通失败、超时、late finish、Stop/abstention不能偷偷落journal。commit后的witness失败走现有显式reconcile，禁止重放模型以补receipt。
4. **下一步**：仅从成功commit后的完整state与真实predecessor恢复，不从原B2重新initialise。单位输入F可在合法会话范围复用；每轮要独立记录policy/费用/entropy消费，不能重复使用固定词却声称独立随机抽样。

本包未写这个Rust full-state backend，也未改现有owner权限/trait/验证器。已读接口不足以证明 Python full400 图与 `NeuronTickInputV1` 的逐字段映射；必须先读取/固定实际owner模块和数值backend合同再扩展。当前已能实际执行的切片是 fresh F→新N1，并完整保留将来连接所需的selected-state证据。

## 费用、时间与梯度

规范tariff沿原Fraction合同，仅对实际保留的common/critic/selected路径计费。新F真实执行成本、sampler整数/exp界计算、typed保全/ZIP/目录扫描以及文本适配copy不被伪装进旧校准tariff。它们的实际CPU/IO和wall应由normal/PROCESS分别读取。

16 q.step、flow duration、C0参考钟与物理噪声时间不是同一个量。当前资格没有证明一个现实时间随机过程。

输入unit-F32的精确提升与冻结量化词的条件导数不等于对IEEE舍入/codec/RNG离散选择的实数导数。fresh F没有解冻foundation tower，也没有训练更新。后续训练若需要full-state递归反传，仍须显式保存每轮同点tape与非选中carry的cotangent来源；不能用路径名或局部8atom资格替代。
