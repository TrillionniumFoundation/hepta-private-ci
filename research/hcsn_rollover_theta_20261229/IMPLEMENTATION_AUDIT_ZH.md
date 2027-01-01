# HCSN 现有实现审计与长时间间隔数值修复

日期：2026-12-29，America/New_York。固定主干：`TrillionniumFoundation/hepta-private-ci@26b5b860643ba82f8ce475b364257d4a92e355b2`。

本文件保留该固定版本的专项审阅；审计期间主干已经推进。当前 typed/mixed Cell 集成见 [LATEST_CELL_DELTA_ZH.md](LATEST_CELL_DELTA_ZH.md)，PFT/HIA 浮点 profile 增量见 [LATEST_PFT_HIA_ADDENDUM_ZH.md](LATEST_PFT_HIA_ADDENDUM_ZH.md)。它们更新相应工程现状，不改变本文引用历史实验的执行身份。

## 1. 审计结论

本题的核心想法已有大量研究与可执行实现。当前可把研究分成原 He–Xiong 金融解析核、连续恢复或 renewal 单元、自由边界概率传输/相位系统、原生消费者及权重编辑四条链。它们是不同模型或执行身份，不能把一条链的局部保证合并成“完整 HCSN foundation model 已完成”。

本轮核对了固定 SHA 下的相关目录与 21 份完整源码/研究原文，逐个按 Git blob 身份校验后保存，清单见 `HCSN_AUDITED_SOURCES.json`。这份专项结论不替代全仓其他模块的语义审计，也不把旧研究中已执行的实验重新计为本轮新实验。

已有 20261228 rollover review 已经解释 equity smooth fit 与 risk-channel 区别、静态边界与输入消息区别、动边界附加漂移、事件时间与 saltation、两状态 renewal 的不变域、BP/编辑的边界，并保存原 He–Xiong 边界数值参考和 HAR 七臂实验。直接重复这些工作或另写一个 reduced perpetual-put 模型不会自动推进现存主模型。

本轮新增发现是上游 renewal 精确区间公式在**长但有限的正时间间隔**上出现非有限数值。这个问题直接影响用户提出的不规则连续时间神经元。给出的最小修复保持原动力学和参数布局，改用较慢衰减缩放，并屏蔽未选 Taylor 分支的极端输入。

## 2. 当前源码与证据层次

| 模型或执行层 | 固定主干实际存在的内容 | 不能由该内容推出的结论 |
| --- | --- | --- |
| 原金融核 | `tools/hcsn/calibrated_operator_r11_20261031`、`native_financial_r20_20261101`、`rollover_oracle_20261228` | 不包含重复 reset、恢复期或神经网络训练目标 |
| 原边界独立参考 | `cashflow_oracle.py` 从有界非负现金流积分计算边界，声明有限参数域与后验误差准入 | 不是整个连续参数盒的严格区间误差证明；没有普遍最优停止验证 |
| 当前共享干细胞 | `direct_stem_20261227/upstream/model.py`：input-conditioned phase-type renewal，保存 `(b, ready)` | `b` 是归一化神经读出状态，不是原金融最优破产边界 |
| 关联扫描 | `linear_work_scan_20261228/scan.py`：O(T) work 的三角仿射扫描与一阶手写伴随；`second_order.py`：独立二阶执行方式 | 系数若依赖同层前一状态，现有 affine scan 不再适用；手写 VJP 仍是反向传播 |
| 自治相位恢复 | `oscillatory_continuation_20261228`：条件性 Poincaré 返回、事件校正、闭周期导数和相位伴随 | 仍使用数值 ODE 积分；不是原金融模型自动具备的闭式周期，也不是全网稳定性证明 |
| 原生 Rust | `hcsn_qvi.rs` 有独立 166 参数 CPU QVI 概率传输模型；`hcsn_pen_phase.rs` 有 24 单元 PenDigits 序列推理；`hcsn_shadow_readout.rs` 有固定七维特征 ridge 消费 | 三个 schema、状态和执行合同不同，不能混同大事件 stem 的普通 Agentd 闭环 |
| 大事件 stem | 保存研究中有 0.1B/0.5B/1B 参数分配、前向消费者、局部 head 编辑与轨迹 | 参数分配、DCT 初始化和合成数值探针不等于同规模多模态语义能力 |

表内实际源码以固定提交中的 [model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/tools/hcsn/direct_stem_20261227/upstream/model.py)、[scan.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/tools/hcsn/linear_work_scan_20261228/scan.py)、[second_order.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/tools/hcsn/linear_work_scan_20261228/second_order.py)、[cashflow_oracle.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/tools/hcsn/rollover_oracle_20261228/cashflow_oracle.py)和三个 Rust 文件为依据。

### 现有保存证据，不计成本轮新执行

