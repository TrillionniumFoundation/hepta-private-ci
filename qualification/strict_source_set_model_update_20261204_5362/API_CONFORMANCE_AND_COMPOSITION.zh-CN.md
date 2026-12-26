# Strict SourceSet ModelUpdate：原生接口对照与待运行组合输入

本文件记录新增适配器作者的静态接口核对；不是独立测试报告。新增代码尚未运行 Rust 编译、fmt、Clippy 或测试。组合输入必须另过 gate。既有 Neuron 428 项与既有 Agentd/Contracts 资格只作为回归基线，不转移为本组合的资格。

## 固定输入与恢复边界

本目录 v2 以三份已持久保存的 v1 恢复文本为基础。v1 来自此前成功写源码的工具文本；临时盘失效前没有保存这三份源码的完整 SHA 清单，所以不声称与失效文件双重核验一致。v2 保留同一生产适配器，新增真实 encoder 特征变化、ridge λ、参数变化上限三类绑定测试。没有修改任何既有原生源码树。

已只读验证两个原生 final receipt 的 SHA，并逐一验证其 24 + 13 份 Rust 源码全部匹配。完整结果及每个相对路径见 combined-input-manifest.json。

| 组件 | 实际读取原生目录 | 既有资格与实际原生 Git 身份 |
| --- | --- | --- |
| Strict SourceSet Neuron | /home/qian-qi/hepta-source-set-durable-5362-v1/source | 来源提交 f041e6ae0467ef790b052a305e94ea7eff64e95d；资格源码 tree bee3a0bb3f8f9635eccdf076f7e69b9052b69211。原生重建基线 HEAD 80f312f6a7861fb322c48a112d1450eaa3b7c8f0、tree 56200b8084bbf7c3db77c147102a39553fc69ccb，与 root 指定外部 61361a05ab7e5f57e301d2472ac258a83ff66c62 的基线 tree 一致。两种 commit 身份不能混用。 |
| Raw ModelUpdate 与 invocation capture Agentd | /home/qian-qi/hepta-model-update-5362-v1/source | 资格源码 tree f8bd0189fb2e434fc64ff98a50123b07450ff57f；实际原生基线 HEAD 92e88be221632adfdd4dd74641c21de87d0f4a14、tree 38da1d602349c83efaa309f92140f62c6f6b09d5。 |
| 新增 strict adapter | 本 v2 目录的 source/codex-rs/hepta-agentd | 3 份新 Rust 源码 + 在既有 Agentd lib.rs 上添加 3 行 module/export 接线。新代码未获执行资格。 |

组合方法是以实际完整基线 tree 56200… 为底，覆盖 Neuron 24 源、Agentd/Contracts 13 源、新 strict 3 源；Agentd lib.rs 仅在既有 qualified 字节上追加 module 与两个 export。两个 lib 分属 Neuron/Agentd，不冲突。组合清单含 40 个唯一 Rust 源码路径、Stage4 final receipt 固定的 7 个资格文档及完整预期 Git tree。该 tree 由所有基线 Git blob/mode/path 与覆盖源按 Git tree 格式计算，计算器先复算原生基线 tree，并在加入各自原始输入内的资格文档后复算两个既有阶段的实际 tree；这只是内容身份校验，不是编译或行为验证。source 目录是 overlay，不是完整仓库副本。

## 已核到真实调用边界

1. Neuron cell_head_source_set_training_types.rs 的 Use 与 Preview 字段均为 pub(super)，外部 Agentd 只能读公开不可变 getter，不能从任意 JSON 或摘要重造它们。
2. cell_head_source_set_training.rs 的 preview 从实际 private learner 导出材料，经 codec::validate_inputs 验证后计算完整 use digest。admit 再生成同一路径的 preview，并持久化 AdmittedUnknown 才交出非 Clone、借用 journal/learner 的 live permit。
3. run 再读每份原始 source observation；随后在必选 with_model_update 闭包内比较原 ModelUpdate snapshot、冷验材料、调用 learner.propose、检查实际 attempt/artifact，并执行 completion 编码/验证与 journal.persist。具体原生源码见该文件 140–213、220–285 行。
4. Contracts authority_lease.rs 的 LeaseVerifiedUseToken 私有保留原 owner Arc 与完整 lease，getter lease() 只借用公开快照，不带重构/授权能力。verify_use 检查当前 lease；with_verified_use 再消费同一 owner 的 opaque token，检查可信时间、完整租约与撤销状态后进入 consumer。
5. with_verified_use 的 ConsumerEntry 检查完成后释放撤销锁再执行同步 consumer。因此进入之后发生撤销不追溯取消已进入的操作；完成记录仍可持久化。它不表示在拟合整个期间保持撤销锁，也不授予 runtime adoption / FinalUse。
6. 生产适配器不签发或更新租约、不提供管理员权限；只接入实际 AuthorityLeaseVerifier。原 raw 模块与原 raw operation 不变。

## 新 profile 的绑定

operation 是 cell.head.fit.budgeted-strict-source-set.action-only.v1；destination 是 hepta.neuron.cell-head-source-set-training。scope / authorization / current-lease digest 各使用 strict-source-set 独立 domain。

