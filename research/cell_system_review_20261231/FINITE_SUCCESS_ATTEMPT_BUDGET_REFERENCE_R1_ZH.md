# 有限成功槽 h 与尝试槽 a：已解析失败收费的精确参考 R1

**状态：理论、源码与协议，尚无执行结果。** Python parse/py_compile、posterior 查询、独立 oracle、全策略枚举、HIA/native/provider 在冻结时均执行 0 次。文中数值是代数推导的预期值，不能计入实测。此包新增独立 research reference，不修改旧 finite head compiler、wire、native ABI、原 owner 或 observation decoder。

R0 没有启动科学运行。R1 保留原数学网格、预算和两个数值核心，只修正结果保管期间的 deadline 与最终接受条件；旧 R0 对象仍可按 Git 内容身份读取。

## 1. 明确模型

隐藏标签 L∈{0,1} 固定，当前 b=Pr(L=1)。停止并选择正确标签得 1，错误得 0；立即停止价值 S(b)=max(b,1-b)。最多还能接收 h 个成功观察，最多还能执行 a 次尝试。每次**已解析**尝试付固定费用 c≥0，包括已解析失败。

已知常数 eta∈[0,1] 是一次尝试成功得到合法观察的概率，独立于 L 和过去历史。成功时发出 + 或 -，正确发射概率 p∈(1/2,1]；各次尝试遵循同一个条件独立生成律。失败没有标签信息。没有额外等待成本、折扣或强制继续规则。

这些是参考模型的假设，不能从 native success/status、模型回复非空、nonce、Completed、Settled 或签名存在推得。实际 source、decoder、fee/terminality 及 IID/校准仍需独立证据。

在成功条件下：

- r(b)=b p+(1-b)(1-p)；
- T+(b)=b p/r(b)，只在 r(b)>0 的分支使用；
- T-(b)=b(1-p)/(1-r(b))，只在 r(b)<1 的分支使用。

预算为零时必须停止：

V(b,0,a)=V(b,h,0)=S(b)。

两个预算均为正时：

Q(b,h,a)=-c+eta {r V(T+,h-1,a-1)+(1-r)V(T-,h-1,a-1)}
          +(1-eta)V(b,h,a-1)，

V(b,h,a)=max{S(b),Q(b,h,a)}。

失败只扣 a；成功同时扣 h、a。两种分支都支付 c。零概率分支贡献为零，不计算无定义的 0/0 后验。源码使用 Fraction，显式处理 p=1、b=0/1 的零质量分支。停止与观察相等时停止；两个停止标签相等时选择 stop_zero。此 tie 规则不增加效用或执行权。

### 指定反例

b=1/2、p=3/4、eta=1/2、c=1/5、h=a=1。成功后的最优终值为 3/4；失败后的最优终值为 1/2：

Q=-1/5+(1/2)(3/4)+(1/2)(1/2)=17/40 < 1/2。

正确选择是停止。错误地把 eta 改为 1 则得到

Q_wrong=-1/5+3/4=11/20 > 1/2，

从而错误地观察。这是行动前的模型错误，不能靠事后将失败标成一个负标签样本修复。

### 停止动作标签与旧 native ABI 的边界

这里 stop_zero 表示选择隐藏标签 0，立即奖励期望为 1-b；stop_one 表示选择标签 1，立即奖励期望为 b。旧 native 接口的数字 q0=b 与这里的 stop_zero 命名不同：其该数值停止动作对应本参考的 stop_one，而不能按名称后缀直接接线。此包不转换旧数字动作、不修改 native ABI；任何未来适配必须显式核对原动作表及观察动作编码，不能只因为数值同为 b 就声称 wire 等价。

## 2. 有限 a 的最优性

可行策略在每个已解析历史选择 stop_zero、stop_one 或 observe；只有 h>0、a>0 才可 observe。三条分支都令 a 减一，任意策略树深度至多 a。

对 a 归纳。a=0 或 h=0 时只能停止，最优值 S。假定剩余尝试数 a-1 的子问题已最优。当前观察先付 c，三分支概率为 eta r、eta(1-r)、1-eta，和为 1；后续状态分别是 (T+,h-1,a-1)、(T-,h-1,a-1)、(b,h,a-1)。任何策略的后续值不超过相应 V，所以观察值不超过 Q；三分支分别采用归纳得到的最优策略又能达到 Q。停止能达到 S，故 max(S,Q) 既是上界也可实现。

