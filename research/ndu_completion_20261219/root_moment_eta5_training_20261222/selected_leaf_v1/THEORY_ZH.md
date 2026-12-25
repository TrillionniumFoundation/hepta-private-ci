# 固定 320 叶根 moment：按计算成本分配的无偏梯度采样

**状态：理论与算法候选；没有修改或运行训练、模型、AD、H 或 Git ref。** 本文只针对已读完整源 S1–S5 的有限动态树与原 root_moment_eta5 目标。附录的有限有理数/成本核算由会话 JS 执行；它不是模型或采样训练资格。现行全枚举 600 步、旧结果、物理路径预算、外部评价和约束门均保持。新的采样 proposal 是计算实验的分配律，不是替换原控制策略的物理概率。

## 1. 原目标、两条导数与适用范围

固定有限输入权重 \(\mu_x\ge0,\sum_x\mu_x=1\)，叶集按 STOP/T/TI/I/IT 分为 \(10/100/100/10/100\) 叶。原质量为 \(g_{xl}\)，原固定物理叶成本为 \(c_l^{\rm phys}\)，令
\[
R_{xl}=g_{xl}-5\cdot10^{-6}c_l^{\rm phys},\quad
f_{xl}=p_\theta(l\mid x)e^{-5R_{xl}},\quad
M(\theta)=\sum_x\mu_x\sum_l f_{xl},\quad J=-\log M/5.
\tag{1}
\]
以下向量只含原训练臂中允许更新的参数。在图可微且所有向量有限处，
\[
h_{xl}:=\nabla f_{xl}
=e^{-5R_{xl}}\{\nabla p_{xl}-5p_{xl}\nabla g_{xl}\},\qquad
G_x=\sum_lh_{xl},\quad G=\sum_x\mu_xG_x.
\tag{2}
\]
成本 buffer 固定，所以没有 \(\nabla c_l^{\rm phys}\)；但费用仍在指数中，期望物理成本仍有 \(\sum\mu_xc_l^{\rm phys}\nabla p_{xl}\)。概率项和生成器回报项都不能删。S1 的 selected-probability、confidence、actor、generator、skip 连接都属于这条链，不能因抽了一条路径就 detach 其共享 encoder 或策略概率。

本图在 sort/top-two 并列点未必经典可微；此时最多证明对**固定 AD 规则所定义的每叶向量和**无偏，不能把它改称经典梯度。有限和不需要无限支持的交换极限；非有限值拒绝后也不能把缺项记作零。

\(\nabla J=-G/(5M)\)。本文估计 \(G=\nabla M\)，与现有新 loss 直接最小化 M 一致；用同批随机 \(\widehat M\) 除 \(\widehat G\) 一般会引入比值偏差。无偏梯度也不保证 Adam 轨迹、600 步结果或物理九门与全枚举相同，更不是免反向传播的方法。

## 2. 条件无偏：先固定 proposal，再抽样

令 \(\mathcal F\) 包含已消耗的训练历史、当前 \(\theta\)、本批输入及本批开始前的 pilot。对每个 x，选择已知真实抽样概率 \(q_{xl}\)，要求 \(q_{xl}>0\) 覆盖所有可能 \(h_{xl}\ne0\) 的叶。条件于 \(\mathcal F\)，独立抽 \(L_1,\ldots,L_n\sim q_x\)，则
\[
\widehat G_x={1\over n}\sum_{s=1}^n{h_{xL_s}\over q_{xL_s}},
\qquad E[\widehat G_x\mid\mathcal F]=G_x.
\tag{3}
\]
证明只是 \(\sum_lq_{xl}h_{xl}/q_{xl}=\sum_lh_{xl}\)。允许 q 依赖历史、当前输入，甚至已计算的当前参数函数；关键是采样使用的概率正确，反向时把分母视为常量。对应标量 surrogate 为
\[
\widehat L_x={1\over n}\sum_s{p_\theta(L_s\mid x)e^{-5R_\theta(x,L_s)}
                                  \over {\rm stopgrad}(q_{xL_s})}.
\tag{4}
\]
索引与 proposal 分母不求导；分子的 p、R 和共享 draft 全部保留梯度。若直接对 q 求导而不另加正确的抽样分布导数，额外项 \(-\sum_l f_l\nabla q_l/q_l\) 一般不为零。

