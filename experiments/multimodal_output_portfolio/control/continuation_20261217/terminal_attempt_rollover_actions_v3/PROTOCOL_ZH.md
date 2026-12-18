# Terminal attempt rollover V3：固定源码的完整 Agentd 工程门

状态：源码候选和固定输入已静态核对；未 AST、import、编译、测试、fix、fmt 或触发。ROOT 独立审查后负责唯一新 push，旧 aeea/private/ledger/cache 事件与结果原样保留。

## 1. 本次固定身份与真实范围

固定 source=ca42f670e3e2501363d22f952df578a314290b14，tree=7ce64db75d0180d7a24c036e37cf5c96f3d30d17。
fmt base=856d7e28dbc5bc5a542535f05688f4f2808e360e，仍取 Stage1 源提交的真实父提交：Stage1/config 源尚需本次完整格式检查，不能仅取 aeea 而漏掉其既有改动。
正常 Git compare 的实际结果为 ahead 16、behind 0、233 个变更路径，其中 28 个为 Agentd Rust；其余路径无新增 formatter owner。完整原 compare 随包保留，运行时重新查 merge-base、rev-list、全树 NUL diff。
固定源包含 Stage1 e0f8ab928a7464c4e1c8e638e5532c93d2d2fa08、config aeea160d0d9070dc733fea2496d15cb8d928bbb7、capacity 73078e959cacb4b0fe6c97b9e9cd854ce64a59fa 和 final legacy 3c00c8d63d0bfe1f110ba32570d3d20d2eac9628；prompt cleanup fc46 与 rollover V3 ca42 均已真实应用到本次固定源。
未派发 3c00 候选保持历史；fc46 已发事件 be456d9cdef0b96e3eaf74186ad04a779a609183 / run50406283311 原样保留。本次因新增 V3 产品源只准备另一个独立 push 门，不改、取消或 rerun 旧事件。
旧 settlement 门的 source=aeea、event=c2e51d213ec84097d7956461fc4071d5ce3b1c8f 保持原样。本门产品源码已有实际变化，不是对旧事件 rerun。
工程 checkout 的 HEAD 必须等于本次 GITHUB_SHA；产品 checkout 必须等于固定 source/tree；两种身份不混用。
新 workflow 只监听本目录 RUN_ACTIONS.json；专属 concurrency、cancel-in-progress=false，研究分支、仓库、push 和 attempt=1 门保持。
作者仅交付源码/静态依据，不操作 refs、触发、取消、替换其它 run。

## 2. 完整工作区与输入针

保留原 .cargo、完整 codex-rs workspace、全部 docs、scripts 及根 AGENTS/justfile；不改 Cargo.lock、feature、nextest profile、原测试或产品源码。
86 项固定输入共 1,333,478 B：沿旧 fc46 82 项，完整 fc46→ca42 compare 证明 74 项未变、8 项更新，另加 4 项新源；12 份 V3 源已从固定 ca42 正常完整读取、独算 SHA256/Git 并与产品交付一致。旧 82 项的既有全字读取与前一差分证据原样保留，不冒称本次又逐取全部 86 份。
28 个实际变更 Rust 路径全部在表内；86 项只是完整 Git tree inventory 以外的重点固定输入，不是裁剪编译闭包，也不表示全依赖已经逐行语义审计。
编译期 include_str! 的 module_catalog.rs 与 docs/modules/MODULES.json 两针和全 docs checkout 均保留，避免已实际发生的缺输入编译失败。
根 AGENTS.md=faa57cc0db48123e1011f1eb47692cd3bbbcfc3a 已读；3c00 下 9 个相关嵌套 AGENTS 正常 404 原回执保留，至 fc46、再至 ca42 的完整 compare 均无 AGENTS 变动。
Ubuntu 24.04/x86_64；CPython 3.12.16、Rust 1.96.0 含 rustfmt/clippy、just 1.51.0、cargo-nextest 0.9.143；四个 action 完整 SHA 与旧门一致。
原 local nextest profile、分组和 retry 保留。JUnit 最终成功不代表每一次自动 retry 都成功，必须接收完整原日志。

## 3. 四阶段实际命令

1. 在同一产品 checkout、新独立 CARGO_TARGET_DIR 执行 cargo build --locked -p codex-cli --bin codex。
2. 对实际 debug/codex 全字节核 SHA256/Git，执行真实 --version，再将此同源文件路径交给原 CARGO_BIN_EXE_codex 解析。
3. just test --locked -p codex-hepta-agentd --success-output immediate：完整 crate，无表达式过滤、无跳过旧失败或 cfg/feature 修改。
4. 必须 just fix -p codex-hepta-agentd，然后 just fmt --base 固定 base；测试后不重新运行测试冒称同一 source 的证据。
fix 的原 recipe 是 cargo clippy --fix --tests --allow-dirty；编译 tests 不等于重跑测试程序。
CLI 构建不伪造 release identity，实际源码/命令/target/完整产物字节与版本单独记录；拒绝继承 CARGO_BIN_EXE、release overrides 或 Bazel runfiles。
Bellman 等依赖按原 workspace 正常编译，本门没有另选 Bellman unit suite，也不声称六条 numeric 原行重新产生。

## 4. 全部 JUnit 与 23 项必要叶

