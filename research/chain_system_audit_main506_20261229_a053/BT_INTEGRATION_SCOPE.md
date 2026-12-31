# BT 式 Cell 分发到普通 Hepta 模型加载：固定源码接线审阅

状态：**SOURCE_ONLY / READ_ONLY**。本轮完成固定源码、已有固定测试证据与跨组件调用边界审阅，没有运行模型、Owner、网络节点、构建、旧资格、原 V95 或 Git 写入。结论只适用于下列精确提交；不宣称实时 main 或全仓全部功能已经审计。

## 1. 结论与固定范围

**Chain 已有相当完整的字节分发、版本闭包和持久保留实现；剩余关键距离是将这些实现交给普通 Hepta 的正确加载 profile，并把实际使用寿命与持久保留、独立可取得性接起来。** 已发布 typed R0/R1 提供了受限 NPZ 格式的字节保持和索引读取证据，还没有成为普通 Owner/worker 的模型来源。不能把这些层合并计为“去中心化完整模型已经可用”。

| 审阅对象 | 固定提交 | 本轮证据 |
|---|---|---|
| Trillionnium-Chain | `660e56ddb933c9a30740599d86ea932d07dc6f5e` | 21 份源码，包括普通 Node 的完整版本保留入口；10 份规范或历史结果文档 |
| hepta-private-ci 普通入口 | `5062087888e095631bcf48bd84d299dbfef5f3e9` | 23 份 worker、数值 loader、共享终端、Artifact Owner 与组件兼容性源码/说明 |
| 已发布 typed R0/R1 | `a70b3b9ba73f5038a96cbda0cc4691c3942e6361` | 11 份完整源码、固定结果与原始计数/时序文件 |
| 合计 | 65 份完整正文，788,898 B | 每份保留路径、Git blob、UTF-8 长度与 SHA256；源码全文保存不等于每个函数都已审阅 |

本报告逐项论证的是引用的类型、函数和调用边界。未把收集到但未逐函数检查的其余代码称为已验证，也没有用局部调用链的未发现结果证明全仓绝不存在其他 caller。两个项目属于不同固定提交；研究分支上的文件存在不意味着 main 的普通程序已调用它。所有哈希仅用于既有字节身份核对；本报告不进行密码分析，也不提出新的密码学安全结论。

## 2. 已有链路与待接入位置

下图实线表示本轮源码中读到的关系；虚线是尚需明确实现和资格验证的适配边界。图中的“完整版本”是已绑定的模型与环境字节闭包，不自动代表模型任务质量、执行许可或独立网络可用性。

```mermaid
flowchart TD
  subgraph Chain["Chain 固定源码"]
    V["TCD / TMR / TCV / CTS"]
    F["有界获取与完整字节校验"]
    D["TCA3 持久保留根"]
    V --> F
    V --> D
  end
  subgraph Typed["已发布研究组件"]
    P["NPZ manifest 与原字节"]
    R["typed R1 切片 / materialize"]
    P --> R
  end
  subgraph Hepta["普通 Hepta 已有入口"]
    O["Artifact Owner / CURRENT"]
    L["File capability 与专用 loader"]
    U["进程内驻留 / 每次使用核对"]
    O --> L
    L --> U
  end
  F -. "待实现格式与预算适配" .-> R
  R -. "待实现 Owner 认可的 NPZ profile" .-> L
  U -. "待实现持久使用引用" .-> D
```

