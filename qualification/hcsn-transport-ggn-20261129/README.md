# 双侧 cosine 原目标的矩阵自由 GGN：17/18 联合门，未获得对 FP32 BP 的同质量提速

## 结果与范围

本次在同一冻结 HCSN/CREMA-D 研究输入上实际执行三种方法、3 个 seed、6 个持续学习阶段，以及 9 个重新加载模型并实际训练的新进程。BP32 和 BP64 均通过 18/18 个 dev 与 held 联合门；新的 transport-GGN64 通过 17/18。GGN 的 held 单独为 18/18，但 dev 有一个拒绝，因此不能报告 18/18 成功。GGN 完整计时中位数为 **13.879872 s**，原 BP32 为 **10.235189 s**，未关闭同质量、时间优势目标。[完整质量结果](EVALUATION_V2.json)、[完整计时](TIMING_V2.json)、[原记录分析](ANALYSIS_V1.json)

这是已有 held cohort 的探索性复核。协议在本轮训练前冻结，但该 cohort 在历史研究中已被观察，不能称为新盲测。本轮没有在看到 held 后修改步数、增益、门槛或候选规则，没有再训练第二轮。数值门与新鲜计时的成功，不推翻实际质量拒绝。

研究对象是冻结 encoder 后的 **96×256 共享 projection head**，不是整个语言模型。原 parent 共 731,168 个参数，本轮只更新这个 head；没有训练新的 foundation model、部署候选、赋予 FinalUse 或启用奖励。它回答的是一个窄而真实的问题：能否利用该 head 的特殊几何，以显式双侧导数和矩阵自由二阶近似，保留原任务目标并改善 BP 的成本。[冻结协议](STUDY_PROTOCOL_V2.json)

## 1. 为什么要研究这个参数化

原执行函数为：

\[
z_{ij}(W)=12\,\frac{(a_iW)(b_jW)^\top}{\max(\|a_iW\|,\epsilon)\max(\|b_jW\|,\epsilon)},
\qquad W\in\mathbb R^{96\times256}.
\]

audio/visual 一侧与 text 一侧共用同一个 W。实数运算中的 raw logits 只依赖 \(M=WW^\top\)，所以 M 是 96×96 的 PSD 矩阵，只有 4,656 个独立项；W 的 24,576 个坐标包含不可辨识的右正交因子。这说明存在可研究的几何降维，却不说明“谱分解一次即可学会任务”。

原始只读 metric probe 对 3 seed 的 18,393 个 train/dev 行、1,324,296 个 logits 验证了实际 parent 的 Gram/QR 等价：FP64 最大误差不超过 2.4869e-14；QR32 对原32最大误差不超过 1.23978e-5，argmax 无变化。另一个 rank-deficient/近零规范反例产生 0.00830944 误差，说明不能把这一数值观察外推为任意权重、精度或 epsilon 区间的恒等实现保证。[原 probe 协议](METRIC_PROTOCOL_V1.json)、[原结果](METRIC_RESULT_V1.json)、[独立审阅](METRIC_HEAD_INDEPENDENT_REVIEW.json)

此前直接编辑会以 W0 的 text 模板构造固定回归目标，而真实 text 模板也随 W 改变。新方法因此直接计算两侧 normalization/cosine 的导数，而不把 text 一侧冻结成另一个容易求解的目标。

## 2. 保留了什么目标，改变了什么方法

每个阶段仍优化原任务的累计训练 NLL 与原权重保留 penalty：

\[
\mathcal L(W)=\operatorname{CE}(z(W),y)+
\frac{\|W-W_0\|_F^2+1024\|A(W-W_0)\|_F^2}{N\cdot256}.
\]

A 仍由原 72 个 text prompt 与 128 个 protected train anchor 构成；原数据、顺序、anchor 规则、阶段和分母均保留。所有主臂部署时都使用固定 \(W_{deploy}=W_0+0.25(W-W_0)\)。raw W/T 跨阶段携带，部署后的 0.25 gain 不反写成下一阶段 raw state。

令

\[
S=I+1024A^\top A,\quad H=S^{1/2},\quad J=S^{-1/2},\quad
B=HW_0,\quad Q_0=BB^\top.
\]

