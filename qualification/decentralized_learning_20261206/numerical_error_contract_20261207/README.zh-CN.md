# HCSN 数值误差合同：证明、精确接收器与可回放证据

基线：`2f5f76f7d1acc38b8ebd408b25da8241c8e51673`。本目录仅新增独立研究证据，没有改动已有训练器、候选模型、稳定性结论或验收门槛。

## 本次闭合的范围

已经把“FP32 会漂移，需要误差界”具体化为包含质量漂移的有限时域递推、Thomas/逃逸/reset 联合后验残差界、以及能够消费原始 binary32 状态字节的独立检查器。证明见 [hcsn_review.md](hcsn_review.md)，最终实跑记录见 [results_attempt_04/RUN.json](results_attempt_04/RUN.json)。

没有发现被审查的实数 HCSN 推导存在代数错误。既有证明已经区分实数参考与 FP32、相同消息调度与不同路径、有限搜索失败与数学不可能。这里补充数值实现与消息陈旧度必须满足的合同，不把原文没有宣称的结论当成原文错误。

## 实际结果

| 检查 | 确定性结果 | 解释 |
|---|---:|---|
| 固定表 age0 → reset 消息恒等式 | 通过 | 原始 binary32 表按精确有理数解码 |
| Thomas/逃逸/reset 后验界 | 1,848 / 1,848 通过 | 8 个 rate fixture × 3 个 dt × 77 个状态 |
| 独立 trace 接收器对照 | 每个上述案例通过 | 与独立精确 Gauss-Jordan 参考核对 |
| 非零精确质量漂移 | 1,375 个案例 | 实数质量恒等式不能直接赋予舍入后的实现 |
| 仅计算 active solve residual 的界被击穿 | 492 个案例 | 必须纳入 reset、age shift 与 escape 缺陷 |
| 带质量项的消息不等式 | 729 / 729 通过 | 258 个取等；有限网格不是普遍证明 |
| 精确 binary32 舍入边界 | 7 / 7 通过 | 含 ties-to-even、负值、subnormal |
| 原生 struct.pack 舍入对照 | 524 / 524 通过 | 输入是 binary64 可精确表达的 dyadic，避免双重舍入混淆 |

最终一次实跑：2026-12-07 01:08:19–01:08:20 UTC，即纽约时间 2026-12-06 20:08:19–20:08:20。三个命令均 exit 0、stderr 为空。精确残差检查耗时约 1.325 秒；这只是该证明检查器的耗时，没有测量训练加速。完整 case 记录按固定顺序生成，其 SHA256 为 `24ae0da1075b9c6c8dfee8d3f8194962fc76279d7f4ca3344b6f9ba55df0f9aa`，可通过重放重算。

上述 rate fixtures 是声明的非负有理数，包含零率和跨度较大的率；三个 dt 中一个来自固定物理表。有限案例使用三个 active state 和两个 age state，另有单 active state 的反例。它们验证合同实现，没有运行固定 26-state HCSN 的 Bernoulli/expm1/tanh 路径，也没有 native 网络 forward、拟合、任务样本或模型效用分数。重复回放不增加独立案例数。

## 可直接使用的 trace 接收器

```bash
python3 verify_trace.py TRACE_RESET_FIXTURE.json
```

输入固定结构为 `hepta.hcsn.step-arithmetic-trace.v1`。它包含：正的精确时间步、非负精确 reference up/down rates、末端 up rate 为零、精确归一化 reset，以及输入状态、实际 active 解和实际输出的 binary32 小端字节。无需重新执行模型，也无需求逆。`verify_trace.py` 用线性数量的向量算术操作计算完整后验界；大整数运算的位复杂度另外取决于系数长度。

输出 `eta_verified` 证明的是：给定这些系数时，实际输出到实数参考 `A_ref(input)` 的 half-L1 距离不超过 eta。声明的系数和字节不自动具有真实执行来源，因此收据明确输出：

- `reference_rate_matches_original_nonlinear_model_proved=false`。
- `trace_origin_authenticated=false`。
- `drive_error_nu_certified=false`。

