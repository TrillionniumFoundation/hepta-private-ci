# HCSN 完整隐状态共享接口与数值资格

本模块为已训练 checkpoint 增加完整隐状态端口。它不改冻结的六个训练源文件，也不修改已验证的 `checkpoint_runtime.py` v1。当前实际 checkpoint 仍是输入 8 维、drive 4 维、prediction 4 维、value 1 维的领域模型；完整 hidden 的可访问性不构成通用语义能力、11 个角色已训练或全局 RSI 稳定性的证据。

## 接口与端口

`shared_latent_runtime.py` 提供两个入口：

- `SharedLatentSession(model, binding, transform='raw_hidden_v1')` 接受既有 `EventEnvelope`、`FeatureBinding`、Q24 输入及 cell ID 集合，在一次模型前向后共享完整最终 hidden。
- `CheckpointLatentRuntime(path, transform='raw_hidden_v1', device='cpu', generation=1, expected_sha256=...)` 复用 v1 checkpoint 的数据、归一化、参数、源文件、时钟校验及 Value 反归一化。其 `step(...)` 参数与 v1 相同。

已有经过验证且尚未被修改的精确 `CheckpointRuntime` 实例也可通过 `CheckpointLatentRuntime.from_verified_runtime(runtime, transform=...)` 转换。转换与 `new_session()` 共享固定权重，但新建冷状态，不继承另一条事件流的状态或时间原点。

| 端口 | 当前输出 | 契约 |
|---|---|---|
| `shared_features_q24` | 完整 hidden，0.1B 为 1024 维，0.5B 为 2048 维，1B 为 2560 维 | `shared_encoder_v1` 上限 4096；不截取坐标，不隐式投影 |
| `representation.drive` / `representation.prediction` | 各 4 维 | 独立保留 legacy CellRepresentation 的各端口 ≤256 约束 |
| `value` | 训练域允许时输出反归一化 USD | 仅历史 IB PAPER selected-behavior Value；无已选择行为或无有效标签时不输出 Value 估计 |
| `decision` | `abstain` | action/uncertainty 未训练；action proposal、uncertainty、confidence 均为空，校准状态 unavailable |

11 个计算角色与七个 cell family 是两个轴。这里为未来角色提供共享输入，并没有生成对应的训练标签或新角色能力。cell ID 只是调用内绑定，不能充当 owner 身份证明；返回仍为 `advisory_only`，不生成 native owner receipt、签名或授权。

## 两个显式导出 profile

`raw_hidden_v1` 对完整 hidden 不施加数值变换，逐坐标进行 Q24 nearest-even 量化；任何非有限值或范围超出 ±8 都拒绝整次事件，不静默截断。模型残差坐标没有全局 ±8 定理，本次样本通过不能替代未来输入的范围检查。

`tanh_unit_v1` 对完整 hidden 的 float64 host 数值逐坐标执行 Python `math.tanh`，然后进行同样的 Q24 量化。它有独立的 profile、输出 schema 和 encoder digest，明确记录 Python 版本、变换和单位。该变换不是新训练结果，不证明模型质量更好。未来每个角色头必须在选定的同一导出表示及精确执行 profile 上训练和验证；不能把 raw latent 上的头直接宣称为 tanh 表示上的合格头。

两种端口都绑定实际 checkpoint 张量摘要、源文件摘要、训练集归一化、输入字段与单位、目标定义、generation 和执行 profile。完整隐状态模块在该绑定基础上再加入自身源文件及导出 profile。哈希用于绑定字节，并不单独认证外部输入来源或 owner。

## 一次共享前向与失败回滚

每个事件先检查 generation、输入 schema、source frontier、逻辑顺序、单调时钟、deadline、输入范围及 1..4096 个唯一 cell ID；通过后仅执行一次 HCSN 前向。各 cell 取得同一不可变 Q24 元组。forward hook 的实际调用计数用于验证这一点，不能以 cell 数量推断前向数。

状态在全部导出检查成功后提交。前向接收私有旧状态副本，因此下游调用即使原地改动输入状态后报错，也不会改坏已提交状态。完整 latent 成功但 legacy prediction 越界时，外层事务仍回滚状态与时钟。普通参数替换或原地修改会使已绑定 generation 拒绝后续调用；调用者需加载新 artifact 并建立新 generation。这些 Python 进程内防误用检查不替代受信任执行环境或生产 owner 的 admission 机制。

