# main554 真实十文件验证 V3

## 状态与唯一对象

SOURCE_ONLY。本代理没有运行 Rust、候选、H、CI 或 workflow marker，也没有修改任何普通 Git ref。本地 executor 曾明确 offline，期间没有反复探测。原 e668 版本的静态材料化 f6bc43 返回 0，那个 AST 结果只覆盖旧三源。当前 scoped-effects 后继独立静态 exec 1f004e 返回0：四 Python 仅 AST、JSON/helper/marker 和 YAML BaseLoader 共16连接检查通过；保存7份实际源码读回与完整收据。没有导入或执行控制入口。控制入口/候选导入/Rust/CI 仍为 0；可审源码和精确后像已完整保存为 Git 对象。

固定完整基线为 554cf8e37c88f82c3cb5f9df3b9216c7403ff2b1。生产分支为 research/ndu-production-binding-282018-r399-v1；Root 最新确认头 f9ecbea454eca01ac65b4b2d388663b95b0fa075，已包含原三个修复后像及七个 exporter 后像。V3 控制源必须由这个已确认头正常 CAS 分阶段发布；实际 marker 在全部控制源回读通过以后单独提交。

十目标原字包 0a20870ac77b819d90d54fb17d9bb84d4c6e0d70（399865 B / e2f41160b106aee08b5ac1a68960c972906749259c135abf4faf79bba32fd73f）包含 8 个真实已有文件的前后像和 2 个新增文件的后像。前两份输入包分别为 7a2c30fb… 和 331f41f…。所有生产 Rust 后像原字不改；不存在的前像使用明确 null + before_absent，绝不伪造空文件或空 blob。

原 V1 失败 53267873539、原 V2 失败 53271964125 均保留原身份。原 V2 TEST 成功，FIX 命令返回 0，随后 AFTER_FIX 拒绝两个额外 tracked artifacts Rust 改动，FMT 未进入。V3 是新增 exporter 后的独立正常验证，不能重发、rerun 或替换这两个原运行。

## 正常门与覆盖

一次 TEST：
`just test --locked -p codex-hepta-agentd -p codex-hepta-infer-worker-host`

TEST 成功后一次 FIX：
`just fix --locked -p codex-hepta-agentd`

FIX 成功后一次 FMT：
`just fmt`

保持原 justfile、nextest 配置和 retries=1。没有外层重试、跳过失败、挑选新例、cargo update、额外 --all 或修改锁文件。TEST 未成功绝不进入 FIX；FIX 未成功绝不进入 FMT。FIX/FMT 后没有自动重跑 TEST。完整记录 tested 字节和最后 formatted 字节，两者分开。

V3 将三份 learning-artifacts 修复作为完整源基线的一部分编译，但本次 TEST 选择的是 agentd 和 infer-worker-host，不声称再次执行 learning-artifacts 单元测试。原三个修复的实际测试结论仍归属于对应独立 V2 原运行。

## 两个真实 checkout

control 是精确本次 push SHA 的稀疏 checkout，只用于读取不可变控制源、marker 和全部十后像；persist-credentials=false。validation 是固定 main554 的完整 checkout，fetch-depth=1，不能以稀疏目录或只有源片段的目录代替。

validation 先核完整 HEAD/tree、clean status、完整 index、原 build inputs 和所有真实前像。逐文件复制完成后只 stage 固定十个路径，保持 HEAD 为 main554。TEST/FIX/FMT 均在这个真正 dirty checkout 的 codex-rs 中运行，所以原 formatter 看得见改动；不能从已提交后像的 clean checkout 冒充覆盖。

## 新增文件的最小控制修复

原 V2 的 BASE exact_read / replace_exact / M-only status 对两个新增路径必然拒绝。原 e668 V3 修复这一范围并纠正旧 two-files 标签；本后继完整保留：

- BASE 用一条固定 `git ls-tree -z --full-tree BASE -- path1 path2` 保存完整双流，并要求零返回条目。不是通过失败退出或默认缺失推断 absence。
- 两个目标另外做真实 lstat 缺席观察；所有 checkout 到父目录的命名祖先必须是实际目录，缺席读取前后完整身份相等。absence receipt 单独保留；没有零字节假前像。
- 复制前再次观察缺席，比较原目录 dev/ino/mode/nlink/uid/gid；允许本次其它正常文件复制造成目录 size/mtime/ctime 改变，完整实际字段仍保留。
- 以已打开父目录上的 O_CREAT|O_EXCL|O_NOFOLLOW 建立新叶子，绝不 replace 已存在的新目标。每次成功 write 即更新已写 bytes/SHA；file/parent fsync 与 close 的首错/次错均保留。失败不删除、不覆盖、不自动补写。
- 写后用原 exact_read 完整回读、比较实际 file 身份与 postimage bytes/SHA。每个成功新增文件都有独立 creation receipt。
- status 对声明新增路径仍仅允许 A 或 AM；原八路径仍仅允许 M/ M/MM。额外文件只在本文新 FIX 契约下允许 unstaged M。任何其它 untracked、rename、delete、路径漂移都失败；完整 cached diff 在 STAGED 后不可漂移。
- FAILURE_AFTER 对尚未建立的新目标保留真实 absence receipt 和 mismatch；不会用 fake empty bytes 补齐。原错误优先，关闭/后续观察错误继续作为次错。

