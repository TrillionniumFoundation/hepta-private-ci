# Same-hidden 补丁的完整 Agentd crate 集成检查

## 本轮结论

已发布的 same-hidden v2 补丁在真实 `codex-hepta-agentd` 包中通过默认 feature 下的库与全部二进制目标类型检查。外部 Rust 库直接引用该次完整检查生成的 Agentd 元数据，能够调用只读访问器，而重新拼装 `base` 与 `corrected` 字段会以 `E0451` 编译失败。此前仅靠资格 harness 检查局部模块的限制，在“真实 crate 可编译及其公开类型边界”这一范围内已补齐。

完整 codegen/link 构建仍未成功：首次实际 `cargo build` 遭遇 OS 磁盘配额错误。这里没有把 `cargo check`、元数据编译、已有 96 行数值资格或路由审计表述成二进制链接、测试套件执行、生产 actor 调用或真实 pretrained Transformer 来源证明。

## 精确源码与作用范围

| 项目 | 固定值 |
|---|---|
| 仓库 | `TrillionniumFoundation/hepta-private-ci` |
| 已发布补丁提交 | `a088b487b014aac584cd6ba4098d994bde79ddb3` |
| 该提交 root tree | `0eaba3bde183b08935c815f7dbcaea593c88eaea` |
| Rust subtree | `c24b56cd8cfff7139a1eccd98c74afe008f34a5e` |
| 格式化比较父提交 | `35d3c729b985037bdf7ddd71f49537a34dac9758` |
| Rust / Cargo | `1.96.0` / `1.96.0` |
| 最终实际源码冻结 SHA-256 | `178bc6c6f55db7a6d4b9098a8b654dfe5d5254e65f6da8734206038a78ad541a` |
| 最终源码冻结覆盖 | 10,579 个 Git 文件，112,551,321 字节 |
| 检查目标 | 库 `codex_hepta_agentd`；二进制 `codex-hepta-agentd`、`hepta-agentd-browser` |
| 默认 feature | `production-cognitive-write`，仅编译，不执行或授予写权限 |

源码由 ROG 上既有 Git HTTPS 权限检出到本轮独立目录；未修改活动工作树、Git/Cargo 全局配置或凭据。编译阶段使用 `--offline --locked`，没有修改依赖声明或锁文件。源码冻结逐文件核对 Git blob 与 SHA-256；最终 checkout 的 Git 状态干净。显式排除的 QA 数据文件为 `codex-rs/hepta-bao-adapter/qa/evidence/validation-20260908.json`。本轮没有读取 PFT 科学实验的 validation 输入，也没有重新执行 96 行数值实验。

来源与摘要见 [SOURCE_PREPARATION.json](evidence/SOURCE_PREPARATION.json)、[SOURCE_FREEZE_SUMMARY.json](SOURCE_FREEZE_SUMMARY.json) 和 [LOCAL_EVIDENCE_RECEIPT.json](evidence/LOCAL_EVIDENCE_RECEIPT.json)。

## 实际命令与终态

工作目录为独立 checkout 的 `codex-rs`，指定 `RUSTUP_TOOLCHAIN=1.96.0`、`CARGO_BUILD_JOBS=2`、`CARGO_INCREMENTAL=0`，target 目录也独立。

| 操作 | 终态 | 实际 wall time | 能证明什么 |
|---|---:|---:|---|
| `just fmt --base 35d3c729…` | 0 | 0.164386 秒 | 格式化通过，diff 为空，无产品源码修改 |
| `cargo metadata --offline --locked --no-deps --format-version=1` | 0 | 0.114420 秒 | 工作区包和目标元数据可解析 |
| `cargo build --offline --locked --profile dev-small -p codex-hepta-agentd --lib --bins` | 101 | 147.672123 秒 | 实际尝试 codegen/link；被磁盘配额阻塞 |
| 首次 `cargo check --offline --locked --profile dev-small -p codex-hepta-agentd --lib --bins` | 101 | 219.765633 秒 | 推进至 fleet/app-server；隔离检出缺少编译期 include 文件 |
| 补齐同提交 include 文件后的相同 `cargo check` | 0 | 8.228242 秒 | 默认 feature 下完整目标类型检查通过 |
| 真实 Agentd 元数据上的外部 getter 例 | 0 | 0.082021 秒 | 公开只读 API 可被外部 crate 使用 |
| 同一元数据上的外部错配构造例 | 1，预期 `E0451` | 0.089806 秒 | safe Rust 外部调用者不能直接重新拼装私有组合结果 |

第二次 check 复用了第一次的编译缓存；8.23 秒不是一次冷启动完整构建耗时。两个 check 调用合计约 227.99 秒，不包括源码准备和首次失败 codegen 构建。完整构建的 child CPU 为 284.968933 秒；两次 check 分别为 415.081754、10.259777 秒。峰值记录来自 `getrusage(RUSAGE_CHILDREN).ru_maxrss`，分别为 1,312,048、1,886,108、949,540 KiB；它是子进程最大 RSS 记录，不能当作整个并发进程组的同时峰值。任务申请 CPUQuota 200%、MemoryMax 8 GiB；本证据没有独立核验实际 cgroup 限额。

完整命令、环境、日志摘要与时间原值见 [BUILD_OPERATIONS.json](evidence/BUILD_OPERATIONS.json)、[FULL_CRATE_CHECK.json](evidence/FULL_CRATE_CHECK.json) 和 [FULL_CRATE_CHECK_V2.json](evidence/FULL_CRATE_CHECK_V2.json)。

## 所有失败都保留

