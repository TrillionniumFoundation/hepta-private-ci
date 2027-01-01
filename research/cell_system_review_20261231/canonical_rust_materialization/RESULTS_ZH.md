# 固定 57a Rust 内容基底：真实恢复结果

唯一新材料化实际成功，权威外层 exit 0、输出完整；程序记录 17.647461 秒，网络获取、构建、测试、科学和 provider 作业均为 0。恢复范围是固定 57a18477555f9479b32fd0eb1790f26ef8d31386 的完整 codex-rs，加上未变的 33 个根文件、scripts 和 .cargo 全子树：10,574 个 Rust workspace 文件加 228 个支撑文件，共 10,802 项。research/tools 等没有恢复，不能称完整 main checkout。

实际新 local HEAD 为 8f344bd8503b8314dcfea5c0bba0d860b7767cab，scope tree 为 9aa09778c9a4715b92533489ae2fe8323bb243de；其 codex-rs tree 精确等于上游目标 5956334cf26dff12bd5ae6147c7516e28838b8f0。真实 Git status 干净。本地基线与上游 commit 身份分别记录，没有伪造 57a HEAD。

## 验证过程与身份

只读检查先确认原 9e 的全部 10,435 个不同 codex blob 可由既有 Git 对象和 alternates 读取，合计 110,783,860 字节。随后从 Git archive 导出干净的 10,564 文件原 codex 树，按完整路径集合、模式和 blob 验真，再应用 root 已冻结的 33 项差异（23 修改、10 新增；transport Git blob 5b69767f325456a4c10484a90fe1b58841cf8a35）。没有复制旧工作树中的 34 项阶段组合。最终全部文件再次核对 Git blob、SHA-256、大小与模式，并用新 Git index 生成目标子树，故结果并非仅以 archive exit 0 为据。

完整 VERIFIED_FILES.json 为 2,881,776 字节，SHA-256 0c0f3d1038393d0aba00d898f4aead86f3ca576a337b2da3c09c3262ca3be77d。清单含 10,741 个普通文件、60 个可执行文件和 1 个符号链接；vendor/bubblewrap/LICENSE 的真实链接内容为 COPYING，已按原 Git blob 独立核对。由完整清单重建的文件库存 SHA 为 2edc32dba2e6a445a6101d67a112f30bc1b4f034a7c7a3749e1b72a2cf1c12ff。

原工作树 10,807 项前后库存均为 fcd28949a6421f6f9e9828449bda91fdbb9b908ae586ee6b1003ebc3e282a5c4；原 .git 22 项前后均为 78bc6ef773a60f2264ca36ab4e7be85bb99c1b96f5966b398dfc024675f2fdd4。原目录及 Git 配置没有修改。

## 构建配方和范围

已全文追踪根 justfile（blob a215a76cf407ace9715bca39c20497014e7dd4dc）：fmt 经 scripts/just-shell.py 调用 scripts/format.py，test 经同一 shell 调用 scripts/run-nextest.py 和原 nextest 配置，fix 经同一 shell 调用 Cargo Clippy。完整 scripts/.cargo 及原 Cargo.toml、Cargo.lock、rust-toolchain、nextest 配置均保留并验真。新的本地内容基线让原 formatter 从真实 HEAD 和 dirty paths 推导变化范围；本次尚未运行 formatter 或 Cargo。

恢复范围中的 AGENTS 只有根 AGENTS.md 与 codex-rs/tui/src/bottom_pane/AGENTS.md；四个目标库没有更近规则。未使用的 Bazel、SDK、tools、research 和全语言 fmt --all 配方不在本次闭包资格中。

## 失败历史与保管

此前直接网络 fetch 的独立尝试仍是失败：init exit 0；fetch 达到冻结的 180 秒命令期限后 exit -15；wrapper exit 1、记录 181.653927 秒，未 checkout、未取得目标 HEAD/tree 资格。原输出为空，没有重试。随后只读核对确认原目录未变。本次成功来自已存在的对象及冻结 delta，未改写原失败。

新协议 Git blob 为 f4001001f4104b7b9eff08e1a90b4cb200e872a7，SHA-256 00995c98d1664507c3d10bbc9e8bf4e61338ca65bf974b545abcb9496f69412b；原 runner 13,755 字节，SHA-256 bad59fc5a7504c421e4dc3f55ca48007345dcd4781cfc5925861910d066d7293。冻结门为外层 420 秒、内部 400 秒、每 Git 命令 120 秒、2 MiB 日志、80 GiB 初始空闲，0 自动重试。

原失败私密包 34,780 字节、20 成员，SHA-256 0fa658ad87e171a0195f1905a4e16edbeebc79ae222cd731acfea50cd826a6f9。新恢复私密包 1,615,117 字节、150 成员，SHA-256 88e2dc12a4ba4894913ac314a0db23cd42a266e73a33ac49557f362b3bb44c2f。两个包均已下载并逐成员/整包核对，保留完整原请求、45 阶段输出和全部清单。125,112,320 字节的原 tar 留在原执行目录，没有重复放入小型包。

此结果关闭后续干净 Rust 源的材料化缺口。它不包含后续 C1、compaction 或 TerminalRead 组合资格；相关候选必须在独立副本上重新冻结并取得实际测试终态。
