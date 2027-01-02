# Lifecycle19 / 37 首次实际资格控制审阅说明

## 尚未执行

本封套固定 R70 `4ef693bc37ca94730c9626cc913f6c5f910d0e20`，root tree `08d234ac86c313f14be117a427052af5ea646658`，codex-rs tree `022fe35662772b313c134d01af571769340aa054`。14 个自有候选和 5 个 Selection20 实际已安装上下文逐字等于原 R1。全部 Rust / Cargo / fmt / Clippy / tests / HIA / native / dispatch / refs 仍为 0；本地只做了源码和控制的文字、AST、哈希与 shell 语法检查。

R70 的 37 个 Neuron 迁移增量是 Agentd 实际依赖，完整留在固定基底。本门没有把这些源换回旧版本，也没有继承其测试成绩。此前已核 71e 基底与未绑定草稿仅留作历史。

## 源码边界

运行输入是 19 件完整源码、8 个完整父像和 11 个 absent 新路径。3 个自有父像为 Agentd lib.rs、Agentd BUILD.bazel、Neuron BUILD.bazel；5 个上下文是实际 Selection20 末态。安装仅写 14 个自有文件，5 个上下文只读核验。fmt / fix 的允许修改集合也只有 14 件，其他全部已跟踪和未忽略源、锁、mode 均不变。

每次 fmt_initial / scoped_fix / fmt_final 后先完整观察原 namespace，保存完整 19 源、变化原字节和差分，再检查范围。既有第六路径式越界、五个上下文被改、mode 变化或非 UTF-8 内容均拒绝；被拒绝的快照不成为 EXPECTED。8 MiB 原始变更内容上限保留；由于失败内容可能 base64 编码，包含原父像的失败胶囊明确上限 12 MiB。超过捕获预算也仍保留先行的完整观察身份，不伪称已取得所有修改内容。

固定树容量独立核了 435 份完整 Git tree 回复，并重算全部 9753 个树对象到原 root。59,327 叶对象共 1,544,018,034 B；最大 22,313,323 B，59222 个普通文件、104 个可执行文件、1 个 symlink、0 gitlink。原 64 MiB / 3 GiB / 250000 entries 门无需放宽。两个超大的递归 API 回复没有用作完整证据，均拆分后完成。该检查只是保存的 Git 内容核验，不是 checkout 或 Rust 构建。

## 命令和特性

由原实际 Selection20 R1 控制派生。原 8 个 held-leader / WNOWAIT / 原 PGID 观察 / 清理 / reap 函数逐字不变；原命令执行函数、JUnit/log 联合验收、source check、tools/ELF pin 等也保持。完整 diff 包括所有新增 helper 与顶层 systemd 环境变化，函数相等只解释列出的函数，不代表整个脚本未变。

两根 package 是 `codex-hepta-agentd` 与 `codex-hepta-intelligence-eval`。两者都显式 `--no-default-features`，不添加 HIA/native 或 trusted-inprocess-eval。它不表示所有传递依赖默认特性都关掉：完整 metadata、选择这两个 root 的 normal/build/dev `cargo tree`、实际普通库 compiler-artifact 的全部 features/profile 都保留并分别解释。nextest listing 本身不含 compiler feature set，不会把 workspace-wide metadata 的 features 冒称测试产品的编译记录。

本轮 14 命令的实际顺序是版本四项 → fmt_initial → metadata → dependency_tree → scoped_fix → fmt_final → fmt_check → scoped_clippy → build_library → list_selected → selected_tests。这明确了计划文本中概述清单与真实执行顺序的区别。scoped fix / Clippy 保留原 just recipe 的 `--tests`；普通构建保存两个 lib 的完整实际产品身份，随后实际 listing 构建两个 test ELF。先完成全部 fix/fmt，再首次测试。

