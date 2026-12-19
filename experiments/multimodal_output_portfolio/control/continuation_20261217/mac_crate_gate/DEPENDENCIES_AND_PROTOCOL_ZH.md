# Mac 受影响 crate 的真实 test → fmt 工程门

此包只完成源码准备与静态审查，没有启动 H、Cargo、nextest、just test 或 just fmt。ROOT 持 H 与 Git ref 写权限；代理只保存本包及获准的 Git blobs。它是新的 Rust 工程验证，不改变旧科学预算或旧未知格式任务的历史状态。

## 依赖与命令

最终 source_commit 待第二 Rust 阶段固定。格式基线保留首次 Rust 改动前的 b451a9adf7e1eebbb81626a421815dee7c0ad61d。第一阶段 14ef7d2238cf9cd394f8ab4e489a47ceb7e0bcd9 的父正是该基线；最终源码若包含后续阶段，基线仍须覆盖第一阶段，不能改成最后一次提交的父而遗漏先前 Rust 文件。

| 项目 | 真实来源与准入 |
| --- | --- |
| 平台 | ROOT Mac 原 preflight：Darwin/arm64，10 CPU；/Users/qianqi/HeptaRuntimeTasks 存在 |
| Rust | 仓库固定 1.96.0；ROOT 实际 toolchain list 含 1.96.0-aarch64-apple-darwin；设置 RUSTUP_TOOLCHAIN=1.96.0、RUSTUP_AUTO_INSTALL=0 |
| just | /opt/homebrew/bin/just，ROOT 已实读版本 1.58.0 |
| nextest | ROOT 已实读 cargo nextest 0.9.143；默认 PATH 的 shutil.which 返回空，不能据此说未安装 |
| Python | ROOT 实读 /usr/bin/python3=3.9.6，/opt/homebrew/bin/python3=3.14.3；just 必须使用后者。scripts/pyproject.toml 要求 >=3.10 |
| Git | /usr/bin/git，ROOT 实读 2.54.0 (Apple Git-157) |
| 链接器 | 执行前正常 xcrun --find clang 与 --show-sdk-path；缺失就失败，不自启安装 |

runner 自身用兼容 3.9 的标准库；执行仓库脚本的 python3 固定到 /opt/homebrew/bin/python3，并用版本门及 PATH 命中核验。若 RUN 的 cargo_nextest 为 null，runner 只检查正常 CARGO_HOME/bin/cargo-nextest；CARGO_HOME 未设时按 Cargo 官方默认用当前已知 HOME/.cargo/bin。它必须是实际存在的文件，随后通过 PATH 的真实命中与 cargo nextest --version=0.9.143 再核验。不会广搜文件、制作 shim 或安装插件。

工作目录严格为新 checkout/codex-rs，业务命令只有：

~~~sh
/opt/homebrew/bin/just test --locked -p codex-hepta-bellman-operator
/opt/homebrew/bin/just fmt --base b451a9adf7e1eebbb81626a421815dee7c0ad61d
~~~

原 justfile → just-shell.py → run-nextest.py → cargo nextest run --no-fail-fast 路径保持不变；正常 scoped 请求先用 cargo metadata --no-deps --format-version=1 --locked。不是 direct cargo test、只测试新增案例或替身 crate。第一条失败、超时、进程组未消失或测试后工作树变脏时，第二条不启动。

保留原 local nextest profile。其 default 配置 retries=1，因此 nextest 自身可能按仓库原规则重试失败测试，日志必须保留这些事实；runner 不重复任何 just 调用。没有额外 --workspace/--all-features、过滤器、profile 或锁文件改写。Clippy、Bazel、全工作区测试不在本次 scoped gate 的完成主张内。

## 已核源码闭包

已读根 AGENTS、真实 just recipes、just-shell.py、run-nextest.py、format.py 的版本/路径选择/Rust 命令相关完整块，以及六个正常本地依赖 manifests。workspace Cargo.toml 已完整结构解析。419,825 B Cargo.lock 原内容完整取到，未把取得原件说成手工读完每条依赖语义。

| 正常 crate | 正常本地 path 依赖 |
| --- | --- |
| hepta-bellman-operator | hepta-learning-ledger、hepta-types |
| hepta-learning-ledger | hepta-intuition、hepta-memory-retrieval、hepta-types |
| hepta-intuition | hepta-types |
| hepta-memory-retrieval | hepta-types、hepta-cognitive-types |
| hepta-cognitive-types | hepta-types |
| hepta-types | 无 |

外部正常依赖含 sha2、ed25519-dalek、serde/derive、serde_json；实际平台、特征及完整传递 DAG 由原锁文件和真实 Cargo 验证。不主动启用 ledger 可选 qualification-ack-only-recovery。没有声称已建立整个 workspace 的离线依赖闭包；metadata/编译遇到缺项须保留失败，不能补 stub。

稀疏集合为 .cargo、codex-rs、scripts，cone 模式同时保留根文件。根 .cargo/config.toml 确实存在，不能漏掉；整个 codex-rs 保留原 Cargo.lock、.cargo/.config、全部 workspace manifests、third_party patches，避免剪掉 Cargo 真正需要解析的成员。