**轨迹版本。** q 可按合法前缀条件概率相乘；应使用完整叶 proposal 概率，不能只除最后一个 token 的概率。若 q=p，(3) 等于 \(e^{-5R}(\nabla\log p-5\nabla R)\)，但建议实现 (4) 的直接 p 形式，避免零/下溢时除 p。仅对抽到的 \(e^{-5R}\) backward 会漏概率项。历史叶表也可直接抽合法叶编号，再只计算该叶所需前缀；不需要先算当前全部 320 个 p。

若同时非均匀抽 context 与叶，联合律 Q(x,l) 的估计量是 \(\mu_xh_{xl}/Q(x,l)\)。**最小实现不改原 context 批次**：仍用原 600×64 索引表，仅在每个批次位置内抽叶。固定批次下 (3) 已成立；只有额外满足原输入抽样的独立均匀条件，才能再对批次取期望得到全 1078 输入梯度。保存的一张固定批次表本身不是无偏性实证。

## 3. 当前树的可实行起点：五路分层、每路至少一叶

记五个互不相交的叶层为 \(\mathcal L_a\)，大小 \(N_a\)。各层选条件 proposal \(q_{xal}\)，在层内抽 \(n_{xa}\ge1\) 个独立样本，层间也独立：
\[
H_{xa}=\sum_{l\in\mathcal L_a}h_{xl},\qquad
\widehat G_x=\sum_a{1\over n_{xa}}\sum_{s=1}^{n_{xa}}
                         {h_{xL_{as}}\over q_{xaL_{as}}}.
\tag{5}
\]
这里是五层之和，**没有再除以 5**；q 是层内概率，不含物理 route mass。每层均匀时，一个样本的权重是 \(N_a\)。这对全部 320 叶保持覆盖，且一次小批 loss 累加后可只调用一次 backward；若为 pilot 另算逐叶梯度，必须另外计费。

S1 的 forward 线性 MAC 可以逐层重算：

| 路径 | 原物理叶成本 | 共享 draft 后的路径余费 |
|---|---:|---:|
| STOP | 6080 | 288 |
| T | 9568 | 3776 |
| TI | 14496 | 8704 |
| I | 11296 | 5504 |
| IT | 14496 | 8704 |

共享 draft 为 encoder 的 4608 加两个 heads 的 1184，共 5792。表中物理成本仍原样进入 R；**训练时共享 draft 不得把奖励里的 BASE 删除或分摊**。所有路径仍处于原 18000 物理预算内。

全枚举每输入线性前向为
\[
5792+20(3200)+110(4928)+120(288)=646432.
\]
每路一叶且只共享 draft、其余即使重复前缀也重复计费，确定上界是
\[
5792+(288+3776+8704+5504+8704)=32768.
\tag{6}
\]
所需 softmax 的全部 10 个 logits、合法 action 分母和 confidence 仍必须计算；不能只算抽中的一个 logit。32768 只计原定义的**线性前向 MAC**，不是包含 sort/softmax/exp/采样/IO/反向/Adam 的总工作或墙钟保证。

在 600×64 更新及首尾各 1078 行**仍完整全枚举评分**的条件下，单 fit 的结构计划为：

| 方案 | 更新线性前向 MAC | 首尾评分 MAC | 合计 |
|---|---:|---:|---:|
| 全枚举 | 24,822,988,800 | 1,393,707,392 | 26,216,696,192 |
| 五层各一叶 | 1,258,291,200 | 1,393,707,392 | 2,651,998,592 |

