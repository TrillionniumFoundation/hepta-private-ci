# 真实受控 QVI 的联合学习与逐路线强静态对照

本文件说明新冻结协议和可执行接口，**没有预先填入真实数据结果**。原树的完整梯度资格与 lazy 资格见 `RESULTS_ZH.md`、`LAZY_RESULTS_ZH.md`。本次进一步检验：把完整最终策略的 root CE 直接反传，是否优于各条静态路线分别针对自身目标训练。它保持原 38 单位 profile，不采用后续独立研究的 all-eight boundary readout。

## 学习对象与对照

每个 seed 有八个从同一 teacher 和同 seed 参数初始化的模型：一个联合随机策略模型，以及 Emit、A、B、AA、AB、BA、BB 七个静态路线模型。两个 seed 为 17、71，共 16 次独立训练。全部模型使用原 512 个 model_fit 输入、240 次 full-batch Adam 更新。原 critic_fit 512 行不转作额外训练数据；validation 仍为既定 256 行，confirmation 不由这些入口推理或评分。

联合模型使用已资格的 `controlled_adjoint.loss_and_grad`，包括 actor categorical score、actor 对真实状态/held input 的反馈、各 child 对 parent 状态累加、累计 readout 与一次初态链。静态模型由 `static_training.py` 执行自己的真实固定路线，并对原 QVI trajectory 调用一次完整 pullback，再调用一次 initial pullback。其目标是

\[
L_{\mathrm{static}}(\theta)
=\frac1\eta\log\frac1N\sum_i\sum_k
p_\theta(k\mid s_i^{a})e^{-\eta R_{ik}^{a}},\qquad \eta=4.
\]

静态费用为 `3+16*路线长度`，没有 actor 求值或 actor 梯度。连续训练图像与实际 categorical token 共同进入 reward 后再取指数；没有把 token 正确概率直接当确定 token payoff，也没有先分别求两个模态的 CE 后相加。

每个模型保存 885 个数，但这不是 885 个独立可训练自由度。固定 mask、softmax、重复 readout 和固定坐标都有约束。优化器固定原 teacher 的 `body[68:76]`，只训练 adapter bias，避免旧两块初态 bias 的重复 Adam 更新。完整数学 VJP 仍返回 base bias 导数以供资格；优化时先将这八个导数置零，再计算 trainable-gradient norm。其余参数逐坐标投影到 `[-16,16]`。该受限 box family 没有被宣称与旧两个 bias 各自受限的族完全相同。

## 120+120 是续接，不是两次训练

`training_checkpoint.py` 将以下内容保存在不含 pickle 的 NPZ 中：

- `parameter__*`、`adam_m__*`、`adam_v__*`：九个参数块的全部 F64 数组。
- `global_step`、`base_initial`、`observed_fit_mean`：优化器时间、固定初态 bias 和原 model_fit normalizer。
- `identity_json`：arm、seed、输入 archive、teacher、全部科学源和协议的 SHA256。
- `history_json`：从第一步开始的完整数值历史；墙钟另记，不参与学习更新。
- `provenance_json`：分段身份及第一段 checkpoint 的确切 SHA；累计 optimizer 时间另存。

第一段只运行 global step 1–120。第二段要求 step 恰为 120、前段 checkpoint 字节 hash 匹配、所有运行身份及 normalizer 相同，随后运行 121–240。第二段不重新初始化参数、moment、随机 seed 或 split。Adam bias correction 使用恢复后的全局 step；每步的 box projection、固定坐标和 norm cap 都保持同一顺序。

新资格在三个合成上下文上，对 joint 和 static_AB 各比较一次连续 240 更新与独立的 120→保存→加载→120，要求参数、m/v、固定初态、global step 和完整 canonical 数值历史一致。还保留故意清零 m/v 的负对照和错误 source/checkpoint 身份拒绝。这里的合成优化只用于检验真实的第 120 步续接边界，不作为 handwriting 效果。

## 58 个候选与实际输出

每个 seed 在 validation 上固定比较 58 个候选：联合模型的七条 static bypass、sampled actor、greedy actor；再加七个静态训练模型各自的七条静态路线。所有 56 个静态候选都保留，跨路线静态候选不被省略。只有同一个全局 candidate 可被采纳，没有按单个样本的标签免费选路线。

