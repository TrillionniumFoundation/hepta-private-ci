# Encoder 初值桥接：已完成的无训练资格

本目录已把真实 digits 双输出模型的 encoder、固定上界 PhaseNetwork 和数字 token／图像读出接成一条可微链。已通过的是这条链的执行语义、数值梯度和初值范围资格；本回执没有优化器更新，没有 validation／test 评分，也不构成训练收益证据。

## 固定来源与运算范围

`SOURCE_MANIFEST.json` 固定 main `17568f4011b1947a3731dbc764689244b6ef0ac5` 的三份原文件。`source_loader.py` 对每份文件的长度和 SHA-256 进行检查，然后加载原样的 `FixedUpperModel`、`PhaseCell` 和 `PhaseNetwork`。引用源没有修改。

`bridge.py` 使用原 checkpoint 的 128→32→16 tanh encoder 和 16→10、16→64 两个头。全链按 binary64 计算。初值映射为 `s0 = -0.2 + 0.1 * reshape(h,[2,4,2])`；读出前执行反变换。两个四细胞层共有 16 个状态坐标。外部输入固定为零，`U_0` 的四个系数固定为零。可训练动力学参数只包含 `bias_0`、`U_1`、`bias_1`，共 24 个。

每个宏步按层顺序执行，上层保持本宏步下层端点的 margin 作为输入。它是原源定义的 sample-and-hold RK4 离散系统，不能称为同时多层 ODE 的精确解。`dt=0.1`、每宏步两个 RK4 子步、固定四宏步。物理参数、边界、上界和风险权重固定；本桥没有 reset、refractory age 或 renewal law。

两层终端 cotangent 均由读出梯度除以 `0.1` 得到。`pullback(...).initial` 的全部 16 个坐标再乘 `0.1`，回传至 encoder。`pullback(...).inputs` 在本配置中恒为零，不能替代这条初值梯度链。

## 资格协议与实际结果

`QUALIFICATION_PROTOCOL.json` 在执行前固定了映射、数据成员、检查范围和误差门限，SHA-256 为 `92d99a9dfdfe254b6fecdc7b28347960b85ecff4fc506b7f6bc3c6adf3f87996`。执行器为 `qualify_bridge.py`。完整回执是 `evidence/qualification.json`，SHA-256 为 `f13c4f850db1dbc95ae8e720c5da76d4e4816b4bbde790d107806e76e6a4ecf0`。

输入来自已封存 ZIP `fb65bafe5905fddebe487cb5bf810bef3347a7f9381cd57ebefc4b0bec7f6264`。执行只读取 train 的 1078 行、三份原 checkpoint 和冻结 NumPy draft 源。三个 generator seed 为 1103、2207、3301。每个被读成员的字节长度与哈希都保留在回执中。

| 检查 | 实际覆盖 | 最大误差／结果 |
|---|---|---:|
| 零步与直接 binary64 draft 等价 | 三 seed 各 1078 行，latent、概率和图像 | `5.551115123125783e-16` |
| 零步与原 binary32 draft 比较 | 同上 | `5.930541425724911e-7` |
| 初值与动力学坐标 VJP | 每 seed 全部 16 初值坐标与 24 body 坐标，共 120 项中心差分 | scaled `1.0100260905421266e-10` |
| 真实联合 G 端到端方向导数 | 每 seed 8 个 encoder/head 参数块、3 个 body 块与 observed-input 像素方向，共 36 项 | scaled `5.8545418513134e-11` |
| 四宏步拆为 2+2 的全部状态 | 三 seed，原状态顺序 | bitwise 相同 |
| 2+2 分段 adjoint 的初值、参数、输入 | 三 seed | `5.551115123125783e-17` |
| 联合目标通向 encoder、body、head 的梯度 | 三 seed，首两行 train | 各组 L2 范数均严格非零 |

scaled error 定义为 `abs(a-b)/max(1,abs(a),abs(b))`。有限差分核的是这份实际执行的离散运算，不是精确连续流。零步只声明数值等价；中心缩放和反变换的浮点加减不要求 bitwise 恒等。以上误差均在预定门限内，没有扩大门限或按结果重选输入。

原始验收器中名为 `all_channels_interior_slopes` 的布尔项检查“两斜率不同时为零”；本次完整范围记录还分别确认了 Call 斜率严格为正、Risk 斜率严格为负。该命名不能替代一般情况下的逐通道检查。

## 初值缩放是否需要改变

三份 checkpoint 的全部 1078 个 train hidden state 经固定映射后，共有 25,872 个初始 `x` 坐标：

