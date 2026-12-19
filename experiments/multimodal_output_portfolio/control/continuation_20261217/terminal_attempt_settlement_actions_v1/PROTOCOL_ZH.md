# Terminal attempt：固定源码的完整 Agentd 工程门 V1

状态：候选源码与静态输入绑定，未 AST、import、编译、测试、fix、fmt 或触发。本门须由 ROOT 最终审查后单次新 push；既有 privateV2、ledger、cache 任务保持其原事件和真实结果。

## 1. 固定产品、真实差分与独立事件

固定 source=aeea160d0d9070dc733fea2496d15cb8d928bbb7，tree=8f54a4775a308bfee311f58c44e4ef1d1e839ec8。
fmt base=856d7e28dbc5bc5a542535f05688f4f2808e360e，为 settlement 源提交的真实父提交。
正常 Git compare 将 base 到 source 解析为严格 ahead 2、behind 0：16 个 Agentd Rust 路径和两个合同。完整原 API 回执随包保留；运行时仍使用真实 Git merge-base、rev-list、全树 NUL diff 逐项重验。
Stage1 是 e0f8ab928a7464c4e1c8e638e5532c93d2d2fa08；自动 config 是 aeea160d0d9070dc733fea2496d15cb8d928bbb7。
工程事件 HEAD 与产品 source 分开：工程 checkout 必须等于 GITHUB_SHA，产品 checkout 必须等于固定 source/tree；禁止把后续文稿或 runner 的事件 HEAD 当产品源码。
新 workflow 仅监听本目录 RUN_ACTIONS.json 的 push；专属 concurrency、cancel-in-progress=false；仓库、研究分支和 attempt=1 门不变。
本作者不修改 refs、不触发、不取消、不重发任何旧 run。旧 privateV2 的完整失败或排队状态不被本门覆盖。

## 2. 保留完整真实编译环境

保留 .cargo、完整 codex-rs workspace、全部 docs 和 scripts，及原根 AGENTS/justfile；不裁成小 workspace，不改 Cargo.lock、feature、测试源码或 profile。
78 项固定输入共 1,193,634 B 已从实际 source 正常逐文件读取并独算 SHA256；它们补充完整 Git NUL tree inventory，不能冒称全部依赖逐文件语义审计。
保留原 68 项输入路径；其 59 项原 tuple 不变，9 项按真实 source 更新；新增 7 项 Agentd 源和 3 项 Neuron/witness 直接依赖。
编译期 include_str! 的实际 module_catalog.rs 与 docs/modules/MODULES.json 两针、全 docs sparse scope 都保留。
适用根 AGENTS.md=faa57cc0db48123e1011f1eb47692cd3bbbcfc3a 已读；固定 source 的 9 个相关嵌套 AGENTS 正常返回 404，另保原回执，不自造规则。
正常 Ubuntu 24.04/x86_64，CPython 3.12.16、Rust 1.96.0（rustfmt/clippy）、just 1.51.0、cargo-nextest 0.9.143；四个 action 完整 SHA 沿旧已审 workflow 不变。
现有 nextest local/default profile、重试与分组不变；保留完整 JUnit 和日志，最终通过不等于每一次 retry 都成功。

## 3. 四个真实阶段

1. 同一 checkout 和新 CARGO_TARGET_DIR 执行 cargo build --locked -p codex-cli --bin codex。
2. 对真实 debug/codex 完整字节取 SHA256/Git identity，实际 --version；将该同源产物路径交给原 CARGO_BIN_EXE_codex 解析，不以另一个二进制代替。
3. just test --locked -p codex-hepta-agentd --success-output immediate：完整 Agentd crate，不使用表达式过滤、不跳过旧失败、不删 cfg、不增加 feature 来改变原默认产品入口。
4. 必须 just fix -p codex-hepta-agentd，再 just fmt --base 固定 base；不把 fix/fmt 后内容重新测试后混称测试前 source 的证据。
原 just recipe 的 fix 是 cargo clippy --fix --tests --allow-dirty；这不是重跑测试程序。
Bellman 仍作为真实依赖参与需要的编译，本门不另选 Bellman unit suite，不要求或声称六条 numeric 原行。
固定普通 CLI 构建不注入 release identity；原无绑定构建语义保持，实际源码/命令/路径/字节证据另列。

## 4. 必需用例和 JUnit 范围

