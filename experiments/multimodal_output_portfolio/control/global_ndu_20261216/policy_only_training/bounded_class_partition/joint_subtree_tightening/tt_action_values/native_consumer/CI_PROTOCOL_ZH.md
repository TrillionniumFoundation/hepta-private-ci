# 原 TT 动作值的唯一 Actions native 消费入口

本文是首次接入合同。当前仅写入候选源码和静态字节证据，未触发 Actions、未 AST/import、未编译 HIA，也未执行 native、VM、Q、LP、CDF、actor 或训练。

## 1. 固定对象与唯一调用

监督器固定为 `bf0d3e65af6165bbc601f2949866a02073b76517`，source closure 固定为 `8c8304c3ce6f4d0ed8079dd8cd3fae929288ac6e`。其中 34 个源和实际数据文件合计 1,786,337 B，监督器 25,367 B，原内层 source snapshot 合计 1,811,704 B，小于 2 MiB。20 份真实 TT 原件来自已发布 `60203a185844d76a0b9f99ce1b9e0b37145f3a0d`，合计 785,629 B；每字节、逻辑文件名和 SOURCE_CLOSURE 的仓库路径映射均保持。

本次只把原 16×9×8 状态对应的 2,304 个固定请求送入既有两个 rational selector。先 Rhi=20086/1000 lower，再 Rlo=20085/1000 upper，各 1,152 次 native 和 1,152 次 VM，总计 2,304 native + 2,304 VM。参数、返回、N/D/mask 和完整 packed u64 均按十进制字符串归档；不经过浮点数或 JavaScript Number。原 173-op/175-tick/22-17-5 布局及所有 host/source/ABI 拒绝条件保持。

旧 830 请求、旧 R20/R21 gate、角点 oracle 和 Q producer 都不会执行。父监督器核对原件及返回记录，不重新求 Q 或 LP。成功只是同数据 native/VM 消费相合，accepted、policy update、SafeCore proof、全局 NDU 最优和共享85类可实现性仍为 false。

## 2. 触发、源和格式入口

新 workflow 为 `.github/workflows/ndu-tt-actual-q-native.yml`，仅研究分支的新 `RUN_TT_ACTUAL_NATIVE_20261217.json` 路径 push 触发；无 schedule、workflow_dispatch 或自动重试。`GITHUB_RUN_ATTEMPT` 必须为 1。先发布全部 source/review/workflow，最后独立发布一次 RUN；结果提交不得修改触发文件。

checkout 固定 `${{ github.sha }}`，使用原官方 action commit pins、fetch-depth 128、无 credentials 持久化。发布前由 root 确认 format base 是可达祖先并在 fetch-depth 内。只读 contents 权限，不把修改既有 required gate 作为本次工作。

RUN 的 43 个仓库文件 pins 包含：34 个原输入、原监督器、SOURCE_CLOSURE、新 helper/workflow/本合同、两份独审、原 CPU 风险评估和机械 formatter bundle。bundle 原样保存已冻结的 AGENTS、justfile、format.py、just-shell.py 和 rust-toolchain.toml 共 5 件、50,582 B；每阶段核对当前 checkout 原文件与 bundle 的 bytes/SHA256/Git-blob，不能只信 bundle 自述。

上游 Hepta bundle 仍为原 56 件、736,960 B。预检只做所有声明源码的字节绑定与 Python compile，不 import 上游或执行其中测试。formatter bundle 中 Python 也仅 compile。workflow sparse paths 覆盖每个真正依赖和当前 TT 实际数据目录。

环境固定 Ubuntu 24.04、Python 3.12.16、`-I -B`、optimization 0；native 段显式令 `LD_LIBRARY_PATH` 与 `LD_PRELOAD` 为空，原内层 guard 不放松。Linux x86-64、LP64、小端、实际 GNU ld 与所有真实 backend 检查继续由冻结 host 执行。

`just@1.51.0` 通过已冻结 taiki action 安装。格式阶段在 `codex-rs` 工作目录依次运行 `just --version`、`just fmt --base c48dc9df0021443679094df8d0fbedfa1fdf134e`、`git diff --exit-code --`，保留各命令 stdout/stderr/exit。实际版本须为 `just 1.51.0`。本目录 experiments Python 没有 formatter owner；调用真实入口不等于声称 Ruff 格式化了这些文件。

## 3. 单次源快照与字节所有权

