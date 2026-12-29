# U31B 双时钟 HCSN 内核角色更新准入

**442 项 Rust 测试全部通过。** 在 [b5c4145c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b5c4145cb0e181eed73dbd17a2980e97fd9313ae) 的隔离三包夹具上，保留原 373 项，新增 17 组角色绑定乘 4 种更新模式以及 1 个缺少角色封印用例。只新增测试模块和固定编辑器，并将模块注册在已有测试中。原 242 个文件与新 244 个文件各自构建前后哈希一致。未修改生产源码或主线。

| 证据 | 结果 |
| --- | --- |
| [完整标准输出](MATRIX.log) | 7 组依次通过 423、0、4、4、1、7、3 项，失败、忽略、过滤均为 0 |
| [验收重算](CHECK.json) | 逐组核对旧测试名、全部 69 个新增测试名和计数，拒绝 11 种内存改写日志 |
| [运行记录](RUN.json) | Rust 1.96.0，离线锁定依赖，单编译任务和单测试线程，用时 31.195 秒，退出码 0 |
| [构建输出](BUILD.log) | 编译完成耗时 20.57 秒，未见 warning 或 error。替换了本地路径，原 stderr 哈希另存 |
| [文件清单](SOURCE.json) | 临时目标目录 361 件，逻辑大小 130,015,391 字节。构建和测试子进程中最大高水位 RSS 为 600,452 KiB |

资源数字属于完整测试工程。模型单次推理的时延与内存需要另外测量。

## 准入与编辑结果

| 入口或模式 | 通过组合 | 断言核验 |
| --- | ---: | --- |
| InferenceOnly | 17 | 通用入口在派发前拒绝。直接调用测试学习器也拒绝，外部编辑进程和候选写入均为零 |
| OutcomeProposal | 17 | 原始权重保留，按请求分别返回 NoUpdate 和 Candidate |
| OnlineConstrained | 17 | 同上，在重开后重复验证 |
| BatchCandidate | 17 | 同上，每个候选都无采纳权限 |
| 无角色封印 | 1 | 新测试适配器在派发前拒绝。原始通用入口仍会派发，测试学习器再次拒绝。外部调用和写入为零 |

每份测试都用真实文件 owner 和见证库，通过 prepare、infer、decide、commit 两次。推理端口使用上游 RecordedModel，先输入 0，再输入 7。每轮先拒绝过期源前沿，再尝试无改动和正向校准目标。重开后重复两种尝试。测试逐次比较原权重、定义、完整状态、日志和见证，最后再次重开，确认推理调用仍为 2 次。此处重开为同一进程关闭并重开文件。

51 个允许提案的组合每组有两次实际候选编辑。FileLearner 实现 CellUpdatePortV1，在 Linux 测试中启动独立、清空环境的 Python 进程，标准输入仅含校准记录和权重表。进程返回新表及子进程 RSS。学习器独占写入测试目录并回读文件，检查有序掩码、数据身份、资源、父代、下一代和零授权。额外检查只改动一个参数、每行余量保留以及重开前后候选一致。预计数 102 次启动和 102 份临时候选来自这些已通过的逐例断言，默认 stdout 没有逐调用事件追踪。夹具退出时清理临时权重，未发布或采纳候选。

### 定点数值核验

514×5 个 Q30 系数按大端 u32 串接，共 10,280 字节。在夹具内将父表摘要同时绑定到 bundle_digest 和 runtime.weights_digest。使用真实上一拍 Q30 状态、第二拍的驱动和旧投影，给出合成的目标增量 3,072。驱动位于正向 240 和负向 16 的精确网格点。编辑器把第一时钟第 240 行截距加 131,072 个 Q30 单位。Rust 独立计算四个格点的全部八个后继量，检查 Q24 投影从 3,195,232 到 3,198,304。

[PREFLIGHT.json](PREFLIGHT.json) 保留运行前的独立算术对照和输入文件哈希。预期父表 SHA-256 为 `141e979941792f47d557c89b9ee6a6e7e140e77e3367758d206992f961cdfdda`，候选表为 `8322db015bd1d3fd837f168ac04be71496ffef8bc3ed511b88cdb8081b9ec93e`。这是同一合成目标下的准入与候选演算。Rust 按独立算术核验候选，运行中的静态 TABLE 保持不变。结果不支持全模型能力、真实 Agentd 接入、跨任务收益、自动采纳或 RSI 达标。

## 验收器修订

首次 Rust 执行即返回成功。最初的 score.py 能解析旧日志，处理新日志时在 process-exit record 检查处提前拒绝。上游有一项父测试启动当前程序的子测试，子测试在写入日志后直接退出。旧日志中父项的完成标志前出现子测试名，新日志同一位置单独出现 ok。两份日志均另有一条独立的子测试通过记录。仅按 PASS 名称去重会误计。保留原解析器和未改写的测试输出，新增 verify.py 逐行识别这两种完整结构，计入父测试一次和独立的子测试一次。拒绝未知行、重复、嵌套失败、缺失哨兵、缺项和计数不符。没有通过重跑测试挑选输出。

## 离线复现

准备原 373 项通过的三包目录，或按 [前序说明](../hcsn_typed_renewal_20261229/README_ZH.md) 生成。新目录须为空缺的独立路径。采用 Linux、Rust 1.96.0、已缓存的 24 项锁定依赖、系统 Python 3 标准库及当前进程可读的高水位 RSS。测试学习器内存使用父子各自高水位之和，时间预算覆盖编辑到候选回读，资源限制按提案报告核验。运行命令从仓库根执行。

```sh
set -eu
T="$PWD/tools/hcsn/accept31b_20261229"
D="$PWD/research/hcsn_accept31b_20261229"
A="$PWD/research/hcsn_typed_renewal_20261229/PATCH.log"
sha256sum -c "$D/SHA256SUMS"
python3 -IBS "$T/verify.py" "$A" "$D/MATRIX.log" | cmp - "$D/CHECK.json"
python3 -IBS "$T/stage_matrix.py" "$BASE_373" "$MATRIX_DIR" "$D/SOURCE.json"
(
  cd "$MATRIX_DIR"
  export CARGO_TARGET_DIR="$PWD/target" RUSTUP_TOOLCHAIN=1.96.0
  export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_BUILD_JOBS=1
  export CARGO_NET_OFFLINE=true CARGO_TERM_COLOR=never
  cargo test --locked --offline -p codex-hepta-neuron -- --test-threads=1 > MATRIX.log
)
python3 -IBS "$T/verify.py" "$A" "$MATRIX_DIR/MATRIX.log"
```

重放耗时与原始输出哈希可能变化。比较测试名、结果、原始输入和源码身份。
