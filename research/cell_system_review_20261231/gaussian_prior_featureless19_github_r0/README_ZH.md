# Gaussian source-pair、typed prior 与 source fence：19 源组合草案

本包是等待原 source-pair R1 实际最终格式源码的静态组合。协议 status 明确为 unbound；prepare、source guard、launch 和 qualifier 保留原执行前 status 拒绝。不得发布后直接当作已获准的可执行门。

## 组合

固定生产父为 f9357e12607725ac29e957b7dc683a20b9009025。完整 19 源由 source-pair R1 六件、root typed prior 七件和 source fence 十二件组成，唯一路径 19，生产父像 7，新路径 12。三个共享文件为 cell_journal.rs、lib.rs、cell_gaussian_journal_tests.rs。先核 typed 的全部父字节等于 source-pair R1，再用唯一原上下文合入 source fence；其余 16 件保留各自原字节。完整来源与每个合并 hunk 在 THREE_WAY_MERGE_R0.json。

source-pair 读取当前和确切前驱完整 checkpoint；typed prior 只绑定完整模型、state、身份与 reply；source fence 在原 File/witness/Partition 中追加 tag10，并与旧 parent fence 共用写入排斥域。本组合没有加入 native19、ACT23、数值迁移或目标 Gaussian genesis/安装路径。

## 精确门

原 source-pair R1 的 13 条命令、工具版本、隔离缓存、held-leader 监督与 cgroup 外层保持。仅两条测试 argv 的 -E 改为精确 25 名。17 项来自这三片新增结构测试；另 8 项原 parent-fence 正常、故障和 replay 回归，模块全名从原注册链静态核定。完整 nextest inventory、过滤项和 ignored 项必须另行保留，不能把 25 当作库全部测试数。

旧 parent-fence 回归会使用原 Temporal split/local genesis fixture；此处零 Gaussian 数值迁移、零 HIA 编译/VM/native、零外部模型和零 worker 派发的范围不覆盖掉这些原测试内部的结构操作。

正式门仍为 no-default-features 的 Neuron library；未改 Cargo.toml、Cargo.lock 或 feature 注册，所以本片没有新的 Bazel lock 更新触发。任何 fmt/fix 仅允许改变列明的 19 源，完整前后 bytes/diff 必须保管，结果后仍需独立逐字语义审阅。不得把成功门自动解释为生产晋升。

## 先决条件与未执行状态

原 run 53288079198 必须按其唯一身份取得实际终态与完整 fmt_final；如其失败，保留失败而不运行成功件 reader。本组合最终必须据实际末态和当时生产父再次核对；任何差异须保留完整新身份并交 root 审核。当前所有 Rust 编译、测试、HIA/native、worker 和 CI 派发计数均为 0。源级注册/名字及 Python 控制语法检查不提供候选执行资格。

资源保持原 12 GiB cgroup、2 CPU、7185 s 触发、7200 s unit、7240 s 外等待，初始 60 GiB/剩余 8 GiB，target 45 GiB/home 6 GiB，原始单流 32 MiB、总 evidence 512 MiB，测试 ELF 2 GiB/其 ZIP 256 MiB，自动重试 0。