- 原边界独立参考记录 401 个 profiles：399 接受、2 个共同拒绝；54 项参数导数对照；同一冻结源码在 Colab CPU 复现。
- cash-flow v2 参考记录 413 个 profiles：411 接受、2 个预期拒绝；报告最大缩放误差约 `6.47e-16`，包括极小正折现率。该数值是固定样本结果，不是统一精度定理。
- 原编辑器已修复候选替换、原 trust radius 丢失及 evaluator 回调期间候选改变等问题；现存记录有 14 个原类行为测试、监督/有限时域调用资格。
- 原相位 continuation 保存 21 项数值检查：周期约 `21.0631`、横向乘子约 `0.518829`；报告明确保留横截、简单 Floquet 乘子和非退化周期点等条件。
- 二阶扫描已经存在，不能再把 `once_differentiable` 的限制当成整个仓库尚无二阶路径。经典 Hessian 仍只在模型通道的光滑分支内部有通常含义；现有 hit 接点是 C1 而非 C2。

依据：[rollover review](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/research/hcsn_rollover_review_20261228/README.md)、[oscillation result](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/research/hcsn_continuation_20261228/oscillation/RESULT_ZH.md)、[second-order profile](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/tools/hcsn/linear_work_scan_20261228/SECOND_ORDER_PROFILE.md)。本轮没有重新训练或重新积分这些旧任务。

## 3. 实际任务结果如何约束优势结论

现有 HAR 报告使用九通道、128 时点、六分类的真实惯性信号窗口，训练/验证/测试 subject 分离。七臂、三 run，共 21 次原拟合；硬件为 pocket4 AMD Radeon 890M。保存结果后来经 458 项 NumPy 一致性检查。当前审计读取了这份保存报告，没有把它当成独立重跑。

| 方法 | 平均测试准确率 | 完整拟合中位时间 |
| --- | ---: | ---: |
| HCSN 全模型 BP | 87.6485% | 112.9600 s |
| GRU | 87.7616% | 39.6110 s |
| Transformer | 86.5400% | 36.8572 s |
| LIF surrogate BP | 84.3117% | 54.5885 s |
| HCSN 固定主体 + ridge | 84.3909% | 6.6309 s |
| HCSN 固定主体 + AdamW head | 73.5098% | 8.6859 s |
| 输入统计 + ridge | 75.3648% | 2.4697 s |

来源：[HAR_RESULT_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/research/hcsn_rollover_review_20261228/HAR_RESULT_ZH.md)。时间包含完整拟合子进程，不是单算子 kernel。Ridge 的确定性重复不能视为多个独立表示样本。这组结果支持 HCSN 能学习有用表示，但不支持同质量训练速度领先。全模态生成、真实语言预训练、长期检索、闭环工具任务、现代 SSM 基线及通道消融尚需要另立协议。没有能量测量。

## 4. 本轮发现：长时间间隔的指数溢出

现有单元的冻结区间 ODE 为

\[
\dot a=\tfrac12-(\tfrac12+h)a,\qquad
\dot b=\beta\left[\frac{3c+9p}{16}+\frac h4a-b\right],\quad\beta=\tfrac34.
\]

记 `lambda=.5+h`、`gap=(lambda-beta)*dt`。旧实现的交叉积分是

\[
I=dt\,e^{-\beta dt}\frac{1-e^{-\mathrm{gap}}}{\mathrm{gap}}.
\]

当 `lambda < beta` 且 `dt` 大时，分子先计算一个很大的正指数，而前因子已经下溢为零，乘积成为 `inf*0`。然而真实积分

\[
I=\int_0^{dt}e^{-\beta(dt-s)}e^{-\lambda s}\,ds
\]

非负、有限，并趋于零。配置 `HCSNConfig` 当前仅要求 `0 < dt_min <= dt_max < infinity`，所以这些参数没有违反其声明合同。

在本轮本地 NumPy 译写的 70 个 `(dtype,lambda,dt)` 固定组合中，旧式 6 个非有限；新式 0 个非有限。新式与独立 SciPy 2×2 矩阵指数的最大缩放误差约 `3.9272e-8`，由 F32 样例主导。原始记录见 `long_duration_fix/SCALAR_ORACLE.json`。这份记录明确是公式译写检验；真实 PyTorch 的原函数回归、自动微分和 Colab 执行由主代理的冻结任务单独记录。

### 最小修复

对非近零 gap，以较慢衰减率缩放：

\[
I=dt\,e^{-\min(\lambda,\beta)dt}
\frac{1-e^{-|\mathrm{gap}|}}{|\mathrm{gap}|}.
\]

相等或接近衰减率时保留原 signed Taylor 分支，以保留正确的局部导数。由于 PyTorch 的 `where` 会先计算两个分支，再选择输出，未选 Taylor 分支先将非近域 gap 置零，避免极端长区间的多项式溢出污染反向传播。

候选补丁 `long_duration_fix/model.patch` 只修改交叉积分计算；没有改变通道、ODE、参数布局或扫描算法。真实 Torch 测试 `test_long_duration.py` 包含：

1. F32/F64、五种 duration、三种 drive 的 30 组完整三角流系数，和独立 SciPy 3×3 仿射增广矩阵指数比较；同时检查四个状态方形顶点的不变域。
2. 七组光滑输入，包括相等衰减率及其两侧；用 Torch 矩阵指数的独立计算图对照一阶 Jacobian 和 Hessian。
3. 长区间的有限差分 `gradcheck` 和 `gradgradcheck`。
4. 极长但 dtype 可表示区间的前向与一、二阶导数有限性。