原 native sink→bound fit→publication→load→current use 必须保留；原 process-memory budget/parser 两叶也必须保留。
Stage1 六个 store 叶及一个真实 native settlement 叶，加 config 两个真实 native 叶，共 9 个新增必需叶，全部在 Linux 实际编译条件内。
完整 12 名及其真实源函数位置在 RUN 中；名字只按唯一 leaf 匹配，保存原 classname/name/time 等属性，不猜 nextest 路径的格式。
原完整 JUnit 路径为 source/codex-rs/target/nextest/local/junit.xml，独立 CARGO_TARGET_DIR 不改变此 nextest store 默认位置。
启动前拒绝已有 XML；运行后全部 testcase 均须无 failure/error/skipped，实际 Agentd unit binary 非空，12 叶逐一唯一且通过。
其它原 crate 测试和 integration binary 同样在真实命令及全 XML 验收内；总测试数事前留 null，不能用静态 9 叶推算整个 crate 数量。
非 Unix 的产品/测试范围不外推；此次固定 Linux 门不声称其他平台通过。

## 5. 生命周期与总预算

沿已审 privateV2：job 90 分钟；gate step 79 分钟；共同绝对命令准入/等待窗口 4500 秒，从 helper 开始计。
CLI build 上限 1800、完整 tests 1800、fix 600、fmt 120、其它命令 30 秒，均取单项上限与共同剩余窗口较小者；四大阶段名义 4320 秒，不是四个独立可重置总预算。
每次 wait 预留 5 秒，属主进程组 TERM/KILL 清理至多 2 秒；残留或观察不确定禁止下一命令。
最终 source snapshot 和 binary 再读共有另一个 90 秒观察窗口；4500+90=4590 秒，低于真实外层 gate 4740 秒，余量 150 秒用于 Python 收尾。
这 150 秒是外层差额，不是对所有 hash/fsync/JSON/publication 工作耗时的证明；Python 非命令工作没有另设整进程 alarm。真实 79 分钟 step 包含所有上述实际耗时，90 分钟 job 还包含 checkout/setup/upload。
若硬取消发生，可能只有已写日志/阶段原件；不能假称最终 receipt/artifact 总会存在。原 wait/cleanup/snapshot 函数逐字保留，未扩展预算。
单 CARGO_BUILD_JOBS/NEXTEST_TEST_THREADS/RUST_TEST_THREADS；不宣称物理 MemoryMax、cgroup 或 aggregate CPU 硬限制。
短 TMPDIR 为正常 tempfile.mkdtemp(prefix=ht-,dir=/tmp) 的新私有目录，长度<=24 B；不共享固定路径，不修改系统全局 TMPDIR，目录原路径/mode/uid入回执。
其内容不归档、生命周期由 CI job 管理；保留相关限制，不把它当持久训练存储。

## 6. 原件、失败与后处理

每一真实命令保存 argv/cwd/原 stdout/stderr/退出码/超时/进程组观察；四阶段区分 not_started、完成和超时。
构建前、测试前、测试后、fix 后、fmt 后及 finally 保存实际 source 字节、NUL status、完整 binary patch 与 SHA。测试后必须仍为原 source clean。
fix 常规非零仍保留其变化并允许 fmt，最终 gate=false；超时或清理不确定不继续下一阶段。JUnit 即使门失败也尽力按原字保留。
fix/fmt 允许变化仅 codex-rs/hepta-agentd/src/*.rs；不允许未跟踪文件、其它 crate、Cargo、authority/profile/测试选择等路径变化。全部真实 diff 由 ROOT 人工审后另决定采用。
三个旧必需叶与九个新叶均不因格式化被移除；工程本体不编辑产品 Rust。
postprocessed_content_tested 始终 false。Clippy 的行为改动必须另审并决定新源码测试策略；本门成功不能自动批准后处理行为或生产发布。
原 manifest 排除自身、work/cache 和外层 workflow 元数据；外层 outcomes/context/校验另件保留，完整 ZIP 接收时须统一核清单、CRC 和每个原件。

## 7. 验收和科学边界

成功须真实 CLI build/identity、whole-crate tests、JUnit、测试后源不变、fix 与 fmt 零退出、final snapshot 完整且所有变更在范围内；任一失败保留原状态。
本门不能证明所有 legacy 训练已迁移、未知成本为零、完整资源收费、崩溃后可继续训练或全局 NDU 改善。
新 settlement/config 合同保留只读恢复、unknown、原错误/部分 work、当前 owner 权限及旧 working_bytes 未观测语义；工程通过也不新增 grants。
目前仅静态候选；ROOT 最终检查 fresh HEAD/文件前像后负责唯一发布触发。