所有计数由本轮 listing 决定。必须且只选择 37 个身份：10 个生命周期 + 7 个原结构测试，另加 Selection20 原成功协议中全 20 个上游回归。完整 listing 中其他 ignored 与 filtered 会原样列明，不声称全库 zero-skip。37 名字逐一保留，retry=0，threads=2。selected_tests 阶段明确允许最多 900 s，仍受原 7185 s 总截止约束；不是把原 300 s 小 crate 预算默认为 Agentd 成本。

## V8 与两个真实测试产品

Agentd 的实际 dev 依赖需要原 code-mode / V8。工作流使用固定生产 `scripts/hepta_ci_v8.py` 及其原官方 checksum resolver，在网络准备阶段取得完整 archive、binding 与 checksum。新的只读 helper 验证同一私有 TMPDIR/codex-package 的原完整两件、checksum 精确集合与全 SHA，并把两环境变量明确交接给 systemd。30 s 身份读取边界、512 MiB archive 与 16 MiB binding 上限固定；不把传递 PATH 的旧修复当作已经传递 V8。运行入口、测试前、最终分别重核同一原件。没有加入 HIA 编译、Codex bin 或 worker bin。

两个实际 test ELF 均在任何测试前完整流式存入 `CLOSED_TEST_PRODUCT.zip`，每件最多 2 GiB、合计最多 4 GiB，ZIP 最多 512 MiB；整个 evidence 最多 1 GiB。与旧单 ELF 控制相比只明确扩大这一保管数量和容量。原 2 CPU / 12 GiB / 7185-7200-7240 s、target 45 GiB、CARGO_HOME 6 GiB、初始 free 60 GiB / 持续 free 8 GiB 均保留。原 SHA/metadata 在测试后复核；不复用旧 test ELF，不共享写旧缓存。

## Bazel 与生命周期解释

原 1712 B Gaussian model.bin 的 Git blob 为 `ee654f4d0ab071fda1925f762a987d242ba570b2`。新增 label 流入 Agentd 原 `_SELECTED_STARTUP_FIXTURE_SOURCES`，再与已有 SQLite fixture 一起进入 `unit_test_compile_data_extra`；原 defs.bzl 在真实 rust_test 中把它用于 compile_data。Neuron 只向 Agentd package 导出该原 fixture。另两个原 #[path] support 已在列表。没有 Cargo/lock/feature 更改；本门包含原 buildifier，但不宣称实际 Bazel build。

首次静态检查器曾错误寻找不带 SQLite 前项的直接赋值，实际 BUILD 已正确保留 `sqlite fixture + selected fixtures`；原检查器源及 exit1 原件保留。后继检查器只修这个文本断言并绑定完整 manifest/protocol/source/checker SHA；最终 136 项文本核对与 9 个 shell 语法检查通过。没有由该静态结果推断 Rust 借用或 API 已通过。

10 个生命周期用例的 11 次 fixture 构造、两组 4096 行窗口是功能输入；原 head extension 使用真实 provider 行为。trust 在回调前是点时内容，不授回调后的持续权限。callback panic 引起的 trust mutex poison 按源码设计保留，不为“成功”再试。所有完整内容使用仍是只读：Gaussian 质量、fresh-task adoption、same-history migration、clock issuer、worker dispatch、Unissued 解锁均不在本门结果中。

## 发布与后续验收

待 root 审阅本目录完整控制后，由 root 决定一次独立 push。运行 namespace 只放 manifest 列出的 10 个输入文件加 manifest 本体；workflow 同字节另装到 .github/workflows。审阅、容量、来源差分、静态原件放外侧审计目录。当前没有任何 branch/ref/workflow 激活。

只有原 workflow/outer/14 commands 正常闭合、同一原 JUnit/log/listing 的 37 PASS、全部源和 ELF 守卫、完整原 archive 上传与保存字节复核共同成立，才闭合本轮工程门。任何失败/unknown 均保留原件、停止，不改旧身份或自动重跑。实际 fmt/fix 源末态仍须 root 逐字审阅后才可做主线三方合并。