b,h,a 因而是这个**已知模型、已解析边界**的充分状态。eta 依赖标签时，失败会更新 b；eta 自身未知并需要学习时，还需其后验及依赖结构，不能原样复用此状态。

## 3. 预算单调、饱和与计费守恒

对固定 b,p,eta,c：

- V(b,h+1,a)≥V(b,h,a)；
- V(b,h,a+1)≥V(b,h,a)。

较大预算的可行策略集包含较小预算的策略；可以忽略剩余额度并停止，并不被迫付费。这给出直接证明，也可由有限 a 的 Bellman 归纳得到。

每次尝试最多产生一个成功观察，因此 V(b,h,a)=V(b,min(h,a),a)。停止可行、终值≤1、费用非负，故 S(b)≤V(b,h,a)≤1。

任一有限策略的实际尝试数 N 和成功观察数 K 路径上满足 0≤N≤a、0≤K≤h。是否发起下一次尝试由此前已解析历史决定，而成功指标条件均值恒为 eta；所以

E[K]=eta E[N]，E[paid]=c E[N]。

这些是模型的期望守恒关系，不是 live owner 付款证明。独立 oracle 分别累积 terminal correct-label reward、尝试质量、成功观察质量；没有把分类正确率、成功观察数量与付款次数合成一个 success 字段。

## 4. 无尝试/时间上限时的 c/eta 约简

固定有限成功预算 h，eta>0，仍满足已知、label-independent 成功律、每次已解析尝试固定收费、无折扣与额外时间成本。这里仅取消 a/等待截止，不取消有限 h。

令 U_h(b) 为无限尝试模型最优值，U_0=S。令

G_h(b)=r U_(h-1)(T+)+(1-r)U_(h-1)(T-)。

则 U_h(b)=max{S(b),G_h(b)-c/eta}。

**可实现性。** 决定取得下一个成功观察时，失败不更新 b/h，也无时间惩罚，可以一直等到首次成功。等待尝试数 G 为几何分布，Pr(G=n)=(1-eta)^(n-1)eta，E[G]=1/eta；期望费用为 c/eta。成功后采用 U_(h-1)。如果 G_h-c/eta 不优于 S 则停止。由 h 归纳可构造达到 U 的策略。

**上界。** 上述 U 满足 -c+eta G_h+(1-eta)U_h≤U_h 且 U_h≥S。作为 Bellman 超解，对有限 a 归纳得到 V(b,h,a)≤U_h(b)。

**可积性与截断。** 耦合一列独立 Bernoulli(eta) 尝试成功指标，T_h 是第 h 次成功出现的尝试序号。上述动作集合中，策略在 h=0 必须停止，故 N≤T_h，且 E[T_h]=h/eta<∞。费用 cN 可积，策略几乎必然在有限尝试内结束。将达到 U 的策略截断到 A 次尝试，超过 A 时停止；终值差的绝对期望至多 Pr(N>A)，费用尾项为 c E[(N-A)+]，均趋于零。因而

lim_(A→∞)V(b,h,A)=U_h(b)。

同一 N≤T_h 的可积界也适用于任意可行的无限尝试策略。将该策略截断到 A 后，其值不超过 V(b,h,A)≤U_h；再令 A 趋于无穷，终值与费用尾项收敛，因此原策略也不超过 U_h。这样同时得到无限尝试策略集合的上界与前述可达性。

统一截断界可取 Pr(T_h>A)+c E[(T_h-A)+]，其中 Pr(T_h>A)=Pr(Binomial(A,eta)<h)。这是理论证明界，本包没有执行无限时域实验。

eta=0 时永远得不到成功观察，失败又无信息；正费用尝试只会降低收益，最优值为 S。c/eta 无定义，c=0 也不能用 0/0 构造等价成功观察。eta>0 是必要前提之一，并非唯一前提：有限 a、绝对 deadline、折扣、等待风险、label-dependent eta、非恒定费率或未知成功律均会破坏上述原样约简。

如果连 h 也取消上限，本文不主张 eta>0 自动保证所有策略的可积性或最优策略可达。那需要单独处理停止性和期望样本量；零成本无穷成功观察甚至可能只有极限最优值。

## 5. label-dependent eta 的解析反例

此例在 R0 协议冻结后补充，**仅作代数反例，未执行，不加入现有资格计数**。它的 p=1/2 和 label-dependent eta 都在当前代码接受的 profile 之外，不能据此放宽当前验证器。