两次同设置 fit 分别为 52,433,392,384 与 5,303,997,184 MAC。新增 root-moment exp 元素数单 fit 从 12,977,920 降到 881,920；这不包括 softmax 等内部 exp。这些是条件性计划量，**没有发生新训练**；实际提速及收敛损失须另测。若只改其中一个 fit，只能对那个 fit 应用对应节省。

## 4. 方差和“最优”的准确含义

令 \(a_{xl}=\|h_{xl}\|_2^2\)。iid 叶采样的 trace variance（即平方欧氏误差期望）是
\[
V_x(q)=\sum_l{a_{xl}\over q_{xl}}-\|G_x\|_2^2,\qquad
E\|\widehat G_x-G_x\|_2^2=V_x(q)/n.
\tag{7}
\]
五层版本以 \(H_{xa}\) 代 G、仅在该层求和。对固定批次权重 \(w_j\) 及独立的叶样本，
\[
E\|\widehat G-G_{\rm batch}\|_2^2
=\sum_{j,a}{w_j^2 V_{ja}(q)\over n_{ja}}.
\tag{8}
\]
本批 64 位置原权重 \(w_j=1/64\)；重复输入仍按其出现次数计，不无声去重。若复用随机叶样本，(8) 必须加交叉协方差。独立均匀抽 context 时，总方差还包括 context 间的 \({\rm trVar}(G_X)/64\)，增加叶样本不能消除此项。

**固定 n、同层相同成本。** 无支持下界时，Cauchy–Schwarz 给最小二阶矩 \((\sum_l\|h_l\|)^2\)，由 \(q_l\propto\|h_l\|\) 取得；中心项固定，所以也最小化方差。有明确下界 \(q_l\ge\tau/N_a\)、\(0<\tau<1\) 时，在至少一项非零的情况下，最优解是
\[
q_l=\max\{\tau/N_a,\ \|h_l\|/\sqrt{\lambda}\},\qquad \sum_lq_l=1.
\tag{9}
\]
这是对单纯形上的凸函数 \(\sum a_l/q_l\) 的 KKT 解。全 h 为零则任一可行 q 都最优。历史零值不能作为当前 h 恒零的证明，因此实现保留全支持。

**一般不同叶成本。** 固定 n、平均单样本成本限额 C 时，问题为
\[
\min_q\sum_l a_l/q_l,\quad
\sum_lq_l=1,\quad \sum_lq_lc_l^{\rm comp}\le C,\quad q_l\ge q_l^{\min}.
\tag{10}
\]
这是凸问题；在非退化的正 a 自由坐标上，\(q_l=\sqrt{a_l/(\lambda+\nu c_l^{\rm comp})}\)，\(\nu\ge0\)，再处理活跃下界及互补条件。零 a、不可行成本限额或零成本须另行处理，不能机械套开方式。这里成本必须明确是完整梯度评价费用，或如 (6) 那样明确限定为线性前向账；未知的反向费用不能当零。

在正 a、正 c 的非退化情况下，常见 \(q_l\propto\|h_l\|/\sqrt{c_l^{\rm comp}}\) 精确优化的是**无下界约束的未中心化二阶矩×平均成本**，因为
\[
\left(\sum_l a_l/q_l\right)\left(\sum_lq_lc_l^{\rm comp}\right)
 \ge\left(\sum_l\sqrt{a_lc_l^{\rm comp}}\right)^2.
\tag{11}
\]
它一般不优化 \((\sum a/q-\|G\|^2)\sum qc\)。附录给出严格反例。共享一次的 encoder、重复支付的 encoder 和非线性的前缀复用成本也不能混作同一 c。