| 字段 | 全三 seed 范围 |
|---|---:|
| 初始 `x` | `[-0.2999803199198778, -0.10002171364926103]` |
| 原场的内部区间 | `(-0.5, 1.75)` |
| Call 斜率 | `[0.13599510435481268, 0.24855308415046087]` |
| Risk 斜率 | `[-0.0732019248773255, -0.04837578886411513]` |
| 落入常数延拓的初值数 | `0 / 25872` |

因此保持先验选定的中心 `-0.2` 与缩放 `0.1`。这项决定未使用 validation／test 效益。初始映射落在内部不代表后续所有训练轨迹永远处于内部；正式 runner 会记录 validation 和最终评价的端点、RK4 stage 范围与延拓计数。

初始 `bias_1` 抵消了 `U_1` 对中心输入的贡献，只保证初始化时的中心平衡。后续独立训练 bias 和 coupling 后，原中心不必仍是平衡点，更不保证保留某个 Hopf 或振荡性质。参数投影盒本身不能保证任意 RK4 步长稳定。本目录 [DISCRETE_STATE_BOUND_ZH.md](DISCRETE_STATE_BOUND_ZH.md) 另对当前固定步长、固定物理系数和参数盒给出了实数算术的离散状态有界充分条件；它没有把状态有界扩展成非线性增量收缩、梯度稳定、内区不变或浮点舍入误差界。

## 直接 MLP 对照与训练前成本 pilot

`train_three_arm.py` 的 plain arm 直接执行 batched encoder、两个头及其解析梯度；它没有逐样本 PhaseNetwork trace。零步 PhaseNetwork 只用于资格比较。`evidence/plain_qualification_final.json` 在前两行 train 上核过全部八个权重块的方向导数，最大 scaled error 为 `3.5725502417482957e-12`；直接输出与零步桥接的最大差为 `4.440892098500626e-16`。该最终候选回执绑定 trainer SHA-256 `94ee4b2b25e81097a5e1ab69edc9a2a23ba4f1b0eb6dcbd8bbd5f20946d1009f`；前期 `plain_qualification.json` 也保留，后续变更仅增加了计时分列、逐 checkpoint 回执和来源／时限检查，没有更换梯度公式。

`pilot_train_cost.py` 对首 16 行 train 固定重复三次，没有更新模型或读取 held-out 数据。本机单线程记录在 `evidence/local_train_cost_pilot.json`，SHA-256 为 `1c459123aa0ef8fc54ada32a461b637f876a28747063d76a9758bd53aa77a758`：

- 每行 forward 的中位数约 `4.728 ms`。
- 每行 forward+backward 的中位数约 `6.536 ms`。
- 暂拟四 epoch、三 seed、两个 HCSN arm 的训练约 `169.1 s`；五次全 validation 约 `50.9 s`；选中模型的 train+test 评价约 `40.8 s`。

这些只是本机估计，未包括优化器、序列化和冷启动，不是 Colab 时长保证。正式 epoch 数与工作负载 cap 要在实际 Colab train-only pilot 后冻结。`TRAINING_PROTOCOL_DRAFT.json` 尚为 draft 时，正式 runner 会拒绝训练。

K=4 每行前向登记 `5872` dense MAC，其中原 encoder/head 为 `5792`，phase affine 驱动为 `80`。同时真实执行 `256` 个细胞 RHS、`288` 次 channel 调用与 `64` 个 RK4 cell 子步。它们单独记录，不能把额外的标量场运算全部当成旧 MAC 价格已覆盖。fixed-body arm 虽然不更新 body，仍计算原 adjoint 的 body 梯度并计入实耗。

## 复跑

需要 NumPy、SciPy 和 mpmath。将 `SOURCE_MANIFEST.json` 所列的三个精确 Git 文件原样放在同一 reference root 下，保持各自 `fixed_upper_*` 子目录。可从仓库中的固定 commit 用 `git show <source_ref>:<git_path>` 导出；加载器会再次逐文件校验。

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
python research/ndu_hcsn_bridge_20261223/qualify_bridge.py \
  --archive research/ndu_continuation_20261223/evidence/confirmation/confirmation_results.zip \
  --reference-root /tmp/hepta_phase_reference \
  --output /tmp/hepta_bridge_qualification.json
```

输出路径须不存在，以保留先前回执。正式三臂训练另由冻结后的协议执行；当前资格不能关闭训练收益、动态资源控制或全模态生成的剩余问题。
