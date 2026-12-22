# B67-01 / B67-02：最小产品修复与单次原生门

**当前状态：source-confirmed，native-pending。** 作者只运行了 133 项有限纯 JS 检查；没有运行 Python、SQLite、Git fixture、H 作业或修改 ref。其他五项 B67 发现保持 open。

## 实现与实际预像

B67-01：现有 git_environment 先排除全部继承的 GIT_ 环境变量，再写入原有五项固定配置；PATH、TMPDIR 等非 Git 环境保持。candidate 的重复 helper 改调共享 helper；deployment inventory 接入同一环境，W0 通过其既有调用链继承修复。显式 root/argv 和仓库本地配置仍生效。**原报告中“捕获结束后才检查输出长度”的次要边界没有修复，继续 open。**

B67-02：仅对未引用的 SQL 片段归一化关键字大小写、空白和 IF NOT EXISTS 拼写；单引号字面量、三种引用标识符和注释原文保留。注释中的孤立引号不会改变后续字面量分段。这是保守的规范 schema 身份比较，不是任意 SQL 语义等价判定。SCHEMA.sql、schema version、迁移和事务逻辑未改。

当前已正常全文核对 R18 提交 d29a61fe0ffafcd5d7676c1a12b9034dae616567（根树 395946c18b15ca422d271b8e7c63b175be221d69）的四个实际产品预像及 formatter 支持。完整 tools/hepta-engineering-control 子树仍为 d980638b1300ab34256dc6ed051641fdc45f5cc1，与 R17 f234f2c 和固定基线 9b849ab / 87bc796 完全一致。六份产品/测试映射见 SOURCE_BINDINGS.json；精确差分为 +382 / -14。没有修改密码学 primitive/test 或 Rust 依赖。

载体从 ROOT 既有只读基线仓建立两个独立 checkout，仅共享对象库，实际 checkout 基线仍是完整 9b849ab。这不表示完整 R18 checkout。R18 implementation-map 两项产品修改与本目录不重合。完整 77 文件子树和四个支持文件的检查属于执行身份检查，不增加语义审计覆盖。

## 三项旧反例与 67 项修复后测试

新增 9 项 Git 回归使用各自的私有临时 intended/foreign 仓。先用真实 Git 证明注入的环境确实改变观察，再验证四条产品 reader、source admission 和 cat-file materialization。包含 repository/worktree/index/object selectors 及 config-count/key/value、config-parameters、GIT_CONFIG；环境只传给子进程，不改用户全局配置。

新增 8 项 SQLite 回归包含真实 version-10 库的字面量大小写漂移拒绝且数据库不变、正常重开，以及空白、IF NOT EXISTS 字面量、转义单引号、引用标识符和注释边界。不同约束先实际 INSERT，证明接受集合不同，再比较产品 manifest。

旧源码固定执行三个新测试，必须得到恰好三项 assertion failure、零 error/skip，并分别包含实际 repository_mismatch、foreign URL、EngineeringError not raised 反例。修复后必须逐 ID 收集、启动并成功执行全部 17 新测试和 50 既有测试，零 skip/expected-failure/unexpected-success。

| 既有选择 | 数量 |
|---|---:|
| OwnerTransactionTests，含 v3/v5 迁移与 schema 漂移 | 12 |
| StoreTests | 4 |
| 两项 repository envelope 测试 | 2 |
| CandidateChangeSetTests | 8 |
| W0SnapshotTests | 14 |
| deployment inventory MappingTests | 10 |

完整 ID、源和旧反例所需 trace 已冻结在 INPUT.json。

## ROOT-only 入口与顺序

将 H_PROCESS.json 的完整对象交给 H process_start；本作者不调用 H。

- rog 单次请求；H 360 秒、内部工作 330 秒、CPUQuota 100%、MemoryMax 512 MiB、nice 15。
- 唯一新 root：/home/qian-qi/HeptaRuntimeTasks/ndu-b67-git-sql-native-v1。私有 TMPDIR 在临时文件使用前建立；不写原 source、旧 A/B 或其他作业目录。
- stdin 166355 B；SHA256 fc309be4838657b5ff4ccc84a62ffe15d656ab8fa6f08db1968dad08392fb059。嵌入六份完整产品/测试和 worker，无额外 stage 请求、无下载依赖。
- 使用已有 Python 3.11+ / Git / just；仅 just fmt 子进程优先采用 ROOT 已验证的私有 uv：/home/qian-qi/HeptaRuntimeTasks/ndu-b65-format-uv-v2/bin/uv，38,861,440 B，SHA256 e930174cfb1365088be3adfe0c11fc34bf7416696210a38d696fc028c9b0d001，运行前后均核对。
- 子命令用 Linux waitid(WNOWAIT) 保留 leader 身份，先终止其拥有的进程组再 wait；不会在 reap 后杀缓存 PGID。stdout/stderr 全文留在新 root，未封 command row 的失败日志也入 manifest。

AGENTS.md 要求的顺序严格为：身份准入 → 三个旧源码负对照 → 67 项实际测试 → just fmt → 源/工具/日志身份检查，**fmt 后不重测**。当前 format.py 的 Python 自动选择不包括 tools；成功 no-op 不能宣称工具目录已被 formatter 改写。格式化后六份完整源会保留；若与已测试字节不同则拒绝完成。

ROOT 接收必须同时有原 H 的真实完成、完整 RESULT/MANIFEST、旧反例和 67 项实际报告、所有原 stdout/stderr、原源及工具前后身份，以及 product_gate_complete=true。仅退出 0 不构成接收。载体内 CPU/wall 明确为 prepublication；最终 H 单元成本由 provider 的实际观察决定。

若首次 launch_unknown，保留并核实原请求身份，不另开新请求覆盖历史。本包不授予正式审计覆盖，不宣称仓库全量合格、NDU 科学结果或所有 blocker 闭合。
