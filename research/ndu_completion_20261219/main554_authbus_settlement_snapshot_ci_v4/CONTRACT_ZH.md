# main554 AuthBus 同事务只读快照：正常验证 V4

## 状态与准确来源

SOURCE_ONLY。此包未导入或执行控制入口、Rust、H、CI、模型或普通 Git ref 更新。静态材料化、AST 和保存字节接合如执行，另以原回执记录，绝不算正常门通过。Root 是唯一普通 ref 与 marker 写入者。

生产源码包 c00b6c86798e3b343318e614c63bf74d8dac999f（266976 B / 1638f543ecba9892b5da27a99f4ddf0b260978706736e77da18739cd550a7963），独审 f7550c357c30cd2ec4fd615c2446e8e85f643ce2。六个原字后像：lib.rs、host.rs、quota_store.rs、settlement_store_tests.rs，以及真实新增 settlement_snapshot.rs、settlement_snapshot_tests.rs。前四件的固定 main554 Git 前像完整保存；新增两件 before_absent=true、before=null、before_git_blob=null，不能把空文件伪装成前像。

Root 已确认生产分支 research/ndu-production-binding-282018-r399-v1 在 1f7cd77c71465ae92b3d9597be438e29876d8df3 包含这六个精确后像，四前像/两 absence/全部后像/332 changed lines 均已核。V4 控制源从该头另作分阶段 CAS；若实际头已变，先核差异并由 Root 明确更新阶段父，不能忽略 CAS。

完整验证基线固定 554cf8e37c88f82c3cb5f9df3b9216c7403ff2b1。V3 原 run53277051667 / job164990857742 保持其原十目标、原资源与结果；V4 不观察、替换或重跑它，不能继承其测试资格。较早 V1/V2 的真实失败也不被本合同回写。

## 最小控制增量

复用已完整审阅的 7414132c8b48452bf85dfdd9e11462484a7b2b60：
- RUN_VALIDATION.py、validation_io.py、validation_process.py 全字不变。
- validation_effects.py 仅两处文字替换：硬校验的 FIX prefix 由 codex-rs/hepta-agentd/ 改为 codex-rs/hepta-authbus/；相应 scope 说明里的 agentd 改为 authbus。没有泛化 prefix 许可或放宽路径守卫。
- config 改为六个 AuthBus 目标、实际 TEST/FIX 包、独立 V4 身份及 helper pin；原 26 个固定 build guards 保留，新增原字 AuthBus Cargo.toml 第27项。不声称这27项列举全部传递依赖。
- workflow、marker 模板按这些精确值连接。沿用控制协议 schema v1 只是兼容既有控制器，不表示本次在测试旧 plasticity 功能。

完整 before/after、标准 unified diff、原生产后像和输入 pins 均在此包。Root 只填 marker 的 source_commit；不是修改已审源码、来源或资源。

## 正常门与真实覆盖

在固定完整 baseline checkout 的 codex-rs 目录，依次且各最多一次：

    just test --locked -p codex-hepta-authbus
    just fix --locked -p codex-hepta-authbus
    just fmt

原 justfile、nextest 配置和 retries=1 全保留。无外层重试、cargo test、cargo update、跳过失败、额外 --all 或锁文件更新。TEST 失败不进 FIX，FIX 失败不进 FMT；FIX/FMT 后不自动再次测试。

这是整个真实 AuthBus crate 的正常 TEST，包含既有测试与五个新增回归：单位与缺失、签名结算后归档/周期滚动、撤销与未终结/释放、两个真实 SQLite 连接的同一读取切面，以及 Host 不同步/重写外部 checkpoint。最后一项按原实现 cfg(unix)，其余四项无该平台条件。

读接口输出仍是 original reservation + current quota unit/snapshot + DENY_ALL。Held/Cancelled/Indeterminate/Released/Settled 与 Option 成本原语义不变；历史 period 不强求等于当前 quota period。它不把 quota 消费冒充现金/模型 usage，未补齐模型 action→operation/cohort 桥，也不赋予 dispatch 权限。正常 Rust 通过只验证代码/回归范围，不能自动提升这些业务前件。