`evaluate_controlled_study.py` 对每个 static 和 greedy 候选实际执行 lazy 路线，再对输出的十个 token 原子精确求和。sampled actor 以完整 `7 paths × 10 tokens` 联合律计算目标，不让抽样噪声决定 winner。额外一次冻结 uniform 的 sampled lazy rollout 仅核对执行叶/概率/u8 输出及实耗，不用于评分或选择。

每个实际终端图像都经过 8×8 mode-L PNG 编码、再解码，评分使用解码后的 uint8 像素。图像与 token 仍在同一原子 reward 中合成。NPZ 保存所有原子概率、净 reward、conditional moment、图像和 PNG SHA；ZIP 保存原始 PNG。root CE、mean conditional CE、期望净 reward、正确 token 概率、图像 MSE、工作和 controller 次数分别报告。

选择顺序为：root CE 最大；精确同值时 mean work 最小；再同值时取预定 index 最小。最佳静态 baseline 也是从这同一 validation 的 56 项中选出的。因此 baseline 包含性只保证**该 validation 上的经验差非负**，没有自动的总体改进或独立 held-out 保证。协议承认原 benchmark 与早期 profile 的 validation 信息此前已经使用。

## 运行接口与资源证据

先在新进程设置 `OPENBLAS_NUM_THREADS=OMP_NUM_THREADS=MKL_NUM_THREADS=1`，再启动 Python。依赖为 NumPy、Pillow 和标准库。原 QVI 文件仍由 `physics.py` 检查精确 SHA。

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python verify_controlled_training.py --teacher teacher.hcsnq --output synthetic_gate
```

三个通过且源身份一致的资格收据是训练入口的强制前提。训练命令的公共参数为 `--arm`、`--seed`、`--inputs`、`--teacher`、`--core-receipt`、`--lazy-receipt`、`--training-receipt`、`--output`。第一段加 `--segment 1`；第二段加 `--segment 2 --resume FIRST/checkpoint.npz --resume-sha256 ORIGINAL_SHA`。每段的输出目录必须是新的。

每个 seed 的 checkpoint manifest 使用 schema `hepta.controlled-qvi.checkpoint-set.v1`，字段 `seed` 和按协议顺序排列的八个 `models`。每个 model 为 `{arm,path,sha256,segment_summaries:[{path,sha256},{path,sha256}]}`；路径相对 manifest，两个 summary 必须有完整 120→240 继承关系。验证入口为：

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python evaluate_controlled_study.py --checkpoints checkpoints.json --inputs frozen_inputs.npz --seed 17 --output validation_seed17
```

完整 16 次训练的 QVI 工作为 62,914,560 tick-examples；这包括七倍静态对照训练，不能只报联合模型的成本。每段保存 optimizer 时间、实际 segment wall、累积训练样本与 tick 数；selector 汇总全部模型的这类证据，并另记全候选执行、精确全树、PNG 和选择时间。云资源排队、租约和传输继续由外层 runtime receipt 记录。抽象推理 tariff 没有被冒称为实测 FLOPs 或墙钟节省。

单段资源上限不允许把 240 更新悄改成更少更新。失败或未完成段保留原始输出，不当作完整 run；修订源码必须重新固定身份。后续独立确认应在全部候选和 selection 冻结后，完整报告所有候选且不再重选。

## 解释边界

depth0 的 `(upper4, upper4)` 对 head 只提供四个独立 boundary 坐标。原 direct baseline 的八维 hidden 在五维 encoder 上可以达到 rank 5；参数数相近不能消除这个结构差异。新的逐路线训练主要诊断 uniform-exit 训练目标与最终策略的错配，不能独自把容量差距归因于 NDU 优劣。原 direct 结果及其成本应继续作为参考负面证据。all-eight boundary 的独立后续 profile 不属于本次冻结实验。

本轮不覆盖旧 71 单位 profile 的全部 64-tick 策略，不证明通用全模态大模型、连续极限新定理、总体全局最优、HIA 加速或所有 blocker 已闭合。
