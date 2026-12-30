# 固定 decoder 特征的直接末层修复：可行性与待审协议

**状态：只读分析与协议草案；没有新候选求解、训练、checkpoint 载入或模型评价。** 本稿采用 root 提议的 prior-centered ridge：正则化完整 65 维参数增量，包含 bias。它优化一个明确的凸预激活目标；实际 tanh 重建与 NDU 另外验证。不能写成全模型 BP 被替代或原 NDU 已全局优化。

## 1. 已有证据支持什么

表示分析原结果为 265,737 字节，SHA256 `a579da207348ac2d86e8af1c209370f3f3fdd23b7e37d6b51f2536428dd89a1d`。四臂都有 64 个不同 hidden 行，中心化数值 rank 为 63，这是 64 行中心化矩阵可能达到的最大 rank。不能称 representation collapse。

| arm | centered σmax | centered σ63 | 非零条件数 | 若直接形成未正则正规方程的非零条件数 |
|---|---:|---:|---:|---:|
| original_mean | 0.24888864459764068 | 6.1907649976459355e-6 | 40203.213123464004 | 1.6162983454506683e9 |
| original_ndu | 0.24888909353533697 | 6.191236093688965e-6 | 40200.22654103629 | 1.6160582139506385e9 |
| context_mean | 1.600764876164455 | 9.096238651014372e-5 | 17598.096725243075 | 3.0969300835101104e8 |
| context_ndu | 1.6007057885527383 | 9.074187959802459e-5 | 17640.209742664236 | 3.1117699976518625e8 |

这些是已有浮点 SVD 的诊断数值，不是精确 dyadic rank 证书。完整 `X=[h,1]` 的秩和条件数也不能直接用中心化矩阵的这两列代替。它们已经足以反对无正则显式求逆。

若增广 X 的行秩确为 64，则任意 64 行目标都可由 65 参数的每个输出头插值；所有子集也可插值。因此训练 MSE 接近 0 可能只是 64 个样本的记忆，不能证明目标信息在新样本上可恢复。原输出与目标 cosine 仅约 .0188/.0107，说明当前 decoder 对齐差，不证明 hidden 完全无信息。D 的所有 direct/PG 候选都输给静音，故不再调整缩放 k。

## 2. 必须按真实长度掩码建问题

只使用 Stage A 已绑定的 64×64 decoder 输入 h、4096 维 target、每行有效长度 L_i 和原末层参数。N=64，X=[h,1]∈R^(64×65)，原 θ0,j=[W0,j,b0,j]。第 j 个输出位置使用

\[
D_j=\mathrm{diag}\{\mathbf 1[j<L_i]/(N L_i)\}.
\]

这与原任务“每条有效 prefix 均方误差再对条目平均”的尺度一致；不能训练 4096 维补零区。相同有效行集合的连续输出位置共用一个 D_g。不同 L_i 最多产生 64 个非空集合，因此可批量处理所有输出，避免 4096 次独立分解。没有有效训练行的坐标保留 θ0，不臆造目标。

固定端点处理为 δ_clip=2^-15，c=clip(target,−1+δ_clip,1−δ_clip)，t=atanh(c)。这和输入 PCM16 的量化粒度对应。必须记录被剪裁的训练坐标数、剪裁误差、atanh 实现/版本和最终 FP64 t 摘要。数学推导对应实数 atanh；实际凸求解目标应明确以冻结的 FP64 t 字为数据，不假装 libm 输出就是无限精度 atanh。

每个输出的严格凸增量问题为

\[
J_j(\Delta_j)=(X\Delta_j-r_j)^T D_j(X\Delta_j-r_j)+\lambda_g\|\Delta_j\|_2^2,
\quad r_j=t_j-X\theta_{0,j},\quad\lambda_g>0.
\]

bias 与其他 64 坐标一起罚增量。理想解满足

