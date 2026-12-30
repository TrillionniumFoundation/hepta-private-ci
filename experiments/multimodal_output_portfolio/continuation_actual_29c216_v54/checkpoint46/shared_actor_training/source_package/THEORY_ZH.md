# 固定 W、固定 μ 的有限共享 actor 学习合同

本包是新的有限策略学习剖面 `ndu.fixed-W.shared-actor.finite-training.v1`。冻结的 DS `bfd325`、witness 路径 `7787a9` 及原数学 gate 原字保留。本包没有运行；所有实际结果为空。这里的可训练参数是一个共享的 5×9 整数 head，不是原共享 W、encoder、概率律或 ordinary J 的参数。

## 1. 固定对象和依赖

输入只能来自完整成功的 bfd325 producer、它的完整独立 saved reader，以及原 7787 提取器完整成功的目录。新输入必须经过独立 root 审阅；source-only 报告、尚在运行的进程或失败前缀不能替代这些实际前提。提取图保留两条实际 row、每个原节点及全部合法动作、原 hard reward、16 原子概率、同 parent 的子节点、cash、三个时钟、entry 和完整 realized history。目标中的请求权重固定为 μ=(1/2,1/2)。

最多 422 节点、452 合法动作，其中最多 26 个 flow 动作，至多 10 个非平凡决策节点、40 个合法分数。root 只允许原 U warmup；没有新增 root reset 或未保存的动作。节点 hard reward 和费用均是已准入的固定有理数。条件概率来自同一保存图，不随新 head 改变。普通端点的原 RESULT 全字保留；ordinary J 没有重新计算、替换目标或获得新的改善声明。

所复用原件和函数的精确 SHA 由 `COPY_MAP.json`、新 SOURCE_MANIFEST 及依赖自身的 7787 manifest 同时绑定。数学构造只复用原 `wa_risk.Work`；独立算术检查只调用原 `VERIFY_ACTOR_INTERVALS.py`。新保存 reader 不导入 trainer、proposal、actor 或 risk 构造实现。

## 2. 同一 NDU 目标与不变值盒

对正概率 p、子值 v，原聚合为

\[
 G_{h,\beta}(p,v)=m-h\beta\bigl(\sqrt{1+\operatorname{Var}_p(v)/h}-1\bigr),\quad m=p\cdot v.
\]

flow 使用 h=1/4、β=1/2 和外部 γ=4/5；初始两 row 聚合使用 h=1/2、β=1/4，不另乘 γ。二者不是未正则化的 mean−β·std。P=1/2000，cash cap=1/16，K=[−1/16,1]，向外 dyadic 网格为 2^−72。

在固定 p 下，

\[
 \partial_iG=p_i\left[1-\frac{\beta(v_i-m)}{\sqrt{1+\operatorname{Var}_p(v)/h}}\right],\qquad
 \sum_i\partial_iG=1.
\]

K 的直径为 17/16，所以 flow 有 15/32≤(∂iG)/pi≤49/32；initial 有 47/64≤(∂iG)/pi≤81/64。因此在 K 内的线段上单调、现金平移等变且 sup 范数 1-Lipschitz。此证明不宣称当前 β 在所有实数子值上满足全局 p_min 门。构造和 gate 都拒绝盒外 risk operands。

不变盒来自原现金可行性及 Stop 保留。以剩余现金 c 归纳：Stop 的 hard−emit−decision≥−c；reset 的 child−P−decision≥−c；flow 的 child cash 已扣 decision、flow 和 entry，且 γ≤1，故其下界至少 −c。所有费用非负、hard≤1，故上界≤1。root 再扣已记录 common fee 后仍≥−1/16。聚合在此盒内单调且保持常数，所以每个固定合法策略和所有合法动作最优值都位于 K。与 K 相交的是已经向外包住真实值的区间；不修改真实 hard 值或偷偷裁剪预测 operands。

## 3. 自己的 children 定义自己的策略值

令 θ 为共享 head，πθ 为其实际 first-max feasible action。每个节点的 own table 只使用同一 θ 在实际 children 上的 own table：

\[
 Q^\theta_s(\mathrm{stop})=H_s-c_{emit},\quad
 Q^\theta_s(\mathrm{reset})=V^\theta_{child}-P,
\]
\[
 Q^\theta_s(a)=\gamma\{G_{1/4,1/2}(p_s,(V^\theta_{child(a,j)})_{j=0}^{15})-c_{flow}\}-c_{entry},
 \quad V^\theta_s=Q^\theta_s(\pi_\theta(s))-c_{decision}.
\]

decision=P 当 remaining_flows>0，entry=P 当 entry_paid=false。初始 root 的 common fee 按原源再扣一次，随后以固定 μ 聚合成 U(θ)。每次候选评价同时记录 baseline、proposal 和 all-options optimal 三套不同 child table。最后一套对全部合法动作分别取区间 max，并逐节点与已保存原 teacher 的 optimal envelope 核同；它从不被替换成 own-policy upper。

原 `wa_risk.Work` 用 centered variance 和整数平方根生成 72-bit 外向见证。原 gate 用独立的 pairwise variance、平方不等式、完整子关系及价格时钟复核，不求根。给 gate 的原 source/参数/可见特征/推理记录全 pin 仍须由外层作实际来源与纯函数边界核验。

## 4. 真实共享的可部署 head

九维 x 是：常数、remaining_flows/2、remaining_resets、cash/(1/16)、entry_paid、physical_ticks/32、first_atom=0、first_atom=15、最后一条 realized transition 是 reset。mask 必须是原当前合法 mask。所有 x∈[0,1]。不读取 row id、target、hard reward、teacher、概率、未来子节点、输入内容或缓存特征来评分。

