# Smooth circular phase：PenDigits 同预算真实 GPU 协议

2026-12-01，首次分类训练结果出现前冻结。此前仓库已经使用过该官方数据集，
本实验不是全独立新数据确认；这里比较新的连续圆周单元与同规模控制组。

## 数据、初始化与学习预算

- 只读复用官方 ZIP，SHA256
  `1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64`；
  `pendigits.tra` 7,494 行，`pendigits.tes` 3,498 行，原八个二维坐标按顺序输入。
- 官方 test 保持原写者隔离划分。训练内用 `train_test_split`、stratify=label、
  test_size=.1、random_state=64000，预留 750 行 validation，6,744 行拟合。
  该 validation 是训练写者内的分层行划分，不称为新写者验证。
- 坐标 mean/std 只由 6,744 行拟合样本确定。归档原始数组、split indices、normalization、
  价格表、所有摘要及打包源，供冷重放。
- 三个训练种子 **64003、64019、64037**；每臂共同初始化矩阵相同，同一 seed 的小批次索引相同。
- 所有臂统一随机初始化、Adam lr=.003，batch=192，128 固定更新，cross entropy，
  gradient norm clip=1，不做根据 validation/test 的调参、选起点或额外训练。
- 验证检查点固定为 0、16、32、64、96、128。time-to-quality 预先固定 validation
  **80% 和 85%**，仅取第一次达到的检查点，未到标为右删失；全部臂仍完成128步。
- 官方 3,498 test 仅在 **64/128** 两个固定检查点评分；主结果为128步，不按test挑checkpoint。

## 同一1138参数外壳，六种单元

共同宽度24：输入线性2→24带bias，递归矩阵24×24无额外bias，
八个token输出的mean与last共48维，经不带学习参数的LayerNorm，再接48→10线性头。
参数数目为72+576+490=**1138**，六臂完全一致。
初始输入/head用相同Xavier矩阵、bias0，递归矩阵同一orthogonal矩阵乘.2。
每个token先计算p=W_input input+W_rec r_previous+b，驱动在该token内保持常数。

1. **circle_native**：R=.8、a=.2、b=.4，A、L是固定原native价格，
   x=R cos²(phi/2)，phi_dot=2sin²(phi/2)+2cos²(phi/2)[I+bL(x)−aA(x)]。
   phi从0开始，不reset、不wrap；输出r=1−x/R。整数过π+2kπ计数只作诊断，不进入loss或递归。
2. **circle_plain**：同一圆周拓扑和更新，a=b=0；用于分离价格反馈与theta/QIF拓扑自身的效应。
3. **hard_phase**：保留旧gpu_pen的精确事件时间/剩余时间复位，以及z+phase+.2*bump读出；
   此处置于共同外壳，输出按3.6归一。它不等于历史610参数完整Net的直接重测。
   旧单元内部仍有hard事件/复位，但其读出已做平滑粘接，不能称为过去完全无法BP。
4. **tanh_rnn**：普通r=tanh(p)的24宽Elman recurrence，作为通常连续递归基线。
5. **lif_surrogate**：阈值.5、零复位、漏率1，四个.05子步，恒定电流；
   各子步泄漏使用精确exp系数，阈值前向为0/1、反向为预先固定fast-sigmoid surrogate；
   对shift=v−.5采用反向导数1/(1+10|shift|)²。
   spike参与复位的梯度按detach-reset处理，输出(z+2v)/3.4，z为指数滤波spike迹。
6. **circle_plain_rate**：保留plain原臂，另外在plain φdot乘固定γ=√(R·F′(R))，
   F′(R)=.2A′(R)−.4L′(R)+1/R。从原价导数确定该常数，匹配native的near-onset周期系数，
   不用任何分类数据选择γ，仍为1138参数。该第六臂在任何GPU提交/分类结果之前加入。

所有r初始为0；circle内部phi0=0。共同有限驱动
D=1.4 sigmoid(p)−.2∈[-.2,1.2]。circle_native I=Icrit_native+D，
circle_plain I=D；Icrit_native=.28537425643360936，plain临界为0，
两者phi0=0时初始速度均为2D。hard-phase和LIF I=.5+D，以其.5 rheobase平移；
tanh RNN没有对应SNIC临界参数，直接使用共同p。
这匹配circle两臂的onset，未声称匹配其全域周期或频率。
实际onset匹配后ω_native−ω_plain=(1+cosφ){.2[A(R)−A(x)]+.4[L(x)−L(R)]}≥0；
native有更快的内在时钟，不能把结果仅解释为额外表达力。
plain-rate只匹配near-onset周期系数，也不等于全域频率或轨迹匹配。

## 数值实现与短预检

解析原价格组合为C∞圆周向量场；本GPU实现明确采用**C1三次Hermite近似**，
不把旧分段线性查表当成全局光滑实现。1025点覆盖[0,.8]，使用价格值和原解析右导数，
特别是L′(0+)=-1.6296098593015356，不能用停止扩展API在0返回的零导数替代。
按FP64构造表/分段三次系数后转为训练FP32；分别记录FP64近似误差和实际FP32实现检查。

circle每token时长.2，以4个RK4子步h=.05推进；plain用相同积分方式。
训练前对固定相位/驱动的NumPy直接原价DOP853、4/8子步核验，不依赖分类holdout。
GPU训练前检查Torch价格/梯度、实际CUDA矩阵乘、短forward/backward有限性。
LIF的surrogate梯度不与硬阶跃有限差分假称一致。

训练后对每个最终circle模型在完整validation和test上用**同一权重h=.025**复算，
报告logits最大误差、类别分歧、CE和accuracy变化、spike诊断变化。
该verification另计成本，不回流到训练，不按结果改变原步长或重新选模型。
完整recurrent终点误差不能用单token误差替代。

## 计时、产物与失败

不把固定算子准备成本隐藏掉：记录 archive读取/验证、split/normalization、价格表构造、
数值预检、fixture打包、设备导入/初始化/传输、各模型构造、128步训练、各检查点评估，
以及最终h/2 verification。GPU内显式同步；wall time与CUDA事件时间分列。
time-to-quality同时给出更新数和从模型构造开始的累计wall（包含已发生的验证），
共同准备成本和整项任务端到端用时单列，不能称这些是各自独立冷启动测量。

记录每臂训练梯度/非有限检查、全部检查点、实际参数数、显存、可诊断事件计数、
完整64/128权重、normalization、完整test逐样本预测/可重放logits、所用数据数组或原归档哈希，
以及源文件、运行源、Hepta原请求身份、provider原始回执/日志/产物哈希。
未达到80/85%、准确率无提高、时间更慢、数值失败、provider失败全部保留。
采用独立科学任务请求，不改变前一已回收任务的账号/键来重投；只跟踪本任务原身份。

## 结论边界

本实验是通过时间反向传播训练六个小型序列分类器，不是BP-free实验。
原金融价函数提供固定非线性反馈，circle topology是另加的神经动力学设计，
plain theta自身也有SNIC。整数spike计数仍非光滑；训练使用连续有限时间输出。
参数数目与训练预算匹配不等于单元语义、状态数、内部积分成本相同，这些差异必须报告。
不从PenDigits结果外推全模态大模型、Transformer替代、能耗或全局优化优势。
