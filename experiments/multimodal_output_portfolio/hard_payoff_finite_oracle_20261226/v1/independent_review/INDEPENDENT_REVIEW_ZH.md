# 固定 hard-payoff 有限策略上界：独立源码与数学审阅

## 结论与执行边界

已完整阅读 `hard_payoff_oracle.py`、`THEORY_ZH.md`、`verify_oracle.py`，并交叉核对已冻结 actor72 G/C r1 的原评分、费用、创新概率和 actor 接口。在明确声明的理想实数 law、固定两行单例目标收益和独立节点策略放宽范围内，没有发现确定阻断。此结论不是实际 G 收益结果，也不是实际 C 浮点值或所有 IEEE actor 实现的上界证明。

本审仅读取源码和文件身份、手核公式及固定计数；没有 import 或调用被审候选，没有重跑作者的合成验证，没有打开实际目标或 G/C 输出，没有运行生成器、codec、native、C0、优化或新的资格。原三文件未修改。作者报告的三树各 243 顶点、42 检查通过属于作者已有执行，本审只核其源码口径；不把它写成本审的新增运行。

## 1. 策略集合与 Bellman 方向

固定每行 i、每个停止历史 h 的实际净收益 x_ih；固定两个创新分支的精确概率 p_ha 与 1-p_ha；固定所有非 actor 参数、初值模式、条件状态、kernel、目标 law、路径费用和根附加费用。每个内部节点有三动作，深度二强制 Emit。树含 21 个停止历史、5 个自由节点和 10 个创新概率。

在每行每节点独立允许 π_a≥l=1/16 且 Σπ=1。令 r=1-3l=13/16、π=l+r z，z 为普通单纯形。对已固定的动作 moment Q，线性最小化得到

    min_π Σ_a π_a Q_a = l Σ_a Q_a + r min_a Q_a.

因此源码 `relaxed_row` 返回的是最小 moment 的区间。它是任意该类策略 moment 的下界；经负对数转换才成为最佳 CE 的上界。不能把两种方向互换。

深度二的 V=m，内部 Q_0=m_h，Q_a=(1-p)V_child-+p V_child+。从深层向根逆推成立，因为所有概率非负、每个子树的策略变量彼此独立。不同子树的最小选择可同时组成合法策略，不需要以当前策略的到达概率删减节点。对 p=0 或 1，零概率子树可以任意选；数学放宽仍成立，但这不是 native ConditionalZ 的非退化资格。

每行的 5 个自由节点有 3^5=243 个 floor 顶点。两行彼此独立时，完整策略空间有 243^2 个顶点组合；由于全局 moment 为两行 moment 的正加权和，两行分别取最小值可以同时达到该放宽最小值。无需把三份单行 243 枚举误说成已枚举全部两行联合组合。

## 2. 对共享 72 参数 actor 的包含关系

原 core 的 actor 由 45 个 W、3 个 bias、24 个 mass-residual 参数组成；Owner 原盒为 [-16,16]。给定已保存的条件 features，理想实数 softmax 产生严格正 s、Σs=1，π=1/16+(13/16)s，故每一个共享 actor 策略都属于逐节点闭 floor-simplex 放宽。有限 logits 一般不能到达 floor 顶点，这只会使原共享类更小。

包含关系的必要前提是固定整个非 actor 20 块及其所有条件输出。actor72 cache 与 bind 接口明确检查这些身份；本诊断不能在改动 encoder、initial field、readout、body、kernel 或 heads 后复用旧收益。即使 owner 的总 identity 因 actor 改变，所有条件状态和硬 payload 仍必须按该固定缓存合同保持。

放宽可以为相同可见 feature 的两个 context/history 指定不同动作，并可根据离线已知的整份目标收益表选定各节点策略。它因此比可部署共享 actor 更宽。这里是离线信息/表示约束放宽：递推仍在创新发生前以 p 做条件期望，没有让一次 A/B 选择事后窥视其尚未实现的正负分支。正上界只证明放宽类有空间；不能声称共享有限盒 actor 可实现，更不能在线把隐藏 target 当 feature。

## 3. 实际收益与费用的严格接入位置

已冻结 `natural400_terminal.score_tree` 对每个停止节点、每行使用一个完整原目标 quartet，调用 `conditional_actual((score,), (Fraction(1),))`。因此实际 G 是 singleton target law，可以从其 `external_net_reward` 精确分数构造 exp(-4x)。若未来目标 law 改成多原子，此接口不能把平均净收益代入指数；必须导出完整条件指数 moment 或独立增加受审适配。

原 `external_net_reward = exact_joint_quality - external_total_fee` 已包含该路径完整 operation、setup、copy 等费用。静态为 15 单位，动态为 16+18depth，另有相同 observed-copy 规则。oracle 每个叶直接使用这个全路径净收益，不在 Bellman 边上重新收费，正确避免双计。

actor72 新增的固定研究根费用为每行 d_i。C 在 physical-path CE 后减 `tree.qualification_initial_fee[i]`；对同一行，这等价于每个终端 moment 乘 exp(4d_i)。oracle 在动态和对应静态的指数中各减一次同一 d_i，然后才以两行 1/2 先验混合。这保留了不同 context 费用对风险的影响；不能以平均 d 替换。对静态/动态不同的根附加费用，应在适配前显式分别处理，不可悄悄塞入本次同 d API。

名义 3/2000 与其保存 F64 字的精确实数值必须选定并标注。若对齐 C 的保存输入，使用 `Fraction.from_float(float(saved_fee_word))`，并在来源清单保存该 F64 字；若采用精确名义收费，则将其作为另一个明确的理想收费解释。本审没有替实际 G/C 选入任何值。

