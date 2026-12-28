# 已认证目标正文、实际 Encoder owner 与 Episode 的连接

这批实现补上了一个明确的源码接口缺口：既有 owner 捕获并存入 Memory 的目标正文，可以在当前 Replay 授权下进入现有 `SharedEncoderOwnerV1::encode_for_cells`，得到私有构造的特征 witness，再与原 LedgerWriter 的具体 Decision 及完整来源签名关系连接。**9 个新增合同测试分两批通过；测试 encoder 和教师事实均为明确的 fixture。没有真实用户轨迹、有效预训练 encoder、训练收益或新任务泛化被这批测试证明。**

交付只包含本 qualification 目录。`source/` 是可审阅的完整目标文件，`patches/` 是未来整合用的生产源码差异；没有把这些研究源码写入发布分支的实际 crate。

## 输入来自哪里

固定基线 `3ffe1e370c2759322f6598b1221e11e7521f4c8e` 的普通 ObjectiveStart 路径已经先验证 AuthBus 签名、持久化并回读 RunStart、复核信任，再由 `AgentdObjectiveInputOwnerV1::observe` 构造正文对象，最后分派运行。新增实现复用这个私有对象及现有 `save_for_replay`、`admit_replay`、`read_observation`，没有让调用者通过任意 JSON 宣称正文已获认证。

RunStart 中两份正文保持区别：`objective_semantic_bytes` 是原生二进制语义编码，其 SHA256 等于 `snapshot.objective_digest`；`objective_function_v1_bytes` 是独立 canonical JSON，有自己的协议摘要。本批只消费前者的精确字节，不解释成 UTF-8，不把输入摘要当成语义内容。目标正文发布先于本次运行分派；这里的 encoder 是后来执行的历史正文回放，不能因此称 encoder 物理上在教师动作前运行，更不能称已捕获完整外部 agent 工具轨迹。

## 新的类型与实际调用

`ObjectiveSemanticEncoderProfileV1` 同时绑定输入协议、encoder digest、encoder generation、输出宽度、parameter scope 和有序 Cell roster。输入协议严格定义为每个原字节映射为 `byte × 65536` 的 Q24 标量，顺序和长度不变，长度必须为 1–4096；超限拒绝，没有截断或补齐。它不是生产 tokenizer，也不是旧 Circuit 的 3072D encoder profile。

`encode_semantic_body_for_cells` 在调用前验证当前 Memory Replay、源 observation、源 authority epoch / generation、实际 encoder owner 身份及 scope；重算原始正文摘要后调用现有 owner 一次。完成后校验精确输出宽度，并重新读取当前 Replay 授权。测试中的中途撤销因此在完成一次 fixture forward 后返回拒绝。

`AgentdObjectiveFeatureWitnessV1` 没有公有构造器或 wire decoder。它绑定原 source、RunStart、request ID、input digest 和实际 feature digest；`read_features` 再检查当前使用授权。原 CellHead action digest 不包含 request ID，因此不能单独代替这些关系。声明一个 profile digest 也不等于实际 backend 或 checkpoint 已注册。

## 与原 Decision / Dataset 的连接

`join_learning_episode` 按顺序复核当前 ledger cut、当前 Replay、完整 `verify_decision_replay_bindings_v1` 签名集合和被显式选择的 Decision event；核对所选 Decision 的 run ID 与 objective 后，再次检查当前 Replay、读取新的主机时间并复核 ledger cut。关系签名者须与原 Decision 的 Generator 身份、controller、credential、key、scope 和 epoch 一致；另一个同样获授权的 Generator 不能替代它。

这些检查没有形成跨 Memory、Ledger 与 learner 的原子租约。已复制出去的字节不能靠 `revalidate` 物理召回。当前完整绑定集合针对这一 Replay source 所覆盖的整个 dataset，不支持任意多个 Objective source 混合 cohort 的声明。

返回视图保留原 owner 的标签与状态：chosen propensity 原样保留，缺失 observation / terminal value 仍为未知，pending、censored、correction 与 revocation 不被转换成零奖励。没有补造未选择动作的概率分布。测试中的 propensity 数值只是签名 fixture 字段，不是实际外部教师的行为概率。

原 LedgerWriter 仍是每个 Episode 一个 Decision。原 reward-oriented `freeze_dataset` 仍要求真实 Observer outcome watermark。V3 测试使用独立辅助 Episode 的合法 Pending observation 满足这一既有条件，被选择的教师 Episode 仍无 observation / terminal value。这是合同测试资料，不能在生产中给缺失 outcome 制造占位。纯 Decision 监督需要独立 owner 合同；本批不把它冒称为纯 BC 全路径。

