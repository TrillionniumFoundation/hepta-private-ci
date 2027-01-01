# F32 raw sidecar Actions V2：实际失败与最小修复

状态：V2 仅准备源码，尚未安装、编译、执行控制或触发 CI；未修改任何 ref。原 run 53127722531 的完整失败原件保留，生产集成候选树 a72ad5b6c446da4924e7b6f9de00f13ca9abe1c8 不变。

## 1. 已观察到的失败

原运行提交 30d4d4343b9307c660179ead34f2d846726d432a，job 164517030289。Root 回收的 artifact 18396442734 为 3,679,973 B，SHA256 a53fbe67cad4b371fc3d409cc841d318ae15027ec720e82c7c5792b03b7b2503；seal full=true，55 个原始成员。此次独立只读核对完整 job 日志、build.stdout、build.stderr 与 RUN_RECEIPT，没有读取 PRIVATE_DOWNLOAD_CONFIG。

实际 Rust 工具链 1.96.0 的版本、host、官方 commit 均通过；一次 locked fetch 也成功。build 原 wait4 明确 exit 101，非 UNKNOWN。build.stdout 含 69 条完整 Cargo JSON：58 compiler-artifact、9 build-script-executed、1 compiler-message、1 build-finished(false)。唯一报告的编译错误是原 native_dispatch_admission_tests.rs 第 16 行 include! 所指向的 hia/tests/fixtures/native_dispatch_admission/original_validator.rs.txt 不在 sparse checkout 中。

原 build 的 user CPU=22.315356 s、system CPU=2.446405 s、合计 24.761761 s；通过清理观察的 wall=35.983278592 s，wait4 peak RSS=377668 KiB。原控制启动计数为 0，未得到测试可执行文件或运行 12 项控制；模型、native producer、H 调用、旧测试执行均为 0。正常依赖构建脚本的执行不能误写成零构建工作。

stderr 的 unused imbl patch 文字只是 warning。本次错误不支持改 Cargo.lock、改依赖版本、去掉原测试或缩小 workspace。编译在缺文件处停止，因此也不能预先保证补齐后不会出现其他编译问题。

## 2. 固定编译输入闭包

保持同一生产 baseline 92d7285263766dce888f7d18ec46f4e5f1960fa1；原 root tree cc276b7806c71e045649419a9ac62987a7ff3218、codex-rs tree f1c949e7d70bb3be78e7da73ccd30fc951b2067f、hia tree e4739a7acddc223dd2f1c6b7d0e87e96e41bbca2 均绑定。

读取并扫描三个相关 crate 的全部 114 个原 Rust 文本及 4 个 Cargo 清单，再检查五个 candidate 覆盖文本。原 crate 总路径库存 135 个文件；这里明确区分路径库存与编译引用扫描，不声称对全部旧实现完成新的语义审阅。原 63 个字面 #[path] 均在完整 codex-rs 内解析；candidate 增加的 3 个模块路径同样可解析。没有发现这三个 crate 的 build.rs，也没有 include_str!/include_bytes! 或动态 include 参数。

8 个外部 include! 全部来自四套原 admission 测试。每个 fixture 已完整读取，核 Git blob、UTF-8 字节数与 SHA256，且没有再嵌套的 include/path 引用。8 文件总计 13,758 B。COMPILE_INPUT_CLOSURE_V2.json 保存源文件/行号/表达式/解析后的路径/固定身份，以及完整扫描范围和实际覆盖边界。

新增 sparse 目录为原 dispatch、event、observation、reserve 四个 fixture 子树，分别 7/20/20/6 个 blob，总 53 blob、98,366 B。Git 默认 cone 模式还会物化 hia/、hia/tests/、hia/tests/fixtures/ 的直接文件；按同一完整 HIA 路径树计，新增 HIA 部分共 1,370 blob、31,341,514 B，其中祖先层直接文件为 1,317 blob、31,243,148 B。不能把 98,366 B 误称整个 checkout 增量。已有完整 codex-rs、root .cargo、原 path/vendor 内容保留，未改变原空间、时间或磁盘限额。

## 3. 实际最小改动

五个 Rust candidate 文件及全部 12 个父控制和独立 ignored crash_child 原字节完全不变；原 owned_children.py 的 5,784 B 也完全不变。

V2 只在新 namespace 增加四个 same-baseline sparse 目录，并把 8 个 required fixture 的 SHA/长度加入原 unchanged_files。原 overlay() 在工具链安装之前逐件读回、核 pin 并保留原 fixture 字节，之后的 source-before/source-after 流程也覆盖它们。缺失或不匹配会在安装/fetch 之前拒绝。

原 V1 的 original_lock_preserved 与 original_workspace_preserved 初始都是 false，只有完成全部控制才赋 true，所以原失败回执的 false 不是“发现 lock 已被改写”。完整 final source 列表中 Cargo.lock 仍为 426,853 B / e761f34c0388cfaad6f981e8a77acca463ac788bf435025399019792ed86dbc5。

V2 两字段初始为 null/not_reached。final 稳定读到 Cargo.lock 时，先记录 expected/observed 与 true/false，再对不一致拒绝；不会因为前面的 build 失败而自动把 lock 标成 false。完整 workspace 的终态字段只由 source_after_controls 的实际 Git status 比对赋值，未走到该检查仍为 null；pinned source 相同与全 workspace 后置检查不是同一主张。

原 V1 receipt 文件和 stdout 的内容除了 I/O 截止计数不同，没有数据丢失：文件 write_bytes_returned=1,794,241，stdout=1,817,207，差额恰好等于 22,966 B receipt 文件；write/open/fsync 等分别增加一次。两个原件都保留。V2 在写 receipt 前仅序列化一次；文件成功写入时，stdout 原样输出同一 raw bytes。自身写入/fsync/stdout 不被追溯加进这个冻结快照。若 receipt 写失败，部分原文件保留，另输出明确 failed_or_incomplete 和 receipt_write 错误的新快照，不声称它等于部分文件。

## 4. 准备与执行边界

本包包含完整新 owner、seal、workflow、binding/protocol/freeze、固定 compile-input 清单、原五 Rust 文件和原失败的完整 compiler stdout/stderr/receipt。ADMISSION.json 保持 authorized=false，expected_before 为待 Root 绑定占位。Root 应在独立审阅后绑定新鲜父提交，更新 admission hash 与 workflow 两处引用，再单次非 force push；本准备未移动 ref，未派发新 run。

仍用 exact Rust 1.96.0、同完整 Cargo.lock、一次 cargo fetch --locked、一次 --locked --offline --no-default-features 的 lib test --no-run 构建，以及唯一原模块过滤执行。预期为 12 passed、0 failed、1 ignored；四个 SIGKILL 仅由四个受拥有控制创建并回收。未引入额外套件或重放历史控制。原 setup/fetch/build/controls 的 CPU、wall、AS、日志、磁盘、archive、job 45 min 限额均保持。

此次准备只进行了源文本/原始日志/JSON/路径与字节身份核对。代码是否成功编译、12 项控制是否通过，必须由新的明确准入运行给出。真实模型 backend、resident tensor rollback、held lease、实际 adoption、power-loss durability 等仍不由这项文件系统控制证明。
