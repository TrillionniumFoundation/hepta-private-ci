# 共享 head 的 PSD 传输参数化与矩阵自由 GGN：待审协议 v1

**状态：数学与预算提案；尚未冻结、尚未执行新训练。** 该提案针对原六阶段
HCSN readout 的同一双侧余弦交叉熵和原权重保留项。它不是 Beta 原实验的修改，
不是无梯度学习，也不宣称全模型 BP 已被替代。审查通过后仍须将实际 runner
与所有输入身份写入新的外部协议 pin，才能执行。

## 1. 原目标与唯一研究问题

来源是已封存的 `beta-retention-followup/retention_followup.py::run_writer`，
原始执行 SHA-256 为
`e9507e6cf77484e4d078273b3391a4ff4e733b15aa3c8b36be51351d279c940b`。
其 `task_bp32` 每阶段使用累计编辑训练样本，重新初始化 Adam，lr=0.003，
实际更新 128 次；六阶段共 768 次。设训练键为 K，文本为 C，原权重为
W0∈R^(96×256)，原锚点 A 为 72 条文本加原种子规则选出的 128 条保护训练样本。
本提案保留其目标：

\[
 f_s(W)=\operatorname{CE}\left(12\,\operatorname{normalize}(K_sW)
                   \operatorname{normalize}(CW)^T,y_s\right)
 +\frac{\|W-W_0\|_F^2+1024\|A(W-W_0)\|_F^2}{N_s\,256}.
\]

部署仍使用 `float32(W0 + 0.25 * (Wraw - W0))`，调用原 `projected` 和原
质量 reader。固定增益不由 dev/held 选择。研究问题只有一个：利用共享因子的
冗余，直接优化等价的对称参数是否能在这些原数据、原目标、原部署和原门槛下，
达到原 BP 的 18/18 联合质量，并减少实际完整时钟。

“等价目标”指实数域全局优化目标，不意味着优化轨迹、有限精度、有限步预算或
训练后的部署输出会与 W-Adam 相同。此处不承诺达到全局极小值。

## 2. 精确的原目标降维

令 S=I+1024 AᵀA，H=S^(1/2)，J=S^(-1/2)，B=H W0，Q0=B Bᵀ。
S 必定正定；已完成的只读检查还表明三个 W0 均满行秩，因此 Q0 正定。
参数 T 为 96×96 对称半正定矩阵：

\[
 W(T)=JTB,\qquad T\succeq0.
\]

给定任意目标度量 M⪰0，令 Q=H M H，存在唯一半正定 T：

\[
 T=Q_0^{-1/2}(Q_0^{1/2} Q Q_0^{1/2})^{1/2}Q_0^{-1/2},
 \qquad TQ_0T=Q.
\]

因此 T 覆盖每个可实现的 M=WWᵀ。它选择的因子 W(T) 同时最小化固定 M 下
原保留项。证明：令 Y=HW，YYᵀ=Q；原保留项的分子为 ‖Y−B‖²。
固定 Q 时最小化该值等价于最大化 tr(YBᵀ)。正交 Procrustes 给出最大值
tr[(Q0^(1/2) Q Q0^(1/2))^(1/2)]。Y=TB 达到此值，因为
Q0^(1/2) T Q0^(1/2) 为半正定，平方即 Q0^(1/2) Q Q0^(1/2)。
这将每个余弦函数等价类内的无用因子自由度解析消去，而没有改为 ‖M−M0‖²。

原保留项与部署变为：

\[
 R_s(T)=\frac{\|(T-I)B\|_F^2}{N_s\,256},\qquad
 T_{deploy}=0.75I+0.25T.
\]

对称矩阵只有 4,656 个独立量；实现可存 96×96 全矩阵，但所有方向和梯度都
显式取 `(X+X.T)/2`，PCG 使用 Frobenius 内积。这样非对角项的双计数与该
内积一致，不混用未加 sqrt(2) 的半三角坐标。

### 有限精度与原目标

实际构造使用 `W = W0 + J @ (T-I) @ B`，在 T=I 时精确返回给定 W0，避免
数值 H、J 相乘让初始权重发生漂移。目标值仍通过原权重差和原 A 计算，不能
仅因理论 JᵀSJ=I 就在浮点实现中丢弃其残差。令
G=JᵀJ+1024(AJ)ᵀ(AJ)，则实际线性参数化的梯度与 Hessian 乘法为：

\[
 \nabla R_s=\frac{2\,\operatorname{sym}(G(T-I)Q_0)}{N_s\,256},\qquad
 H_R[D]=\frac{2\,\operatorname{sym}(GDQ_0)}{N_s\,256}.
\]

