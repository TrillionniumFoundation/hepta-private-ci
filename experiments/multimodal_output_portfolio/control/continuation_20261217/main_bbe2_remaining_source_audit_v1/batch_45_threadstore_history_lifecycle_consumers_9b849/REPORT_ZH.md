# B45：线程历史、迁移、分页和真实持久化消费者

## 结论与范围

本批固定 main `9b849ab60cb26677831b3fcac409317093e9585e`、tree `87bc796d1993c52fb13ebd1a45edd7b0cc446af2` 的 50 个未获全文件信用路径，完整阅读 909,186 字节、25,584 行。38 件为普通实现，12 件为测试或测试支持。182 个完整段覆盖全部行；184 条显示记录中，b45r006 和 b45r108 被实际工具截断，信用为零，分别由 b45r182、b45r183 的完整同字节段替代。没有把内容已取回、元数据已验明等同于语义已读。

其中 `local/test_support.rs` 的 131 行复用原 B44c016 完整显示：原记录和 B44 context ledger 均保留，B44 没有给该路径全文件信用，本批才首次计入。没有捏造新的 B45 显示事件。

B44 作者候选 2,193 加本批 50 得固定树候选 2,243；同字节转移到既有 DD25 snapshot 后也是候选 2,243。ROOT 正式接受仍是 B36 的固定 1,793 / DD25 snapshot 1,795。B37–B45 未经 ROOT 接收的路径不能写成正式完成；当前 main 的 7e606 或后继身份没有自动转移。固定全树仍余 10,393 个唯一路径，25 项旧类别归属未决原样保留；全仓审计远未完成。所有本批交付为 normal immutable Git blob，经完整 fetch 比较；没有声称本地已落盘，没有修改 ref。

## 真正存在的产品链

本批不是只有接口类型。`LocalThreadStore` 注册 live recorder 和 writer lock；`ThreadMetadataSync` 从 append events 形成待写 patch；raw JSONL 是持久历史，分页模式把完整 durable 前缀转换为 SQLite turns/items；`read.rs`、`segment_paging.rs`、`search.rs` 是实际读消费者。删除、fork、revert、unarchive 使用同一生命周期/写所有权约束。较高层 UI 的 project/section 和有序 user-message queue 也有真实 StateRuntime 适配器。

但是这些数值之外的持久化结构不构成研究模型的 loader。所谓 model_context 和 projection checkpoint 分别是会话上下文和 byte/ordinal 进度；不是 827,123 个 F32 参数、基础 encoder forward、递归 NDU 的条件 law，或 Hepta neuron 的运行时权重。

这一区分与 B43/B44 原结论一致：研究模型的初态和每叶已经有完整四输出，评分为 joint mean/min，最多两次 refinement；不能再说当前只生成单一模态。尚缺的仍是基础 encoder 实际联合训练、统一预算/跨模态语义与风险定义、数值合同桥接以及生产 cell 的完整权重消费。本批存储链没有补上这些数值接口，也没有提供新的科学结果。

## 已确认的行为与证据边界