固定同一行全部终端净收益若不高于静态减 δ，且额外根费用同样处理、所有停止路径概率精确归一，则 D_policy≥exp(4δ)S，因而 CE_policy≤CE_static-δ。全部路径恰等于静态减 δ 时为等号。此论证允许各 context 的静态收益和根费用不同；需要相同的 δ 或逐行分别保留相应因子。

## 4. 有理区间实现

`exp_bounds` 把 |x|≤16 缩减到 0<t≤1/8，精确累加 0..32 项。首遗漏项为 t^33/33!，之后项比不超过 t/34，因此正余项被 next_term/(1-t/34) 包住。向 2^-96 网格舍入后，对正区间逐次平方；负指数逆序取倒数。这些运算均保持包含关系。零指数返回精确 [1,1]。

`_log_one_two` 取 y=(x-1)/(x+1)∈[0,1/3]，累加 96 个奇次项至 y^191/191，循环后的 power 为 y^193。余项上界 2y^193/[193(1-y²)] 与源码相符。`log_bounds` 用正有理数二进制缩放到 [1,2]，负 shift 的乘法交换端点；没有调用平台 log。

区间 `min` 的 [min lo, min hi] 包含真正的最小值。l、1-3l 与创新权重均非负，故带相关性的重复区间加权不会破坏包含关系，只可能放宽区间。chosen action 按最小上端点选；按深度归纳，其逐节点 corner 构造可给出不高于返回 moment 上端点的可行见证。`unique_minimizer_proved` 的严格分离条件只在选中动作上界低于其它动作下界时为真。

若 D∈[DL,DU]、S∈[SL,SU]，比较差值正确取

    [ log(SL/DU)/4, log(SU/DL)/4 ].

只有严格负上端点才排除理想共享类；只有严格正下端点才证明放宽最优值优于静态；含零时保留未决。显示 float 不参与决定。输入边界 x∈[-2,1]、d∈[0,1] 使指数参数位于 [-4,12]，落在声明 [-16,16] 内；相应 moment 比值范围也远小于 log 的 ±128 次缩减上限。

## 5. F64 log-word law 与当前 C 的边界

本 oracle 明确以保存 p 的精确实数值和精确补数 1-p 构成归一 law，并以理想实数 softmax 定义策略类。C 则保存 F64 的减法结果、logπ、logp、路径加法结果及原 `math.exp(-4*float(net))` moment；随后又对保存 moment 调用 np.log 并进行 `_ce/_context`。这些不是本 oracle 的精确运算图。

差别至少包括：补数舍入、softmax/π 舍入、log 和路径求和舍入、精确净收益转 F64 后的指数舍入、根费采用的词值解释。在线 CDF 归一与有限 uniform 选择还有独立的运行语义。`IEEE_logword_policy_law_bound_claimed=false` 及正文限定是必要的，不能删除。

固定正有限未归一 mass 下的 CE 仍单调、平移等变且对 payoff 的 sup 范数 1-Lipschitz；未归一不是否定这些性质的理由。但本放宽的 constant-preserving、停止路径归一及具体 ideal-actor 包含关系不能自动替换成另一套保存 log-word mass。

若未来获得每个完整终止项统一的 log-term 误差界 εD、静态项误差界 εS，则 log-sum-exp 的 sup 范数界可把比较上端点加上 (εD+εS)/4。若要排除整个 IEEE actor 参数类，该界必须对整个被比较类统一有效；一次当前 actor 的实测 mass residual 不能充当这种全类误差界。这里仅指出所需桥接条件，没有计算或宣称已有该界。

## 6. 独立验证器的准确范围

`enumerated_value` 直接枚举每个终止 path 的概率乘积和 Emit 概率，累加完整终止 moment，与被测 Bellman 递推不同。它共享 PATHS/ACTIVE/FLOOR 等结构常量，但不调用递推来构造参考最优值。三份夹具各 243 顶点，合计 729 次显式策略求值。

源码固定 check 数手推为：三树四项=12，额外 constant 一项/costly 两项/nonmyopic 一项=4，exp0/log1 两项，五组 reciprocal 与正负逆式共15项，log负号/e粗界两项，费用平移三项，拒绝四项；合计42。exp/log 逆式使用被审函数本身，是互相一致性检验；它不是独立高精度 transcendental 实现。严格向外包含性主要由前述有理余项和单调运算推导提供。

## 7. 实际使用前仍要完成的准入

数学 CLI 仅携带 provenance，并明确不独立认证它。`source_kind=admitted_actual_hard_generation` 是标签，不是运行授权或成功证明。正式 exporter/runner 必须先独立接受 G 的原 normal/status/两流、完整 source 与 typed readback、归档，以及 same-owner 动静态和 target seal；随后才导出完整两行表。不要将合成 fixtures 填入 actual 标签。

优先使用 G 的新 hard returns，不需要 C 的梯度，也不读取新的 target。动态净收益从 `dynamic_scores.exact_hard_scores[path][i].external_net_reward` 提取；静态从对应 static root 提取；p 来自 `dynamic_tree.nodes[path].signals[action].probability_plus[i]` 的原字；根费来自该 Tree 的 `qualification_initial_fee[i]`。应保留所有 21 路径、10 个内部创新记录、行顺序、目标 identities、owner/nonactor/input/kernel identities 及收费解释。分离的 SOURCE_PINS 与本审 JSON 固定所有已读来源。

这项诊断只区分固定曝光 train8/train9 的已有输出收益是否足以支持更好的 routing。它不解决 recursive C0/NDU，不证明 fresh population、四模态资源分配或 wall-time 收费；也不批准更新或部署任何参数。
