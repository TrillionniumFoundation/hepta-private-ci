# 原生参数事务与 HIA / NDU 的实际接合差额

本次只读源码、已有契约和已保存结果；没有运行 HIA、模型、求解器或新参数事务，也没有改变正在使用的 V83 构建基底。结论是：可复用的 HIA 原语、Bellman 数值源码和原始执行 owner 已经存在；当前 3,072 项 Rust 工件事务仍缺少消费这些真实结果的正式接合层，以及端到端科学目标的 owner。它不能仅凭一份调用方 SHA 升级为 HIA 原生 WSP。

## 1. 本次实际绑定的版本

通过 GitHub 连接器读取的 `hepta-runtime/main` 为 `145dc5b89ad35018f47c6c0c045d3888d6876192`，tree 为 `58cf53f800528f1bdd9326d9bfdf7d1922535e2b`。相对 V83 构建基底 `588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1`，完整 compare 只有 1 个提交、29 个新增实验文件，全部属于 `experiments/weight/pocket4_f32_hia_payload_bridge_20261221_0b80/`；生产 `src/` 没有变化。`MAIN_COMPARE.json` 和 `CURRENT_MAIN_SELECTED_TREE.json` 保存该来源。下列“当前”均指这个固定快照，不代表后续主分支或 live 安装自动一致。

V83 的 descriptor 修复与 3,072 项事务仍是隔离构建 overlay，尚未作为本次查到的 main 生产实现。其实际离线构建 16/16 通过；V84 生命周期尚待执行，不把单元资格当成真实参数发布。

## 2. 已有能力及其精确边界

| 部件 | 已查实的能力 | 不能据此推出的结论 |
|---|---|---|
| `hia_candidate / inspect / verify / emit / evaluate` | 接收冻结 Core、检查明确性质、直接生成机器码、按完整 workload 保存实际测量与成本；`evaluate` 不自动采用 | 自动理解任意网络电路、寻找最优修改、证明任务收益 |
| HIA 依赖闭包核 | 本任务已有 412 个冻结用例、824 次原生与 824 次 VM 的完整结果；八节点图的下游闭包可用于失效传播 | 依赖图由网络自动发现、任意规模图完整、浮点算子语义正确 |
| F64 word / extent 核 | 固定 CI 提交中有 HIA 源、375 个唯一用例与独立标量模型资格；检查原字一致、有限性、数值范围 | F64 参数优化、矩阵求解、文件原子性或风险改善 |
| main 新 F32 payload bridge | `stage.hia` 的 3 个 u32 输入、1 个 u64 输出可返回实际 replacement bits；21 个整数/位操作，拒绝旧字不符或非有限值 | 对候选数值的优化、3,072 项原子接合、模型 owner 已消费它 |
| HIA Bellman 源 | `bellman_core.hepta` 有有限 binary64 位级实现、完整缓冲区和顺序 DP；timed worker 源保留真实 deadline / commitment / 结果等 owner 边界 | 这是通用 NDU 求解器、真实环境 law 已认证、public scheduler 已全部接通 |
| 原生 cohort3072 | 完整现有 F32 tensor、总计不超过 3,072 项、存储差平方精确检查、新不可变工件与完整逆工件、retained intent / outcome / status | 新建参数节点、修改形状、有效 BA 预算、行为质量、在线模型采用 |
| `hia_adopt / rollback` | HIA 代码 slot 的预期 generation / epoch、授权与 in-flight lease 契约 | HeptaTrader 模型权重 slot 已接入，或已完成 I/O 被逆转 |

### F32 bridge 不能冒充权重优化

新 main 实验的 `STATUS_ZH.md` 报告 Phase A 的 Core / 编码 / 独立 refinement 及 33 个 same-ELF 用例已完成，并保留部分原始逐例取回未闭合的说明；Phase B 实际参数 bridge 未执行。这是该固定提交中的状态陈述，本次没有查询其原控制器。`native_stage.py` 的确从同一已核文件描述符加载 HIA ELF，读取返回寄存器，再编码 4 个字节；它仍由 Python / Rust 管理 snapshot、CAS、文件和逆工件。传入 replacement 的来源仍是外部提案。

F64 `word.hia` 同样只在整数位模式上检查，不能因为名字含 F64 就当成浮点求解器。其完整研究来源为 [固定 CI 提交](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/db0641db7a8ef5509d41f1f2cf18ec77076a6e15/research/wsp_hia_f64_primitives_20261221_0b80)。本次已逐 Git blob 验证 README、资格摘要及两个 HIA 源，没有重新运行 750 次原生调用。

### Bellman 可以复用，但目标仍需接合

