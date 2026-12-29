# C1 版本范围与原生重测入口

**[已验证]** 发布头 9a3a840a 和冻结主线 26b5b860 的九件源码逐项相同。联合候选 8838165a、cdd47172 和 29adbe85 逐项相同的均为 8/9。唯一字节差异是 `codex-rs/hepta-agentd/src/lib.rs`，主线对象为 `5315c43fa5eb774ae2fce2f477e05a0ab2b62df3`，合并对象为 `a030fbd7eca57d8811893690300a385af9bc251a`。合并保留八条研究导出和五条 retained_selection 导出，各自模块声明一次。去除后者新增行并把前者从第 75–82 行复位至第 54–61 行，精确恢复主线字节。该结论限源码合并。

| 预检标签 | 对应版本 | 索引树前缀 | 预计文件数 | C1 同字节数 |
|---|---|---|---:|---:|
| c1 | 9a3a840a | f61fc3b5 | 22659 | 9 |
| 883 | 8838165a | 15075b20 | 22708 | 8 |
| 185 | cdd47172 | a1dc45ba | 22708 | 8 |
| 192 | 26b5b860 | a474b0d5 | 22789 | 9 |
| 193 | 29adbe85 | ead2cd27 | 22708 | 8 |
| 197 | 193 同步 192 的三棵非 Rust 子树所得候选 | 92e94458 | 22838 | 8 |

完整 Git 身份、九条相对路径、受测及发布字节差异、命令和测试名在 `scope.json`。197 在本包按树计算，不赋予提交号或运行结果。9a3a840a 与 26b5b860 的 codex-rs 子树同为 `f9cc49498073f8b3b6dd4168669d47fb867f3dbb`。193 与 197 的 codex-rs 子树为 `f78f51839ef09909ea9c406102a9081386d32ed5`。

## 复核

进入本目录后可直接验收元数据投影，Python 3.10+ 标准库即可。

```sh
sha256sum -c SHA256SUMS
python3 -IBO verify.py --check
python3 -IBO test_scope.py
```

本地带原件时另运行以下命令。元数据测试独立包 9 项通过、1 项需外层历史索引，有原件时 10 项全部通过。未启动 Rust、训练或推理。

```sh
python3 -IB verify.py --check --source ..
python3 -IBO test_scope.py --historical-index ../../audit/hepta_tree_meta.tsv
```

- `proof.zb64` 是 zlib 压缩 JSON 加 Base64，只含目录条目、引用、摘要、测试标识及脱敏测试末段。投影可独立复算 Git 树、历史选择器统计及 C1 发布摘要关系。源码与原生程序未随包携带。重验实际源码字节、行位和前后回退关系需第二级输入，第二级比较按 JSON 结构进行。
- 取件范围包括 `check158/` 的目录、Rust 和测试投影，`join151-published.json`、`normal185-published.json`、`revoke193-published.json`，`new192/` 和 `new192more/` 的 C1 文件及回执，`source197/` 两棵 Git 顶层、比较和增量，`mains197.json`，以及外层 `audit/hepta_tree_meta.tsv`、`stage11/agentd_recipe/sources.json`、`x-cache/h7/AGENTS.md`。精确输入摘要见解包后的 file_pins。
- 从 883 树目录见证撤去 97 项即得 C1 发布树，重新应用恢复 883。185 改一个普通测试，193 改两个测试。与 192 对照仅 experiments、research、tools 三棵顶层目录不同，且 193 未触及三者。同步 130 新增和 3 修改的目录身份，推导 197 候选树。验证器不对历史提交作签名或分支可写性判断。

## 既有执行与缺件

- **[已验证]** C1 旧门禁先因 docs/modules 未完整物化退出 101；补齐后全范围退出 100，550/553 通过，另 6 跳过。补构建 codex 后三目标定向 3/3，随后 fix、fmt 均为 0。六份源码的最终字节不同于受测版，未在该工作流中再次测试。原资源记录为构建并行 3、CPU 配额 300%、内存上限 16 GiB、nice 15。
- **[已验证]** 883 的历史四组库测试均为 rc=0，原始 Cargo 命令、39 个测试全名、过滤数及结果见 scope.json。Agentd 的 research_joint_portfolio 7 项、retained_selection 4 项，Bellman 的 joint_ 22 项，NDU 的 modality_portfolio 6 项。joint_ 含 1 项 dataset_bound 函数命中；跨包不可按名称裸搜。39 项源文件在各联合候选相同。此处只核原测试末段和回执，完整日志前导未附。
- **[未解决 / 纯概念]** 上述证据未给出 192 或 197 最终整树三包一次通过结果。旧三目标中 native_terminal_capture_driver、native_terminal_capture_durable_driver 及 support/native_capture_driver_host.rs 在联合候选中改变，durable_history 文件不变。使用原生目标筛选并保存实际测试全名和重试情况，不能硬套旧编号或通过数。

