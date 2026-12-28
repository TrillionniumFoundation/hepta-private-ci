# 严格 SourceSet 与真实 ModelUpdate consumer：组合原生资格

## 已闭合的具体切片

本阶段把已存在的严格 SourceSet durable owner 接到 Agentd 的真实 AuthorityLeaseVerifier、私有一次性 token 和实际 consumer closure。新 profile 的数值拟合及 durable completion 都发生在真实 ModelUpdate consumer 内，不能用旧 raw profile、调用者伪造的 admission readback 或旧预算/旧 grant cover 的 lease 替代。

新组合版本已实际完成 **strict 5/5、raw 9/9、Neuron 428/428** 三道门，均 0 failure/error/skip、retries 0。最后 scoped fix 与 formatter 完成后，全部 **47 个覆盖文件（40 Rust + 7 份原冻结资格文档）** 的 SHA256/模式仍与三次 passing input 完全相同。最终后没有重跑测试。旧组件的单独资格没有被继承为新组合资格。

这闭合的是严格有限动作数值更新到 ModelUpdate consumer 的一个具体接口缺口。source permission 仍由明确的 owner fixture 实现；没有宣称 production Memory 训练授权、真实用户效益、CellAction runtime adoption、FinalUse、链上奖励或新 foundation model 已闭合。

## 精确来源与树身份

| 身份 | 固定值与意义 |
|---|---|
| 权威代码基线 | commit `61361a05ab7e5f57e301d2472ac258a83ff66c62` |
| 相同基线完整树 | `56200b8084bbf7c3db77c147102a39553fc69ccb`，11,779 个 tracked entries |
| 原生恢复 clone 的本地 commit | `80f312f6a7861fb322c48a112d1450eaa3b7c8f0`；树等于上行，commit 不冒充权威 commit |
| 原 Stage4 实际测试输入树 | `bee3a0bb3f8f9635eccdf076f7e69b9052b69211`，24 Rust + 7 份冻结文档 |
| 已发布 Stage4 | commit `164d23c1f69457b19e5d3bb6be9fdb4d4ed818b6` / tree `75376f78d2ef3091a9af40c1901f8066a8cdd141`，额外出版证据不混入测试输入身份 |
| 原 Agentd Stage5 实际测试输入树 | `f8bd0189fb2e434fc64ff98a50123b07450ff57f`，13 Rust 覆盖 |
| 已发布 Stage5 | commit `266e3644dc02f13bfdf39193f2b6f9666780c788` / tree `8eef45e88a9d909b04198aadab1bd15102257f61` |
| 本组合 formatter 前完整树 | `0c20a0cd29042bb42911f99ea8651bcf8c034b0c` |
| 本组合实际通过并最终保留的完整树 | `1df6789f93b8aa5dcb50d927bfa5b41526a350b4`，11,809 个 tracked entries |
| 最终结果原件 | `evidence/final.json`，SHA256 `840a345ce6fd6771aa819103b5561f74917b3b692b47b072f76d190f86f7f7d0` |

本阶段完整 tree 是可重建的 native candidate identity；不是已经发表的 GitHub commit。后续增加本报告或证据分片会改变出版树，必须另报 publication commit/tree，并保持代码与本表逐文件身份一致。

47 项完整映射位于 final.json 与 ready/final.tree.json。输入 packet、完整 tracked inventory gzip、最终 source copies 和所有 gates 原件一并保留。Stage4 的源 tree 必须包括它当时冻结的 7 份文档；先前只覆 24 Rust 的组合 identity guard 曾正确拒绝不匹配，未据此启动测试，也没有忽略 guard。

## 新代码及实际绑定

独立新增三源，外加 Agentd lib 的精确三行导出/模块接线；未改旧 raw 模块语义。

