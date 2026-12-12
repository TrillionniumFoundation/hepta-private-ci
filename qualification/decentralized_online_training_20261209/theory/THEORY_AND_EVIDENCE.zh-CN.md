# 去中心化轨迹学习、Cell 组合与直接权重编辑：本轮理论推进

核验日期：2026-12-09。本文是本轮研究推导与文献核验，不把历史实验当成本轮新实验。已阅读历史 `PHYSICAL_V9_REPORT.zh-CN.md`；其三个物理 owner、固定 HCSN 特征、有限目标和保留面板的联合求解构成后续研究起点。本轮不重复该 QR/nullspace 实验。

## 1. 结论与下一步研究对象

可行的系统是：有用户明确接入的轨迹采集器生成带来源的训练事件；各 owner 训练或编辑有明确输入输出语义的 Cell；候选 Cell 和组合图在当前父版本上接受独立任务评估；通过后才进入共同模型状态并获得对应贡献记录。网络参与者增加能够扩充任务覆盖、独立功能方向和计算资源。它本身不能保证新能力、正确分工或全局效用增长。

真正待闭合的层级已经从“线性读出能否分布式求解”前移到三个问题：一是教师轨迹是否足以识别部署中的决策；二是新增 Cell 是否提供现有模型缺失的功能，并能与其他 Cell 稳定组合；三是反复寻找候选模型之后，独立证据是否仍能支持部署收益。下面给出精确反例、正面构造和可实施判据。

## 2. 新结果一：复制 Cell 可以制造虚假的“数量带来收益”证据

### 2.1 精确反例

令随机输入 \(x\) 在 \(\{-1,1\}\) 上均匀分布，目标 \(y=x\)。建立 \(m\) 个完全相同的 Cell，每个都输出 \(x\)，组合预测为 \(f_w(x)=\sum_{i=1}^m w_i x\)。使用常见的逐参数 ridge 目标

\[
L_m(w)=\mathbb E[(y-f_w(x))^2]+\lambda\sum_{i=1}^m w_i^2,
\qquad\lambda>0.
\]

记 \(a=\sum_iw_i\)。在给定 \(a\) 时，Cauchy–Schwarz 给出

\[
\min_{\sum_iw_i=a}\sum_i w_i^2=\frac{a^2}{m},
\qquad w_i=a/m.
\]

所以原问题严格等价于

\[
\min_a(1-a)^2+\frac{\lambda}{m}a^2.
\]

唯一的预测系数和风险为

\[
a_m^*=\frac{m}{m+\lambda},\qquad
R_m=\frac{\lambda^2}{(m+\lambda)^2},\qquad
\min_wL_m=\frac{\lambda}{m+\lambda}.
\]

当 \(\lambda=1\) 时，结果全部为精确有理数：

| 相同 Cell 数 \(m\) | 独立功能维数 | 最优预测系数 | 测试 MSE | 正则目标最小值 |
|---:|---:|---:|---:|---:|
| 1 | 1 | 1/2 | 1/4 | 1/2 |
| 2 | 1 | 2/3 | 1/9 | 1/3 |
| 10 | 1 | 10/11 | 1/121 | 1/11 |
| 100 | 1 | 100/101 | 1/10201 | 1/101 |

这里的测试分布就是完整总体分布，因而不能通过换一个 holdout 消除问题：风险确实下降，但原因是把原来的正则强度从 \(\lambda\) 改成了 \(\lambda/m\)。既没有新增数据，也没有新增独立功能，更没有形成新的组合电路。

这属于**统计收益的归因问题**。它不自动意味着现有链已允许领取奖励；需要链端确实接入这种评分与奖励逻辑才会形成可利用通道。即使全新的显著性检验能更敏感地确认这个收益，也不能将它重新归因为新信息贡献。

### 2.2 正面构造：对功能正则化

将惩罚改成

\[
\widetilde L_m(w)=\mathbb E[(y-f_w(x))^2]
 +\lambda\mathbb E[f_w(x)^2].
\]

它严格等价于 \((1-a)^2+\lambda a^2\)，因此

\[
a^*=\frac1{1+\lambda},\qquad R=\frac{\lambda^2}{(1+\lambda)^2},
\]

与重复 Cell 数量无关。重复表示可以有多个系数组合，但被评估的功能和最优风险保持相同。

一般地，令 \(f_w=w^T\phi\)、\(\Sigma=\mathbb E[\phi\phi^T]\)，使用 \(\lambda w^T\Sigma w\) 而非 \(\lambda\|w\|^2\)。相同功能属于商空间