**固定批次的样本预算。** 当前五层每层的前向余费 d_a 是表中的固定整数，所以只要在抽样前固定全部 \(n_{ja}\)，
\[
5792\,B+\sum_{j,a}d_an_{ja}\le C_{\rm fwd}
\tag{12}
\]
就是每次实现都成立的前向 MAC 上界，不只是期望。预算小于五层各一叶的下限时，该分层方案不可行；应事前拒绝或另定正确的全支持设计，不能在线删层。设 q 已固定、V 已知，最优连续分配在 \(n_{ja}\ge1\) 下为
\[
n_{ja}=\max\{1,\ w_j\sqrt{V_{ja}/(\lambda d_a)}\}.
\tag{13}
\]
λ 使预算成立；零 V 可取 1。无下界的非退化公式给最小方差
\((\sum_{ja}w_j\sqrt{V_{ja}d_a})^2/(C_{\rm fwd}-5792B)\)。
向下取整 (13) 保持每层至少一叶及硬预算；因 \(\lfloor n\rfloor\ge n/2\)，方差至多连续最优的 2 倍。还可在不超预算下增加整数样本，但简单按收益/成本贪心不自动是整数全局最优。精确整数最优是有限枚举/整数分配问题，本文没有执行该求解。

(9)、(10)、(13) 都是**知道当前每叶梯度/层方差后的 oracle 结论**。不能为了省全枚举，却把取得全部 h 当免费前置。下一节才是可实施的历史版本。

## 5. 有界历史 proposal 与 pilot

最小版本固定每路一叶；未来可在同一预声明预算下用历史代理分配更多样本。每个 input ID/route/leaf 仅存标量历史分数 s，不存全梯度库；只用原训练池历史，不从外部域负点或后验选点调整 proposal。开始时全相同。每步开始前冻结
\[
q_{xal}=(1-\tau){s_{xal}\over\sum_{u\in\mathcal L_a}s_{xau}}+\tau/N_a
\tag{14}
\]
（分数全零时均匀）。分数可取最近被观测的 \(|p e^{-5R}|\) 的有限正截断/EMA；它随原被抽叶前向即可获得，**不是梯度范数**，故不声称 (9) 最优。更新只作用于下一步 proposal，不丢弃本步不利样本。

若另做梯度 pilot，只在已计费的过去参数点对少量抽样叶求完整 h，保存其范数标量；额外 backward、retain graph、向量范数和内存都计入 pilot。可用两个条件独立的 \(Y=h_L/q_L\) 构造 \(\|Y_1-Y_2\|^2/2\)，其期望恰为**该过去参数点和该 proposal** 的 V。历史 EMA 供 (13) 的代理，不把参数漂移后的 V 当已知。pilot 用掉的资源先从新步预算扣除；不得先算全 320 叶再宣称抽样省去它们。

不论历史代理多差，只要支持保持，(3)/(5) 无偏且
\[
V_{xa}(q)\le {N_a\over\tau}\sum_{l\in\mathcal L_a}\|h_{xl}\|^2.
\tag{15}
\]
代入 (8) 即给方差上界。若另有已证明的 \(\|h_{xl}\|\le H_{xl}\)，可把右边换成 H；否则它是条件表达式，不是已测常数。由于 \(0\le g\le1\)，有
\(\|h_l\|\le e^{5\,{\rm FEE}\,c_l^{\rm phys}}(\|\nabla p_l\|+5p_l\|\nabla g_l\|)\)，但这没有免费给出后两项的界。只证明 forward 有界不等于梯度范数有界；为稳定而裁剪 h 会改变无偏性，不能偷偷加入原 Adam。

更精确的条件比较也可保留：若历史 q 满足 \(q_l\ge\beta q_l^\star\)，则 \(\sum a_l/q_l\le\beta^{-1}\sum a_l/q_l^\star\)。没有证明 β 就只用 (15)；不能把这句话升级为方差同倍近似，因为被减的 \(\|H\|^2\) 不缩放。

**有限 RNG 的支持。** 实际 sampling 需使用其真实概率。可把 (14) 转成整数 counts \(m_l\ge\lceil\tau D/N_a\rceil,\sum_lm_l=D=2^b\)，事前确认 \(N_a\lceil\tau D/N_a\rceil\le D\)，按固定余数规则分配剩余 counts。一个均匀 b-bit 字决定叶，实际 q 为 \(m_l/D\)，权重为 \(D/m_l\)。这是固定费用、无拒绝重试的全支持方案。不能用理想浮点 q 除一个由不同截断/取模律产生的样本；若权重最终转 F64，浮点误差另属下一段的数值合同。τ 是训练采样覆盖参数，不改原稳健集合的 epsilon。

