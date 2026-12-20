# Production cognitive façade 最小接线提案：审阅与窄验证

状态：STATIC_PROPOSAL_NOT_APPLIED_NOT_COMPILED_NOT_TESTED。ROOT 是唯一整合、执行和 ref writer。本文件说明可审的精确提案，不表示补丁已进入 main 或构建已成功。

## 为什么应接入，以及什么是已经确认的缺失

production.rs（原 blob b682ad0cc05f3194b98974a9b1de7aa3cf20449f）第 1–6 行明确称其为 canonical production façade，要求产品调用者经此打开持久化 owner 和获取 production writer；第 23–27 行限制 raw backend 暴露。第 87–143 行已有完整委托实现。production_tests.rs（405c430c7fddd8b0f1fc9f42989079bda635d6e2）第 22–61 行定义真实 SQLite cut 重开测试。上述是作者意图和行为测试的源证据。

缺失证据独立成立：Cargo.toml（34598e61d6aaff043e048907b48967086d6ecc83）第 8–11 行将库根固定在 src/lib.rs；该完整 lib.rs（d0f24956787fc1759c87966a68cfc697d4aa0ed2）只声明 durable 和 v2。二者全文没有再装入 production。没有 ProductionCognitiveStore 或其 error 的根导出，故 production 的 cfg(test) 子模块也不从默认库入口进入构建。BUILD.bazel 只是 codex_rust_crate 宏调用，没有在本文件定义第二个 façade 入口。

目前能确认的是未完成接线。不能从这些文件推定所有产品消费者都已经迁移，也不能否定已有 durable reexports 和 owner runtime 的工作。继承 Batch13/此前审阅的 production_writer_host 与 cognitive runtime 语义说明的是另一条显式绑定路径；本补丁不替换该路径。即使作者曾计划分阶段迁移，现在也不能将孤立文件记为默认库已启用的 production façade。

## 精确四文件差分

| 文件 | 静态变动 | 用途 |
|---|---|---|
| codex-rs/hepta-cognitive-store/src/lib.rs | 新增 mod production；根导出两个 façade 类型 | 使现有实现进入默认库模块树 |
| codex-rs/hepta-cognitive-store/Cargo.toml | 添加 workspace hepta-paths；添加 contracts、tempfile、tokio 测试依赖 | 满足现有 production 实现与测试的直接名称使用 |
| codex-rs/Cargo.lock | 仅 cognitive-store package 的 dependencies 数组添加四个已存在的 package 名 | 使 manifest / locked graph 一致，不更换版本 |
| codex-rs/hepta-cognitive-store/src/production_tests.rs | use super::ProductionCognitiveStore 改为 use crate::ProductionCognitiveStore | 原有真实持久化测试同时依赖根公共导出 |

production.rs 的实现完全不变；没有增加 raw backend 的生产 getter，没有修改 open_with_recovery 的 fail-closed 处理、外部 authority lease/verifier、writer 获取、schema、默认 flags 或 NDU 科学程序。

Cargo.lock 新数组精确为：

    dependencies = [
     "codex-hepta-cognitive-types",
     "codex-hepta-contracts",
     "codex-hepta-memory",
     "codex-hepta-paths",
     "codex-hepta-types",
     "tempfile",
     "tokio",
    ]

其包仍是 codex-hepta-cognitive-store 0.0.0。metadata 生成器断言原 package block 只出现一次，并确认四个依赖各已存在唯一 package 定义。除此数组外，锁文件前后原字节相同。提案 manifest 保存每个完整 preimage/postimage 的 bytes、SHA256 和 Git blob。

## 兼容性前提

1. 整合基线必须是固定 9b849ab60cb26677831b3fcac409317093e9585e，或四个 preimage 仍逐字匹配。若当前 main 已漂移，ROOT 应重新审阅差分并正常解决冲突，不能把此提案直接当作已适配新版本。
2. workspace 已声明 hepta-paths、hepta-contracts、tempfile、tokio；固定版本的 hepta-memory manifest 已使用相同 tokio macros / rt-multi-thread 测试特征。本提案增加直接依赖边，不引入新的版本。正常 Cargo 构建仍须验证当前 workspace feature unification 和所有导出类型满足源中 Clone / Error 等约束。
3. 这是 additive Rust API 接线。没有修改旧 CognitiveStore、DurableCognitiveStore、writer 类型或序列化/wire 格式；该静态事实不等于所有下游 crate 已编译通过。
4. BUILD.bazel 的宏与仓库依赖生成流程仍需遵循正常工程门。此提案没有伪造 Bazel generated dependency 文件，也没有声称 Bazel 已通过；若 ROOT 选择以 Bazel 发布，需按既有流程核对其依赖图。
5. 可使用 façade 与实际产品采用 façade 是两个里程碑。该补丁不更改 Agentd/AppServer composition、feature 默认值、owner profile、catalog、访问控制或 writer 自动安装。后续迁移须对实际消费者单独核验。
6. 恢复见证仍由独立可信 host 提供；open_with_recovery 在原后端不支持时仍失败。普通 open 的可用性不能替代需要 exact-cut recovery 的场景。本提案保留原行为。

## 两个有具体目的的窄验证门

以下命令仅是 ROOT 后续固定预算执行的审阅方案，此子代理没有执行。

工作目录：固定 checkout 的 codex-rs。

    cargo check --locked -p codex-hepta-cognitive-store --lib

目的：验证非 test 的公共库能装入 façade、直接依赖与错误/类型接口正确。这里不能靠 dev-dependency 可见性掩盖普通库依赖问题。

    cargo test --locked -p codex-hepta-cognitive-store --lib production::tests::owner_facade_reopens_the_same_durable_sqlite_cut -- --exact

目的：编译该库的现有测试并实际执行原 reopen 测试。它必须经根 reexport 取得 façade，在同一真实临时 SQLite cut 写入、重开，并保持 exact recovery anchor/path。保留精确过滤器，防止“零测试成功”被当作通过；正常输出应显示恰好一项该测试执行并通过。

上述通过也只闭合这四文件的库接线与原 reopen 行为，不证明部署已迁移、默认启用、训练闭环或模型质量。若编译发现既有孤立实现的其它不兼容，应记录实际错误并提出下一项最小修复，不能通过关闭测试、放宽 gate 或删去恢复检查取得通过。

## 本地静态操作证据

prepare_production_proposal.py 只使用标准库 difflib/hash/JSON 处理字节并生成新目录，未应用 patch。正常 metadata 结果 0afef9 产生 2,103 B patch，SHA256 32cc3dc1c22156b3f85ae2df5cc6d8147dc6d9204f1e2549a5ce615d9a06d792，Git blob 418ca39e1e67932c6f17751b9e6dd069424aa212。这个 Git 值先由原字节的标准 Git blob framing 计算；发布交付会另做正常 create_blob / full fetch，不能把本地计算本身当作已发布。
