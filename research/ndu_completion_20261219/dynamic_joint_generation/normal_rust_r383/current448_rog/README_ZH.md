# 固定 448fe 的 ROG stdio/backend 正常门

状态：SOURCE_ONLY，尚未创建远端任务目录，尚未运行 Rust 编译、测试、FIX 或 FMT。本包准备的是普通仓库门禁，不是科学重跑。Root 已授权本固定源码的可逆准备和原正常顺序；普通 Git refs/PR 仍仅由 Root 写入。

## 来源与执行范围

固定 commit：448fe039f928f3c9b73accf0b7e037ba10d7cd70；根树 d8e0c13fe5623a1a44d4e431abdac04f30c77096。完整当前源库存为 24,950 件，815,363,250 个 Git blob 原字节，94 个可执行文件、1 个符号链接、0 个 gitlink。库存由已全文回读的 0cb2 全树包 fd6fbb0c56a0b1e507dbb588e742938d10637a9c 和 current448 精确 18 新增、2 修改、0 删除 delta 接合；这不是新增语义审计信用。

PREPARE 在新目录 /home/qian-qi/ndu-current448-stdio-backend-282018-v1 建独立 repo/target/source/evidence。唯一 Git 网络命令为官方 origin 的固定提交 depth=1 fetch（显式 HTTP/1.1）；不复制可能被其他 owner 改动的工作文件或 target，不使用 sparse、filter、alternates，不更新任何共享 checkout/ref。浅的是历史边界，完整源码树不裁剪。Git fsck、固定 HEAD/tree、完整 tree manifest、每个物理文件原始 blob OID/字节/mode、全部 index 项和 H flags 均需实际通过。

两个改动范围：
- stdio：281f7922f2e2fefd8cd1600fcb73321767fb7d56；
- backend：448fe039f928f3c9b73accf0b7e037ba10d7cd70。

旧 15669799/fca6473c API/WebSocket 门与 b336 capacity 门保持独立；本次结果不向它们追认。研究分支后续仅文档增量也不把本次源身份改成 moving main。

## 资源与正常命令

新版本只将先前资源提案收紧为 CARGO_BUILD_JOBS=1、H CPUQuota=100、MemoryMax=4 GiB。原 16 GiB 可用执行盘准入、完整源、锁、features、nextest local profile、默认 retry=1、原 timeout/overrides 均保持。资源观察来自真实 ROG job 1a2cd6cff24-13a23-558e：home 19,822,555,136 B 可用，MemAvailable 6,390,636,544 B；这不是后续准入，也不是 12 GiB 空闲。每阶段重验 live 资源，不更改 sysctl、sandbox、挂载或其他任务。

源码和可执行 target 均留在 exec ext4 home。TOSHIBA noexec 卷本包完全不使用；不搬迁共享 Cargo cache，不改变挂载标志。正常 Cargo 可以使用当前用户原有 registry/toolchain 缓存，不冒称这些外部缓存逐字属于本 checkout。确切锁文件是 419,881 B / 70491b899f28f76e53dc901c1263e1a028d5e2decebae9268ce5ff0650d67a23。

五个 direct H normal 请求按原顺序：
1. just test -p codex-app-server-transport，H7200；
2. just test -p codex-backend-client，H7200；
3. just fix -p codex-app-server-transport，H3600；
4. just fix -p codex-backend-client，H3600；
5. just fmt，H900。

cwd 固定为 repo/codex-rs，executable 为 /home/qian-qi/.cargo/bin/just，仅增加本任务 CARGO_TARGET_DIR 和 build-jobs=1。不引入 cargo test、测试过滤、skip、continue-on-error、--all-features、--locked 等额外 argv。普通 just/nextest 自己的源码和 flags 保持原字。新增修复仅这两个包，不因传递依赖 core 而声称修改了 core 或已完成 full suite。TEST、FIX、FMT 的原始成功/失败都单列；不在 FIX/FMT 后自行重测。

