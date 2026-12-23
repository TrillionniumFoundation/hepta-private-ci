# HIA 整数预算与三动作控制核

本目录把本轮可见状态 continuation 策略的**整数预算、阈值与 STOP/T/I 选择**接到实际 HIA 编译、独立机器码验证和原生执行。浮点线性头、token bank、encoder 与生成 refiners 仍在 NumPy。此处没有把整个神经网络或训练过程称为 HIA 原生，也没有测得端到端加速。

## 实际完成的链路

`gate.hia` 经已发现的 HIA assembly/Core 合同导入为 `gate.core.json`；HIA direct backend 生成 `gate.o`，GNU ld 仅负责链接为 `gate.so`。没有使用 C、Rust、LLVM codegen 或外部汇编器。随后完成 Core admission、encoding check 和独立 supplied-bytes Core→最终 ELF refinement。完整 scoped check 记录在 `verification.json`，独立验证细节在 `machine_validation.json`，profile 与实现身份在 `profile.json`。

最后加载同一份 SHA-256 绑定的 ELF，逐项比较边界输入、V1 实际动态路径和 V2 实际动态路径。`adapter.py` 仅读取封存策略与实际 rollout trace，不读取 targets/labels；它验证 policy seal、控制费用、剩余预算、访问顺序、路线与实际 MAC。`run_native.py` 调用六个 `u32` 参数的真实 `choose` 符号，同时与独立 Python 整数参考和原浮点动作比较。

| 本地实际原生执行 | V1 additive | V2 token-conditioned |
| --- | ---: | ---: |
| 实际 rollout | 1080 | 1080 |
| 实际达到的决策 | 2160 | 1798 |
| 边界输入 | 252 | 252 |
| 原生调用总数 | 2412 | 2050 |
| float→Q24 动作差异 | 0 | 0 |
| native→integer/float 动作差异 | 0 | 0 |
| 最小实际 score 与阈值距离 | 0.0003179697547140842 | 0.000024023019765433834 |
| 同时合格的根 T/I 分数最小间隔 | 0.0102196304292487 | 0.00004962428899357718 |

独立原件为 `actual_native_v1.json` 与 `actual_native_v2.json`。两次核对重复同一套 252 个边界输入，不能说成 504 个不同边界。实际 reached decision 合计 3958，真实调用合计 4462。V1/V2 的结果、policy hash、trace hash 分开保存，不能混用。

另有一次真实 HIA `evaluate` 对冻结的 252 输入 workload 执行。该资格检查故意将同一份 ELF 同时作为 baseline 与 candidate，回执为 `outcome=unchanged`、`planned_workload_complete=true`、`report_complete=true`、`termination_confirmed=true`、`adopted=false`。它不是优化获益测量。`tool_evaluation.json` 保存脱敏回执与原件摘要；未知外部成本没有被当成零，也不声称净优化收益。

完整 measurement/cost-ledger artifact 的后续只读分页遇到原 job 目录缺失。已保留完成的 execution receipt 与已取得的分页，不将缺页填造为完整本地账本；这不改变已读取的执行完成回执、独立证明或本地 4462 次原生比较。没有为此重提执行任务，也没有操作未知旧作业。

## V2 生成循环中的实际 HIA 动作选择

上述 trace 分数回放之后，`native_rollout.py` 进一步将 HIA 返回值接进真实冻结生成循环：先重新执行 encoder 与 draft，采样当前 token，计算当前 bank 的浮点 scores，量化后立即调用 `gate.so`，再由原生返回的 STOP/T/I 决定是否实际执行下一个 refiner。没有先运行 NumPy 浮点策略再用 HIA 装饰结果，也没有 float fallback。

脚本固定 V2 发布提交 `d215b4eb4595fc53379b8e3577704c262d8c8871` 的四份源码摘要、policy seal、输入数据、checkpoint 和已证明 ELF。全部 1080 条生成路径完成并写入 generation seal 后，才打开旧 reference traces 和 clean targets；评分使用单独函数，不参与生成。