\[
A_g\Delta_j=X^TD_jr_j,\qquad A_g=X^TD_jX+\lambda_g I_{65}.
\]

实现使用稳定分解和多右端求解，不显式求 inverse。候选写入 θ=θ0+Δ 的实际 FP64 参数字；加法舍入、参数字、完整 Predictor 输出均需另验。原参数从未在求解/SGD 阶段改写。

## 3. 正则化、条件界与 LOO 边界

建议每臂只选一个公共 γ，而不是对 4096 个坐标逐个调 λ。待 root 冻结的有限网格建议为 γ∈{2^-20,2^-16,2^-12,2^-8,2^-4,1}。令

\[
\tau_g=\mathrm{tr}(X^TD_gX),\qquad
\lambda_g=\operatorname{ceil}_{\rm binary64}(\gamma\tau_g).
\]

τ 可由已冻结 FP64 X 和有理数权重精确求和后向上舍入；有 bias 且组非空时 τ>0。实数下

\[
\lambda_{\min}(A_g)\ge\lambda_g,\qquad
\kappa_2(A_g)\le 1+\tau_g/\lambda_g\le1+1/\gamma.
\]

这给出独立于原最小奇异值的上界。它不自动认证 BLAS 的全部浮点误差；实际还须报告 finite、对称性、solve residual、参数增量范数及目标差。若使用“认证最优性差距”字样，必须先对 residual 的浮点上界做独立资格；否则只称数值 residual 检查。对于准确残差 R=AΔ−B，理想目标 gap≤Σ_g ||R_g||_F²/λ_g，可作为证书方向。

训练内 linear-hat LOO 使用 S_g=X A_g^-1 X^T D_g。仅在相同 λ、剩余行权重不重新归一化、固定 backbone/h 的定义下，预激活 leave-one-row-out 预测为

\[
z_{-i,j}=t_{ij}-\frac{t_{ij}-\hat z_{ij}}{1-S_{g,ii}}.
\]

own-row PSD 上界还给出

\[
1-S_{g,ii}\ge\frac{\lambda_g}{\lambda_g+w_i\|x_i\|^2}
\ge\frac{\gamma}{1+\gamma}>0.
\]

必须检查实际浮点分母和这个下界的合理裕量，不能隐藏 leverage≈1 的不稳定分组。LOO 分数按 tanh(z_LOO) 对原始未剪裁 target 的真实长度掩码 MSE 聚合，不以训练残差选 γ。全部网格及成本保留。建议最小分数及预先声明的数值平局规则选择 γ，平局偏向较大 γ；具体容差须在源码资格后、任何新实际候选前固定。

这只是 **冻结 backbone 的 head-LOO**：h 来自已训练 backbone，而且 λ 及尺度由固定的全体训练 X 派生。它不是重新训练 backbone 的 cross-validation，更不是独立泛化证据。E、旧 validation/test、D 的 lineage 分组一律不参与 γ、迭代、步长或 checkpoint 选择。

## 4. 对照矩阵建议

核心科学问题是“在固定表示下直接解线性读出能否带来超出静音/常量的未参与选择收益”，而不是“凸问题直接解能否拟合训练集”。建议四 CURRENT 各有以下固定方法：

| 方法 | 作用 |
|---|---|
| unchanged | 原模型基准 |
| zero | 排除消除输出噪声的伪收益 |
| training_constant_MSE | W=0，bias=atanh(训练内按 1/L_i 加权的每坐标 PCM 均值，固定端点剪裁)；排除仅学习平均波形 |
| direct_ridge_LOO | 上述完整掩码、prior-centered ridge，训练内公共 γ |
| matched_SGD_128 | 同一 h、t、D、θ0、所选 γ、同一凸 J，独立参数副本，固定 128 步 |
| matched_SGD_512 | 同一训练序列的固定 512 步，不按验证结果挑停点 |
| permuted_feature_ridge | 预先哈希固定的训练行置换打断 h/target 配对；保留长度/目标对齐，使用同一已选 γ，不重新调参；检验样本配对信息 |