## 6. 前缀复用、相关性和预算停止的陷阱

当前 S1 没有 dropout 或跨样本归一化。给定 θ 和 x，共享同一确定性 draft/前缀、正确累加其反向贡献，不引入额外随机协方差。不得 detach 共享节点。若先抽一个随机前缀，再从该前缀抽很多子叶，子叶只在前缀条件下独立；总方差必须使用
\[
{\rm Var}(\widehat G)=E[{\rm Var}(\widehat G\mid P)]
                  +{\rm Var}(E[\widehat G\mid P]).
\tag{16}
\]
第二项不会因为同一前缀下多抽子叶就按 n 消失。不能把共享随机前缀的 n 个后代当 n 条独立完整轨迹。

若以 iid 完整叶 q 抽 n 次并精确 memoize，固定 DAG 节点 v 费用 k_v、需要它的叶集合 A_v 对应质量 \(Q_v=\sum_{l\in A_v}q_l\)，则该节点期望执行费为 \(k_v[1-(1-Q_v)^n]\)。分层采样的“不访问”概率改成 \(\prod_a(1-Q_{va})^{n_a}\)。这是依赖 q、n 的非加性成本，(11) 的简单开方分配不能声称对此最优。必须先证明节点在两路径上确实同输入/参数/执行语义，不能由路径名字判同。

期望预算 \(E[C]\le\mathcal B\) 不保证逐次 \(C\le\mathcal B\)。若因已抽样成本决定何时停止，再用已完成 N 个样本的平均，通常有偏：等概率 Y=0（费1）与 Y=2（费2），总预算3；只有还剩至少2时才启动下一次。终止序列 B、AA、AB 的概率为 1/2、1/4、1/4，平均分别 2、0、1；期望 5/4，而目标均值为1。每次都没超预算，仍然有偏。

最小实现用 (12) 的固定样本数，失败或截止不把部分均值当一个合格更新。另一种数学上有效的硬预算设计是事前抽取总费必可行的叶子集 A，已知所有正 inclusion probability \(\pi_l\)，使用 \(\sum_{l\in A}h_l/\pi_l\)；但相关性和计算 \(\pi_l\) 的费用仍须处理。本文不另实现这种设计。

## 7. 最小后继算法与与原实验的可比性

下面只增加叶求值接口和历史标量表，不改变原数据、目标、参数臂、费用或优化器；现有 tree() 本身会展开全树，**先调用 tree() 再抽叶不会省去 52.4G 中的前向**。

1. 沿原固定初值、原 batch 索引和原 Adam 状态规则进入一步。用独立、预先固定的 leaf RNG；不得推进原模型初始化或 batch RNG 流。只用训练历史构造 (14)，转真实整数律；固定 n 和全部预算后再抽。
2. 每个批次位置只计算一次原 draft，保留反向图。从五路各抽至少一条合法叶，用与 S1 完整相同的分母、特征、mask、skip 和叶成本，仅计算它的依赖闭包。对同一叶的所有重复样本仍按抽样次数累加。
3. 累加 (5) 对应的 scalar loss，按原批次位置权重平均，一次 backward。检查原有限性/冻结参数条件；只在完整计划返回时才更新 optimizer。保存实际抽样 counts/索引、权重与全部模型/反向/exp/采样/pilot 成本，不以路径物理 MAC 代替训练成本。
4. 用已返回样本更新下一步的代理表。保留每个负样本、失败及未运行项。初始与第600步全训练评分继续全枚举；外部点、已有稳健门和候选选择不变。