## 实际验证与全部失败原件

验证机器是 Linux `desktop` 的隔离完整源码区，HEAD 为上述精确基线，使用原 Cargo.lock。此前已验证的 14 份 Episode / provider 源码及 4 份 materializer 源码在最终格式化前后均逐文件核对 SHA，全部保持一致。

| 阶段 | 实际命令和结果 | 结论 |
|---|---|---|
| V1 | `just test -p codex-hepta-agentd --lib -E 'test(objective_semantic_features)'`，exit 101 | 原 `hepta-fleet` 的 `include_str!` 所需精确 `docs/modules/MODULES.json` 缺失；本批测试未执行。 |
| V2 | `just test -p codex-hepta-agentd --lib -E 'test(objective_semantic_)'`，exit 100；5 passed、4 failed、260 skipped | 5 个 feature 合同测试通过。三个 join fixture 缺 Observer watermark，一个错误地向同 Episode 追加第二条 Decision。保留原合同并修正 fixture。 |
| V3 | `just test -p codex-hepta-agentd --lib -E 'test(objective_semantic_episode_join)'`，exit 0；4 passed、265 skipped | 只验证 4 个修正后的 join 测试，没有重跑已通过的 5 个 feature 测试或旧 438 个测试。 |
| V3 fix | `just fix -p codex-hepta-agentd --lib`，exit 0 | 本批 8 份源码 SHA 在 fix 前后全部相同。两个无关基线 Clippy 改写保留完整 diff 后恢复原字节。 |
| V3 fmt | `just fmt`，exit 2 | 工作文件已存在，但 Git 部分对象库缺少原 MODULES.json blob，formatter 无法确定 diff 范围。 |
| V4 recovery | 只导入已核 SHA 的原 blob `e4a5965a06b0af917130bd929158e714684a91bc`，再 `just fmt`，exit 0 | 格式化成功；没有重跑 test 或 fix。 |

9 项是两个通过批次中的不同测试总数，并非最终格式化字节又运行了一遍 9 项。五项 feature 测试检查精确正文 / request、source 与 profile 不匹配的提前拒绝、超长拒绝、编码中撤销及输出 shape 不符。四项 join 测试检查未知状态保留、原 Generator 身份、run / objective 关系、当前 ledger / Replay 失效及显式 Decision 选择。被 filter 排除的原测试明确记录为 skipped，不算新增通过数。

原始 host job：V1 `1a25e720424-10ced-12dd`，V2 `1a25e89b1ef-10ced-14fa`，V3 `1a25e9484d0-10ced-15d0`，V4 `1a25ebe12a0-10ced-19c5`。`validation/` 包含输入字节、完整测试 / fix / fmt 日志、错误、状态和恢复 diff；未删除失败或将忽略项计成成功。

## 整合与审阅

前置为精确基线加上一批 `episode_pipeline` 的 source tree `cd52b108abc962205cb9483c513a626b86df313a`。三个顺序补丁分别为 276、401、641 changed lines；逐个应用与完整补丁应用均生成同一最终 source tree `e506bc53c5b44b7083be2cbd41b105b301c6cfda`。单个新实现模块小于 500 行。

`SOURCE_MANIFEST.json` 记录测试前、fix 后、fmt 后的源身份与补丁 SHA。完整补丁 SHA256 为 `059c13b59a2e91a1755b7a46f89fcca83a2b095373868fdf86f8917bcf2d2ae2`。两个 Cargo.toml 是精确基线的 formatter ownership context，保留 workspace edition；这个快照不是可以独立 build 的新 workspace。应在完整精确基线应用前置与本批补丁，不更改依赖或锁文件。

## 仍未闭合的真实系统条件

这批关闭的是已认证正文到实际 Encoder owner 调用的类型与来源合同，以及 reward-cohort Episode 的签名关系连接。实际生产 backend / 有效 checkpoint、完整外部 Agent step 轨迹、纯 Decision learner 消费、候选效用评价、唯一采用和长期去中心化训练仍需独立实测。

另已恢复历史 Qwen research source，但其 1024D 最后 token、未归一化 FP32 与旧 3072D normalized Q24 profile 不同。新受管 Qwen 恢复请求因 32 MiB 单文件限制在预检中拒绝，0 下载、0 安装、0 模型加载、0 forward；该资源失败不能用本批 fixture encoder 的通过来代替。后续 canonical-JSON 输入 profile 和实际模型资产恢复属于不同版本，不纳入这里的 9 项资格。
