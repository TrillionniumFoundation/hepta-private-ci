# Native Body Endpoint Poll v1：有限实际端点的正确性

## B0：目标、机器实现与量词

固定同一 native source/静态 ELF、同一 198 B header、同一 90 参数 head、六个固定输入位置及原 ticks，令 `z_k(theta)` 为 serialized 166-parameter 模型在该实际机器执行中返回的十个有限 binary64 logits。将每个 word 精确提升为二进制有理数。参数 theta 此处只表示 76 个 body 槽；header、beta、payoff、权重、clock、费用、joint decoder 都不跟着 theta 学习。

目标定义为 `J(theta)=sum_k (1/6)*R(q(z_k(theta)))`，其中 delta=1、beta=1/8、cost=0、外层 H=identity。每个概率对为 `(1+a^2,1+b^2)/(2+a^2+b^2)`；一对 latent gate 和两组条件输出对混合成完整四原子 joint law。payoff 对应 00/01/10/11，固定为 `0,-1/2,-1/2,-1`，标签仍为原作者固定的 00。它是六条件 NDU 的均值，不是先混合输入 law 再计算一次风险。

所有量词只覆盖返回有限 logits、通过原 native/input/source 契约的端点。native rejection、超时、缺流、身份变化、算术或存储帽失败都不产生正增益资格。此目标不是下游某个浮点 NDU 显示值；若要证明那个显示值的提升，需另扣相应实现误差。

## B1：无 Hessian 的严格端点区间

正平方映射保证所有 pair 概率和四个 joint atom 都严格为正，总质量恰为 1。以精确有理数计算 `mu=sum qY`、`m2=sum qY^2`、`v=m2-mu^2`，则 `0<=v<=1/4`。设 `D=1+v`，故 `1<=D<=5/4`。

复用已审 `head_math.py::reciprocal_root_interval`，P=128：

`k=isqrt(floor(2^(2P)*D.denominator/D.numerator))`。

精确核 `k^2*D.numerator <= 2^(2P)*D.denominator < (k+1)^2*D.numerator`。令 `rlo=k/2^P`；若左侧等号，则 rhi=rlo，否则 `rhi=(k+1)/2^P`。于是 `rlo<=1/sqrt(D)<=rhi`，且宽度不超过 `2^-P`。由 `sqrt(D)=D/sqrt(D)` 和 beta 非负，

`L=mu+beta-beta*D*rhi <= R = mu-beta*(sqrt(D)-1) <= U=mu+beta-beta*D*rlo`。

这是精确平方括区间证明，不是浮点 root residual 或候选 surrogate。每条件宽度至多 `(5/32)*2^-128`，六个固定非负权重和为 1，故均值区间宽度仍至多该数，不乘六。

## B2：同次基线、实际候选与严格接受

先在同一次新运行中对原 accepted AFTER model 做六个 baseline forward，逐字核新 capture 等于原固定 AFTER_CAPTURE。若不等，保留双方并停止，不拿跨运行漂移当 body 增益。然后评估八个预冻结候选；原已存 NDU 分数不替代本次六个 baseline endpoint 计算。

设 baseline 均值区间为 `[L0,U0]`，候选 c 为 `[Lc,Uc]`。则真实固定目标的增益在

`[Lc-U0, Uc-L0]`。

仅当下端严格大于 0，候选标记 `CERTIFIED_POSITIVE_ENDPOINT`。上端严格小于 0 标记严格负；其余保持未决，不能把非正下端写成真实负增益。若六个端点的所有 logits 精确实提升都相同（包括 +0/-0 具有同一实值），同一函数的两端完全相同，可以单列 exact zero；仍保留原区间相减，核它包含 0。不得依据小数显示相等、features 相同、参数变化很小或区间重叠推出零。

增益区间宽度至多 `(5/16)*2^-128`。这一结论只用实际端点，不要求 theta 路径可微、body Hessian 界、对 libm 求导、B3 分支光滑或中途所有模型可行。

## B3：固定 dense poll 更新算法

两个方向对 i=0..75 预定义：`d0_i=(-1)^(i mod 2)`，`d1_i=(-1)^(floor(i/2) mod 2)`。两方向的全部坐标非零，内积为 0，各自平方范数为 76；在每个 body 参数组中也为平衡符号。步长固定为 `eta in {1/64,1/256}`，每个方向取正负两个符号，共八个设置，顺序为 direction 0/1、eta 大/小、sign 正/负。

每一设置都从同一个原 accepted AFTER model 生成，而不是接着前一候选更新。逐坐标执行 `theta_i'=RNE_binary64(theta_i + sign*eta*d_i)`，沿已审 add_bits 合同保留每个 old/step/new word。没有新 backward，没有 body 梯度估计，也没有把原 head 梯度填入 body。全部八个 serialized model 在第一次新 native forward 之前写完并读回封印。

保存实际 Delta、实际 infinity/squared norm、原计划平方半径 `76*eta^2`、每组和全部 changed-word 数量。使用实际 Delta，不能把浮点参数差冒充精确等半径。实际 `|Delta_i|>2*eta` 时拒绝；任何数值塌缩原样报告，不增大 eta 修补。raw gains 不投影成非负；native 必须仍真实通过 softplus 后严格正 gate。

这是一轮固定的两方向 derivative-free poll，虽然每个提案涉及全部 76 槽，探索空间只有两条线。它不是完整 76 维梯度训练或全域搜索。八个设置中可能没有任何正增益，这也是完整合法结果。

## B4：选择与不自动采用

只有八个设置全有效、全部源/输入/流与资源门完成，才给出 recommendation：在严格正下界的候选中最大化下界，exact tie 取最小预定 index。没有正下界则 recommendation=null。所有负、零、未决及完整 candidate 字节继续保留，adopted 始终 false。

证明直接来自 B2：每个 deterministic interval 同时包含其真实固定目标值，所选点也是这个有限集合的一员，所以其正下界仍成立。不存在由本确定性选择新增的概率失败项。这个事实不提供统计泛化；六位置只有四个唯一输入，且都已观察过，不是新 holdout。

## B5：仍然开放的三个独立问题

第一，whole-segment body Hessian/光滑性尚未证明，不能复用旧固定-feature head 的 `L=(1173/256)*max cfeat`。第二，全局最优或 stationary gap 没有得到；八点有限搜索不代表全局资格。第三，语义质量和真实生成器/环境 law 的校准仍未得到；固定解析 joint decoder 是原任务定义，不得改 beta、任务权重、payoff 或成本来制造收益。

所有 endpoint 的输入长度、ticks、同一费用 0 和 clock 1 固定，不通过少跑 tick 或纯等待改变效用。费用 0 是原实验的固定建模约定；本证书不能转述为已扣除实际训练/搜索/部署计算成本的优势。完整运行会另外记录全部 54 forward/3168 ticks 的实际成本，保持评价尺度和计算量各自可审。

## 同行窄核范围

`/root/r361_proof_peer` 对 B1/B2 的宽度常数、严格下端选择、exact same-logits 零分支做了纯纸面窄核，未见确定遗漏；未读取本新源码或执行其候选。该意见不是本实现/owner 资格。其另外全文核对原 QVI/capture，确认本报告的 body/输入/phase-law 边界及 FIFO 解释。
