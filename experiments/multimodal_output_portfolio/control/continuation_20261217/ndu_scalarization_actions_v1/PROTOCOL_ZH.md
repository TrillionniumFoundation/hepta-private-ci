# Scalarization 配置准入：固定 NDU crate 工程门

状态：未执行候选。只完成源阅读、原字身份与文本差分；没有 AST/import、Rust 编译、测试、Clippy、fmt、H 或 ref 操作。
ROOT 全文审查后，以一个新的正常 push 触发本门；旧缓存、Bellman、Agentd 的结果不覆盖本源码。

## 1. 源码与修复范围

固定 source=f3b3d4af1a654c05d3f1f90d94bd9f602e016aed，tree=930924be291180f99b3cc2df3ae3ad77affcb952。
base=497f712bc1a73819bac4778a173991b1163459ce，是实际 Git 父提交，距离1；工程 event SHA 必须另从真实 checkout 取得。
五项 Rust 修改为 scoring/evaluator/owner/evaluator_tests/owner_tests。它们仅修正 Some(scalarization) 的完整配置校验时点和必要测试。
有效输入的运算、摘要及权限不变；无效输入更早拒绝，错误优先级可以改变。未授予新的生产授权。

70项原件共1,045,617 B：全部54个 NDU src 文件、3份相关 crate Cargo、root AGENTS 与12项工程输入。
54文件的完整传输与SHA不是54文件逐行语义审计；本门按固定 Git tree 编译完整源码，保存全部70针原字和阶段身份。
研究 lib.rs 是 d92e9dceb3aa0d92880aedec4530bdbd8f6a0009，不能拿 main 的另一 lib 或测试集代替。
modality-portfolio bin 通过两个 #[path] 声明接原模块；不把未在 lib.rs 导出的模块误判为该 bin 不会编译。
实际 Cargo 的正常依赖为 hepta-contracts/hepta-types；本包 source 文本核对未发现 Command/cargo-bin 调用。
没有为本门引入另一 codex CLI 构建；若实际构建或测试揭示新依赖，只保留真实失败，禁止静默增加命令重试。
保持完整 .cargo、codex-rs、docs、scripts、Cargo.lock 和原 workspace；不建立替代精简 workspace。

## 2. 必须执行的原命令

1. just test --locked -p codex-hepta-ndu
2. 上述成功且原 source/pins 未变后，just fix -p codex-hepta-ndu
3. 保留 fix 原返回码与变更后，just fmt --base 497f712bc1a73819bac4778a173991b1163459ce

实际 justfile 的 test/fix *args 支持该包范围；test 调仓库原 run-nextest.py/local profile，未加入过滤或改自动 retry。
完整 just test 必须 exit0。两项新增测试须各在原 JUnit 中唯一、非 skipped/error/failure：
- evaluator::tests::invalid_scalarization_is_rejected_for_every_frontier_shape
- owner::tests::owner_rejects_invalid_scalarization_before_opening_projection_store

第一项含八类无效配置乘三种 frontier 共24次调用；这是源码中的用例结构，不是24个独立JUnit case或已执行结果。
整个包的实际 case 数只从运行原件获取，不把文本 #[test] 计数当编译发现结果。
JUnit 原路径固定 source/codex-rs/target/nextest/local/junit.xml，不随独立 CARGO_TARGET_DIR 移动；测试前已有 XML 则拒绝。
原 XML 一次完整复制，保所有 attributes、重试信息和失败/部分结果；两必要项按唯一 leaf 匹配，同时保真实 name/classname。

## 3. 资源和生命周期

| 层次 | 固定上限 |
|---|---:|
| GitHub job / gate step | 45 / 36分钟 |
| 共享 command 准入与等待窗口 | 2040秒 |
| test / fix / fmt 单命令 | 1200 / 600 / 120秒 |
| short / cleanup / final capture | 30 / 2 / 90秒 |

本包沿已审正常三阶段有限预算；不因别的重型 package 曾冷编译超时而预先扩大。
每条命令另受共享剩余减5秒限制；Python 哈希、快照及发布并不全部受同一2040秒硬时限。
外层36/45分钟为实际平台边界；setup/upload也占job，强取消或磁盘失败可能缺最终receipt，always上传不保证必有完整原件。
原 TERM/KILL 仅针对本轮独占进程组，2秒后观察是否消失；清理未确认则禁止下一命令。
CARGO_BUILD_JOBS、NEXTEST_TEST_THREADS、RUST_TEST_THREADS 均为1；不把线程数称为物理CPU quota或RSS上限。
self/reaped-child CPU和各自maxrss分别保存，峰值不相加，也不覆盖未回收后代或外层setup的完整成本。
保8GiB磁盘准入观察，不能把该瞬时值当预留或构建峰值保证。

## 4. 环境、变更和收件

固定 ubuntu-24.04、CPython3.12.16、Rust1.96.0、just1.51.0、nextest0.9.143及原pinned actions；正常工具安装保原日志。
拒绝继承执行覆盖项，显式绑定已观测 rustc；独立 Cargo home/target，不修改原 workspace 或全局工具环境。
新 /tmp/ht-* 由 mkdtemp 生成，核本UID、非symlink、私有权限和长度≤24B；TMPDIR/TMP/TEMP 同指，实际路径进回执。
短tmp内容不归档，也不删除未知目录；该环境改动不构成额外测试删减或产品源码变更。
完整NUL tree/base diff核五Rust及formatter owner；根AGENTS原字同既有全文，codex-rs/crate/src/bin父路径均实际404无嵌套AGENTS。
测试后source及全部pin必须不变；fix/fmt仅准修改五指定Rust，DENY_ALL/grants_any/cfg原行须保留，其余变化失败并保全真实patch。
postprocessed_content_tested恒false；禁止将后处理内容说成已测，禁止为此重测再归入原source。
三阶段每个原RC/stdout/stderr、完整JUnit、工程event/source分离身份、before/after/final原字、binary patch及平台metadata均收件。
Cargo缓存、target、临时内容排除；源档案和阶段原件不能冒领全部依赖外部下载内容。
新workflow只监听本目录RUN_ACTIONS.json，独立concurrency且cancel-in-progress=false；不取消或重发任何旧门。
