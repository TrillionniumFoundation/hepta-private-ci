# 纯先验编辑的完整帧元数据：R0 最小合同与未执行参考

## 1. 固定来源与本片增量

源码审计固定仓库 TrillionniumFoundation/hepta-private-ci 的
431cbc500503849e9381e8a0124ac50b011de7fa。原 prior_edit_state_reference_r0
已证明有限模型的 joint 与累计证据 Z 迁移；本片直接保留其 prior_edit_exact.py
和 path_oracle.py 原字节，未重跑原 252 迁移、248 交换式或 12,000 历史面板。

新增的是最后条件因子、观察前预测、raw prior 总量、原历史绑定和整对身份的合同。
当前所有新参考/测试均 authored_not_executed；仅允许源码语法/字节检查。
没有 HIA/native、训练、新样本、模型安装、owner 写入或新 Rust 门。

两个范围严格分开：

1. frame_metadata.py 对原有限 Fraction State 增加完整数值元数据。
   使用原 replace_prior，返回纯数据提案，不输出 GPSTATR0 字节。
2. packed_prior.py 读取真实 1,712 B 模型布局并逐运算重建 offset144 的
   binary64 word。它不把有限两节点夹具称为 33×33 Gaussian 求积资格。

完整 F64 状态转换核、误差界、现有 CellJournal 版本化安装仍是后续工作。
本片不能使旧 V1 request/Seed/Observe 接受新模型。

## 2. 原字段的精确含义

| 字段 | 当前 V1 含义 | 纯先验编辑要求 |
| --- | --- | --- |
| 16 | 已消费观察数 t | 不增、不 reset |
| 32..64 | opaque model tag | 绑定新完整模型，不能只替 tag |
| 64 | 原二元历史位 | 原样保留，不能追加或改观察 |
| 72 | 数值 model generation | 来自原选择/owner 的显式目标，不能自动造 |
| 80 | numeric sequence；当前 checkpoint 强制等于 cursor | 保持 t，不能抄 event revision |
| 88..120 | 原请求携带的前像 frame digest | 新迁移域必须说明谱系；本片不伪造新的普通观察前像 |
| 120 | 完整发布标志 | 不能先设置后补齐内容 |
| 128 | 末步 raw conditional normalizer；seed 为 1 | 精确概率模型用相邻比或末步逆 Bayes；F64另审 |
| 136 | 原观察前正发射预测值；seed 为 1/2 | 精确模型用新前缀或末步逆 Bayes重算；不复制旧值 |
| 144 | seed 的原 rounded-product/pairwise raw prior sum | 按新 packed 模型重建 |
| 152 | 保留 0 | 不复用为私有迁移 flag |
| 160..17584 | 2178 个有序 joint mass word | 完整迁移；两个小信号口不能替代 |

来源：codex-rs/hepta-neuron/src/gaussian_pairwise_frame.rs，
blob f4169e0e8bbce48558e8bcbd9e3a9182860ab810；
hia/gaussian_pairwise_frame.hepta，
blob 4c21386b491a3f01dbed257f515b604cd71a163c。

原 State.evidence 是累计 Z，而生产 evidence_bits() 在128仅是 c_t。
本片名称分开，不能把该两者相互传入。

## 3. 精确迁移恒等式

设 i 是固定参数节点，s 是隐藏符号。动力学、发射和节点顺序不变，
旧归一先验 π、新归一先验 π′，且 π′≪π。定义 r_i=π′_i/π_i，
R_u=Σ_(i,s) r_i μ_u(i,s)，其中 μ_u 是同一原历史前缀下的完整旧 joint。

在当前历史新证据为正时：

- μ′_u(i,s)=r_i μ_u(i,s)/R_u；
- Z′_u=Z_u R_u；
- c′_t=c_t R_t/R_(t−1)，t≥1。

最后一式来自 Z′_t/Z′_(t−1)，不能省略前缀归一项。
在此精确随机模型中，新136为重权后的 μ′_(t−1) 按原 transition→emission 顺序得到的正观察概率。
t=1 之前没有 hidden switch；原 advance/summaries 已明确这条顺序。
对于实际末符号+，c′_t等于新136；对于−，c′_t=1−新136，均为精确实数结论。
t=0 保留 c_0=1、forecast_0=1/2；没有一个人为的 t=−1 prefix。

代码直接从 joint 算 R_u。原参考的累计 Z 只作为独立一致性 sidecar，
并不要求从生产帧128恢复累计证据。

若用未归一原权重 a_i 和 a′_i，令 S=Σa_i，S′=Σa′_i，
则归一先验比为 r_i=(a′_i/a_i)(S/S′)。
直接用 raw 比得到的 R~_0=S′/S，而非1；
Z′_u=Z_u R~_u/R~_0。条件因子的相邻比中这常数会消去，
但首步也必须保留正确的 R~_0。不要把它与144的 rounded native sum混同。

