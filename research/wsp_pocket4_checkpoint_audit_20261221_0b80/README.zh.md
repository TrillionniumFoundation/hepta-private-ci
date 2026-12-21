# Pocket4 HeptaTrader 实际训练状态与 checkpoint 核验

观察时间：2026-12-21 11:48:35–11:50:44，美国东部时间。所有观察均为本轮读取；没有启动模型前向、梯度更新或参数写入。

## 当前状态

训练守护服务存在，但观察瞬间训练 worker 为零。控制记录为 `HOLD_NEW_TRAINING_FORWARD_WINDOW`；历史累计 COMPLETED=114、FAILED=2、RUNNING=0、ADMITTED=0。当前两个阻塞为 `HOST_FULL_MEMORY_PSI_PRESSURE` 和 `TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT`。同一时点的输入段有 356 条 FAILURE、0 条 QUOTE，输入状态为 `CAPTURE_UNAVAILABLE`。

当前最后一个候选的训练截止实际为 **2026-11-04 17:15:00.959 EST**，原验证窗在次日结束。注册记录为 `NO_FORWARD_TRIAL`、future_observations=0，因此它不是一次完成的前向验证，也不是一次模型性能拒绝。新的日历可用时刻不是 worker 已获准运行，更不能证明未来数据可用。

114 个已完成 job 不能解释成 114 代连续演化。控制记录明确 `completed_jobs_are_cumulative_updates=false`；每个 job 从配置父模型开始，跨 job 重置优化器。一个 PRICE episode 最多 32 条唯一训练行、64 个 AdamW 步；辅助 ACT 阶段最多 40 条唯一行、80 个独立 AdamW 步。重复 epoch 不增加独立样本数。

## 实际权重身份

| 对象 | 本轮读到的内容 |
|---|---|
| 基础文件 | 643,835,514 bytes，实际完整流式读取并校验 |
| 基础文件 SHA-256 | `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` |
| 基础 canonical ID | `24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7` |
| 基础参数 | 321,908,995；另有一个含三个 F32 值的 temperature buffer |
| 总张量条目 | 170；169 个 F16 条目和一个 F32 temperature 条目 |
| 实际 adapter | 9,988 bytes，六个 F32 张量，2,379 个存储参数，全部有限 |
| adapter SHA-256 | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |
| 当前候选 ID | `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a` |
| 父候选 ID | `76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6` |

基础文件的完整哈希匹配 base-manifest。候选 JSON 的 219,353 bytes 被完整读取，SHA 为 `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9`，其中基础与 adapter 绑定与本轮实际字节一致。逐文件读取均检查描述符前后身份稳定；多个文件不是跨文件原子快照。

## 参数实际能改什么

| 张量 | 形状 | 存储参数数 | 作用范围 |
|---|---|---:|---|
| model.scorer.1.A | 2 × 768 | 1,536 | PRICE 第一 scorer 层输入因子 |
| model.scorer.1.B | 4 × 2 | 8 | 仅第一 scorer 层前四行 |
| model.scorer.3.A | 1 × 768 | 768 | PRICE 最后共享 scorer 的输入因子 |
| model.scorer.3.B | 1 × 1 | 1 | PRICE 最后共享 scorer 的输出因子 |
| model.act_head.2.A | 1 × 64 | 64 | ACT 末层前 64 个输入坐标 |
| model.act_head.2.B | 2 × 1 | 2 | ACT/ESCALATE 两个输出 |

2,379 是存储的 LoRA 因子参数数；3,968 是允许作用的有效矩阵坐标数，不能混用。ACT 的标签是冻结父答案正确时 ACT、错误时 ESCALATE，不是 BUY/SELL，也不是交易执行许可。

源码的相对变化约束基于完整 effective weight 与绑定父 effective weight 的差，逐层上限 0.005、全局上限 0.0025；不是对 LoRA 因子自身的范数约束。`restore_parent` 会重新绑定父 effective weight。单凭因子 L2 或完整基础模型参数数，无法反推出这个有效权重预算是否满足；本轮也没有把读取到的有限值检查升级为新训练候选准入。

读取到的 temperature buffer 是三个 1。既有 ACT 温度校准是独立运行配置/工件，不能把它与基础 safetensors 的 buffer 混为同一张量。

## 与 Hepta Neuron 的关系

Pocket4 这里是冻结大型 Laya 基础模型及上述小型 adapter。当前 HCSN/J196 研究图的 public43、mass33、bank9、48 个 tanh 隐藏单元和 4,324 个 network 参数属于另一条明确的研究执行图。其 SUBMIT 两端点、WAIT/READ/REPAIR 和 learned Belief 不能仅凭名称映射到这里的 PRICE/ACT 层。

因此，固定 HCSN 算子、残差门和全世界策略价值检验能够检验编辑方法，并不直接构成 Laya 交易收益改善。本轮没有将 HCSN 新增的 87 字残差门写入 Pocket4 模型。要迁移结果，必须先绑定实际输入/输出语义、隐藏激活、价格类别与收益、完整候选评价窗及 NDU 的质量和成本所有者。

## 核验来源与成本

本轮远程只读作业：`pocket4/1a299814185-d253-48a1` 和 `pocket4/1a29983398a-d253-48cf`，均退出 0、完整 stdout 已回收。第一次以 128 KiB 上限读取 candidate.json 被正常拒绝；第二次显式扩大该文件读取上限后完整读取，原拒绝保留。第二次完整基础文件哈希检查的进程 CPU 为 0.510218049 秒、wall 为 0.761162461 秒；这不包括整个远程工具开销或本轮研究总成本。

源码对应固定 heptatrader commit `ffec655e69c610e0c4af41c00e3565e84edeb940`：

- [resident_model.py](https://github.com/TrillionniumFoundation/heptatrader/blob/ffec655e69c610e0c4af41c00e3565e84edeb940/research/neuron_learning/laya_cell/resident_model.py)，Git blob `44d2bc3f597d44162b933adf212d2b0f705e0545`。
- [model.py](https://github.com/TrillionniumFoundation/heptatrader/blob/ffec655e69c610e0c4af41c00e3565e84edeb940/research/neuron_learning/laya_cell/model.py)，Git blob `a4a594f87f530191cb11487a26885a8178fc8845`。

原始快照、第二次完整绑定记录、9,988 B 实际 adapter 和两个只读脚本随私有证据包保存。643.8 MB 基础文件已在设备逐字哈希核验，没有为了报告再复制一份完整大模型。