为了不额外保留一整套 1,786,337 B 的重复 plain-copy，43 件 preflight 源每件只写一次：34 件已有 flat 输入直接存 `inputs/<logical-name>`，其余存 `source/<repository-path>`；RUN 存在 `source/<RUN-path>`。完整仓库路径与平面名的双向映射保存在 RUN 和原 SOURCE_CLOSURE，且要求二者完全相等并有 34 个不同目标。父原监督器继续创建其独立、单链接的 source_snapshot。

此调整只改变新外层证据存放位置。没有 hardlink、symlink、JSON 重写或修改冻结 runner 的 ownership。每次采用同批已核 raw bytes 普通新文件写入；命令前后对 checkout、这份唯一 CI 快照、原 runner 自身快照和实际数据各自执行已声明的完整性核验。

## 4. 原资源门与真实超限风险

原内层 60 s whole wall、共享 2 s cleanup、1 CPU/nice15、AS 256 MiB、CPU soft/hard 20/21 s、CORE 0、FSIZE 8 MiB 完全不变。成功还要求原 parent + 已回收 descendant CPU 的实际合计不超过 20 s。parent 原生最后出版/stdout 后的超时/CPU 拒绝仍生效。新外层 native 启动监督 90 s，只负责启动、收尾与原件保存，不扩充内层成功时间或 CPU。

preflight 与 always-inventory 各 60 s，format 90 s；job 最多 8 分钟。第三方 checkout/setup/just 安装与外层身份/归档工作，不冒称包含在原 native 内层 20 s CPU 观察中。没有新模型依赖或 pip 安装。

原性能评估 `397d9900a24492699bb6651c78a7691eebd415ec` 完整保留。它记录旧 rational 830+830 gate 实际合计 CPU 8.477052 s，但没有按编译、反复 verify_program、VM、oracle、序列化等分解计时。按请求数线性外推为 23.531479… s，仅是场景估算，既不是预测也不是下/上界。因而本次有实质 CPU 超限风险，不能用旧成功为新工作量背书。

唯一首次执行属于固定预算下的资源准入。若耗尽 CPU、wall、内存、来源或其他限额，应保留实际失败、已完成前缀、真实退出和可取得的 cleanup 状态，不提高预算、不减少请求、不自动重跑，也不把 partial 当通过。

## 5. 完整归档和实际下载核验

原内层制品限额 8 MiB、case JSONL 2 MiB 不变。新 CI 目录也以 8 MiB 总逻辑 payload 加最终 inventory 为成功验收包络，包含 source/inputs、RUN、formatter bundle、原件、源码与 ELF、日志、内外 receipts。它是检查后的逻辑字节限制，不是已预约的文件系统 quota；若失败已写原件超限，不删除证据以伪造合规成功。固定 512 KiB 留给最终外层 manifest；内层原有两份 256 KiB final metadata 预留不改。

always-inventory 记录所有实际存在的普通文件及 bytes/SHA256/Git-blob；always-upload 保留完整目录、隐藏 workflow 和 source snapshot。无论 native 成败，完整源、原20份数据、成功前缀和失败信息都按实际存在状态归档。缺失 inner receipt 时，外层进程组收尾不能替代所有内层 descendants 的证据，`inner_resource_cleanup_verified` 保持 unknown。

复用原有最多 2 MiB raw、24 KiB raw 分块的 BEGIN/CHUNK/END 日志运输，固定五件为 format receipt、inner runner receipt、verification、child stderr 和 `actual_request_results.jsonl`。缺失、超限或读取错误显式记录，不截断原文件冒充完整；完整 ZIP 始终是主要原件。每次 stdout 前后和最终 manifest 写后都检查该 60 s 归档期限。

生产方 `downloaded_zip_independently_verified` 始终为 false。root 后续须另行取回当前 run/head 对应 ZIP，核外部 size/SHA、成员/CRC、完整 inventory、RUN43pins、机械 bundle 原件和 flat source 映射；或对日志 BEGIN/CHUNK/END 每件重建后核实际身份。未取回的文件保持未观察，日志摘要不替代完整原件。

## 6. 静态范围与执行边界

当前交付允许只读 Node 文本/JSON/字节检查、构造 unreferenced blobs 和本地候选文件；没有 AST/YAML 解析、Python import、HIA 编译、ctypes/VM、H/SSH 或 refs。workflow/helper 的静态审查与原核心两独审分别保留范围。唯一 RUN 由 root 在全部发布和独审后触发，后续只读取同一原运行，不重发。
