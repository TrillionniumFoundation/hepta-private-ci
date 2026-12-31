# controlled-belief 内部逆编译：独立静态审阅 V1

## 结论与准确范围

已全文只读审阅固定前向 model.py（166行）、候选 THEORY_ZH.md（102行）和 inverse.py（89行）。未发现需要阻止本次限定 scalar roundtrip 的数学或源码接线问题。审阅没有运行import、编译器、前向、SciPy、solver、资格、模型或云任务。

结论限定为：已知二元观察律、已知正mu/sigma、固定c和正控制区间，eta/r确实允许作为设计成本坐标时，从指定停止边界和期望时长构造唯一严格内部实数解。它既不是改写真实外部成本的许可，也不从一个实际停止样本或LLM输入输出恢复历史权重。

## 1. 固定身份及全文范围

仓库 TrillionniumFoundation/hepta-private-ci。

| 对象 | 固定身份 | bytes / SHA256 |
|---|---|---|
| 前向 tools/hcsn/controlled_belief_20261231/model.py | commit118762f1ce142d7b20e46d75e4a69f7a3bc25b55；blobd3e6761ef888f3d8b758759818eae2d2596ec1af | 7297 / d2830e4b21420b3f432e9ecfe3baa4715f9458d6619b33c1c87b5802ea91cdab |
| THEORY_ZH.md | treeae0f047cb902599ab1221415650c6daddfe96d33；blob536185e1ad04da3b0ef7e3544cd0a51bb6d26d01 | 4753 / 8287871514e950d4623e44736179e1848ae049662510cf9b559d4f5326a33423 |
| inverse.py | 同tree；blob6beb8e539f77f09df71d03cfa7036221eea12ae5 | 3968 / c92ef97966bf83d099e194b4f5ae1820fd05c93c3c7bc19a012a9da362b3be73 |

上述三份完整UTF8文本均已读取；没有将目录枚举当作全文审阅。来源是提供的固定仓库对象，不依赖未核的新版本或外部搜索摘要。

## 2. 从前向关系到充要性

写k=2mu/sigma>0，0≤umin<umax<∞；b在(1/2,1)，prior p严格位于(1−b,b)，T>0。这些域条件与d>0及速率条件一起使用，不能只引用最后两个不等式。

h(p)=(2p−1)log[p/(1−p)]。
直接微分得
h'(p)=2log[p/(1−p)]−1/p+1/(1−p)，
h''(p)=1/[p²(1−p)²]>0。
h关于1/2对称，且在(1/2,1)严格增。因此Delta=h(b)−h(p)>0；h'(b)>0且严格递增。

单位effort成本是 kappa(u)=c+eta/u+ru/2。对u>0，
kappa'(u)=−eta/u²+r/2，kappa''(u)=2eta/u³>0。
唯一无约束极小点u*=sqrt(2eta/r)，若严格落在控制区间内即是前向实际速率。此时kappa*=c+sqrt(2eta*r)。前向alpha=2kappa*/k²，并解alpha*h'(b)=1，故目标边界唯一决定
kappa_b=k²/[2h'(b)]，d=kappa_b−c。

给定恒定正u，停止区间内扩散系数为k*sqrt(u)*p(1−p)。函数
v_time(p)=2[h(b)−h(p)]/(k²u)
在两个端点为0，在内部非负且生成元作用为−1。对t∧tau用Dynkin恒等式先得E[t∧tau]≤v_time(p)，从而tau可积；再用有界函数及tau有限，令t趋无穷得到E[tau]=v_time(p)。这说明E=2Delta/k²是期望effort，T=E/u是期望物理时间，不是每条轨迹的实际时长。

所以u_b=E/T。内部驻点2eta=ru_b²与边界关系eta/u_b+ru_b/2=d共同给
eta=d*u_b/2，r=d/u_b。
若d>0、umin<u_b<umax，这组参数正，反代得u*=u_b和kappa*=kappa_b；严格单调边界方程再给同一b。反过来任何正的严格内部实现都必须满足这两等式，故参数对唯一。未假设高维权重可由边界普遍辨识。

候选列出的b/T导数亦逐项正确：d'(b)=−k²h''(b)/(2h'(b)²)，u_b,b=2h'(b)/(k²T)，u_b,T=−u_b/T；由乘法/商法则即得eta/r的四项偏导。它们只在同一内部域有效。

## 3. 非唯一性和边界没有被掩盖

只给b而不给T时，d固定，但每个允许内部u给(eta,r)=(du/2,d/u)，是连续参数族。指定p只改变E及由u产生的时长，不消除此非唯一性。一次正确/错误输出既不是b，也不是E[tau]。

