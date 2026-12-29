# 四档 HCSN 的真实 Cell 日志、历史重放和换代提案

本目录为 [第一层注册测试](../causal_integration_20261229/README.md) 增加一个仅在 `cfg(test)` 下加载的 Rust 子模块。复用 16 帧已登记 CPU/HIA 物理分数，在 [hepta-private-ci 的 f49b329c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c) 上测试文件日志、另一份见证文件、历史读取和更新提案。该目录没有部署或启动 worker。所有候选仅允许弃权，所有回执要求 `DENY_ALL`。

## 权重和输入核验

[verify.py](verify.py) 先锁定源清单、上层注册模块、`readouts.json` 和 `RELEASE.json` 的摘要，再逐一核对 8 个 NPZ 文件的实际字节、发布记录和注册帧里的身份。每个候选的 28 行平铺读出中，只有从 0 计的第 8 行（PRED 的第一路）发生变化。预期算子按 float32 先整行乘 0.75，再对末列加 0.225。核验要求输出逐字节匹配预期，并要求 version、preset、gain、book 与母版逐字节相同。四档名称沿用既有模型登记，本核验不据此推断独立训练参数量。

| 档位 | 读出形状 | 实际改变的标量数 |
|---|---|---:|
| compact | 28 × 193 | 193 |
| 0.1B | 28 × 1,025 | 1,025 |
| 0.5B | 28 × 2,049 | 2,049 |
| 1B | 28 × 2,561 | 2,561 |

[LOCAL.json](LOCAL.json) 记录本地再验结果。47 份主线源文件、8 份权重文件、共 5,828 处标量编辑及注册补丁的临时副本测试已通过。Rust 的运行结果须从单独的 Cargo 日志判断。核验程序没有调用 Rust，也没有重新计算主干或 HIA；需要重新生成物理帧时使用第一层目录的复验流程。

## 状态交接的验收条件

1. 四个档位各建母版和候选两个独立的 `CellOwnerJournalV1<FileAnchorWitnessStore, SparseConfig>`，共 8 份日志、8 份见证。每份以绑定 HCH、代号、NPZ 和七头摘要的测试 bundle 启动，做两次提交。输入为 28 路当前分数和 8 路上次提交后才可使用的预测。模型端口是第一层的内存 `Replay`，特征回执由宿主 API 生成与校验，真实宿主执行 Sparse 演化和提交。
2. 每代第二帧模拟一次后端已保存回执、首次调用却返回不确定。丢弃整个 Cell owner 及其见证句柄，从原文件重开。未决状态和文件须完全一致，重发应得到 `InferencePending`，回读一次后提交。共 8 次未决重开、16 次提交。故障窗口保留内存回执和进程，未检验服务宕机、断电或跨进程恢复。
3. 每次两帧提交后，改用另一代的权重摘要或替换来源前沿均须重开失败。用原定义重开后，按此前留存的提交锚点查询 [witnessed_history](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-neuron/src/cell_journal_history.rs)。以固定帧重建完整请求并复核 canonical digest、模型输出和两段 8 路信号。16 次同请求重试必须返回原回执。用外部固定帧恢复下一次预测，因为历史回执只保存当时实际使用的预测。新代只带入前代最后一次已核验的预测，重新初始化 Sparse 状态。
4. 每份母版取日志头摘要、当前锚摘要，再按时间取两个提交各自的请求摘要、模型输出摘要和提交后检查点摘要，得到 8 × 32 字节。以此为数据身份调用 [propose_cell_update](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-neuron/src/cell_update.rs)。过期来源和篡改的掩码须被拒绝。4 个合法请求应由测试 `RegisteredEdit` 端口返回对应已登记的 `ci_prior.npz` 摘要。以域标签、母版 bundle、数据摘要、掩码摘要、候选摘要和新代序号派生下一分区的来源前沿。历史查询、重试和提案后，原快照与两份文件必须原样保留。

测试里的 `hcsn.pred.row8` 是一个行级参数名，预算、信用 profile、校准和耗时是夹具字段。模型参数已在上游写好，Rust 只消费固定分数并绑定摘要。此处未实现从历史生成新参数、权重在线加载、自动采纳、同一日志中热切换、完整记忆迁移、独立信用或产线授权。

## 为什么暂时不能把本地回执当作 Agentd 的终端观察

- [AgentdIntelligenceInvocationProviderV1::build](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-agentd/src/intelligence_ingress.rs#L128) 接收宿主身份和运行登记。它要从真实所有者构造 [OwnerInputs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-agentd/src/intelligence_product.rs#L215)，其中包括目标来源、效用、神经配置及前态、直觉、上下文和评测请求。16 帧分数与单个更新摘要无法重建这些原件。
- [run_intelligence](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-infer-worker-host/src/native_run_control.rs#L58) 需要已绑定的 Agentd 上下文。调用 [run_intelligence_with_durable_learning](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs#L234) 会先执行真实运行，缺少学习配置仅使随后捕获返回 `ConfigurationMissing`，因此本测试不调用该接口。
- 终端捕获需要可信 runtime、决策、策略和[已有独立 Observer 的 Unix 端点](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-infer-worker-host/src/native_terminal_observer_transport.rs#L29)。`reconcile_capture` 只能查询已记账的尝试。Cell 检查点的文件见证没有独立 Observer 的身份，也没有签名 Outcome。该路径仍需一次有真实来源、执行和观察的授权联合验收。

## 离线复现

从此目录运行，`HOST` 指向上文版本的完整、独立、尚未打补丁的宿主检出。Python 需要 3.10+、NumPy 和 Git，`--host` 用来复核 47 份文件。补丁核验只修改临时副本。随后示例在独立测试检出附加两个模块，要求本地 Rust 1.96.0 和 Cargo.lock 对应的离线依赖，无新增依赖。若检出已附加第一层，直接从第二段开始。

```bash
set -eu
export OPENBLAS_NUM_THREADS=1
python3 -B verify.py --host "$HOST"
PARENT="$PWD/../causal_integration_20261229"
SRC="$HOST/codex-rs/hepta-neuron/src"
test ! -e "$SRC/causal_registered.rs"
test ! -e "$SRC/readouts.json"
git -C "$HOST" apply --check "$PARENT/register.patch"
cp "$PARENT/causal_registered.rs" "$PARENT/readouts.json" "$SRC/"
git -C "$HOST" apply "$PARENT/register.patch"
```

```bash
set -eu
SRC="$HOST/codex-rs/hepta-neuron/src"
test ! -e "$SRC/causal_worker.rs"
git -C "$HOST" apply --check "$PWD/attach.patch"
cp causal_worker.rs "$SRC/"
git -C "$HOST" apply "$PWD/attach.patch"
cd "$HOST/codex-rs"
cargo test --offline --locked -p codex-hepta-neuron --lib \
  causal_registered::worker::registered_journal_handoff -- --exact
```

单项验收需要匹配完整测试名，运行 1 项并通过 1 项。之后可用相同参数去掉名称筛选和 `-- --exact` 进行整库回归。
