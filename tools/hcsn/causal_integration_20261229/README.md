# 从 HCSN 七头物理分数到真实 Cell 提交入口

**结论**　本地四档 CPU、HIA 和 C++ 重放全部复现原包摘要，47 份上游文件的 Git blob 校验和注册补丁预检通过。本机没有 rustc 或 cargo，**Rust 测试尚未编译或执行**。本次新生成的是 16 组测试数据、32 个预期输出摘要及一个直接调用宿主 API 的单元测试。实际 Rust 回执、生产 provider 调用、外部动作和独立 Outcome 都是 0。

## 版本与上游进展

宿主是 GitHub 元数据标记为公开的 [hepta-private-ci 固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c)。相对上次复查的 [9138464d 有 36 个提交、292 个文件变更](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/9138464d652384c68052d4c8724b8769f8045145...f49b329c57c5ac812d5a6dbf1a5c3675b64e538c)，其中 5 个 Rust 文件覆盖 typed 历史、更新提案和相应回归。上一版 [causal_host](../causal_host_20261229/README.md) 的 11 个 Rust 宿主文件标识保持不变。[Hepta](https://github.com/TrillionniumFoundation/Hepta/tree/632c7a928a762b2de842fed56f4d658ad07ff675) 保留上一版所核的 5 个 HIA 文件标识，但该仓和 [hepta-runtime](https://github.com/TrillionniumFoundation/hepta-runtime/tree/28bcc3cf2a51cd0614c21a414a2e81b784299f82) 的同名 Cell 路径在本次读取时均返回 404。

- [typed 历史的上游回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/research/cell_system_review_20261229/typed_history/VALIDATION_RESULT.json)记录 363 项通过。随后 [a48f144e](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a48f144ecdaebee5101a392977599cf834d54e28) 报告 366 项通过，Agentd、worker host、intelligence 三个直接消费者完成编译检查。后者的测试文件随后做过格式化。两批结果分别来自不同源码，均未覆盖本补丁。
- [cell_update.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-neuron/src/cell_update.rs) 的 `propose_cell_update<K: CellKernelV1>` 已接纳泛型内核。旧台账里“仍默认 Sparse”的提案限制已过时。该函数核代次、来源、掩码、资源和权限，交给学习方生成只读候选。HCSN 权重安装、状态迁移、独立评价和后继采用仍要单独验证。
- [hcsn_shadow_readout](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs) 消费七个流量统计特征，输出一个标量。[hcsn_qvi](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-neuron/src/hcsn_qvi.rs) 是独立 166 参数实验。两条入口均不能直接解释这里的七组四维 Q24 分数。上游 [HCSN 数值工作流](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/.github/workflows/hcsn-numerics.yml) 也没有运行本 Rust 模块。

## 接入契约

复用 [causal_host 的 HCSNCH01](../causal_host_20261229/README.md) 和四个独立固定摘要。每包两代各两帧，先用基础权重，再用已登记的 PRED 物理行 8 编辑。每帧的 28 个实际输出按 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN 排列。旧例只在 `CellHeadV1` 层结束。新测试把已生成的数据继续送入 [Cell 准入、模型回执核对、决策与提交](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-neuron/src/cell.rs)。

| 边界 | 数据和约束 |
|---|---|
| 记录 | `readouts.json` 共 8,996 字节，整份 SHA-256 写入 Rust 测试。顺序为 compact、0.1B、0.5B、1B。每档记录完整 HCH 身份、发行摘要、共享 encoder 身份、两份 NPZ 摘要和四帧数据。 |
| 物理头 | `head` 将 `hcsn.physical-to-cell.v1` 和同代七个头的原始 32 字节摘要按物理顺序拼接后取 SHA-256。这个标识只用于本投影测试。 |
| 输入 | `CellInputEncoderV1` 检查 36 个有符号大端 i64 共 288 字节，前 28 项为当前物理分数，余下 8 项为前次提交后才允许传入的预测。宿主的 NeuronFeature 输入最多 512 项。1024、2048、2560 维隐藏态不能直接塞入这个端口。 |
| 输出 | `drive = PERC ∥ MEM`，`prediction` 首帧为零，随后为上一已提交帧的 `(2·PRED − 2²⁴) ∥ MEM`。每路宽 8，范围为 ±8 个 Q24 单位值。跨代只传递这一预测，Sparse 分区另建。 |
| 两种摘要 | `feature` 按 [neuron_feature.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-infer-core/src/neuron_feature.rs) 的推理输出域生成。`model` 按 [runtime_types.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-neuron/src/runtime_types.rs) 的本地模型输出域生成。两者分别与原推理回执和最终提交回执的相应字段比对。完整请求身份和回执由宿主 API 构建及核验。 |
| 权限 | 所有非弃权候选都被掩蔽，模型和 Cell 回执必须为 `DENY_ALL`。采用原有 `cell_test_support` 的测试身份、校准和预算。固定 20 微秒、4,096 字节等是合成回执字段，不能用作实测性能。 |

单元测试复用宿主的 `CellPartitionOwnerV1`、`enter_cell_step`、`infer_cell_with_clock`、`recover_cell_inference`、`decide_cell` 和 `commit_cell_step`。为每代第二帧保留合法回执，但模拟首次返回不确定。预期旧准入阻止重发，再走只读恢复。每次提交后检查前后 checkpoint、字节一致的重试结果、源已失效、改动同一操作、变更特征后冒用原回执等。共计划 16 次提交和 8 次只读恢复。测试没有向 worker 提交请求，没有用实际进程终止模拟断电，也没有把 HCSN 的全宽状态装入宿主 journal。

## 仍需解决的交接

1. [Agentd provider](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-agentd/src/intelligence_ingress.rs#L128) 的 `build` 要求来自业务 owner 的真实 objective、NDU、候选与评价材料。仅有 [RunStartRecordV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-learning-ledger/src/run_start.rs#L95) 的编译后字节与摘要无法重建原件。本次没有观察到普通 ObjectiveStart 将全部材料交给实际驱动的端到端回执。
2. [真实驱动](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-infer-worker-host/src/native_run_control.rs#L58) 和 [独立学习入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs#L234) 各有既定所有者。仍需把选中的请求、签名 Decision、授权时点、实际执行和独立 Observer 的 Outcome 在同一真实运行中逐项核对。
3. [causal_control](../causal_control_20261229/README.md) 处理 HIA 角色分派和候选，[causal_feedback](../causal_feedback_20261229/README.md) 验证本地 SQLite 单次反馈。其本地票据、身份、历史类别与独立 Observer、第三方效果和信用无等价关系。此测试只传递物理分数，不把 HIA 的角色编号当作 Rust 枚举，不把候选当作已执行动作，也没有把这些测试回执串成生产证据。

## 已运行的本地复验

需要同级 `causal_host_20261229`、`causal_stem_20261229`，以及前者 README 中列出的 Python、NumPy、GNU ld、g++ 和 OpenSSL 开发环境。运行时只使用 CPU。变量 HEPTA_CHECKOUT 指向固定公开 HIA 源，HOST 指向上文指定的宿主树，OUT 是新建的临时根目录。以下命令从本目录运行。

```bash
set -e
export OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$HEPTA_CHECKOUT"
OUT=$(mktemp -d)
python3 -B ../causal_host_20261229/prepare.py --emit "$OUT/hch" > "$OUT/host.json"
python3 -B verify.py "$OUT/hch" --report "$OUT/host.json" --host "$HOST"
```

本次重放 448 个分数，核对四个包的字节身份和原实验报告中的模型计算、HIA、C++ 检查结果。另拒绝 12 个长度或末字节改变的包。核对 `SOURCE.json` 中 34 份宿主代码/依赖、8 份交接代码和 5 份证据文件的本地 Git 对象摘要，执行 `git apply --check`，重复生成与 `RESULT.json` 一致的回执。这里使用按固定版本取回的源码子集，无完整 Rust 依赖缓存。省略 `--host` 不做本地上游源校验与补丁检查。省略 `--report` 只使用固定包，不宣称重跑。由 `--emit` 写到新文件可独立再生 `readouts.json`。

## 尚未执行的 Rust 测试

只在已获授权的独立可写测试检出使用，先对未修改树运行上面的复验。需要完整 `codex-rs`、原 Cargo.lock、已安装的 Rust 1.96.0（2024 edition）及离线依赖缓存。测试模块使用现有 `codex-hepta-infer-core`、`codex-hepta-types`、serde 和 serde_json，未新增 Cargo 依赖。RUST_BIN 指向该版本实际二进制目录。补丁只注册单元测试。

```bash
set -e
export PATH="$RUST_BIN:$PATH"
SRC="$HOST/codex-rs/hepta-neuron/src"
test ! -e "$SRC/causal_registered.rs"
test ! -e "$SRC/readouts.json"
git -C "$HOST" apply --check "$PWD/register.patch"
cp causal_registered.rs readouts.json "$SRC/"
git -C "$HOST" apply "$PWD/register.patch"
cd "$HOST/codex-rs"
"$RUST_BIN/cargo" test --offline --locked -p codex-hepta-neuron --lib \
  causal_registered::registered_physical_cell -- --exact
```

验收要求输出明确包含这一测试的名称、运行 1 项、通过 1 项。仅编译、过滤成 0 项或引用旧回归数均不足以关闭此项。