保存 S 的谱、G−I、初始 W 精确一致性和每阶段 raw/cast 后的差异。
这仍有正常的浮点近似；不把理论关系宣传为任意近零情况下逐位等价。
部署仍保存原 96×256 FP32 权重，不能把临时 96 维因子冒充已集成的新模型格式。

## 3. 不构造稠密 Hessian 的双侧 GGN

在当前 W，令 Z=KW，U=CW，P=normalize(Z)，Q=normalize(U)。
对对称方向 D，δW=JDB，δZ=KδW，δU=CδW。两侧范数大于原 epsilon 时：

\[
 \delta P_i=\frac{\delta Z_i-P_i(P_i^T\delta Z_i)}{\|Z_i\|},\qquad
 \delta Q_j=\frac{\delta U_j-Q_j(Q_j^T\delta U_j)}{\|U_j\|},
\]
\[
 \mathcal J(D)=12(\delta P Q^T+P\delta Q^T).
\]

若给定 score cotangent V，则先做 gP=12VQ、gQ=12VᵀP，再通过上述归一化
Jacobian 的转置得到 gZ、gU；最后
`J_transpose(V)=sym(J.T @ (K.T@gZ + C.T@gU) @ B.T)`。
这里两个 J 的符号分别是固定 S^(-1/2) 和 score Jacobian，代码必须使用不同
名称，避免误用。实际代码建议 `sinvhalf`、`score_jvp`、`score_vjp`。

epsilon 活跃时，原 F.normalize 的分母为固定 epsilon，导数为 δZ/epsilon；
不能继续减去球面投影项。恰好位于不可微边界时采取预先规定的 fail-closed
数值状态，记录后不接受该优化步，不以改 epsilon 或截断数据消除问题。

令 p=softmax(logits)，行均值交叉熵的 score Hessian 乘法为
`p * (V - sum(p*V, dim=1, keepdim=True)) / N`。于是

\[
 \mathcal H(D)=\mathcal J^T[H_{CE}\mathcal J(D)]+H_R[D]+\mu D.
\]

只实现 JVP、VJP 和以上乘法，PCG 不建立 N·72×4656 Jacobian 或
4656×4656 Hessian。所有 logits、归一化、候选实际目标值都包括文本侧 W 的
变化。GGN 忽略的是 score 的二阶导数，不是文本一侧的一阶导数。

此方法使用精确解析梯度和迭代线性求解，属于二阶优化近似；即使执行器不用
自动微分反传，也不能称为“零梯度”或“一次闭式训练”。

## 4. 待冻结的唯一数值规则

以下为一组明确待审默认值，不是跑完 held 再选择的网格。

| 项目 | 提案 |
|---|---|
| 新求解器 | `transport_ggn64`，CPU FP64，1 线程 |
| 每阶段起点 | 前一阶段 T；首阶段 I |
| 每阶段外迭代 | 固定最多 6 次，接受/拒绝均消耗预算 |
| 每次 PCG | 相对残差 ≤1e-3 提前停止，最多 8 次；零右端返回零步 |
| 初始阻尼 | μ=1e-3·2tr(Q0)/(N·256·96)，每阶段重置 |
| 阻尼调整 | 线搜索全拒绝则×10；接受则除3，下限为初始尺度的1e-8倍 |
| 候选步长 | 1,1/2,1/4,1/8,1/16,1/32，按顺序尝试，接受首个合格者 |
| PSD 可行性 | 每候选对称化后 eigh，将负特征值投到0，重建 T；记录所有谱投影成本 |
| 接受条件 | 有限值，下降方向，且实际原目标满足 Armijo1e-4，用投影后的真实位移内积 |
| 线搜索用数据 | 只有当前累计 train；不读 dev/held 来选择步长或阻尼 |
| 阶段输出 | 最后接受的 T；没有接受则保持原状态并明确记失败/无更新 |
| 部署 | 固定0.25，转回原96×256 FP32，原模型评分 |
| dev | 每阶段一次完整原质量门，只作报告/合格判定，不二次修规则 |

预条件器使用 Q0 的一次 eig 分解。忽略仅用于预条件的 G−I 后，在其特征基
对 (i,j) 分量除以 `(eig_i+eig_j)/(N*256)+mu`；实际系统乘法仍使用真实 G。
所有初始化 eig、PCG、线搜索候选、PSD 投影、写回与拒绝均计入成本。
非有限值、非正预条件分母或 PCG 非正曲率等异常必须保存明确结果，不隐式
改用 Adam、替换数据、调 epsilon、放宽门槛或重新跑另一组参数。

