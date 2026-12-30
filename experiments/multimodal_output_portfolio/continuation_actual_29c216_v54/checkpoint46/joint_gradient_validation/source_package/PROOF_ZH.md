# 联合梯度有限验证：完整保存关系的证明域

本包是冻结 `8cd860734a7916d6ecab40a86a6be08f38075dde56ad225e04f1011471b11486` 的执行和完整保存读取后继。四个原数学模块与原 `REFERENCE_INPUT.json` 逐字不变。本文补全有限检查的逻辑，不把此前 source-only 记录改为 actual，不声称本包已运行。

## 1. 固定对象与一次完整计算

原图恰有十节点、十一条有向边、四个 affine 叶子、五个风险节点、一个 reset，三维共享参数。参数盒为 `[-1/16,1/16]^3`，现金/continuation 盒为 `K=[-1/16,1]`。两个请求在根使用固定 μ=(1/2,1/2) 的初始风险算子；这与外层线性期望不同，也不是可训练任务重权。初始 h=1/2、β=1/4，四个 flow 节点 h=1/4、β=1/2、γ=4/5；费用固定。

producer 只调用一次原 `jg_reverse.produce`：一个中心前向、一次反向、四个方向各两个步长的双侧前向，共十七次前向。方向为三个坐标向量及 (1,-1,1)，步长为 1/256 与 1/4096。另调用四次原 `jg_directional.directional`。它用 raw second moment 与整数二分，不读取 q/g，不导入反向模块。新观察器对原函数各调用一次、传回同一返回对象；它只保存参数、返回摘要及原根返回，没有额外求根、FD 或模型调用。所有被暂时包装的模块绑定在 finally 中恢复，并在成功返回前逐项确认。

另外固定一个十六原子 law 小表与一个五维 exposure 小表。调用次数显式为：law16 两次（一次直接、一次来自 law_vjp 内部）、law_vjp 一次、exposure_vjp 一次、softmax_seed 两次。它们不是新的完整图求解，也不是四个实际模态模型。其用途是覆盖相关项导数、T/A/I/V 到 T/I/A/V 置换和 actor 份额余切。

## 2. 完整前向值为何被保存关系唯一约束

对固定合法概率 p，令

\[
m=\sum_i p_i v_i,\quad s^2=\sum_i p_i(v_i-m)^2,
\quad S=\sqrt{1+s^2/h},\quad
G=m-h\beta(S-1).
\]

原图的每个风险节点满足 β·diam(K)<1。因此

\[
q_i=p_i\left(1-\beta\frac{v_i-m}{S}\right)>0,
\qquad\sum_iq_i=1.
\]

子值盒上的单调性允许用全体 lower 子值和全体 upper 子值形成 G 的上下界；与原全参数盒值归纳区间的非空交集保留。整个 Bellman 程序含固定费用或障碍时不因此现金平移；这里的现金平移命题仅用于原 G。

新 reader 不导入 producer，也不求平方根。对每个保存的 Q96 根区间 `[a,b]` 与精确 radicand 区间 `[l,u]`，置 ε=2^-96，检查

\[
a/\varepsilon,b/\varepsilon\in\mathbb Z_{\ge0},\quad
a^2\le l<(a+\varepsilon)^2,\quad
(b-\varepsilon)^2<u\le b^2.
\]

零上端单列。它们唯一确定下取整/上取整端点，而不仅要求某个任意宽区间包住根。这里所有实际 radicand≥1。producer 的 255 个区间和独立 JVP 的 40 个标量根返回均完整消费。新 reader 的根搜索次数为零。

点值方差由 reader 的 `Σp_i v_i²−m²` 重建，与 producer 的 centered sum 通过精确恒等式相等。seed 的区间方差按完整 pairwise 表达式核对；这一步不能把另一种较宽的 interval extension 强说成原字相等。每个 p、均值、方差、radicand、根、G、q、g、费用和最终值字段都被完整检查，拒绝额外/缺失字段。十七个前向均检查全部十个节点；不是只核 root。

## 3. 反向公式、共享节点与固定费用

概率扰动必须满足 Σ_i dp_i=0。可取 simplex 上的概率余切代表

\[
g_i=v_i-\frac{\beta(v_i-m)^2}{2S},\qquad
dG=\sum_iq_i\,dv_i+\sum_i g_i\,dp_i.
\]

同一常数加到 g 的各分量不改变合法切向导数。softmax 温度 T 固定时，logit 余切为 `p_i(g_i−Σp_jg_j)/T`。q 是子值余切，不能作为概率余切。

reader 另建 incoming-edge 列表，先求每个节点所有入边贡献之和，再传播。它不调用原 reverse，也不信任原 upstream。共享 continuation0 同时接 request0 的直接边和 request1 的 reset 路径，必须相加。reset 子值系数恰为 1；费用仅在本节点 offset 扣一次，不能再乘 flow γ。每个 affine offset 的总 Jacobian 与每个合法概率 Jacobian 均按共享参数坐标累积。所有十一条边与全部概率种子均核对。返回梯度在这个固定 exact-real affine-data 图上才有解释，不是 400-state、硬 codec、foundation tower 或真实 shared W 的完整梯度。

若以后 actor 控制 h 或 β，还须分别加入

\[
\partial_hG=-\frac{\beta(S-1)^2}{2S},\qquad
\partial_\beta G=-h(S-1).
\]