旧门 12 项必须完整保留：原 native sink→fit→publication→load→current use、两项 process-memory、Stage1 六项 store 与一项真实 native settlement、config 两项真实 native。
另要求 capacity V2 的两个必要叶：v2_sixteen_attempts_preserve_caps_and_read_only_versioned_recovery，以及 v2_header_cannot_be_downgraded_to_a_v1_witness_scope。
保留 prompt 的 clear_turn_preserves_pending_nonfinal_and_final_history_across_reopen，旧 15 叶全部不删；再加 V3 七个真实文件/状态测试与一个 native rollover/resume 全链叶，合计 23 名及真实源定义列入 RUN。
八个新叶逐一来自 ca42 的实际源：七个 lifecycle tests 覆盖分段、旧版本只读、pending/unwitnessed/partial、原字重读、未见证 boundary、527 总界与字节先耗尽；native 叶保留原签名链，并测试真实 fit 后 roll、恢复 held 和显式 resume。
每名在 codex-hepta-agentd binary 下按唯一 leaf 匹配，保留原 classname/name/time 属性；完整源码和测试语义未由本门改写。
新 legacy 裸入口/嵌套/同 ID/只读恢复检查处于真实完整 fixture，不另造过滤子集；完整 crate 的其它旧用例和 integration binary 也必须通过。
原 JUnit 路径为 source/codex-rs/target/nextest/local/junit.xml；独立 CARGO_TARGET_DIR 不改变该 nextest store 位置。
启动前拒绝已有 XML；运行后全部 testcase 不得有 failure/error/skipped，实际 Agentd unit binary 非空，23 叶唯一且通过。
总 testcase 数预先为 null，只能从实际完整 JUnit 观察；不把 23 叶或迁移调用数量冒称总测试数。
本次固定 Linux；不把本门结论外推到其它平台。

## 5. 原有生命周期与明确预算

job 90 分钟，gate step 79 分钟，helper 共同绝对命令窗口 4500 秒；全部与已审旧门相同。
CLI build 1800、完整 test 1800、fix 600、fmt 120、其它命令 30 秒；各次 timeout 取单项上限与共同剩余窗口较小者，四阶段名义合计 4320 秒，不能分别重置总窗口。
每次 wait 留 5 秒，属主进程组 TERM/KILL 清理至多 2 秒；任何残留或不确定观察阻断下一命令。
finally 的 source snapshot 与 binary 再读共有另一个 90 秒窗口；4500+90=4590 小于真实 gate 4740 秒，剩余 150 秒不是 Python/hash/fsync/JSON 工作时间已被证明的上界。
Python 没有独立整进程 alarm；真实 79 分钟外层覆盖实际收尾，90 分钟 job 同时覆盖 checkout/setup/upload。硬取消可能只留下已写前缀，不能保证最终 receipt/ZIP 存在。
14 个生命周期/IO/核验函数逐字复用；没有增大任何预算、并行数或引入自动重复命令。
CARGO_BUILD_JOBS、NEXTEST_TEST_THREADS、RUST_TEST_THREADS 均为 1；不宣称物理 MemoryMax、cgroup 或 aggregate CPU 硬限制。
TMPDIR 仍由 tempfile.mkdtemp(prefix=ht-,dir=/tmp) 创建短私有目录，路径<=24 B，检查属主/mode，不使用共享固定目录。
临时内容不归档，保留其实际路径/mode/uid与 CI job 生命周期；不是持久训练存储。

## 6. 原件与后处理

每个命令保留 argv/cwd、原 stdout/stderr、真实退出码/超时/进程组观察；四阶段区分未启动与已完成/失败。
构建前、测试前、测试后、fix 后、fmt 后和 finally 保存实际 source 字节、NUL status、完整 binary patch 和 SHA。测试后必须仍为固定 clean source。
fix 普通非零也保留变化并允许 fmt，但最终 gate=false；超时或清理不确定不继续。门失败时也尽力保存原 JUnit。
fix/fmt 允许变化仅 Agentd crate 的 src/*.rs；禁止未跟踪文件、其它 crate/Cargo/profile/测试选择等变化。全量真实差分由 ROOT 另审，不自动应用。
postprocessed_content_tested 始终 false。若 Clippy 有行为改动，必须另审实际 diff 并决定新的固定源码测试策略，不能把本次测试前通过套到后像。
manifest 不含自身、work/cache 或外层 workflow 元数据；完整 ZIP 接收须核这些外层原件、清单、CRC、逐件身份，不能只看绿灯。

## 7. 验收边界

成功必须真实 CLI build/identity、whole-crate tests/全 JUnit、测试后源不变、fix/fmt 零退出、完整 final snapshot 和范围内变化；任何失败保留原状态。
产品限定为附带 attempt store 的五个训练入口要求显式 ID；没有 store 的旧兼容路径仍存在，不能宣称全系统所有训练均已迁移。
V1 8 次、显式 V2 16 次及其永久只读恢复保留；V3 默认恢复 held，只能显式当前 checkpoint resume，满段另需显式 roll，旧已见证 boundary 查询不开放写许可。
V3 为 16×16 ID、527 witness、1 MiB JSON frame 加 36 B、16 MiB journal；真实字节上限可早于计数耗尽。unknown、原 Err/partial work、原权限及旧 working_bytes 缺测语义不变；没有新增 grants、零成本假值、自动重训或全局 NDU 性能证明。