在正速率边界u，若kappa_b=c+d，代价关系给eta=ud−ru²/2。下界最优需要r≥d/u，结合正eta得r在[d/u,2d/u)；上界最优需要0<r≤d/u。两种情况下通常都有参数族，草稿的边界不等式方向正确。umin=0时正eta不允许以零速率实现这里的正时长观察合同。退化区间umin=umax没有严格内部解，当前编译器有意拒绝。

若c>0，d>0等价于h'(b)<k²/(2c)，形成有限置信边界。若prior已在停止区，前向立即停止；正T逆编译不适用。停止时已知正确决策的后验置信度为b，期望成本为kappa_b*E；保持它而改变eta/r和T是改变设计成本权重，不等于实际设备费用下降。

## 4. 源码接线及数值限制

inverse.py完整返回Parameters所需mu/sigma/c/eta/r/u_min/u_max字典；前向求u*、在界内投影、计算cost/rate并用Brent解logit边界。逆编译严格检查内部rate，没有主动夹紧。inverse.h与原_h采用相同对称log1p形式；h_prime同一公式。它不import原前向，也不冒称已经运行roundtrip。

输入排除了bool、非有限、非正mu/sigma/T、无效边界、继续域外prior、空控制区间；计算过程中拒绝非正/不可表示的delta_h、effort、rate或eta/r。这些门与其binary64候选范围一致。

仍有明确数值边界：真实可行目标可能因下溢、先乘后除溢出、h差值消去或前向阈值尾部解析失败而被拒绝。相反，仅编译器返回不保证原Brent前向也成功；必须执行固定前向核。实数唯一性不等于容差内binary64参数识别唯一性。返回的predicted值不能作为独立前向验证替身。无需为这次有限验证扩大算法或安装新依赖。

## 5. 建议唯一一次有限roundtrip（未执行）

不需要新通用框架。先固定三份源SHA和已有Python/SciPy身份，再在同一个有界进程内按事前清单执行。mu=1/2、sigma=1，故k=1；b=3/4。四个正例：

| 案例 | c | prior | T | [umin,umax] | 独立检查含义 |
|---|---:|---:|---:|---|---|
| A | 0 | 1/2 | 1 | [0,4] | 常规内部解 |
| B | 0 | 1/2 | 2 | [0,4] | 同边界参数族中时间选择；eta_B=eta_A/2、r_B=2r_A |
| C | 1/32 | 3/8 | 1 | [1/8,2] | 固定正c、正下界 |
| D | 1/32 | 5/8 | 1 | [1/8,2] | 对称prior，和C同effort/参数/时长 |

这些输入都是有限二进制字面值。A的E=log3、B速率为其一半。C/D的E=log3−(1/2)log(5/3)，严格位于(1/8,2)。h'(3/4)=2log3+8/3，所以kappa_b>3/40>1/32；没有贴近d=0或rate边界。期望值不从调用待测函数生成。

每个正例compile一次，再原Parameters一次、原BeliefPlan.solve一次、evaluate(prior)一次；最多4次原solve/4次evaluate，没有belief随机轨迹、checkpoint或原大suite。完整回读parameters、rate、lower/upper、threshold_residual、information_cost、所有evaluate字段及原predicted字段。

固定正常规模容差可用absolute/relative 1e−9：对预先指定b/T和原forward返回，以及对应rate/effort/cost/value做逐字段比较；保留实际绝对/相对误差，不将此容差写成区间证明。原forward自己的threshold_residual≤1e−9和value envelope门必须保留，失败不得放宽。验证cost_rate(rate)/rate与原信息成本、time/linear/quadratic三个成本分量之和；不只代回逆编译自己的h公式。

四个只编译拒绝例可复用A，分别改c=1、T=1/16、prior=3/4、mu=0。前两项分别导致d≤0和rate超上界；后两项在继续域/信号门拒绝。它们不调用原forward，不能把mu=0的拒绝说成原前向不支持该退化情况。

整批上限8次compile、4次Parameters、4次solve、4次evaluate。记录尝试/返回、每例实际错误类型和完整资源终态，不因一项失败自动重试。若现有环境缺SciPy，保留依赖阻断，不为此静默安装或换前向实现。建议普通单核、明确有限CPU/wall/内存、stdout限制即可；最终准入预算由Root确定。这里未提供或执行任何新runner。

## 审阅决定

限定数学与源码接线可进入上述一次有界roundtrip；没有强制修源码项。成功将证明这个已知律、两个可编辑成本坐标、有限目标集合的binary64构造可被固定前向消费。它不会证明真实外部成本可编辑、一般未知LLM权重可识别、分布外观察律已校准或去中心化训练有效。
