# C1 owner 与多模态共享编码桥接：实际 Rust 资格记录

## 结论

两个精确 PR 候选均完成仓库规定的 test → fix → fmt 顺序。C1 原命名 binary 的 13 项测试全部通过，包括新增 7 项 owner 菜单/原子选择测试；bridge 包的 326 项测试全部通过，包括新增 4 项 stem→共享 encoder 测试。两个 just fix 均成功，随后独立源码观察确认所有 5 件候选源码与已测试输入逐字相同、两个工作树当时 clean。两个 just fmt 均成功，只产生下述 3 件 Rust 的排版差分。没有测试修复，没有在 fix/fmt 后重新运行测试，也没有修改 Git refs 或触发新的 GitHub workflow。

本记录保留测试输入的精确提交、完整原始 stdout/stderr、H durable 终态、格式化后全部源码、原始源码和双向精确 patch 检查。格式化后的源码未被冒称再次测试。

## 实际范围与环境

C1：PR 8821 候选 2ad6769662b496934d3e4195762a2d82278e2abd。
bridge：PR 8822 候选 4840389aac7761332e76deed788116148dd393a2。
两者共同 base：beab161a409ec0c621d016065c632a7af905cae3。

新隔离目录为 desktop 的 /home/qian-qi/.cache/ndu-c1-bridge-rust-282018-v2/{c1,bridge}；目标目录分别为同根 targets/c1、targets/bridge。未写原 dirty checkout，未写冻结 MiniLM source_v6、target 或 ELF。新 Git 对象目录仅以只读 alternates 引用已存在对象缓存。全部具体 source pin 和完整 AGENTS/manifest/toolchain 输入见 CHECKOUT_RESULT.json。

实际使用仓库 pinned Rust 1.96.0、just 1.51.0、cargo-nextest 0.9.137。每次测试和 fix 的 H 限制为 1800 秒、CPUQuota 200%、MemoryMax 8 GiB、nice 15；CARGO_BUILD_JOBS=2。两个目标的工作树和 Cargo target 独立。fmt 为 300 秒、CPUQuota 100%、MemoryMax 2 GiB、nice 15。

最初新建 v1 checkout 时，稀疏 materialization 在原 300 秒子命令上限结束，H1；原目录与原失败记录保留。其后显式 v2 使用已存在对象缓存成功准备两份精确源；未清除锁。此运输失败不是 Rust 测试失败。原库存观察及成功 checkout 记录在包内；v1 失败记录固定在 /home/qian-qi/.cache/ndu-c1-bridge-rust-282018-v1/CHECKOUT_RESULT.json，2420 B，SHA256 36b44e25f9912feefc15c5add3c34ddd61f5eaf7e2d9a88bbc0e52a9ba9dae00。

## 实际命令与结果

C1 测试命令为 just test --locked -p codex-hepta-ndu --bin ndu-modality-portfolio。
bridge 为 just test --locked -p codex-hepta-neuron。
它们均调用仓库 scripts/run-nextest.py，没有绕过原 test recipe。

C1 job desktop/1a2b8750f5f-49c7-25a：
H0，13/13，1 binary，0 skipped；完整 stdout 0 B、stderr 7105 B。
bridge job desktop/1a2b875d421-49c7-275：
H0，326/326，7 binaries，0 skipped；完整 stdout 0 B、stderr 47963 B。
新增 7+4 项测试名称及其 PASS 原行均保留于原日志。

C1 just fix -p codex-hepta-ndu：desktop/1a2b879c59b-49c7-2eb，H0。
bridge just fix -p codex-hepta-neuron：desktop/1a2b879e59e-49c7-2f0，H0。
命令按仓库原 recipe 执行 cargo clippy --fix --tests --allow-dirty；没有修改依赖或绕过警告门。日志中的未使用 imbl patch 提示来自原 Cargo 图；测试与 fix 均正常结束，没有为消除此提示运行 cargo update。

随后源码观察 desktop/1a2b87b9678-49c7-31f 为 H0：
两个 status/diff 都为空，5 件源码 pin 均与测试前相同。

两个工作目录各执行 just fmt --base beab161a409ec0c621d016065c632a7af905cae3：
C1 desktop/1a2b87bd21f-49c7-32b、bridge desktop/1a2b87be673-49c7-32d，均 H0，完整 stdout/stderr 均为空。该 --base 接口已从仓库原 format.py 全文核验，覆盖候选已提交的 Rust 文件，并非只格式化未提交变化。

## 格式化差分

C1 owner：1 hunk，+1/−5，只将 FnOnce 类型签名合为一行。
C1 tests：8 hunks，+86/−42，只调整换行、缩进及常规尾逗号。
bridge tests：6 hunks，+32/−8，只调整换行、缩进及常规尾逗号。
bridge lib 与实现模块逐字不变。两个 git diff --check 均退出 0。

所有 15 hunks 已在缓存中独立逐上下文、逐行数检查：
原始源码 + patch = 实际新源码；新源码 + 反向 patch = 原始源码。
每件原始和新源码均再次按完整 bytes/SHA256 核对。
POST_FORMAT_SOURCE_RESULT.json 是实际桌面生成并完整回读的 127434 B 原件，
SHA256 055920bf1cd29289797ad42e452f650b1249b7d62cdb5a975861aeaf26701a1a。

## 接受边界

这是上述精确 Rust 目标的实际资格结果。它不声称完整多模态模型训练完成，也不把测试中的 EchoDriver 当作真实 encoder。C1 owner 薄原语通过不等于尚未接线的全局 joint evaluator 已在生产运行。没有自行 merge、修改 PR refs、重发 queued CI 或运行全 workspace 测试。Root 可依据本包的精确格式化源码/patch 串行更新对应 PR，并单独记录最终提交身份。

所有阶段的完整实际请求、idempotency key、job digest、资源上限和 durable 终态见 EXECUTION.json；空日志也作为明确的零字节原件保留。
