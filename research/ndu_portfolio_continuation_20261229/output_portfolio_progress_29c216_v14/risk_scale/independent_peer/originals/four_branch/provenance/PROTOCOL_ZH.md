# 完整编码后的输出细化：有限确定性学习实验

本包使用现有真实HCSN训练checkpoint及原Fashion-MNIST子集。每个请求先且仅先完整编码28行，取得固定128维Z0，原decoder第一层得到64维h0。后续CONTINUE只改变64维输出状态，不再处理输入行、不重跑encoder。原encoder、decoder两层和MLP基线全部冻结。这是已编码Z0后的图像输出控制，不是原14→28输入编码进度控制，也不是完整多模态portfolio。

首版后继是**确定性的**：固定输入和参数后无采样、反馈或新随机观测，条件law为Dirac，G+保常数。注册gamma=1、beta=0；跨图片只使用固定均匀任务权重求均值，不把batch方差冒充单状态条件风险。随机细化/反馈必须在独立后继另注册，不能拿本包提前声称conditional NDU学习。

## 模型与可见状态

原D1、D2冻结：h0=tanh(D1(2Z0−1)+c1)，yt=sigmoid(D2 ht+c2)。新共享refiner为

\[
u_t=(h_t,h_0),\quad s_t=\tanh(Au_t+a),\quad r_t=\tanh(Bs_t+b),
\quad h_{t+1}=h_t+\tfrac18r_t.
\]

A为32×128，a为32，B为64×32，b为64，共6240参数。独立CPU generator seed2955，A为uniform[-1/8,1/8]，a/B/b精确零。隐藏层不是全零ReLU。最多两次CONTINUE；|ht|≤1+t/8，输出在[0,1]。

共享selector是2×130 affine加2偏置，共262参数，初始零。唯一输入为(h0,ht,t/2,(2−t)/2)；CONTINUE分数严格较大才继续，平分STOP，t=2强制STOP且不算head。API不接受图像、目标、类标签、索引或未来值。重构目标就是已知输入x，当前已产出MSE本可作为其它显式合同的合法观测；本包主动限定latent-only，不能临时追加。

## 零初始化为何需要预登记预热

gamma=1、Stop效用/费用相同、无新增信息或其它收益、CONTINUE增量费用严格正时，零refiner使所有状态及输出相同。G+保常数，由终端倒推严格STOP；有限预注册面板上连续性还给出严格STOP邻域。因此仅从greedy选中净值反传，仅进入未选refiner的参数梯度为零；不能据此说共享encoder/Stop参数也为零。gamma<1且净值负、Stop费变化或新增信息时，不能直接套用此结论。

本包显式注册forced-continuation warmup，绝不冒充上述零初始化greedy策略梯度。初始A梯度可能因B=0为零；B/b信号也不保证非零。保存NO_SIGNAL，不换seed、加噪声、延长更新或删不利试次。

## 固定数据与训练顺序

INPUT_CONTRACT逐字锁定原ZIP/成员/官方索引/每个切片SHA：原train前64为refiner_train；validation前16为selector_fit；validation第16至31为selection_gate；原test前8为diagnostic_test。前三组在官方train域两两不交。backbone已使用历史train及validation，test/8图亦已曝光；只隔离新refiner/head角色，不声称首次盲测。

1. 完整编码64训练图一次，缓存Z0/h0。固定16次full-batch、每次强制两次CONTINUE，最小化两个输出MSE的平均。只更新refiner。学习率1/64、逐坐标clip[-1,1]，无momentum/weight decay。全部before/原gradient/F32 delta/after、h1/h2/y1/y2/loss保存，不选最优迭代。
2. 冻结refiner。完整编码16张selector_fit一次；付费计算三时刻输出，按有限两步费用递推teacher差值。teacher只服务训练，不是部署输入。固定16次相同规则head SGD，原模型和refiner均无梯度。完整teacher与未选分支保留。
3. 封定6502参数。编码另16张gate图，实际按head逐图选择；只有CONTINUE已选后才计算下一状态/输出。候选自己的净值均值严格高于固定STOP才ACCEPT_FIXED_CALIBRATION，否则HOLD_STOP，保留候选并选择固定STOP部署。只是有限校准面板结论，不是泛化保证。
4. 保存DEPLOYMENT_DECISION后才编码8张复用test；先封定候选自己的动作，再付费计算完整反事实两步及MLP/零/常数基线。HOLD时仍保留候选诊断；固定STOP部署输出取已经真实产生的初始decode，明确不是又做了一次模型。所有不利质量、超时/版本失败保留。