## owner 及完整接合

LAUNCHER.py 是唯一 create-only 部署入口：验证 config SHA 和全部 6 源，建立新私有目录，完整短写/fsync/close 后才运行 PREPARE。OWNER.py 的 prepare/before/after 只运行身份与准备命令；不启动 Rust gate。

每个 Rust 门前另有 before H600，验证上一 stage 的真实 H0/full/durable/双 EOF、完整 archive、RESULT pin 与全源码前后链；完成后保存 H_REQUEST.NORMAL.json。BIND_PHASE.py 的 normal 分支只从已全回收 before archive 取这份原请求并逐字段与冻结计划比对。实际 Rust 是 direct H，所以 7200/3600/900 全归原命令，不被包装器预留时间缩短。

Rust 终态及全部日志收齐后，after H600 保存源码/完整 diff/JUnit/资源。测试要求完整 tracked source 原字相同；FIX/FMT 允许实际源码变化，但 runner、manifest、Cargo.lock 等 16 合同仍不可变化。未跟踪文件不被泛化放行；发现即保留并拒绝下一阶段，需要新的具体诊断。普通 Cargo 的 ignored build 输出不计源码；target 在 repo 外。

BIND_PHASE 只做既有 H 原件和 archive 的数据接合，不是认证机制。它核同 job/request/key、终态 publication、seen=stored=已收字节、无 truncation/error、synced、dual EOF，保留完整 page pins。原始 status 中 nonce 只留私有 Library/本地记录，不写公开 Git；绑定摘要只携其原件 hash。外部 H 原始回执及完整日志必须与摘要一起保全，不能凭 RESULT.passed:true 自证最后 fsync/close/stdout 成功。

before/after 的资源 H600、body480、capture590；PREPARE H1800、body1650、capture1790。prepare 单命令 stdout/stderr 各上限 8 MiB；每 phase 最多 96 文件、请求总量 64 MiB、单件 16 MiB、压缩 archive 写入上限 32 MiB。完整固定 allowlist tar roundtrip 后才发最后 stdout ACK。direct Rust 日志由 H 完整保留，不受这个 preparation log cap 截断。

失败边界：父 EOF/终态未确认时不启动下一写入。源码、身份、磁盘、内存、原生资产或普通工具不足时保留原失败，不降门。预备命令失败保留已读 stdout/stderr prefix，cap/timeout 情形明确不称完整命令流；物理源码验证失败时完整已完成 SOURCE manifest 可能尚未形成，不能冒称已保存全部途中行。owner SIGTERM/INT/HUP 转成异常，由命令清理回收其专属 preparation 进程组；无 daemon、no cgroup migration，normal Rust 仍完全由 H supervisor 托管。本方案是同一任务合作方的身份接合，不声称抗恶意同 uid 的全生命周期 TOCTOU 防护。

## 格式门的真实范围

固定 scripts/format.py 中 plain just fmt 选择 changed/staged/untracked 文件。因为修复已在固定 commit 内，若 FIX 没有改变源码，FMT 可以合法报告没有改动文件。这只证明原命令执行完成，不证明所有已提交修复被该次格式化；本包不偷偷增加 --all/--base，不构造虚假 dirty index。

## 冻结和回收

本包包含 6 源、exact PREPARE 请求、5 个尚未绑定 actual 的 normal 模板、16 合同身份及必要原文、资源/lineage/静态检查。完整父库存与 Cargo.lock 原文引用上一 immutable source packet，避免重复数 MB 原件。正常部署后每阶段 archive 保存在新 root/evidence，源码和 checkout 保留，不自动清理或移动旧失败目录。Library 保存完整私有 H 原件；普通分支仅由 Root 接收审阅后的非私有记录。

静态范围仅 AST/文本/完整 pin 接合，不把代码中定义的拒绝路径或测试菜单当实际通过。SOURCE_ONLY 与实际首次运行记录将另包保存，本 README 不被事后覆盖。

