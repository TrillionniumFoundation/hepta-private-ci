# Cell 跨进程恢复与宿主计时的四个中断点

本测试在 [登记投影](../causal_integration_20261229/README.md) 与 [文件日志测试](../causal_worker_20261229/README.md) 下追加一层 `cfg(test)` 子模块。固定 [f49b329c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c)，沿用四档、每档两代、每代两帧的 16 帧输入。它检查独立进程接收日志、见证和既有回执时，究竟何时能做决定，何时必须继续保留未决状态。

## 可恢复性的分界

[宿主推理入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-neuron/src/cell_inference.rs#L115) 先持久化准入，随后采样宿主等待时间并调用模型端口，端口返回后才把该时间写入 owner。[恢复入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-neuron/src/cell_inference.rs#L199) 在读取模型响应之前要求原有宿主等待时间已落盘。这使得“已有成功推理回执”和“可以恢复决定”成为两个独立条件。

| 子进程退出码 | 第二帧中断位置 | 父进程必须验证的行为 | 计划例数 |
|---|---|---|---:|
| 71 | 准入落盘，第二次取时尚未返回 | 无第二份响应，禁止重发，返回 `UnmeasuredQueueCost`，读取端口调用 0 次 | 8 |
| 72 | 推理响应已同步到文件，端口尚未返回 | 单独核验响应有效，宿主仍因原始等待代价缺失而保留未决，读取端口调用 0 次 | 8 |
| 73 | 等待代价已记，尚未生成 Cell 决定 | 缺失、前一帧、截断、改动驱动值的响应均须保留未决。原回执读取 1 次，提交并再重开 | 8 |
| 74 | 决定已提交，未向父进程传回结果 | 无未决项。父进程只靠 journal 与 witness 重放决定，不经模型执行或模型回读 | 8 |

每次中断单独创建一份目录。子进程执行与父进程相同的单测程序及筛选项。第一帧正常提交，第二帧抵达指定位置后调用 `std::process::exit`，跳过 Rust 栈析构。父进程核对准确的退出码，重新持有原 Cell 日志和见证。已提交前驱的同请求重放必须始终成功，拒绝分支需要逐字节保持两份文件不变。第 73 和第 74 窗口最终的完整 `CellDecisionReceiptV1` 要逐字段相等，包括投影、前后检查点、政策、资源和权限。测试覆盖 32 个子进程、16 个保留未决窗口、32 次负向回读试验和 8 对相等性比较。四种场景重复使用相同输入，不增加评测样本数。

## 证据边界

- 子进程的模型端口复用已登记的 CPU/HIA 输出。独立父进程没有保留子进程的 `Replay.saved` 或任何活动 owner。专用回执文件只支持成功且权限为 `DENY_ALL` 的测试记录，保存请求、运行时元组、输出、回执的 4 个原始摘要，以及实际的 8+8 路信号和成本。固定运行时身份由同一注册定义提供，重新读取时调用宿主的 `verify_neuron_feature_receipt_v1`。它没有重跑模型，也没有在父进程重签或重造缺失回执。
- 每代独立测试已有的注册版本。第二代的首帧预测由固定的前代末帧恢复。来源前沿取固定夹具标识，跨代候选提案和来源串联由上一层单独检验。候选一律只允许弃权，外部动作、独立观察与模型训练均为 0。
- 计时采用固定的测试时钟，以覆盖原宿主关于排队成本的规则。期望的 4 微秒来自 1 微秒宿主等待和 3 微秒端口等待，不属于性能测量。只有持久化的原始宿主计时证据才能填补缺口，不能从模型端口自己的延时推出该值。
- 本测试模拟进程退出，没有模拟断电、介质写入乱序、真实 worker 失联或可信 Observer 签名。71 和 72 保持未决是安全拒绝，仍未恢复服务可用性。对 72 可研究如何在真实宿主保存与同一请求、时钟、前沿绑定的原始计时证据，再由 owner 校验后恢复。71 还缺是否已实际发出的权威事实。
- [LOCAL.json](LOCAL.json) 仅记录本地 Python 预检和验收目标。实际 Rust 结果以单独的 Cargo 执行日志为准。

## 离线复现

先用未修改的宿主树核对 7 个上游文件、调用顺序及三个逐层注册补丁。脚本只对本目录里的临时副本执行 Git 应用。需要 Python 3.10+ 与 Git。

```bash
python3 -B verify.py --host "$PRISTINE_HOST"
```

准备一份可写的独立宿主检出，按 [上一层说明](../causal_worker_20261229/README.md) 装入前两个模块。测试仍使用该宿主原有 Rust 1.96.0、Cargo.lock 和本地依赖缓存。以下命令从本目录运行，HOST 指向该独立检出，RUN_TMP 指向测试专用的可写临时根目录。仅运行同一单测二进制，不下载工件、访问外部主机或启动业务进程。

```bash
set -eu
SRC="$HOST/codex-rs/hepta-neuron/src"
test ! -e "$SRC/causal_reopen.rs"
git -C "$HOST" apply --check "$PWD/attach.patch"
cp causal_reopen.rs "$SRC/"
git -C "$HOST" apply "$PWD/attach.patch"
export TMPDIR="$(cd "$RUN_TMP" && pwd -P)"
cd "$HOST/codex-rs"
cargo test --offline --locked -p codex-hepta-neuron --lib \
  causal_registered::worker::reopen::registered_process_reopen -- --exact
```

单测主进程必须报告运行 1 项、通过 1 项。子进程退出码由该单测逐个检查。程序在 TMPDIR 下使用各自全新、初始为空的目录并在父进程清理，不接收任意执行程序或输出路径。