\[
w\sim v\iff\|(w-v)^T\phi\|_{L^2(P)}=0.
\]

损失和惩罚均定义在这个功能商空间上，故新增重复坐标不会改变问题。在有限参考面板上，可用全 Cell 的共同 Gram 矩阵作秩揭示 QR/SVD，在非零特征子空间表示预测，并按功能坐标惩罚；跨 Cell 协方差必须保留。仅在各 owner 内单独 whitening 不能消除跨 owner 的重复。

有限面板上的零残差只能证明面板等价。要声称全分布等价，需要已知算子恒等关系、确定的有限特征空间，或者对面板外误差给出另外的分布假设与验证。该构造不要求宣布任意两个神经网络全局等价。

验收时还需设立强基线：让单 Cell 的基线在独立开发集上选择同等有效正则强度 \(\lambda/m\)，随后和候选一起锁定，再进入新的评估面板。不可用最终评估集给任何一方调 \(\lambda\)。贡献应始终比较**当前共同父版本的实际后继功能**，避免相对旧版本重复领取同一改善。

## 3. 新结果二：新增 Cell 的正增益条件

在固定总体分布上，设已有 Cell 张成闭子空间 \(H_S\subset L^2(P)\)，其最优预测为 \(f_S=P_{H_S}Y\)，残差为 \(r=Y-f_S\)。候选 Cell 输出为 \(z\)，先去除已有功能部分：

\[
z_\perp=z-P_{H_S}z.
\]

若 \(\mathbb E[z_\perp^2]>0\)，增加该方向并联合重新求解后的最优系数为

\[
\beta^*=\frac{\mathbb E[r z_\perp]}{\mathbb E[z_\perp^2]},
\]

风险的精确下降为

\[
R_S-R_{S+z}
 =\frac{\mathbb E[r z_\perp]^2}{\mathbb E[z_\perp^2]}.
\]

证明：旧空间与 \(r,z_\perp\) 正交。展开新残差平方得
\(\mathbb E[r^2]-2\beta\mathbb E[rz_\perp]+\beta^2\mathbb E[z_\perp^2]\)，配方即可。若 \(z_\perp=0\)，可实现功能空间没有扩大，风险下降为零。

因此严格增益需要两件事同时成立：新增方向不同于现有方向，并且与当前尚未解释的任务残差相关。增加完全重复 Cell 没有空间增益；增加与任务残差无关的独立噪声 Cell 也没有空间增益。考虑真实资源成本 \(c_z\) 后，还需风险下降大于相应成本价值 \(\lambda_c c_z\)。这个公式针对平方风险、固定功能和最优投影，并非任意 NDU 或任意神经图的普适学习定理。

对多方向矩阵 \(Z\)，残差化后令 \(\Sigma_Z=\mathbb E[ZZ^T]\)、\(b=\mathbb E[Zr]\)，可实现的下降为 \(b^T\Sigma_Z^\dagger b\)。Gram 的小特征值对应不稳定的高系数方向，需要额外稳定性约束。高度相似的 Cell 可能含有有用的微弱方向；一律按高余弦相似度删除会误删。例如 \(z=x_1+0.1x_1x_2\)，扣除已有 \(x_1\) 后仍有完整 XOR 信息，但所需系数为 10，对扰动更敏感。

### 3.1 为什么形成电路需要组合候选

令 \(x_1,x_2\) 为独立均匀正负一，任务为 \(Y=x_1x_2\)。仅有常数、\(x_1\)、\(x_2\) 的任意线性组合，最优 MSE 为 1；能访问两个中间状态并计算乘积的组合 Cell，MSE 为 0。若前两 Cell 只输出各自对 \(Y\) 的条件均值，则两者都输出 0，后继再复杂也无法恢复已经丢失的信息。

同一反例还说明局部逐个增加 Cell 的贪心增长可能永久停滞：单个组件的增益为零，联合结构的增益为正。一般图搜索不具备默认的次模性。需要同时提出有限大小的组合模板，例如“状态表征→Belief 更新→Continuation”“工具调用→结果验证→重试”。再对完整候选图验证，不能只根据单节点分数筛掉所有中间组件。

### 3.2 回路的误差与稳定性

若某个 Cell 图在明确的可达域上满足分量误差关系

\[
e\le M e+\varepsilon,\qquad M\ge0,\qquad\rho(M)<1,
\]

则

\[
e\le(I-M)^{-1}\varepsilon
 =\sum_{k\ge0}M^k\varepsilon.
\]

