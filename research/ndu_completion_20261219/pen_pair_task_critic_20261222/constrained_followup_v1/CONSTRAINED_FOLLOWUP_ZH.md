# PEN 质量失败后的有限条件回退：证明、范围与下一训练缺口

状态：source-only；新 8 例和保存数据消费者均未执行。原科学 H=1、QUALITY=false 永久保留。
本包只复用已实际 fit512 的冻结 ridge 和已经付费生成的输出，不重放 5,888 sessions，不重训 generator，不计算新 exp。

## 1. 已核原件及实际问题

原 FIT/QUALITY：ecc0fceb7bf7c64b37788bc76e6046df90f62bdd，
research/ndu_completion_20261219/pen_pair_task_critic_20261222/numpy_science_actual_v1/。
QUALITY 为 167,052 B / SHA256 3b1d32851200d96c71aff14dd0e0c3916497366e791ac156a7826e3b89ccb2eb。
原 science RESULT 为 373,560 B / 6e5b807c2c8edde61f6d0026ae561cf5255734f0021eaed3c6bdb27b469a2c1d。
已接受只读 reconciliation：09b8d148ba24ffdeb92530a4bbefe520a3a14cf7；
它只闭合旧输出字节和 live-sample receipt 差异，不改变旧 H 的 exit 1 或质量结论。

原菜单为 a0=(8,4)、a1=(6,6)、a2=(4,8)。公共计算前缀为 (4,4)，不是第四个菜单。
每次请求含两份真实 PenDigits 16 坐标输入；不是 USPS。所谓 prefix 是在已知完整输入上暂停计算，
不是未来坐标尚未观察的统计过滤。

256 个已经暴露的 test pairs 的每输出错误数：

|策略|左错误|右错误|联合正确数 0/1/2 的直方图|
|---|---:|---:|---|
|a0=(8,4)|59|232|53 / 185 / 18|
|a1=(6,6)|230|232|210 / 42 / 4|
|a2=(4,8)，原 calibration baseline|230|41|35 / 201 / 20|
|原 learned|144|120|33 / 198 / 25|

learned 选择次数为 [113,2,141]。其 joint moment 改善不能抵销第二输出错误支持
40625/131072 > 0；因此原 QUALITY=false 是有意义的约束拒绝，而非 receipt bug 导致的质量误判。
原 numpy_science 的唯一收尾 bug 与这个真实科学负结果是两个独立事实。

完整原科学核已读：
pen_pair_critic.py 6c241e3130bb28a6cd6ced4d7a377ed2a72f62ad；
pen_pair_verify.py 5150e3dbbdd4f4aac245beb70a10b3a86d83aa98。
ridge 的 mean/scale/系数仅由 fit512 训练，目标是按联合正确数取 1、exp(-5/2)、exp(-5)；
没有单独训练两个输出的错误风险。576 slopes、384 normalization values、3 intercepts 已冻结。
actor v4 index 6da811132ce18df90352f8b4b2d60bc96c406d5f 的一次 alpha=1/8 仅更新三截距，
也优化 joint surrogate；两个输出约束要靠后面的真实 gate，不能从 joint loss 下降推出。
该 actor 在本包不执行、不改动，其旧 H0/science_run_v3 消费路径也不被冒充为当前 H1。

## 2. 常量整策略混合：精确无改善证明

令 w0,w1,w2,w3 >= 0、sum w=1，分别对上表四个完整策略作与输入无关的抽签。
令 d2 是右输出 candidate error minus a2 error。均匀样本分布属于
W_epsilon={(1-epsilon)u+epsilon nu:nu in simplex}，包括 epsilon=1/512。
故任意通过该右输出 hard gate 的混合必须满足

    E_u d2 = (191 w0 + 191 w1 + 79 w3)/256 <= 0.

每个非 baseline 系数都严格为正，因此 w0=w1=w3=0，w2=1。
这是可行集证书，不依赖 exp 外包宽度或目标选哪一个 root moment。
它也适用于只含原三固定动作的子目录。baseline 的两个错误差恒零，但没有严格 objective gain。

特别地，原 learned 与 baseline 的常数 backoff alpha in [0,1] 有
support(alpha d2)=alpha*40625/131072。只有 alpha=0 可行。
不能通过足够小的常数混合把原正违规抹成非正。

还可给 uniform-moment LP 的显式对偶：记每列真实终端 moment 为 M_a in (0,1]。
对右输出 uniform 约束取 lambda=256/79，其余 hard rows 的乘子为零，z=M_2。
则 M_a+lambda*c_a >= M_2 对每个非 baseline 成立，因为 c_a>=79/256，M_a>0，M_2<=1；
baseline 行等号。若仅显式列出 256 个 robust 顶点，给每个右输出顶点乘子 1/79
等价于此 uniform 乘子，因为所有顶点的平均仍为 u。
于是 primal baseline 与 symbolic exact dual 同值；M_2 的认证区间直接由已保存三 atom 得到。
本包不用 LP solver，不重新计算 exponent。

