# Hepta 的三包原生核验

[源提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/26eb2d635916be55600fdd1c47cc4d07d24e2805) · [文件清单](neuron_files.json) · [隔离脚本](neuron_workspace.py) · [记录](neuron_runs.json) · [原生编辑](NATIVE_EDIT.md)

## 何处可以重复

两台 Linux 机器使用 rustc 1.96.0 ac68faa20 离线执行。在原仓库根下读取 229 个文件，合计 5,409,918 字节。核对每项的 Git blob 和字节数。221 项为三个包及工作区清单、锁文件、工具链，另八项为测试与编译配置和脚本。临时工作区内三个包保持原字节。原生编辑示例在核心包测试后才加入独立副本。未改变源仓库里的 Rust 文件、Cargo 清单、锁文件及工作流。

原工作区含大量无关成员和补丁。本试验取原有包元数据、四项共享依赖、开发配置与 lint 表，只列出三个成员。nextest 的默认和本地配置保留到首个专用组之前，省略指向其他包的规则。根据原锁文件离线解析子图，核对每个包的名称、版本、来源及校验值均出自原锁。两台机器均为 3 个本地包及 24 个注册表依赖，派生锁的 SHA-256 相同。这种隔离无法覆盖整个工作区的特性合并、Bazel、跨平台行为或完整应用的进程边界。

两机均通过离线测试二进制编译、格式检查以及默认 Clippy，两机各有 2 条 len_without_is_empty 警告。单独的示例通过只检查本包的严格 Clippy。设备二没有可用的 nextest，本地离线安装时临时空间不足，已撤销这次未完成的构建。其编译不计入测试通过数。

## 运行时限仍须处理

设备一通过仓库的 just test 入口、local 配置、两个测试线程、关闭自动重试执行。首轮 527 项中 526 项通过，Neuron 322 项、Types 90 项全部通过，Infer Core 114 项通过、1 项超时。检查退出码为 100。初版核验脚本的外层进程只报告完成状态，内部的 nextest 失败仍写入原始 JSON。当前版本将内层失败、缺少执行器、数量不符一并以非零码返回。

超时用例 [pending_receipt_budget_is_protected_from_other_appends_and_released_by_result](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-infer-core/src/neuron_feature_journal_tests.rs#L258) 在接近容量时验证未完成请求的预算、拒绝追加、回执释放和重开恢复。首轮 60.027 秒被终止，单独重跑 60.017 秒也被终止。单项诊断把观察上限从 60 延到 480 秒后，230.932 秒通过。保留默认上限，将同一个测试的临时文件放入内存文件系统，4.318 秒通过。后者没有断电持久性。

原方法每次写出都调用 sync_all，并在修改前复制记录表。因两次运行的存储介质、调度与负载不受严格随机控制，不能凭上述时间把全部开销归于其中一步。没有删除同步、缩小容量或跳过断言。单独记录较长诊断的结果，默认超时依旧成立。

## 复现方法

准备固定源提交的只读副本 HEPTA 和一个可用的新目录路径 ISOLATED，后者应尚不存在。执行器需要具备预装的 Rust 1.96.0、just、cargo-nextest、标准 Python 3.11 以上和锁内离线 Cargo 缓存。脚本使用真正的文件写入及同步，在临时目录运行。一次核验失败后先保留输出与退出码，再从已生成的独立副本选择诊断。

~~~sh
python3 -B -m unittest test_neuron_workspace
python3 -B neuron_workspace.py "$HEPTA" "$ISOLATED"
~~~

以下是可分别运行的诊断。每次都使用新的记录名，不要并发修改同一份临时配置。volatile 需要 Linux 的 /dev/shm。scoped 只把上述指定测试的终止上限延至 480 秒，退出后还原临时配置。原版对单项的延时诊断使用相同上限，且只选择该项。

~~~sh
RS="$ISOLATED/codex-rs"
python3 -B neuron_timing.py "$RS" single one
python3 -B neuron_timing.py "$RS" volatile two
python3 -B neuron_timing.py "$RS" scoped three
~~~

## 全部包的定向复测

[复测记录](neuron_scoped.json)中，只有上述单项采用 480 秒观察上限。在文件系统上完整重跑三个包，两线程、无自动重试，527/527 通过，该项用时 154.939 秒。比较两次 XML 中的 527 个不同包与用例名，集合一致，只有一个结果不同。结束后再逐字节检查临时 nextest 配置已恢复。主仓库设置未变，默认上限下的失败仍然有效。

在各自临时目录另做连续 64 次 384 字节追加、刷新与 fsync。文件系统单次中位耗时约 17.553 毫秒，内存文件系统约 2.561 微秒。该微测没有事务语义，不能等同于整个控制路径的延迟。此前一次启动没有返回明确结果，核查发现没有测试记录目录、配置未变，使用独立记录名重新运行，未重复计数。