source identity 另作非模型上界：本任务 source=target，复制输入使 MSE=0。它不计入“权重修复成功”。无正则最小范数可只作训练内插值/范数诊断，先不增加实际模型候选。zero-centered absolute ridge 可作为以后对 prior 噪声的独立 ablation；本轮不混入未声明的 anchor 切换。

SGD 在缓存 h 上真实执行 autograd，只训练同一 65×4096 参数增量；backbone 不做 BP。初始 Δ=0。步长从所选 λ 和 τ 的安全 Lipschitz 界预先得到并向下舍入；固定无 momentum 版本是最清晰的首轮对照。记录 J、梯度/最优性差距、每个预定检查点及全部成本。若 512 步仍未收敛，必须报告差距，不能将“有限预算未收敛”描述为 SGD 达不到该解。若选择预条件/加速版本，必须在执行前另固定其数学目标与参数化，不在结果后替换较弱对照。

## 5. 验证、预算和闭环边界

建议按 train、原 validation、原 test、D lineage、E 五组各 64 条验证。前四组已暴露的性质不变；E 保留单 speaker、跨来源、全项目历史审计不完整标签。所有新候选规则和训练内选择规则必须先于 E 质量矩阵冻结，不能改 E 既有缩放声明的 224 次预算；新候选使用新的协议与计数。

若采用上表 6 个编辑候选加 unchanged，完整回放计数为 4 arms×5 splits×8 batches×(1+2×6)=2080 次 Predictor batch；24 次安装、24 次恢复。每个候选恢复后在全部组上 h/z/Y/MSE/reconstruction 与原始回放逐位一致。原样复制整个 4096×64+bias 参数 payload，输入/输出和全部未选中参数身份检查沿用 C/D。全部结果返回后再讨论采用；生产资格保持 false。

代数方面至多 4×6×64=1536 个 65×65 正定分解；同 mask 的 RHS 批处理，不能做 4096 个独立 inverse。该部分以浮点操作数和实测 CPU/wall 单独计费，不能把 LOO 网格成本隐藏。SGD512 的主要稠密 forward/gradient 矩阵乘约为四臂合计 1.4e11 FP64 FLOPs，实际墙钟尚未测量。候选文件按 24×2,129,920=51,118,080 字节预算，顺序载入，母本只读。资源先经 HeptaRuntime 正常 Colab/Kaggle admission 发现；若不可用，固定原 ROG CPU 环境的回放和小矩阵求解可独立记录原因与 envelope，禁止静默更换绑定。

执行需拆成受限的训练/求解阶段和冻结候选回放阶段；只有实际预算和源码资格都固定后派发。不得为凑持续时间扩大迭代或重复同一矩阵。

实际 NDU F 仍用原 terminal 与固定图像边际独立计算。atanh ridge 的凸最优解不是 tanh+NDU 原问题的全局最优解；即使平均 MSE 降低，也不能省略真实 F 和逐行损失。理论上 tanh 的 1-Lipschitz 性可导出预激活残差对真实 MSE 的上界，但剪裁及 t 的浮点误差必须计入，不能把未认证的上界当验收事实。

HIA 现有 SCALE 桥只证明给定逐词缩放与参数字回放，并未实现这个 ridge 求解器。本轮若使用 Python/BLAS 求解再经 native 参数工件和事务验证，应准确标为“host 解算、native 工件/回滚路径”；不能宣称全部数值求解已在 hia 原生执行。原生求解/证书资格是独立后续实现。

## 6. 本稿待 root 固定项

γ 网格与数值平局规则、SGD 步长具体精度、是否保留两个 SGD 停点和置换负对照、数值 residual 的验收门槛、训练与回放的资源/时间 envelope 尚需共同冻结。它们没有经新真实候选试跑，E 没有参与选择；本稿不是已执行科学协议。
