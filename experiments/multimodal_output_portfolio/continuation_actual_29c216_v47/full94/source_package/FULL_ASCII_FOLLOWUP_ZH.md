# 首槽全94 ASCII：目标无关支持与待选择的后继设计

这是独立 source/theory-only 后继，不修改二输出B、58b6或三共享W候选。B当前top-2与其任何真实结果仍按原协议完成；本稿没有读取B的新结果。下面不以新支持追认旧支持已改进，也没有运行枚举、质量计算、CE、梯度或更新。全94支持和下列单次方案是待根选择的后继设计，不是已准入可启动实验；原B完整保全后才决定是否另立新实验。

## 1. 严格零信号判别

对固定节点与固定实际输出支持S，hard回报u先经真实生成、完整seal、旧目标释放和原评分得到。定义

\[
\pi_i=\frac{e^{\ell_i}}{\sum_j e^{\ell_j}},\quad
C=-\eta^{-1}\log\sum_i\pi_i e^{-\eta u_i},\quad
q_i=\frac{\pi_i e^{-\eta u_i}}{\sum_j\pi_j e^{-\eta u_j}},\qquad \eta>0.
\]

固定支持、回报和费用时，`∂C/∂ℓ_i=(π_i-q_i)/η`，`∂C/∂u_i=q_i`。q是风险倾斜posterior，不是普通线性REINFORCE。上游递归GC/C0的完整adjoint还要乘到这些节点bars上，共享参数的各路径相加；hard argmax、codec、评分没有被微分。

**命题Z。** 有限logits使π全正。全体logit偏导同时为0，当且仅当支持上的所有u相同。证明：`q_i=π_i`等价于每个`exp(-ηu_i)`等于共同归一常数。因此B某节点top-2硬回报相同是结构性零信号，改步长无济于事；代码应走共同Fraction值/精确零bar恒等式，不用raw-minus-zero的舍入残差造信号。该结论不涉及支持外的字符、其它位置或模态。

固定I/A/V三分，原mean/min joint作为文本分t的函数为`u(t)=c+t/8+min(t,m)/2`，其中`m=min(H_I,H_A,H_V)`，c固定。若`t₂>t₁`，则`u(t₂)-u(t₁)≥(t₂-t₁)/8>0`。所以完整94支持上文本质量不恒定时，该节点joint terminal的logit梯度也必非零，不需改变ν或伪造硬codec导数。

这仍不保证共享94-bias的全局J梯度非零。一个**抽象有限回报表的严格反例**是：两个节点同uniform94 prior和同正上游权重；节点1前47类回报0后47类1，节点2反过来。两处q在每类之和恰为`2/94`，所以全局共享bias bar逐项相消，而两个局部回报表都不恒定。这并不声称该任意表已经由当前Levenshtein/两个原开发输入实现；它否定的是仅凭“局部非恒定、正权重”推出任何共享族全局非零的逻辑。支持覆盖不等于共享函数类可实现性。

若所有正权重节点存在共同字符k满足`u_jk≥C_j`，至少一处严格，且原共同偏置的缩放β固定且严格正，则共享k分量严格正，因为

\[
g_k=\beta\sum_j\frac{\lambda_j\pi_{jk}}\eta[1-e^{-\eta(u_{jk}-C_j)}]>0.
\]

此充分条件需要`λ_j≥0`，来自当前C0共同盒的单调门和CE链，不是任意网络Jacobian天然非负。它是读取实际已封回报之后的诊断，不可用来筛支持/挑字符。

## 2. 支持先定，参数族与目标明确

新支持按原序固定为ASCII **33..126全部94类**。位置仍为输入可计算的`text_block.positions(packet)[0]`；不读目标，不按before质量删类，不按after结果换位置。每节点的94个原logit以逆温度1归一，terminal η=4。outer J仍采用B已声明的原GC raw-log action/context CE与同费用位置；四gross H的归一语义保持。

新的before必须按这张全94律完整评估。旧top-2或确定argmax的值不是同一目标的before。支持扩张是明确新的生成分布族，不是把B改标签。

本后继只改`T_bias[0,:]`的94词。保留其它参数、原±4盒、取J列、`g/max(1,maxabs(g))`、一次1/16、原F64加法/投影。仍完整验证未训练词、physical/state、I/A/V raw/output、窗口外文本、policy/event、ψ/费用、budget/time不变；只概率路径可变。不将新增支持与扩大函数类混在一次结果中。

逐节点报告“94精确文本/joint回报是否恒定”，再单独报告“全局共享参数的真实求和是否抵消”。box投影、浮点落点无位移、零/非正代理内积均允许HOLD。不会看到零后换成1598参数的首槽affine head。后者若另行预登记，可用不同输入可见特征，仍不能分辨完全相同可见状态而最优集合不相交的历史，也不是全encoder/global控制训练。

## 3. 精确枚举与现B预算不兼容