证明由反复代入并利用 \(M^k\to0\) 得到。若存在正向量 \(w\) 使 \(Mw\le q w\)、\(q<1\)，则在加权最大范数中误差不超过 \(\|\varepsilon\|_w/(1-q)\)。对无环图，按拓扑排序的 \(M\) 为幂零矩阵，展开为有限路径上的误差放大之和。

这给出 HIA 中可审查的连接约束：端口所用坐标、量纲、模型版本、可达输入域、误差度量、消息最大年龄和反馈增益。仅有类型和 shape 相同不足以保证语义相同。具有阈值、硬 reset 或未界定延迟的组件，不能直接宣称有有限全局 Lipschitz 常数；应对具体消息度量、阈值裕量或随机转移核重新给出条件。

全局压缩约束只适合需要收敛的消息或推断子回路，不应不加区分地强加给所有记忆动力学。异步收敛还需要有界滞后和公平调度；单凭静态 \(\rho(M)<1\) 不会修复失联节点、版本混合或无限陈旧消息。

## 4. 被动教师轨迹的可识别性边界

### 4.1 两个不可区分环境

只有一个决策状态、两个动作 \(a_0,a_1\)。教师总选 \(a_0\)，奖励为 0。环境 A 的 \(a_1\) 奖励为 +1；环境 B 的 \(a_1\) 奖励为 −1。所有用户无论复制多少条教师轨迹，数据分布都相同。

任何仅依赖这些轨迹的算法都会在两环境产生相同的选 \(a_1\) 概率 \(p\)。相对最优策略的损失在 A 中为 \(1-p\)，在 B 中为 \(p\)，故最坏环境的损失至少 \(1/2\)。这不是某个优化器不够好，而是数据没有包含区分两环境的信息。

正面修复是扩大可识别信息：记录可观测状态、行动和工具结果；在隔离环境对候选动作做干预；对学生自己访问的状态向教师请求标注；保留动作倾向概率以支撑覆盖成立时的离线评估。被动日志只支持行为克隆的适用部分，不能直接提供任意新策略的反事实价值。经典 DAgger 的正式论文正是针对学生行动导致的状态分布变化提出迭代数据收集 [S13]。

有限时域 \(T\) 中，即使学生在教师分布上每步错误率为 \(\epsilon\)，首次偏离后剩余所有步骤都可能受影响。最坏情况下累计额外损失受 \(\sum_{t=1}^T(T-t+1)\epsilon=\epsilon T(T+1)/2\) 控制，而非默认 \(T\epsilon\)。这说明“teacher transcript 上 token accuracy 很高”不能替代真实工具执行评估。

### 4.2 输入输出不唯一确定内部权重

隐藏单元置换可给出不同权重但完全相同的输入输出函数；某些激活的比例对称也有同样性质。有限输入输出约束还有更多无法区分的延拓。解析神经算子有助于压缩模型族、使部分参数可识别，但需要明确模型族、激励条件、边界和观测方程。不能从“边界可拟合”跳到“恢复了所有教师的内部电路”。

### 4.3 用户数量需要转为有效信息量

若各观测方差为 \(\sigma^2\)、成对相关为 \(\rho\)，则平均值方差为

\[
\operatorname{Var}(\bar X)=\frac{\sigma^2}{n}[1+(n-1)\rho],\qquad
n_{\rm eff}=\frac{n}{1+(n-1)\rho}.
\]

完全重复轨迹对应 \(\rho=1\)，有效样本数仍为 1。真实系统需要按用户、任务来源和会话簇处理相关性，评估独立任务覆盖，而不是把每个 token、每次重放或每个钱包计为新样本。

## 5. 用 NDU 判定整个候选图的真实改善

应冻结 NDU 的实际聚合器、偏好状态、资源计价和风险约束，再对候选图与共同父版本计算相同效用。作为历史上下文，旧 `HIA_NDU_NATIVE_VALUE.md` 的适配器是固定点标量递归 \(V=i+\operatorname{roundEven}(dc/2^{32})\)，外部调用方计算带下行风险的 continuation。这个历史实现不应被重新描述为自动学会了任意 NDU 偏好或完整 FBSDE；当前源码状态由主审计另行核验。

### 5.1 跨无限次候选的有界误晋升率

第 \(k\) 次候选提交之前冻结候选、父版本、特征映射、评估代码、效用定义和样本数 \(n_k\)。之后取得全新的独立任务对，令