该证书没有排除 w_a(s) 或确定的观察前缀策略：
不同输入上的选择权重不再从 sum_i d_i 中提出，191/191/79 不能充当条件策略系数。
反之，本包 16 个纯规则若全部失败，也只排除这些纯规则；不排除其混合、其它合法观察策略
或重新训练 decoder 后的新完整策略列。禁止把有限目录结论升级成全控制问题无解。

## 3. 本包冻结的 16 个条件 backoff

沿原 fit512 artifact，读取真正共同四点的 192 个 F32 状态字，调用原 sequential F64 critic。
三 score 仅作排序，不是经校准的真实条件 moment 或错误风险上界。
控制器唯一输入为三个原 F64 score words，既不接 label、ID，也不接未来已付费输出。

先用原最低 index tie rule 得到 a*=argmin_a score_a。
若 a*=2 则保持 a2。否则定义 exact dyadic margin score_2-score_a*。
对 a0/a1 分别取阈值 t0,t1 in {0,1/32,1/8,+infinity}：
margin >= t_a* 才接受 a*，否则回退 a2。共 4x4=16，rule_id=4*index(t0)+index(t1)。
rule 0 等于原 greedy；rule 15 恒为原 baseline。
正负零在 exact 值上相等，但源 F64 word 和 critic 全字节身份仍保留。
非 finite word 拒绝，不饱和、不以新浮点减法替代 exact 比较。

该变更保留三种实际完整 continuation 输出和原 shared-prefix 模型状态。
保存目录计算不等于已运行新 native 控制器。未来真实执行仍须验证：
同一前缀 score words、同一 exact threshold/tie、原预算不重置、选中后真实两 paid Emit、
所有额外 critic/controller/加载成本。没有新的 root coin。
每次实际 actor 所需原 critic 6 维工作 [192,192,192,576,576,2] 与 exact margin 工作不能填零。

## 4. 原质量门的精确同 mu 计算

固定数据集 n，epsilon=1/512，
mu^(i)_j = 511/(512n) + 1{i=j}/512。candidate 与 baseline 必须用同一个 mu。

每输出 j 的逐行错误差 d_ij in {-1,0,1}：
    max_mu sum mu_i d_ij = [511 sum_i d_ij + n max_i d_ij]/(512n).
两门均要求 <=0；不改成比较两个 worst 值的差，也不用两个独立 mu。

令 k_i in {0,1,2} 是一对真实输出联合正确数，E_k=exp(-5 k/2)。
本包仅复用原已接受的两个 exp160 外包，E0=1：
(-5,2) 和 (-5,1)，0 新 exp、0 log。
对顶点 r，先合并相同完整 exponent argument 的带符号系数

    c_rk = [511 sum_i(1{k_new_i=k}-1{k_base_i=k})
             + n(1{k_new_r=k}-1{k_base_r=k})]/(512n).

若 c>=0，用 c*lo,c*hi；若 c<0，用 c*hi,c*lo。求和给该同 mu 的差区间 [L_r,U_r]。
同一 atom 的正负质量必须先抵销；baseline 自差严格 [0,0]，不是两个区间独立相减。
认证 joint 严格改善要求 max_r U_r<0。若 max_r L_r>=0，已排除全顶点严格改善；
其它情况标 interval_unresolved，不能当通过。
最终 quality = strict joint moment gain AND two weak error nonincrease。

因为 baseline/candidate moment 均在 (0,1]，当 max U=-delta<0，
所有这些 mu 下 CE_new-CE_base >= delta/5；这是 -log(1-x)>=x 和 M_base<=1 的直接结果。
uniform ratio 的界只作附加诊断，不替代逐 mu gate。
任意相等原子、常量零差都不构成严格 gain。
这些是终端 eta=5 entropic root moment；不是一般递归 NDU、停止算子或时间一致 ambiguity。

## 5. 数据流冻结及失败语义

1. 原包与本包 source、实际 input pins 先固定。run_saved_backoff 第一项动作是通过原 writer
   create-only 冻结 FAMILY 的完整字节并全读回；在此之前绝不调用 read_saved。
2. 37 个固定输入包括 data 5、原 science 30、实际 reconciliation RESULT/MF 2。
   元数据准入明确接受“只读 support 已成功 + 原科学 H1/QUALITYfalse”的组合；
   不是把旧 failure 换成 completed=true。
   读取的是原12,285,399B teacher stdout/6,307,381B test stdout 的原 shards 与 footer，
   不 JSON 重写替代其 stream identity。
3. 全部 teacher1280 行以原 Teacher 校验，包含原 fit512 和 cal128 的已付费 stop4/6/8。
   本包不重新 fit。128 个 calibration scores 用原顺序 F64 计算逐字匹配原 FIT。