### 一个必须失败的旧算法

两个节点 (p,h)=(3/4,0),(3/4,1/4)，旧 raw prior=(1,1)，新=(3,1)，
历史(+,+,+)。独立隐路径分数为：

- Z_2=19/64，Z′_2=39/128，所以 R_2=39/38；
- Z_3=49/256，Z′_3=105/512，所以 R_3=15/14；
- c_3=49/76，新 c′_3=35/52，新136也是35/52；
- 错误的 c_3 R_3=105/152，既不是新条件因子也不是新累计证据。

这只是事前固定数学反例，h=0属于原有限参考域，不称通过当前Gaussian
正 h 数值准入。新独立 oracle 从原隐藏路径质量分别求 Z_t、
Z_(t−1)、Z(x_<t,+)；不调用 replace_prior、advance 或迁移公式。

## 4. 144不能用另一个“等价求和”代替

原 gp_seed 先依固定 i,j 顺序生成1089个
a_ij=RN(wp_i wh_j)，再执行原 gp_pairwise 邻接相加/奇数尾项直传的RNE树。
144保存该树输出 S_native；seed joint 则继续按原除法、乘1/2顺序舍入。
本片 helper 用整数/Fraction实现每一步 RNE，不借 host float 或 math.fsum。

因此以下量一般不同：Σ精确(wp_i wh_j)、Σ已舍入乘积、一次舍入的精确总和、
原树 S_native、seed joint 在实数意义下的总和。不能相互替代。
纯 prior 只允许数值节点/互补数组保持原字节；rule/tag 内容声明可随新权重
更新，但完整1712字节和对应原规则材料必须被原 selector/Artifact 验证。
helper只核结构，不证明调用者提交的rule声明真实、Gaussian次数足够或材料已被采用。

本片 packed 负例拒绝零权重、改节点、改互补关系、改布局和改全模型却复用旧tag。
有限参考可以表达零先验/确定发射；生产Core具有正权重和正正规mass的更窄范围，
故有限“删支持可计算”绝不授予V1零mass输出资格。

## 5. 正发射下可以从当前完整后验反推末步

对相同精确随机模型，设 ν′_t 是观察前的完整预测分布，L_y(i,s)>0
为真实末符号y的发射 likelihood。由 μ′_t=L_y ν′_t/c′_t 及 Σν′_t=1：

- c′_t=1 / Σ μ′_t/L_y；
- q′_t=c′_t Σ μ′_t L_+/L_y。

这条式子不求转移矩阵逆，h=1/2 的奇异转移也不阻断。
undo_last_observation 只读取新完整 joint 和原末符号，未调用 prefix/replay。
原V1 history word64在第cursor−1位给出该符号；在本有限参考中history是
完整原±1元组。传入任意caller sign不构成来源认证。
t=0仍按seed规则；存在任何零发射likelihood时本条保守拒绝。
保留零发射坐标的后验0不能恢复它在观察前丢失的质量。

因此原前缀是本片第一条迁移/来源校验路径的充分条件，不能宣称是
所有精确正发射模型的数学必要条件。第二条只做数值交叉核验，
不替代同owner原历史的身份绑定。独立hidden-path oracle同时核两条。

### 不能把这条恒等式直接当作原F64执行的逆

原p在(1/2,1)且pneg=RN(1−p)，减法满足Sterbenz条件，故
p+pneg在精确有理数解释下等于1。h<1/2，hn=RN(1−h)则不一定精确互补。
另外原gp_step的乘加、pairwise和除法逐次RNE，保存joint总和只在原容差内。

即使仅将stored words解释为精确系数，也须区分概率模型和未归一的
转移系数模型。若后者t≥2的对称列和为S_h=h+hn、旧prefix总量为1，
给定正当前质量τ，记M=Στ、D_S=Στ/(L_y S_h)、J=Στ L_+/L_y，则
精确系数模型可取c=M/D_S、q=J/D_S；t=1令S_h=1。
这是从原转移每个参数节点的总量关系推导的另一条精确实数说明，
不涉及求逆T。它尚未计入本片参考执行，也不是恢复原RNE轨迹的证明。
真实rounded prefix总量/各步舍入可能进一步改变其前提。

本片primary仍为原归一Fraction模型；没有用该系数公式冒充
native迁移算法。F64重权一般不与从新seed重新执行原F64程序逐位交换。
后继必须明确选择“新定义的有界迁移语义”或“原fresh replay逐位等价”，
并给相应误差/反例/实际原生资格；不能由本片Fraction通过推定。

## 6. 不可变提案必须携带什么