\[
D_{k,j}=U(\text{candidate};X_{k,j})-U(\text{parent};X_{k,j})\in[-B,B].
\]

设每个任务对对本轮所有先前信息条件独立，同分布于声明的部署评估分布。分配

\[
\alpha_k=\frac{\alpha}{k(k+1)},\qquad
L_k=\bar D_k-B\sqrt{\frac{2\log(1/\alpha_k)}{n_k}}.
\]

仅在 \(L_k>\delta\) 时晋升，其中 \(\delta\ge0\) 是预先声明的最低真实改善。Hoeffding 不等式给出每轮

\[
P\{\mathbb E[D_k]\le\delta\text{ 且晋升}\mid\mathcal F_{k-1}\}\le\alpha_k.
\]

再用条件期望和 union bound：

\[
P\{\text{任意一次错误晋升}\}\le\sum_{k\ge1}\alpha_k=\alpha.
\]

这是完整的正面保证，允许候选依赖此前所有研究结果，但要求本轮评估数据在候选提交后才产生且独立。每个任务类别的保留门还需另外分配误差预算。这里不需要所有候选图彼此独立。

部署细节决定定理是否适用：

- attempt 序号必须是全局不可按 owner 或钱包重置的序号；拒绝的候选同样消耗预算。
- 不能把同一 holdout 多次用于调图，再套用 fresh 样本公式；公开评估面板只能用于开发。
- 若按观察到的结果决定何时停止采样，固定样本 Hoeffding 门不再自动有效，需要另外使用 anytime-valid 方法。
- 独立单位应是评估任务或会话簇，不能把同一轨迹的强相关步骤计为独立样本。
- \(B\) 必须由事先声明的效用范围保证；不能依据候选输出事后缩放收益。无界 NDU 需要单独的尾部假设与稳健估计。
- 冻结基线到共同父版本，防止旧父版本上的正增益被重复宣称为新后继收益。

这证明的是声明分布、声明目标下的净效用改善；分布变化、未观测偏好和恶意评估者需要各自的机制与证据。

### 5.2 持续奖励的预算约束

若奖励只按固定有界任务分布上的真实增量支付，且只接受非下降更新，则

\[
R_k=c[J(\theta_k)-J(\theta_{k-1})],\quad
\sum_{k=1}^KR_k=c[J(\theta_K)-J(\theta_0)]
\le c[J_{\max}-J(\theta_0)].
\]

所以同一静态基准不能支持无限的新增有用收益发行。持续经济价值需要持续的新任务需求、可计价服务或另行定义的预算来源。重复支付同一提高、仅按运行时间支付或按钱包数发行，都不能由上述 useful-gain 推导支持。

有用性验证、执行一致性验证和共识安全分别需要证据。哈希只绑定数据身份；KKT 残差说明声明优化问题的求解性质；真实效用评估说明任务收益；都不单独推出 permissionless 网络中的抗女巫或抗串谋性质。

## 6. 权重编辑取代 BP：目前能成立的准确命题

### 6.1 解析结构适合直接求解的层

冻结特征算子 \(\phi\) 时，读出学习是线性或受约束凸问题。历史 v9 已做过更强的三物理 owner 联合约束求解。Fed3R 的 ICML 2024 正式论文独立支持：固定预训练特征下，分布式充分统计量可以精确合成为同一 ridge 分类器 [S6]。该等价性对固定问题成立，不自动等价于训练任意深网络。

对已有矩阵 \(W\)，若要保护特征列 \(K_p\)，投影 \(P=I-K_pK_p^\dagger\) 给出满足 \(\Delta W K_p=0\) 的更新空间。对待编辑特征 \(K_e\)、目标残差 \(R\)，记 \(Z=PK_e\)，则

\[
\min_{\Delta W K_p=0}\|\Delta W K_e-R\|_F^2+\lambda\|\Delta W\|_F^2
\]

在 \(\lambda>0\) 时有解

\[
\Delta W=R(Z^TZ+\lambda I)^{-1}Z^T.
\]

精确插值则要求 \(R=RZ^\dagger Z\)；若保护特征已占满所有方向，\(P=0\)，任何非零新编辑都不可能同时严格保留。不能通过增加重复 Cell 扩张这个真实自由度。

对未见输入的保护误差满足

\[
\|\Delta W\phi(x)\|\le\|\Delta W\|_2\|P\phi(x)\|,
\]

且固定特征的总体平方变化为

\[
\mathbb E\|\Delta W\phi\|^2
=\operatorname{tr}(\Delta W P\Sigma P\Delta W^T).
\]