这些字段防止把“自己提供的 rate bits 可以解释自己的输出”误写成对原始连续模型、执行来源或完整驱动路径的证明。接入原生实现时，需要捕获未改变运算顺序的中间解、drive 与输入/输出字节，绑定代码/模型/表/运行环境，并给出连续 rates 与完整 raw/tanh 路径的严格包络。此接口尚不提供这些包络。

## 两个最小反例

**只看 active solve 会漏掉 reset 舍入。** `TRACE_RESET_FIXTURE.json` 的输入是精确概率向量，active solve residual 为零。reset 相加后的 half-L1 缺陷却为 `1/268435456`，质量减少 `1/134217728`。完整界精确取等。这个三 active state、零率的标量模拟反例用于检查通用公式，不声称它是固定物理 HCSN 的一次原生运行。

**消息常数项会看见质量漂移。** 对 `c=(7,7,7)`，oscillation 为零；若 `x-y=(2^-23,0,0)`，消息误差为 `7/8388608`。把错误的零质量前提套到 FP32 状态会给出零界；修正项 `|mid(c)| |mass(x-y)|` 恰好等于真实误差。

另有 age-shift/escape 两种明确标注为人工注入的故障，以及绑定错误 reference rate 的反例。这些是接收器边界测试，不能误报成原生模型中已经观测到的故障。

## 固定表的一 tick 陈旧度反例

固定模型的 full-simplex 状态 `e_age0` 在任意 drive 下转到 reset。精确消息差为：

```
(671088653/67108864, -52912877/67108864, -74437231/134217728)
```

第一坐标约为 10。这证明“一 tick 过期”本身不保证小消息误差；age/reset 是离散状态迁移，不能仅用 drive 导数常数替代时间变化界。此状态属于完整 simplex，但没有证明它从默认初始化可达。既有文档没有断言被该反例推翻的陈旧度界。

## 重放全部检查

```bash
python3 replay.py --out replay_local_01
```

`--out` 必须是尚不存在的目录，防止覆盖旧日志。仅使用 Python 标准库，无网络、无模型依赖。每次保存原始 stdout、stderr、exit code、纳秒计时、解释器/平台和输入源文件 SHA256。`results_attempt_04` 对应当前最终代码。

`results_attempt_01` 为首次记录的两项检查；`02` 加入独立 trace 接收器；`03` 收紧有理字符串解析；`04` 在所有案例中交叉检查接收器。所有记录保留，没有把回放次数当成新研究样本。此前只输出到工具的 age/reset 单项运行通过；随后一次尝试保存日志遇到 ENOSPC，因此这里重新运行并保存了日志，没有把新日志冒充为此前丢失的日志。原 review、checker 和 TABLES 文件均保留可读，本次没有重建它们；新增的残差检查器和接收器是本次编写的代码。

## 来源与剩余义务

`TABLES.json` 是下述既有导出文件的逐字节副本，SHA256 `536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79`。导出文件自身已经注明它来自 pinned source/runtime 的重新构造，不是旧进程遗留内存字节。本目录保留该声明。

- [被审查的研究 head](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2f5f76f7d1acc38b8ebd408b25da8241c8e51673)
- [固定 TABLES 来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2f5f76f7d1acc38b8ebd408b25da8241c8e51673/qualification/decentralized_learning_20261206/hcsn_interval_gain/export-attempt-01/TABLES.json)
- [原始 FP32 backend.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/951e6f06b6b5a0595a3714df7767426f8e71c546/qualification/hcsn_continuation_20261205/dynamic_network/deployment_precision/backend.py)
- [既有有限时域证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2f5f76f7d1acc38b8ebd408b25da8241c8e51673/qualification/decentralized_learning_20261206/hcsn_signed_self_certificate/HCSN_SIGNED_STRUCTURE_AND_FINITE_HORIZON.zh-CN.md)

本次闭合的是数学误差接口和其精确接收器，不是全项目稳定性、训练速度、原生浮点执行或 foundation model 能力。剩余的实际集成义务是：原生中间量捕获与身份绑定，连续 rate/drive 的严格误差包络，消息年龄及实际时间变化预算，最终时域预算和冻结任务 margin 的对照。有限时域界允许没有全局严格收缩证明时继续受控实验，但不能把有限时域界写成长期稳定性结论。