| 最终新源 | SHA256 |
|---|---|
| codex-rs/hepta-agentd/src/cell_head_source_set_model_update_lease.rs | 69dad06a98907a4ad7505a90622d13808b409790e505fbd665b55275c2d3a606 |
| codex-rs/hepta-agentd/tests/cell_head_source_set_model_update_owner.rs | ff30b1616a3c6e186103d3767a4947fb9ac652da895383d505a770622a2ff419 |
| codex-rs/hepta-agentd/tests/support/cell_head_source_set_model_update.rs | ea561a09ec056860b3ac7de6c142adc1d44ef42f825f426d77bc8deddb2a5944 |
| codex-rs/hepta-agentd/src/lib.rs，完整组合后 | a37328971a3b8f40e5ce805a0b6078a7d2caaea81e94afd51653232469cc2f8b |

Contracts getter 的完整实测源 SHA256 为 `970c90c5a86c801211f170e0749b5b064c47e9a97580ff17a3cb33163a8e0fb8`。它保留原 token 私有字段、线性消费与 owner 绑定。

新公开接口为 `CellHeadSourceSetModelUpdateLeaseV1` 和 `cell_head_source_set_model_update_binding_v1`。operation 为：

```text
cell.head.fit.budgeted-strict-source-set.action-only.v1
```

destination 为 `hepta.neuron.cell-head-source-set-training`。它与 raw operation、材料编码和 observation domain 分开，没有把旧 lease 的解释域扩成统计输入。

binding 仅从实际私有 Preview/Use 取得。scope 绑定 profile、owner/attempt identity、scope/parent/artifact/head/encoder、source profile/width/candidate IDs、base/dataset/frontier/credit/mask、数值与 solver 预算、retention/regularization/delta 限制、owner 材料与 frame 预算、完整材料 hash/length，以及完整 canonical grant 列表的 owner/authorization/frozen frontier/row kind/row ID/context。payload 绑定完整 private use digest。公开字符串摘要本身不是 authorizer。

adapter 使用 `token.lease()` 的同一 verifier snapshot 生成 admission observation，再通过真实 `with_verified_use` 把 Neuron consume callback 包在 consumer 中。未额外进行有竞态的第二次 lease read，也没有用缓存 readback 代替最后消费入口。Neuron owner 的原 propose、journal admit/completion 与 UNKNOWN 规则仍由该 callback 实际执行。

## 鉴别性测试内容

新 5 项 integration test 不是 5 个独立模型实验。它们使用真实 private SharedEncoder、严格 SourceSet fitter、原 journal/storage 与 Contracts lease consumer，source policy/time/frontier 则明确是测试夹具。

1. `strict_fit_uses_cold_model_owner_and_preserves_exact_completed_artifact`：冷 model owner 签发的原始 use 进入实际 fit；完成 artifact 在精确冷读中保持一致。
2. `changed_model_authority_never_fits_and_cold_unknown_never_remints`：到期、最终 ConsumerEntry 时钟变化、撤销、revision/epoch 改变不能进入未授权数值工作；同 ID/revision 新 epoch 即使进入新 consumer，原 journal observation 也在拟合前拒绝；UNKNOWN 不重新 mint 原拟合。
3. `full_material_grants_cover_parent_and_every_budget_refuse_the_previous_lease`：22 类单点 mutation 要求旧 model lease 拒绝。包括 parent、实际 source/feature/label、training/retention membership、grant frontier/identity/cover/coauthor、材料/frame 两 owner 预算、dataset/steps/elapsed/working、solver payload/work、retention error/output、ridge 和 parameter delta。
4. `raw_or_other_operation_and_forged_readback_cannot_authorize_strict_fit`：旧 raw 或其他 operation、伪造 public admission readback 都不能替代 strict consumer token。
5. `strict_completion_is_inside_actual_consumer_and_survives_later_revocation`：实际 witness CAS 中检查 consumer active；进入后发生的真实 lease revoke 仍按原语义允许已经获准的 original attempt 持久完成。