所以从有限保留点推进到未见数据，需要测量总体在未保护子空间上的质量，而不是再次把同一个面板拟合得更精确。上游特征、tokenizer、路由或 reset 规则改变之后，需要重新检查这些假设。

### 6.2 已正式发表结果的边界

ROME（NeurIPS 2022）、MEMIT（ICLR 2023）和 AlphaEdit（ICLR 2025）支持局部、定位后的知识更新 [S1–S3]。AlphaEdit 官方 `compute_z.py` 明确调用 `torch.optim.Adam([delta])` 与 `loss.backward()`。因此闭式权重写入不等于它的整个编辑流水线无 BP [S3-code]。

MobiEdit（ICLR 2026）给出了更直接的 BP-free 证据：通过前向有限差分估计低维目标向量的梯度，再进行矩阵编辑。其论文在特定 3B 模型、手机和知识编辑数据上报告最终系统的延迟降低 3.4 倍 [S4]。这属于前向零阶优化，仍包含优化迭代。正文同时报告未加系统优化时约需 20 倍更多迭代，可能抵消墙钟收益；最终效率依赖设备、量化和缓存。它不能推出相同模型质量下对任意 GPU 或预训练任务都有加速。

强基线也在变化。LocFT-BF（ICLR 2026）指出逐事实训练到底的弱 fine-tuning 对照会夸大编辑优势，改用 minibatch、epoch 和合理局部层后得到强编辑结果 [S5]。ICML 2026 的另一项正式研究在其测试设置中发现多种参数编辑会损伤通用能力 [S9]。两者不是所有方法上的普适胜负定理，却要求本项目用同预算、同成功率、同保留门的强 FT 基线比较。

### 6.3 最新 WSP 与 REA 的位置

原作者的《Sparks of Weight-Space Programming》于 2026-11-02 发布，包含 LLM 分析和修改权重的公开演示；核验页面为作者本人博客 [S11]。它是值得复现的研究线索，本轮未找到它的正式顶会顶刊发表记录，不把它当作已经成立的通用训练替代定理。用户要求的严格参考文献列表应优先使用上述正式论文；博客和官方代码列为工程观察来源。

REA 原项目是针对二进制、应用和运行行为的 Agent 逆向工具 [S15]。可借用其“定位→提出可解释修改→运行评估→审查差异”的工作流；原工具不构成理解所有神经网络权重语义的算法证明。

### 6.4 公平时间优势判据

比较单位应是达到同一质量门的完整墙钟时间：

\[
T_{\rm edit}=T_{\rm locate}+T_{\rm feature}+T_{\rm solve/search}
+T_{\rm compile/load}+T_{\rm communicate}+T_{\rm validate}+T_{\rm rollback}.
\]

所有候选尝试、LLM 推理、失败编辑、第一次统计量准备和维护性重算都计入。比较方法至少包括不更新、功能空间一致的解析读出、前向零阶局部编辑、合理调参的局部 BP/LoRA，以及必要时全量更新。性能门应同时包括新任务收益、原能力保留、组合稳定性和部署成本。重用已有固定特征可能是实际优势，不能把获得这些特征的历史训练成本错误地报告成从零学习成本为零。

## 7. 当前分布式系统文献给出的正面技术路线

Streaming DiLoCo（COLM 2025）分段同步、重叠通信并压缩传输；DiLoCo 的 NeurIPS 2025 scaling 研究提供更大规模下的实证 [S7–S8]。它们表明跨慢链路训练可以保持有效，不意味着在每个 token 都跨公网调用任意 Cell 的成本同样可接受。

Google 在 2026-11-19 的 MaxText 官方文章明确区分局部内优化和外层稀疏同步 [S10]。推荐 Hepta 采取类似层级：紧耦合的 token 级回路尽量放同机或低延迟组；跨 owner 传输压缩状态、经验、候选参数差或足够统计量；跨地域异步组织应以有版本的功能模块为边界。

Agent Lightning 的当前官方文档展示了通过代理接入真实 Agent harness、保留工具与环境循环的工程入口 [S12]。可以参考其可观测事件、rollout 和训练分离思想。通过代理看到轨迹不会自动取得教师隐藏推理、隐藏状态或未公开 logits，也不能凭日志证明学生自身执行成功。

## 8. 本轮可复核交付

`verify_structural_claims.py` 使用标准库 `Fraction` 对以下五组数学实例做精确检查，输出 `structural_claims_exact.json`：