令 b=1/2，Pr(success|L=1)=9/10、Pr(success|L=0)=1/10。成功后符号本身完全无信息，即 p=1/2。每次费用 c=1/10，h=a=1。

| 已解析结果 | L=1 的 joint mass | L=0 的 joint mass | 结果概率 | 结果后 Pr(L=1) |
|---|---:|---:|---:|---:|
| 成功 + | 9/40 | 1/40 | 1/4 | 9/10 |
| 成功 - | 9/40 | 1/40 | 1/4 | 9/10 |
| 已解析失败 | 1/20 | 9/20 | 1/2 | 1/10 |

三种结果后的最优分类准确率均为 9/10，总期望为 9/10；Q=9/10-1/10=4/5>1/2，应该尝试。若错误地使用总成功率 eta=1/2，并把失败当作不更新后验，会得到 Q_wrong=-1/10+1/2=2/5<1/2，错误地停止。

一般情况需三结果 likelihood ell_0(o)、ell_1(o)。结果 o 的概率为 (1-b)ell_0(o)+b ell_1(o)，后验为 b ell_1(o) 除以该概率；成功结果扣 h/a，已解析失败扣 a。不能只使用一个总成功率覆盖标签依赖的选择机制。

这是“已解析失败也可能有信息”的模型限制，不是说未知 physical attempt 可以按 failure likelihood 更新。未知仍须保留原 owner 的不确定状态。

## 6. 原 owner / clock 边界

数学表只在没有未解析前驱尝试的决策边界使用。真实 host 必须借原 owner 的预算、dispatch、terminality 与费用事实完成 admission/recovery；不能新建一个数学计数器替代 quota/settlement owner。

- h 是成功观察槽，不是尝试次数、任务成功或账单数。
- a 是尝试能力剩余量；原 owner 应在物理派发前预留。到达已解析边界才能执行相应数学状态转移。
- 已知失败且收费 c 才能使用当前 failure 分支；unknown、timeout-after-dispatch、indeterminate 都不能使用。
- 未知尝试必须保留原 attempt 身份、占额/预留和恢复义务，不能清 pending、退款、恢复 a、生成 ±1 或重复派发。
- 绝对 deadline 不会因为失败等待、后验重基或重编译续期；有限时间不能只用 c/eta。
- 数学 rebase 只改变坐标，不能重置 h、a、已付费用、未知预留或原时钟。

原框架已有 AuthBus quota/settlement/Indeterminate 保留及另一条 FourRegistry/JointOwner 预算链；本包不跨两种 owner 互相认证。原接口证据见已发表的 [预算与时钟审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9685740129f2033fb1d9d8764977e6da1605fc0/research/cell_system_review_20261231/FINITE_OBSERVATION_OWNER_BUDGET_CLOCK_REVIEW_ZH.md)。这次处理已解析尝试收费的数学遗漏，不宣称 observation 来源、decoder 或生产消费已闭合。

## 7. 冻结的实现与独立性

新增目录 tools/hcsn/finite_attempt_observation_reference_20261231/：

| 文件 | 作用 |
|---|---|
| posterior.py | Fraction Bayesian DP；公开 profile H≤3、A≤4；保留 h=0/a=0 时 Q_observe=None 与非终态反事实 Q |
| oracle.py | 不 import posterior；用原隐藏标签 joint path mass 遍历完整三分支历史树；另对小状态逐棵枚举所有完整策略 |
| run_qualification.py | 先核协议/四源码哈希，create-only 留 intent，再在显式 CPU/AS/文件/墙钟触发限制下运行一次；成功或失败保留计数；不创建 HIA/native/provider |
| __init__.py | 无计算的 package 标识 |
| PROTOCOL.json | 精确参数、状态、全策略子域、预期计数、操作上界、资源预算、四源码身份 |

Oracle 不做 posterior 除法。原 hidden-label mass 为 w0、w1 时：

- 成功 + 的子质量：(w0 eta(1-p), w1 eta p)；
- 成功 -：(w0 eta p, w1 eta(1-p))；
- 已解析失败：(w0(1-eta), w1(1-eta))。

固定策略的叶子按所选标签加正确标签质量；每个 observe 内节点按到达质量计一次尝试，按 eta 倍到达质量计成功观察。最终 payoff=correct-label reward-c×attempt mass。小状态完整策略枚举不在固定策略内部做最大化，不调用 normalized DP。树优化与完整策略模式共享 joint-branch/mass-sum 两个小 helper；它们不是三个完全独立实现，独立性主张是 normalized DP 与 joint-mass oracle 两种表示。

