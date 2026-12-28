# 风险加权 belief 更新：实际 HIA 原生微核

最终版本在 `range_proved_wrap/`。本轮已实际获得 Core admission、actual-ELF encoding check、独立 Core→ELF lowering refinement 三项 `proved`，并在同一 ELF 上执行 baseline/candidate 各 170 个冻结 case；全部 340 项原生观测经独立 Python `Fraction` 对照通过。完整测量、请求、证明和失败尝试均保留。这个结果关闭的是受限行更新的实现出口，并未接入生产 decoder 或承担模型训练。

## 1. 数学接口

按后继状态作行、前态作列，冻结动作和观察后，

\[K_o^a[j,i]=\sum_r P_t(r,j,o\mid i,a)e^{-\eta r},\qquad \alpha'_j=\sum_i K_o^a[j,i]\alpha_i.\]

`alpha` 是保留总质量的风险加权状态。`K` 不要求列和为 1；负 reward 可使系数超过 1。本核接收已经冻结且量化的两个系数与两个质量，执行其中一行。上层理论见 `../RISK_BELIEF_ZH.md`。

```text
ndu_risk_weighted_row_q24_q16(m0:u32,m1:u32,k0:u32,k1:u32) -> u64
```

| 对象 | 接受的整数域 | 对应实值 |
| --- | --- | --- |
| 质量 `m_i` | 全 u32：`0..2^32-1` | `m_i/2^24`，最大 `256-2^-24` |
| 核系数 `k_i` | `0..2^24`；其余 u32 拒绝 | `k_i/2^16`，最大 256 |
| 合法结果 `n` | `m0*k0+m1*k1` | `n/2^40` |
| 拒绝结果 | `2^64-1` | sentinel，不代表实值质量 |

入口先检查两个核系数。任一超界，直接返回 sentinel，不进入 dot block。合法分支先将四个操作数无损扩宽到 u64，再作两次乘法与一次加法。

\[m_i k_i\le (2^{32}-1)2^{24}=2^{56}-2^{24},\qquad n\le 2^{57}-2^{25}=144115188042301440<2^{57}<2^{64}.\]

因此，合法分支内 u64 wrap 乘加与数学整数乘加逐输入完全一致，sentinel 与合法输出完全分离。`int.cast` 只用于 u32→u64 无损扩宽。这个结论依赖实际 guard、控制流和运算宽度，不能推广到缩窄或不受界限约束的算术。

合法实值结果可达到 `2^17-2^-15`，超过下一步 u32/Q24 质量输入域。串成多步 filter 时，调用方必须显式缩放并保留总质量或 log-mass，单独处理零/近零质量分支及量化误差；不能把输出截成 u32 后直接循环。微核不计算指数，不执行归一化，不估计概率，也不训练 Encoder。

## 2. 三个实际尝试

| 目录 | 实现 | 原生执行 | 独立 lowering refinement |
| --- | --- | --- | --- |
| `hia/` 根目录 | checked widening、checked 乘加 | 服务完整执行；本地 170×2 观测重放通过 | `unsupported`：checked cast 不在 Safe Core v1 |
| `widening_cast/` | 四处扩宽改为全域等价 wrap widening | 服务报告完整执行，回执保留 | `unsupported`：`int.mul.checked` 不在 Safe Core |
| `range_proved_wrap/` | 同一 guard 后使用受界限约束的 u64 wrap 乘加 | 服务完整执行；本地 170×2 观测重放通过 | `proved` |

前两版 emitted ELF 相同。最终版仅移除在合法分支上已证明不会发生的 overflow 路径，保留非法系数拒绝；精度、输入域、sentinel 与数学返回合同均未改变。前两版原始 unsupported 诊断完整保留，没有被最终回执覆盖。

## 3. 最终身份与证明范围

| 项目 | SHA-256 |
| --- | --- |
| HIA 源码，893 字节 | `1b6f6271edcbf440ff5cf59f5545e4c231f17e19239299504c5f20936b38f945` |
| 实际 admitted Core | `dff0fa826b0adac3243c07d285bf14aaa03b247a9de10313970689a9534f7a48` |
| 实际 shared ELF | `c75a06bc6be33ed1bd5531f3fa0684482b15dcf4fea45f14a7fdd63dac94c4cc` |
| 完整 measurements artifact | `fa0518d0e9b0910c9b38fd8c403d662009665d14c70d5a2b7cb44a9bf2a81ffa` |

正式流程为 retain immutable source/workload/objective/cost → freeze context → candidate import → Core verify → direct shared emit → actual-native verify → evaluate。最终请求和完整回执在 `range_proved_wrap/evidence/`。

`codegen_backend=hia-direct`，`llvm_codegen_used=false`，`external_assembler_used=false`；shared 输出使用 linker。目标是正式 HIA 服务的 Linux x86-64 host，本次没有使用 Colab/Kaggle GPU。

独立验证方法是 `independent_safe_core_machine_validation`，实际 Z3 4.15.4、五个查询、`deadline_met=true`、`outcome=proved`。它读取被保留的 Core、object 和最终 ELF；encoding check 的 producer rederivation 与独立语义证明分别记录。

证明限定于该单函数、无 borrowed/foreign entry、无环 unsigned scalar 的 Safe Core profile。all-input return/abort refinement、模型内的内存边界、SysV 保存状态与终止性仍依赖回执列出的 caller、loader、Python/Core/x86/ELF 模型及 solver 假设。它不证明完整硬件 ISA、全部 HIA 语言、并发或时序性质；当前 worker 仍是 hosted Python。

## 4. 实验与精确 oracle

170 个冻结输入包括 81 个边界全组合、64 个固定种子随机合法输入、18 个非法系数拒绝输入，以及 7 个理论反例/恒等/大于 1 系数输入。`build_inputs.py` 用 `Fraction` 从声明的实值尺度生成精确 numerator；工作负载与 CSV 保留完整大整数。

`verify_native.py` 核对冻结文件摘要、源码/Context/Core/ELF/证明/执行绑定，逐例比较两个完整原生观测，再检查完整 gzip 解压后的字节摘要与服务-issued measurement artifact 一致。JSON 整数用 Python 解码，没有 JavaScript 浮点重编码。

精确反例采用 `eta=ln 2`、先验 `(1/2,1/2)`。两种观察的核为 `diag(1/2,1/8)` 与 `diag(1/8,1/2)`。每个矩阵调用两次行核，实际输出缩放后为 `(1/4,1/16)` 和 `(1/16,1/4)`，总质量均为 `5/16`。只有外部 Python oracle 为对照理论而计算后验 `(4/5,1/5)` 和 `(1/5,4/5)`；HIA 没有归一化或丢弃质量。

baseline 与 candidate 使用同一 ELF，是功能资格确认。objective 使用 artifact bytes、允许 unchanged，不构成速度优化比较。所有三次 evaluate 保留完整成本台账的服务-issued ref；model tokens、model wall time、discovery 外部成本为未知 null，`external_costs_complete=false`、`expected_invocations=0`。本轮没有净优化收益结论，也未 adoption 或切换生产 slot。

## 5. 归档复核

在仓库根运行：

```sh
python3 experiments/multimodal_output_portfolio/native_joint_20261227/hia/verify_native.py
```

默认验证最终版并强制要求独立 lowering refinement 已证明。历史首版用 `--attempt experiments/multimodal_output_portfolio/native_joint_20261227/hia --allow-unsupported-refinement`；此开关仅允许重放历史尝试，仍报告 unsupported。重放归档不会被计为新原生执行。

`ORACLE_REPLAY.json` 是本地精确核对结果。`measurements_native_runs.json` 保留整个 native_runs 原始子对象；首版与最终版的完整原始 measurement 分别无损压缩为其 `evidence/measurements.json.gz`，旁边的 hashes 文件同时保存原始和压缩 SHA。

| 测量 | 原始字节 | gzip 字节 | gzip SHA-256 |
| --- | ---: | ---: | --- |
| 首版 | 674845 | 18350 | `c32bc10fa664a6d0d7a294956cd562fc42dd70c779018a7d3c63853099eaed5b` |
| 最终版 | 674843 | 18445 | `9fb4033e21caf1a07dd69bc85f5b4257098b6d97a274e4df0c34be6bcf3729cc` |

本地 workspace 满盘后执行环境重建，以上三个科学源码、原始 build_inputs.py 和两份完整测量均从已保留内容恢复并核对原始 SHA。恢复没有重起任何原生计算。独立重放器重新写入并运行，报告绑定其当前自身摘要；文档恢复不冒充新的实验。

## 6. 后续接线

继续接线需要实际模型产生并校准 K，保证动作/观察联合支持，处理跨步缩放和总质量、一般实数到定点误差，以及预算、refinement/Emit 和 decoder acknowledgement 的事务连接。真实多模态生成质量、端到端训练与生产延迟分别需要独立验收。