**需要的新窄资格，而不是本文已取得的事实：** 同一固定参数/输入/叶编号下，path evaluator 的 p、R、叶成本及两条梯度必须与完整树相接；根/各分母梯度、五 route、共享 draft 累加、有限 RNG 权重、预算停止拒绝都须覆盖。改变 batch 形状可能改变 Torch 浮点内核次序；本证明在实数运算下严格无偏，或针对预先定义且可独立复现的可加叶向量 oracle。它**不证明**新的 F64 path evaluator 与旧 dense backward 逐 bit 相同，也不假定 Torch/libm 正确舍入。浮点乘权与累加误差及物理 q+ 评价须保留，不将其记作零。

未来比较应固定同一个 M 目标、初值、600步/64位置表、学习率与评分规则，分别报告全枚举和抽样的完整训练成本、M/J、原硬指标及波动。600步相同不等于优化效果相同；按 MAC 或时间比较也应单列而不改写当前试验。原平均 utility 与新 M 的目标差异、抽样带来的梯度噪声、实际 F64/物理 q+ 的差距是三件不同的事。

## 8. 固定有限反例与实际 JS 核算

下表只做精确标量/整数推算，没有运行任何模型、AD 或训练。h 是每叶梯度贡献，不是概率。

| 检查 | 精确结果及含义 |
|---|---|
| 概率项 | p=(θ,1−θ)、固定指数因子(2,1)：h=(2,−1)，G=1；只对 reward backward 得0，错误。q=(1/4,3/4) 的 A=52/3、V=49/3。 |
| 错把成本开方当精确方差最优 | h=(1,1)、c=(1,4)：q=(2/3,1/3) 得 V=1/2、Ecost=2、乘积1；q=(1/2,1/2) 得 V=0、Ecost=5/2、乘积0。 |
| proposal 未 stop-gradient | f=(1,1)、q=(θ,1−θ)、θ=1/4：真实梯度0，直接微分 f/q 后的期望为−8/3。 |
| 预算停止 | 第6节固定三单位预算例，随机 N 平均的期望5/4，而正确目标1。 |
| 共享随机前缀 | 两个后代都等于同一个等概率±1前缀 Z：平均方差1，不是 iid 公式给的1/2。 |
| 不同大小 batch | 梯度值1与3、两个 batch 大小1与3：等权 batch 均值2；样本数加权值5/2。 |
| 成本 | full=646432；五层各一叶=32768；两个600步 fit 含完整首尾评分分别52433392384与5303997184。 |

以下是本次以 Function(下列文本)() 实际执行的完整有限 JS 核算文本；它只用 BigInt 有理数和整数，不执行上述训练算法：