### 有限成本协议

主网格：b∈{0,1/4,1/2,3/4,1}，p∈{3/4,1}，eta∈{0,1/2,1}，c∈{0,1/5,1/2}，共 90 组；每组 4×5 个 (h,a) 状态，共 1800 个 DP 查询与 1800 个 uncached joint-history 查询。每棵深度≤4 的完整三分支树至多 1+3+9+27+81=121 节点，因此各自展开上界 217800。

完整策略枚举只使用 b∈{1/4,1/2,3/4}、p=3/4、eta∈{0,1/2,1}、c∈{0,1/5} 共 18 组，状态 (1,1)、(1,2)、(2,2)。结构策略数满足

P(0,a)=P(h,0)=2，
P(h,a)=2+P(h-1,a-1)^2 P(h,a-1)。

三状态策略数分别 10、42、1002；每个三分支子策略组合都枚举，包括零质量历史，共 18×(10+42+1002)=18972 棵完整策略、54 次枚举查询。每棵至多 13 节点，总评估节点上界 246636。代码在完整策略数超过 1002 时拒绝，不会偷偷改成抽样或以动态规划冒充枚举。

H=3,A=4 的完整策略数为 2+1767530^2×1006012010，超过 3×10^21；本包**没有枚举该集合的资格主张**。大状态只做独立 joint-history 优化核对，小状态再以完整笛卡尔策略枚举交叉验证。

运行时还核：预算单调、h饱和、标签互换对称、值域、终态 Q=None、eta=0、E[K]=eta E[N]、费用分解、指定17/40反例，以及冻结的完整计数。所有这些目前是源码中的待执行断言。

### 资源与结果边界

冻结预算为一个 Linux Python 进程；CPU soft 60秒/hard 65秒，地址空间512MiB，单文件8MiB；intent 落盘之后、solver模块导入之前启动75秒 wall trigger。墙钟为终止触发，不是 total wall 硬上限。每份 JSON 逻辑报告编码≤4MiB；intent/result/failure create-only，完整内容通过同文件系统 link 发布。没有自动 retry、子进程、native 调用、模型训练或真实物理尝试。

R1 中，75 秒 timer 保持到 RESULT.json 完成编码、文件 fsync、目录发布/fsync 以及 stdout 摘要 flush；RESULT 完成后和摘要 flush 后分别复核同一个原绝对 deadline。RESULT 里的 elapsed_seconds 与 CPU 字段明确是 pre-publication 取值；stdout 另存完成结果保管后的时间/CPU，真实执行 envelope 还必须保留完整外层起止与终态证据，不能拿 pre-publication elapsed 当作完整运行耗时。

**接受条件同时要求原 job 的 outer exit=0、RESULT.json 存在、FAILURE.json 不存在、结果和完整计数/源码身份匹配。** 若 RESULT 写完后才触发超时，会保留该文件并追加 FAILURE，返回失败；单独看到 RESULT 的 status=passed 不代表资格通过。硬终止导致失败保管不完整时，外层非零/未知终态仍阻止接受。失败保管可能继续消耗清理时间，75 秒仍是终止触发，不是物理总耗时硬上限。

失败计数区分 started 与 completed；中断的递归查询不能算完成，其工作也不会伪装为已经进入 completed 节点账。仍保留原 inflight 身份与实际 process CPU time。新执行必须绑定实际选定环境及原协议，不启动任何旧 UNKNOWN 作业。

冻结时还没有实际 host/Python 运行身份。PROTOCOL.json 指定的是 Linux 资源 profile；后续选择真实 heptaruntime/Colab/Kaggle 环境时须另留明确 execution envelope 和实际解释器身份。不得把这个源协议写成已经取得云端资格。

## 8. 接受与不接受的结论

这份交付给出有限 a 的严格最优性、h/a 单调性、c/eta 的限定约简及可积截断证明，并提供可执行的精确参考与独立 oracle。**尚未取得实际执行一致性结果**，更没有取得实际观察过程的 eta/p 校准、原 owner 的余额/占额一致性或生产行为资格。

后续先完成这一次冻结协议的真实有限 CPU 运行，保存原来源/计数/结果；只有完成且源码身份不变，才能报告相应 1800+54 数值交叉核对通过。之后才讨论如何由原 owner 的终态、fee、decoder 证据构造合法 (b,h,a) 状态。数学正确不能替代该生产接线。
