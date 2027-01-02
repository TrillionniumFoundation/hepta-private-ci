# 解析语音读出：固定原 HCSN 的最后层权重编辑

## 研究问题与冻结范围

前轮 v3 已在四个配对臂各接受两次更新，但语音仍劣于静音。该事实不能用更多小步或整体 task-mixture NDU 上升替代。本轮检查原语音 decoder 的尺度与可读出信息：固定原 `speech.pt` 和 HCSN 主干，先拟合一个仅供诊断的输出增益，再用训练样本闭式拟合原最后线性层。没有模型反向传播。

原架构为两层 HCSN 的最后有效帧 boundary/ready 状态拼接 `latent ∈ R^128`，随后 `h=tanh(W1(2latent−1)+b1) ∈ R^64`，输出 `tanh(W2 h+b2) ∈ R^4096`。只写 `speech.decoder.2.weight` 和 `.bias`；主干、输入 encoder、第一读出层及图像模型不变。hidden 由第一次原前向的只读 hook 获取，不再次执行第一读出层。

原科学源依据 `baseline_preserving_training_20270101/BASIS_PINS.json` 的 33 个逐字原文件恢复；新源为 `readout_math.py`、`readout_runtime.py`、`run_readout.py`，合计 36 文件。`assemble.py` 生成独立目录和 `SOURCE_FREEZE.json`。源 hash 在启动前和完成后检查。已有 v2/v3 记录不变。

私有数据沿用 manifest SHA256 `c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b`：每模态每 split 64 个样本，原 checkpoint、PCM 和 mask 完整校验。这些是已经曝光的 development splits。原 loader 会一次载入并验证三 split 的字节；test 没有在候选选择前被前向、评分或用于拟合。此轮没有声称新的独立确认集。

## 1. 解析增益只是尺度诊断

对固定原预测 p、目标 t 和有效长度 L，使用与原研究一致的逐例等权误差，令

\[
A=N^{-1}\sum_i L_i^{-1}\sum_j m_{ij}p_{ij}^2,\quad
B=N^{-1}\sum_i L_i^{-1}\sum_j m_{ij}p_{ij}t_{ij},\quad
C=N^{-1}\sum_i L_i^{-1}\sum_j m_{ij}t_{ij}^2.
\]

则 `MSE(a p)=Aa²−2Ba+C`。若 A>0，区间 [0,1] 最优值是 `clip(B/A,0,1)`；若 A=0，取 a=0。证明由二阶导数 2A≥0 和区间投影直接得到。区间包含原预测 a=1 和静音 a=0，所以训练误差不高于二者；这不是 held-out 保证。B≤0 时最优增益就是零，必须报告失效，不能称之为已学会语音。

增益在 train 拟合一次，并原值用于 validation/test 诊断。`a*tanh(logit)` 一般不等于 `tanh(a*logit)`，因此它没有进入最后层权重采用候选，不冒充同架构参数编辑。

## 2. 带有效长度的最后层闭式解

只用 train hidden 得到均值 μ、标准差 σ=max(std,10^-6)，令 `x_i=[(h_i−μ)/σ,1]`。训练目标先裁到 [-1+2^-15,1−2^-15] 再作 r=atanh(t)，所有有效位置的裁剪数量留档。对于每个输出坐标 j，求

\[
\min_{b_j}\ \sum_i w_{ij}(x_i^\top b_j-r_{ij})^2+\lambda\|b_j\|^2,
\qquad w_{ij}=\frac{4096m_{ij}}{N L_i},\quad
\lambda\in\{10^{-6},10^{-3},1,10^3\}.
\]

所有 λ 为正，包含截距的二次惩罚使 Hessian `2(X'W_jX+λI)` 严格正定；唯一解是 `(X'W_jX+λI)^−1X'W_j r_j`。实现使用线性求解器，不显式构造逆。同一有效 mask 的输出坐标共享 Gram 求解，最多 65 组；每次相对 normal-equation 残差须≤10^-10。数值残差校验不等同于精确实数证明。

标准化可精确吸收入原层：`W2[j,k]=b_j[k]/σ[k]`，`b2[j]=b_j[64]−Σk μ[k]W2[j,k]`。所以没有新增输入通道、PCM skip、长度读出或运行时标准化层。原 tanh 保证输出仍在 [-1,1]。训练目标是变换空间的 ridge surrogate；tanh 为 1-Lipschitz 给出 `|tanh(x'b)−tanh(r)|≤|x'b−r|`，但这不推出相对原 decoder 或静音的真实 PCM MSE 优势。真实优势由后续明确的实际输出门检验。

