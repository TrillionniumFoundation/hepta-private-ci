# main87cd 最小 ridge 移植：八个底层路径独立静审

## 结论与资格

本轮只读比较 main `87cd498314ee649c5f29b88f6414aecad939e541` 与 C73 树 `ce11cfc0fa46c9d997969c9e2a14ae081cfb6aa1`、待组合 f8e9 原候选的八个底层路径。八份 C73 与原候选字节全部相同。独立保存三方 24 份源、8 份精确 diff 及完整 SHA256 / Git blob / 字节数，见 [READ_SOURCES.json](READ_SOURCES.json)。该 byte-only 复制核验实际 job `1a29ea50886-d253-b9cf` exit 0；这不是 Rust 测试。

按作者当前 138 路径候选选择，未发现这八路径中的新增阻断。应保留 ridge / payload / fixed-anchor / learned-abstain 接线；应完全保留 main 的 inverted-bounds 检查及两项测试，排除无关 context_filter 模块和导出。本报告不把原 C73、原部分 65 PASS 或静态 124 用例名册当作 main-port 编译或功能通过。

## 逐路径最小必要性

| 路径（均在 codex-rs/） | 必要改动与直接消费者 | 可排除 / 原行为边界 |
|---|---|---|
| hepta-neuron/src/cell_head.rs | 抽出 crate-private `canonical_cell_head_bytes_v1`；新 `head_payload.rs::encode_cell_head_payload_v1` 直接调用。原 digest 函数对同一原字计算摘要，保留原编码字段及次序。 | 不需改 Q24 数值、head 宽度、generation 或原推理。不是新权限入口。 |
| hepta-neuron/src/cell_update.rs | 默认 `prepared_definition_digest()->None` 与 propose 前 `Some` 不等时拒绝必须一起保留。实际 `CellHeadRidgeLearnerV1` 返回构造时 definition digest；否则可把已准备的数值输入带入不同语义 definition。 | 默认 None 保持旧实现无该声明的行为；不能把 None 当来源已准入。该检查不替代原 owner 前后 snapshot、frontier、epoch、budget、changed-mask 或 DENY_ALL 检查。 |
| hepta-neuron/src/head_learning_contract.rs | `snapshot_binding()->(Digest32,u64)` 绑定 contract、排序成员及完整 i128 Gram/RHS。实际 rows/continuation/fixed-state/cold restore/detached g3/g4 以及两数值 adapter 都使用它。 | 必须保留 member identities，不能简化为只绑定 moments：相同矩而不同成员是已设计的负例。原 from_rows / merge_exact / merge_permuted 数值域与去重规则不变。 |
| hepta-neuron/src/lib.rs | 保留 cell_ridge_update、head_payload、head_ridge、fixed_anchor_readout、fixed_anchor_readout_g4 的模块和公开类型/函数；它们组成实际 Agentd/Intelligence 导入闭包。 | `context_filter` 声明及五个 TwoCell 导出不参与本条 owner/ridge 路径，可一起排除对应源/测试/孤立 example。作者 after/lib.rs 已如此处理，SHA `c7e45be617c2cee5124f7809a67db15276ea31999c8b26303f062c7e5503f84e`。 |
| hepta-learning-ledger/src/production.rs | 新 getter `LedgerWriter::binding_digest` 返回现有 durable 或 segmented backend binding。实际 `shared_ridge_parent.rs::...current` 据此绑定 ledger 域，防止只比较同内容事件而跨物理逻辑域迁移。 | getter 只暴露已有身份，不赋权限、不写账本。构造器仍先核 ledger/witness binding 和 frontier。不能以路径、对象地址或该 digest 单独替代当前 trust/source 准入。 |
| hepta-plasticity/src/parameter_mutation_policy_v1.rs | 本条移植不需要任何新 hunk：旧研究候选只有删除 main 的 bounds 修复及测试。 | **全部排除此差异，保留 main 原字。** `lower_bound>upper_bound` 必须在 escape 检查前拒绝；保留 inside/outside-policy 两测试。没有理由为 ridge 移植回退这个防御检查。 |
| hepta-intelligence/src/neuron_runtime.rs | 唯一差异 `#[cfg(test)] pub(crate) mod tests`，供新增 cell_ridge_artifact_tests 使用原 native/config fixture。其配套 neutron_runtime_tests 的两个 helper 同样仅 crate 可见。 | 这不是运行时语义改动，也不是 Agentd 依赖的生产编译所必需；若保留新 Intelligence 库测试则保留这三处可见性变更即可。不要宣传为新的 runtime authority。 |
| hepta-intelligence/src/cell_circuit_route.rs | 显式 `with_learned_abstain`、Option index、winner 到真实 child 的删位映射、learned_abstain getter 构成完整最小增量。Agentd shared_ridge_circuit 真实调用此构造器。 | 不能只去掉新增 stop 并在 fixture 凑 dummy child；完整 Decision/profile 含 abstain，真实停止必须没有 ExitSuccess child。原 new/greedy 仍走 build 的 None 分支，原候选集合/策略编码、first-max tie break 与 margin 保持。 |

