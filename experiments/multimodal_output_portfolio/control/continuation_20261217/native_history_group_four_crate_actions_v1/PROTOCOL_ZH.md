# 原生历史恢复与 Route A→Group：独立四 crate 工程门
状态：源码/请求准备；未运行、编译、AST/import、H 或 ref。旧queued/成功/失败事件不作为本source通过。
## 1. 实际source与范围
source=e096905059ce961ff6c96b56d84f7b17aefd5a56，tree=cb899b00fa2cd0150ac91fb9597b598b93a0f8de；format-base=e47f45d15d08381d606d7f10c87109f3b0358979。
两真实提交依次0fb386239c9d394f158ae076a97d2e24e2eca531、e096905059ce961ff6c96b56d84f7b17aefd5a56；正常Git链/compare独取ahead2，完整28路径=7Rust+1Cargo+20审阅原件。
仅这两提交是format范围。Whole四crate测试包含其中此前代码，但本门不声称全部历史产品已format，亦不运行Neuron/NDU的独立全套测试。
实际变更为infer-core capture/测试、worker durable recovery、Agentd签名历史集成、intelligence consumer/core/tests/lib/Cargo；原Route A五源、旧Group核、九科学源和Z源不改。
## 2. 完整固定输入与容量
四个不截断crate树实数：Agentd192文件/2,829,324B；infer-core23/298,768B；worker-host42/693,274B；intelligence52/670,879B。共309文件/4,492,245B。
包含全Rust/Cargo/BUILD/文档与真实intelligence三项fixture；另18工程/CLI文件从实际source逐路径取回：配置、nextest、Cargo锁/workspace、工具链、脚本/docs、CLI Cargo/build、cargo-bin/build-identity。
全327件原字SHA/Git/大小独算共5,083,474B。完整workspace/docs/scripts checkout及Git tree另保；327针不冒称涵盖所有传递依赖/工具链。字节广度不等于逐文件语义全审。
320容不下327。ROOT明确批准本次独立门snapshot路径384；保留57观察槽，单文件8MiB、单snapshot64MiB不变，unexpected dirty/untracked捕获后仍拒绝。
初始原source＋6snapshot，仅不变正文已有35,584,318B。日志/JSON/patch/JUnit另计，无aggregate ZIP硬cap；不得套旧16MiB reader。
## 3. 真实CLI、whole命令与33必需叶
先同source执行cargo build --locked -p codex-cli --bin codex。完整流式binary SHA/Git、--version与最后重核都必需；实际调用在Agentd native_capture_driver_host与worker native_app_server_tests。
拒绝继承HEPTA_COGNITIVE_TEST_CODEX_EXE与CARGO_BIN_EXE_codex等override；构建后两者都指向同一本门binary，覆盖前者优先的真实fixture入口。
一次just test --locked -p codex-hepta-infer-core -p codex-hepta-infer-worker-host -p codex-hepta-agentd -p codex-hepta-intelligence --success-output immediate；无test filter，不改默认features、nextest/retry/ignored规则。
33必需叶=旧Agentd27＋infer-core2＋worker1＋Group2＋Agentd独立integration1；每个真实fn唯一命中327源表。完整case数仍null，执行后从完整XML与nextest日志取得。
infer-core：completed_history_survives_usage_refinement_but_pending_remains_current；uncertain_append_poison_fences_both_query_and_further_capture。
worker：real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone。
Group：route_a_group_uses_actual_scalar_values_in_next_continuation_ranking；route_a_group_uncertainty_unknowns_and_pending_work_hold_without_redispatch。
integration binary native_terminal_capture_durable_history：cold_history_preserves_outcome_ack_without_claiming_relation_admission；不能误归入Agentd单元binary或只检查源码存在。
JUnit核固定binary、每个必需leaf精确唯一，全部XML case均无failure/error/skipped；保完整attributes与observed_by_binary，不把必需叶数冒充whole数。
测试成功且全worktree未改之后，同四crate just fix，再just fmt --base e47f；不追加后测。
## 4. 精确helper修正
基于已审645 helper64f3e60f632b96de08e1cf550668c253234ada25/WF7b004811015e30c88765152ac2ea18c3d3504268，25+14文本替换与正反逐字记录另附；控制循环与生命周期沿旧。
新source/tree/base/schema/目录、四crate/33叶及327/7/2/28/0/384计数固定。Cargo.toml仅精确准入source/base的codex-rs/hepta-intelligence/Cargo.toml且必须有pin，不赋予后处理改Cargo许可。
后处理仅四crate src/或tests/下已跟踪.rs。真实Agentd integration位于tests/，故补原src-only门；Cargo/lock/其它crate/文档/工程文件改变和untracked均拒绝。
本门无archived changed Rust，清单须空；不对空path list误调用ls-tree取全root。20审阅原件仍在完整diff里，稀疏source不物化它们。
当前是只读工程编排，未代做Bazel lock更新；仅原Cargo --locked命令结果可在本门判断，不外推Bazel验收。
## 5. 原预算、生命周期与失败原件
正常新push一次、run_attempt=1、ROOT唯一触发；全新workflow/concurrency/out，旧事件不取消/rerun/改写。
保ubuntu24.04、CPython3.12.16、Rust1.96.0、just1.51.0、nextest0.9.143及原四Actions pins；工程checkout fetch64、source fetch128不增。
90min job、79min gate step；共享4500s命令窗，CLI build1800/test1800/fix600/fmt120/short30。每阶段受同绝对deadline剩余约束。
每命令独立进程组，TERM/KILL清理合2秒；group_absent不明禁止后续命令。finally独立90s捕获仅在source准入且group确认消失时执行。
短独占/tmp最长24字节private mode；CARGO_BUILD_JOBS/NEXTEST_TEST_THREADS/RUST_TEST_THREADS为1，不声称物理内存或aggregate CPU硬限。
8GiB free disk只是观测非reservation；四crate能否在既有预算内完成待实际，不省测试/扩大时限。
保完整stdout/stderr/每命令状态/原JUnit及before_build、before_test、after_test、after_fix、after_fmt、final六快照，binary前后hash和外层steps/context。
8MiB JUnit是成功验收门；finally沿旧仍保失败或超限XML原文，不能称失败保留硬cap。日志不截断来伪造完整。
test_source_unchanged核全worktree clean和pins一致；postprocessed_content_tested=false始终保留，真实fix/fmt patch须ROOT另审后另行应用。
构建/test/时限/清理/身份/范围任何失败都保原阶段与已有prefix。无XML不推零工作，有历史receipt不推本次成功。
## 6. 交付边界
Helper/WF/RUN/协议均为新候选。SOURCE_BINDING保正常Git原文/树核与逐文件身份；STATIC_CHECKS只有纯文本/JSON/hash/结构计数，非编译或测试。
ROOT与独立peer全审后，唯一实际执行由ROOT正常新工程事件完成；本交付不含H/科学/模型执行，不改变训练结果。
本次receipt/JUnit/命令数/fix差分/wall/CPU/RSS/archive成员大小皆待新事件，不能由旧门结果补填。