六次外迭代与八次 PCG 是控制探索成本的上限，不意味着已证明收敛，也不声称
与128次 Adam 有相等 FLOPs。全部实际算子调用与完整时钟会报告，避免把少做
工作但未达质量的解称为速度优势。

## 5. 原控制、精度与因子选择控制

拟执行三个真实训练 arm、三个原 seed，每个都遵循原六阶段输入、目标、锚点
和顺序：

1. `task_bp32`：原算法不动，128 Adam/阶段、768实际更新、FP32；这是原18/18
   质量 reference，不能由加载历史权重替代训练时钟。
2. `task_bp64`：相同原目标、W 参数、128 Adam/阶段、lr0.003、同0.25部署，仅
   优化精度改为FP64；用于区分新方法与单纯提高数值精度。
3. `transport_ggn64`：上述唯一新规则；原实数目标保持，有限步轨迹与因子规范
   不同。不会把它称为原BP实现的逐步等价替代。

对两个实际新训 BP arm 的 raw stage head 另做一次确定性加权 Procrustes
诊断：取 M=Wraw Wrawᵀ，M=L Lᵀ，C=Lᵀ S W0=UΣVᵀ，W*=LUVᵀ。
记录 raw 余弦差、原保留项变化、0.25部署后的全部 dev/held 质量变化以及
eigh/SVD/构造/写回时钟。该诊断不反馈任何训练状态、不选规则、不替代原 BP
主结果。单独进程/时钟列示，不能给 BP 主时钟添加诊断成本后宣传新方法更快。

## 6. 数据身份、执行次序与完整时钟

继续用已见过的原 cohort：train4984/dev1147/held1311，held16actors，
seed137/311/557。旧 held 已用于解释原失败，本次只能称为探索性复核。
原 basis/checkpoint/source/seal/native data 的路径与 SHA 继承已封存
`INPUT_IDENTITY.json` 和原协议；新 protocol 必须复制具体身份，不能只写
“与上次相同”。三个 basis SHA 为：

- 137：`af7f96eaf1e3de6cb997678fea34be8d05e77ac2d0f4fc6074d9daeb6c93cfd2`
- 311：`d2e905d67b336ba3091825076d91986db9e50bc2f84b0bf491f7d3c69d05ba5b`
- 557：`18ea07d54ef3788ef4ca7b393c087cba7447a84e69061a28e496a9ec0b19e772`

顺序固定为：数学审查→实现和数值正确性门→外部冻结runner/协议→只用train
拟合并完成全部dev→冻结全部权重/开发记录→一次新的既有held复核→九个fresh
完整进程。数值正确性门只用确定性小合成输入和少量 train；检查 JVP有限差分、
JVP/VJP伴随、真实原目标梯度、GGN乘法对称性与非负性、原权重保留项等价、
T=I精确起点和PSD投影。它检验实现，不能以任务 dev/held 收益调整参数。

九个fresh child 是3arms×3seeds，每个重新做原 source/seal/native input
hash、JSON/basis读取、父模型构造和原checkpoint反序列化、真实原生
train/dev/text特征提取、六阶段实际训练、每阶段dev、完整权重/状态序列化、
真实held特征提取和六阶段held评分。候选含全部 eig/PCG/PSD/线搜索/写回；
两个BP各含768次真实更新。prepared 权重只作一致性比较，不代替 fresh fit。
同一机器/单线程，seed间循环错开arm次序，不清OS缓存，不暗示独占主机。

每 child 原始启动至退出时钟，过程分项、CPU时间、RSS和实际调用计数分开
报告；所有失败与超时保留，不重跑。提案总上限：prepare/evaluate合计≤300s，
fresh九child各≤120s、总≤900s，外部模型调用0，GPU0。独立因子诊断≤60s。
总预算只作为资源边界，不能把监督进程提前截断后的阶段称为完成。

原父训练/历史研究发现、该次准备与正确性验证、fresh增量时钟分别列示。
原旧Beta14/18、RLS9/18与新自适应11/18是历史上下文；没有实际重跑它们的
新完整时钟，不能把旧秒数直接作同轮性能配对。

## 7. 结论规则与禁止的外推

原门保持：current NLL gain≥0.10；存在past时gain≥0.05；protected NLL
increase≤0.10；protected top1 loss≤0.02；dev与held都通过才算该seed/stage
成功。全部18项都通过才讨论相同质量下的实测时间比较；未达则保留失败。
即使达到18/18，只有本队列、此父表征和此共享head的探索性证据，不能宣称
未来actor泛化、全foundation预训练、去中心化收益或通用BP替代已经证明。

此次先不提交执行请求。待根节点数学交叉审查后再确定是否冻结上述唯一规则。