对应源码：[完整版本获取](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/version/network.rs#L175-L312)、[TCA3 完整版本根](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/version_retention.rs#L126-L143)、[typed reader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a70b3b9ba73f5038a96cbda0cc4691c3942e6361/tools/hcsn/chain_history_budget_20261229_a053/typed_chunks_v3_finite_r0_indexed_r1/candidate/reader_v3.py#L42-L223)、[共享终端 File 加载](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-agentd/src/shared_terminal_cell.rs#L326-L372)。

## 3. Chain 已实现的边界，应保留而不是重新发明

| 层次 | 已存在的字段与检查 | 能支持的结论 | 仍不能替代的条件 |
|---|---|---|---|
| TCM1 payload | family/base/parent/tokenizer/layout/runtime，固定块长、块摘要、总长；16 KiB–4 MiB 的二次幂块单位，最多 16,384 块 | 同一声明内容的分块定位与长度/字节身份检查 | 发布者权限、普通模型格式、持续可取得性 |
| TCD1 闭包 | 规范路径、role、manifest、payload 身份、依赖索引；独立 closure/context/generation/loader_profile pins；无别名、DAG、可达性与总预算 | 能拒绝不属于同一固定闭包的文件或代际 | 独立 Owner 提供的 pins 是否正确、模型效果 |
| TMR1 模型根 | TCD、router roster、直接 lineage；直接父代次序与 family 等绑定 | 模型组成与直接 lineage 有明确身份 | 不自动追溯或证明所有历史祖先、训练真实性 |
| TCV1 完整版本 | 模型、环境及 manifest 的规范完整并集；同 family，runtime 与环境绑定；全量缓存回读 | 模型与环境不能随意分别挑选后冒称同版本 | 所有允许运行时依赖是否已经纳入、持久 CURRENT |
| CTS1 选择槽 | TCV1、张量模型、composition 文件/profile；一次 paired selection CAS | 进程内一个槽选择一个完整组合，使用前重新 admission | 重启持久 CURRENT、普通 Hepta 最终使用许可 |
| TCA3 持久保留 | operation/funding/responsible_owner/failure_domain/replica/window/完整版本及全对象；Pending/Active/expired-unretired 根 | 完整版本保留 catalog 和 rooted GC 已在源码 | 独立运营者、远端持续兑现、普通 Hepta 活动引用 |
| 普通 Chain Node/M12 | 先完整 Pending reserve，再 member copy/funding/reconcile；实际 native 高度参与 retire | 已有普通 Chain 存储服务接线，不能说只是 detached helper | 与 Hepta 普通推理 Owner 的接线、跨 Owner 原子事务 |
| BEP52 与 DHT | 完整版本 profile 上限 16 GiB/4,096 chunks；可选 IPv4 多跳候选查询，最多 8 次查询/32 peers | 已有有界实际协议组件；文档的一跳描述落后 | 持久公共 DHT 路由、announce、独立 bootstrap、WAN SLA |

证据：[TCM1](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/manifest.rs#L7-L108)；[TCD1](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/closure.rs#L53-L254)；[TMR1](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/model_root.rs#L20-L187)；[TCV1](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/version.rs#L32-L261)；[CTS1](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/release_snapshot.rs#L35-L280)；[paired selection](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/residency/release_selection.rs#L20-L179)；[TCA3](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/version_retention.rs#L126-L393)；[普通 Node retain/retire](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-pon-node/src/store/storage_service/version.rs#L203-L565)；[BEP52 完整版本 profile](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs#L12-L342)；[有界多跳 lookup](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/dht/lookup.rs)。

**GC 的实现已经比旧接受规范的文字更具体。** `retire_object` 在 writer transaction 下检查所有 catalog roots，任一未 retired 根都会保护对象；Pending 与 expired-unretired 也不是可立即删除的数据。Node 的版本删除路径还核对实际资金锚与当前 native 高度。这里应保留原有完整版本 roots、原 operation 与未知结果回收规则；不能另建一个只数当前模型的弱 GC 表。[retire_version / retire_object](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/version_retention/owner.rs#L74-L182) [native retire](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-pon-node/src/store/storage_service/version.rs#L468-L565)

**跨 Owner 的部分状态仍须如实保留。** Node 源码明确说明两个独立 owner 不构成一个原子事务；member 在复制或扣费之后失败时，仍须以原 operation reconcile。不能因外层失败而假设没有复制、没有扣费，或用新身份重新做。[部分状态与原身份回收](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-pon-node/src/store/storage_service/version.rs#L203-L331)

## 4. 普通 Hepta 实际接收的是什么

本轮读到的普通入口不是统一的“任何 Cell 字节都可加载”接口。不同路径保留各自的格式、CURRENT 和使用边界。

| 入口 | 实际输入和调用点 | 与 BT/typed 的距离 |
|---|---|---|
| 普通 native app-server worker | `NativeWorkerConfig.model: String` 传入并核对 `ThreadStart.model` | 这是 provider/model 标签；此处没有本地 NPZ/Cell 权重加载 |
| worker CLI 的 lattice/comparison/authored 路径 | CLI 在进入 native app-server 前显式早退 | 独立研究/数值路径不能作为普通 app-server 已接通证据 |
| lattice / three-step loader | Owner 的 current registry view + 已打开 snapshot/payload File；固定数值 head profile、16 KiB payload 上限；预测前再次核当前视图 | 没有将任意 NPZ 或大模型 tensor 流塞入这些小型 head profile 的许可 |
| shared terminal load | publication 与 ledger 检查 → Owner current → `load(snapshot, payload, current, now)` → 再检查；具体 published loader 要求 tabular 编码字节匹配 | 有真实 File capability 和前后检查，可作为接口衔接位置；现 profile 不是 typed NPZ |
| shared terminal 驻留 | Weak/Arc handle，最多 64 个 model，prune/drop 回收进程驻留 | 本地内存寿命不等于持久保留引用或分布式 GC |
| Artifact pinned candidate | 独立 CURRENT view；每次使用核链前缀、manifest、eligible；取新视图失败永久关闭该缓存 | 该权限边界应继续由原 Owner 保持，不能被“分块哈希正确”替代 |
| Cell bundle compatibility | base/adapter/head/composition/encoder/tokenizer/normalizer/calibration/numeric/output/state profiles，明确 state cutover | 现有兼容性检查应作为接线合同的一部分 |
| Cell bundle owner | CAS、精确重放、新 generation rollback、shared-base 继承检查，receipt 的权限为 DENY_ALL | 记录结构是进程内对象；不是已证明持久的 BT custody authority |

证据：[model 字符串与 ThreadStart](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-infer-worker-host/src/native_app_server.rs#L539-L585)；[CLI 分流](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs#L39-L68)；[lattice load/predict](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-agentd/src/hcsn_lattice_model.rs#L108-L241)；[three-step load/predict](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-agentd/src/hcsn_three_step_model.rs#L120-L231)；[共享终端加载边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-agentd/src/shared_terminal_cell.rs#L326-L372)；[tabular payload loader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-agentd/src/shared_terminal_publication.rs#L153-L231)；[驻留与 Load](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs#L167-L178)；[当前视图与关闭语义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-learning-artifacts/src/pinned.rs#L225-L295)；[兼容性与状态迁移](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-learning-artifacts/src/cell_bundle.rs#L15-L320)；[bundle owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs#L24-L319)。

在本轮已读取的入口与依赖声明中，未建立从上述普通 loader 到已发布 `TypedChunkReader` 或 BT 获取器的真实调用链。这是**已审调用闭包中缺少衔接证据**，不是一次全仓符号搜索所证明的绝对不存在。当前 `plasticity_cell_source` 处理的是本地原 journal/action witness 等身份；不能把该名字或一个 Cell descriptor 当作 P2P 权重已接通。[plasticity source](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-agentd/src/plasticity_cell_source.rs) [plasticity bootstrap](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-agentd/src/plasticity_cell_bootstrap.rs) [reader 自身边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a70b3b9ba73f5038a96cbda0cc4691c3942e6361/tools/hcsn/chain_history_budget_20261229_a053/typed_chunks_v3_finite_r0_indexed_r1/candidate/reader_v3.py#L42-L51)

## 5. 版本一致性与格式衔接：两个具体问题

### 5.1 相同摘要不代表可以跨版本随意组合

TCD/TCV/CTS 与 Hepta CellCompatibilityBundle 已提供大部分需要复用的身份字段。新的接线须把 Owner 当前认可的 artifact/generation、Chain 完整版本、loader profile、typed manifest/源 NPZ、状态迁移策略绑定在同一合同里。相同字节可以物理去重，但每次使用仍必须属于该 release 的依赖边；不能从历史版本 A 取 tokenizer、B 取 adapter、C 取 optimizer/state 后仅因各自摘要正确就接受。声明为共享 base 的合法组合也须经过现有 shared-base 与 compatibility 检查，而不是禁止所有跨版本去重。

[独立 loader pins](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/closure.rs#L205-L254) [完整模型/环境并集](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/version.rs#L83-L165) [一个组合选择](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/release_snapshot.rs#L83-L179) [兼容性 bundle](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-learning-artifacts/src/cell_bundle.rs#L15-L31) [shared-base 条件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs#L248-L319)

### 5.2 typed NPZ 与 Chain 的 dense tensor profile 不能直接互换

| 维度 | 已发布 typed v3 | Chain 当前对应字节/张量层 | 接线必须明确的选择 |
|---|---|---|---|
| 容器 | 原样保存 ZIP_STORED NPZ，保留 NPY header/ZIP envelope | TCM 可承载 opaque bytes；TMT/TMA dense profile 是 safetensors | 可把原 NPZ 当一个 TCM payload；要加载仍需显式 NPZ profile |
| dtype | 参数仅 little-endian F32/F64，metadata uint8 | dense F32/F16/BF16，不含 F64 | 不允许默默转换、丢精度或更改旧 reader 后继承原资格 |
| 数值检查 | 参数 payload 拒绝非有限数 | dense safetensors 保留 NaN/Inf 表示，源码声明不作数值安全评估 | 不能把两边 admission 的语义视作相同 |
| 形状 | rank 1–8，维度正 | dense 允许 scalar 或 rank≤8 | profile 差异须在 Owner 的 compatibility 中显式拒绝/选择 |
| 分块 | 数组标量区间，最多 1 MiB，每 archive 最多 100,000 chunks；研究 fixture 用 8 B | TCM 固定 16 KiB–4 MiB，最多 16,384 chunks；BEP52 完整 release 有更窄的 4,096 chunks 上限 | 逻辑 typed chunk 与传输 chunk 分层；8 B fixture 不能直接称真实 BT 分块 |
| 总量 | archive≤256 MiB、manifest≤8 MiB、arrays≤10,000 | TCD 每闭包最多 256 files；transport/release 各有原预算 | 不把每个 typed chunk 都展开成一个 TCD 文件，也不静默放宽原 cap |

证据：[typed bounds 与 NPY 规则](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a70b3b9ba73f5038a96cbda0cc4691c3942e6361/tools/hcsn/chain_history_budget_20261229_a053/typed_chunks_v3_finite_r0_indexed_r1/candidate/typed_format_v3.py#L13-L101)；[原字节 publisher](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a70b3b9ba73f5038a96cbda0cc4691c3942e6361/tools/hcsn/chain_history_budget_20261229_a053/typed_chunks_v3_finite_r0_indexed_r1/candidate/publisher_v3.py#L12-L75)；[固定传输块](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/manifest.rs#L7-L108)；[TCD files 上限](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/closure.rs#L20-L23)；[dense tensor profile](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/tensor.rs#L1-L52)；[完整 release 上限](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs#L12-L17)。

## 6. 活动 Owner 引用与 GC：已有保护的范围

TCA3 已保护 catalog 中完整版本的 Pending、Active 和已过期但未显式退休的根。Hepta 已对打开的 File、驻留 Vec/模型、Arc/Weak handle 与当前权限作本地管理。这两种寿命不是同一个事务域；本轮没有读到将 Hepta 活动任务的未来读取需求登记为 TCA3 根的普通调用。

因此需要防止的是冷加载、按需后续 chunk 读取、restart 恢复或跨版本切换时的数据可取得性中断。已经完整复制到独立内存的模型，不会因为磁盘 GC 自动变成悬空内存；不能把缺少分布式 pin 夸成现有 RAM use-after-free。反过来，Arc 仍活着也不能证明未来需要的远端块仍在。

[持久根保护](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/version_retention/owner.rs#L74-L182) [全对象回读](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/version_retention/owner.rs#L311-L448) [Weak/Arc 与异步使用](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-agentd/src/shared_terminal_runtime.rs#L537-L584) [已解码状态仍需当前权限](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-learning-artifacts/src/pinned.rs#L225-L295)

最小接线应在**现有 Owner 与现有 retention owner 的原 operation 生命周期**中登记一份版本绑定的使用保护，而不是另起一个可自行授权的 CURRENT。登记必须先于 lazy read；模型切换先取得新版本保护并完成 admission，再发布选中状态，最后在原任务/异步设备工作真实结束后释放旧引用。未知切换、未知 close 或 restart 未回收时应保留保护，并按原身份 reconcile。原源码已经指出 `with_current` 不提供全局锁，宿主必须在实际 effect boundary 串行化视图发布与使用，因此“先查 CURRENT 后很久再用”不自动获得原子性。[宿主串行化职责](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-learning-artifacts/src/pinned.rs#L225-L240)

Hepta 的 `storage_hygiene` 处理受信任目录中零长度 orphan 与独占锁等范围，不应被当作大模型保留/分布式删除协议。现有 TCA3 rooted GC 和对象资金/repair/successor 义务要原样保留。[storage hygiene](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5062087888e095631bcf48bd84d299dbfef5f3e9/codex-rs/hepta-learning-artifacts/src/storage_hygiene.rs#L27-L88) [原对象退休约束](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/version_retention/owner.rs#L134-L182)

## 7. 发布者离线后取得完整模型：严格条件

“网络中各节点的 Cell 集合之并集覆盖模型”是必要的数据布局描述，还不足以证明任何节点能及时取得完整模型。对每个声称保留的版本，必须把模型与环境闭包中的 manifest、权重、tokenizer、配置、router/composition、必要 codec/loader 身份，以及明确纳入的运行时依赖都计入。没有纳入网络 payload 的宿主代码或系统依赖，应单列外部前提，不能算作发布者离线恢复成功的内生部分。

现有完整版本获取在一个原 `NetworkFetchSession` 中聚合所有成员预算、取得 metadata、验证完整 cache；BEP52 release 同样有一个不可复制的 session 和全量 readback。可复用这些聚合预算机制，不应每个 Cell、每次 retry 都获得一个新完整 deadline。[原 session 与聚合预算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/version/network.rs#L175-L312) [release session/readback](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/release.rs#L148-L342)

### 条件性可取得不变量

给定事先承诺的版本集合 R、各版本闭包 C(v)、允许的故障集合 F、原操作资源预算 B，只有在以下前提成立时，才可声称对应的有限可取得性：

对每个 v∈R、每个 o∈C(v)、每个允许故障 f∈F，故障后仍有可定位、可在原 B 内读取并通过该版本原始长度/摘要校验的完整 o；若使用既有 RS(6,4) 配置，则须有足够不同 shard index 的正确数据，不能把同一 index 的多份复制当成新的恢复维度。所有必需目录和身份 pins 本身也必须可取得。

这是一个明确前提的存储命题；声明的 provider ID、签名、付款、domain label 或 DHT 返回值，不单独证明前提已发生，也不保证观察窗口以后永远成立。

[声明与实际观测分界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/placement.rs#L1-L7) [故障域与 distinct shard](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/placement.rs#L19-L84) [恢复观察与身份边界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/recoverability.rs#L1-L155)

### 独立保留者需要的证据

应同时保留：固定完整版本及每对象/每片身份、冷 consumer 的空缓存起点、provider 实际来源、完整取回或明确失败、共享原 deadline、故障注入前后状态，以及 operator/administrator/failure_domain 的独立来源。三个地址、三个 key 或六个目录不是三个独立运营者。已实现的 placement evaluator 明确只分析调用者声明；若 provider-origin 仍由字节回调外部保证，就必须把这个信任边界写在结果中。

原网络接受合同要求至少三个独立管理故障域、至少 72 小时，并区分原 4 秒服务合同与单独 30 秒压力活动，报告实际 p50/p95/p99 与所有失败。该合同仍是未来独立网络资格的条件；本轮没有启动、重放或替代这项活动。[原独立网络接受条件](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/specs/pon/CELL_STORAGE_NETWORK_ACCEPTANCE_V1.md#L143-L153)

## 8. 已执行的固定 profile 能证明什么

| 证据 | 已记录实际结果 | 本次采用的结论 | 不能外推的结论 |
|---|---|---|---|
| typed R0 原唯一软件 protocol | exit 0；9 组/206 assertions；完整 materialize 9 attempts/4 returns；Stem deserialize 2/2；27 inputs unchanged | 在原 NPZ/数组/profile 下，部分切片及完整原 archive 的字节保持与有限拒绝语义 | 无 Stem.step、Owner、网络；deserialize 不是模型任务或训练效果 |
| typed R1 原唯一新比较 | exit 0；6 组/1,400 assertions；36 constructs、1,272 reads、1,258 returns、14 rejects、62 stats、36 closes；34,974 软件 fetch/279,740 B | 同一软件 provider 流假设下的索引读取与缓存/首错/计数有限一致性 | 无 NumPy/model/Owner/network/subprocess/new thread；没有 R1 full materialize 运行 |
| typed R1 metadata 与时序 | m=16/1,024/16,384；24 条原 metadata 记录；9 对时序全部保留 | 非空查找为 O(log m+k) 的分析与有限访问计数相符 | 缓存尾部 64 次读取的比值不是网络 TPS、完整推理吞吐或总体 SLA |
| Chain 历史 composed BT/retention/forward profile | 固定 runtime 031d442d…；30 members/279,627,268 B/95 chunks；损坏后从固定槽恢复并完成两次 forward | 一个历史固定本机组合路径有真实执行报告 | 非当前 660e 的新资格；非独立运营者/WAN；第二次算术答复错误、efficacy false |

来源：[R0/R1 完整有限结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a70b3b9ba73f5038a96cbda0cc4691c3942e6361/tools/hcsn/chain_history_budget_20261229_a053/typed_chunks_v3_finite_r0_indexed_r1/FINITE_RESULTS.md)、[R1 原始计数](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a70b3b9ba73f5038a96cbda0cc4691c3942e6361/tools/hcsn/chain_history_budget_20261229_a053/typed_chunks_v3_finite_r0_indexed_r1/evidence/r1/SUMMARY.json)、[原 metadata 记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a70b3b9ba73f5038a96cbda0cc4691c3942e6361/tools/hcsn/chain_history_budget_20261229_a053/typed_chunks_v3_finite_r0_indexed_r1/evidence/r1/ACTUAL_METADATA_ENTRY_COUNTS.json)、[全部 9 对时序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a70b3b9ba73f5038a96cbda0cc4691c3942e6361/tools/hcsn/chain_history_budget_20261229_a053/typed_chunks_v3_finite_r0_indexed_r1/evidence/r1/RAW_PAIRED_TIMINGS.json)、[历史 composed run](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/evidence/cell-bt-owner-convergence-20261112/README.md)。本轮读的是这些已保存源和结果，未重新执行，也未独立重取历史所有大型日志。

R1 的新增索引在 constructor 中需要 O(M) 工作和引用存储；m=16,384 的三对 constructor 中位数从 81.836581 ms 升到 86.970389 ms，增加 6.27%。三对 cached-tail batch 的 R0/R1 比值为 118.96–308.95，但受测 archive 最大仅 262,900 B，且用 8 B chunks 隔离 metadata 费用。至少三对 constructor 变慢的样本保留，不应删掉。

[完整时序及限制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a70b3b9ba73f5038a96cbda0cc4691c3942e6361/tools/hcsn/chain_history_budget_20261229_a053/typed_chunks_v3_finite_r0_indexed_r1/FINITE_RESULTS.md) [条件性等价与复杂度](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a70b3b9ba73f5038a96cbda0cc4691c3942e6361/tools/hcsn/chain_history_budget_20261229_a053/typed_chunks_v3_finite_r0_indexed_r1/INDEX_CORRECTNESS.md)

整体改善取决于 metadata 查询原先占比、请求复用次数、构建差额、真实 provider 读取、验证、复制、解码和设备传输。即使索引选择显著加速，慢的网络或全量解码仍可能决定服务率。reader 的 cache cap 只计被保留 immutable body，不覆盖 Python index、manifest、返回 copy、transport buffer、解码 tensor 或设备 staging 的总 RSS。不能把软件字节数除以 supervisor 秒数命名为网络吞吐。

[reader 费用边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a70b3b9ba73f5038a96cbda0cc4691c3942e6361/tools/hcsn/chain_history_budget_20261229_a053/typed_chunks_v3_finite_r0_indexed_r1/candidate/reader_v3.py#L42-L71) [条件性整体成本与未测项目](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a70b3b9ba73f5038a96cbda0cc4691c3942e6361/tools/hcsn/chain_history_budget_20261229_a053/typed_chunks_v3_finite_r0_indexed_r1/FINITE_RESULTS.md)

历史 composed run 还必须保留原限制：六个 shard slot 位于同一宿主；publisher/source/BT cache 的移除及部分槽覆盖是该本机故障模型；独立固定的宿主 runtime 源文件没有全部进入 BT payload；原报告的 CTS1 外层 Owner pin 与传输计划分开，durable CURRENT/执行授权不是字节选择本身提供；发展用资金 key 不等于真实商业 custody；被覆盖 arena 的 readback 失败不能写成所有保留存储健康。

[完整历史边界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/evidence/cell-bt-owner-convergence-20261112/README.md) [handoff 是数据绑定](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/host_handoff.rs#L156-L225)

## 9. 可实施的最小接口变化

以下均为本次**待实现设计**，没有代码部署或测试通过。用户已授权持续推进；本次独立审阅任务限定为源码和设计工作。优先扩展现有原 Owner 的明确输入和生命周期，不更换既有 CURRENT、资金或 operation authority。

| 最小接口 | 必须携带/检查的内容 | 具体接入位置与保留边界 |
|---|---|---|
| Owner 认可的 release binding | Artifact identity、registry/current frontier、generation；TCV 与 model/environment closure；使用 CTS 的 profile 才携带适用 CTS/TMA；typed manifest 与源 NPZ identity；原 loader/numeric/state compatibility；原 operation 和预算 | 由已有 Artifact/Cell bundle Owner 验证构造不透明值；不能由远端 provider 自行提供一组 digest 就取得该值 |
| 固定 NPZ 到传输块的 adapter | 一份原 NPZ 为 TCM payload，typed manifest 为已声明元数据；从原 NPZ envelope 推导 typed scalar 区间覆盖的 TCM blocks，先校验传输块，再校验 typed chunk | 保留 TCM/TCV 线格式与各自 cap；一个 session 计总 I/O，保留原错序/拒绝/未知状态；不将 100,000 logical chunks 展开成 TCD files |
| 一个明确的 NPZ loader profile | 完整 typed manifest/NPZ identity、支持 dtype/shape/metadata 契约、模型对象构造资源上限、独立可验证的完整 artifact binding | 首版可先 materialize 到受 Owner 控制的稳定 File，再进入新专用 profile；不扩大现有 16 KiB head cap，不给 tabular/safetensors decoder 喂 NPZ |
| 原 Owner 持有的 ReleaseUseGuard | 固定 release/generation、任务/scope、保留根、未来 lazy-read 闭包、实际存活/完成状态；重启/未知交接记录 | acquire 先于读；新选择完成后释放旧；异步/设备未结束不提前释放；登记须落到原 retention owner 能看见的保护根 |
| 可观测 custody readback | 原版本与完整对象表、真实 cold retrieval、实际 provider-origin、独立域来源、所有失败、deadline 与费用、各 shard index | 复用既有 placement/recovery 结构，但把声明与实际 byte observation 分开；结果带观察窗口与原失败分母，不伪装永久证明 |

这里的 NPZ adapter 有意区分逻辑切片与传输块。一个小 typed chunk 可能跨越两个较大 TCM blocks；同一 TCM block 也可能供多个数组片段使用。映射必须由已经固定的原 NPZ offset 与 header 长度得出，禁止按 provider 返回的 offsets 拼接；一个逻辑块下载放大多少、是否保留 verified 前缀和缓存，须进入原预算及可观测指标。typed reader 的 provider 返回后才核 body；所以网络接收前的分配上限必须在 adapter/transport 内落实，而不能依赖收到完整 bytes 后才检查长度。

[原 NPZ offsets/envelope](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a70b3b9ba73f5038a96cbda0cc4691c3942e6361/tools/hcsn/chain_history_budget_20261229_a053/typed_chunks_v3_finite_r0_indexed_r1/candidate/publisher_v3.py#L33-L72) [provider 返回后的核验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a70b3b9ba73f5038a96cbda0cc4691c3942e6361/tools/hcsn/chain_history_budget_20261229_a053/typed_chunks_v3_finite_r0_indexed_r1/candidate/reader_v3.py#L94-L115) [传输块 coverage](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/manifest.rs#L90-L108)

首版完整 materialize 接线的收益是能沿现有稳定 File capability 与完整 artifact 校验建立最小可审闭包；代价是尚不提供按需大模型低内存加载。第二阶段若要真正 lazy tensor/Cell 加载，须显式定义稳定读取源、use guard、预取/取消、缓存与设备完成契约，不能把首版 materialize 的通过声明为 lazy load 已完成。需要量化/其他 dtype 时应另立兼容 profile 和新证据，原 v1 profile 不静默扩展。

## 10. 必须保持的条件性不变量

| 不变量 | 明确前提与可观察约束 | 失败时应保持的状态 |
|---|---|---|
| 单版本组合 | 每次 use 的所有依赖属于同一 Owner 认可的 release closure；显式共享 base 经过原兼容检查；包括 tokenizer、环境、composition 与状态策略 | 不发布新的选中状态，不采用“最好能拿到”的历史混合物 |
| 身份与权限分离 | bytes/length/hash/admission 只证明既有内容条件；每次真正使用仍核 Owner/current/eligible | 视图获取失败按现有逻辑关闭，不回退旧已验证视图 |
| 读取和 GC 协调 | live/pending/unknown/restart/successor roots 的闭包在同一一致 writer cut 内纳入回收判断；延迟读先有保护 | unknown 保留原根；不以错误/超时推断可删 |
| 发布者离线恢复 | R 中每版本每对象在允许故障后均有原预算内可取得的完整体或足够不同正确 shard；metadata/bootstrap 同样有来源 | 任一缺失即整体不合格，保留全部失败与缓存状态 |
| 资源不重置 | 同一 operation 的 metadata/chunk/read/retry/repair 使用原聚合 bytes、deadline、attempts、内存预算 | 不给每块或每次失败新额度；失败仍计成本 |
| 稳定内容源 | File/stream 属于 Owner 认可的原内容身份；读取中换代/替换不可把已检查前缀和新后缀组合 | 返回失败，保留原句柄/证据，按原生命周期回收 |
| 状态迁移显式 | old/new bundle、mutable optimizer/hidden state、cutover 规则均核定；物理共享 bytes 不隐含状态兼容 | 不把旧状态默认装进新 generation |
| 观察窗口有限 | provider 独立性有来源，readback 是固定时间/故障/预算下的实际观测；模型质量单独评价 | 不将静态 placement、签名或一次下载升级为永久 availability 或训练有效性 |

这些是不变量设计与失效条件，不是已完成实现的形式证明。本轮没有为现有协议添加新的密码学假设，也没有将有限软件结果升级为拜占庭共识、生产容量或全系统抗量子资格。

## 11. 闭合所需的最小工程序列

以下列出下一步可审的接口与验证目标；已有 UNKNOWN、原任务身份与自动审查拒绝边界仍需遵守。原 31 项矩阵及其闭合条件保持不变。

| 次序 | 可审交付 | 充分的局部闭合条件 | 必须保留的反例 |
|---|---|---|---|
| 1. 固定 release binding | 现有 Owner → TCV/typed/loader 的唯一构造入口、完整字段映射与能力边界 | 普通 caller 真正提供该不透明值，所有下游读取只能使用同一绑定 | 相同权重但不同 tokenizer/environment/generation；错误 dtype/profile；未授权 provider pins |
| 2. 格式与原预算 adapter | 原 NPZ→TCM 范围映射、聚合预算和稳定 File 的最小代码 | 原数据 byte-identical；跨传输边界的切片与完整 archive 均有明确实际结果；错误不输出部分模型 | 截断/超长/错块/错序、跨边界、manifest 更换、累计超预算、首次失败前缀 |
| 3. 普通 loader 最终使用 | 普通运行入口中的新显式 profile、Owner 当前核验与完整调用日志 | 实际 caller→load→use 路线可追踪；同一 generation/compatibility；原失败全部保留 | CURRENT 变化、撤销、读中变更、关闭后使用、state cutover 不兼容 |
| 4. 使用引用与 GC | 原 owner/retention 生命周期的持久保护与 reconcile 合同 | 活动/未知/重启需要的闭包不会被原 GC 提前删除；最终真实完成后按原义务退休 | 取消/异常/异步未结束、掉电、部分切换、过期未退、共享 object 多根 |
| 5. 独立网络可取得性 | 原完整版本集合、真实独立域与 publisher-offline cold-consumer 计划 | 满足原 PN5 的独立域/观察窗口/服务与压力分离，完整对象均真实取得或明确失败 | 同宿主伪多域、失去 bootstrap、manifest 未保留、重复 shard index、失败样本剔除 |
| 6. 有效吞吐 | 普通端到端分阶段账本，含启动、下载、校验、解码、设备传输、并发/淘汰与任务结果 | 真实固定 workload 的 p50/p95/p99、失败率、有效模型工作量与资源峰值；原预算不变 | 只报 warmed metadata speedup、忽略 constructor/RSS/下载放大、切换后质量退化 |

普通分发/公共发现主要关联既有 B23，工程准入涉及 B03；活动 Cell 采用属于既有 B18。这里按能力说明依赖，不重编号、不合并这些项，也不将任一项局部证据替代其他项的闭合条件。

## 12. 文档与源码差异的精确纠正

| 文档文字 | 固定源码实际状态 | 本次处理 |
|---|---|---|
| CELL_STORAGE_NETWORK_ACCEPTANCE_V1 仍写 TCV custody 尚未形成完整持久原子 owner of R | TCA3 已有 complete-version catalog、Pending/Active/expired-unretired、rooted retire 与普通 Node/M12 retain/repair/retire | 文档不能用来证明这些实现缺席；跨 Owner 非原子及普通 Hepta/独立网络资格仍是单独边界 |
| CELL_BEP52_PEER_V1 仍将 DHT 描述为 one-hop，且说不是 iterative implementation | `dht/lookup.rs` 已有最多 8 queries、XOR 排序、候选去重和原 session 累计预算的 IPv4 多跳查询 | 应表述为“有界多跳 query client 已实现”；没有据此声称持久 routing、announce、返回 peer 自动 dial 或公共网络资格 |
| typed ENGINEERING_GATES.md 是准备阶段状态 | 同一文件明确标注 pre-publication checkpoint；本轮的输入是已发布固定 a70b3b9b | 不把该历史“未发布/未 formatter”文字当成本轮仍未发布的事实；后续发布/formatter receipts 是独立证据 |

[旧接受规范](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/specs/pon/CELL_STORAGE_NETWORK_ACCEPTANCE_V1.md#L24-L34) [当前 TCA3 源码](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/version_retention.rs) [当前普通 Node 接线](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-pon-node/src/store/storage_service/version.rs) [旧 DHT 描述](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/specs/pon/CELL_BEP52_PEER_V1.md#L153-L186) [当前多跳源码](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/bep52_peer/dht/lookup.rs) [明确的历史准备范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a70b3b9ba73f5038a96cbda0cc4691c3942e6361/tools/hcsn/chain_history_budget_20261229_a053/typed_chunks_v3_finite_r0_indexed_r1/ENGINEERING_GATES.md)。

## 13. 状态与禁用外推

原审阅仅增加只读报告与完整源保存。本目录发布其文档投影，没有发布对应运行时实现；没有旧资格重跑、模型运行、Owner/Lease 并发修改、网络节点实验、原 V95 gate 或新的密码学研究。保留所有先前已知失败和 UNKNOWN 的原身份；本报告不尝试重新解释其执行状态。

五项标志继续为 false：cryptographic_acceptance、historical_corpus_qualified、production_activation、public_projection_substitutes_original、whole_chain_pq_qualified。typed R0/R1 的有限实际证据保持原状态；普通接入、独立网络可取得和生产资格都没有被本次源码推导提升。

