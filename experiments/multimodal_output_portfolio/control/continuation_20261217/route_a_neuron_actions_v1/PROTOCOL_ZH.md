# Route A：固定实际提交的 whole Neuron 工程门

状态：静态交付，未 AST、import、编译、测试、fix、fmt 或触发。仅 ROOT 决定新 push；旧门不变。

## 1. 产品源与真实差分

唯一 source=fb486b6ae05b0fca18f63914ab0960d9a5977bbf，tree=38f952f06ba1013f982650f7ca23da8ef94f9914。
format base=d583413ebc4cbffbf8154f9388ebc2dd7ac7eb0a，是该 source 的实际直接父提交；正常 compare 为 ahead1/behind0。
独立完整不同子树遍历与 compare 的十路径精确相同：五份 Neuron Rust，另五份合同/差分/身份/ROOT 审阅记录。
五 Rust 是 route_a_cell.rs、route_a_cell_tests.rs、sparse.rs、cell_head.rs、lib.rs；三旧前像与两新增路径均与已审包一致。
本门按 ROOT 明确选择只格式化本次五 Rust 增量，不能把它说成补做所有更早未格式化源码。whole Neuron 测试仍覆盖当前该 crate 的全部测试目标。
不存在本次 base 差分中的归档 Rust；RUN 的 archived 列表为空，helper 不对空表发无界 ls-tree 查询。
根 AGENTS.md=faa57cc0db48123e1011f1eb47692cd3bbbcfc3a；固定实际树中 codex-rs、hepta-neuron、src 的三个嵌套 AGENTS 均无条目。
新工程目录和 workflow 在固定 source 中不存在；工程 event 与产品 source 分离。

## 2. 既有门与输入闭包

模板来自已审 645 门：helper64f3e60f632b96de08e1cf550668c253234ada25、workflow7b004811015e30c88765152ac2ea18c3d3504268、RUN44573ad0c27da35df74e937e0e7ef1bb15a946f3。
保留原完整 .cargo、codex-rs、docs、scripts 检出以及根文件；不裁剪 workspace、不修改 Cargo.lock、feature、cfg、nextest profile 或产品源码。
原280重点路径全部保留；275完整 tuple 不变，更新三份 Neuron 前像与当前两份 Z 坐标桥身份，再加 Route A 两新模块：合282针、6,187,333 B。
更新 Z 身份只是固定实际树，不表示本门执行 NDU unit suite。645/5fb 三 crate 门和已完成 Z155 的原 source/结果保持独立。
Neuron 子树实际134文件；其中105 Rust 全针，另26 fixtures/build 等文件全针。EXECUTION.md、JOURNAL.md、RECOVERY_ANCHOR.md 三未变化文档仅保真实 tree 身份，不伪称另有 SHA256 pin。
全部282针路径经固定 tree 逐层核对，57个所用目录对象规范 SHA 重建同；完整 Neuron recursive tree 未截断。
运行时仍保存真实 source 的完整 ls-tree；重点 pins 不是全编译依赖语义审计。原普通 Cargo 解析锁定依赖。
Fleet module_catalog.rs 与 docs/modules/MODULES.json 两编译输入针及完整 docs 检出保留，不重现曾发生的 include_str 缺输入。
源码 checkout depth128、engineering depth64保持模板值；实际直接父距离1不要求扩大深度。

## 3. 本 crate 的真实进程依赖

本轮完整取回105份 Neuron Rust 共1,191,724 B，做明确字面检索；这不是105份新的全文语义审阅。
唯一 Command 调用在 journal_tests.rs，使用 current_exe 运行真实子测试；父测试随后重开文件核已提交 frame。它不启动 codex CLI。
另有 process::id、example 自身 executable 读与可选 HCSN 输出文件写；均没有找到 CARGO_BIN_EXE/cargo_bin/外部 codex 启动。
实际 Neuron Cargo 只接 infer-core/types/serde/serde_json，两个本地依赖 Cargo 也无 CLI 依赖。
因此本门按 ROOT 指定直接 just test→fix→fmt，移除旧 Agentd 必需的 codex 预构建/版本/产物哈希阶段；其1800秒单项配额不挪给任何其它阶段。
仍拒绝继承 CARGO_BIN_EXE、release/runfiles 等执行覆盖，保原短私有 TMPDIR 和原普通源码编译链。

## 4. 完整测试与必要叶