| 行为 | 实际源码依据 | 能据此认定的内容 |
|---|---|---|
| durable JSONL 与投影同前缀 | `local/thread_history.rs` 99–209，Git b9edf517abdc1b59d793ef3e302c957746769484 | BEGIN IMMEDIATE 内写 projected rows 和两个 checkpoints；不提前声称 SQLite 已物化 |
| 未决尾部与 rejected records | `local/thread_history_materialization.rs` 69–272，Git 066acf00628801ac861a8660674a9b8f2e56916b | 仅完整换行前缀可投影；未知行等待后续 ordinal 解释；不等于每条原始内容均可查询 |
| 迁移容错 | `local/rollout_migration.rs` 1143–1185，Git e39734c1c12af83855961d1fabb1a468ddafbf7d；`rollout_migration_tests.rs` 2194–2358，Git 96ee8cb0c2152854f7c0457cb6366ce3c6ef5875 | 超过 16 MiB 的记录、部分无法解析记录可被丢弃；Migrated 不是训练样本逐字无损回执 |
| 当前 selected rollout | `local/thread_rollout_resolver.rs` 67–147，Git 5fad0edd5074f570fb1d706b24f42f2383a339b2 | Paginated SQLite 路径缺失时不扫描旧 immutable 文件顶替，保留 revert 的选择身份 |
| 分支历史与增量接口 | `local/thread_history/segment_paging.rs` 202–345，Git 45b087b675156d7234dcb6ff4a0797917b055045 | 普通分页可跨 lineage；增量 updated ordinal 当前明确拒绝 forked lineage |
| 搜索表面 | `local/thread_history/search.rs` 304–390，Git 28e0b55a3151f9ef82594183bd87c6dad257b89b | 只搜索用户文本与 final-agent 展示文本；不搜索图像/音频 payload、工具内容或所有中间事件 |
| 名称、memory、Git 元数据 | `local/update_thread_metadata.rs` 32–274、294–568、642–682，Git 7751ebff22ecfc52a6bb5c8b907da42799766a2c | Paginated 与 legacy 有不同 authoritative source/失败隔离，不可将 best-effort 与强持久成功混用 |
| queue 容量与所有权 | `queue_store.rs` 244–590，Git 63b90abefb69efa1d5b828bd3e6b7164eab3bda1 | LocalQueueStore 真实转交 typed lock/lease/binding；trait 默认 Unsupported 仍是有效边界 |

迁移的 canonicalizer 会合成某些 legacy 隐式 turn 的完成事件。它只恢复历史展示/回放语义，不能用作远端科学工作停止、取消或成功的终态证据。startup 的 48 小时回看是已有性能策略，手动全量 migration 是另一条路径；不能把 startup success 当所有后导入旧文件已迁完。

`read_projection_steps` 一次分配所有尚未投影的 suffix，源码没有与迁移 streaming/rate 相同的峰值约束。本批仅定位这一容量边界，不跑极端负载，也不把它凭空归为历史 OOM 或 deadlock。

## 普通功能后继

F45-01 记录一个需要明确的合并合同：`advance_recency_at` 声明“至少推进到此时刻”，但 `ThreadMetadataPatch::merge` 当前按 presence 覆盖，可能丢掉两个尚未持久请求中的较大时刻。逐句证据和最小设计见 `FUNCTIONAL_FOLLOWUPS_ZH.md`。这不涉及权限、租约或密码学；没有修改原字段、回放数据、生产源码或执行回归。原注释将所有字段定义为 literal replacement，因此后继应同时明确该单调动作字段是否为合并例外，不能只改代码而隐藏合同变化。

F44 生命周期修复继续单独排队：ROOT 已要求把原设计落实成可编译的普通测试源码。此处只交付可复用的原有 fixture/同步模式证据，不把尚未写出的 F44 新测试算通过，也不修改已冻结 B44 postimage。首要覆盖为正常完成、普通初始化等待期间调用方取消后的 cleanup 责任、显式 Err 仅清理一次；不会外推到所有退出点。

## 验证与下一步

本批 0 项目执行、0 Rust/SQL 测试、0 H、0 科学/模型执行、0 ref/tree/commit 写入。纯元数据核验只检查固定原件身份、完整显示段、精确路径并集、同 blob DD25 映射和 immutable 正文；它不能自动证明语义审阅正确，也不能代替 ROOT 接收。

下一批固定 50 个尚未获全文件信用的普通源码路径，共 1,293,147 字节，沿 session 输入、context 重建、turn/resource state 与 external-session 导入消费者继续。菜单在 `NEXT_SCOPE_PLAN.json`；先完成 ROOT 已指定的 F44 普通回归源码，再开始下一批阅读。原测试、deadline、重试与部署资格保持；不将当前队列数量写成能力闭合。
