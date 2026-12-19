# Native history / Route A→Group 四 crate 工程门独立静审
结论：PASS_STATIC_IN_REVIEWED_SCOPE_ENGINEERING_EXECUTION_PENDING。未发现本范围静态阻断；这不是编译或测试通过。
审阅包 ccc8b84bd59400721493e6345a3018b49e51c591；独立核验 ff6a1ff03f84abf2893b020f1601d469ace46d00，546 项纯文本、JSON、原字身份及 Git 关系核对全部成立。

## 1. 唯一候选与实际源码
helper 0a48effe05d9c91d1da5b7e8a964ae28a51dbe74（437 行）；workflow 15e446bec590f2c3457757bbda516af7f8fef82e（114 行）。
RUN 14fe1790866091fc495f926817bc9366402ea11d；协议 b463eba30afe305d2227d8bf19fc1f4899039a60（45 行）。
source e096905059ce961ff6c96b56d84f7b17aefd5a56 / tree cb899b00fa2cd0150ac91fb9597b598b93a0f8de；format-base e47f45d15d08381d606d7f10c87109f3b0358979。
正常 Git commit 原件独取证明 e096 的唯一 parent 是 0fb386239c9d394f158ae076a97d2e24e2eca531，其唯一 parent 是 e47f。独立 compare 得 ahead 2 / behind 0 / 28 路径。
完整差集恰为 7 Rust、1 个 intelligence Cargo 输入及 20 审阅文件，无遗漏的 archived Rust。此门只以这两次产品提交决定 fmt 基线；不冒称早期全部源码已格式化。
新 workflow 与新 RUN 路径在固定 e096 的正常读取均返回 NOT_FOUND；最终发布前实际研究分支的 fresh 检查仍由 ROOT 完成。

## 2. 全文与原字覆盖
已全文读本版 helper、workflow、协议、RUN 全字段/327 tuples 与全部 25+14 替换；原 helper 64f3e60f632b96de08e1cf550668c253234ada25 / WF 7b004811015e30c88765152ac2ea18c3d3504268 实际取回后双向重放逐字相同。
14 个生命周期/身份/JUnit 函数逐字保留，并按作者去末尾 LF 口径独算 SHA 相同。独立摘录初始末尾 LF 差异及一次检查器自身语法错误均在核验记录中保留；候选未因此改动。
327 件完整正文的 bytes/SHA256/Git 均独算同：293 件复用本人同一 e096 固定源已接收原文，34 件本轮正常 fixed-ref fetch_file 重新取得。合计 5,083,474 B。
四个不截断 crate 树独核为 Agentd 192 / 2,829,324 B、infer-core 23 / 298,768 B、worker-host 42 / 693,274 B、intelligence 52 / 670,879 B；309 件全在 RUN，另 18 件工程/CLI 输入。
本人既有正常 root/codex/四 crate 树重新按 Git 原格式计算共 21 个 tree hash，全等固定源关系。327 原字覆盖不等于 327 件语义全文审阅，也不代表所有传递依赖正文均单独钉住。
另全文读四 crate Cargo、CLI Cargo/build、run-nextest 与 nextest profile；实际 CLI 解析、build identity、formatter 与必要测试模块接线按具体范围复核。SOURCE_BINDING 的作者日志不替代这些独立原件。