固定 581d80327ae75eeaaa6fc7c5e738666303814c2e 的 codex-rs tree c46bea6a699cdd1395d8ea592efa10e3504dc56c 已完整只读：11,535 entries，blob 原始大小合 108,987,364 B，无截断、无 gitlink。这是源码对象清单大小，不是新 clone 的实测网络传输或 target 占用。

普通 Git clone 使用 --revision=<固定 SHA>、--depth=4、--filter=blob:none、--no-checkout、--no-tags。真实 BASE 必须在所取历史中且为 HEAD 祖先；depth4 最多 HEAD 加三层祖先，最终绑定须实核 base 距离 <=3。否则失败，不自动 deepen/retry。Git 官方 --revision 接受十六进制对象名并形成 detached HEAD：https://git-scm.com/docs/git-clone 。

## 原始身份、格式范围与结果

RUN 模板 source_commit=null 不可执行；其中三份 Rust pins 是第一阶段候选，最终绑定必须更新 lib.rs 并加入第二阶段所有新 Rust files。pin 核验磁盘原字节 Git blob/长度/声明 SHA256（若有），再核真实 HEAD:path，并保存原 bytes 与实际 SHA256。

完整 BASE→HEAD tree-level NUL 文件名差分中的 Rust 集合必须与 changed_rust 精确相同，且所有文件真实物化、属于目标 crate。其他格式 owner（脚本 Python、Just、Bazel/Starlark、相关配置）若意外变化则拒绝，不能用 sparse omission 制造空格式范围。

真正 format.py 按 owning Cargo.toml 取 edition，再执行安装的 rustfmt。末尾保存原 git diff --binary HEAD 和 NUL git status。fmt exit0 若实际改了文件，则 tests_passed/fmt_exit_zero 可为真但 accepted=false；ROOT 可从保留的真实 patch 接回格式修改。遵守 AGENTS，fmt 后不重跑测试。

## 资源、生命周期与验收范围

ROOT 提议 H 外层 1,800 秒；这是新的工程预算。runner 的 command_deadline=1,740 秒只控制后续命令准入及每次 wait 的剩余时限，**不是 Python hash/fsync/final publication 的严格整段硬 deadline**。receipt 明确使用 pre_publication_elapsed_seconds，并标记 outer_H_timeout_seconds_requires_verification=1800；ROOT 必须收回 H 权威终态后判断整个操作的真实耗时/超时。

| 命令阶段 | 有限时限 |
| --- | --- |
| clone / sparse / checkout | 各 180 秒，受剩余 command_deadline 收紧 |
| 整个 affected crate test | 1,200 秒，受剩余期限收紧 |
| genuine fmt | 120 秒，受剩余期限收紧 |
| 短命令 | 30 秒，受剩余期限收紧 |
| owned process-group 清理 | 2 秒，正常退出也观察 group_absent |

每次命令用独立进程组；超时与异常只清本次组，不找或杀别的任务 PID。group_absent 是该组的观察，不是假称 Mac cgroup 或逃逸后代全树证明；SIGKILL 等情况下原 H 状态与 partial 原日志仍不可替代。

独立 checkout、Cargo home、target/build dir、tmp，不写现有别人的 checkout/target。开始前 16 GiB free-space 只是准入观察，不是运行期硬磁盘 quota。CARGO_BUILD_JOBS=1、NEXTEST_TEST_THREADS=1 是并行数，不是单核 affinity、物理内存/cgroup 或 aggregate CPU 硬上限。原日志直接落盘，没有伪称流式 hard log cap。只走正常公共 Git/registry 依赖路径；不修改 route/profile/凭据或全局工具。

receipt 的 parent 与已 reaped children CPU 分别记录并相加；Darwin maxrss 各自按 bytes 保存，不相加成同时 RSS。CPU、elapsed 是最终 receipt 发布前快照，不包含之后 hash/fsync 的全部成本；H 外层真实完结时间另留证。

## ROOT 最后接线

1. 固定最终 source SHA、完整 changed_rust 与所有最终 source pins；保持首次代码前 base，实核 depth4 足够。
2. Python 填 /opt/homebrew/bin/python3；cargo_nextest 可填实际已观测绝对路径，或 null 使用上述唯一正常 Cargo-home 文件检查。缺件不安装。
3. 正常输送 runner 原件至新 flat 文件，例如 /Users/qianqi/HeptaRuntimeTasks/ndu-joint-crate-mac-20261218-v1.py，核 bytes/SHA256。
4. H 只启动一次：/usr/bin/python3 -I -B <已核原路径>，stdin=最终 RUN 的精确 UTF-8 JSON，cwd=已知任务父目录，外层 timeout=1800。新任务目录 /Users/qianqi/HeptaRuntimeTasks/ndu-joint-crate-mac-20261218-v1；已存在会拒绝，不删除或复用。
5. 收回 request.original.json、runner.original.py、sources/、每条 logs/*.stdout/*.stderr/*.json、receipt.json、artifact_manifest.json；标准位置产生 junit.xml 时也保存。checkout/target/cache 留原地。
6. accepted 仅指源码/命令门、test、fmt、clean 的组合通过；不是全部硬资源边界或科学主张通过。所有执行结论当前均为未运行。

官方行为说明：https://doc.rust-lang.org/cargo/reference/environment-variables.html 、https://doc.rust-lang.org/cargo/reference/build-cache.html 、https://nexte.st/docs/configuration/env-vars/ 、https://rust-lang.github.io/rustup/environment-variables.html 。
