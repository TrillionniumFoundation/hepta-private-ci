# Learning artifact caller 清单修正候选

## 真实失败与固定源码

原 repo-checks：run53268590948 / job164965029677；实际检出 64750e79652f310ac1511a7db04e8a90f96bc269。
原日志第627行：learning_artifact_owner_bootstrap caller set mismatch，missing 为唯一声明的 owner_service.rs，unexpected=[]。
原 UTF8 日志57718B，SHA256 ff6483683ca676a65cdef1b9af35e61b05113a8b098dda1ea9202e4b798567c8。
原验证器在首个异常停止；不能把该日志当后续 restart/withdrawal 全仓枚举或候选通过。
源码入口：[CALLERS.toml](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/64750e79652f310ac1511a7db04e8a90f96bc269/CALLERS.toml)。

## 实际接线与枚举边界

| 精确符号 | 已读固定源的位置 | 候选 product_callers | 证据边界 |
| --- | --- | --- | --- |
| LearningArtifactOwnerHost::open | owner_host.rs 定义432；同文件1669起测试模块内16处调用 | 空集 | 原完整扫描首错已证明 observed={}；定义文件和测试不算product |
| LearningArtifactOwnerHost::open_with_required_current_head | owner_host.rs 定义450、测试2205；三个 _tests.rs 另4处 | 空集 | 固定已读位置均不合格；全仓零集仍待原验证器 |
| LearningArtifactOwnerHost::open_with_withdrawal_registry | owner_service.rs 146；定义在 owner_withdrawal_frontier_store.rs 14 | 仅 owner_service.rs | 真实生产调用已读；全仓唯一性仍待原验证器 |

KNOWN_CALL_SITES.json 逐项列出此次读取的固定源码位置，不是完整仓库索引。
动态 default-branch search 仅用于发现待读文件，没有用其无结果推导固定源零 caller。
两个旧公开 API 都保留独立精确符号行；空的允许集合意味着以后任何合格产品调用都会被原闭集检查拒绝，直到显式重新登记。
新私有 crate 入口不复用旧 open 的前缀正则，而是单独加入 required_boundary_ids 和 boundary。

生产 service 传递 config.required_current_head.clone()、withdrawal_registry 和 storage_binding。
新 store 先调用原 open_internal，再在存在 retained floor 时 discover_current_head，随后 recover_withdrawal_frontier。
[生产 service](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/64750e79652f310ac1511a7db04e8a90f96bc269/codex-rs/hepta-learning-artifacts/src/owner_service.rs)；[新 store](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/64750e79652f310ac1511a7db04e8a90f96bc269/codex-rs/hepta-learning-artifacts/src/owner_withdrawal_frontier_store.rs)。
旧 service 的 restart marker 已失效，所以只修改首个 bootstrap row 不足以恢复门。

## 最小变更及保护

只改 CALLERS.toml：boundary从50到51；两个旧允许集合为空；新增精确 withdrawal入口只允许实际owner service。
service.required 改为实际精确入口、floor/withdrawal/binding传递并保留后续恢复要求。
新增 store 的保护行，要求原 open_internal、floor存在判断、discover_current_head 和 withdrawal恢复调用。
所有已有 protected_file.forbidden 集合逐项完全不变；新store附加相同拒绝词集合。
不改 Rust 运行源、扫描器、source_roots、ignored_path_fragments、authority或既有精确匹配规则。
这是现有词法门的输入修正，不把 marker 存在当作完整语义或运行权限证明。

## 当前结果与下一门

只完成 TOML 解析、字段差分与摘要静态核；没有调用原 verify/self-test，也没有运行 Rust 或应用。
STATIC_PRECHECK.json 包含完整 manifest diff 与未完成的全仓枚举标记。
需由原 repo-checks 在真实完整聚合 checkout 运行未修改的 scripts/verify_hepta_callers.py self-test 和 verify。
全门未通过前仅称 source candidate；即使这三行修复，首错之后还可能暴露其它旧清单漂移。
候选父为75f5583c9c2e27d61ed4e02571304f6c9af8e8f8；该父继承703的CALLERS字节，与真实64750相同。
根代理决定整合/ref/CI；本候选不触发工作流。