1. **实际 codegen 构建的磁盘配额失败。** `reqwest` rlib 写入以及 rustc LLVM 输出报告 `Disk quota exceeded (os error 122)`。当时文件系统仍显示约 12.10 GB 空闲；文件系统空闲量不等于用户可用配额。没有改配额，也没有清理别人的文件。Cargo 完全退出后，仅删除本轮可重建的 `target`，共 6,131 文件、1,893,532,208 逻辑字节。原日志和源码均保留。quota 还使包装脚本写出的 `FULL_BUILD_SUMMARY.json` 成为零字节文件；它被作为原始失败产物保留，结论来自有效的逐命令回执与终态记录。
2. **首次 check 的源码闭包遗漏。** `hepta-fleet/src/module_catalog.rs` 编译期引用 `docs/modules/MODULES.json`。从相同 a088 提交补齐该文件后重新冻结：60,117 字节，Git blob `e4a5965a06b0af917130bd929158e714684a91bc`，SHA-256 `be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5`。没有改 include 语句或产品逻辑。
3. **一次 checkout 命令兼容性错误。** 该 Git 的 `sparse-checkout add` 不接受 `--no-cone`。最终先确认已有 non-cone 配置，再用 `add --stdin` 添加唯一文件。原始 stderr 保留；错误退出码 129 由一次同 stderr 的无修改重现单独确认，未冒充原始已保存的 return-code 回执。
4. **一次外部 probe 初始化选择错误。** glob 同时命中了 0 字节二进制元数据和真正的库元数据，初始化断言中止，未编译正反例。最终通过 Cargo 的 `lib-codex_hepta_agentd.json` fingerprint 选择实际库，再执行两项编译例。原始初始化异常保留。

原始失败日志分别见 [13_build_agentd.stderr](evidence/13_build_agentd.stderr)、[14_check_agentd.stderr](evidence/14_check_agentd.stderr)、[RUNTIME_ATTEMPT_OBSERVATIONS.json](evidence/RUNTIME_ATTEMPT_OBSERVATIONS.json)；补齐与清理回执见 [SOURCE_CLOSURE_EXPANSION.json](evidence/SOURCE_CLOSURE_EXPANSION.json)、[TARGET_CLEANUP.json](evidence/TARGET_CLEANUP.json) 和 [PREPARATION_ERROR_REPRODUCTION.json](evidence/PREPARATION_ERROR_REPRODUCTION.json)。

## 外部访问边界验证

实际 Agentd rmeta 为 5,488,048 字节，SHA-256：

`38c05922eecbede7899d2b64887611618ee51cd778d24c7df898da4b193dce21`

对应 Neuron rmeta 为 2,123,128 字节，SHA-256：

`757cdb071a6d2fb4df0d339acc56e3fd15c5d1d39f1942de9aaaab9c7310bb94`

编译采用 `rustc --edition=2024 --crate-type=lib --emit=metadata`，通过 `--extern` 指向以上真实库及其依赖目录，没有重新声明同名 Agentd shim。正例返回 `(value.base(), value.corrected())` 的只读引用。反例试图执行 `PftVocabularySameHiddenPredictionV1 { base, corrected }`，编译器明确报告两个字段私有。

见 [EXTERNAL_ACTUAL_AGENTD_COMPILE.json](evidence/EXTERNAL_ACTUAL_AGENTD_COMPILE.json)、[positive.rs](evidence/external_actual_agentd_v2/positive.rs)、[negative.rs](evidence/external_actual_agentd_v2/negative.rs) 与 [negative.stderr](evidence/external_actual_agentd_v2/negative.stderr)。该检查不执行模型，也没有链接可运行二进制。

## 闭合项与仍待完成项

| 边界 | 本轮状态 |
|---|---|
| 四文件补丁在实际 Agentd 包内可解析、类型检查且导出正确 | 已核验 |
| 外部 getter 可调用，safe Rust 无法重组私有组合结果 | 已核验 |
| 同一提交所需编译源闭包 | 已补齐缺失的 MODULES.json 并重新冻结 |
| 完整 codegen/link | 仍受磁盘配额阻塞 |
| 本补充轮的 crate 测试套件 | 未运行；未把 check 当测试通过 |
| 已有 96 行数值资格 | 未重跑，原 v1/v2 证据保持独立 |
| 真实 loaded pretrained Transformer 产生对应 hidden | 未闭合 |
| canonical Agentd owner 消费该真实 hidden 并返回 PFT 宽词表结果 | 未闭合 |
| 分布式共同目标、旧能力总体保护、全模型训练效率 | 不在本次工程编译证据的证明范围 |

下一补丁的文件位置、现有 owner/request/checkpoint 路由、Q24 与 F32/F64 契约边界，见 [INTEGRATION_ROUTE_ZH.md](INTEGRATION_ROUTE_ZH.md)。核心缺口是实际加载模型对同一 token 请求执行 forward，然后在已有 admission 和 owner 生命周期内直接消费对应 hidden；新 trait 或模拟 driver 本身不能闭合这一缺口。

## 完整证据归档

完整原始证据归档 `agentd_integration_evidence.tar.gz` 为 1,734,030 字节，SHA-256：

`09e4b350cf1aebb93a7cd5f3fd74061ffdfac23856c8688ba82b95ec2f11e4b0`

归档含 56 个文件、6,733,256 逻辑字节，包括两版完整源码冻结和原始包元数据；分块与所有归档成员摘要均已本地核对。归档保存在本轮交付工作区，未包含构建缓存或模型权重。此目录提交最终完整源码冻结与精简可读证据；完整原始文件索引见 [EVIDENCE_MANIFEST.json](evidence/EVIDENCE_MANIFEST.json)。证据按 root 的明确授权追加到研究分支，父提交固定为 a088；不修改产品源码或 main。发布后另行记录实际 commit、tree 和文件回读结果。