双端点×N2两行×9节点×94输出 = **3,384逻辑bundles、13,536 payload引用**；每端点1,692 bundles/6,768引用。直接把原B的2改94，codec Recorder从双端点1,584行增到74,448行；单这一层已超过原max_entries16384。因此本稿不能授权在旧B outer/caps下运行。

真实原`natural400_media.compose`按四模态独立循环，`exact_reward`按四模态独立quality再算joint。本源码草稿明确选择一条新分解：每节点ASCII33运行一次完整原compose/exact_reward；其余93逐一调用原文本serialize/decode/visible。全部94文本分用 `EXACT_SCORE_REUSE_ZH.md` 已证明的前后缀DP核计算，三个数字payload及quality引用同节点已完整保全的原件。不得伪造93次原compose或旧quality返回。

分解恒等式来自两点：所有强制字符输出只改同一文本字节，I/A/V输出、packet和目标相同；原quality的m分量只依该mode输出与该mode目标，joint只依四个quality。首次完整reward的target corruption check仍实际执行，其输入必须与93份文本评分逐字相同。每份文本仍需原decoder/visible检查，不能以“应当相同”代替实际字节。

分解后的双端点固定实际算术账：

| 项目 | 次数或数量 |
|---|---:|
| 实际GC N2 forward | 2 |
| 节点端点数 | 36 |
| 原完整compose / exact_reward | 各36 |
| 额外单模态文本路径 | 36×93=3,348 |
| 实际serialize | 36×(4+93)=3,492 |
| 生成decode / visible | 各3,492 |
| 原评分decode / visible | 各144 |
| 原单模态quality调用 | 144（属于36个完整旧reward，不新增伪旧回执） |
| 新精确text-table / joint-table | 各36 |
| joint结果 / 逻辑四质量引用 | 3,384 / 13,536 |
| 每端点实际payload | 1,692文本+54数字=1,746 |
| 实际native | 若采用同两端点结构：1HELLO+16LIN+8VJP+1QUIT=26 |

这些是当前所写分解的静态调用目标，不是实际记录。输入装载另有原8次public decode，不包含在本表中。`ascii94_media.py` 已实现生成/评分入口，`ascii94_ledgers.py` 按节点使用原Recorder：292次生成、9次原评分；每端点5,418次、两端点10,836次。原Recorder每实例最多4,096，不能直接创建一个5,418调用的实例。新源码按实际节点分开，未改原Recorder。

`ascii94_lanes.py`/`ascii94_codec.py` 将节点生成与评分分为真实独立Store，逐返回durable、完整原typed/alias读回，十八生成lane全部关闭后才有新seal。它们不是旧B已获准的科学入口；独立normal及全局读回消费者已有新源码；实际完整来源/资源准入和本profile执行仍未发生。没有暗中提高旧B单图/entry门，也没有按经验压缩率保证完成。

before的全部1,746实际payload及1,692完整bundle映射全批seal/typed读回后才读取三份旧exposed export。after完整重新生成和封存，再逐bundle比输出/分数；它明确before已读过这些目标。不是新holdout，不把未知全局registry写成false首跑。

## 4. 固定单次提案和验收

同一before实际图做一次完整GC五列反向，按第2节只用J的94-bias列提案。即使零梯度也保留唯一after，不换支持、精度、步长或候选。验收要求精确原F64梯度词·实际F64位移>0，并且同一全94定义的完整after J词严格大于before；四H报告取舍，不新增floor。正常HOLD与失败均完整保存。

这个族中，所有强制输出对94-bias参数的全族不变性由 `STRUCTURAL_INVARIANCE_ZH.md` 的源码依赖与强制整窗覆盖证明。两端点invariance实核只检查实际执行是否遵守该结构，端点相等本身不能证明邻域不变。概率路径在这个限定族内与实际回报路径匹配；它仍不代表argmax或整个IEEE图可微，正代理内积也不代替完整终点比较。

若完整94表仍恒定，输出族确实无该节点信号；结论是这个固定位置/家族无信号，而非NDU普遍失败。文本插入、删除、其它缺失槽或其他模态均未覆盖，不得事后把范围扩成所有可能输出。

## 5. 覆盖采样与真实推理的限定

完整枚举定义有限表的全和；浮点误差仍需独立分层。若用输入先验加uniform覆盖采样ν，只有真实归一常数已确知时，重要性加权可无偏估一个指定的未归一和。用同一有限样本的随机分母自归一所得风险梯度比值一般有偏；不能把它叫无偏REINFORCE。完整表已算出q之后按q抽样可以无偏估其给定有限和，但不能倒过来省掉q的信息来源。

本设计仍是离线枚举。可部署categorical sampler必须只用可见输入/当前状态的logits，并明确机器CDF/随机整数的实际law与理想exp归一律的关系。同一系统的actor、±事件、退出时间、16ticks和预算收费也须有实际匹配的轨迹实现；只实现终端抽样不等于全C0推理已闭合。
