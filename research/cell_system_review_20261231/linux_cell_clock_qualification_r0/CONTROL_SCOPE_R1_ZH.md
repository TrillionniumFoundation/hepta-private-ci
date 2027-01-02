# Linux clock4：独立有界控制草稿 R1

这是尚不可派发的控制候选。四份 Rust/Cargo 候选及两个完整父像保持原 R1 字节。没有导入或执行候选，没有 Cargo、Rust 测试、B3、HIA、应用、worker 或 owner 调用。工作流 `if: false`，入口在任何安装、服务、构建或测试前要求已绑定状态。原 R0 草稿和恢复记录保留。

## 1. 来源与待绑定范围

本控制原始来源是 dcf5832b31b24b0d8463a5d5b29901f5515d0f44 的完整生产树，四件胶囊是 e566d91ab176200a6ed8cc41e392ddd6d75be729。两父件必须逐字相等，两新路径必须真实不存在；完整 tracked source 必须逐 Git blob、mode、SHA 验证。唯一已授权 symlink 只读链接本体，保留 O_PATH/nofollow 身份，不读取目标。初始完整清单沿用更严格的 2 GiB 门；其后源树总门为已审 4 GiB，二者分列。

主线持续变化。根节点已给出 R70 作为后续生产上下文；在激活前须另核实际父件、完整 Cargo/feature/source 闭包并明确生产重基身份。本草稿没有只改 base SHA 冒充完成重基。最终还须冻结 fresh main、整次提交所有 changed paths、唯一 marker/operation_key 和最终控制 manifest。没有自动追 head、部署或采用权限。

## 2. 编译之前的实际依赖门

clock 图固定 `--no-default-features --features linux-cell-clock`，保留 normal/build/dev；普通默认 lib 图保留 normal/build。两份 full cargo metadata 和 cargo tree 均保存原字节，各图的解析与源核对合用 300 s，不把 metadata、tree、审计分别加时。

实际本地特性须处在已审静态上近似中。所有选定 registry/Git 来源核全文件；Git 来源固定完整 commit/blob/mode。出现 HIA/V8/deno、额外特性、未知来源或锁漂移即停止在编译前，不自动补工具链或放宽特性。其它 workspace metadata 节点不是目标已经选择的图。九个普通 build.rs 引用 HIA helper 的事实保留：依赖已读 feature-off 早返，不能声称没有编译这些 build.rs。

## 3. AGENTS、源码编辑与七项测试

按原仓入口运行 scoped `just fix`、`just fmt --base`、Bazel lock update、格式检查和 lock check。Cargo.toml 仅增加 feature 也不豁免锁检查。两个新 Rust 文件由原 BUILD glob 覆盖，无新 include 数据；本轮 Bazel 只检查锁，不声称该 feature 的 Bazel 编译。原 just fix/clippy 自带 `--tests`，可以编译检查未选测试目标，但不执行它们。

只有源码与锁保持完整原字节，才继续一次普通 default lib build、clock scoped Clippy、一次 nextest list，以及一次 `just test --retries 0 --test-threads 1`。完整库测试清单保留；协议选定七项中五项是纯域检查、两项实际读取 Linux proc/ns。实际系统不支持时失败，不跳过。nextest list 会编译测试库，不能记作零编译。

fmt/fix/Bazel 实际改变任何声明文件，保存完整 after 字节、mode/hash 与 diff，然后停止在普通 lib/list/tests 前；新源须另审。本轮不在同一运行中给自己修改的源码追加资格。

## 4. 失败保管与环境诊断

若阶段先失败，先在原剩余门内保管六个声明可变的源/锁，再尝试完整 tracked snapshot；即使完整 namespace 或快照拒绝，已取得的原字节、缺口与错误仍保留。追加保管最多使用 220 s，最迟在原 worker 起点 7175 s 前结束，没有延长 7185/7200/7250 s。未知额外目录、不可读路径、部分输出不称完整结果。

stdlib 冻结和全部重核逐字复用已完成 36 案/678 控制检查的五个原函数。192 MiB、4096 文件、ordinary/nofollow、精确 EOF 和读前后身份守卫不变。拒绝前保存实际 path/type/stat、已用/剩余额度、完整 pinned prefix 与具体错误码，不能推测失败对象。原机械测试不重复，也不能称新 runner 环境或 clock 已通过。实际入口 Python 必须与记录的 resolved ELF 一致。平台信息直接用 os.uname，不隐式运行 uname 子命令。

## 5. 原身份监督与实际限额

复用原 systemd InvocationID、PIDFD 与 held cgroup FD。只有原服务严格成功终态才可资格通过；失败终态仅用于清理同一原身份，不把 failed 改 success。每阶段以 WNOWAIT 持有原 leader，经两次完整进程组扫描后才 reap，不在 reap 后向旧 PGID 发信号。所有失败、超时、未知回收均保留。

服务 7200 s、worker 7185 s、controller 7250 s；12 GiB memory、swap0、2 CPU、4096 tasks。Cargo jobs2，测试线程1。各阶段上限从属于全局，不累加成额外授权。初始可用空间至少 60 GiB，每阶段及每次保管前至少 8 GiB；source4、target48、Cargo6、Bazel4、resource8 GiB 分别计量。

完整 evidence 递归检查日志，每件 32 MiB、总额 256 MiB，含 setup、control/commands 和 stages；运行中 lstat 只是限额观察，不能代替终态全文 hash。源码/工具 Git tree 的列表单独 16 MiB；其它普通控制响应仍 4 MiB。

原测试 ELF 上限 1 GiB；产品 raw+manifest 2 GiB，产品 ZIP 2 GiB+16 MiB；全 evidence raw+manifest 3 GiB+16 MiB，CLOSED_RAW ZIP 3 GiB。各门在实际字节层分别检查，不依赖压缩率。ELF、ZIP 以 1 MiB 块读写；两个 reader 的 AS 为 512 MiB，不整件分配多 GiB。每阶段 8 GiB 剩余门不保证任意满额输入都能完成；空间或时间不足按失败保管，不能临时抬额。

## 6. 联合验收与尚未完成项

14 个原 worker 阶段、七条真实 JUnit/PASS、完整实际 test ELF/default lib、源码/依赖/环境 before/after、原服务身份与 Actions run/job/upload、无 FAILURE、全部 CRC/SHA，以及外部原保存件读者必须共同成立。仅有 COMPLETE 文件名不能抑制 partial capture；完整原 receipt 和 ZIP 必须已经一致验证。外部 reader 不执行测试、clock 或应用。

本 R1 只有源码构造、AST、字段/调用点核对及逐函数字节比较。没有真实服务/cgroup故障注入、Cargo resolver、Rust、Bazel 或 clock 实测。后续生产重基、实际 runner 环境、根端最终静审与唯一发布绑定仍是明确前置条件。原 36 案只是独立普通/注入文件系统回归，其原终态和范围不因复用而扩张。