当前 [weight_bellman.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/145dc5b89ad35018f47c6c0c045d3888d6876192/src/mcp/weight_bellman.rs) 的语义明确：1–4,096 个拓扑排序状态；六个固定 action slot；每状态至多两个 continuing action、每 action 1–3 个分支；至多 24,576 分支、8,000,000 charged units、8 MiB typed canonical 请求。概率不重新归一化，分支按给定顺序计算 `p * ((child_value + reward) - fee)`，按第一个合法严格最大值选动作。

`hia/native/bellman_core.hepta` 的 19 个函数使用 u64 位级算术与缓冲区实现数值路径，并非依赖宿主 Python 重算结果。`hia/runtime_support/bellman_port/` 还明确保留两 permit 的共享 worker、完整 FIFO、真正 pending / cancel / borrow / deadline 语义。其文档同时保留 public scheduling / handler activation 未资格的边界。因此最小工作应复用该数值内核及 frame 协议，而不以“已有 HIA 文件”推断线上服务可直接执行。

这个 DP 没有认证状态、belief、真实转移 law 或 checkpoint。原生结果自身也明确 `checkpoint_verified=false`、`environment_law_verified=false`、`independent_holdout_verified=false`。若给它的图丢失 Reset、Call/Put 或候选可达历史，再精确的求解仍会优化错误问题。

## 3. 当前 owner 的可复用入口

固定 main 生产源码中有以下真实边界，已与此前保存的同 blob 原件核对。

1. `src/mcp/runtime/hia_release_owner.rs::FrozenOwner::observe_retained` 核原 tool、完整 transport arguments、固定 retained contract 和观察授权。
2. 同文件 `OwnerLock::retained_sha256` 在已持有原 lock 下重读完整 owner 原字，比对实际 owner，而不是接受调用方指定摘要。
3. `src/mcp/hia_provider.rs::validate_report_with_contract` 核权威 exit 0、完整 typed report、原 request / profile / catalog / worker / backend / native helpers，以及原 output bindings。
4. `observe_frozen` 还核原 native job ID。已有 `hia_evaluate` 结果指向 `evaluation_receipt`、`measurements` 和 `full_cost_ledger`；实际结果值必须从这一次 owner 指向的测量原件读回。

不能将 `hia_provider::execute` 包装成“只读验收”：它在 owner 不存在时可以派发新任务。`observe_frozen` 还可能执行既有 terminal lease 的消费对账；如果新接合层声明严格只读，应单独暴露只观察既存 owner / 原终态的路径，并将回收对账保留为明确的既有生命周期操作。

当前 provider 通用 schema 没有 `actual_return_bits` 顶层字段。本任务已保存的 measurements 使用 `observations[i].candidate_native.values`，并同时保留 function、完整 arguments、index、native status 和 VM 对照。新接合层必须绑定实际 worker/profile 的该具体格式，不能只验证一个任意 JSON 的 SHA。所有 u64 / 原始权重字必须无损解析，不经过 JavaScript Number。

## 4. 最小可实施源码差异

建议建立新版本入口，不扩张旧 `WeightEditPlan.v1` 的含义。当前 v1 对 `RequireVerified` 的拒绝应保持，使旧请求和旧阴性测试仍然成立。

| 新增或修改位置 | 最小职责 | 接受前必须绑定 |
|---|---|---|
| 新 `runtime/hia_retained_result.rs` | 只读取既存完整 owner 与其实际终态；内部返回不可由 JSON 反序列化构造的 `AuthenticatedHiaResult` | 原 tool + 完整 arguments + owner 原字 + job + profile / worker / backend + 终止确认；缺席或未知直接返回未决 |
| 新 `weight_hia_proposal.rs` | 解析同 owner 的冻结 workload / measurements，提取实际返回字，构造 `VerifiedWeightProposal` | Core / native image / workload / case index / actual arguments；目标 checkpoint、tensor map、dtype、shape、offset、old words 与全部 output words 一一对应 |
| 新版本 plan / cohort 入口 | 消费上述内部类型，再进入现有完整源校验、累计配额、存储范数与单工件发布 | 不能由 `hia_owner_verified=true` 的调用方字段代替；提交前重核原文件身份，沿用现有 intent / outcome 与未知不重派规则 |
| 独立 effective-parent gate | 认证实际 B、W0、P 及候选 A，计算或验证有效父中心范数 | 与 storage-factor 字段分离；绑定算法、精确整数尺度或保守误差界、完整目标层与全局预算 |
| 独立 NDU scientific gate | 读取真实冻结评价 owner，给出全局效用改善或明确未决 / 拒绝 | 数据、环境 law、合法 mask、费用、Reset、风险定义、旧/新模型字节、候选占用和完整成本 |

