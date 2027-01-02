# Direct SSH owner 只读观测补丁：一次隔离构建与 30 项定点测试

## 状态和范围

本包为 SOURCE_ONLY。准备过程中没有执行 Rust 编译、nextest、候选函数、H、SSH、provider、模型或工作流。Root 是唯一准入和 ref 写入者。未来只在公开 hepta-private-ci 的研究分支新增独立 ADMISSION 路径，以一次 push 启动本工作流；不向 hepta-runtime 推送，不打开会触发原大型 CI 的 PR。

固定源为 Runtime 837d0b1b78c1230b6953dcc6a35a738799961df7 / tree 3a5ff200118b2af16435ffd8f1ca271b90c91894。仅覆盖已审的五个 Rust 文件；它们增加只读状态，不重建、重启、替换 owner，不改原生命期或拒绝门。现场安装版本是否等于此 main 仍未证明。

SOURCE_BINDINGS.json 绑定原 Cargo.toml/Cargo.lock、三原文件、两新文件及全部候选 bytes/SHA。原锁共 362 packages，其中 360 registry checksums，其余为根 crate 与 vendor/ruzstd，无 Git dependency。完整 checkout 包含 fixtures、build.rs、vendor 和所有 targets；不裁剪 crate，不禁用原 tests。

launcher 通过实际 Git ls-tree 全量核 checkout 文件，再精确覆盖三件、新建两件。保留旧三件/新五件，运行后重核全部 tracked files 加新两件。只有这五件允许相对原 commit 变化；Cargo.lock 不变。package 源前后也逐项核验。

## 固定执行顺序

1. 官方 pinned checkout action 分别取得本次 research delivery commit 与 Runtime837d；persist-credentials=false，不触发 Runtime 仓库 workflow。
2. 核正面 ADMISSION/SHA、唯一 namespace、仓库/分支/push/run_attempt1、event.before 的 Root 新鲜父提交及 event.after 当前 SHA。
3. 源/freeze/锁身份，应用五件既定 overlay。
4. 新目录供应 Rust1.95.0 minimal，核 rustc -vV 和 Cargo；cargo install --locked --version0.9.137 cargo-nextest，保留实际工具 pins、version、其原锁及 crate cache 身份。
5. cargo fetch --locked --target x86_64-unknown-linux-gnu。之后 Cargo offline，不改变源、锁、features 或 dev/test profiles。
6. 唯一全 crate 构建命令为 cargo test --no-run --locked --offline --all-targets --all-features --message-format=json。沿原 CI 的 CARGO_INCREMENTAL=0 和 CARGO_BUILD_JOBS=1；没有 RUSTFLAGS/源码裁剪。
7. 两组各自 nextest list --lib --all-features 并核实际 matches 名单，再以同 filter run --retries0 --no-fail-fast --no-capture。外部配置固定串行，不修改原仓库配置。
8. 每组完整 JUnit 逐名等于 frozen roster，且无 failure/error/skipped/retry；失败时也保留已生成 JUnit。后验源/锁/选中 binary/package 身份。
9. seal 只盘点原件，不能将失败改成通过。先上传，再检查并保留真实 launcher exit。任何失败无自动重试、无更换版本/扩大预算。

## 测试和进程口径

TEST_ROSTER.json 列全30注册测试。必须实际新7/7与原23/23；源中数量不能代替实际验收。--lib 约束为原 library harness，拒绝重复名称或额外 test binary。

nextest 每 case 独立进程、并发1、重试0。两个显式 list 与两个 run 共4个 nextest parent；list 启动 binary 做枚举，run 内也枚举，这些不是 case 执行。13 个固定 phase leader 不等于全部进程数；内部枚举 PID 总数未额外 instrumentation，不能填成30。

新7测试体是纯 metadata，无 owner thread/child/SSH。原23含本机 fake-child、32并发children、512关闭循环与 PDEATH fixture，不能套用零 descendants。linux_parent_death_helper 顶层没有专用 env 时正常返回；真实父死由 controller_sigkill_terminates_the_original_direct_transport_child 驱动，不计第二次独立父死实验。

