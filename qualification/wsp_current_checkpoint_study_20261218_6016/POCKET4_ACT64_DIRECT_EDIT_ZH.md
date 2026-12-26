# Pocket4 ACT64：可行性、代价目标与直接编辑

日期：2026-12-18，America/New_York。以下推导绑定实际部署源码；没有新增模型运行、优化或交易。

## 1. 实际计算图和编辑范围

`DecisionModel.forward` 从768维表示取得PRICE scorer输出。其原始softmax产生最高概率、前两名差、归一化熵、选项数/255四项特征，与首token的768维表示拼接。ACT路径为Linear(772,256)→GELU→Linear(256,2)。`detach()`只截断梯度，PRICE→ACT的数值依赖仍存在；改PRICE后必须重新取得ACT输入。

`MaskedActionLinear`只编辑最终层前64列，A为1×64、B为2×1；bias及其余列固定。实际forward是两次独立`F.linear`再加回底座输出。ACT=0是采纳回答，ESCALATE=1是升级处理，均不是买卖指令。

当前ACT训练有20正确、20错误父回答，20对×四轮=80次optimizer step、160次呈现。源集合394行中为20正确、374错误。均衡抽样的CE概率不自动等于自然总体正确率。

| 原件 | SHA256 |
|---|---|
| deployed_laya/common.py | 09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f |
| deployed_runtime/resident_model.py | 5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb |
| deployed_runtime/model.py | 64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d |
| deployed_runtime/resident_action_v2_research.py | 57107c7d5ba3eb72dd20ca7985a454f7c70b9c57dcfe417454fa49396edd5674 |
| CURRENT_ACT_PROFILE.json | 421149528124c76a850f12c43d1390b7dec5a7d525715cfaf129263616ebb5ca |
| ACT_SOURCE_AUDIT.json | dcf1207a890cbce1ba1d103d0e44f15e015808b27856f1bf31542dd62f62b919 |
| LINEAGE_AUDIT.json | a67548fee7efdbe5b71f02449ca85fc8716ba1748c46a83e6541b1d98ec1a4ba |

原件位于`research_tmp/pocket4_historical_independent_audit_20261218/`。已训练父是76d6b1…，适配器SHA52adec4b…；8e3ba4…只是更早ZERO_DELTA训练起点。父训练dataset全部字节尚未取得，不声称祖先零暴露。

## 2. rank-one与64维对比

固定PRICE和上游表示，h_i∈R^256为ACT末层输入，x_i=h_i[0:64]，c_i为底座两行logit差。实数代数给出

\[
d_i=\ell_{ACT,i}-\ell_{ESCALATE,i}=c_i+u^\top x_i,
\quad u=(B_0-B_1)A^\top\in\mathbb R^{64}.
\]

A、B均可改时，任意u可由A=uᵀ、B=(1/2,−1/2)ᵀ表示，并使共同logit更新为零。故rank-one不限制这64维中的二分类对比方向；固定特征、bias、范数及机器算术才是实际约束。只改B而固定A时，才仅能改变同一方向的尺度。

参考和候选的共同分量均为零时，实数有效差满足

\[
\|\Delta W_{ACT}\|_F^2=\tfrac12\|u-u_0\|_2^2.
\]

实际`norm_report()`先以F32计算合并有效权重，再转double与父引用比较；forward则使用未合并双线性路径。实数BA相等不保证不同因子缩放的F32输出相同，提交时须分别检验原范数合同和原forward。

## 3. 直接求解与不可行性见证

令y_i=+1要求ACT，y_i=−1要求ESCALATE，预先给定阈值τ_i和余量m_i。约束为

\[
y_i(c_i+u^\top x_i-\tau_i)\ge m_i.
\]

以A的第i行为y_i x_iᵀ、r_i=m_i−y_i(c_i−τ_i)，形成Au≥r。最小修改为凸问题

\[
\min_u\tfrac12(u-u_0)^\top M(u-u_0),\quad Au\ge r,\quad M\succ0.
\]

可行时解唯一。平分规则需绑定实际调用：若为torch.argmax，ACT索引0在平分时获胜，ESCALATE需严格胜出。人为正margin是充分条件，不能冒充全部可行解。

Farkas引理给出无须训练的不可行性见证：Au≥r不可行，当且仅当存在λ≥0、Aᵀλ=0、rᵀλ>0。可保存λ并用精确有理数核验；训练反复失败不能替代这一证明。

加入预算\(\|u-u_0\|_M\le\rho\)后，可行当且仅当对所有λ≥0有

\[
\lambda^\top(r-Au_0)\le
\rho\sqrt{\lambda^\top A M^{-1}A^\top\lambda}.
\]