4. 仅在 cal128 上枚举16目录，按原三门认证。选择有通过者中
   (worst moment delta upper, uniform candidate moment upper, rule_id) 字典序最小者。
   再通过原 writer 冻结选择和整个 calibration 结果的 pin。
5. 无通过者：记录 baseline15 fallback、strict improvement=false，八份 test shards 一份不读；
   不自动扩大阈值目录、不执行 actor 更新。
6. 有通过者：仅此已冻结规则进入 exposed-test256。原 Test 用旧 critic 重新检查
   256 个原 reference score words，并逐字联结原 classes/operations/QUALITY；
   新规则只从原三 fixed-menu 结果选列。最后按同样 gate 诊断，失败原样保存。
7. 每次读取/冻结最多尝试一次；第一异常保存在 work 的 phase/type/message 和完整 partial prefix。
   没有重试模型、换 key、修改旧文件的代码。最终 Reader/Epoch/输出完整收尾仍由原 caller 负责。

历史 cal128 与 test256 已暴露。新 FAMILY 在本消费者任何读取前冻结，只保证这次程序的
选择顺序；不能让旧暴露历史消失，不能称本次 retrospective proposal 为从未看过 test 的预注册。
元数据准入会读取原 QUALITY 和全 LABELS 的固定字节；选择函数只拿 cal 行。
test shards 的延迟读取不是统计独立性证明。要得独立质量结论仍需另立未受选择影响的数据。

## 6. 有限样本界的准确适用范围

以下是可使用的条件定理，不是当前数据的置信结论。
假定一个 K 个完整政策的目录（含所有 decoder/critic/阈值及比较 baseline）在 calibration
独立 iid 样本前已固定；每个 paired metric difference d in [-1,1]。
Hoeffding 单侧界加 union bound 给概率至少 1-delta 同时对 K*J 个政策/指标：

    E d <= sample_mean(d) + sqrt(2 log(K*J/delta)/n).

因此在该事件上，用 calibration 任意选择目录项仍可使用同一个上界。
在该目录上作常数 convex mixture，也可线性组合这些同时上界。
若 baseline 从同一 calibration 的三候选选择，必须把所有可能 baseline/规则组合纳入
统一目录，例如最多3*16，而不能只对事后选中的 baseline 套16项界。
若同一 calibration 同时训练这些规则/权重，前提不成立，须独立数据或另行分析。

这只控制 iid 平均风险。对总体污染半径 epsilon 的鲁棒分布，
sample max 不是未知总体 essential supremum 的上界。仅凭 [-1,1]，可用更保守的

    (1-epsilon)*(sample_mean+t) + epsilon*1

控制总体 worst-case difference；不能把本包有限经验 support 直接称总体鲁棒保证。
两个 metric 的 paired observations 使用同一 context；不拆成独立边际准确率相乘。
当前曾暴露的数据/模型历史不能满足上述 fresh-selection 假设，故输出
independent_generalization_passed=null。不给伪造的置信水平或总体增益数。

## 7. 比 policy-only 更根本的下一缺口：stop-conditioned readout

已完整读原 point 源 b421c3b84f95dacabecfe573ca8bff83eb82b56d，
其 emit/emit_inner 明确构造48维 phi_k=(sum_k/8,last_k)，支付24除法和480 FMA，
随后关闭 session。k<8 的 readout 是显式新 prefix profile；不是原8点训练准确率保证。
因此6/6 的错误230/232和完整端8点的59/41构成一个实际可测的停止时刻 readout 缺口。
这些计数不证明唯一因果；不能先把 sum/8 改成 sum/k 再称原模型无变化。

若本16目录仍无可认证方向，下一阶段应先固定独立的新 decoder 训练方案，而非让
controller 在差的6点输出间做无限搜索。最小来源是 teacher 中 stop4/6/8 的已存
sum/last F32 words，以及仅 fit512 pairs 对应的1024真实 digit labels。
可预先固定三个 stop-conditioned 48->10 线性 readout（含 intercept），
只在fit上训练并一次冻结，cal仅控制/接受。原动力学核、原模型字节和原输出保留。
新权重不能装进旧模型而沿用旧SHA；新的 paid decoder 算法、F32/F64转换、tie、
target/regularization、运算/加载预算、Rust数值与输出一致性须独立冻结。

本包不执行此训练，不写新 head、不假设新收益。原 teacher 的 state 已在 Emit 后关闭；
从 saved state 算新 decoder 仅是离线候选，不能免费恢复可续行的 session。
新 decode 将改变菜单完整输出和 joint targets，随后必须重建/训练其 critic，
再检查相对于原 baseline 和新固定菜单的逐输出约束及所有真实费用。
沿原 Owner 和 paid-output 接口即可推进，不需另造调度框架。