原 Python PDEATH driver 自身是最近 subreaper，waitpid controller/child，并在 finally drain 其 adopted children。正常路径不会由外层 phase 收养孤儿。外层实际收到 adopted child 表示泄漏/异常，拒绝接受，不改变原 fixture wait 条件。


## 资源、计费与终态

RESOURCE_CONTRACT.json 固定完整预算：job130分钟；launcher7200秒后 TERM，20秒后强制KILL。TERM/INT handler 在 phase 开始前安装，先 unwind 到 phase 的10秒有界清理。各 phase 自有更小 deadline。Popen每阶段仅一次；原leader的WNOWAIT/wait4和双流EOF独立观察，leader仍未reap时清理其原group。采用子收养只处理本进程内核报告的children，不猜PID、不联系主机。未确认终止、非零、缺EOF、溢出、写入/关闭/cleanup错误均不能通过。

RLIMIT_CPU/AS/FSIZE为每进程且继承，不是整树总CPU/物理内存reservation。编译AS12GiB，nextest run parent4GiB，新metadata每harness256MiB，原harness4GiB。新界不施给编译；--list对应harness也受同界。若原完整harness无法在该界启动，保留真实失败，不自动抬门。

owner self CPU、phase wait4、外层GNU time与Actions job duration分别保留，不将包含关系重复相加。每case CPU/RSS为null。source hash、供应、构建、枚举、测试、后身份均在真实墙窗内；后身份单列self CPU/wall。owner CPU是进程启动至最后序列化前，含imports；owner wall自main开始，不含解释器/import startup。最后receipt/fsync/upload不伪含在该前缀内。

开头需要14GiB free；运行阶段持续观察free<2GiB则失败。这是观察，不是磁盘配额/预留。Rust/nextest官方版本与源合同已核，但本次供应尚未执行，没有预先验证新runner可取得所有binary/dependencies；任何失败原样留下。cargo网络retry0，外层不重试；不作底层HTTP绝无内部恢复的不可证承诺。build/test均Cargo offline，没有宣称创建网络namespace。

## 原件与失败留存

保留每阶段原stdout/stderr、请求/结果/wait4、旧三源/新五源、完整tracked前后inventory、供应manifest/锁/实际crate SHA、实际list、完整JUnit、receipt、shell双流/exit、GNU time、delivery manifest。--no-capture流包含nextest状态文本与test输出，不声称拆分出了独立各case原流。

stream短写先按真实返回字节计数和hash，再sticky complete=false；异常也sticky false。关闭后另读实际文件完整身份，与capture counters分列。fsync/close/readback异常不跳过另一流的保存尝试。文件存在或库存完整不能使stream complete变true。

最多512件retained、每件64MiB、总512MiB；全部实际可得原件逐member SHA。多GiB target/cache不上传，selected harness只作全字节流式SHA前后绑定；不能把hash说成完整ELF bytes留存。hash单文件8GiB，tracked-source总1GiB，有界且不因debug binary大于512MiB而不必要拒绝。

每阶段stream超cap保留前缀并拒绝。hard kill、不可中断IO、磁盘故障、runner消失可能仅有failure prefix，甚至阻止最终upload；那时以可取得原件/平台logs为准，不补写完整成功receipt。

## 本轮不关闭的门

仅一组all-features全crate正常构建和7+23定点测试，不等于完整CI。no-default-features、所有原测试、Clippy、release bins/examples、prospective-merge仍pending。新增工具影响full-operator whole-catalog SHA；旧生产catalog保持原pin，本包不更新、不部署，不把只读补丁资格冒充生产ready。

原HIA过滤目录不因新工具改写；普通legacy十工具模式仍按原RUNTIME_TOOL_NAMES隐藏runtime工具。未来完整目录迁移需独立审核，不能偷偷修改既有whole-catalog通过。本轮不运行HIA科学、真实SSH目标、provider或模型。