grant-cover / missing-coauthor 反例保持数值材料本身完整且可拟合，因此不会用“不再满足 SourceSet 数值形状”掩盖 model lease 未绑定的问题。三 grant / 两 context 的夹具也避免把 context 与 grant identity 等同。一个 grant 可覆盖多 context；一个 context 可有多个 grant。

旧 raw 9 项覆盖现有 lease、实际进程退出、UNKNOWN/原结果、材料预算和 public readback 攻击边界。Neuron 428 项回归完整覆盖本组合引入的原 durable/shared physical core 与 strict 数值路径；计数包含进程 helper 等既有测试入口，不能把 428 解释为 428 个独立训练或效用实验。

## 唯一执行序列及结果

所有 build/test 命令在独立 native source 中执行，Cargo target 仅复用已获授权且旧 jobs 全部 terminal 的缓存。runtime cgroup 实际检查 2 CPU、4 GiB，CARGO_BUILD_JOBS=2，Cargo locked/offline；nextest test threads=2、retries=0。各 durable job 上限 600 秒。没有 GPU、模型训练基准、周期任务或故意延长运行时间。

| 原 job | 阶段与原命令 | wall / 结果 |
|---|---|---|
| 1a243b1ced9-e37d-c814 | initial: `just fmt --base HEAD` | 1.317400s，exit 0 |
| 同上 | `just fix -p codex-hepta-contracts -p codex-hepta-agentd --locked --offline` | 296.378729s，exit 0 |
| 同上 | ready: `just fmt --base HEAD` | 1.670179s，exit 0 |
| 1a243c50104-e37d-c936 | `just test -p codex-hepta-agentd --test cell_head_source_set_model_update_owner --locked --offline --test-threads 2 --retries 0` | 515.160949s，5/5 |
| 1a243ce7852-e37d-ca17 | `just test -p codex-hepta-agentd --test cell_head_model_update_owner --locked --offline --test-threads 2 --retries 0` | 15.894125s，9/9 |
| 1a243d42873-e37d-ca98 | `just test -p codex-hepta-neuron --locked --offline --test-threads 2 --retries 0` | 56.025330s，428/428 |
| 1a243d5a645-e37d-cab8 | final scoped fix，同上述 fix 参数 | 90.753229s，exit 0 |
| 同上 | final `just fmt --base HEAD` | 1.128486s，exit 0；随后不再测试 |

上述耗时包含 native 首次 test codegen / 依赖编译，不是模型训练用时。三个 gate 分别保存 stdout/stderr、JUnit、完整 candidate 前后 SHA/mode、命令与资源记录；都要求 source unchanged 与 ready candidate 相同。各原 job 的 authoritative status 为 succeeded/exit 0、非 timeout，输出完整且持久。没有以新幂等键重新启动未知 job。

实际 JUnit 原位置是 source/codex-rs/target/nextest/local/junit.xml。Cargo target override 不会改变此 nextest report 位置。每道 gate 都立即复制了原件，因此后一道不会覆盖前一道证据。

| JUnit 副本 | SHA256 |
|---|---|
| strict-model-update.junit.xml | 728cc5dd9e8a2cd9a6e48ce6ccb7102d465ed61dd0616c5f976d6e3518a31833 |
| raw-model-update.junit.xml | fe22b141a340f2adf58da5561bf392610e3e39c9765c3e89395cd52037aa9f6a |
| neuron.junit.xml | 6b10e3ccde37cd47a1ee122cc07881b254861dafcb95ed183e702c4bc400c9c0 |

## formatter、Clippy 和 source identity 的核对

initial formatter 只改变新三源的格式。独立逐 delta 审查确认 import 拆行、等价 block/match 包裹、逗号和空白，没有改变 binding、调用顺序、数值断言、域、预算或 grant cover。ready formatter 无变化。独立审阅者的原 pre-format 报告 SHA256 为 `8bf45214103ac6bee298cbc637c7a17420b8e010a14c0e5ecd6da27bfd2fd81f`；本阶段的 ready-source delta review SHA256 为 `2a330dcdc1eed1eef35b465db9fe843010d33fe47515691953641ad2ba810937`。