## 3. 真实 CLI 与必要测试
真实 Agentd capture fixture 以及 worker native_app_server 测试都优先读取 HEPTA_COGNITIVE_TEST_CODEX_EXE；缺该值才走 runfiles / cargo_bin。新 helper 先拒绝继承，再把它和 CARGO_BIN_EXE_codex 同时指向实际同源构建出的 codex。
同 source、同 target 的 cargo build --locked -p codex-cli --bin codex 保留；完整 binary 流式 SHA/Git、版本输出与终态重读仍是成功条件。build.rs 的 ordinary unbound 身份不被 caller 注入的 release 字段伪装成发布认证。
一次原 just test 选择完整 infer-core / infer-worker-host / agentd / intelligence 四个 crate，无新增测试过滤、跳过或默认 feature 改写。原 nextest local profile、no-fail-fast 与 retry 政策保留。
33 必要叶为原 Agentd 27 个逐字保留、infer-core 2、worker 1、Group 2，以及 Agentd 独立 integration binary 1。
全部 33 fn 的固定路径、实际行、blob 与唯一匹配独核；新增模块的 cfg/path 链与 Unix integration 入口核过。原生签名历史叶确属 native_terminal_capture_durable_history 独立 binary，并未误当 Agentd 单元测试。
JUnit 验收按实际 binary 和叶名唯一匹配，保全部 attrs 与 observed_by_binary；全 XML 不得有 failure/error/skipped。XML 外 ignored 与原 retry 仍须据实际日志说明，不能将 33 当全部测试数。

## 4. 后处理与完整原件
只有 test exit 0、完整 JUnit 验收及测试后全 worktree/pins 未变才进入 fix。fix/fmt 均须最终 exit 0；不会删除失败以使门通过。
四 crate 的受控后处理仅已跟踪 src/ 与 tests/ 下 .rs；此次允许 tests/ 是为了真实 Agentd integration 文件。Cargo 只做准入，不允许 fix/fmt 修改；untracked、其它 crate、锁、文档/工程改动仍被拒。
真实 formatter 的 changed_paths 保留现存文件，Rust 子集与 skip_children 核已读；source/base 全 28 路径仍先完整验证。没有 archived Rust 时不作空路径 ls-tree，从而不误将 root tree 当预期空集合。
六阶段 before_build / before_test / after_test / after_fix / after_fmt / final 均保完整源快照、patch/status、每命令 stdout/stderr/状态与原 XML。脏路径并入快照后再判范围，不仅重查初始 327 列表。
postprocessed_content_tested=false 始终保留；本门没有追加 fix/fmt 后测试，实际 patch 要另审，不把其后像继承原测试结论。

## 5. 限额与失败边界
唯一明确容量增量是 ROOT 已批准路径数 320→384：327 固定输入之外余 57 个有界观察位置；单文件 8 MiB、每快照 64 MiB、成功 XML 8 MiB 未增。
原 source 加六个不变快照已 35,584,318 B；日志/JSON/patch 另计，故不能套旧 16 MiB 接收器。候选没有宣称 aggregate ZIP 硬上限，必须按实际归档成员、压缩/解压字节制定收件预算。
90 分钟 job / 79 分钟 gate step、共享 4500 秒命令窗、build 1800 / test 1800 / fix 600 / fmt 120 / short 30 均与原门同；命令准入受绝对剩余时间约束。
每命令独立 process group、TERM/KILL 合 2 秒；未确认 group 消失时禁止后续命令。finally 另有 90 秒捕获窗口，只在 source 准入及清理已确认时进行。
最终 publication 与可能阻塞的文件 I/O 仍受外层 step/job 管理；上述静态预算不保证本次四 crate 能在时限内完成。8 GiB 空盘仅观测，非 reservation。
短独占 /tmp/ht-*、私有权限和最长 24 字节检查保留，build/test 线程配置为 1；不宣称物理内存或 aggregate CPU 的硬限。
失败 JUnit 的 finally 保留路径沿旧，8 MiB 是成功验收门而非失败原件删除/截断门。未知成本、超时/清理失败及未开始阶段不填零成功。

## 6. 结论范围
可交 ROOT 依既有权限核准唯一正常新 push；本审阅未作 H、候选 AST/import/编译/测试/进程，也未操作 tree/commit/ref。
没有新实际 JUnit、case 总数、wall/CPU/RSS、fix/fmt 或归档大小。旧任何 queued/失败/成功事件不能替代本 e096 的实际结果。