scope 显式绑定 strict profile、训练 owner/attempt/ModelUpdate owner/grant、完整 scope digest、父 artifact/head/encoder、activation binding、来源 profile 与维度、候选动作顺序、proposal base/dataset/frontier/credit/mask、全部数值 proposal 预算、独立 material/frame 预算、材料长度/完整 hash，以及每份规范 source grant 的 owner、authorization、frozen frontier、全部 training/retention row ID 与声明 context。payload 直接采用 journal 的完整 use digest，因此还绑定完整 parent/request、材料中的各来源 supervision、原始 scalar rows、i128 矩、strict retention groups 与数值计划。

材料 JSON 不在适配器重解码为第二套可信对象。实际完整 use 和材料来自 Neuron 已验证的 private Preview/Use；适配器计算描述性 binding 后，由真实管理员决定是否签发它。管理员签发一个摘要不能使其描述的来源声明自动成为事实。

## 待执行的五个 integration test

- 真实 ModelUpdate registry 写入后冷重开，再拟合并持久化；无关 lease 追加不改变本 lease 的身份；cold completion/artifact 精确读回，不能再次 admit。
- 已过 admit 后分别过期、仅在 ConsumerEntry 时过期、撤销、替换 revision、同 ID/revision 在新 epoch 重签。前四类不得进入拟合；新 epoch 可以进入 consumer，但 journal 必须在 propose 前因完整 observation 改变拒绝，cold 状态保持 UNKNOWN。
- 22 类输入/预算修改分别使 scope 和 payload 改变，并使原 MODEL lease 拒绝。含真实 owner 重新编码的特征、source digest、标签、training/retention 所属 context、grant 身份/覆盖/frontier/共同授权列表、parent、四项 proposal 预算、两项 owner 预算、两项 solver 预算、两项 retention 限制、ridge λ、参数变化上限。修改后的数据在测试中另有明确 fixture source permission，避免把 source 拒绝误认为 MODEL binding 生效。
- 原 raw operation、其他 operation、单纯伪造公开 admission readback 都不能获得实际 strict fit 的 consumer token。
- 在真实 completion witness CAS 内检查 consumer 活跃并撤销实际 lease；验证 completion 确实在 consumer 内，且后续撤销不抹去已进入并完成的操作。

这些是源码中的断言与预期，不是已观察到的测试结果。测试使用实际 Neuron encoder、SourceSet、strict learner、file journal、witness 与 Contracts token/consumer 实现；source consent、clock 与 frontier 仍是清楚标记的 authored fixtures。三个 grants 与两个 contexts 故意不一一对应，一个 grant 跨所有 contexts，其他共同授权 grants 覆盖部分行。

## 尚未解决的生产边界

- **来源授权仍未闭合。** contexts 不是用户、来源 owner 或 grants。完整覆盖只能证明被声明的 row-to-context 与材料一致，不能证明该来源事实、所有必要共同权利人已列全，或用户已许可训练。需要真正 Memory/source owner 对原始 slice、revision、citation、training/retention 用途及全部必要许可进行授权。Replay permission 不能升级成 ModelUpdate/source training permission。
- 必须在数据读取、encoder、moments 累计、preview 等预处理之前取得相应权限。稍后的 ModelUpdate lease 不能追认此前处理。source 多 owner 回读与 model consumer 不是跨 owner 原子事务。
- opaque token 的一次消费不等于底层 lease 是全局一次性计数器。一个 original journal 的 UNKNOWN 防冷恢复重拟合；host 仍须保证同一逻辑 attempt 只路由到原 file/witness，不能换路径/新 key 绕开它。测试中的 alternate envelope 只用于拒绝旧 lease，绝不声称授权重试。
- protected clock 与独立持久 frontier 是生产信任依赖；测试内存 fixture 不能替代外部 anti-rollback。冷读 completion 不能当作对未知生产者重新执行了 ridge 或逐组 SSE 的证明。
- Proposal 的 maximum_working_bytes 不是整个 admission/model adapter 的 RSS 上限。scope 序列化按最多 16 grants、每份最多 512 行等结构上界分配；material/frame 预算与数值 solver 预算分别约束不同对象，不能把它们相加后声称已测总峰值内存/耗时/通信成本。
- 拟合成功只产出 DENY_ALL attempt 与数据 artifact；不自动接入已发布模型、CellAction adoption、FinalUse、PoUW 信用或奖励。平方误差/strict 每组不退化也不等于真实用户 heldout utility 或跨域 foundation model 能力。

## 下一步 gate 范围

先由独立 reviewer 对本新增 3 源与 lib delta 审查，再由 root 唯一 runner 在该精确组合 tree 上运行受控的 Agentd 新 integration test 与相应回归/Contracts 门。不得把原阶段的 428 pass 或旧 Agentd pass 冒充本新树结果。若 fmt/Clippy 改源码，必须保留输入/输出 SHA 与实际测试字节的差异；只有必要的缺陷修复才继续扩大检查。

## 内容身份核验的保留记录

首次封存检查只覆盖 24 Rust，复算得到 49817581d109edbce3ab77361807040b3439f95d，与完整 Stage4 tree bee3… 不等。该检查在任何输出文件创建前失败；没有原生构建或测试。随后只读比对证实差异恰为 final.json.frozen_documents 的 7 份固定资格文档，非源码偏差。v2 清单显式包括这些文档并核其 SHA；Agentd f8bd… 的非 13 Rust 差异为空。首次守卫失败 job 为 1a243a0edff-e37d-c6d4，exit 1，原记录保留。
