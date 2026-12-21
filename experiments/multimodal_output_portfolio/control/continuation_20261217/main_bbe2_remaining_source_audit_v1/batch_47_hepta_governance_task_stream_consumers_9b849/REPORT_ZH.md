# B47：治理、真实任务流与 UI 消费者全文审计

## 结论与证据边界

本批仍固定在 `9b849ab60cb26677831b3fcac409317093e9585e`，tree `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。50 个源码文件、620,767 字节、17,077 行全部完成静态语义阅读。实际显示 116 条：113 条完整，b47r070、b47r071、b47r072 的原工具输出截断，永久保持零信用；b47r114、b47r115、b47r116 分别以相同原 blob、相同范围和相同字节补足。另读两个 app-server 文件的五段消费者上下文，不增加任何全文路径信用。SOURCE_READ_NOTES.json 为逐文件结论，COMPLETE_READ_LEDGER.json 保留真实显示与拒绝记录，原暂停快照不覆盖。

固定树作者候选并集由 B46 的 2293 变为 2343。ROOT 正式验收仍是 B36：固定 9b849 为 1793，DD25 快照为 1795。B37–B47 的候选路径尚未借本报告成为正式验收。12636 个固定树 blob 中仍有 10293 个路径不在作者全文候选并集；全仓审计没有完成。25 个继承分类未决项继续保留原路径事实，按类剩余量不声称精确。本批 38 个普通实现、12 个测试或测试支持源码；六个原 note 的 test_candidate 标签仅在最终清单中规范为同义分类，旧快照保持原字。

DD25_TRANSFER.json 复用已冻结四文件树差异证明，排除全部四个旧 prompt blob、纳入已独立接受的四个 DD25 新 blob。此时两个作者候选集合均为 2343，并非固定数字机械加二。当前 main 的 ROOT 正常观察仍为 7e6060e2290d126527565933ba74a50836990ed0；本批没有向该树迁移信用。所有新文件目前为正常 Git 不可变对象，尚未本地物化。没有执行项目、测试、H、native、模型或科学计算，没有修改源码工作树或 Git refs。

## F47-01：只读 evidence 处理器把初次打开失败永久缓存

`codex-rs/app-server/src/hepta_evidence_processor.rs`，blob `ae67d73220708f454a0ecb7d4a7a0071ce73bfe3`，29 行的缓存类型为 `OnceCell<Result<Arc<HeptaEvidenceStore>, Arc<str>>>`。82–101 行通过 `get_or_init` 打开既存只读 store，再克隆已缓存的 Result。首次打开返回 Err 时，Err 同样完成 OnceCell 的初始化；后续显式请求不再尝试打开。因此，第一次诊断请求早于合法 owner 建库时，同一处理器即使随后具备正常既存 store，仍持续返回内部不可用错误。

这条结论沿真实持有关系核实，而非假定处理器永远存活：MessageProcessor 持有单个 evidence processor（`message_processor.rs` blob `88b1af7ee68e5a34d315f5d45ded33d8144d5fb7`，160–187、479–484、606–629、1216–1225），app-server 主循环共享长期 Arc<MessageProcessor>（`lib.rs` blob `fd5689c81aab05c32f747d0cb2e5c0c19d111b43`，1157–1211）。正常治理线程 owner 的开库路径在 `ext/hepta-governance/src/install.rs` blob `0da31484b586464a9718b74c27b5aad46be9e779`，30–55。诊断路径仍必须只读、不代替 owner 建库。

现有 225–246 行测试创建缺失 store 的处理器并验证只读失败后将它丢弃；249–294 行则先创建 store，再创建另一处理器读空汇总。这两项没有覆盖同一实例由首次不可用转到合法 store 已存在的正常恢复。

最小修复是只缓存成功的 `Arc<HeptaEvidenceStore>`，用 `get_or_try_init` 保留失败返回且允许下一次显式请求再打开。现有 method/feature 检查、参数校验、只读 API、错误文本、owner 建库职责及 UNKNOWN 状态均不变。不要增设后台轮询，不要把诊断接口改成可写开库。FUNCTIONAL_FOLLOWUPS_ZH.md 固定正常生命周期回归和原门禁；这里尚无 Rust 编译或测试通过证据。

## 已有真实接线及其数值能力边界

### 治理 extension 确实进入工具和 provider 生命周期

`install.rs` 72–185 行把同一治理扩展注册到 thread lifecycle、tool policy、model provider policy。admission.rs、authorization.rs、state.rs、terminal.rs 的完整实现说明：当前 attempt 先取得 durable admission，精确 owner 才可授权，终态 receipt 也须匹配同一责任。只读观察不授予重新派发权限。provider_policy.rs 的 begin_provider 和 provider_lease.rs 的 finish 把真实 provider 请求与终态映射为 durable evidence；Exact replay、Pending、Completed、Indeterminate 的区别保留，不能用一个 UI 或请求 id 代替正常恢复资格。

这里的 bootstrap policy 明确生成 NotEvaluated；固定身份和完整性摘要不是 NDU、风险算法或模型质量评价。provider/model 名称是 wire 身份字段，不是权重加载器。provider 的 lease 在 finish 被显式消费，也不能单凭类型存在就断言 Drop 会完成任何外部任务。

### 终态 observation 只保留受限元数据

`terminal_observation.rs` blob `9f24bbaadc3a5e0510c7b0ab24a136d730543b8a` 全 268 行：观察只在本次实际插入 receipt、同值读回和精确 owner 条件下产生，保留 receipt、bounded projection 摘要与字节数。它是 memory-only 单槽，authority 永为 DenyAll，不保留 raw result bytes，不产生 dataset 或训练权限。故它提供可关联的控制面证据，但当前不能直接成为用户所需多模态 encoder 的原始输入或训练样本消费者。后续训练桥应另立内容、授权、来源与数值数据合同，不能改写这一层的 authority 来获得接线。

### SessionTask 执行的是实际 provider 会话流

`core/src/tasks/mod.rs` blob `49522d88b0b2e1592768835a07fffb6acf8d65f9` 的 4432 行已完整读完，包括 admission、start witness、真实 spawn、finish/abort、watchdog、pending input 和恢复。精确 Arc、generation、durable history 和 dispatch 资格用于控制谁负责终结及何时可以接续；取消请求或等待超时不会直接消除 owner fence。

`tasks/regular.rs` blob `a9c7225095f4109d6d8af01279475fe840ae816e`，127–147 行实际调用 `session::turn::run_turn`，传入会话输入、恢复 authority、persistence baseline 和 cancellation。`stream_events_utils.rs` blob `53afbf1d7eab67b01b97762e6fcfe9ab8568e780` 把 provider ResponseItem 变成可见 TurnItem、工具输入和原会话 history；贡献者修改后的可见文本决定 mailbox 处理。这是已存在的推理事件消费者，但本批这些路径没有载入当前 Python 模型的数值 checkpoint，没有调用递归 NDU/adjoint 或四输出 codec，也没有 encoder 参数更新。

ReviewTask 调用受限 provider 审阅子会话并解析结构化 review；CompactTask 分派上下文压缩；UserShellTask 执行用户明确发起的普通 shell 请求。它们各自真实存在，不应将 task/quality/recovery 的一般名称映射成新多模态 NDU 后端。CompactTask 对非 TurnAborted 错误在此层不再传播，但是否由被调用压缩模块已完整记录仍需原消费者链，不作为本批确认缺陷。

### UI 协议与冷恢复尚不等于模型初值或 checkpoint

`apps/hepta-ui-shared/chat_transport.rs` blob `05bd5e8f1ed33ba98d1c0eaddea0157e72a8fc6a` 全 290 行，七种 command 的 Send/Reconcile 输入为 text:String，timeline 是 sender/body；没有四模态数据、共享头数值、joint quality 或递归 NDU 字段。chat.rs 负责草稿、room/page epoch 和最多 200 条展示消息。UI controller/ledger/recovery/scheduler 管理原 operation 的提交、查询和 bounded metadata 恢复，Indeterminate 保留到匹配原身份的正常终态观察；它不重派科学任务，更不恢复数值权重。

`canonical.rs` 的 Encoder 是 JSON serializer，核 safe integers、NFC 与 canonical 字节；不是神经 encoder。`client_metadata.rs` 的六个测试消费 mock provider，所谓冷 resume 来自 fake parented rollout 的会话 history，验证 lineage/metadata，而非神经权重保存和冷加载。request_user_input 的两个测试验证用户问答工具 roundtrip，同样不是训练数据入口或 NDU 质量回归。

## 与原研究目标的关系

本批没有否认研究分支中已存在的四输出生成：此前实际 Python 树每叶保留文字、声音、图片、视频四个输出，使用 joint mean/min 评分并最多两次 refine；也没有把旧固定 law 的 upper 当作 fullθ 的全局证书。新证据把剩余产品接线更准确地定位到内容通道、数值执行接口、原预算与输入充分状态、递归 NDU/gradient、训练消费者和权重冷加载，而不是把这些缺口概括成“完全没有多输出”。具体接口边界见 GOAL_GOVERNANCE_FORWARD_BOUNDARY_ZH.md。

后续 B48 已固定 50 个未读路径、316033 字节，覆盖实际 multi-agent 工具、extension capability/contributor 与测试、UI web host transport/lifecycle/recovery。只固定菜单不会获得全文信用。普通修复由 ROOT 审阅和运行原 just 门后再判断关闭；本批全仓 coverage、项目能力和科学结果仍是三个不同结论。