第一次接合只需证明“实际 HIA 返回字成为完整候选工件的唯一来源，owner 与目标原字一致”，仍可保持 effective / quality 两项未评价。这样把 HIA 连接推进成真实功能，同时不让基础接合被错误升级成科学采用。

后续不要把 576 位存储差平方累加器直接用于理想 BA。固定 rank4 / F32 的通用精确有效父中心量使用不同尺度，已有容量推导给出 1,152 位保守界；当前实际编辑输出支持是四行，不能把数学上界误称为实际处理全 768×768 层。Gram 形式 `tr(AᵀGA) − 2⟨A,H⟩ + c` 可以减少每候选工作，但 G/H/c 的导出必须由实际父权重 owner 绑定；调用方系数、负数截零或只包围最后一步舍入都不够。

## 5. 六类科学缺陷如何进入同一接合层

| 用户关注的对象 | WSP 需要绑定的语义 | 首先要避免的伪修复 |
|---|---|---|
| 状态表示 | 可观察历史或已证明充分的 belief、真实参数槽及消费点 | 新 tap 只是诊断列却未接入模型 |
| First-Passage / Reset | 终止/吸收/reset 的完整状态转移和实际费用 | 只拟合当前激活而遗漏首次到达事件 |
| Call / Put 双通道 | 两通道共享状态、合法 mask、动作顺序与相互影响 | 单独优化一通道后误用旧另一通道证据 |
| Belief | 只依赖因果可见信息、同环境下的状态更新 | 使用隐藏 world ID 或未来信息制造收益 |
| Continuation Q | 候选可达历史上的同一目标继续值；误差和严格/非严格 tie 规则 | 旧占用 MSE 下降被当成性能差正值 |
| NDU | 固定风险阈值或完整风险目标、候选占用、tail 定义和全局成本 | 逐世界 CVaR 平均、局部代理或硬门被当成原全局目标 |

HIA 依赖闭包核可把变化传播到这些验证项，但前提是 graph 本身已从真实源和实际消费点构造并认证；八节点例子不是自动电路发现器。

## 6. 最先值得执行的科学验收

单个 payload 往返属于功能验收。第一项有科学意义且可有界执行的工作，应是固定一个真实 checkpoint 与一份完整有限图，把同一个候选的参数字、动作和风险目标一起闭合：

1. 原字冻结旧/新 checkpoint、目标参数槽、可观察历史、合法 action 顺序、转移、费用、Reset、loss、λ、α 及旧阈值。若图超过现有 4,096 状态或分支/工作上限，先申请独立新合同；不靠分片丢掉跨块依赖。
2. HIA 负责同一语义的继续值/固定阈值回报，原参考实现保留完全相同的分支顺序。验证全部实际 Q / value / chosen-action 输出与明确误差界，尤其包括零概率、精确 tie、Reset 与候选新到达状态。
3. 评价由完整实际模型消费的 F32 候选策略；计算候选占用下的优势和风险目标。近似 critic 时扣除 `ε_t(h)·||π′−π||₁`，近似旧阈值时再扣 `ε_η`；严格改善下界必须大于零。没有完整候选占用或独立误差控制时，应返回未决，不能改写成通过。
4. 同时检查实际父层/全局预算、保护响应与端到端质量，并记录同一预算的直接编辑和传统训练对照。若当前候选只完成层响应代理改善，科学结果就只报告该层范围。现有 V80 候选适合预算内 lifecycle 验证，其外部结果不能替代这项端到端验收。
5. 冻结 held-out 评价只作最终确认，不能反复用结果调参再继续称为独立 holdout。失败仍保留完整成本，并让真实模型 owner 在预期 generation 下拒绝采用或完成受控恢复。

固定阈值 NDU 的证明依据是已审稿 `NDU_Fixed_Threshold_Policy_Improvement_Edit_ZH.md`：同环境因果历史、终端 B/L 可测、候选可达历史上的 Bellman 定义与占用不可缺。有限 DAG 确定性诊断可以首先完整枚举；交易时序评价则还需真实数据切分、费用/滑点定义和不确定性处理，不能把一个有限图上的精确结果直接称为生产交易增益。

## 7. 本次未做与交付范围

本次仅进行了来源获取、Git blob / 字节校验及静态分析，HIA / native / 模型 / 求解调用均为 0。没有重跑 412 个闭包用例、F64 原语资格或其他人的 Phase A。V83 构建结果和 V84 生命周期提案单独存放，不覆盖任何历史失败。`SOURCE_AND_SCOPE_BINDING.json` 列出本报告依赖的完整源与本地证据，公开 Git 选择仍由 root 统一决定。