必要性由Cauchy–Schwarz得出；充分性来自紧凸球的线性像与逐坐标下界集合的分离。若不相交，分离向量须非负，并严格违反该式。

单行缺口g_i=r_i−a_iᵀu_0若大于ρ√(a_iᵀM⁻¹a_i)，则这一行已不可修复；a_i=0且g_i>0时任何预算都无效。各行单独可行不保证联合可行。

ρ须按原父引用、已用PRICE改动和真实profile确定。原逐层/全局相对范数上限为0.005/0.0025，分母是完整有效权重；不得为取得成功自行放宽。上述连续问题仍需实际存储和F32执行门。

## 4. logit拟合与动作修复的区别

固定X时，指定对比目标t的最小平方残差为

\[
\min_u\|Xu-(t-c)\|_2^2=\|(I-XX^\dagger)(t-c)\|_2^2.
\]

残差非零只否定精确拟合该组logit。动作只要求半空间不等式，仍可能全部修复；较低logit MSE也不保证策略价值提高。

[FWSP v4](https://arxiv.org/html/2611.34612v4)讨论冻结表示的输出空间界，并分离代理规划与解析编译。这里按实际列掩码构造64维可行性问题。该文的公开比较含practice-set和有限保留度量范围，不能当作Hepta实测收益。其声明仓库在本轮GitHub接口返回404、网页接口无法读取；没有将作者实现记为已复现。

## 5. 正确率与决策代价

原profile声明错误采纳代价3、升级代价0.5。额外假设正确采纳代价0，且p确实为自然总体回答正确条件概率，则

\[
L(ACT)=3(1-p),\quad L(ESCALATE)=0.5.
\]

在这个单步合同内，ACT不劣于升级等价于p≥5/6；若p=σ(d/T)已经独立校准，对应d≥T log5。普通argmax的d≥0对应p≥1/2，两个目标不同。

这不是当前ACT已校准的事实。温度2688.9150390625来自选定训练行的p90绝对logit差；原profile明确否认自然总体正确率已校准。正温度不改变argmax，却改变概率值。训练CE下降不能直接解释为未来经济收益。

**原v2研究输出已经采用5/6门。** 实装`v2_action_inference`将原F32 logits转为float64，计算温度softmax，并在绝对logit差超过10T时输出OOD弃权。`research_action_recommendation`只有在训练支持存在、概率≥5/6时给出研究ACT候选，始终没有模型或交易授权。因此不能把当前研究输出错误诊断为普通argmax。在理想实数下，有效ACT信号对应

\[
T\log5\le c_i+u^\top x_i\le10T.
\]

上限也是线性约束。追求更大logit可能越过OOD门，反而取消ACT信号。实际门使用FP64 softmax及Python的5/6舍入值，须运行原函数复核；不能用理想log5边界代替机器判定。仅要求“升级”还可能包含低概率与OOD弃权等不同分支，不能把这些分支当作同一校准结论。

仅在纯label-shift、类条件分布不变、原总体先验π可靠取得时，均衡概率才可作先验修正：

\[
\operatorname{logit}p_{natural}=\operatorname{logit}p_{balanced}
+\operatorname{logit}\pi-\operatorname{logit}s.
\]

s是抽样后正确比例，本次为1/2。历史源集合20/394不自动等于未来π。时序选择、固定父回答或不同PRICE端点都可能破坏假设。bias固定，统一logit平移也未必能由前64列精确实现；须检查Xv=常量是否可解，不能默认存在常量特征。

## 6. 接入全局NDU与实际验证

固定PRICE、固定输入和原PRICE-Brier utility接口时，ACT-only修改不改变PRICE logits、Brier或以这些量为输入的NDU递归。需要明确ACT影响的成本、转移、信息或后续采样，才能形成全局价值目标。

若ACT改变后续动态，阈值应来自同状态的continuation价值差，不能直接套用静态5/6规则。应先冻结奖励、转移和终止合同，再评价实际策略的NDU。profile中出现错误代价，并不证明运行时已经采用这个全局目标。

每条冻结实际输入应保全底座/适配器SHA、token与marker顺序、PRICE logits、四置信特征、ACT h256、前64列、未合并双线性logit、输出变换。先检查单行与联合可行性，排除不可能方向，再求解并验证实际存储、完整forward、保留集合和未来样本。

两历史job对应的旧child与当前child不同；每条输入对实际父、对应旧child、当前child的三次诊断，总计最多六次forward，仅用于模型重建和局部激活。历史样本不具备新的独立准入资格，父训练dataset字节缺口仍保留。