\[
 s_a(x)=\sum_{j=0}^{8}\theta_{aj}x_j,\qquad
 \pi_\theta(x,mask)=\text{原 action 顺序中的第一个最大分数者}.
\]

action 顺序固定 stop、flow:U、flow:TA、flow:IV、reset。Stop-only 节点直接 Stop。`at_inference.infer_head` 的完整函数边界就是九个有理数、mask、一个共享矩阵，没有文件读写。训练保存预测仍调用原 7787 的 `infer_current`，两者采用同一个明示线性公式；独立 saved reader 第三份分数循环对所有原节点核对该公式、first tie 和共同参数。这里不把九维投影称为 Markov 充分，也不证明未来未观察状态的 mask 可取得。

## 5. 十六轮有限训练定义

起点为 stop 行 [1,0,…,0]，其他四行全零。每轮固定先保存当前 origin 和两个待评估参数矩阵。原 teacher 标签是冻结 DS 原 `dynamic` 的 interval-max-lower 选择，严格称为启发式标签，不声称真实 Q argmax。

在每个非平凡节点，用当前 head 的其他合法动作中 first-max 作为 competitor；定义 margin=s_teacher−s_competitor，violation=1−margin。仅对正 violation 排序：violation 降序、row 升序、key 字典序。第 t 轮取排序表的 (t−1) mod N 项；N=0 则本轮 HOLD，不制造候选。完整排序表保存。

对选定节点令 z_j=1{x_j≥1/2}，所以 z_0=1。同一 origin 分别产生 η=1 和 η=2 两个候选：teacher 行加 ηz、competitor 行减 ηz，其余不变。没有 clipping、每节点私有参数、重采样或额外搜索。选定节点的这两个行分差增加 2ηΣz_jx_j≥2η，但这只是训练启发式，不能推出 U 改善；其他状态可能恶化。

最多每轮接受一次。已接受 r 次后每个词在 [−2r,1+2r]，因此最后候选和最终参数均在 [−32,33]，严格处于原接口 [−64,64] 内。32 候选上限不是通过截掉不利结果实现的：每轮的两个完整结果均保存，所有 HOLD 和未被选中的 eligible 候选都保留。

## 6. 严格的接受与终止证明

已验证的 current own 区间记 [Lc,Uc]，候选自己的完整初始值区间记 [Lp,Up]。唯一 eligible 门是

\[
 L_p>U_c.
\]

不使用 gate 另提供的加强差界、不用 teacher upper、不用 selected-own upper 代替 optimal upper，也不以整数参数改变等同于价值改善。若两个候选 eligible，选 Lp 最大者，完全并列取索引 0；否则 HOLD。两者均从同一 current 参数和同一 current own children 开始，candidate 0 不提前成为 candidate 1 的 origin。

由区间包围，接受时 U(θnew)−U(θold)≥Lp−Uc>0。有限次接受后，真实增益至少为所有接受步此正下界之和；未接受时参数不变。零接受意味着真实策略函数和目标值不变，直接区间相减仍可能显示跨零的区间，这不是实际下降。十六轮后无论改善多少均结束；不声称收敛、全局参数最优、连续策略最优或存在一个必然接受的候选。

计算、来源、预算或 gate 失败时，候选标 FAILED 并中止本次训练；保留已耐久的 PLAN、REGISTERED、完整前缀和 parent error。尚未完成候选不是 HOLD，也不补填结果。失败执行不得交给 success-only saved reader。不得自动重发 key。

## 7. 独立保存验收与运算范围

新 reader 全字读取训练的完整 OUTPUT_MANIFEST、每个文件、最后 receipt、真实 normal/start/status/logs、source before/after。receipt 绑定完整 output manifest。原 H content text 原字提取，u64 用 Python int；无 JavaScript 数字重序列化。

它独立实现九维投影、线性分数、排序、两行整数更新、first tie、16 轮选择及全部计数；不导入 `at_train/at_policy/at_witness/wa_actor/wa_risk`。每个已经保存的完整 risk witness 由原 gate 再次检查一次，输出仅忽略原 gate 的 elapsed 字段作逐字段相等核对。它不生成新根或新 witness。该过程是新增的保存算术检查，不能称为零算术。

每次评价有三套 26-flow 上界加三次 initial：最多 81 enclosure、162 point/isqrt、2508 centered-variance 项。33 次评价最多 2673 enclosure、5346 point/isqrt、82764 centered-variance 项。训练的原 gate 最多 33 次，独立 reader 的原 gate 另最多 33 次；每次 gate 最大 162 risk point、19440 pairwise variance 项。真实 relations 计数逐次保存。每个训练或保存验收阶段最多 82 次共享预测遍历、3280 dot product、29520 scalar product。无新 DS forward、native、codec、encoder、W、target 文件调用。

## 8. 实际资格与边界

这是可审查源码和正式待填合同，不是已运行训练。成功前提是原 DS 两原 archive/原 source 及独立 reader 均已实际合格，7787 extractor 已实际成功，新训练源及资源由 root 审查、真实 normal 获得完整实际结果，最后新独立 saved reader 也成功。所有这些 future actual 均为空。

固定 W、固定 hard 表上的离线策略学习不能宣称 ordinary J 的原严格双门已改写，不能宣称 shared-W 联合训练、真实模型梯度、HIA部署、推理时读取 target、统计泛化或任意 DAG 最优。它提供一个最小、有限、可复核的学习闭环，后续在线 actor 集成必须单独注册和资格化。