本地 Python 3.12.16/NumPy 2.3.5 的实际完整重生成已经通过，原 Colab 是 NumPy 2.4.6。原件位于 `live_v2/`：

| 比较项 | 实际结果 |
| --- | ---: |
| 重生成的真实路径 | 1080 |
| 实际控制生成的 HIA 调用 | 1798 |
| token、route、action、MAC、forced-stop 差异 | 0 |
| 新浮点选择与 HIA 选择差异 | 0 |
| 最大生成图像绝对差 | 5.960464477539063e-8 |
| 最大重新计算 score 绝对差 | 2.8758247871962794e-7 |
| 与云端旧 score 相比的量化坐标变化 | 13 个，最多 5 个 Q24 单位 |
| 最大实际量化误差 | 2.9789669842017474e-8，低于 `2^-25` |
| 最大逐图净效用差（同一 float64 评分） | 5.939966296608645e-10 |
| 最大实际 MAC | 14220，预算 18000 |

这些微小 score/像素差如实保留，不能声称跨 NumPy 版本逐字节相同。量化坐标改变没有改变任何动作。实际 refiner 调用为 T 共 639 次、I 共 245 次，覆盖 STOP/T/TI/I/IT；未选择的 refiner 不执行。

计时原件记录 1798 次量化/参数准备共 0.010962805 秒，ctypes 原生调用共 0.007627188 秒，三组完整生成循环合计约 1.21104 秒。总阶段计时约 1.57076 秒，包括主要生成产物保存、对照与评分，截止最终比较明细及回执写出前。这是带 Python/FFI/计时器开销的单次功能核对，没有匹配的性能对照，不支持速度提升结论。

可复跑命令如下。输出目录必须不存在；若工作树核心已更新，`--source` 应指向上述固定提交的源码副本，脚本会拒绝不同摘要：

```bash
python3 research/ndu_continuation_20261223/hia_gate/native_rollout.py \
  --bundle /path/to/hepta-ndu-joint-20261220 \
  --results /path/to/v2/study_outputs \
  --output /tmp/hia_live_v2_recheck
```

`live_v2/receipt.json` 是实际回执；完整生成记录与逐路径比较用确定性 gzip 保存，`artifact_manifest.json` 同时给出压缩与解压摘要。此新增步骤仅把控制选择接入真实循环，浮点头、概率归一化和生成器仍是冻结 NumPy，没有更新训练目标或重训模型。

## 控制合同

`choose(score_t, score_i, threshold, remaining, state, width) -> action` 的全部参数与返回值均为 `u32`。动作 `0/1/2` 分别表示 STOP/T/I；状态 `0/1/2/3` 分别是 root/after-T/after-I/both-complete。仅允许 `width=90` 或 `100`，总预算是 18000 MAC。

`remaining` 是扣除已经执行的 generator/refiners 和**当前控制头费用**后的余额。root 当前费用是 `2*width`，child 当前费用是 `width`。root 若精修，还须为下一次 child 控制保留 `width`；child 执行最后一项精修不再保留未来控制费。T/I 精修成本分别为 3200/4928。

| 状态 | 可选非停止动作 | 精修预算门槛 |
| --- | --- | --- |
| root | T 或 I | T ≥ 3200 + width；I ≥ 4928 + width |
| after-T | I | ≥ 4928 |
| after-I | T | ≥ 3200 |
| both-complete 或非法 state | 无 | STOP |

非法 width 或 `remaining>18000` 返回 STOP。只有 score **严格大于** threshold 才继续；与阈值平局选择 STOP；T/I 同时合格且分数相同选择 T。`bounded_width` 在代价加法前把宽度限制到 90/100，避免非法 `u32` width 参与 wrapping addition 后错误通过预算。

252 项边界集包含阈值平局、T/I 平局、`u32` 极值、无预算、精修及 reserve 成本前后各一、非法 width/state、预算超过上限。有限功能核对与 Core→ELF 全输入模型 refinement 是不同证据。

## Q24 编码与范围