1. 复制 Cell 的 ridge 稀释及功能正则不变性；
2. 独立噪声、重复方向、XOR 组合和弱新方向的精确风险差；
3. 被动教师轨迹的两个不可区分环境与 \(1/2\) minimax 下界；
4. 全局序号下 \(\alpha/[k(k+1)]\) 的精确预算；
5. 二 Cell 回路的分量误差界与压缩界。

五组检查已实际运行通过。这些是精确的有限数学验证，没有声称它们是新 Hepta 模型训练、教师在线接入、真实云端吞吐或 foundation model 能力实验。

## 参考来源：已独立核验的 primary URLs

前十二项为优先来源，其中 S1–S9 是正式会议发表，S10–S12 是官方工程或作者研究页面；后面三项为补充来源。对应检索引用 ID 另见 `primary_sources.json`，供主审计独立打开。

- **S1.** ROME，NeurIPS 2022：[Locating and Editing Factual Associations in GPT](https://proceedings.neurips.cc/paper_files/paper/2022/hash/6f1d43d5a82a37e89b0665b33bf3a182-Abstract-Conference.html)。
- **S2.** MEMIT，ICLR 2023：[Mass-Editing Memory in a Transformer](https://openreview.net/pdf?id=MkbcAHIYgyS)。
- **S3.** AlphaEdit，ICLR 2025：[Null-Space Constrained Knowledge Editing](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html)。[S3-code：作者实现](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py)。
- **S4.** MobiEdit，ICLR 2026：[Resource-efficient Knowledge Editing for Personalized On-device LLMs](https://proceedings.iclr.cc/paper_files/paper/2026/hash/2b35d186908df6fa14a51ba1cae9dc4e-Abstract-Conference.html)。[正式全文](https://proceedings.iclr.cc/paper_files/paper/2026/file/2b35d186908df6fa14a51ba1cae9dc4e-Paper-Conference.pdf)。
- **S5.** LocFT-BF，ICLR 2026：[Fine-tuning Done Right in Model Editing](https://proceedings.iclr.cc/paper_files/paper/2026/hash/74b8ccb5ad21871fd436867df19c35ac-Abstract-Conference.html)。
- **S6.** Fed3R，ICML 2024：[Accelerating Heterogeneous Federated Learning with Closed-form Classifiers](https://proceedings.mlr.press/v235/fani-24a.html)。
- **S7.** Streaming DiLoCo，COLM 2025：[Streaming DiLoCo with overlapping communication](https://proceedings.colm.cc/paper_files/paper/2025/hash/ee208bfc04b1bf6125a6a34baa1c28d3-Abstract-Conference.html)。
- **S8.** DiLoCo scaling，NeurIPS 2025：[Communication-Efficient Language Model Training Scales Reliably and Robustly](https://proceedings.neurips.cc/paper_files/paper/2025/hash/99acb4c087266e80b547aed79247266b-Abstract-Conference.html)。
- **S9.** Ren 等，ICML 2026：[Revisiting Parameter-Based Knowledge Editing in Large Language Models](https://proceedings.mlr.press/v306/ren26p.html)。
- **S10.** Google Developers，2026-11-19：[Streaming DiLoCo in MaxText](https://developers.googleblog.com/en/distributed-llm-training-across-metros-streaming-diloco-in-maxtext/)。
- **S11.** Takehi 等，2026-11-02，作者博客：[Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/)。
- **S12.** Microsoft 官方开发文档：[Agent Lightning v1.0](https://microsoft.github.io/agent-lightning/latest/)。页面注明为开发文档，稳定入口为 [stable](https://microsoft.github.io/agent-lightning/stable/)。
- **S13.** DAgger，AISTATS 2011：[A Reduction of Imitation Learning and Structured Prediction to No-Regret Online Learning](https://proceedings.mlr.press/v15/ross11a.html)。
- **S14.** SWARM，ICML 2023：[SWARM Parallelism](https://proceedings.mlr.press/v202/ryabinin23a.html)。
- **S15.** 原作者项目：[REA](https://github.com/morluto/rea)。

补充核验：EMMET 是 Findings of EMNLP 2024 的正式论文，不能标注为 EMNLP main；早期 DiLoCo/OpenDiLoCo 的 workshop/arXiv 状态不应覆盖后续正式 COLM/NeurIPS 结果。Google DeepMind 的 [Decoupled DiLoCo，2026-04-23](https://deepmind.google/blog/decoupled-diloco/) 是另一个官方工程观察来源，不能据此声称 Hepta 已复现其跨数据中心训练结果。