新臂以对称 PSD 的 T 参数化 \(W(T)=JTB\)。在 W0 满行秩、实数运算的前提下，这一 positive transport factor 对每个可达 M 给出原 weighted displacement 最小的因子。实现写成 `W0 + J @ (T-I) @ B`，使初始化逐值等于原 W0；实际有限精度映射和导数由数值门检查。

这保留了原 raw objective 的几何内容，但相对 BP 的有限步轨迹和因子朝向仍有方法变化。特别是 0.25 部署会受 factor orientation 影响，不能把所有效果归到“求解器更快”。因此另做了 **canonical BP 因子控制**：对已得到的 BP raw W 进行 QR 和 weighted Procrustes SVD，保留 raw metric，再分别评估其固定 gain 部署；这项诊断不反馈训练，单独计时。

36 个 canonical stage 的 raw dev logits 最大变化为 3.37508e-14，raw dev argmax 无变化；部署后的 dev/held NLL 最大绝对变化分别为 0.000152588 / 0.000175953。canonical BP32/BP64 仍均通过 18/18 联合门。这证明朝向控制确实被执行，且部署输出不能未经测量就视为相同。[canonical 原记录在原始包](PACKAGES_V1.json)、[归纳数值](ANALYSIS_V1.json)

## 3. 新求解器并非无梯度训练

GGN64 手工实现了两侧 score JVP/VJP、softmax CE 的 generalized Gauss–Newton Hessian-vector product 和原 regularizer 的梯度/HVP；它没有构造 4,656×4,656 的稠密 Hessian。全对称矩阵的 Frobenius 内积保留了非对角项的正确权重。

有限精度下使用实际

\[
G=J^\top J+1024(AJ)^\top(AJ)
\]

计算 regularizer，而不把 G 默认为单位阵。其 HVP 为 \(2\operatorname{sym}(GDQ_0)/(N\cdot256)\)。两侧 normalization 的 epsilon 区间也显式处理。**这是使用解析梯度的迭代优化；没有调用 autograd 反传引擎，不等于没有梯度，也不等于一般 BP 已被一次闭式权重写入替代。**

固定算法为每阶段 6 次 outer iteration，每次最多 8 次 PCG，relative residual 1e-3；Armijo 系数 1e-4，候选 alpha 为 1、1/2、1/4、1/8、1/16、1/32；PSD 投影和全部 eig/SVD 成本均保留。接受后 damping 除以 3，拒绝乘以 10。最终协议明确：

\[
scale=\frac{2\operatorname{tr}(Q_0)}{N\cdot256\cdot96},\quad
\mu_0=10^{-3}scale,\quad \mu_{floor}=10^{-8}scale=10^{-5}\mu_0.
\]

早期提案对此下限的文字曾有歧义，最终冻结协议已明确，原提案也保留，不能静默覆盖。固定 6 次全接受只会降到 \(\mu_0/729\)，本轮未触及下限。[最终算法协议](STUDY_PROTOCOL_V2.json)

## 4. 冻结、实际执行与公平性

最终协议 SHA256 为 `0b70d71f124ff31e37aaf3a41d5600ef0b2fb9efc57896479ec130cb3437b665`。其中 `execution_not_yet_started=true` 是训练前快照的原字段，保留原字节；实际执行完成由单独的 controller 记录证明，不回写冻结文件。

实际 controller 于 2026-11-29 02:15:18.389576 UTC 开始，02:18:32.171845 UTC 完成，五个阶段 exit 0，总计 193.783700 s。先准备三主臂，再做 canonical 诊断、外部 freeze、一次 held 评价、最后按预定轮换运行 9 个 fresh child。全部 fresh child exit 0，无 timeout，无失败重跑。[原 controller 完成记录](CONTROLLER_COMPLETE_V2.json)

| 主臂 | 实际优化 | 固定部署 | 解释 |
|---|---|---|---|
| task_bp32 | 原 `run_writer`，6×128 次真实 Adam，lr=.003，FP32 | gain=.25 | 原始 reference，未载入旧 BP 成品冒充训练 |
| task_bp64 | 同数据、顺序、anchors、原目标，6×128 次真实 Adam，FP64 | gain=.25 | 精度/计算参照，不与 FP32 视为相同计算成本 |
| transport_ggn64 | 原双侧 NLL/penalty，6 outer×最多8 PCG，FP64 | gain=.25 | 对称 PSD 参数化和矩阵自由解析梯度方法 |

