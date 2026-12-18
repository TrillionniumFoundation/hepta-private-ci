# policy90 真实 just fmt：最小源码与执行协议

状态：仅源码静态审查和未引用 Git blob 交付。此处未启动 H、未运行 Python、未做 AST/语法测试、未运行 Git clone 或 just fmt、未修改远端 ref。RUN_DRAFT.json 的 source_commit / branch 仍为空，policy90 模块针仍须由 root 补齐；本草稿不可直接执行。旧 CI 的 fmt 结果只证明旧执行，不覆盖 policy90。

## 已读依据与固定原件

完整读取原格式器 bundle 61f14bb1ec18d7ff9f31187846eef35440a9098b（53,854 B，SHA256 66b966a2b18bfef52f039ec67653160169726fefd33ec372a958c35f10cad378），含五个原始文件，总源字节 50,582 B：AGENTS.md、justfile、scripts/format.py、scripts/just-shell.py、codex-rs/rust-toolchain.toml。新 checkout 必须逐件与这些原 bytes / SHA256 / Git blob 一致。目标 commit 若已修改它们则失败，不能用旧指令覆盖最新来源。

原 native_ci.py 0f9314aaf3e11d67ae4f9f0ba514e8230aaaad19 及 frozen phase b6e6ffa8e1fad77d9f23b217582d38409198567e 已全文读。AGENTS 要求代码改动后在 codex-rs 自动执行 just fmt；新 Python 不使用 __future__。justfile 的真实 fmt recipe 调用 ../scripts/format.py，默认工作目录 codex-rs。本包保留原五源和 phase 字节。

root 已恢复实际 preflight：job 1a287a6784b-774e-45ae，exit 0，stdout 933 B；just=/home/qian-qi/.cargo/bin/just，版本 1.51.0；git=/usr/bin/git；Python 3.12.3；解释器 /home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python。此处引用 root 的原件观察，未再用 H 读取。

## 稀疏 checkout 的关键闭包

scripts/format.py 的 changed_paths 会排除工作树不存在的普通路径。仅物化五个工具文件会漏掉未物化的改动，可能产生假的“无文件需格式化”。experiments 下的 .rs 或 Bazel 文件仍归 formatter；仅普通 experiments Python 不归该 formatter。

runner 先用真实 Git 历史执行完整、不受 sparse 工作树影响的：

    git diff --name-only --diff-filter=ACDMRT --no-renames -z BASE HEAD --

原 NUL 分隔 stdout 完整保存，2 MiB 流式上限超出即失败。对完整名单执行保守的 ownership 检查：justfile；任意目录 .rs；Bazel 所有名字模式；任意目录五类 Rust/Ruff 配置名；scripts、.github、sdk/python 下 .py/.pyi。只要出现其中一个改动，就在 fmt 之前失败，要求另行物化完整所属范围。删除或跨目录重命名不绕过规则；无效 UTF-8 路径也失败。分类略宽于 formatter，允许多报阻断，不允许漏报生成假的 pass。

全部 formatter-owned 改动确实为空且 checkout 干净时，稀疏 checkout 才能代表这个固定 base 下真实 formatter 的空选择。随后仍真实启动 just fmt --base BASE；它可能诚实输出没有需格式化的文件。这是新的真实 recipe 执行，不证明 experiments Python 被 Ruff/Black 格式化，也不替代 policy90 测试。

## 真实 Git、固定代码与执行顺序

root 先发布本包与最终 policy90 源码，确定不可变 source_commit，补齐 RUN_BOUND.json 的 branch 和 changed_code_files。每个条目含 path、bytes、sha256、git_blob。包含 runner、相关 policy90 Python；本包新添 frozen_phase.py 也列入。paths 必须是普通 experiments Python。每条针都须出现在 BASE..source_commit 真实 diff，并在 checkout 中前后 bytes 一致；runner 的内容身份必须是其中一条，防止执行未纳入固定 commit 的临时代码。

bound contract 可在源 commit 确定后单独保存并作为运行输入，原 bytes 被保留；不要把包含自身 source_commit 的 contract 放回同一个 commit。root 在被固定的 policy90 代码上完成测试后执行 fmt 一次。fmt 不运行数值、训练或模型模块，结束后无需仅因 fmt 重跑测试。

clone 使用正常凭据与网络配置，独立新目录：

    git clone --filter=blob:none --depth=128 --no-tags --no-checkout --single-branch --branch BRANCH -- URL CHECKOUT

用原生 sparse-checkout set --no-cone 物化五源与固定代码，再 checkout --detach source_commit；核对 HEAD 精确相等、merge-base --is-ancestor BASE HEAD 成功，保存真实 rev-list 距离。BASE=c48dc9df0021443679094df8d0fbedfa1fdf134e。128 层内缺 base/source 则失败，不加深、不另 fetch、不造历史、不换 base、不伪造 git diff。clone 不触及已有工作树，不写远端 ref。

runner 拒绝重定向 Git 对象库/索引/工作树的继承环境变量，不修复或改写它们。检查正常 PATH 中 git/just 等于已知绝对路径，真实执行 just --version 和 recipe 的 python3 --version 并严格比对；缺工具失败，不安装。五源与固定代码前后核验，fmt 前后 git status 必须干净，fmt 后真实 git diff --exit-code -- 必须成功。每条命令保存 argv、cwd、pid、stdout/stderr 及其字节摘要。

## 预算、进程组与失败记录

建议单次 desktop 操作：外层 timeout_seconds=150、MemoryMax=1 GiB、CPUQuota=100%、nice=15，不高于已有 tiny transport 的内存/CPU/外层预算。源码在 clone 前读取自身 Linux cgroup v2，要求有限 memory.max <=1 GiB、cpu.max <=一核；缺失或 unlimited 不准入。设置自身 nice 至少 15、RLIMIT_CORE=0、RLIMIT_FSIZE 至多 64 MiB。

全部命令共享开始后 110 秒阶段期限；单条最多 60 秒，原 phase 仅有一次 2 秒进程组清理预算。总流程 120 秒为源码观察期限，最终写 receipt/stdout 超时改为失败；它不是独立硬墙。outer H 的 150 秒终止能力须以真实 backend/终态为准。group_absent 必须来自每条实际命令的独立进程组检查，不能用 leader wait 成功或 outer receipt 替代清组证据。外层提前中止且无完整终态记录时按未知/失败保留，不自动重启。

普通 stdout/stderr 各 256 KiB、完整 diff 各 2 MiB，由原 phase 读管道时实施硬截断并杀组。超 cap 日志只代表保留前缀，不能称完整。输出/checkout 256 MiB 是命令返回后的观察门，不是硬总磁盘配额；至少 512 MiB 空闲仅是 preflight。clone 可能在任何有限预算下失败，不自动放宽预算。

保存四份逐字输入 original、每条命令日志/phase JSON、format_receipt.json。actual_just_fmt_invoked 仅在对应 argv 的 phase 确有 pid 后置 true，前置 deadline 拒绝不算启动。通过须同时具备新 H 权威终态 exit 0、receipt passed=true、各命令 complete=true / group_absent=true、精确 source_commit/输入针、真实 fmt 与 diff/status。H 原始 content.text 由 root 逐字归档。本稿没有宣称执行、测试或格式化通过。

无安装、无 retry、无自动新 key 重发、无 scientific rerun、无远端 ref 写入。出现 owner-file 阻断时将原名单交 root，不移除 guard，不借旧 fmt 结果闭合。