scoped Clippy 在 initial/final 各产生两项原基线已知的非候选 mechanical 改动。runner 只允许这两个精确 path 和事先审定的 before/after 双 SHA；先保留原 diff/metadata，再恢复原字节与原 POSIX 0600。其他任何新增 path 或内容均应拒绝，不能宽泛 restore。

| 非候选路径 | 原 SHA256 / 仅允许的 mechanical after |
|---|---|
| codex-rs/hepta-agentd/src/cell_split_owner_tests.rs | before 8e6a4ce07ceb2d487b0376d2c6fba91d70dea14a63715d4f6ace4126f3f6cb4c；after c04ad627bc6b1b6f2673a04ad6723433d4363b55ad1a1abbd8aca252e2e79451 |
| codex-rs/hepta-agentd/src/cognitive_context.rs | before b558d5aca7fad33cd1b7adaa97df23fd4df90efcb8a2f0ecb797216a0a3730e3；after a5ef3ac5d831945ac893dd10a40f8b1dfe3b4f1983ae1cd62c24f969fada7172 |

因此 final-fix 命令的原 receipt 如实记录 source_unchanged=false；它指恢复前的这两个非候选改动，不能把该字段删掉或伪称 Clippy 从未改文件。精确恢复之后 final formatter 为零变化，最终 47 项与全部 passing input 逐 SHA/mode 相同，两项 baseline 也已经独立读回原 SHA/0600。最终 tree 仍为 ready tree。

runner-v2 SHA256 为 `394e935be81a31d2677d98a26fb486c87fd7c208ef34a77eed7785d7c9f36f17`。v1 曾有“连已知额外文件也必须 0644”的 harness 风险，由 root 在 launch 前发现；v2 改为候选 47 项严格 0644、仅已知两项 regular/non-exec 并记录/恢复原 mode。旧 runner、mode 修正说明与 diff 都保留，未覆盖历史。

final 独立读回为原 job `1a243d87776-e37d-caf8`。此外，运行环境的全局 durable inventory 查询曾返回 entry-bound 错误；报告不声称获取了全机完整 job 清单。本项目原始 job ID、create-only stage markers、稳定幂等键与 nonblocking runner flock 共同阻止重复同阶段工作。状态确认始终查询原 job。

## 仍需外部提供的边界

- source-grant owner 仍为明确的 fixture。完整 grant/row cover 的 private 绑定不等于生产 Memory 训练权限已经获得。多个 context 不代表多个用户、grant 或独立信息。
- with_verified_use 保留原 consumer-entry 语义：进入时有效的原操作可以在后来 revoke 后完成。没有声称整个 fit 期间持续持有撤销锁。
- UNKNOWN 与 original-result 去重依赖原同一 journal、独立 witness 与宿主唯一 attempt 路由。这里没有给 lease 增加跨任意 owner/store 的全球一次性计数器。
- 受保护 clock/current frontier、真实 source read 与多 source 的授权生命周期仍需实际宿主接线；缓存 readback 不能替代消费边界。
- strict per-group 保留门保护本 profile 的固定 Q24 输出平方损失。它不是所有未来用户的准确率、隐私、来源权利或长期效用证明；全部 group 都有益的候选不一定存在。
- update proposal/completion 还需经真实 CellAction runtime adoption 与 FinalUse 才成为生产行为。本切片没有签发链上有用工作奖励，也未证明自由文本 teacher trajectory 到有限动作 labels 的适配。
- Native→Memory、Circuit heldout recovery 与首次 Decision reservation 是其他明确候选。它们未放入本 47 文件组合，因此不能借用本次 442 个 test entry 的结果。

本阶段完成后已明确将独占 Cargo target 交还 root。此后本任务只封存 source/证据与报告，不再编译、测试或访问该 target。