已知test原始字节可能在资产归档时先读取；上述顺序限定模型编码、评估和更新。warmup/head函数只接受其注册角色，不因数据已经可用就允许训练偷看test。

## 费用和信息放松

仅dense forward MAC计费，kappa=2^-26。完整encoder254464、D1 8192、D2 50176，base312832；新refiner6144加D2为每次CONTINUE56320；每次selector260。候选STOP0/STOP1/STOP2分别313092/369672/425992。强制固定三路径不调用selector，分别312832/369152/425472。

这是单策略成本；实际训练、teacher、所有诊断分支及运行开销另外完整记录。全分支枚举并计所有成本只是事后对照，不自动成为净值上界。另报明确的信息放松：免费知道三输出、只付选中路径且免selector费，取max_t(qt−kappa*(base+t*continue))。同一冻结参数/状态、实际到达分支与付费audit逐字一致时，此有限三路径最大值不小于实际候选净值。它不是全部训练参数最优，也不免去实际audit成本。

## 导数与保存核验

新状态方向导数为

\[
ds_t=\operatorname{diag}(1-s_t^2)(dA\,u_t+A\,du_t+da),\quad
dr_t=\operatorname{diag}(1-r_t^2)(dB\,s_t+B\,ds_t+db),\quad
dh_{t+1}=dh_t+\tfrac18dr_t.
\]

q=−MSE(x,y)满足
\[
\nabla_hq=-\tfrac2{784}D_2^T[(y-x)\odot y\odot(1-y)].
\]

共享参数在两个时间步累计，只由一次固定均值loss给任务权重，不再多除batch。实际代码Torch autograd总32次backward，不对hard STOP伪造平滑梯度；warmup是注册代理目标，不声称真实Bellman最优的梯度。

独立reader不import producer/model/Torch、不解pickle、不重跑任何模型。它用F32词的2^-149整数尺度和整数平方独立重算质量、费用、teacher递推、own历史及准入结果；接完整checkpoint storage、冻结原权重、源/输入前后和参数seal；逐参数核分开的clip、乘1/64、F32 subtraction RNE。共享head以独立精确实数affine运算和保守F32误差区间核其已存操作数。

reader不独立重算autograd、tanh/sigmoid或HCSN。真实模型/梯度执行仍依据审过的源、实际进程和完整轨迹，日志不是第二份模型证明。loss的2^-18一致性门不是全网络误差定理。H调度由root对完整normal/start/status/logs原文准入；reader保留原u64和全部原文，明确自身未重复证明H语义。

## 有限运行

4次完整encoder batch，64/16/16/8；16+16更新、32backward；hook≤2048，dense forward≤150746696。反向dense解析上界warmup127926272/head133120，不伪称由forward hook测得。无重试、追加epoch/样本。

producer work180/close30/absolute210、CPU120/150、AS4GiB；saved work120/close30/absolute150、CPU90/120、AS768MiB；H外层240/180秒。单CPU nice15，关闭timer保留至解释器退出。producer raw64MiB/192names、单件8MiB（数学bundle另≤1MiB）、ZIP72MiB；reader raw8MiB/64names、ZIP12MiB；metadata复制8+12MiB、安装4MiB，总逻辑帽180MiB，非预分配quota。写前预留，失败不退款，保留真实前缀；不可捕获OS故障不虚构完整归档。

本包source-only，actual=null、root flags=false。没有自行训练/H/Git写入。任何随机NDU、解冻encoder、增加特征、扩大test或换超参均需新身份。
