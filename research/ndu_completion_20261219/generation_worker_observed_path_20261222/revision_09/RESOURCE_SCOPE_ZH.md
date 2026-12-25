# Worker v9：补齐同一原提交的编译期资源

## 1. 本次实际阻断

v8 的实际 H 为 `1a2ad3eda56-d253-266e8`，request digest 为 `98ac58f399149d130fa8ccc144b81a8a6ed46f147f5f45b18c8d0173d1e0b8db`。它完整结束为 exit 1；原 6 项 profile 测试通过，另外 34 项没有运行。
本次完整 RESULT 为 4,581,793 B，SHA256 `819f2d431f09630bc6e015b58b79290cdf57fbb4160de26f6b5dae835b091cdd`；11 个原输出加清单共 12 件、6,268,201 B。
原编译 stdout 为 1,630,138 B，SHA256 `ea032349e646ecb2fd281202efb1b045e0b1af5611834eb36ddff3db542c6bbb`。其 1,434 条 JSONL 中唯一 compiler error 指向 `codex-rs/hepta-fleet/src/module_catalog.rs:15` 的 `include_str!("../../../docs/modules/MODULES.json")`。
原 Cargo returncode 为 101；Owner 的 wait、ECHILD、process_group_absent 和两流 EOF 都为 true，cleanup_error 为 null。本轮不是超时。历史 v1、v5、v6 的 group_absent=false 仍原样保留。
本次 current runtime epoch 的完整首末快照相同；本修改不会改变工具链、系统库或环境内容比较。

## 2. 原因及资源来源

原 `SOURCE_SELECTION.json` 固定 commit `3681dd297fe6b30b1bd27ca13b20e4d78c5ab655`，selectors 恰为 `.cargo` 与 `codex-rs`。
该选择完整包含 10,451 件、110,200,544 B，但未选仓库根 `docs/`。原已实际构建父的 10,453 件树同样没有此文件。
`module_catalog.rs` 的完整原 pin 为 14,778 B / `1372843a06d3aaefaad74b6adcd22a5720189e8f43f35cb59c26c336e6cd56fd`；Git blob 为 `0790a39596629b0d042cd1a343688f9f1cb43400`。
路径词法归约从该文件所在 `codex-rs/hepta-fleet/src/` 回到根 `docs/modules/MODULES.json`。
同一原提交中的真实资源为 60,117 B / `be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5`，blob `e4a5965a06b0af917130bd929158e714684a91bc`。
原 selection 为 769 B / `7507375948b2bcf04070ae77599ec71c0b5748bc251bb1599bbc73c8d5ca40a4`，blob `902b593c80b8ef1af2df7946adce9b16caa6ef63`。
两个完整原件都作为候选平铺 source 文件冻结。资源不是空 JSON、重建目录或后来的 docs 版本。

## 3. 编译期引用审计范围

固定 Git tree `632592bf531bcc323710151efef6bbdbefa63db6` 的 10,450 个 codex-rs 文件清单已完整读取，API 未截断。
完整读取 267 份原文件、5,987,729 B：包括 worker-host、infer-core、fleet 的全部 120 份 Rust 文件，9 个 build.rs，搜索定位的相邻引用文件，107 个相对搜索索引版本发生变化的原 Rust 文件及 4 个较大原文件。
搜索索引版本只用于发现路径。最终文件内容全部按原提交的 Git blob 取回；其中三份 NDU 原源码与已实际 v5 overlay 有已知差别，读取清单明确分列。
在已读范围内共有 164 个字面 include_str!/include_bytes! 引用、134 个不同目标；唯一超出原 selection 的目标是本资源。
TUI 的 36 个 concat 表达式、10 个固定目录参数展开的 360 个 frame 目标均在原 selected tree 中；这不把 TUI 声称为本 worker 的实际编译依赖。
定向 native 只读内容查询遭 SSH session refusal，未返回源码；没有用它推断任何缺失。相邻发现来自 Git。
这份有限源码审计不等于对任意 proc-macro、生成代码或整个 vendored 源树的编译证明；所有默认功能仍由随后完整 Cargo 及 40 项实际验收决定。没有执行源码、AST、编译或测试。

## 4. 最小源码行为

新 `compile_resources.py` 只新增一个固定资源。它先核复制的原 selection 全 SHA，并与历史成功父 RESULT 中同路径的原 pin 相接；再核原 commit、selectors、原 inventory 数量。
原 warm_state 仍先完整验证 10,460 件、110,331,776 B 的 canonical v6 checkout、固定 cache 与受保护原 source/evidence。原 warm_state 字节不变。
只有通过上述门后，才读取冻结 MODULES.json，核整文件 SHA256 及 Git blob 身份，要求目标缺省并逐个 create-only 创建 `docs/`、`docs/modules/` 和文件。
写入经过原 write_new 计费、flush/fsync、完整回读。原固定目录深度和普通文件门保持。成功后内存 expected map 恰多一项，成为 10,461 件、110,391,893 B。
原最终 tree_identities 对扩展后的完整树核全部文件；新资源另作收尾整文件 pin 检查。原 source/evidence 保持只读，唯一源码树变动是明确授权的同版本资源。
若中途失败，已创建目录、部分文件、原 IO 账和首错保留；本请求不覆写、不自动重试。失败后需要单独后继，不能把现存部分资源当正常首次成功。
原 Rust 程序、Cargo.lock、默认 features、Owner、两个 Cargo 命令与后续 40 项命令块逐字保持。旧成功 6 项不会替代当前 6 项。

## 5. 失败谱系与范围

worker_inputs 新增 v8 失败消费，固定原 H、RESULT、OUTPUT_MANIFEST，完整读取原 11 输出并核 SHA；首末两次相同。
该消费要求 v8 实际 6/40、compile incomplete、其余 not_run，及 return101 的非零原命令回执。它明确保留 v8 失败，不提升薄 caller 的父资格。
只读当前过程观察新增精确 v8 unit 与 v8 root，仍记录未知 cwd / 非原子抽样；不以 H 结束推断全机无 writer，不提权、不 kill 未绑定 PID。
计量新增保留 v8 根，十根全部计入原 20 GiB aggregate。canonical v6 活动生成域与新 v9 输出仍共同受 12 GiB 限额。
v8 末次完整实际 aggregate 为 14,521,320,311 B，active 为 7,113,074,541 B。新资源仅加 60,117 B；这些是保留历史观测，不保证下一次编译必在上限内完成。
工时仍 work 1680 s、shared profile+compile 1500 s、final 1760 s、H 1800 s；4 GiB / CPU 200。原 8 GiB read、200,000 read calls、1 GiB Python write、8 MiB metadata、256 output files / 1 GiB output 保持。
资源正常直接 IO 为 selection 769 B、doc 输入 60,117 B、doc 回读及收尾各 60,117 B；新增 checkout payload 写入 60,117 B。外层 source 首末、bootstrap、完整树收尾读另按原 reader 计入；失败实际返回也不免计。
61 个 runtime payload 加 freeze 共 62 件；bootstrap 加原 Owner 后 63 reads，仍低于原 64 次 / 4 MiB 帽。最终 freeze/map 会绑定精确总 bytes。
此包没有真实模型、物理 MAC、decoder completion 或完整 policy law 的新增结论；v9 实际结果保持未运行。
