# HCSNQ001 输入相关初态：原生接口与接线

本实现依托 `codex-rs/hepta-neuron/src/hcsn_qvi.rs` 的真实有限体积/FIFO
概率律，使用 8 个 cell，每个 cell 包含 boundary、40 个 active 格点、
8 个 refractory age 格点与 escape 质量，共 400 个存储坐标（受 8 条质量守恒约束）。
其内点自由度是 392；400 维 ambient cotangent 仍是合法的链式求导接口。
它与此前二符号 tanh body、另一研究分支的 16-state carry profile 分开。

## 范围与原有缺口

本次核对主线为 `c85ff8b89a7111f5deb37e0c42434ab78dac2026`，PR #8806 的
既有 HEAD 为 `7b55d254602617611dbc6b14a6177b693e90416f`。原始
`Model::initial_state` 只由模型参数 68..75 决定初始 boundary，再调用
B3 deposit，age/escape 为零，没有读取本次请求的特征。已有 Q24 shared
encoder 返回 cell driver，不等于这一路 HCSNQ001 初态。

新增 `HcsnQviInitialStateEncoderV1` 把五维实数特征映射到合法初态。
`Model::forward_from_state` 校验初态后复用原 step、phase observations、
moving boundary、reset、FIFO、escape ledger 与 readout；原 `forward`
仍使用原初态。输入特征只验证有限性；提取、缩放与自然模态语义由上游负责。

## 固定布局与两种初态

2400 个 f64 中，前 48 项为 `reshape(8,6)` 的 boundary affine rows，
其余 2352 项为 `reshape(8,49,6)` 的质量 affine rows。每行依次为
`[x0,x1,x2,x3,x4,bias]`；质量槽依次为 active[0..40]、age[0..8]、escape。

\[
z_c=\theta_{68+c}+W_cx+b_c,\qquad B_c=LOW+SPAN\,\sigma(z_c).
\]

| 模式 | 质量初始化 | 含义 |
|---|---|---|
| `ResetDeposit` | active=B3(B)，age=escape=0 | 原 reset 点冷启动；仅前 48 个 adapter 参数参与 |
| `FullSimplex` | 49 类 affine logits 的稳定 softmax | 完整合法 population law，不证明从冷启动可达 |

ResetDeposit 与全零 adapter 精确恢复 `model.initial_state()`，可作 identity
基线，后续 step 仍接收输入。正式冷启动比较保持 ResetDeposit；FullSimplex
的 warm population 接口资格与训练效果分开记录。质量非负、每 cell 和为一，
并由原 `State::validate()` 检查。数值溢出或非有限量被拒绝，不返回部分状态。

## 身份与训练 VJP

`encode(model,input)` 返回不可变 `HcsnQviEncodedInitialStateV1`，只有
`state()`、`identity()` 只读 getter。身份分别绑定完整原模型、adapter 模式/
参数、调用者 source digest、实际五个 feature 字和完整初态字。source digest
不得为零；上游负责其原始数据/encoder 身份，不冒称验证媒体语义。authority
始终为 `DENY_ALL`；没有生产 dispatch、owner 写入、选择或发布操作。

`pullback` 拒绝模型或 adapter 身份漂移，接收对独立 initial state 的
`HcsnQviStateCotangentV1`。该 Euclidean cotangent 可以为负。返回 2400 个
adapter 梯度、5 个 feature 梯度，以及原模型 166 项中的初态贡献，后者仅
68..75 可非零。ResetDeposit 包含 B3 及实际归一化分母的导数（含 knot）；
FullSimplex 使用 `p * (g - dot(p,g))`；二者均回传 boundary sigmoid/affine。

已有 `tools/hcsn/qvi_sensitivity_20261221/reverse.rs` 是实际全律 reverse，
但最后硬编码“初态 B3 + 原参数 68..75”。训练应在该段之前取得独立 initial
state cotangent，保留纯 dynamics/readout 梯度，再由本 adapter 加回初态
贡献一次。不能先走旧 initial deposit 链，再重复添加 adapter 链。
同一 x 同时用于初态和 held input 时，必须累加两条分支：

\[
\bar x=\bar x_{initial}+\sum_t\bar x_{step,t}.
\]

随后回传上游可学习 encoder。此接口没有冒称提供任意 terminal decoder/
逐步奖励的完整 trajectory VJP；新训练器须明确接出该部分并保留旧研究原件。

## 原生 JSON probe

`codex-rs/hepta-neuron/examples/hcsn_qvi_initial_state_probe.rs` 是有界只读
探针，从 stdin 接受最多 1 MiB 的单个 JSON：

- `model_parameters` 166 项，`encoder_parameters` 2400 项。
- `law` 为 `reset_deposit` 或 `full_simplex`；`features` 5 项。
- `inputs` 含 1–64 个五维 step 输入。
- 可选 `initial_cotangent` 400 项，按 boundary[8]、active[8×40]、age[8×8]、escape[8] 展平。

输出含初态、每步实际 state/observations/drive/target/velocity/events、最终
features/logits/质量误差与可选 adapter VJP。它调用真实 `forward_from_state`，
没有独立 phase 仿真；probe source digest 为输入 JSON 全部字节。

```bash
cargo run --locked -p codex-hepta-neuron --example hcsn_qvi_initial_state_probe < input.json > output.json
```

`make_native_probe_inputs.py` 产生八份固定无标签请求，覆盖两种初态、四组特征、
B3 knots 和 step 1/8/16；只造资格输入，不生成性能结果。NumPy 实现应以探针
实际输出作外部核对，实测回执另行保存，不由文档预先宣称通过。

## 必要测试与 CI 范围

新增测试覆盖 identity 初态/完整 forward 一致性、输入变化、实际质量律推进、
adapter/input/model 中心差分、B3 knot、常数质量 cotangent、身份漂移、
非有限量、溢出与不可变快照。没有新增依赖或修改架构边界。

读取 PR HEAD 时，architecture run 51748385552 pending，blocking-ci
51748385588 与 v8-canary 51748385519 queued；较早三组运行被取消。
主线此前失败另见既有审计，本次不改无关 workflow。原生 test/fix/fmt 与
probe 的具体执行结果以独立回执为准，不能由这些接口或文档推断 CI 全绿。