编码为 `round(score * 2^24) + 2^31`，使用 nearest ties-to-even。非有限值和编码溢出均拒绝，不裁剪。步长为 `2^-24 = 5.960464477539063e-8`，每个数的绝对舍入误差最多 `2^-25`。有效有符号范围约为 `[−128,128)`；精确可编码边界由整数检查决定。

输入是已经由浮点头算出的 continuation 优势分数。HIA 不做 softmax、概率归一化、回归权重归一化或 utility 重标定；同一 Q24 比例与偏置同时用于分数和阈值。原生成概率与训练权重的数值合同仍由 NumPy 实验核心负责，不能用本控制核的通过回执证明这些上游步骤。

实际 V1/V2 所有动作均保持一致，且上述阈值与合格根候选间隔超过一个步长。此事实不证明任意未来 score 都保持浮点策略；接近阈值或候选平局时须重新逐项核对。adapter 一旦发现动作改变即失败，不把它归入“数值近似通过”。

## 证明的准确范围

独立检查使用 `hia.safe-core.unsigned-acyclic-single-borrow.supplied-elf.x86_64.v1` profile 和 Z3 4.15.4。该核为一个无环函数、一个 block、38 条操作、六个标量 ABI 参数，没有借用外部 buffer。独立模型解析 238 条机器指令、16 条机器终端路径，并检查：

1. caller contract 非空：`sat`。
2. 机器内存访问边界：反例查询 `unsat`。
3. SysV 栈对齐与保存：反例查询 `unsat`。
4. 所有输入到达模型终态：反例查询 `unsat`。
5. Core 与最终映像的返回/abort/caller bytes 一致：反例查询 `unsat`。

独立 Python Core/x86/ELF 模型、Z3、loader/libc 和合规调用者是明确前提；未证明整个 HIA 语言、完整硬件 ISA、Python checker 自身正确性、并发/信号/硬件故障或时间性质。数学验证回执也不授予加载/执行权限；本轮原生调用依据已获得的任务授权单独执行，没有执行 service-slot adoption。

## 复核命令

在仓库根目录、Linux x86-64/Python 3 环境下，已保存 mapping 可直接核对。输出采用新文件名，因为 runner 拒绝覆盖旧回执：

```bash
python3 research/ndu_continuation_20261223/hia_gate/run_native.py \
  --mapping research/ndu_continuation_20261223/hia_gate/actual_workloads/trace_mapping.json \
  --output /tmp/hia_gate_v1_recheck.json

python3 research/ndu_continuation_20261223/hia_gate/run_native.py \
  --mapping research/ndu_continuation_20261223/hia_gate/actual_workloads_v2/trace_mapping.json \
  --output /tmp/hia_gate_v2_recheck.json
```

对另一个符合相同合同、已经封存的实际实验目录，可先生成 mapping：

```bash
python3 research/ndu_continuation_20261223/hia_gate/adapter.py \
  --results /path/to/study_outputs \
  --output /tmp/hia_gate_new_workloads
```

adapter 与 head family 无关，仅消费实际已记录的 scores、状态与账本；当前固定本协议的三个 seed、width100 和 18000 MAC profile。其他协议须显式修改合同并重新资格验证。生成的 workload JSON 用于交换和审阅；HIA 服务 inline artifact 输入有 64 KiB 限制，提交前须用紧凑 JSON 或更小分页，不能把任意 pretty JSON 当成可接收的单次输入。

`run_native.py` 使用 30 秒 CPU、256 MiB 地址空间上限，并在私有临时目录加载校验 SHA 的 ELF。其 wall time 包括复制、加载、FFI、参考函数和清理，不是单独 kernel latency，也不是整模型速度比较。

## 发布内容

本目录只保留必要 HIA 源码、适配器、固定 workload、Core/ELF/object、版本身份、完整 scoped checks 和脱敏执行结果。原始远端 build commands、主机路径、账号信息、工具全目录及无关账本不进入公开 Git。`profile.json` 的 emission 阶段声明与后续 verification/execution 分开记录，避免把“已发射”误称为“已运行”，也避免用构建时尚未验证的状态覆盖后续实际独立证明。