这里的“必要”按实际准备移植的完整 ridge / Circuit / owner 测试闭包判断。若未来另立更窄、完全不含 Circuit 的产品切片，可以连同其消费者与测试明确另选范围；不能在当前完整用例合同下仅删底层被调用 API 再声称保持 124 项资格。

## 关键语义核对

### 精确数值快照

HeadStatistics 私有构造维度仍为 feature_width 1..64、action 数 1..16、至多 65,536 个唯一成员。Gram 65×65、RHS 至多 16×65，序列化 i128 固定 16 字节；快照长度在此固定域内有界，当前新增 u64 byte_count 不会因允许的对象发生溢出。原行积累界仍 ±2^70，merge 先检查 contract、成员不交叠与容量，再在克隆对象 checked_add；新增方法不放宽这些域。

快照 identity 不是 ReplayGrant、teacher truth、实际安装、收益或导出权限。真实 source closure 与 cold owner 重读必须继续存在；本次仅确认该基础绑定是它们需要的精确输入边界。

### 既有 Ledger owner

完整阅读 production.rs 中 backend binding 分派和 LedgerWriter::new 前置：durable/segmented 各自返回既有 binding；new 检查 witness 的同 binding 并验证 frontier。新增 public getter 返回此字段而不改变 owner 构造、append 或 trust rotation。相同 signed 内容不能自动推出相同 Ledger 域；相反，单个 binding getter 也不取代其他当前域字段。

### 旧路由与显式 learned stop

完整阅读新 cell_circuit_route.rs。None 分支把 admitted winning action 原样映射到 child，旧 build 的域标识和编码原字不变。Some(k) 分支将 k 映射为无 child 的 abstain；大于 k 的 action 下移一位。构造器要求 branches+1 等于 router action_width、k 在域内，且 edge/cell 唯一与子模型 encoder/generation/width 一致。由此实际 selected index 有界。uncertainty 或 margin 不足仍停止但不被标为 learned-abstain。

新枚举变体 InvalidAbstainIndex 是 Rust 源兼容性上的新增分支，外部 exhaustive match 的 consumer 应由实际编译门槛核；这里未运行全依赖编译，不能把源码静审扩写为全部外部 ABI/消费方已通过。

## 实际读取与未做事项

完整读取八份差异；完整读取 candidate 的 cell_update、head_learning_contract、cell_circuit_route；读取 head_payload 直接编码消费者、LedgerBackend / LedgerWriter 构造到 getter 完整段、实际跨模块调用定位和 neuron_runtime 测试 helper 差异。各三方原字均独立封存、计算身份；这不等于把 production.rs 其余千行再次全审。

上下文原件保存于 READ_CONTEXT.json，包含实际工具返回的源码定位与 file pins；after/lib.rs 是作者移植候选的只读副本。主移植目录、publisher、Git index 和原证据均未修改。0 Cargo、0 模型、0 数值求解、0 CI。本报告仅给必要 hunk 与静态兼容边界，最终功能资格留给固定完整移植树的正常门槛。