```javascript
const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){[a,b]=[b,a%b];}return a;};
const Q=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const k=gcd(n,d);return [n/k,d/k];};
const add=(a,b)=>Q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
const mul=(a,b)=>Q(a[0]*b[0],a[1]*b[1]);
const div=(a,b)=>Q(a[0]*b[1],a[1]*b[0]);
const neg=a=>Q(-a[0],a[1]);
const sum=xs=>xs.reduce(add,Q(0));
const sq=a=>mul(a,a);
const show=a=>a[1]===1n?String(a[0]):a[0]+"/"+a[1];
const eq=(a,b)=>{if(a[0]!==b[0]||a[1]!==b[1])throw Error("exact mismatch");};
const stats=(hs,qs,cs)=>{const G=sum(hs),A=sum(hs.map((h,i)=>div(sq(h),qs[i]))),V=add(A,neg(sq(G))),C=sum(qs.map((q,i)=>mul(q,cs[i])));return {G,A,V,C,VC:mul(V,C)};};
const r1=stats([Q(1),Q(1)],[Q(2,3),Q(1,3)],[Q(1),Q(4)]);
const r2=stats([Q(1),Q(1)],[Q(1,2),Q(1,2)],[Q(1),Q(4)]);
eq(r1.VC,Q(1));eq(r2.VC,Q(0));
const r3=stats([Q(2),Q(-1)],[Q(1,4),Q(3,4)],[Q(1),Q(1)]);
eq(r3.G,Q(1));eq(r3.V,Q(49,3));
const qDerivative=sum([mul(Q(1,4),Q(-16)),mul(Q(3,4),Q(16,9))]);
eq(qDerivative,Q(-8,3));
const stoppedMean=sum([mul(Q(1,2),Q(2)),mul(Q(1,4),Q(0)),mul(Q(1,4),Q(1))]);
eq(stoppedMean,Q(5,4));
const sharedVariance=sum([mul(Q(1,2),sq(Q(1))),mul(Q(1,2),sq(Q(-1)))]);
eq(sharedVariance,Q(1));
const weightedBatch=add(mul(Q(1,4),Q(1)),mul(Q(3,4),Q(3)));
eq(weightedBatch,Q(5,2));
const costs=[6080n,9568n,14496n,11296n,14496n],base=5792n;
const stratified=base+costs.reduce((a,c)=>a+c-base,0n);
if(stratified!==32768n)throw Error("route cost");
const full=base+20n*3200n+110n*4928n+120n*288n;
const oldTwo=2n*full*(600n*64n+2n*1078n);
const newTwo=2n*(stratified*600n*64n+full*2n*1078n);
if(full!==646432n||oldTwo!==52433392384n||newTwo!==5303997184n)throw Error("MAC accounting");
return {costProposal:Object.fromEntries(Object.entries(r1).map(([k,v])=>[k,show(v)])),
 zeroVarianceProposal:Object.fromEntries(Object.entries(r2).map(([k,v])=>[k,show(v)])),
 twoPathGradient:Object.fromEntries(Object.entries(r3).map(([k,v])=>[k,show(v)])),
 proposalDerivativeBias:show(qDerivative),budgetStopMean:show(stoppedMean),
 sharedPrefixVariance:show(sharedVariance),weightedBatch:show(weightedBatch),
 forwardMAC:{fullPerContext:String(full),fivePerContext:String(stratified),twoFullFits:String(oldTwo),twoSampledFitsWithFullScores:String(newTwo)}};
```

## 9. 本次完整静读的固定来源

所有来源均来自 TrillionniumFoundation/hepta-private-ci；五件均已全文静读，并在文稿完成后再次完整读取、逐字及 SHA 核对相同。blob 是不可变内容定位。S1/S2 是 root_moment_eta5 候选生产源，S3 是原未改 common；S4/S5 是本候选来源与范围说明。没有由这些同字节结论推出所有旧 checkpoint 谱系或新的运行资格。

| 代号/文件 | bytes | Git blob | SHA256 |
|---|---:|---|---|
| S1 model.py | 10136 | 6653e8041cc9214523510f2f23d6d7df3e412929 | 0bb7226a00ab257126227f1a4bbece4f33d604c3db7c15425255ea7bf4a82f16 |
| S2 train.py | 15367 | 2a953759ed032f5443c8afad7938b97fc77ef81e | 53d3622879177e38958c963c80ee84292b8449aeb22516974d114cf8c027b808 |
| S3 common.py | 7157 | 1a8104b54f489ba08e613c5337a436985082496d | 17515a801cef2f56fb6a0d97f2ec737b732f335399d718314c5a836c53be5952 |
| S4 SOURCE_BINDINGS.json | 7094 | 944270a480e14d9763cccc8a27e0f9e3b6c3ab14 | 8d285995d11b23d0d74e5cc8c60cc8a6735ab5b5b0ec8bd5b564f2b12d66eab1 |
| S5 PROTOCOL_ZH.md | 6855 | da9b6fee52da6d6429e923d8940a40f3efa48ae7 | 225d5cfc573a835c9ec6d70d6dbc628dc8dc9a188a6e6bc5ee1dabdd338aec8b |

原 common 的固定 ref 是 e0d4ad9ec4526b10e952214d3b83b73d9b6688a5，路径 research/ndu_completion_20261219/joint_low_cost_training_20261221/common.py。S4 列明原父版本与 model/train 精确替换关系；本文没有修改任何上述字节。
