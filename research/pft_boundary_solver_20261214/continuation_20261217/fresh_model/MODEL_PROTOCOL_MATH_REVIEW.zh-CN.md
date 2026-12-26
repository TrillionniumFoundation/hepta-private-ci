# PFT-13 自然文本读出实验：独立数学与实验设计审阅

日期：2026-12-17。审阅者：inverse_theory。审阅对象为 code_audit 编写的 Git blob 6ab30f63f00bd0cb64397d06224c73862acf8260。本稿是对另一代理协议的独立审阅，未执行模型、优化器或完整实验，也不把协议阅读记成运行成功。仓库：TrillionniumFoundation/hepta-private-ci。

## 1. 审阅结论

现有设计可以形成一个范围明确的、真实文本上的冻结表示读出适应实验。两个方法使用相同训练/保护样本、同一 backbone、同一输出行集合；B 保留完整词表，D 与 B 的不同训练损失也已经明示。按书内连续分区并要求每个 128-token 上下文完全位于所属分区，避免了跨适应分区的上下文泄漏。最终测试在选择冻结之后执行、原始失败结果保留、14M 与旧 70M 分开记账，这些安排应保留。

需要在运行前把下列定义写入协议和执行器，主要涉及收敛含义、真实可写范围、数值模型与已安装模型之间的差异，以及最终前向预算。它们不要求引入新的训练框架。

## 2. 目标函数和全词表基线的数学核验

令 H 为 N×d 训练特征，P 为 M×d 保护特征，Delta 为 d×K。应明确 H/P 是输出线性头实际接收的、包含最终归一化结果的特征，而不是未经过最终归一化的最后 block 状态。

D 的正规方程正确：
\[
A=H^\top H/N+\beta P^\top P/M+\lambda I,\quad
R=H^\top S/N,\quad
\nabla J_D=A\Delta-R.
\]
只要 trace(H^T H/N)>0 且 rho>0，lambda>0，A 正定，Cholesky 求解给出唯一最优解。执行前拒绝非有限矩阵、非正 trace、错误特征宽度；不在这些情况下静默改 lambda。

对 CE，令 z_{i,C} 是可写行的父模型 logits，
\[
\ell_i=\operatorname{logsumexp}_{v\notin C}z_{iv},\quad
q_{i,c}=z_{i,c}+H_i\Delta_c.
\]
则完整词表损失可以精确写成
\[
L_i=\operatorname{logsumexp}\bigl(\ell_i,\{q_{i,c}:c\in C\}\bigr)-q_{i,y_i}.
\]
这只压缩冻结补集的求和，没有把它替换为 target-only softmax。应先在少量训练例上与直接完整词表 logsumexp 对照，再使用压缩形式。记录 logsumexp 的计算精度与稳定实现。

若 p_{i,C} 是上述完整词表 softmax 中 C 行的概率，则
\[
\nabla J_B
=H^\top(p_C-\operatorname{onehot}_C(y))/N
+\beta P^\top P\Delta/M+\lambda\Delta.
\]
CE 关于 Delta 凸；正 lambda 使整体至少 lambda-强凸，所以每个固定 rho/beta 候选有唯一全局最优解。这是比一般非凸 SFT 更可检查的基线，但仍只涉及已声明的冻结表示与可写输出行。

gap-3 目标需要一条说明：因为 max_v z_iv >= z_iy，
\[
S_{i,y_i}=\max_v z_{iv}-z_{iy_i}+3\ge3.
\]
外层 max(0,·) 在这里冗余。S 是“父 logits 下希望给真标签增加的校正量”，不是最终头必然实现的 margin。多样本耦合、其他可写行的变化、保护项、正则项和舍入都会使最终 margin 与 3 不同。建议记录训练与 calibration 的实际 top-1/margin 分布；不改损失，也不增加选择依据。

## 3. 收敛和优化器实现：需要冻结的具体条款

### 3.1 使用接受点的独立重算结果

为每个候选在零初始化和最终接受的 Delta 处重新计算完整 objective 与解析/自动微分梯度。不要用最后一次 line-search closure 的值代替最终接受点，也不要把 optimizer.step() 返回值直接当 final loss。PyTorch 官方源码的 step 返回 orig_loss，官方 API 的 max_iter/max_eval 则是每次 optimization step 的预算；SciPy 的 gtol 是分量最大值判据，并另有 ftol。[1,2]

因此必须固定库与版本、全部停止参数、实际梯度范数定义、全局迭代和函数/梯度评价计数。若使用多次外层 step，2,000/10,000 应覆盖整个候选，不是每次重新获得预算。停在变化量阈值、线搜索失败或预算上限而未通过外部真实梯度门时，状态为 unconverged，不能复用库的 success 标记代替门槛。