## 新原生验证交接

**[已实现]** `preflight.py` 可单文件放入只读验证目录。它仅使用 git ls-files 读取索引，并用标准 Git 规则重算整树。默认核实九份源码、构建前置和 114 个 docs/modules 文件的实际字节，`--all-tracked` 核实全体跟踪文件。项目可能使用暂存树，不依赖本地 HEAD。只读预检未核对未跟踪文件，建议使用独立索引副本、独立 target 和私有短 TMPDIR。严禁把联合候选当作未改变的主线测试。

已有构建资料中 883、185、193、197 对应项目相对目录分别为 `r4/step151-main/joint`、`r4/step185-normal/joint`、`r4/step193-revoke/joint`、`r4/step197-current/joint`。当前可用性需原机复查。仅在调度方已准备好原生测试资源后使用下列命令，JOINT、PREFLIGHT 分别为检出根和单文件预检的绝对路径。CARGO_HOME 沿用 `r4/step20/strict/pair57/cargo` 缓存。设置全新或已登记的独立 CARGO_TARGET_DIR，临时目录放在仓库外，三项 TMPDIR、TMP、TEMP 指向同一短路径。使用 Unix、Rust 1.96.0、just、cargo-nextest，并核验本地必要工具与仓内脚本依赖可用。以下给出 197 入口。

```bash
set -euo pipefail
export RUSTUP_TOOLCHAIN=1.96.0 RUSTUP_OFFLINE=1 CARGO_NET_OFFLINE=true
export CARGO_BUILD_JOBS=2 CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export GIT_TERMINAL_PROMPT=0 GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL=file
: "${CARGO_HOME:?}" "${CARGO_TARGET_DIR:?}" "${TMPDIR:?}" "${PREFLIGHT:?}" "${JOINT:?}"
export TMP="$TMPDIR" TEMP="$TMPDIR"
cd "$JOINT/codex-rs"
python3 -IBO "$PREFLIGHT" 197 "$JOINT" --all-tracked
cargo +1.96.0 --version
just --version
cargo +1.96.0 nextest --version
cargo +1.96.0 metadata --locked --offline --format-version 1 |
  python3 -IBO "$PREFLIGHT" 197 "$JOINT" --metadata-stdin
cargo +1.96.0 build --locked --offline -j 2 -p codex-cli --bin codex
python3 -IBO "$PREFLIGHT" 197 "$JOINT" --codex "$CARGO_TARGET_DIR/debug/codex"
just test --locked -p codex-hepta-ndu -p codex-hepta-bellman-operator -p codex-hepta-agentd
python3 -IBO "$PREFLIGHT" 197 "$JOINT" --all-tracked --codex "$CARGO_TARGET_DIR/debug/codex"
```

若测试返回非零，调用方应保留原退出码、日志和事后预检。三份链包仅在联合标签下检查固定源 `878b8f9bbdd03b642ff9745283126232fa83210e`。主线与 C1 标签应单独处理其自身解析结果。上述示例沿用源树原三包命令，构建并行 2 和离线条件为联合环境的约束。C1 的初次测试、第二轮、补构建、定向重验以及 fix、fmt 原始参数见 scope.json。不要在不可更改的验收树上执行修复或格式化。

定向复核时按需要选择以下入口，保留默认特性和原门限。原 AGENTS.md 第 66–70 行要求通过 just test 启动；历史 Cargo 测试命令只用于归档。新验收是对已发布来源的独立验证。

```sh
just test --locked -p codex-hepta-agentd --lib research_joint_portfolio
just test --locked -p codex-hepta-agentd --lib retained_selection
just test --locked -p codex-hepta-bellman-operator --lib joint_
just test --locked -p codex-hepta-ndu --lib modality_portfolio
just test --locked -p codex-hepta-agentd --test native_terminal_capture_driver --test native_terminal_capture_durable_driver --test native_terminal_capture_durable_history
```

retained_selection 是联合候选的附加控制。若需直接核验研究二进制可以 `cargo +1.96.0 build --locked --offline -p codex-hepta-ndu --bin ndu-modality-portfolio` 单独确认可构建性，不从库测试推导已运行该 CLI。预检会输出夹具中 EXE、cargo_bin 与 codex_self_exe 的行号，保留默认定位逻辑，优先按同一 target/debug 下的 codex 准备实际文件。仅有二进制存在和前后摘要，未证明每个调用最终选中了哪份程序。