## 真实 checkout 和新增路径

control 稀疏 checkout 精确本次 push SHA，读取不可变控制源、marker 与六后像；validation 是固定 main554 的完整 checkout。两者 persist-credentials=false。不能用源片段目录或已提交后像的 clean checkout 冒充 fmt 覆盖。

BASE 必须有正确 HEAD/tree、clean status、原 index、27 build guards 和四个真实前像。两个新增路径同时通过固定 Git ls-tree 的零条目、真实 lstat absence、命名祖先身份核对，不能把异常当缺失。仅通过父目录 FD 的 O_EXCL|O_NOFOLLOW 创建新叶；每次写入 prefix、fsync/close 首错次错和完整回读都保留。

六后像作为真实 dirty diff stage，HEAD 保持 main554。暂存 A/AM 只允许两声明新增项；原四项 M，逻辑 cached diff 在 STAGED 后恒定。源和控制前后 pin 不变；正常 Git index stat-cache 刷新有完整记录，不误称为逻辑 patch 修改。

正常 FIX 只允许 AuthBus 原目标与事先由固定 Git 树声明的该 crate tracked regular .rs；FMT 只允许其真实 BEFORE_FMT dirty 路径。跨包、删除、额外新建、mode 改变、HEAD/cached diff/build input 漂移均拒绝。完整规则见 POSTPROCESS_CONTRACT_ZH.md。

## 原预算与失败边界

工作时钟2400s，从 setup 前开始；TEST1800s、FIX480s、FMT120s；child RLIMIT_AS 8GiB；每阶段磁盘至少16GiB；外层双流总32MiB；证据总64MiB，其中 final reserve2MiB。GitHub job45min、运行 step42min；原 cleanup drain 与 wait 各5s（不是合计5s）、失败观察 grace30s 不改。

128条 Controller.command 总帽不变。六目标替代十目标没有新增逐目标命令；27 build guards 是进程内读取，不额外起命令。仍按继承的保守正常上界80、含单次 FAILURE_AFTER 上界87，含全生命周期最多一次 cat-file batch；不把 just/nextest 内部子程序误计为该固定表的独立菜单。

额外 catalog<=4096、额外文件<=128、单件<=1MiB、每轮额外完整字节<=8MiB、stdin<=64KiB。有限文件数不是完成保证；触及原共享帽时保存允许前缀并失败，不扩大上限。完整 JUnit 上限16MiB；失败观察到的文件不冒称 producer 已完整完成。

原 first/secondary、完整外层 stdout/stderr/returncode、双 EOF、group absence、HEAD/index/status/diff、每阶段源原字及控制前后 pins 全保留。原工具未公开的内部成功子进程日志不能被宣称已保存；AS 为逐进程界，不是整个作业 aggregate cgroup 界。GitHub job 保持外层生命周期。

TEST 资格仅对应 tested_source_state。FIX/FMT 后像及完整 diff 另记，不赋予已经测试的资格。早期命令0不替代最终 RESULT/完整 artifact/三阶段成功；留证 latch 阻止下一命令。

## 一次发布与接纳

源码先按 STAGING_REQUEST 分四批发布，逐字回读；没有实际 LAUNCH_282018_v4.json。唯一 workflow 只响应精确 V4 marker path 的本分支 push，run_attempt=1。marker sole parent、source_commit、实际 event.before 必须相等，parent 中 marker 缺席，launch commit 唯一变更是该 marker。

Root 审阅通过和全部源回读以后，只将模板 null source_commit 填成真实最后 source-stage commit，再另行决定 marker。此源包没有启动任何运行。接纳必须取得新的原 run/job、完整外层流/所有 artifact、RESULT、六目标/额外原 tracked 前后像、完整 index/diff、三阶段真实成功以及最终 source/retention 接合。任何失败/UNKNOWN 保留原身份，无自动补投。