原 seed 为 137、311、557；每个 seed 各跑三臂，fresh 顺序分别为 BP32/BP64/GGN、BP64/GGN/BP32、GGN/BP32/BP64。train/dev/held 分别为 4,984 / 1,147 / 1,311 行。held features/scores 没有进入拟合或选择；原 `Data` 构造器会装载整个 raw cohort，这一现实成本和访问边界已写入协议，不能误称完全没读取 held 原数据。

9 个新进程都实际构造并加载原 parent，重新提取 native train/dev/text 与 held features，再做完整六阶段优化、部署、dev/held 计分及序列化。每个 BP child 的 768 次更新都实际执行。相对于 prepared 的 raw/deployed weights、GGN T state 和 held metrics 的最大差异全部为 **0**，所有 held gate 状态相同；这些是重复执行一致性，不是独立数据的泛化证明。[完整 fresh 原始结果](TIMING_V2.json)

## 5. 唯一质量失败的确切原因

| 方法 | dev 通过 | held 单独通过 | dev 与 held 联合通过 |
|---|---:|---:|---:|
| BP32 | 18/18 | 18/18 | 18/18 |
| BP64 | 18/18 | 18/18 | 18/18 |
| transport-GGN64 | 17/18 | 18/18 | 17/18 |
| canonical BP32（独立诊断） | 18/18 | 18/18 | 18/18 |
| canonical BP64（独立诊断） | 18/18 | 18/18 | 18/18 |

唯一拒绝是 seed 137、stage index 4（第 5 阶段）：

| dev 条件 | 观察值 | 固定门 | 结果 |
|---|---:|---:|---|
| current NLL 改善 | 0.510667801 | ≥0.10 | 通过 |
| past NLL 改善 | 0.562419891 | ≥0.05 | 通过 |
| protected NLL 增加 | 0.068220615 | ≤0.10 | 通过 |
| protected top1 下降 | **0.021825388** | **≤0.02** | **拒绝** |

protected dev 的 504 行中，正确数从 127 降至 116，净少 11 条，下降约 2.1825 个百分点，超出固定上限约 0.1825 个百分点。对应 held 的 protected top1 只下降 0.006956518，其余 held 门也通过；它不能覆盖 dev 的拒绝。[失败原字段与全部轨迹](ANALYSIS_V1.json)

这不是已观察到的 PCG 异常、Armijo 拒绝或 PSD 活跃边界问题。18 组 prepared 主拟合轨迹的 108 个 outer 都以 alpha=1 接受，108 次 PCG 均达到冻结 residual 门，最大相对残差 0.000990385，总 PCG iteration 644；无 fallback optimizer、无拒绝步骤、无负特征值截断，候选最小 eigenvalue 为 0.295706。

失败阶段的 6 次 PCG 都在 7 iteration 达到 residual，范围约 0.000321–0.000502；训练目标从 3.000823612 降到 2.892279622。最后一次更新前 gradient norm 为 0.033125395，未计算更新后的最终 stationarity，也没有全局最优证明。训练目标下降与 dev 的离散 top1 保留门是不同判据；这些记录不支持宣布“求解器已收敛所以质量已成功”，也不能证明追加迭代一定修复该门。本轮不追加迭代。

## 6. 完整成本，及其解释限度

主计时是 **fresh child 启动到退出**，含 import、source/protocol/model/data hashing、JSON/basis 读取、实际 parent load、原始 feature extraction、真实拟合、GGN eig/PCG/PSD/line search 或实际 Adam、固定 gain、全部 dev/held 评价、输出写入与 hashing。

| seed | BP32 完整秒 | BP64 完整秒 | GGN 完整秒 |
|---|---:|---:|---:|
| 137 | 17.405303 | 21.914095 | 14.958816 |
| 311 | 8.392192 | 14.770194 | 7.833623 |
| 557 | 10.235189 | 21.170845 | 13.879872 |
| 中位数 | **10.235189** | **21.170845** | **13.879872** |

| 方法 | 拟合中位秒 | 完整中位秒 | 原共同但未用于 BP 更新的 cov_basis 中位秒 |
|---|---:|---:|---:|
| BP32 | 3.777922 | 10.235189 | 0.000950706 |
| BP64 | 12.807384 | 21.170845 | 0.000836310 |
| GGN | 4.748376 | 13.879872 | 0（如实披露省去这一未使用的旧初始化） |

