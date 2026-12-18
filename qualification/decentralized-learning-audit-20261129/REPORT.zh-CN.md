# Hepta / Trillionnium 去中心化在线学习审计

研究截止：2026-11-29。本文区分当前主干、候选分支、实际执行结果与尚待验证的设计。

## 结论

“用户使用其他 agent 时，把获准使用的可见轨迹转成训练材料，训练独立的 Hepta Cells，再通过稀疏通信和持续学习形成能力网络”是可行的研究与工程方向。当前代码已有相当多真实组件：持久化 ledger、独立签名证据、数值更新、模型工件、回滚、运行时授权与若干原生消费路径。

但现有证据没有证明三个更强的结论：用户数增加会自动提高独立模型能力；增加 cell 会自然形成有效且稳定的神经组织；最新权重编辑可以在相同质量、完整成本下普遍替代 BP。当前最缺的是跨组件的真实生产调用、共同表征与可测的学习规则，以及经独立使用验证的收益。

本次发现并实施的是可复现的代码修复。测试、局部性能提升、论文结果和全系统目标分别记账，不能互相替代。

## 1. 审计范围和版本

| 仓库/范围 | 固定身份 | 审计结论的适用边界 |
| --- | --- | --- |
| Hepta main | `4e7e4be101d6ef01421cb78c07312d1bc42262d5` | 完整递归目录 12,333 项；目标链路源码、调用关系、相关测试与合同核查。并非声称逐行读完全部文件。 |
| Hepta 学习候选 | `4652aa8f8c51fe6cfb5ae9cc9b54db7646c2117e` 等明确标识的 PR | SDK capture、opaque teacher、持续学习实验中的多项代码尚未进入 main。 |
| Chain main | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | 不等于最新 HIA / useful-cell 候选已部署。 |
| Chain useful-cell/PFT/payment 候选 | `86a222a1934da230228b06388020ac9535e87c7a` | 原生数值验证与开发结算合同已有实现；生产共识资格仍未成立。 |

本地 Rust 验证记录精确输入、实际工具链和缩小工作区的范围。全仓、多平台、Bazel、真实目标机器与托管 CI 均以各自结果为准，不从单 crate 通过推断全仓通过。

## 2. 本次修复与尚未通过的工程验证

### 2.1 Cell rollback