这些是新隔离 GitHub checkout 的具体创建及抽样路径身份规则，不声称抵抗任意同权限外部进程的目录替换事务。既有文件 replace_exact、kill/reap/dual-EOF 和 evidence 写前上限不变。command 只新增有界已保存普通文件 stdin 支持，仍由同一 supervision 管理。

## 正常 FIX/FMT 的后继作用域

完整规则见 POSTPROCESS_CONTRACT_ZH.md。运行前读取固定 main554 的 agentd tracked Rust catalog；仅 FIX 后允许该集合内额外既有 Rust 修改。FMT 的作用域固定为 BEFORE_FMT 已完整保存的 dirty 路径。跨包、删除、额外新建、mode 改变、HEAD/index逻辑暂存或锁文件/构建输入漂移均拒绝。额外 before 原字从固定 Git blob 完整取回，标注读取发生在 FIX 之后；实际 after 原字和每阶段完整 diff 单独保存。TEST 资格只归属于其原输入，不转移给后处理后像。

## 预算与留证

沿用 V2 全部资源数值：工作时钟 2400 s（从 setup 前开始）、TEST 1800 s / FIX 480 s / FMT 120 s；每个 child RLIMIT_AS 8 GiB；每阶段可用磁盘至少 16 GiB；完整 CLI 双流总帽 32 MiB；证据硬总帽 64 MiB，最终保留 2 MiB；原监督器 drain 与 wait 分别有 5 s 界（不称合计 5 s），失败保存 grace 30 s；GitHub job 45 min、运行 step 42 min。

128-command 上限不变。固定成功路径是 4 次 source/marker Git 检查 + 11 个版本命令 + BASE 9 个命令 + STAGED 8 个 + git add 1 个 + 六份 phase 前后 snapshot 各 7 个 + 三正常门，原版共 78；新增 catalog 一次及全生命周期至多一次 cat-file batch，正常上界 80。允许一次 FAILURE_AFTER 的 7 个查询，总上界 87 < 128；若 batch 首次发生在失败观察中，仍计同一个全生命周期的一次额度。这只计外层 Controller.command；原 just/nextest/formatter 内部命令不被误算为这张固定表的额外独立菜单。

64 MiB 是执行时拒绝上限，不由有限文件数推断任意运行一定能完整输出。达到上限时只保允许前缀、锁存留证错误，不再进入下一正常副作用。完整 JUnit 如已产出仍沿原 16 MiB 单件上限；失败观察不等于 JUnit producer 已完整完成。

保留完整原外层 stdout/stderr、真实 returncode、双 EOF、process-group absence、所有 HEAD/index/status/diff、十源每阶段观察及源前后 pins。既有 wrapper 不总暴露其内部成功 child 原始双流，本合同不额外声称全保了它们。RLIMIT_AS 是逐进程界，不是 aggregate cgroup 界；GitHub job 是外层生命周期。

## 发布与接纳

新的 workflow 只由本分支精确 V3 marker 路径 push 触发，run_attempt 必须 1。marker sole parent 必须等于其 source_commit，事件 before 同值，且 parent 中 marker 不存在；唯一 launch commit 只改 marker。模板 source_commit=null，不能直接启动。

Root 审完源码/差分/静态结果后，按 STAGING_REQUEST 分阶段发布，逐字回读全部文件；之后只把模板 source_commit 填成实际最后 source-stage commit，再决定独立一次 marker。这个 SOURCE_ONLY 请求不是 launch 授权，也不自动运行 GitHub Actions。

最终接受须同时取得正常新 run/job、完整外层双流、artifact 全件、RESULT 原字、完整十目标与所有额外目标的 Git baseline/实际后像/index/diff、三个 phase 的真实成功及 source-after/retention 接合。失败/UNKNOWN 原样保留；早期某个命令成功不把整体提升为 PASS。当前尚无 V3 实际结果，也未声称 formatted。