时序继续遵循 v1 的原始 quote observation timestamp、真实 interval/age 和独立执行时钟契约。本模块不改变 core 的每事件衰减，也不增加长期记忆。长期 MemoryRead、MemoryWrite、版本化检索、credit/outcome 关联仍需要独立角色数据与协议验证。

## 实际资格结果

原始机器报告位于 `../../../research/hcsn_rsi_stem_20261227/shared_latent_cpu_qualification.json` 与 `../../../research/hcsn_rsi_stem_20261227/shared_latent_gpu_qualification.json`。实际 GPU job 为 `1a2b731e12c-d253-3d2b0`，权威终态 succeeded、exit code 0，未进行任何训练更新。

| 检查 | CPU helper 资格 | 真实 0.1B checkpoint GPU 资格 |
|---|---:|---:|
| 参数数 | 2,473，仅用于契约验证 | 100,780,041 |
| 完整 hidden 宽度 | 16 | 1024 |
| 实际训练 checkpoint 步数 | helper fixture | 64 |
| 数据使用 | 实际历史数据的 1 个 TRAIN 窗口前 8 个事件 | v3 的 1 个 TRAIN 窗口前 8 个事件 |
| 两个导出 profile 接受数 | 各 8/8 | 各 8/8 |
| raw hidden 绝对最大值 | 2.2424025535583496 | 1.953125 |
| raw 导出量化最大误差 | 2.9802322387695312e-08 | 0 |
| tanh 导出量化最大误差 | 2.9762419970279057e-08 | 2.9782302957137574e-08 |
| 流式与完整 8 事件序列 hidden 最大差 | 1.7881393432617188e-07 | 0.013671875 |
| 事务及固定权重检查 | passed | passed |

GPU 使用 checkpoint SHA256 `dd205c966124e7262e07ac11529d6969df2bf59f2a5c02edc64e6563b70507fa`，训练数据 SHA256 `d8acf5400b739f02de7d0723c6771e24d84d7e203ad5c9b8cea771ed71cb2293`。GPU 报告 SHA256 为 `897313fc162ef8007c3b44adac1a467dda0a586406b9b9e7db113960e379e614`。资格结束后重新计算了 checkpoint 文件哈希，文件保持不变。

实际 GPU profile 为 batch=1、chunk=1、parallel scan、BF16 权重与 FP32 状态，Torch 2.13.0+rocm7.14.0。此次测得的流式/整段差异为 0.013671875，明显大于 Q24 的单个量化单位；因此**不保证不同 chunk、scan、dtype、设备或版本间逐位等价**。profile 不能在已绑定会话内改变。上述单窗口检查是数值与接口 smoke，不是速度基准、跨域质量评估、全输入范围证明或 0.5B/1B latent GPU 验收。

资格还覆盖：多 cell 共享同一元组、冷会话只共享权重、错误 generation/重复 cell/输入越界的事前拒绝、raw hidden 越界拒绝、legacy prediction 导出失败的事后回滚、故障消费者原地修改状态后的回滚、普通权重变动后的拒绝。最后一项仅故意修改一次进程内临时权重以验证防误用，位于所有数值测量之后，不写 checkpoint。

## 重现命令

在包含本目录的授权主机上，用兼容 Torch 的 Python 执行。`--expected-sha256` 固定 artifact，`--max-windows` 和 `--max-events` 只选择 TRAIN；资格器不拟合、不选 checkpoint、不读 test 评估结果。

```bash
python qualify_shared_latent_runtime.py \
  --checkpoint /home/alex/hcsn_stem49878/runs/0p1b_all_seed49878_v1/last.pt \
  --expected-sha256 dd205c966124e7262e07ac11529d6969df2bf59f2a5c02edc64e6563b70507fa \
  --dataset /home/alex/hcsn_stem49878/data/stem_observed_combined_v3.npz \
  --device cuda --generation 1 --max-windows 1 --max-events 8 \
  --output shared_latent_qualification.json
```

CPU helper checkpoint 需额外显式传入 `--allow-qualification-checkpoint`；该开关不得用来把 tiny 模型称为目标规模。原始 v1 的训练、严格 resume 与显式 `--test` 规则保持不变。新 residual schema 有独立 decoder 和 qualification；本接口不默认兼容或改写该 artifact。

## 交付边界

本次关闭的是“完整已训练 hidden 无法通过共享端口供角色复用”的接口缺口。仍需以真实数据完成对应角色训练、单位及效果校准、长期记忆协议、生产 owner 接入，以及每个实际部署 profile 的数值与质量验收。以上条件没有因 hidden 端口可用而自动完成。