## 3. 预先固定的选择、实际参数写入和测试时序

候选只有原最后层、全零最后层和上述四个 ridge 解，共六个。全零层是明确的静音候选。每个候选都完整评分 train 和 validation，逐例 PCM MSE 平均必须分别不高于该 split 的 `min(original,silence)`，容差固定 `2e−12+2e−10*abs(ceiling)`。图像模型不改。只有实际读回同时确认两 split 原输出均不优于静音时，静音才保证可作 fallback；一般两 split 可能相反。没有合格候选则报告 `COMPLETED_NO_ELIGIBLE_CANDIDATE`，不写权重、不评分 test，保留所有候选和费用。

合格候选按 validation 的原 128 原子 task-mixture NDU 最大值选择；报告的 FP64 值相同时以候选名字排序；该排序不是实数区间最优性证明。其终值仍是 image `−.25−MSE`、speech `−.25−.5 MSE`，概率均为 1/128，β=.1，`H(u)=1.02u+.005 logcosh(u)`。求根是原目标的单调反函数，没有把这个一次性 mixture 风险当成内容条件多阶段 NDU。

`SELECTION.json` 在任何 test 前向前持久写入，其 hash 留在事件链；之后才执行原 test 模型。只将选中候选的 W2,b2 写入实际模型，完整重跑 train/validation/test。要求真实 model forward 与缓存 hidden 所计算的选中 head 输出符合固定 atol/rtol；检查只有允许的两个 tensor 变化，所有原输入字节不变。checkpoint 与预测仅私有保留，公开 hash、损失、源和运行证据。

逐点 allclose 不能推出实际 PCM MSE 仍过同一个门。因此真实完整重跑后再次独立检查 train/validation 原数值门；若失败，记录 `COMPLETED_REJECTED_ACTUAL_GATE`，保存候选 checkpoint/预测作为失败原件，精确恢复原最后层，不改门、不重新选择。结果同时给候选身份和最终内存身份。

这些 PCM 双门改变了可行候选集，并不沿用前轮 NDU Armijo 门。平均 PCM MSE 保留不保证完整 law 的 NDU 保留；最终另外报告 `validation_common_ndu_retained`，不把受限选择称为原无约束目标的改善定理。

`speech_development_mse_below_silence=true` 仅在选中层非全零且 validation、test 都严格优于静音超过 2e−12 时成立。该字段只关闭这个有限开发集 MSE 比较；没有感知质量、语义、自然语音生成或 foundation model 完成的含义。全局生产采用字段保持 false。test 结果不会触发本协议内调参、重试或改门槛。

## 4. 成本与可复核边界

优先使用 HeptaRuntime 已有空闲 Colab CPU；Kaggle 的实际授权状态和云租约另行留档。本轮新增 CPU 张量执行环境合同：先由仅环境 probe 观察 Python/Torch/NumPy，启动命令逐版本精确固定。可使用含 CUDA 的 Torch 构建，但 CUDA_VISIBLE_DEVICES=-1，模型/输入均为 CPU，GPU 未初始化；不继承旧 CPU-only 构建资格、不修改原33源。固定1 CPU、BLAS/OMP/MKL单线程，16 GiB RLIMIT_AS。云外层 profile 为600秒；内部整树540秒、科学450秒。外层以2 GiB聚合RSS作为观察终止阈值，并记录采样周期；它不是内核cgroup硬内存限额，采样间的瞬时超限不由此排除。无自动科学重试。

最大 72 个真实 B8 前向：三 split 的原 image/speech 共 48，加三 split 选中 speech 24。前向 dense MAC 415,531,008。最多 576 行缓存 hidden 最后层预测，dense MAC 150,994,944。最多 260 次 65 维线性求解；Gram/RHS/残差矩阵积另记；四次折回 bias 的矩阵向量积另计 1,048,576 dense MAC。求解器、SVD、bias、逐元素、文件及监督成本不包含在 dense MAC 里，不能称完整硬件 FLOP。wall time 包含科学全程。失败时保留已发生计数和失败原件；同一科学版本不盲重跑。

测试关注三个真实风险：解析增益的端点、不同有效长度与标准化折回的正确性、选择器不读取 test。实际执行还必须验证 hook、真实参数写入和完整前向一致性，不能把小数值 fixture 当成真实语音结果。