B 的协议门应明确用 Frobenius/展平 2 范数：
\[
r_B=\|\nabla J_B(\Delta_B)\|_F/
\max(1,\|\nabla J_B(0)\|_F)\le10^{-7}.
\]
同时保留未经归一化的梯度范数和归一化分母。D/CG 的 “true relative residual” 也需要写出分母，CG 按列验算；R_k=0 时该列解应为零，避免 0/0。Direct 与 CG 采用同一残差定义、同一列集合和同一验收门。

### 3.2 增加强凸最优性诊断与交叉目标检查

对任意 lambda-强凸可微目标，
\[
0\le J(\Delta)-J^*
\le \|\nabla J(\Delta)\|_F^2/(2\lambda).
\]
建议对每个 D/B 候选记录右侧与参数距离界 ||grad||/lambda。该量说明梯度阈值相对于所选 lambda 到底意味着多大的优化误差；小梯度不能脱离 lambda 独立解释。

对相同 rho/beta 的 D 与 B，交叉计算：
\[
J_B(\Delta_B)\le J_B(\Delta_D)+
\|\nabla J_B(\Delta_B)\|_F^2/(2\lambda),
\]
\[
J_D(\Delta_D)\le J_D(\Delta_B)+
\|\nabla J_D(\Delta_D)\|_F^2/(2\lambda).
\]
计入明确的小型浮点评估容差。它们应成立，违反表明 objective/gradient、参数映射、归一化或实际优化结果有问题。此检查只用训练数据和已经拟合的候选，无需新模型 forward 或 test 信息。浮点算出的界属于数值诊断；未做区间算术时不能称逐 bit 严格数值证书。

### 3.3 明确“强基线比较”使用哪一个收敛状态

当前“an unconverged baseline prevents a claim”应具体化：

- 任一 B 候选未收敛，不影响如实报告已经获得的候选结果或 D 对 parent 的有限实验改进。
- 但若九个候选中的一部分尚未求解到门槛，不能把其余候选选出的结果称为整个预注册 CE 搜索已充分完成。强基线质量优势/搜索全过程同质量加速，要求所有计划中的 B 候选通过同一门，或明确降级为“预算截断的 CE 搜索比较”。
- B 选择 parent 时，明确是“CE 搜索的回退结果”。此时可以比较预注册管线，但不要把 parent 叫作一个已收敛且被实际采用的 CE 编辑头。
- 同质量成本门要求 D 与 B 都满足最终保护限制，并把 0.01 nats/token 写成预注册非劣容差；它不是数学上的同质量等式。

## 4. 安装语义、信息边界与候选范围

### 4.1 明确核验输出矩阵的补集

“unchanged non-target parameter hashes”必须同时覆盖：

1. backbone、embedding 及其他完整参数；
2. 输出 head 中不属于 C 的行。

第二项不能因 head 整个 tensor 本来允许改变而被排除。每次安装读回 C 的字值，另核验 C 补集 hash；最终仍核验完整 parent-head 恢复。模型 untied/bias-free 与父权重版本资格门保留。这样才真正证明所有 arms 只在同一个 d×K 可写子空间活动。

### 4.2 分开记录 FP64 候选与实际安装差量

定义
\[
\Delta_{\rm installed}
=\bigl(W_{\rm installed}[C]-W_0[C]\bigr)^\top
\]
并在 FP64 中从两份实际 FP32 字值相减。对该差量重新记录目标与梯度，报告 ||Delta_installed-Delta_FP64||。不要求安装后的 FP32 差量满足 FP64 的 1e-8/1e-7 门，因为舍入可能达不到；但不能把 FP64 解的数值资格无条件转给 FP32 权重。

另外，FP64 形式 z_parent+H Delta 与一次真实 FP32 head matmul 并不逐 bit 相等：父 logits、加法、权重舍入和累加顺序都可能不同。calibration 应调用实际已安装 head 的实际运算路径；记录该路径与优化代理 logits 的差异。最终完整模型 forward 的安排保留。

### 4.3 校准特征可共享，但要准确描述和计费

若 calibration backbone 只运行一次并缓存 H_cal，说明“new calibration states”指本轮新获取、随后由各实际安装的 head 共用这些冻结特征。不要写成 18 次完整 calibration backbone forward，却只按一次计费。

最终数据预处理可以在前期生成并封存 test ID/label 文件；“before loading final labels”应限定为 fit/selection 进程。整个语料的预分词已经处理过相应 token，不能把它记成从未访问这些原始文本。关键是任何 held-out 派生信息不进入拟合、候选选择或门槛变更。原协议按分区限制上下文的安排应保持。

### 4.4 固定相同数值正则网格不等于充分调优两种损失