本轮二者固定，故原源码没有这些可训练 owner，不能静默加入并称同一实验。有限图中 max/actor 离散选择、支持和拓扑改变也未纳入原光滑导数；未来必须另行给选择或方向导数合同。

## 4. 两种方向核验的独立范围

四条 JVP 的 reader 路径直接核 m、二阶 raw moment、dm、d(second moment)、d variance，再核 `dm−β dvariance/(2S)`。它使用原 JVP 被观察到的两个端点根，而不是 producer 的根或 q/g。每个原 JVP 的十个值与方向导数记录均被检查。另逐项对照共享反向梯度与方向的点积。

对两个 FD 步长，完整 minus/plus 图都已核验。reader 独立按冻结命题递推统一的一阶/二阶界。令 B2 是整个参数线段上的 |U''| 上界，则中心割线满足

\[
\left|\frac{U(\theta+\delta d)-U(\theta-\delta d)}{2\delta}
 -D_dU(\theta)\right|\le\frac{B_2\delta}{2}.
\]

这是对导数 Lipschitz 界积分得到的有效一阶余项，不冒用未证明的三阶中心差分阶数。保存端点区间的割线再加该余项；全部八条必要交集都保留。区间相交本身不是完整梯度实现正确性的充分条件。本包较强结论来自每个局部公式、平方端点、共享边和全量字段的完整关系检查；仍不等于真实模型适配器的资格。

## 5. 十六原子概率及导数的另一条检查路径

固定四个 u=(1/4,3/8,1/2,5/8)，law 顺序 T,A,I,V，固定相关系数 c_TA=-1/2，其余五项=-1/16。令 z_j=b_j−u_j，对每个子集 S，保存质量表必须满足

\[
M_S=\sum_b P_b\prod_{j\in S}z_j,
\quad M_\varnothing=1,\quad M_{\{a,b\}}=c_{ab}u_a(1-u_a)u_b(1-u_b),
\]

其他非空 M_S 为零。这是 16 个完整约束。每个二列基 `(1,z_j)` 的行列式为 1，张量积可逆，故唯一确定 16 个质量。新 reader 不重新调用原 law 多项式。

对保存的第 j 个概率导数列，还核

\[
\sum_b (\partial_{u_j}P_b)z_S
=\partial_{u_j}M_S+1_{j\in S}M_{S\setminus\{j\}}.
\]

固定 c 的条件不可删。每列同样由 16 个约束唯一确定；单纯归一化不足以排除漏掉 centered factor 的导数。六个 c 导数列只作诊断，也用其 16 个矩约束核验；本轮不更新 c。

cotangent 取 atom ordinal/16。它等于四个 bit 的线性函数，故 law 顺序的四个概率梯度恰为 (8,4,2,1)/16。A/I 严格不同，使错误置换成为非空负例。份额 exposure 用独立固定 4×5 驱动矩阵，核 held、全部 drive seed、share seed 与 softmax 链；这些都是实数局部接口，未复现 RN64 左折及机器误差。

## 6. 八个负控制的准确含义

所有负控制是对已经完整核验的保存关系作确定有限字段替换，并调用与正确记录相同的严格关系谓词；它们不是另跑八个坏训练模型。每项保留原字段、替换字段、目标路径和实际 reader 拒绝。只捕获预期 RelationError，其他异常不算负例通过。

1. 用 q 代替概率种子 g；另保存 p=(1/2,1/2)、v=(0,1)、h=1/4、β=1/2 的解析符号反例：方向 (-1,1) 的真导数为 1，错误 q 导数为 `-1/(4√2)`。固定手给 `[7/5,3/2]` 平方核包住 √2，无新根搜索。
2. 删除非零叶子值路径的 upstream。
3. 将 reset 种子错误乘 4/5。
4. 用一条直接入边覆盖 shared continuation0 的总种子。
5. 将初始 G 的 q 换成固定 μ；外部期望确会用 μ，但它是另一目标。
6. 删除相关 centered factor 对 u 的导数，仅剩质量的 Bernoulli base score。
7. 把 law 顺序直接当项目顺序，遗漏 A/I 交换。
8. affine-data Jacobian 已是总导数，却重复增加一次叶子状态贡献。

这些错误全部有明确非零差别；reader 若发现某项原字段等于替换字段则直接失败，不能把空负例计入通过。

## 7. 运行来源与未来真正训练门

分离 producer 与 saved reader 两个 desktop 进程，唯一源码/namespace/normal。第二进程在算术前必须完整读取第一进程 ZIP、每个成员、原 normal/start/status/logs、receipt/report、source-before/after 和 root collection admission。所有日志用原 content 文本解析；不依赖可能舍入的 JS structuredContent。只认本任务实际 job，不能借旧 implicit actual 或父 source-only 文件作 success。

whole reader 不导入四个原数学文件或新 producer。两个进程各有绝对时限和单 CPU 上限。异常、拒绝或超限均保留可完成的原字前缀；close 期限直接退出，不伪承诺 hard kill 后必有完整归档。完整 PASS 还需真实 exit0、无 preservation error、原 stdout 与 receipt 全字相等、每个源/产物闭合。

下一真实 joint W/actor 接线仍有独立工作：实际 keep_live 状态、份额 seed 不能固定 quarter、ordinary J 的 actor-only 恒定目标、硬 codec/离散策略和原收费门。该小图的 actual 即使通过，也不能代替这些接口、原 paid J 与同目标 own-U 的真实端点严格改善。