[Hepta #7393](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7393) 修复两点：首次成功但回执丢失后，同一回滚请求重试被误判为 CAS 冲突；标记为恢复旧版本的 bundle 可携带不匹配的新参数。

修复把原操作的幂等识别放在当前 head 冲突判断之前，并对回滚目标的 adapter/head、共享基座、状态 schema、优化器 lineage 和 manifest 做精确绑定。原反例 2/2 失败；修后两个回归通过，相关 crate 115 项通过，保留 1 项原有 process-worker 忽略项。后者由另一个 kill/reopen 测试调用，不能将其写成 116/116 普通测试。

### 2.2 开发 receipt 的评分来源和资格字段

[Chain #1035](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1035) 修复离线读回器：它曾接受替换的评分器文件身份，以及重新计算摘要后的错误资格/执行字段。现在使用确切 path→SHA 绑定、封闭字段集合及严格布尔语义。

开发测试 79/79、原生导出读取测试 26/26 通过。原三份开发付费 capture 保持可读。这是 receipt 完整性修复；没有证据表明原问题已能绕过实际链上奖励或共识授权，不能夸大。

### 2.3 回滚评估者的历史角色隔离

[Hepta #7397](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7397) 修复 selection 返回值丢失原 generator/observer 身份的问题。原代码只把 rollback evaluator 与 selector 比较，允许原生成者/观察者换 Evaluator 角色，或由同一 controller 的新身份授权回滚。

修复保留经验证的来源身份，检查 principal、credential、signing key、controller 和上下文。历史来源证据过期后，独立的新 evaluator 仍可回滚；历史身份也不会因过期消失。最初三个回归 1 通过、2 失败；最终 5 个新回归及原测试共 122 通过、0 跳过。测试 lint 前置清理单独位于 [#7396](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7396)，没有更改断言或 lint 政策。

### 2.4 数据集冻结与消费语义冲突

真实 `LedgerWriter` 按目标 objective 收集 authenticated decision/outcome/credit；下游 `against_ledger` verifier 却要求来源等于全部 active 事件。加入 retrieval assignment 或另一 objective 后，合法 owner receipt 被拒绝。另一方面，仅重新计算 receipt 自身摘要，错误的 cut、水位、结果计数及截短 frontier 可以被接受。

最小修复复用原 `freeze_dataset_from_ledger` 重建完整 expected receipt，精确比较 frontier、source set 和所有派生字段。没有将规则放宽成任意子集。六项新回归原来 1 通过、5 失败，修后全部通过；ledger 共 124 通过、1 原有目标主机专用忽略项；eval 兼容测试 122 通过。完整测试 Clippy 的 226 处旧诊断和一处 Windows 专用调用另拆三个机械提交处理，原失败日志保留。最终两 crate 联合测试 246 通过、1 原有忽略项，包含测试的严格 Clippy 零错误；没有改断言、ignore 或 lint 政策。

此校验证明的是与 owner 确定性投影一致，不额外证明 receipt 曾被真实 owner 签发。签名与当前授权仍由既有调用链验证。

### 2.5 实际原生 CI 暴露的执行前置与生命周期问题

这些修改分别保存在 [#7404](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7404)、[#7410](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7410) 与 [#7423](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7423)。它们是可运行学习系统的工程前置，不等于学习能力或 Useful Work 已成立。

- 终端输出改为由真实 producer 在广播前保存有界累计历史，防止后订阅者丢失已经输出的 HEAD；保留原双缓冲上限、流配额和宽限期。Bash snapshot 仅在已有恢复脚本的命令上加 `--norc`，避免重复执行启动文件。Guardian 通知先注册再检查请求，queue 等待真实持久结算，均保留原 deadline。
- Windows stdio fixture 使用小型真实 cmd 子进程，保留原一秒初始化期限。原生 Windows shard 3 实际编译并通过原 exec-server unit target；同一后续 Mac ARM job 中，原转发测试通过，耗时 16.7 秒。不同测试和主机的结果分别记录。
- Scoped native runner 按实际消费包构建所需 CLI、code-mode host 和 RMCP 二进制，核对 Cargo owner/target/source/profile 与真实 target directory；143 个包和四条原测试命令不变。真实 unchanged helper 完成了一次 RMCP 组件构建与原 resources integration：1 通过、0 失败、0 跳过。[完整命令、24 项原始记录和报告](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f6b26ad29bd6e83ec06d19f4b017eb2c2b09dccc/qualification/runtime-component-20261129)。这不代替整个 143 包矩阵。
- 同一次组件验证中，测试前和原 nextest 测试结束后的同路径二进制 SHA 确实不同。因此制品预检只证明预检时点，不构成实际 spawn 字节的不可变证明，也不是 PoUW 证明。
- FinalUse 正例改用小型真实 issuer 进程，仍由原签名 fixture 发 grant，并保留连接进程在交换前后的身份与可执行文件核验。原 `ed6f5351` tree 的 musl job 实际执行新 integration 并通过，GNU 对应目标为 cached PASS。完整失败重试记录与成功摘要均在[原生证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5af43fdcaeabf30328b4768cd5f617ec9c89db04/qualification/infer-issuer-fixture-20261129/native-linux-original-head)中；不能把缓存命中当作第二次独立执行。
- Mac daemon 产品测试随后出现无操作上下文的 ENOTCONN。修复去掉换行分帧协议不需要的三个客户端半关闭前置，保留完整写入、响应验证及原断言，并加错误上下文。原日志不能证明具体哪个调用失败；本地候选确实编译，但因 AF_UNIX 创建被 EPERM 拒绝而未通过运行测试。[原失败、实际本地结果与审阅证据](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/700df0e4b8771354ecf8ba347ed36fce1305ce6e/qualification/daemon-frame-portability-20261129)。

后续 #7404 `700df0e4` 的原生 Mac ARM job [141426561002](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46288442631/job/141426561002) 实际执行 daemon 产品测试并通过（0.7 秒），转发测试也实际通过（45.3 秒），均非 cached。job 检出的 merge `f27fac0a` 完整 tree 与 `700df0e4` 相同。原 app-server zsh-decline 两次失败后被原重试机制覆盖，仍记录为 FLAKY 2/18。另一个新队列案例的结算边界与 Guardian 失败诊断已独立发布为 [#7430](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7430)，源码 +20/−1：保留原断言，增加使用原 10 秒 READ_TIMEOUT 值的结算阶段，不把 turn/completed 当作 SQLite 已提交的证明。

当前候选仍包括 #7404 `700df0e4`、#7410 `f6b26ad2`、#7423 `5af43fdc` 与 #7430 `b81713c2`。完整 tree 已读回核对；一个原生目标通过，不代表其余平台或整条 CI 已通过。Windows shard 4 的文件系统案例报 1326，cargo-deny action 失败但完整日志尚不可读、内部原因仍 UNKNOWN。临时 base 上的子 PR 均未开启 auto-merge。旧 head 的通过不传递给新 head，失败、受限、cached、flaky 和取消的执行分别保留。

### 2.6 Chain Legacy successor 的已验证算术复用

[Chain #1037](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1037) 是以 #1035 的 `9c1d9e310caf7ce859b374965f4debcd83d78938` 为唯一父的独立 draft，head `1380c06d25f35f1fe6e6d7ceda4b13ecfe378cfd`。生产修改只在已完成 M06、header/receipt-root 验证后，将适用的 Legacy snapshot 放入已有的有界历史算术缓存；原 AuthenticatedV1 路径保持。每次调用仍从真实 SQL 状态、规范 key/value 和 fresh root 开始，并保留最终 writer fence、packet、回滚及取消检查。缓存不是状态或权限的权威来源。

原反例中，第一个 successor 使用 CheckedApply，第二个却退回 RebuiltTree；候选的两个 successor 均使用 CheckedApply。最终 2 项新回归与 25 项原有历史、admission、reorg、writer-ABA、损坏回滚和取消重启测试，共 27 个不同测试通过。初次构建的 SIGKILL、最初 2 项失败、候选第一次 1 通过/1 失败，以及新测试误把 cold recovery 当成保持旧 live head 的断言修正，均完整保留。最终测试版本没有再做一次原实现对照，因此不将较早测试版本的 before 结果描述为最终版本的成对运行。

由于 store 身份属于现有源绑定合同，另对 6 份 current manifest 及其消费者做了精确传递更新；保留所有 frozen/historical 记录、原资格字段、门槛和断言。最终变更为 21 个源/绑定路径与 19 个证据路径。原控制套件的 319 个不同方法全部通过、0 跳过；根代理另行核对了 40 个实际叶变更，并用未变子树 SHA 证明没有夹带其他路径。完整[组件记录、源绑定验证和清单](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/1380c06d25f35f1fe6e6d7ceda4b13ecfe378cfd/evidence/legacy-successor-material-20261129)保留了每次真实结果。

这关闭了已指定的算术复用机制小项，不证明原 ARM64 四秒压力门已通过，也不是训练加速。SQLite loader-dir 的 UNQUALIFIED 状态仍保留。原 canonical-plan 完整检查曾因稀疏工作区缺少原 M00 文档而停止；后续只恢复确切原 Git 文件，继续原检查，不删链接或替换校验器。随后 exact-head 原 CI 的 ARM64 业务门实际仍失败，具体回执见第 8 节；依赖门的独立失败见第 2.10 节。

### 2.7 Windows 共享账户测试生命周期

[Hepta #7443](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7443)，head `7f4aa5ed5bad6facd99c3f556d2e7671b0b18742`，以 #7430 的 `b81713c2` 为唯一父。原 setup 使用两个固定 Windows 账户；完整 provisioning 会设置其密码，而不同 home 的单进程 singleflight 不合并这些操作。原 Windows job 中多个真实测试进程的生命周期重叠已确认，但日志没有记录足以证明本次 1326 必由密码轮换引起的具体时序。

修复仅将现有跨进程测试账户文件锁覆盖到遗漏的测试生命周期：6 个测试源文件 +76/−1，12 个新增 guard 调用覆盖 16 个实际调用场景。保留已有 3 个 guard 函数、146 个原断言、原线程/分片/时限、1326/1312 的原恢复次数，以及生产账户代码。四个 elevated unit case 保留既有进程锁在先、文件锁在后的顺序。完整 [源码证据与验证边界](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7f4aa5ed5bad6facd99c3f556d2e7671b0b18742/qualification/windows-sandbox-test-account-lock-20261129)随候选提交。

最后 `just fmt` 与 diff 检查通过；本地没有把 Windows 编译或运行记成通过。后续 19:16 UTC 的原 CI 观察显示四个原生 Windows 分片与 aggregate 全部 SUCCESS。shard4 的 filesystem-windows 目标非 cached 通过，19.9 秒；两个 sandbox bin unit 目标分别通过，76.7/77.8 秒。实际 checkout `a76431f4357e4d7ddbdc4319ff040b74beedea2e` 的完整 tree 与 `7f4aa5ed` 相同。同一 job 中另一个 encrypted subagent-notification 原测试失败后被原重试机制覆盖，保留 FLAKY 1/17；不描述为整套无失败。完整日志在[后续 CI 证据](followup-ci/CI_EVIDENCE.md)。这个测试修复也没有关闭生产环境中多个 home 同时 provisioning 的设计问题。

### 2.8 原生 CI 的后续真实结果

以下状态按 2026-11-29 19:01 UTC 的观察记录；[完整日志、逐字节清单及检查快照](followup-ci/CI_EVIDENCE.md)保留成功和失败，均绑定实际 checkout。

| 实际 source 与原 job | 观察到的结果 | 仍未关闭的部分 |
| --- | --- | --- |
| #7423 `5af43fdc`，Intel Mac job 141427844943 | FinalUse process integration 实际执行并通过，0.3 秒；其 host unit、issuer helper 和 infer binary 也通过 | 同一 job 的 13MiB forward write 在原 30 秒期限失败，Cloudflare affinity 用例等待 WebSocket 事件超时；整条 CI 失败 |
| #7430 `b81713c2`，GNU job 141437984732 与 ARM Mac job 141437984743 | 两个 job 成功；app-server/core 目标均实际执行，日志无 FLAKY。ARM Mac 的 environment 与 forward 目标也实际通过 | 同 head Windows environment 仍失败，Intel Mac 当时未完成；不把 Wine 执行称作原生 Windows |
| #7404 `700df0e4`，Intel Mac job 141426561010 | 完成；408 个执行目标中 407 通过、1 失败 | memory peer-truncation 失败保留；该受限审计范围未另开代理继续 |
| #7410 `f6b26ad2`，Intel Mac job 141427416480 | 完成；408 个执行目标中 406 通过、2 失败 | memory 目标两项失败；supervisord 五 agent 重启用例报 read timed out。core 与 app-server 原重试后的 FLAKY 也保留 |
| #7433 `bf1b8d13`，Windows shard3 job 141444133475 与 ARM Mac job 141444133409 | 前者旧 PowerShell stdio fixture 在原一秒期限失败；后者 supervisord 重启用例 read timed out | 这个研究分支没有继承 #7404 的 cmd fixture；不能称为新 cmd 修复的回归，也不能把科学实验完成当作 CI 通过 |

#7404 的 blob-policy 原 job 141426486273 曾在 checkout 前的 Fence 初始化失败。等原 workflow 完成、确认 head 仍为 `700df0e4` 后，只执行了一次官方单 job 重试。新 job [141453580813](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46288442631/job/141453580813) 于 18:51:29 UTC 成功完成；实际 checkout `f27fac0a6b8cd91fadfad1b7f396621ac2a078a3` 的完整 tree 与该 head 相同，原 blob 检查和 clean-worktree 检查确实运行。Fence 记录为 audit / observation-only，`protection_available=false`；不能把其 healthy 状态描述为强制网络阻断。其他失败未被这次重试消除。

当前 GitHub connection 对 main 的 classic branch protection 读取返回 403，没有因此换凭据或试图修改保护。cargo-deny 的 action 失败和日志读取失败分别记账，根因继续保持 UNKNOWN，不据此改依赖策略或批量重跑。

### 2.9 重连测试代理的物理连接生命周期

[Hepta #7446](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7446)，head `61f474fea179440fd47beef543c3834f10d43b43`，以 #7430 的 `b81713c2` 为唯一父。原 capability-discovery 测试代理在已建立的 WebSocket 连接出现未交换 close 的 EOF 时，会把该连接的错误传播出整个 listener。候选只让明确的物理连接终止错误结束这条连接，再接收下一条；JSON、其他协议错误和握手失败仍然终止测试代理。

新组件用真实 Tokio/WebSocket 先完成双向 JSON echo，证明握手与转发已进入稳定阶段，再分别触发上游或下游真实 EOF。两条原实现反例均失败，候选均通过；坏 JSON 与保留 opcode 3 的两项严格负测在前后都通过。原完整案例的首次断连注入、第二次九秒延迟、十二秒外层期限、恰好两次 discovery 的断言，以及生产八秒恢复等待均保持。生产源码未改；另外三个原测试函数体逐字节相同。

这里还暴露了一个必须保留的验证偏差：第二条标成 after 的命令虽选中了候选 manifest，却因两个同名工作区共用 Cargo target、相对路径和时间戳 fingerprint 而复用了旧 executable。它实际又执行了旧实现的 2 失败/2 通过，不能记成候选结果。确认实际二进制 SHA 未变后，只追加了一次使用全新独立 target 的候选执行；冻结源码、四个 case、lock、十二秒期限和零重试参数未改。真正的候选产生不同二进制，4/4 通过、0 跳过。总计保留 12 次实际 case：8 次旧工件、4 次新工件。

两个源文件、最终 diff、全部三批 stdout/JUnit、原 Windows 完整日志、失败的准备命令和实际二进制身份都在 [66 成员完整证据包](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/61f474fea179440fd47beef543c3834f10d43b43/qualification/environment-proxy-20261129)中；逐成员字节数、SHA256 与 Git blob 已独立核对。本地结果只关闭了指定的代理 EOF 机制反例。后续原 Windows shard1 [job 141459034577](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46298857059/job/141459034577) 于 19:14:55 UTC 成功，完整 environment 集成目标非 cached 通过，9.7 秒；实际 checkout `bffff0a9b343af9da44ad7f3936fc422f2c312e8` 的完整 tree 与 `61f474fe` 相同。这补上了该原生目标的实际验证；原失败的具体时序原因仍未证明，也不代表所有平台和整条 CI 已通过。

### 2.10 新出现的上游密码库依赖门

Chain #1037 的 quality job 141455275456 与 prospective-merge quality job 141455275511 均因依赖策略失败。原主图和 fuzz 图的 JSONL 诊断各只有一个 error：`RUSTSEC-2026-0620`，对应已锁定的 `curve25519-dalek 5.0.0`。原工具已实际完成 registry fetch 和 advisory DB fetch，保留的数据库 commit 为 `ea5dfbd1213db9152043a034f2838f9cbf7a2585`；此处有完整错误证据，不归为网络失败。

上游在 2026-11-29 公布 [AVX-512 scalar-multiplication 算术问题](https://github.com/dalek-cryptography/curve25519-dalek/issues/934)，指出受影响条件并确认修复发布于 `5.1.0`。这不表示当前 ARM64 执行触发了该后端，也不证明现有签名可被伪造。现在按正常依赖升级核对 registry checksum、上游差异、MSRV、两份 lock 和 current source-binding 闭包；不添加 advisory ignore、不删除原审计项。Hepta 的完整 cargo-deny 日志仍不可读，其 action 失败根因继续独立保持 UNKNOWN。

三份原官方工件的完整 ZIP 身份、所有报告/日志/数据库以及明确排除的两个编译后二进制身份保存在 [Chain CI 证据](followup-ci/chain1037-ci/README.md)。原策略拒绝和原生压力失败不会因后续新候选而被覆盖。

### 2.11 原 canonical 检查在确切提交上的输入闭包

在 #1037 已发布的确切 head `1380c06d25f35f1fe6e6d7ceda4b13ecfe378cfd`、tree `ee246e35de896f8388b55ed13d26228fdbab5430` 上，恢复原 Git 索引中的缺失输入后，未修改的 `bash scripts/ci/check_canonical_development_plan.sh` 于 19:20:21–19:21:21 UTC 实际 exit 0。原 repository checker 返回 PASS；原 `test_repository.py` 的 58 项、原 reference suite 的 29 项全部通过，0 fail、0 skip。最终日志 SHA256 为 `69a75de49693da2898452695951e1dfec33630d967bb8785b0df75ca63be3179`。

这项结果有明确范围：工作区实际恢复 6,142 个文件、358,949,205 bytes；索引有 42,217 个文件，原 checker 会扫描实际存在的输入。因此这是确切提交的稀疏输入验证，不能替代官方完整 checkout 的 repository-truth CI。该次 checker 计数为 26 个 package、1,642 个 Rust 文件、6,196 个本地链接、27 条 normal dependency edge；此前的 1,767 是 native inventory 的条目数。`runtime_implemented` 和 `activation` 仍为 false。

前五次因缺少原文件而 exit 2 的日志、最初发布前缺少 M00 规格的拒绝、每批原文件恢复及全部字节身份均保留。没有改 checker、断言、预期值或使用占位文件；所有 40 个已发布变更文件与原 payload 一致，其余已恢复输入与原 parent 字节一致，工作区 clean。本次没有重跑 native 或压力实验，不能消除 2.10 的依赖拒绝或第 8 节的确认失败。主代理逐项复核了归档的 123 个成员、八个分片及 87 条不同的原测试通过行，见 [canonical 验证工件及恢复方法](followup-ci/canonical-1380/README.md)。

### 2.12 后续完整 CI 对局部通过的限制

19:33 UTC 的追加只读检查取得六份新完成的原 job 全日志，按实际 checkout、head、完整 tree 记录在 [原始日志及逐份身份](followup-ci/native-ci-1933/README.md)。它们没有重跑，也不覆盖前面的单项通过：

| 原 job | 新取得的实际结果 |
| --- | --- |
| Chain head `141455275430`、prospective merge `141455275607` | 完整工作区的原 repository checker 均 PASS，8,758 个本地链接、1,642 个 Rust 文件，`runtime_implemented=false`、`activation=false`。之后原 `NativeControlErasure.test_only_observer_plumbing_is_added_to_native_control` 在 `test_legacy_activation_tail_diagnostic.py:86` 拒绝 `store.rs`，该 suite 为 9 项、1 fail，整个 repository-truth job 失败。merge `100615850b5d2cb4fc8ac2f33378b96f3369103f` 的 tree 与 exact1380 同为 `ee246e35…`，已单独读取 Git 对象确认。 |
| Hepta #7430 Intel `141437984812` | `hepta-memory` 的 `product_v2_reports_peer_truncation_before_aggregation` 失败，274 pass、1 fail、7 既有 ignore。另有原 core 重试的 FLAKY/timeout 记录，全部保留。 |
| Hepta #7433 Intel `141444133473` | `hepta-memory` 的 `terminal_bound_lease_transitions_audit_compact_journal_atomically` 失败，273 pass、1 fail、7 既有 ignore。固定编码实验的数据结果不因此变成全仓库资格。 |
| Hepta #7443 ARM `141454965974` | `cognitive_product_e2e` 的五 agent store-failure 用例在 `thread/start` 写 Unix WebSocket 时返回 `No buffer space available (os error 55)`；8 pass、1 fail、4 既有 ignore。Windows 四 shard 成功不证明此项关闭。 |
| Hepta #7446 Intel `141459034615` | 原 registry 依赖加载经 BuildBuddy 失败，日志明确 `Unable to resolve host remote.buildbuddy.io`；只完成 556/1061 个顶层 target，后续 BEP 上传也报同一 DNS 错误，exit 38。没有完整 native test 通过证据，不能把该 job 计为候选成功。 |

新增的 Chain 校验失败正在只读核对原历史基线与本次生产缓存改动的关系；当前未删除原断言、改为恒真或扩宽容许差异。第 2.11 节 canonical 87 项通过与这里的失败属于不同检查入口，必须同时保留。受限审计范围未另开代理绕过，相关失败继续列为开放项。追加状态快照明确记录 Chain 只取第一页 100/151 个 check，因此不据此给出全仓库完成计数。

## 3. 主干真实闭环到哪里

| 环节 | 代码现状 | 原目标仍缺的动作 |
| --- | --- | --- |
| 观察用户 turn | qualification lifecycle contributor、H7 trajectory store 存在 | 普通用户入口到获准训练材料的生产 caller |
| 数据用途授权 | `SharedExperiencePurposeV1::Replay` 绑定确切 revision、consumer、有效期与撤回 | 外部 teacher capture 到此授权入口的真实产品接线 |
| 经验 ledger | signed decision、outcome、credit，以及真实 retrieval assignment 写入路径 | 将可见 teacher 文本按正确监督语义准入；不能伪造候选完整性或 propensity |
| Cell 训练 | owner terminal trainer 会真实拟合 | 现范围是 constant-state、固定动作的 terminal-value tabular baseline，不是通用文本 SFT |
| Replay→训练→工件 | `AgentdSharedReplayHostV1::train/load/predict` 已实现 | 当前仓库 caller 位于集成测试，尚无实际用户调度 caller |
| 评估→selection | 独立签名评估、longitudinal evaluation、selection API 存在 | 把上述 exact candidate 自动送入这些 API 的 owner |
| 加载与 adoption | `load_evaluated`、`register_selected_shadow` 等消费接口存在 | 真实用户使用链中的调用与实际加载身份回执 |
| Cell split | orchestration、journal 与 ports trait 存在 | 实际 CAS、迁移、child supervisor、CNS cutover、FinalUse owner adapter |

来源：[Shared Replay](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e7e4be101d6ef01421cb78c07312d1bc42262d5/codex-rs/hepta-agentd/src/shared_terminal_cell.rs)、[terminal trainer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e7e4be101d6ef01421cb78c07312d1bc42262d5/codex-rs/hepta-bellman-operator/src/owner_terminal.rs)、[Replay 权限](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e7e4be101d6ef01421cb78c07312d1bc42262d5/codex-rs/hepta-memory/src/shared_experience.rs)、[CellSplit 未完成接线清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e7e4be101d6ef01421cb78c07312d1bc42262d5/codex-rs/hepta-agentd/CELL_SPLIT_OWNER.md)。

较旧候选的 `sdk_capture.py` 会记录可见 typed items；`paired_opaque_teacher` 可编码 final-answer supervision candidate。它们没有 teacher 隐藏权重、真实候选分布或未知动作执行证明。对应 native consumer 仍不接收该 opaque schema，另一路 terminal binding 也明确不把文本或 success flag 变成 action/value labels。因此，组件存在和实际接通需要分别验收。

## 4. 从用户使用到持续学习：可行实现

第一条生产闭环应只做一个明确监督目标：把授权的可见 prompt、response、tool input/output 与用户修正编码为带 mask 的学习样本，调用真实 trainer，产出可加载的 candidate，完成独立比较，随后由 runtime owner 在真实请求中使用。

数据记录必须区分 teacher 观察、student 自己执行的动作、环境结果和人类修正。未知的 logprob、hidden reasoning、candidate coverage 保持未知。监督学习可以使用未知权重 teacher 的可见答案；因果/off-policy 估计不能凭空获得行为概率。

还需要训练 student 自己会访问的状态。只模仿强 teacher 的成功轨迹，部署后 student 一次偏离就可能进入未见状态。可以按允许的接口请求 teacher 修正 student rollout；这和 DAgger 所针对的分布偏移问题有关，并不要求读取 teacher 私有内部状态。[DAgger 原论文](https://proceedings.mlr.press/v15/ross11a.html)。

外部 agent 不一定需要改写自身执行框架。Agent Lightning v1 的官方设计展示了 proxy 与现有 agent harness 解耦的路线；但 tokenizer、mask、credit assignment、trainer 及验证仍要实现，接上代理不等于完成学习。[官方论文页](https://www.microsoft.com/en-us/research/publication/agent-lightning-v1-0-towards-harnessed-agentic-rl/)。

## 5. Neural Circuit 怎样才能有效

### 5.1 先定义能学习的对象

每个 cell 应有版本化输入/输出表征、局部状态、可训练参数、适用域、成本和不确定性。不同 cell 的 hidden vector 坐标并不天然一致；共享 encoder 家族可共享表征，不同家族需要真实训练并验证的投影/adapter。

高频 token、状态更新尽量留在同设备或低延迟计算岛内。跨 WAN 交换低频任务结果、受约束摘要、同坐标统计量或参数差分。全网每 token 等待最慢节点会直接把网络延迟放进关键路径。

路由初期可采用稀疏 top-k，允许空路由、预算拒绝与退避。增加一条边的目标应是独立任务收益减去调用、通信、延时和状态维护成本。拓扑生长/剪枝、cell split/merge 都是待检验的学习动作，不以多画几条边作为“组织已经涌现”的证据。

### 5.2 必须做因果通信对照

同一任务、训练量和调用预算下比较：最强单 agent、固定图、随机稀疏图、学习图、扁平 ensemble。冻结参数后删除、打乱或跨任务替换消息。只有正确消息使性能稳定优于这些对照，才支持神经通信确有贡献。

ACTS 提供学习有向通信拓扑的原始研究路线，但其论文实验是小规模 agent 组合，不能直接当成大量独立用户形成神经组织的证据。[作者项目](https://acts-mas.github.io/ACTS/)。Decoupled DiLoCo 支持不稳定低带宽 learner islands 的可行性，但论文存在 central synchronizer，并不自动解决无许可网络的 Byzantine 参与和共识问题。[论文](https://arxiv.org/abs/2604.21428v1)。

### 5.3 共同模型和 agent 网络分别验收

多模型路由可组合能力，但不能仅凭调用外部强模型就证明产生了新的 foundation model。后者至少应在断开 teacher、固定自身参数/计算预算后，在未参与选择的跨域任务上证明能力；还需测长序列、工具使用、旧能力保留与不同 teacher 的冲突处理。

最合理的逐级路线是：真实可训练本地 cell → 稀疏专家网络 → 共同表征与持续蒸馏 → 可独立运行的通用 student。用户数增加带来的是数据和算力机会，同时也带来异质性、重复、噪声和协调成本，结果必须用 scaling 曲线测量。

### 5.4 可实际实现的分层执行设计

下面是工程建议，尚未作为原生 Hepta 学习图取得实验资格。第一层是同设备的数值算子图：高频状态读写、短循环与矩阵运算应在一个低延迟执行域内完成。第二层是低延迟计算集群中的稀疏专家路由，可按批次交换共享坐标的激活。第三层是跨用户、跨 WAN 的异步任务网络，以完整子任务、压缩的约束消息、模型更新或充分统计量为交换单位。第三层可以组织第一层，但不宜让每个 token 依次等待多个公网节点。

一个 cell 的端口至少要绑定输入/输出 schema、特征坐标与版本、数值 profile、状态 epoch、最大消息长度、截止时间和权限。连接成立只表示接口兼容；实际语义仍需校准数据与独立任务验证。对来自不同模型的隐藏向量直接相加，通常没有定义。相同维度也不是相同坐标的证据。

| 可学习对象 | 初始实现 | 必须记录的代价与失败 |
| --- | --- | --- |
| cell 的局部读出/记忆 | 冻结共享 encoder，训练有界读出；可先比较 ridge/RLS 与同质量 SGD | 编码、更新、完整评估、状态增长、遗忘与恢复 |
| cell 路由 | 输入可观测任务特征，选择少量专家，也允许拒绝或本地处理 | 实际候选集合、选择概率、预算、超时、重试、不同专家的负面结果 |
| cell 间消息 | 固定 schema、字节预算与有效期，训练或校准消息投影 | 序列化、传输、等待、解码、错误消息与失效版本 |
| 图的生长/剪枝 | 根据独立任务收益提出增删边，候选图先进入影子评估 | 所有提出的图、失败候选、选择预算与保留能力损失 |
| cell split/merge | 版本化状态迁移与所有权 CAS，迁移后重新验证能力和撤回记录 | 迁移时间、重复计算、丢失/重复请求、旧工件不可再采用的证明 |

路由与拓扑的目标应明确，例如最大化验证任务收益，减去计算、通信、延迟和旧能力损失的加权成本。权重是产品选择，不是自然常数。一个常被调用的节点也可能只是便宜的中转站，调用数不能直接作为知识贡献或训练奖励。要判断一条边的贡献，应比较保留该边与屏蔽/替换该边的同预算结果；对依赖组合的边，单独删除的收益并不一定可相加。

外部 teacher 的行为概率未知时，不能从它的文字轨迹反推一个可信的 importance weight。自有路由器若采用随机探索，则应在决策时记录其实际概率、可选动作和当时版本，再使用相符的在线学习估计器；不能事后补造这些量。

初期把每个决策轮展开为有界 DAG，或为 recurrent circuit 固定最大 tick、跳数、截止时间与消息代际，可以使成本、回放和失败边界可测。图版本、cell 参数与端口版本要作为同一个采用清单进行 CAS；不能让一半节点使用新投影、另一半继续按旧坐标解释消息。模型或图回滚时，授权撤回、支付去重和已消费请求历史仍应保持单调。

### 5.5 用户轨迹到独立学生的最小真实闭环

外部 agent 适配器应接入用户授权的可见输入、输出、工具请求、工具结果与可观察完成事件。每条轨迹绑定源版本、会话/任务身份、采集授权和原始材料摘要；对不可见的 teacher 参数、隐藏推理、概率或价值函数保持未知。单有 teacher 的一句答案，通常不能构造该 teacher 的完整策略分布。

训练先异步消费已形成稳定边界的事件或 episode，避免把每个流式 token 都触发为完整训练和评估。训练材料与选择集按任务家族、来源和时间拆分；在模型已经见过同类重复任务之后再随机切行，不能证明泛化。持久训练队列、幂等摄取和 artifact 发布的状态也必须区分，正如 turn/completed 不等于队列结算完成。

第一条验收链应保留同一个 request/candidate 身份：授权采集 → 真实 trainer 调用 → 新工件 → 独立评估 → selection → runtime 真实加载 → 下一项未用于选择的任务 → 实际效用记录。先在明确领域和受控工具权限中闭合，再增加 teacher、cell 和任务类型。不同 teacher 的冲突答案应保留来源并由任务标准或独立反馈裁决；不能简单把所有输出合并成无条件真值。

要得到独立 foundation model，还要把路由网络所得能力持续训练到可独立执行的 student 表征与生成参数中。即使所有通信和支付都正确，这一步仍存在表示学习、长时信用分配和保留能力的问题。关闭教师连接后的跨域测试，是这个目标不可省略的验收环节。

## 6. HIA 的作用

HIA 适合承载有类型的算子接口、确定性数值语义、有界资源、消息/state ABI、工件版本与可重放的编辑程序。这些对于异构执行、复核与证明系统有实际价值。这是建议的语言定位，不是断言当前 HIA 实现已经完成这些能力；每项仍需编译器、运行时和原生验证证据。

HIA 本身不会产生正确的学习目标、表征对齐、独立效用证据，也不会把跨 WAN 的延迟变成本地内存访问。若用于训练，应比较实际 kernel 编译、矩阵运算、数据搬运、验证与冷加载的完整成本。语法或神经算子形状接近大脑不构成学习效率的证据。

当前 neuron 的 Q24 稀疏 tick、leak/clip、局部 top-k、eligibility 与稳态控制是真实数值机制；源码明确 eligibility 不是完整 dense weight gradient，prediction residual 也不是已训练世界模型。Population V2 与 V1 durable journal 还需要显式版本迁移。[执行合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e7e4be101d6ef01421cb78c07312d1bc42262d5/codex-rs/hepta-neuron/EXECUTION.md)。

### 6.1 HIA 应承担的可核验合同

与其把 HIA 当成自动产生学习的语言，更有用的目标是让一个编辑或训练算子明确说明“读什么、写什么、按哪一种数值语义计算、花多少资源、谁可以采用结果”。建议最小合同如下；表中内容是待实现/待验证的设计，不是现有编译器能力清单。

| 合同项 | 应绑定的内容 | 可以拒绝的错误 |
| --- | --- | --- |
| 坐标与类型 | encoder/tokenizer/projection/normalization/target 字典摘要，shape 与 dtype | 不同表征、不同标签序或数值格式被误接 |
| 数值语义 | 运算次序、舍入、溢出、非有限值、clamp 与规约算法 | 把 BLAS 近似等价误当成逐位相同 |
| 读写范围 | 父 artifact、可编辑层/算子、state epoch 与最大状态 | 越界编辑、过期父版本、回滚覆盖新状态 |
| 执行与采用 | 原执行身份、候选摘要、独立评估引用、采用 CAS | 用研究脚本摘要代替实际加载工件 |
| 资源与通信 | 静态上限与实际 CPU/GPU/字节/等待记录 | 只报矩阵求解时间而遗漏完整成本 |
| 权限与撤回 | 来源用途授权、过期/撤回检查与版本化 lineage | 旧授权继续产生可采用的新工件 |

HIA 可以为固定特征的统计量累积、rank-one 编辑、RLS 或稀疏消息操作提供明确算子，并让验证器复核这些运算。它不能只凭类型正确就宣告结果有用。对开放域生成模型，闭式读出只是一个子问题；仍需解释目标值如何得到、编辑如何影响未编辑任务、验证和搜索花了多少成本。

一次受限的只读 HIA manifest 查询返回 MCP request timed out；没有得到足以补充上述合同的运行时内容，也没有执行 native HIA、生成或采用代码、运行宿主操作。超时既不证明语言没有这些能力，也不能算作它们已通过验证。[原始只读结果](followup-ci/read-limitations-20261129.json)与 branch-protection 403 分别保留。

## 7. 最新权重编辑能否替代 BP

应分四个层次回答。

1. 已知结构的参数修复/程序编译：有明确目标函数与可写子空间时，直接构造或编辑参数可能很快。
2. 固定表征的关联记忆/二次读出：可用闭式解、RLS、增量 Cholesky 等，无需对 encoder 做 BP。
3. 局部 representation learning：predictive coding、局部能量优化等确有研究基础，但通常仍计算局部梯度或反复 settling。
4. 大规模开放域表征与通用生成：现有证据未证明普遍具有同质量、完整成本优势的全 BP 替代。

BP 是求导方式；Adam/SGD 是优化步骤。手写解析梯度、JVP、Gauss–Newton 不等于“没有梯度”。没有 BPTT 也不等于每次学习更快。

“神经算子的前向公式是解析的”也不意味着“参数学习问题有闭式解”。多个含待训练参数的非线性算子复合后，求最优参数仍是另一个问题。固定全部非线性表征、只学习线性组合系数，才会落入下面可直接求解的子问题。

还要查完整编辑管线。[ROME 的目标向量实现](https://github.com/kmeng01/rome/blob/0874014cd9837e4365f3e6f3c71400ef11509e04/rome/compute_v.py)、[MEMIT](https://github.com/kmeng01/memit/blob/80426fd9316cf9a50c5ba15e0912f2c2c5bfe84b/memit/compute_z.py) 和 [AlphaEdit](https://github.com/jianghoucheng/AlphaEdit/blob/b84624f44dfe8fc6cd9e41df916c44124a0c46dc/AlphaEdit/compute_z.py) 都冻结原模型参数，但优化一个需要梯度的隐向量，实际调用 Adam、`loss.backward()` 和 `opt.step()`。最后一步权重更新能用矩阵公式，不代表构造该更新所需的目标向量也无需 BP。

### 7.1 对 Hepta 最直接的无 BP 路线

固定共享特征 `k`，目标 `y`，预测 `Wk`。在共同坐标、共同样本权重和同一正则化定义下，维护：

`G = Σ w·k kᵀ`，`B = Σ w·y kᵀ`，解 `W(G + λI) = B`。

这里 λ 必须与样本权重的归一化一致：若目标使用平均平方误差，而 G/B 使用未归一化的 N 个样本求和，矩阵中应加 NλI。本次 SNIPS 实验采用后者；合并 cell 时不能给每个 cell 重复加入完整的全局正则化。

不同 cell 可以精确合并 G/B；正则化只加一次，重复样本必须去重或按预登记权重处理。共同坐标包括 encoder、tokenizer、pooling、normalization、projection 及 target 字典，不能只比较一个模型名。不能一般性地平均已训练的 W 或逆协方差得到同样结果。若特征依赖各 cell 不同的内部状态或 encoder 已变，旧统计量通常不能继续当成同一问题的统计量；若遗忘依赖全局时序，各 cell 还必须使用一致的时间权重。

当前 `FastMemoryV1` 是 f64 的有界 normalized delta 更新，记 W 而不记完整 G/协方差；Q24 eligibility 也是不同对象。这条路线需要真实扩展状态与序列化，并测试条件数、近重复键、撤回/删除、跨 cell 合并次序和数值稳定性。现有权重 clamp ±8；将无约束解裁剪后就不再是该 ridge 目标的精确解，应记录 profile 不合格或明确改成有约束目标。对高维 G 的二次存储/通信成本必须计入，不能默认免费。

### 7.2 截至研究日的新证据

| 工作 | 支持什么 | 不能推出什么 |
| --- | --- | --- |
| [MIT Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/) | agent 可在部分神经网络/LLM 子空间直接编写或修复参数 | 通用最优更新器或免费训练。其公开 MATH 日志含 158 agent turns、80 Python runs，总时长 20.3 小时（含服务中断）。[原日志](https://raw.githubusercontent.com/RikiyaT/lm_understand-logs/main/exp8_math/README.md) |
| [SELFWRITE](https://arxiv.org/html/2611.29513v1) | 27B 模型的五代无 BP 自编辑在特定 held test 有有限提升 | 同质量完整成本优于 BP；反复反馈同一选择集也不能自动视为独立新测试 |
| [Pinterest Weight Coding，2026-11-22 预印本](https://arxiv.org/abs/2611.29613) | 在既有生产检索模型上直接搜索结构化编辑；报告 Recall@10 增加 15.0 个百分点，四轮约 34.4 GPU 小时，对照微调 140 GPU 小时 | 从零训练 foundation model，或把 GPU 小时当成已包含 agent/API/工程成本的完整账单 |
| [Gated DeltaNet-2](https://github.com/NVlabs/GatedDeltaNet-2) | 可学习的 erase/write/decay 机制改善固定状态记忆 | 其 1.3B/100B-token 训练仍使用 backward 与 AdamW，局部记忆写入不等于整个网络无 BP |
| [DeltaNet-PC](https://arxiv.org/html/2610.15185v1) | RLS 记忆和局部 predictive coding 可不做 BPTT；在所测记忆任务达到目标所需样本较少 | 单次更新更快。MQAR 报告每 stream 训练约 18ms 对 0.42ms；达到目标总时间约 18s 对 88s，且表示设置不同。不能外推 agent/LLM 全域收益 |
| [MesaNet，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/2c3d5a4eff20d24390a445762d61bfbb-Abstract-Conference.html) | context 内回归的近实时最优求解可做到十亿参数规模并提高任务表现 | 没有成本代价；论文明确需要更多 inference FLOPs |

Weight Coding 是重要的正面证据，仍需按实验臂解释：离线最优编辑的 saves/user 为 −0.3%；另行以 saves 为目标的三组线上编辑达到 +8.4% 至 +10.7%，同时损失部分 long-click/product 指标。它使用既有编码器、缓存中间特征与大量候选搜索，不是无成本地写入任意知识。其随机重置子模块实验仍保留其他训练好的模块，并只搜索部分 mixing/normalization 参数。由此更合理的路线是冻结强表征、搜索小而有结构的可写子空间，独立验证多目标收益；不能把不同目标下的最好数字拼成同一个全能模型。[论文全文](https://arxiv.org/pdf/2611.29613)

### 7.3 仓库自己的同质量结果

| 现有研究 | 观察 | 含义 |
| --- | --- | --- |
| [#7149](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7149) 冻结语音父模型读出 | direct solve 与 L-BFGS 同为测试 42/48、保留 31/32；仅求解 37.10 倍，完整路径 50.47→48.93 秒 | 完整节省约 3.05%，不能宣称整体 37 倍 |
| 同研究的随机 HCSN+ridge | 部分设置优于其 BP 对照，但 MFCC+ridge 达 89.73% / 1.44 秒且更强 | 必须保留简单强基线，不能只与较弱 HCSN 对比 |
| [#7326](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7326) transport-GGN | GGN 17/18 质量门、13.879872 秒；BP32 18/18、10.235189 秒 | 未证明同质量加速；GGN 还使用解析梯度 |

以上两项是重新核对的既有实验，不是本次重新训练。计算完整收益需要纳入 capture、teacher/搜索、特征提取、更新、验证、失败尝试、分发、冷加载与实际采用成本。

### 7.4 本次实际完成的 129 次固定预算实验

[Hepta #7415 完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6feb91546c97db12ebc3408a53ee0051ed73bb07/qualification/snips-lexical64-20261129) 先冻结数据、代码、超参数选择与全部 129 个正式冷进程次序，再执行一次。全部 129 项完成；760 个原始文件共 20,893,047 字节逐一归档、读回核验，没有删掉失败、不利或离群观测。加上开发选择、保留试验和分析，共有 132 条过程记录。

这是真实公开语料上的 Python 数值参考实验：Sonos 数据固定到 `b86ac7f1577868c42158d0dec77db50956046696`；13,784 条训练原始样本去重为 13,577 条，700 条验证样本清理内部重复和与训练重叠后为 685 条。输入是固定的 64 维词/字符哈希特征；没有调用 MiniLM、真实外部 agent 或原生 Rust trainer。SGD 的学习率 0.1、20 epochs 从训练侧 development split 选定，最终结果没有据 holdout 重新调参。

| 指标 | Ridge / RLS | SGD 对照 | 解释 |
| --- | --- | --- | --- |
| Holdout accuracy | 576/685，84.0876% | 572/685，83.5036% | 小型固定表征读出问题；不能外推基础模型能力 |
| 训练目标 | Ridge 0.2759503 | 0.2759878 | SGD 相对目标差约 0.0136%，不是明显欠训练的弱对照 |
| 中位数拟合阶段 | Ridge 0.00465 秒；RLS 0.26051 秒 | 0.14432 秒 | RLS 没有获得该批量任务的单次时间优势 |
| 中位数完整冷进程墙钟 | Ridge 1.57488 秒；RLS 1.81523 秒 | 1.69794 秒 | 特征编码约 1.25 秒，输入处理约 0.20 秒，主导完整成本 |
| 21 组配对 CPU 比值 | Ridge/SGD = 0.929677；95% CI [0.914935, 0.945199] | 1.0 | 约 7.03% 改善，未达到预登记至少 10% 的资格门 |
| 21 组配对墙钟比值 | Ridge/SGD = 0.929938；95% CI [0.915082, 0.945491] | 1.0 | 同样未达到资格门；不能以约 31 倍拟合速度替代完整成本结果 |

上表的完整冷进程成本包括每次解释器启动、源码/数据核验、解析、编码、拟合、评估、工件写入、fsync 和读回。首次公开数据取得为另记的 13.322410 秒，development 搜索为另记的约 2.023 秒，没有重复摊入每个样本；不存在的 teacher 调用、WAN、真实 owner 授权与链上使用没有算成已经测量。共享容器与普通 OS cache 的限制、运行中已知的其他构建活动也保留；这里的 fsync 不是断电耐久性试验。

这项实验也直接测试了非 IID cell 合并。按标签分给四个 cell 后，合并 G/B 并只加入一次全局正则化，得到与单 cell 相同的预测类别，最大 score 差约 1.50e−14；同任务直接平均各 cell 的 SGD 权重，准确率降至 59.5620%。这支持共同固定表征上的统计量合并，不支持任意模型权重平均。

四 cell 的实际序列化流量为 581,476 字节，含 Gram/cross 统计量、13,577 个 32 字节样本 ID 和头部；不能拿仅矩阵的理论紧凑大小代替真实传输成本。此处仅测量实际生成/读取的字节，没有 WAN 执行、恶意参与者或实际支付资格。

RLS 与 batch ridge 权重误差约 5.76e−15，系统条件数约 29.68，最大权重约 0.763，均满足原数值门。但 A→B→A 试验中，A 的准确率仍出现 97.64%→78.11%→92.26% 的变化；精确求解累计目标不会自动消除任务干扰。Prototype、单遍 delta 及在线 SGD 的完整结果同样保留，单遍与收敛的批量目标不混为同一种训练预算。

因此，本次关闭的是“固定特征下正确求解、可合并、实际全成本记账”的实验小项；“相同质量下至少 10% 完整成本优势”仍为失败结果。后续对编码阶段的优化必须同时用于 ridge 和 SGD，不能只加速其中一个方法后声称算法胜出。


### 7.5 本次第二项编码工程实验：84 次全部保留的负结果

[Hepta #7425 完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4d90fbe67664717a3463fd45ed96ff1ebeb9b4fa/qualification/snips-lexical64-hash-cache-20261129) 保存全部 437 个原始文件，共 6,964,418 字节；完整归档已由根审阅者再次逐项核验。

针对已观察到的编码瓶颈，另行冻结一个固定 8,192 槽、64 UTF8 字节 token 上限、每次 features 调用重新创建的映射缓存；CRC32 仅选槽，命中必须完整 key 相等，语义 bucket/sign 仍由原 SHA256 决定。该实验继续使用已观察的同一 holdout，只检验字节等价和工程成本，不产生新的泛化结论。

源码冻结为 `268eb26ae269c72631f339a555e5c25839be9208`，harness SHA256 为 `eccca870ac5a6a8e38c9501f637f130febe0873153af83bf4fe44b22354fdfe2`。正式运行前发现同名测试模块导致第一次六项检查实际上是四项新语义测试加两项旧 runner 测试；保留原日志并只更正测试选择、验证实际模块路径，随后六项正确的新检查通过。正式 84 次没有因此重跑。

21 组 × ridge/SGD × 原编码/缓存编码的 84 个冷进程全部 exit 0，特征、目标、权重与预测摘要全部一致，42 对保存工件逐字节相等，原数值门通过。实际 retained cache 峰值为 385,219 字节，保守结构上限 876,942 字节，小于既定 1 MiB；这不是进程 RSS 上限。

| 本轮 cache/baseline 配对结果 | 几何比值 | 95% bootstrap CI | 预定至少 10% 改善 |
| --- | --- | --- | --- |
| Ridge，完整 child CPU | 1.157284 | [1.130949, 1.182452] | 失败，更慢 |
| Ridge，完整 parent wall | 1.158272 | [1.131991, 1.183647] | 失败，更慢 |
| SGD，完整 child CPU | 1.123844 | [1.095938, 1.151792] | 失败，更慢 |
| SGD，完整 parent wall | 1.123044 | [1.094496, 1.151846] | 失败，更慢 |

每次真实语料编码有 1,440,291 次 lookup，其中 1,115,522 次命中；高命中率仍未转化为完整时间收益。额外的 Python 调用、计数与 CRC 计算是待分解的成本来源，未做消融就不能断言各自占比。结论仅拒绝这个具体实现，不是证明缓存普遍无用。

全部 84 条 process journal 共 650,042 字节，SHA256 `f2fd455757a60288afb473e249a47e52716f5150e88cd219f8ca534d9a9decc6`；冻结分析 SHA256 `2f8a0271449d8ac205b2d57413b0e840d71696b2b70d9e5dd504e9614177ef38`。根审阅者另用独立求和与分位数实现复核全部配对比值及区间。该方案不作为生产优化交付，也不覆盖第一项研究原有的失败门。

### 7.6 同一固定任务的第二个编码方案：两项通过、全局未通过

第二方案在执行前固定为每次编码新建的 4,096 项字典：保留完整 domain/token key，超过 64 个 UTF-8 字节直接走原 SHA 路径，满表清空；原特征、浮点更新次序、模型、SGD 超参数与内存门均不变。[执行前冻结源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d60debac8b728d7f940eada6c3ef509e79092531/qualification/snips-lexical64-dict-cache-20261129)。

完整结果与所有原始材料已发布为 [#7433](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7433)，[固定结果报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf1b8d135c0617eed33788bd3006edc0fbf2e1b9/qualification/snips-lexical64-dict-cache-20261129/REPORT.md) 保留四项原门。原生构建自然结束后，按已固定的 21 个平衡 block 执行 84 个新冷进程；无 warmup、加跑或观察删除。六项合成检查先实际通过，84/84 formal worker 完整返回。42 对保存的权重与 score 文件逐字节相同，所有数值与内存门通过。

| 完整成本比，候选/原编码 | 点估计 | 95% 配对 bootstrap 区间 | 原预登记门 |
| --- | ---: | --- | --- |
| Ridge CPU | 0.8836037452 | [0.8600819805, 0.9079369622] | 通过 |
| Ridge 墙钟 | 0.8839985812 | [0.8595754606, 0.9094729815] | 通过 |
| SGD CPU | 0.9071209911 | [0.8891952059, 0.9249544626] | 未通过 |
| SGD 墙钟 | 0.9076751585 | [0.8888981124, 0.9263137895] | 未通过 |

原门要求每项几何比 ≤0.90 且区间上界 <1，四项必须全部满足。Ridge 完整成本减少约 11.6%；SGD 约减少 9.3%，是正向改进，但没有达到 10% 幅度门。全局结果保持 FALSE；不能改选 ridge 单项替代原全局门。

本次缓存实际保守 retained peak 为 417,367 字节，结构界 778,517 字节，低于原 1 MiB；这不包括整个 Python 进程、特征数组或 allocator 碎片。114 个 generation 的完整/最终扫描全部计入编码成本。84 子进程 CPU 共 135.208170 秒，外层 campaign 墙钟 136.000481 秒；预先写 claim、后续分析与报告等分别计账。

另行独立复核了全部 84 条记录、168 个保存工件、42 对完整文件字节，并用独立求和/分位数实现复算全部八项主/辅指标；最大浮点差约 4.44×10⁻¹⁶，门结果一致。435 项原始文件共 7,015,113 字节全部保留，archive SHA256 为 `4c0f28747f09bf73a00f5e5a43b3b8cb254aa2b2d5d0d53b675076bc75ae8321`。

这是已经见过 holdout 后的编码工程实验，来自共享容器中的协调测量。它没有重新获得泛化盲性，也没有测量真实多用户/WAN cell 或训练 backbone。同一字典下 ridge 与 SGD 的横向比较没有预登记，本次不将其当成替代 B5 的新验收门。第一轮完整训练约 7% 的收益与第一缓存方案约 12%–16% 的损失继续保留。

## 8. Proof of Useful Work 的实质验收

必须分别证明：确实执行了绑定的训练/推理；独立评估显示对目标任务有用；真实需求使用了该 exact candidate，且没有重复结算。

权重摘要、训练日志或计算证明只覆盖其中部分。重新执行完整计算并不是 succinct proof；可验证的数学运算也不会自动证明任务有经济或用户效用。应用层训练订单结算可以在明确评估者信任假设下推进，不能据此直接声称替代 Nakamoto work security。

当前 Chain 候选的[主线状态文件](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/86a222a1934da230228b06388020ac9535e87c7a/config/consensus-mainline.json)仍明确记录 runtime/work qualification/public testnet/release 未就绪；[useful-cell relation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/86a222a1934da230228b06388020ac9535e87c7a/formal/pon-nakamoto-v1/useful_cell_relation_v2.py)也将实际请求消费、checkpoint commit、FinalUse、实际模型使用与公开奖励资格标记为未成立。

奖励系统还应绑定独立需求身份、原始材料 lineage、模型父版本、评估家族、全部尝试成本、当前用途授权、实际加载身份和一次性支付。新建 candidate hash 不能重置同一评估家族的多重试验预算；错误、拒绝、缺失和 UNKNOWN 也不能从成本和选择记录中消失。

本次官方 ARM64 压力结果仍未满足原目标：无压力确认延时约 1.89365 秒；16 个并发客户端压力线程下，4 秒窗口内确认 0 笔，尽管 7 次诚实提交均成功。原固定父 cgroup 配额为 0.25 CPU；16 workers 不能表述成 16 个独立 CPU 密集进程。服务器完成了六个历史页响应，独立客户端成功重放前五页，第六页触及原 PUBLIC_REQUEST_DEADLINE，第七页没有开始。原报告的 overlap_demonstrated=false 也保留，不能仅凭 worker 数宣称已经证明特定重叠时序。

原始 artifact 15314595435 已恢复并核验官方 SHA256 `fd2782d3062accb8ec455f81e940677883df6bd0aa01c4277e5902a4819259dc`。第二页基线 1,168 次 Host checkpoint 中，1,099 次在 W1 内；Host 消耗约 31.16ms CPU，而整页 caller 约 36.87ms CPU。嵌套计时不可相加，压力下墙钟还包含配额与调度影响。实际路径是 Legacy backend；已存在的拒绝缓存和父状态复用不能再次算成新优化。不能通过删除 live Host 读取、降低 checkpoint 频率或放宽四秒期限把此项“修绿”。

另一个 retained-pressure job 失败于历史 artifact 不可取回，尚未进入压力执行。这与上述真实压力下的 deadline 失败分别保留。

第 2.6 节候选 `1380c06d` 的新官方 ARM64 job 141455275484 也实际未达到原压力目标。source-before/after 均为同一完整 tree；原 release 构建和格式检查成功，五个指定 native 测试均执行且 exit 0，但原业务验证器仍给出 `CONFIRMATION_TARGET`。无压力确认延时为 1.884389148 秒；压力阶段 16 workers、四秒期限与 0.25 CPU/2GiB/无 swap 的父限制保持，7 次提交返回成功，6 个历史响应成功，独立客户端接受前 5 页，第 6 页返回 `PUBLIC_REQUEST_DEADLINE`，最终确认 0 笔。失败的未确认延时下界为 3.994356819 秒。不能把五个 native exit 0 换成业务成功。

新报告还区分两种重叠定义：原 `overlap_demonstrated=false` 是依赖返回确认时点的旧字段；另一个明确按业务开始至原窗口末尾计算的只读 observation 记录了 487 次已知调用区间重叠，并保留 `confirmation_credit_granted=false`。它支持该窗口内确有压力调用，不额外证明接收端派发、完整攻击工作或确认成功。

[逐页原始成本读回](followup-ci/chain1037-ci/PAGE_COST_READBACK.json)显示：基线第二页 caller CPU 37.754ms，其中 W1 31.406ms、W1 内 1,099 次 Host checkpoint 的 CPU 29.481ms，而 root commitment 仅 0.094ms。压力第二页 caller CPU 38.137ms、W1 32.076ms，但整页墙钟已达 404.065ms。各区间相互嵌套，不能相加。这些数字说明只优化这条 root-commitment 子步骤不足以证明全流程资格；它们不是跨运行的配对加速实验，也没有测出纯调度原因。

同 head 的 x64 W1 fresh-service job 141455276115 同时保留原业务与 fresh-challenge 两条实际运行：前者 native exit 0、业务门失败；后者 exit 101、`FRESH_NATIVE_TEST_FAILED`。报告中的固定四秒期限、16 workers、两个二进制前后 SHA 相同和非生产授权标记均保留。不能用另一架构的 consistency job 成功替代这两个实际 service/confirmation 失败。

本次还实际比较了在同一 SQLite owner fence 内避免重复解析候选参数的优化。保留原 37 项及新增 2 组语义测试，共 39 项通过。预先固定的 21 组前后对照、每组 64 次读出、同历史输入得到：读出循环中位数 186.302→183.412ms（下降约 1.55%）；完整冷进程 CPU 中位数 292.050→297.059ms、墙钟 292.582→297.392ms，未改善。因此保留为负面/有限收益实验，不作为生产性能修复发布，也不将其称作训练加速或压力门关闭。

实际执行身份也必须单独验证。本次 RMCP 构建前置出现同一路径的预检与测试后 SHA 不同；代理组件又出现候选 manifest 正确但实际运行旧二进制的情况。这说明“命令标签/源摘要正确”不足以证明实际执行或加载了哪份代码与参数。合理的订单记录至少要把源与构建结果的绑定、实际 spawn/load 工件身份、当前授权、输入、独立输出检查和最终采用关联起来；这些字段仍只解决身份与执行中的部分问题，不自动提供可信宿主、抗串谋效用或共识安全。原错误执行及其成本也不能从训练订单历史中删去。

## 9. 关闭原目标需要的证据

| Blocker | 关闭条件 |
| --- | --- |
| B1：真实外部 teacher→训练 caller | 同一授权用户 turn 产生可追溯监督样本，真实 trainer 更新 artifact；未知 teacher 量保持未知 |
| B2：训练→独立评估→真实使用 | exact candidate 经独立评估、selection、runtime adoption 后在后续真实请求中被加载并产生可核结果 |
| B3：有效 Neural Circuit | 相同计算/通信预算下，学习图优于强单体/固定图/随机图；消息因果干预使优势消失或显著下降 |
| B4：用户/Cell 数量扩展收益 | 真实非 IID 用户分布下，记录质量、保留、延迟、带宽、失败与成本随规模的曲线，而非只增加并发数 |
| B5：BP 替代的时间优势 | 新盲测、同父模型/目标/数据/质量与完整成本，对强 BP/PEFT/简单解析基线成立 |
| B6：Useful Work 结算 | 执行、独立效用、实际采用与一次支付在同一订单中闭合；明确 verifier 与共识的信任边界 |
| B7：独立 foundation model | teacher 断开、预算固定后，在跨域未见任务、长期保留与真实工具环境中成立 |
| B8：发布资格 | 所有实际必需的原 CI/目标主机/压力门通过，真实旧失败和缺失证据保留 |

上述条件包含工程工作和尚未证实的科学命题。修复一个合同漏洞、通过一个 crate 或完成一轮负结果实验，可以关闭对应小项，不能把 B1–B8 全部标为完成。当前最有价值的推进顺序是先连通一条窄而真实的训练与使用链，再扩展共同表征、通信和独立效用规模。