GGN 对 FP64 reference 有较低观察时间，对原 FP32 reference 的拟合和完整计时中位数均更高，同时质量少过一门。因此既不能声称同质量提速，也不能拿与 FP64 的比较替代对原 BP32 的问题。原 `cov_basis` 不到 1 毫秒量级的中位成本，不能解释几秒量级差异，也不能把删除共同程序冗余包装为优化器理论优势。

prefit/fit/held 原逐进程秒数保留于 `ANALYSIS_V1.json::clock_rows`：例如 seed557 的 BP32 为 4.417036/3.777922/0.624784，而 GGN 为 7.193685/4.748376/1.123487。不同进程的 prefit 有明显变化。每个 seed 每臂只有一个 fresh timing，环境是共享主机；结果不支持统计显著性或完整因果归因。逐 seed 表、分项、总时钟必须一起看；分项中位数不可相加重建总中位数，median of ratios 也不等于 ratio of medians。

其他已发生的研究成本另列：数值门进程 2.522307 s；prepare 56.822979 s；canonical 独立进程 3.760983 s（其中36次 QR/SVD/回写记录约0.207618 s，不能只报这个内核数）；freeze 0.124126 s；held evaluate 2.372345 s；fresh timing 父阶段 130.695360 s。controller 总193.783700 s不含此前 parent 训练、Beta/RLS研究、算法发现、原只读 metric probe 和之后证据封存/传输；这些不是被隐藏为零的成本。原 stage3 Beta 1.398×、旧 adaptive Beta 11/18 和本轮 17/18 是不同研究结果，不能拼成一次连续成功试验。

## 7. 可复核材料与重建边界

训练前的 30 个数值门全部通过，包含真实 train 小子集和合成算例上的双侧 finite difference、autograd oracle、regularizer HVP、GGN、Frobenius 对称坐标、PSD、epsilon 边界及 PCG 异常状态。它们只验证实现，不证明最终学习效果。[数值协议](NUMERICAL_PROTOCOL_V1.json)、[完整原结果](NUMERICAL_RESULT_V1.json)、[原进程](NUMERICAL_PROCESS_V1.json)

原始证据有 **162 个完整文件**，由 `RAW_MANIFEST_V1.json` 逐 SHA256/长度约束。完整原容器归档为 38,749,042 B，SHA256 `32cfba09b2e63a49686424be4a4ab9a5202cb4bd116e6badcb7ef7b9b617572d`；它完整保存在 ai395 和 Mac。

仓库发布材料按原 **每 blob <512,000 B** 的规则拆成 **100 个 ZIP，共24,746,537 B，最大334,733 B**，没有增加 allowlist。90 个包各保留某一阶段的完整 raw/deployed/T tensor；fresh 结果只有在原 NPY payload 精确相同时才去重，index 仍记录其原 NPZ identity。其余包保留全部 source、控制器、prepared、canonical、timing、evaluation、逐样本损失及完整索引。每包有内部 `PACKAGE_MANIFEST.json`，每个原成员均核长度和摘要；这不是仅存差分或摘要的空壳证据。[100包索引](PACKAGES_V1.json)、[原文件索引](RAW_MANIFEST_V1.json)、[独立跨宿主验证](PRESERVATION_COMPLETE_V1.json)

已执行源码、协议、失败记录及 NPZ/NPY 原字节保持不变。可读源码副本若仅经过仓库 formatter，另有原 SHA→发布 SHA 与完整 AST 等价记录；**重放被冻结的原 source pins 时应使用 `raw-source.zip` 中的实际执行字节**，不能把格式化后摘要冒充已执行摘要。原数据集、parent checkpoint、旧 basis/source 的完整身份和原 host 路径都列于协议，不重新下载或复制成虚构“新输入”。

本次训练和 gate 不因出版而重跑；完整失败、拒绝、运输失败/恢复及未知状态按各自 scope 保留。当前可交付的是一个经过数值审查、实际执行并保留负结果的研究候选，不能据此关闭“直接权重编辑普遍取代 BP”或“形成新 foundation model”的 blocker。
