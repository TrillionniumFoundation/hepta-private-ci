# 原增量 Z 回归坐标桥：固定 whole NDU 工程门

状态：仅静态准备。没有候选 AST/import、编译、测试、Clippy、fmt、H、进程或 ref 操作。
ROOT 全文审阅后选择一个新的正常 push 事件；现有 645 gate 与所有旧成功/失败原件不变。

## 1. 固定来源与实际差分

source=428e2a64f20735bbf05ddaa560ee40251677462e，tree=03dcc28c9ed65df522990ad613663e0672bbdc25。
base=7ff9f589df37f749516012f453e64ed727470555，为实际第一父提交；正常 compare 为 ahead 1、12 个路径，其中恰两项 Rust。
两 Rust 为 coefficient_profile.rs 与 coefficient_profile_tests.rs；其余十项是审阅/合同原件。
生产 bridge 仅要求已解回归的 Z 使用 OriginalIncrement，独立 WhitenedIncrement 的通用 converter 不变。
+94/−3 产品修复已有独立 peer ac726e1b6996aee1c50d4954b981f66fbfc11ed7；新两叶尚未执行。
本工程准备不修改该产品修复，也不授予新 producer、模型、发布、效果或训练权限。

复用原 NDU-only helper e75848173a82f1e192028e927f0c948e00ac5d1c 与 workflow fe6b89843da5accab201db73a9360adbb91c31d9。
只改固定身份、独立工程路径、两个允许后处理路径、四项必要叶及对应范围文字；16 个辅助函数原字不变。
原 e758 框架已有实际 153 项 NDU 成功记录；此历史数字既不预测当前总数，也不覆盖新源。
新工程事件 SHA 必须从实际 engineering checkout 读取，不能填成 source；attempt 仍严格为 1。

## 2. 完整源码与原 workspace

70 个唯一 source pins 共 1,049,348 B，全部在固定 428e 正常 Git 逐件完整取回、核 bytes/SHA256/Git。
包括完整 54 个 NDU src 文件、三个相关 crate Cargo，以及原根/工作区/工具输入。
相对旧70针，67项原字不变；两项 Z 修复及已应用的 evaluator_tests 实际 fmt 后像更新。
evaluator_tests 当前 a01f8dda01ff5e7992a666065dc37aa3851f9ca9 只是固定输入，不进入本轮 fix/fmt 允许集合。
原 .cargo、codex-rs、docs、scripts、Cargo.lock 和 workspace 全保；不造精简替代 workspace。
正常 tree 显示 NDU/src/bin 无新增 AGENTS；根 AGENTS faa57cc0 与既有已读原件相同。
54 源全字传输及符号检索不等于 54 文件逐行语义审计；编译仍按完整固定 Git 源树。
对这 54 源检索 Command/std::process/assert_cmd/cargo_bin/CARGO_BIN_EXE/include 字样只见四个 process::id。
实际 NDU 正常依赖为 hepta-contracts/hepta-types；三个 Cargo 与本次两源没有本 crate 业务 codex CLI 预构建依据。
因此不引入 CLI 构建。若实际发现未预见依赖，只保留失败，不静默加命令或 retry。

## 3. 原命令与验收

1. just test --locked -p codex-hepta-ndu
2. test 成功且 source/pins 不变后，just fix -p codex-hepta-ndu
3. 保留 fix 原 RC 与差分后，just fmt --base 7ff9f589df37f749516012f453e64ed727470555

whole crate 不加 fixture 过滤。原 justfile、run-nextest.py、local profile、失败收集和自动 retry 均不改。
原两项 required 逐字保留：
- evaluator::tests::invalid_scalarization_is_rejected_for_every_frontier_shape
- owner::tests::owner_rejects_invalid_scalarization_before_opening_projection_store
只追加：
- coefficient_profile::tests::solved_regression_projects_original_coordinates_for_increment_and_rate_profiles
- coefficient_profile::tests::solved_regression_rejects_whitened_profile_without_disabling_whitened_conversion

四叶各须在完整原 JUnit 唯一匹配且非 error/failure/skipped；test 原命令也必须 exit0。
当前完整 testcase 总数为未知，编译发现及实际 JUnit 才是依据，不把文本定义数当运行数。
JUnit 固定原路径 source/codex-rs/target/nextest/local/junit.xml；测试前存在则拒绝，原件一次完整复制。
nextest 另报的 skip 与 XML skip 分开接收，不把未进入 XML 的跳过说成执行成功。

## 4. 原预算和生命周期不增

| 层次 | 固定上限 |
| --- | ---: |
| job / gate step | 45 / 36 分钟 |
| 共享 command 窗口 | 2040 秒 |
| test / fix / fmt | 1200 / 600 / 120 秒 |
| short / owned-group cleanup / final capture | 30 / 2 / 90 秒 |
| snapshot names / 单件 / 完整快照 | 160 / 8 MiB / 64 MiB |

每条命令受共享剩余减5秒门；final capture 单独最多90秒准入窗口，包含在外层36分钟gate内。
哈希、快照和最终发布并非全部受2040秒硬控制；setup/upload占45分钟job。
平台取消、磁盘故障或清理不明可能令最终原件不完整；always upload 不保证完整 receipt。
TERM/KILL 仅清本轮独占进程组，2秒后未确认消失即不再执行后续命令。
build/test线程数均1；不是物理CPU quota或RSS上限。8GiB free disk是即时观察，不是预留。
self/reaped-child CPU与各自RSS分别保留，不相加RSS，也不冒称包含外层setup或未回收后代。
正常短 /tmp/ht-* 仍由 mkdtemp create-only，核UID/私有权限/非symlink/长度，真实路径进receipt。
未用的 work/tmp、target/cargo cache与短tmp内容不归档；不删除其它任务目录。

## 5. 后处理、原件与单次发布

完整 NUL base diff 必须恰含两 Rust；非 Rust 十文档均不是 formatter owner。
实际 format.py 的 changed_paths/scoped_formatter_groups 只选择存在且受对应语言工具管理的文件。
本次两个 Rust 都实际物化，base=7ff 不会吸入更早 Cell/Agentd 或其它归档 Rust。
snapshot 使用 70 pins 与实际 dirty/untracked 并集，保新建/删除的真实路径；超160即拒绝，不静默裁剪。
test 后必须全工作区干净且 pins 不变；fix/fmt 仅允许两项 Z Rust，DENY_ALL/grants_any/cfg 原行必须保持。
越界变化保原 patch 并失败；Clippy 修改不预先宣称仅格式或语义相同。
postprocessed_content_tested 固定 false；后像需 ROOT 原字/diff 审，不外推 test 前成功覆盖后像。
保存 setup/三命令全部日志与RC、源前后快照、完整JUnit、receipt、manifest及外层workflow原件。
ZIP实际成员数/解压总量未知；后续接收器按真实中央目录独立核预算，不自动套用旧16MiB展开上限。
新 workflow 仅监听本目录 RUN，独立 concurrency、cancel-in-progress=false；任何既有事件不修改、不重跑。
