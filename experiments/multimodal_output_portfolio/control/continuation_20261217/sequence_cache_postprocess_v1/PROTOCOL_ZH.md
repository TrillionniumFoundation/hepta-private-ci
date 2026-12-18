# 固定缓存源的独立 fix→fmt 继续门（候选，尚未执行）

## 1. 依据及完成范围

原 run 50373299389 / job 155405562985 / attempt 1 以实际相同源码完成 236/236 个 JUnit 用例。
七个必需用例均为唯一叶名、无 failure/error/skipped；原 test 命令退出 0，测试前后 34 份固定源均未改变。
随后原 just fix 在 600.097060918808 秒超时，终态退出 143、进程组消失；just fmt 从未启动，原总 gate=false。
该事实来自完整 1,461,857 字节 ZIP（Git d7d50b22862c1a7133bc57312a271ab1072082e1）及其原始日志，不能改写成旧工程门成功。
原接收 DELIVERY 为 205980e889e482142b2d667042526e2ee215a1ef；旧 run 不取消、不重发、不覆盖。

本候选只完成新一次真实 `just fix -p codex-hepta-infer-core -p codex-hepta-infer-worker-host`，随后 `just fmt --base c3955df63675bcfdb759974d914d585e21980731`。
不会构建并运行 codex CLI，不调用 just test/nextest 测试，不把历史测试改称本次测试。
仓库真实 justfile 的 fix recipe 是 `cargo clippy --fix --tests --allow-dirty {args}`；其编译检查仍实际发生并计入本次成本。
两项命令必须真实退出 0 才可能通过此后处理门；timeout、异常、越界变更均失败并保留原件。

## 2. 独立身份与前提

产品 source 固定 f6c34307bdd884b577783bac6e5617779eaaaae9，tree d0f02b1772c101b8aea870df5e1fe3b1b362dfce。
BASE 固定 c3955df63675bcfdb759974d914d585e21980731；实际祖先距离仍须等于 5。
34 项源针共 778,174 字节，与旧 V3 RUN 的完整 tuple 列表逐项相同，六个 Rust 变更路径不扩大。
原真实 workspace/Cargo.lock、.cargo、codex-rs、docs、scripts 和根 AGENTS/justfile 保留；docs/modules/MODULES.json 单独固定。
这包括旧 CLI 相关源码身份，但本候选没有 CLI 构建/运行阶段。
工程 checkout 固定新 push event SHA，产品 checkout 固定上述 source；二者必须不同。
只允许该研究分支的新 push 且 GITHUB_RUN_ATTEMPT=1，旧 attempt 原件始终独立。
新 workflow 路径和新 RUN 路径仅由 ROOT 最终审查后一次发布触发，当前未启动。

四份原件在本新工程目录 prior/ 中复用完全相同 Git blob：原 receipt、原 JUnit、原 workflow_context、原 RUN。
总计 196,922 字节；每份完整 bytes/SHA256/Git SHA-1 同时固定，准入时复制至新 artifact 的 prior/ 目录。
helper 验原 run/event/source/tree/base、原 34 实际源身份、test 命令退出/组清理、三阶段未变快照、236 个无失败用例和七叶唯一性。
它也显式核旧 fix 超时、旧 fmt 未启动及旧 gate=false；不隐藏失败。
这些原件的正常平台来源以 ROOT 已收取/发布的原件为前提，哈希本身不替代平台签名。
新工程树还须真实包含全部四个原件、helper、workflow、RUN 的固定 blob。
尚未发生的新 artifact 或新命令结果不会写入候选配置。

## 3. 明确的新有限资源合同

GitHub job 45 分钟，Python gate step 36 分钟；这是独立的新后处理预算。
helper 的绝对命令准入窗口 2,040 秒；just fix 上限 1,800 秒，just fmt 上限 120 秒，短命令上限 30 秒。
每个命令实际 timeout 是对应上限与剩余绝对窗口减 5 秒的较小值，不因开始较晚重新获得完整窗口。
末尾另有最多 90 秒的命令快照窗口；每个进程组清理仍为 2 秒。
2,040/90 是命令等待与收件窗口，不能表述成所有 Python 读写和最终 JSON 出版均受该内部 hard wall。
36 分钟 step 与 45 分钟 job 是外层实际终止边界；硬取消可能使最终 receipt/artifact 不完整，这一风险原样保留。
原 CLI 冷构建 1,203.0998902320862 秒、随后测试 922.1446831226349 秒，以及 Clippy 至少 600 秒未完成，是增设本次 1,800 秒独立 fix 上限的实测依据。
这不预言 Clippy 在 1,800 秒内一定完成，也不改变旧 600 秒失败事实。
单 Cargo build job、原线程环境、独立 Cargo home/target、短且私有的 create-only /tmp/ht-* 继续保留。
只观察初始至少 8 GiB 空闲盘，不把该值称为预留或峰值。
保留 self/reaped-child CPU 与 Linux RSS 原始统计，RSS 值不相加；无 aggregate CPU、物理内存或 cgroup 上限主张。
工具与 action 固定为旧 V3 原针：Python 3.12.16、Rust 1.96.0、just 1.51.0、nextest 0.9.143。
nextest 仅正常版本检查；新阶段不执行测试，原 nextest retry 策略不参与新的测试结果。

## 4. 真实变更、失败与收件

每个子命令独立进程组；正常结束也核组已消失，异常依原 TERM/KILL 顺序清理；组清理未知即拒绝任何后续命令。
原 stdout/stderr 直接落文件，完整流式 SHA/Git 和命令 argv/实际 returncode/elapsed/timeout 全保留。
before_fix、after_fix、after_fmt、final 保存固定源的原始/实际后像、完整二进制 patch、NUL status、所有变动路径。
只允许固定六个 Rust 路径发生变更；任何 untracked、其他 path 或 DENY_ALL/grants_any/cfg 行变化均使门失败。
该文字保护只是有限边界检查，不是对任意 Clippy 修改的行为等价证明。
fix 普通非零仍可在组清理及六源范围检查通过后执行 fmt 并留全部结果，但最终 gate 仍 false。
fix timeout/异常直接进入最终收件；不谎称 after_fix 或 fmt 已完成。
保留旧原 JUnit 于 prior/junit.xml；不会生成或伪造新 JUnit。
完整 artifact 包含源码/各阶段/原日志/四份历史原件/新回执及每文件 hash 清单；排除 Cargo/target 工作缓存。
外层 workflow steps/context/setup 原件另行保留，上传固定 action 且 overwrite=false。

## 5. 真实测试边界与后续决策

`prior_tests_verified=true` 仅说明固定旧字节的原 236 项结果通过本门身份检查。
`tests_executed_this_gate=false`、`cli_build_executed_this_gate=false`、`postprocessed_content_tested=false` 始终保留。
`gate_passed` 只表示历史证据准入和本次限定 fix/fmt 流程完成，不是新后像通过测试或真实科学目标成立。
所有非空 patch 均交 ROOT 逐行审核；未审核不自动应用。
若只有排版，仍明确原测试对应原字节、新后像未经新测试；不得将静态等价意见写成执行结果。
若有可能改变语义的 Clippy 修改，必须先独立审查，并在 ROOT 认可的另一个新 source 身份下安排必要完整受影响测试；本门不得事后再刷测试冒充原 source 结果。
未通过、被外层取消、部分日志、未完成最终快照，都按真实状态保留，不删除旧失败、不修改源针放行。
本稿及源码仅静态准备，未执行候选/AST/编译/格式化/测试/H，production_authority=false，scientific_trial=false。
