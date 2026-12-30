# 有限 Ubuntu 原生资格工作流

## 实现源、授权触发和状态

实现基底为 d4cce9be2c5c9cfa4b766970a77e988fb06d6ce8。该基底六个测试的 pretty_assertions 依赖缺口已经独立发现，并由 37d9dfa6d032a1a324ead3c2e4ffa88ef61af3b4 改为 44 处 std::assert_eq!；协调者已合入统一研究分支。本工作分支只添加工作流、阶段 runner、控制测试、请求标记和本说明，不复制或回退那些 Rust 文件。

工作流只接受 TrillionniumFoundation/hepta-private-ci 的 research/decentralized-cell-continual-20261229-b949 分支 push，且改动必须包含自身 workflow 或 integration_20261230/UBUNTU_QUALIFICATION_REQUEST.json。没有 schedule、workflow_dispatch、PR 或宽 research/** 触发。独立 review 分支的本次推送不触发它；协调者全文核对并合入统一分支后，GitHub 才运行实际合并后的精确 github.sha。请求标记只触发/留存 Git blob 身份，不向执行器提供命令、其他 source ref 或权限。

当前代码只做了逐段静态审查。云端执行器仍失败，最后一次只读 pwd 为 exec-server HTTP 502，不能运行 Python/Rust/formatter；11 项控制测试和正式原生阶段均未执行。工作流在任何 Rust 阶段前实际运行这 11 项控制测试，未通过则不进入原生。没有声称本分支已取得 CI 回执或性能结果。

## 七个固定阶段

| 阶段 | 实际命令范围 | 通过条件 |
| --- | --- | --- |
| 01 | just test --locked -p codex-hepta-agentd --test cell_head_semantics --test cell_head_publication --test cell_head_campaign_publication | 原 nextest 成功、实际非空测试、精确 source 不变 |
| 02 | just test --locked -p codex-hepta-neuron | 全 crate，保留原 Q24 counter/polish |
| 03 | just test --locked -p codex-hepta-learning-artifacts --success-output final | 全 crate，保留真实 256-node 压力与原 timeout |
| 04 | just test --locked -p codex-hepta-agentd --lib | 全 lib，包含仍待原生的 bootstrap/budget/owner 路径 |
| 05 | cargo build --locked -p codex-cli --bin codex | 同一 source、正常退出、实际生成的非空普通 executable 及文件身份/hash |
| 06 | just test --locked -p codex-hepta-agentd --test cell_head_native_trajectory --test native_turn_replay --test native_replay_cell_head --test-threads=1 | 依赖阶段 05 的实际 binary，并在用前/用后核对同一身份；至少三项实际测试 |
| 07 | just test --locked -p codex-hepta-infer-worker-host --lib native_app_server::tests::capture_tests --test-threads=1 | 实际非空原 capture 回归 |

阶段 runner 先进入真实 codex-rs 目录，保留原 Cargo workspace、锁、justfile 和 nextest 配置。除 CLI build 不产生测试外，其他阶段均要求观察到非零测试通过；build 的零测试不算测试成功。单阶段失败不吞掉其他独立阶段；CLI 失败或 binary 替换只阻止它的三个真实消费者，原 worker capture 仍可执行。每阶段都有独立命令、JSON 和原始合并 stdout/stderr 日志；每次 nextest 前仅清理本作业 target 中先前已留存的 JUnit，防止编译失败后把旧 JUnit 标成新阶段结果。

原 hepta_ci_exec.py 验证真实 HEAD/tree/parents、干净 source、命令、开始/结束和退出码，解析真实终态 summary。新 admission 再要求 exact command、minimum-tests、before/after 身份和未超时/未截断。未启动、running、interrupted、缺失、读坏和失败记录均不能变成通过。

## 后处理和可审查产物

只有七阶段全部通过才调用：

- just fix --locked -p codex-hepta-agentd -p codex-hepta-neuron -p codex-hepta-learning-artifacts -p codex-hepta-infer-worker-host
- just fmt --base a1aeb3e753f6ee8e2054cd3b082c493fb7c4a73b

a1aeb 是本会话上一批真正完成测试、scoped fix 和 fmt 的封存点。后续已提交的新文件不能仅依靠默认 just fmt 的未提交 diff 才被格式化，因此沿原 formatter 的 --base 入口选择自该点以来的真实变更。使用原 hepta_ci_history.py 只取准确 commit/tree，并再次核对 SHA；不拉全部历史/research blobs，也不伪造或缩减 Cargo workspace。

fix/fmt 后没有任何测试重跑、自动 Git commit、push、模型采用或奖励。输出 POSTPROCESS.patch 的完整二进制 diff、stat、逐文件 SHA256、原 source commit/tree 和 patch SHA256，精确区分受测源与未重测的格式化派生结果。Cargo.lock 和 MODULE.bazel.lock 前后必须相同，HEAD 不得改变，意外 untracked 文件阻止最终成功。

源码、target 和证据目录独立。SOURCE.json 在初始化时独占创建；不会覆盖已有未知结果。SUMMARY/ADMISSIONS 保留每阶段事实及后处理状态。原 e468 Mac 六阶段 key 和未知派发不变，Linux 结果只归这一次合并 source，不能回填 Mac 通过。

## 原前置和有限成本

使用仓库现有固定 action pins：checkout de0fac2e、Rust d86e0fa8（1.96.0）、taiki 44c6d64（just1.51.0/nextest0.9.103）、DotSlash 1e4e7b3、setup-uv 08807647（uv0.11.3）及 artifact upload ea165f8d。完整 SHA 见 workflow。

沿原 Linux prerequisite 安装 build-essential、bubblewrap、libcap-dev、pkg-config，并准备 user namespaces。沿原 hepta_ci_v8.py 从 Cargo.lock 和实际 Rust host 选择并完整 SHA256 验证 archive/bindings；没有临时空库或伪造绑定。Cargo build jobs=2、incremental=0、dev/test debug symbols=0，独立 target；Python formatter 由原 scripts/uv.lock 的 frozen 环境提供。

job 上界 120 分钟；同一单调时钟给 setup、七阶段和后处理总共 110 分钟，余量留给日志/补丁上传。每阶段只使用这一个剩余量，不重置预算。原 nextest 的每测试 timeout/retry 和专属 overrides 完全不变。预算耗尽或外部中断保留失败/不完整状态，不启动剩余阶段或编造终态；runner 被外部直接终止时仍可能只留下 running，不能按成功计算。

磁盘准备仅复用原 hepta_runner_disk.py 对 GitHub-hosted Linux 的受保护 SDK 清理/容量门，后续记录 target 用量，不触用户 Mac/ROG。always 收集和上传失败证据；若上传或整 job 中断也不代表测试通过。

## 控制回归与证据边界

11 项 Python 控制测试涵盖：其他 branch/event/repo/runner/source 拒绝；partial/error/空测试/错误命令或 source 不可通过；build 计数与真实 test 计数区别；完整 admission 才能 fix/fmt；共享 deadline；独占证据写入；binary symlink/替换/缺失；一个 test 失败后独立阶段继续；CLI 失败仅阻止消费者；成功 build 后 binary 改变拒绝；所有测试位于最终 fix/fmt 之前。它们使用明确的记录/文件夹具，不执行 Rust，也不计入正式原生通过数。

另只读查到其他 source fa8fb56c45a51087beb0850bd8cbb828023cb720 的 Actions runs 52844746103、52844746096、52844746097 在 2026-12-30 21:48–21:52 UTC 成功，首个实际 job 163587058050 有固定 Rust/HIA 执行和日志上传回执。这只是 GitHub Actions 近期可执行的观察，不是本 workflow、Cell、Replay 或 Mac 未知 job 的结果。