frame_binding.py只产生一个不可变BoundProposal数据对象，没有setter、
文件写入、writer、dispatch、许可或业务receipt。

原SnapshotClaim完整包含owner_identity、scope、definition、source_frontier、
model_digest、checkpoint_digest、previous_checkpoint_digest、frame_digest、
generation、writer_epoch、revision、last_observation_micros、pending和fenced。
before是完整有限模型、完整joint、全部历史及128/136/144语义字段。
TargetClaim明确绑定原selection内容digest、目标完整模型digest、目标definition和
显式目标generation；本代码不会生成有效选择证据，只把声明绑定一起。

前缀路线还保存原prefix的完整SnapshotClaim与完整ExactFrame，核同owner/scope/
definition/source_frontier/model/generation、原checkpoint前像、严格较早revision、
不晚于当前的观察时钟，以及真正相邻advance边。prefix writer_epoch是原历史值，
不假装它属于当前epoch。这里只核该一条相邻边；整个历史认证依原owner来源。

重验证比较完整expected/current claim；pending/fenced拒绝、任何scope/epoch/
model/frame/checkpoint/revision/time漂移拒绝；整对任一组件独立换字拒绝。
writer revision独立于numeric cursor与sequence。夹具刻意用1000+7t的revision，
不会把Expired/Cancelled或failure终态增加的revision当成新观察。
cursor/history/sequence和原last_observation时间不被迁移重置。
此处没有发明新的deadline或尝试余额；原owner仍必须保留原D、费用与UNKNOWN事实。

当前原CellGaussianCheckpointV1要求checkpoint.sequence=frame.cursor+1，
原kernel只接受Seed/Observe；header绑定immutable definition。
普通witnessed_checkpoint/parent fence走CellDecisionReceipt域，
不能替Gaussian committed receipt。现有多child shared genesis也不能无改动
接一个模型迁移。因此真实采用需由原单writer新增明确版本化的Gaussian
export/genesis或migration event，核真实Committed且当前checkpoint、完整前像/
目标来源/selection、无pending及原fence，并在一个持久事件中原子绑定新model、
generation、完整frame与两侧receipt。写入歧义必须保持原owner的未知/围栏语义。
本片不实现该事件，也不将可构造SnapshotClaim当已认证source。

## 7. 冻结的轻量资格计划

只执行新独立参考一次，不执行原verify_prior_edits.py，不跑HIA/native/Rust、
provider/model、训练或新统计样本。

- 7个完整迁移案例：同两节点历史空、+、−、++、+−、+++，另一个h=1/2的
  奇异转移案例(+−+)；6个非seed案例同时核当前后验末步反推。
- independent original hidden-path oracle共148条显式路径访问，读取
  Z_t、Z_(t−1)、Z(x_<t,+)；原State递推/重权与path枚举实现分离。
- 32个命名拒绝：前缀错位、累计Z混入、动力学变化、支持扩张/零新证据、
  inverse零likelihood、原source/owner内容漂移、混拼提案、opaque tag/packed域。
- 真实1712布局的两份synthetic权重夹具只核RNE乘积/原pairwise树以及两个ties；
  不给其重复节点/合成rule声明任何Gaussian材料资格。

原依赖两件源码逐字固定，新的6个Python模块均无__future__ import。
每文件≤32KiB、输入≤8节点/8历史、分数输入分子分母≤2048bit。
执行器固定Linux、完整Python版本及二进制SHA，单核affinity；
CPU soft20s/hard21s、地址空间256MiB、wall30s、单文件4MiB，
RESULT/FAILURE各≤1MiB。timer持续到RESULT fsync+目录fsync、末尾wall复核后。
只能由真实outer exit0、RESULT存在且原FAILURE不存在联合接受；
结果内elapsed/CPU是出版前值，外层完整耗时另保存。
任何失败保留原件，不修改输入后暗重跑，也不重试原native。

## 8. 关键原owner源码索引

- 原Gaussian checkpoint c0b28161d80def0751bf00a544fa54c5437fe4e5：完整模型/帧配对与sequence约束。
- 原Gaussian owner 1e6046d911dd31e68fae6893536c2a53907648b3：独立pending/receipt、Committed与拒绝终态分离。
- 原只读export f7c96c9a93cf8000dc5a835277156f056f6fb7d7：witnessed_checkpoint仍查询普通lookup。
- 原parent fence ab70a142eaba8a42a5a2fa9d0ca86a33d515ddee：核原snapshot后查询普通lookup。
- 原shared genesis accca6f6e2add8628b596ddaa3c2ae194e339c4f：read_retained_payload严格要求2..MAX targets。

完整21项固定来源、字节数和SHA在SOURCE_INDEX_R0.json；本报告没有将源码阅读当执行通过。