### 实际 Torch 验证回执

本轮随后在 ROG 的 Python 3.12.3、NumPy 2.3.5、Torch 2.9.1+cpu 环境中完成独立 Torch-only 验证，**49/49 项通过**。本地 SciPy 冻结 15 组 F64 矩阵指数参考，远端按 F32/F64 分别检查 30 组系数及不变域；独立 Torch 矩阵指数计算图对照 7 个 Jacobian 和 7 个 Hessian；另有 gradcheck、gradgradcheck、两个 dtype 的极长时间值/导数有限性，以及故意错误的拒绝控制。实际终态 `succeeded`、exit 0，完整 stdout 和空 stderr 已保存。

最大绝对误差分别为 F32 `4.69135e-8`、F64 `1.72085e-15`、Jacobian `2.94209e-15`、Hessian `1.19679e-11`。源码绑定同一修复后 `model.py` SHA256 `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`。完整参考、runner、复现入口和 49 项结果见 [torch_qualification](torch_qualification/)。

这份执行是改编 Torch-only 验证，未导入 SciPy，不冒充原四项 unittest 原封运行。固定 Torch 2.7.1 的 GitHub CPU 工作流在保存快照时仍排队，CPU 结果也不转记为 CUDA/HIA/NPU。配置值若不能被所选 dtype 表示仍是独立的入口合同问题；本修复覆盖声明并实际检查的有限精度域。

## 5. HX 特征接入 renewal 的可证明条件

一个复用现有主链的方案是：在严格金融可容许参数域中计算 E/F/G，以 `c=E/(s+E)`（s>0）、`p=G`、`h=F` 调制上面的相同 renewal ODE。这里需要先证明或数值准入 E≥0，不能把负值直接称作股权。输入条件化参数必须保持原解析核的适用域；固定或逐区间冻结的特征定义，与真实动边界扩散应使用不同名称。

只要 c,p,h∈[0,1]，状态方形 `[0,1]^2` 保持不变。更进一步，对**任意共同的时变外部输入**，两条状态轨迹之差满足

\[
\dot{\Delta s}=A(t)\Delta s,
\quad A(t)=\begin{pmatrix}-.75&.1875h(t)\\0&-.5-h(t)\end{pmatrix}.
\]

其无穷范数矩阵测度为

\[
\mu_\infty(A)=\max\{-0.75+0.1875h,-0.5-h\}\le-0.5,
\]

故 `||Delta s(t)||∞ <= exp(-t/2)||Delta s(0)||∞`。这加强了仅对常输入的平衡稳定结论；适用于可测有界的共同输入及其区间冻结解。它证明单元状态遗忘初值，不证明整个带 residual projection 的多层网络收缩，也不保证无限长期记忆或任务质量。

如果重新引入同层状态到 HX 参数或 rates 的反馈，需要重新检查不变域、Lipschitz 常数和矩阵测度；当前已知系数的 affine scan 不可直接沿用。hard reset、自治相位与概率 transport 则沿各自状态合同推进。

## 6. Cell、HIA 与权重编辑的实际下一步

当前 Cell 报告指出，新大事件 stem 的七个 head 都是四维 MSE 数值探针。已有 ACT 的四维投影与 echo/negate 研究桥，普通 Agentd 路径没有展示当前大事件 stem provider 的完整安装。已有 Rust memory model、source verification、head statistics 和 credit ledger 是实在组件，应复用。较小的 PRED+MEM 垂直任务，比先分配更大参数文件更能回答共享干细胞是否有用。

现有 HIA 能执行 Q24 renewal 和分支上的 Q27/Q29 非线性/稠密链；本轮只核对保存研究和源码定位，没有重新编译这些分支。浮点字节身份检查不等于浮点算术。HX 特殊函数全域近似、导数、长序列误差、CPU/GPU/NPU 同一语义，以及普通 owner 生命周期仍需具体实现/运行结果。

固定特征的线性 head 可通过 ridge 等线性求解不使用 BP；局部受保留约束的权重编辑也已有真实实现。一般深层模型的有用内部目标、表示改变后的保持、长期容量、多层信用分配，以及目标发现/重试/回放的完整成本仍未由闭式前向解解决。已编写的权重文件、解析初始化和任务学习应分别报告。

来源：[CELL_INTEGRATION_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/research/hcsn_rollover_review_20261228/CELL_INTEGRATION_ZH.md)、[RUNTIME_AND_HIA_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/research/hcsn_rollover_review_20261228/RUNTIME_AND_HIA_ZH.md)、[TRAINING_AND_BASELINES_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26b5b860643ba82f8ce475b364257d4a92e355b2/research/hcsn_rollover_review_20261228/TRAINING_AND_BASELINES_ZH.md)。

本轮可具体关闭的工程问题是长 duration 的有限精度流求值。HX→renewal 的选定模型、可证明状态界与一阶/二阶数值路径可以继续合并为一个明确的研究增量；全模态质量、全面超越 SNN/Transformer 和完全替代 BP 仍需各自实验与理论。