平方目标与 CE 的数值尺度不同，固定相同 beta/lambda 网格是透明且合法的预注册比较，但没有自动保证它充分覆盖 CE 的质量/保护前沿。当前 beta={1,16,256} 排除了不加训练保护二次项、仅靠 calibration 保护门筛选的 beta=0 候选。

可执行选择：

- 在尚未执行时增加 beta=0，并对两法同样采用十二候选；更新全部拟合与选择成本。
- 若预算保留九候选，则保留原网格、保留所有负结果，并将“强基线”明确限定为“该预注册网格内充分收敛的 CE 头基线”。不能把此结果解释成对整个 CE 超参数族或 full-backbone SFT 的优势。

这不是从 test 结果出发扩网格，也不主张某个 beta 必然更好；它是执行前应冻结的比较范围。

## 5. 数值 CG 对照与成本账本

### 5.1 D 回退 parent 时的比较对象

若 D 选择 parent，CG 使用预声明的 rho=1e-3,beta=16，则其直接法参照必须是同一参数下已生成的 D_diag 矩阵，不能与零更新 parent 比较。最终 selected D 仍可为 parent；C 仅作为数值诊断，不能因 test 更好而替换选择。

如果 D_diag 和 CG 的实际安装字值不同，应把训练/calibration 预测对照与最终完整模型结果分开记账。协议当前的四个最终 arms 中未必包含 D_diag，不得凭 C 的最终指标推出未执行的 D_diag 最终指标完全相同。

### 5.2 固定求解器设备与线程策略

在取数之前固定 CPU/GPU、BLAS 后端、线程数、FP64 计算位置和同步计时方式。不能仅为 D/CG 的十五次微基准声明 BLAS=1，却让 D-B 总成本比较的线程/设备策略保持未定。

允许不同方法使用预先声明的适合实现，但结果必须按实际配置陈述，并记录相同可用资源预算。共同特征、保护 Gram、原始 logits 的生成与传输，两法均需承担相同的逻辑成本；同一次共享执行可以物理复用，但报告每条方法管线的独立成本时各计一次。

应至少同时给出：

- 本次实际总运行成本：共享阶段只计一次，包含所有验证、十五次 D/CG、失败与重试；
- D/B 各自的完整适应管线成本：共同阶段各计一次，加该方法全部候选、calibration、选择、安装和必要验收；
- 已经选定超参数后的单次 refit 成本：训练数据、超参数固定，单独报告，不冒充全部搜索成本；
- D/CG 的等残差微基准：形成 A/R 的共同成本、求解和验算分别报告。

### 5.3 917,760 token-visit 上界存在一个可修复歧义

原数值的分解确实是：
\[
376832+327680+205056+8192=917760.
\]

其中共享 acquisition 为 2,944×128；四个最终 arms 的单步主评价为 4×640×128；四个 arms 各 32 条、无 KV-cache 的最多十二步生成是
\[
4\times32\sum_{j=0}^{11}(128+j)=205056;
\]
8,192 只够四个 arms 中 16 个 prompt 的一次额外 batch-1 检查。

若那 16 个均匀间隔 prompt 还要另做一次 physical batch-16，则还需 8,192，上界应为 **925,952**。要保留 917,760，必须明确把同一 16 个 prompt 组成的 batch-16 作为主评价的一部分执行，并复用该真实运行记录，而不是假定原有任意 batch 自动构成所需 batch-16 对照。

协议说 audit 记录“decision or sequence difference”，但该账本只覆盖首个 next-token 前向。若要求在该 adaptation subset 上比较完整生成序列，需把两种 batch 形状的实际 decoder steps 另行列入预算。最小修订是明确该 16-prompt audit 只比较 next-token logits/top-1，保护用的 32 条完整生成另按原规则报告。

以上数字是无 KV-cache 的明确计数，不是耗时预测；parity、warmup、额外复验仍需单列。

## 6. 文献核验和当前状态

[1] PyTorch 官方 LBFGS 文档及实现：
https://docs.pytorch.org/docs/stable/generated/torch.optim.LBFGS.html
https://github.com/pytorch/pytorch/blob/main/torch/optim/lbfgs.py
本次只用其解释 per-step 预算、不同停止条件和 orig_loss 返回语义；实际 runner 仍需绑定其安装版本，不把可变化的 main 分支当执行 pin。

[2] SciPy 官方 L-BFGS-B 参数文档：
https://docs.scipy.org/doc/scipy/reference/optimize.minimize-lbfgsb.html
gtol、ftol、maxfun/maxiter 和错误退出各有独立含义。

本审阅不替代 canonical loader 资格、真实特征获取、全部候选拟合、冻结选择与物理安装回执。未更新分支。建议 code_audit 在执行前将上述确定性条款落实到新版协议与 runner，保留旧协议 blob 作为审阅对象。