一次 just test --locked -p codex-hepta-neuron --success-output immediate，全部该 crate unit/integration 等正常目标；没有必要叶过滤参数。
原645门16个 Neuron required 名称逐字保留：F32 stem7、F32 Cell5、post-control双错误2、lost-ACK2。
新增 Route A 两叶：route_a_head_consumes_owned_state_and_replays_without_redispatch；route_a_retains_head_work_and_native_errors_without_redispatch_or_cost_zero。
另把实际已有 CellHead 三叶与 Sparse 五叶作为显式回归门，共26；RUN 逐条保真实路径/blob和完整名称，均实际原文唯一声明。
Head 三叶核真实旧算术/输出、定义 digest/shape、generation/cell/width fences。
Sparse 五叶核确定重放与输入不变、饱和/eligibility projection计数、时钟回退、损坏 checkpoint、实际数值而非仅 caller digest。
whole case count 保持 null；不借旧 NDU155、Agentd391或三crate814充当本门总数。
原 JUnit 必须在启动前不存在，完整保存 source/codex-rs/target/nextest/local/junit.xml；全部 XML case 无failure/error/skipped，26 required按binary+唯一leaf核对。
保存全部其它测试binary及nextest原stdout/stderr；XML没有列出的ignored/skip和自动retry要另报，不能由“全部XML成功”推出全scope零跳过或每次attempt都成功。
原nextest profile/retries不变，journal父/子测试也不改为跳过。依赖编译不是其它crate unit测试已运行。

## 5. 后处理与未测试后像

测试后检查原 pinned bytes及完整工作区clean；随后 just fix -p codex-hepta-neuron，再 just fmt --base d583413ebc4cbffbf8154f9388ebc2dd7ac7eb0a。
原fix实际是 cargo clippy --fix --tests --allow-dirty；编译测试不等于再次运行测试。
只允许 codex-rs/hepta-neuron/src/*.rs 后处理变化，禁止untracked及其它crate/配置/依赖/工程源改动。
普通非零 fix 仍保原差分并允许fmt，最后gate失败；timeout或owned group清理不确定时停止后续命令。
全 tracked dirty/untracked 与原 pins 合并快照，删除保 before/null after，实际新增tracked路径取HEAD原件；不是只看初始282名单。
postprocessed_content_tested保持false，完整真实patch交ROOT另审；不自动应用后像。若有行为变化，后续测试策略须按真实差分决定。

## 6. 原预算、生命周期与完整收件

保原 job90分钟、gate step79分钟、共同绝对command window4500秒；test1800、fix600、fmt120、短命令30秒。
三主命令名义上限合2520秒，但每条只获自身上限与共同剩余窗口的较小者，并留5秒，不能重新开始总窗。
TERM/KILL属主进程组清理最多2秒，任何不确定阻断下一命令。finally另有90秒捕获窗口，4500+90=4590小于step4740。
剩余150秒不是Python/hash/fsync/出版费用的数学上界；外层79/90分钟是真正总门，硬取消可能仅保前缀且无完整receipt。
CARGO_BUILD_JOBS、NEXTEST_TEST_THREADS、RUST_TEST_THREADS均1；CPython3.12.16、Rust1.96.0、just1.51.0、nextest0.9.143与actions SHA不变。
短TMPDIR仍正常mkdtemp(/tmp,ht-)、长度≤24、属主/mode核验；没有全局共享固定目录，也不归档测试临时内容。
保320快照路径、单文件8MiB、每快照源码64MiB、JUnit验收8MiB；没有新增物理RSS或aggregateCPU限制声明。
最初282原件加before_test/after_test/after_fix/after_fmt/final五份不变快照已有37,123,998 B，尚不含日志/RUN/XML/patch。
helper没有aggregate artifact硬上限；JUnit验收8MiB不代表失败原件保留硬上限。实际ZIP大小、成员数、展开量必须另冻结接收预算，旧16MiB reader不可静默复用。
所有命令原argv/cwd/stdout/stderr、退出/timeout/pgid/group清理，以及五快照、完整patch/status、receipt/manifest与外层workflow原件均保留。

## 7. 新事件与产品边界

新独立workflow/GATE/RUN，只允许正常研究分支push attempt1，cancel-in-progress=false；ROOT唯一发布/触发。
既有645、5fb、Z和三crate失败门不重跑、不取消、不改scope。源固定fb486，不随后续审计提交漂移。
成功只证明该固定源码whole Neuron测试和本次scoped后处理的实际结果，不证明canonical Agentd已切换Route A或Group真实candidate评分已接线。
Route A是实际可调用同请求数值路径；原生产授权、scalar观察非durable、缺失成本unknown、排队后的native deadline义务与只读恢复边界保持原合同。
没有新增模型/科学执行、producer认证、训练权重、完整费用统计或全局NDU最优性声明。
