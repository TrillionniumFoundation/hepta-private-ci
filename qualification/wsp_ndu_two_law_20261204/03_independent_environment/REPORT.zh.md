# 独立环境律挑战：保留失败、完成复核、证明共同动作存在

## 1. 结论与边界

本报告针对已经冻结的 v1 权重候选 `78de5a8e2d3ff38a5e75b53039804c54deeb788c3a095824061dae317d867695`，不修改该候选，不调用模型或 native reader，不重新拟合环境参数。实际策略动作来自之前真实 native response；该 response 的 gzip SHA-256 为 `a92be607eff616ab8cbc6c46a597dd18c45467b5d381774881a0006a431ab994`，raw SHA-256 为 `4c5ae9ee62b78517f7c161b884a1b3d68e238225b47d1830f8b876f6e3baf418`。

**原 stored-law 证明成立，但不能推出独立环境律下的全状态保留。** 将 evaluator 的转移律和终点概率换成下面明确界定的 CTMC + TRAIN 拟合 decoder reference，保持全部 policy native scores/actions、encoder、图结构、费用和目标不变后，v1 在 OOD 的状态 89、136、167，各 8 个累计成本 context，严格低于 belief-only。三个状态的负例均保留；它们没有被 root 平均收益掩盖。

同时，v1 相对 joint 在新环境中仍全状态非退化，两个 root 与 joint 精确相同。新失败是 joint 在独立 law 下原有的 5 个失败中的剩余 3 个；v1 消除了旧 46、67 的 2 个失败，没有新增相对 joint 的损害。

独立复核使用另一种 100 位有向高精度过滤算法，以及 exact Fraction 的概率单纯形顶点枚举 DP，确认主计算的全部 792 个 endpoint、853 条分支、26,095 个 utility values、62,628 个 utility differences、3,960 个 native actions。

针对后续改进，**存在同时适合两套已暴露 law 的统一动作**：在 89、136、167 改用 WAIT，沿冻结 suffix 到 tick 6 执行 CALL。这一 policy-space witness 在两 law 的全部 792 个原状态和 5,219 个增广成本状态，均不低于 original、belief-only、joint、v1，四个 law/world root 相对 joint 精确不变。该结论首先是策略空间可行性证明；实际 checkpoint 编译与 native 回读由独立后续 v2 过程完成，不能以本报告的动作表冒充实际权重实现。

## 2. 新环境的确切含义

不可变 reference 是 `ENVIRONMENT_REFERENCE.json`，435,016 bytes，SHA-256 `776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7`。它包含 33 个坐标，31 个 active grid points，加两个 refractory endpoints；12 个 33×33 stored F64 CTMC transition matrices，共 13,068 个正标量；以及两类 decoder confusion matrix。

转移表来自独立 finite-space CTMC 的 SciPy expm 构造。它不是市场真实律，也不是连续 Brownian 模型精确解。Confusion matrix 来自 TRAIN Jeffreys calibration，其 metadata 是每类 32 个正确、0 个错误，总计 64 个；本轮验证 source hashes 和 reference 中的 counts，并未重新运行 decoder 或重数训练样本。不能把该 fitted decoder matrix 当作已知 population truth。

reference 中 T 的 F64 row sums 有约 1e-14 级偏差，C 的 F64 row sums 也不是精确 1。本轮明确采用一个新定义的概率律：**将每个不可变 F64 标量作为精确有理数，再将 T 和 C 的每行做精确 row normalization**。原始 asset 不动。原始文件、12 张表的 F64 word hashes、8 个 source-file 的 lengths/hashes、两个 public inputs 的 hashes、冻结候选和实际 native response 身份，均已核对。

两个 public worlds 仍为原来的 0000、0032；没有新任务，没有新的 hidden test，没有打开 packet 内容。reference 已暴露，此后基于它构造的 v2 只能称为两 law qualification，不能称为新隐藏泛化。

### 2.1 条件概率与 due-state 语义

初始质量为离 ±prior_distance 最近的 active 坐标各 1/2；label 由 coordinate > 0 决定，零属于 label 0。每一步先通过相应 T；若历史在该完成 tick 含观察 y，则乘以 `noise(reliability) @ C` 的对应 emission，再条件归一化。终点概率是把当前条件质量继续传播到 deadline 6 后的 positive mass。

READ 在 completion boundary 产生 observation，不在 request time 观察。pending 的 due tick、source tick、failure、budget、broken、charges、history 和 last_symbol/reliability 都逐分支与原 source successor 规则核对。due action 分支为 failure f，和 success-y `(1-f) P(y|history)`；无 due event 的 continuation 是确定性分支。全部 853 条新分支的 lower probability > 0，所以 legal graph 的支持集未改变。

### 2.2 严格数值包络

主计算用 80 位 Decimal，分别设 FLOOR/CEILING，逐项包围正数加、乘、除及补数。每个 raw F64 由 `Decimal.from_float` 精确进入；条件分母严格正。最终 endpoint / branch probability 使用显式 nextafter 检查向外转成 F64 bands，再作为精确 Fraction 进入 DP。

独立算法用 100 位 Decimal，按完整 observation history 从初始质量 full-forward filtering，不复用主算法的 prefix recursion 和 backward endpoint vector。它独立重算 110 个完整 history，确认每个 100 位区间被主 80 位区间包围，且被输出 F64 bands 包围。DP 独立算法用 box∩simplex 的所有 vertices，主算法使用 greedy mass allocation，两者的 exact Fraction 结果完全相同。

这里的数值证明针对**刚才定义的 normalized stored-F64 reference law**。它没有证明生成这些 F64 表时 SciPy expm 对数学 generator 的误差，也没有证明 reference 与现实环境一致。

## 3. 冻结 v1 的结果

表中计数依次是严格正、精确零、严格负、不确定。每个 world 的 augmented domain 从所有 `(native_state, 0)` 出发，对全部合法 continuation fee 闭包；因此包含实际 root 运行支持集外的 counterfactual 状态及费用 context。

| 新环境比较 | 原状态 | 增广状态 |
|---|---:|---:|
| IID v1 − belief-only | 195 / 247 / 0 / 0 | 1124 / 1886 / 0 / 0 |
| OOD joint − belief-only | 103 / 242 / 5 / 0 | 510 / 1665 / 34 / 0 |
| OOD v1 − belief-only | 103 / 244 / **3** / 0 | 510 / 1675 / **24** / 0 |
| OOD v1 − joint | 2 / 348 / 0 / 0 | 10 / 2199 / 0 / 0 |
| IID v1 − original | 197 / 245 / 0 / 0 | 1138 / 1872 / 0 / 0 |
| OOD v1 − original | 161 / 189 / 0 / 0 | 943 / 1266 / 0 / 0 |

五个策略的新环境 root value 包络如下。下表只是便于阅读的 F64 display，exact numerator/denominator 位于 `RESULT.json`、`DETAILS.json.gz`。

| Policy | IID root | OOD root |
|---|---:|---:|
| original | [0.2748084722815829, 0.27480847228158306] | [−0.044344161238271784, −0.04434416123827156] |
| belief-only | [0.2748084722815829, 0.27480847228158306] | [0.04434416123827156, 0.044344161238271784] |
| q-only | [0.2793955926959264, 0.27939559269592656] | [−0.13990974520344698, −0.1399097452034468] |
| joint | [0.2813601941219005, 0.28136019412190066] | [0.5139617979427705, 0.5139617979427706] |
| frozen v1 | joint 的同一精确区间 | joint 的同一精确区间 |

## 4. 三个严格负例

三个状态均为 OOD、tick 5、broken=true、pending=null、terminal=false、submitted=null、elapsed=4.75。原五个策略动作都为 original=REPAIR(3)，belief-only=REPAIR(3)，q-only=PUT(4)，joint=PUT(4)，v1=PUT(4)。belief-only repair 后在 tick 6 CALL(5)。REPAIR 的 Q32 fee 为 472446403；WAIT 的 Q32 fee 为 257698038；二者分别约 0.11000000010244548 和 0.060000000055879354。

| state | budget / historical charges | observation history | c 的最大值 | p_s 与 p_t 的新 band |
|---:|---|---|---:|---|
| 89 | 2 / 0.2 | 空；last_symbol=0，last_reliability=0.5 | 858993460 / 2³² ≈ 0.2000000001862645 | [0.5221720806191358, 0.5221720806191359] |
| 136 | 1 / 0.38 | source tick 0，completion tick 1，y=0，reliability=0.55 | 1632087573 / 2³² ≈ 0.38000000012107193 | [0.5203716889343095, 0.5203716889343096] |
| 167 | 1 / 0.38 | source tick 0，completion tick 1，y=1，reliability=0.55 | 1632087573 / 2³² ≈ 0.38000000012107193 | [0.5239127992432660, 0.5239127992432661] |

其中 s 是当前状态，t 是 repair 后的状态。p_s、p_t 分别独立计算，并不因 band 相同就被假定是同一未知变量。三个新 law 的 `p_s - p_t` 包络都为 `[−2⁻⁵³,+2⁻⁵³]`。旧 stored law 对应差值 band 半宽分别约 1.2845280394913061e−12、1.3472556403826275e−12、1.3486989303146402e−12。

| state | belief-only value，c=0 | v1 value，c=0 | v1−B，全部 8 个 c 的包络 |
|---:|---|---|---|
| 89 | [−0.013094767683327544, −0.013094767683327334] | [−0.044344161238271784, −0.04434416123827156] | [−0.03124939355494445, −0.02238056129902996] |
| 136 | [−0.016497507967464742, −0.01649750796746453] | [−0.04074337786861926, −0.040743377868619035] | [−0.024245869901154727, −0.008763386306146181] |
| 167 | [−0.009804809483899859, −0.009804809483899649] | [−0.04782559848653212, −0.047825598486531895] | [−0.03802078900263247, −0.01984706157195958] |

三者共同的前 7 个累计成本 raw values 是 `{0,42949673,171798692,214748365,429496730,472446403,730144441}`；第 8 个分别为上表的最大 raw cost。完整 exact Fraction 每项见 `COUNTEREXAMPLES_EXPANDED.json`。

### 4.1 可达性不是没有验证到的假设

三点均可由合法动作序列从 root 以严格正概率到达。例如：

- 89：`0 --WAIT→ 1 --WAIT→ 5 --WAIT→ 13 --READ→ 39 --WAIT/failure→ 89`。
- 136：`0 --READ/y0→ 3 --WAIT→ 9 --WAIT→ 24 --READ→ 60 --WAIT/failure→ 136`。
- 167：`0 --READ/y1→ 4 --WAIT→ 11 --WAIT→ 31 --READ→ 74 --WAIT/failure→ 167`。

但是它们都不在五个冻结 policy 各自从 root 执行的支持集中。OOD 原五 policy 的 root 支持集大小分别为 1、1、6、9、9。这解释了 root 提升与 counterfactual retention 失败可以同时成立，不能因此删掉负例。

## 5. 两 law 的共同动作与不可能性边界

令累计真实成本为 c，repair fee 为 a，wait fee 为 b，当前 endpoint posterior 为 p_s，repair 后为 p_t，wait 后为 p_w。此处 c+a<2、c+b<2，terminal clipping 的分段固定。

\[
U_{PUT}=1-c-(2-c)p_s,
\quad U_{repair\to CALL}=-1+(2-c-a)p_t,
\quad U_{wait\to CALL}=-1+(2-c-b)p_w.
\]

### 5.1 只在 PUT 和 REPAIR 之间切换不够

在每个状态的完整连续成本区间 `[0,c_max]`，旧 law 满足 `U_repair − U_PUT < 0`，新 law 满足 `U_repair − U_PUT > 0`。相应严格区间为：

| state | old law：REPAIR−PUT | new law：REPAIR−PUT |
|---:|---|---|
| 89 | [−0.013668758849722615, −0.008931653830901404] | [0.02238056129902996, 0.03124939355494445] |
| 136 | [−0.020592571851608624, −0.01223805253553165] | [0.008763386306146181, 0.024245869901154727] |
| 167 | [−0.01535172474971773, −0.005724667478636857] | [0.01984706157195958, 0.03802078900263247] |

因此，对这两个固定 suffix 策略的随机混合，旧 law 要求 PUT 混合权重为 1 才能达到其较大值，新 law 则要求为 0；没有一个共同混合能同时支配两个 reference。repair 后已是 deadline，p_t>1/2，而 CALL 对 PUT 和 STOP 都最优，因此也不能靠改善 repair 的 terminal suffix 消除此处冲突。

这证明的是“限制动作集合为 {PUT,REPAIR} 时无法同时取两 law 的 reference 上包络”，不是整个 MDP 的鲁棒不可行性。

### 5.2 WAIT 和 CALL 是两种共同可行动作

全部合法动作枚举显示，**WAIT(1) 与 CALL(5)** 在两 law、三个状态、所有记录成本 context，都支配 belief-only 与 joint。WAIT 到达三个 children 197、263、307，其冻结 v1/joint suffix 都是 CALL；REPAIR 对应 children 200、266、310，B suffix 也是 CALL。WAIT 避免支付 repair 的额外费用。

CALL 的 native terminal score 在三点都小于 0，而 PUT score 大于 0。仅改变 continuation head 的 Q147 不能让固定 CALL score 超过固定 PUT score，因而这个 policy-space CALL witness 不直接提供该 weight-edit class 的实现。WAIT 是 continuation action，具有相应可编辑 readout；仍须一次固定约束编译和真实 native 回读才能认定实际实现。

### 5.3 连续成本与 posterior 盒的严格证书

\[
D_{W,P}=(2-c-b)p_w+(2-c)p_s-2+c,
\qquad
D_{W,B}=(2-c-b)p_w-(2-c-a)p_t.
\]

二者对 c 和对应两个 posterior 各自仿射。故在三维矩形内，极值必在 8 个角点；全部使用 exact Fraction 求值。

不仅逐 law 成立：把两 law 的 p_s、p_w、p_t bands 各自取矩形包络，允许这三个 posterior 独立变化，再取完整连续 `[0,c_max]`，仍有以下严格下界：

| state | WAIT−PUT lower | WAIT−B lower |
|---:|---:|---:|
| 89 | 0.0119233793002885 | 0.006069726950377115 |
| 136 | 0.004957067600355693 | 0.007823517751881863 |
| 167 | 0.010281634304600403 | 0.004379139836526188 |

这个结果提供一个有边界的结构规则：最后一步、无 pending observation、两个 continuation 到固定 CALL suffix、费用及 posterior 不确定盒满足上述严格 inequality 时，可以选 WAIT。规则本身不依赖 state index；本次 frozen action targets 使用了验证过的有限状态，不能据此声称新网络对未知状态已经实现一般规则。

本地 posterior 矩形证书也不等于任意全图 transition confidence set 的证明。两套完整 law 之外的全图鲁棒性仍需另行定义和认证。

### 5.4 完整 policy witness 与 root 保留

以 joint 为起点，只作五个动作替换：46、67 从 PUT 改 REPAIR；89、136、167 从 PUT 改 WAIT。其余 787 个 native actions 与 joint 相同。完整 exact DP 两 law 都得到：

| World / comparison | 原状态 正 / 零 / 负 / 不确定 | 增广状态 正 / 零 / 负 / 不确定 |
|---|---:|---:|
| IID witness−B | 195 / 247 / 0 / 0 | 1124 / 1886 / 0 / 0 |
| OOD witness−B | 106 / 244 / 0 / 0 | 534 / 1675 / 0 / 0 |
| IID witness−joint | 0 / 442 / 0 / 0 | 0 / 3010 / 0 / 0 |
| OOD witness−joint | 5 / 345 / 0 / 0 | 34 / 2175 / 0 / 0 |
| OOD witness−v1 | 3 / 347 / 0 / 0 | 24 / 2185 / 0 / 0 |

这几组计数在两 law 恰好相同；数值收益不同，不应把两个环境混作一个。四个 law/world root 相对 joint 的 exact coupled difference 都是 `[0,0]`。所有五个替换点不在 joint root support 内，因此保留 root 的结论也可由轨迹支持集直接证明。

反过来，如果只把新增三个点改回 B 的 REPAIR，确实也可以两 law 全状态≥B 且保留 joint roots，但会在旧 law 的 24 个 augmented contexts 严格低于 joint。该较弱方案和全部结果也保留于 `ROBUST_POLICY_ANALYSIS.json`。

### 5.5 一般鲁棒 policy improvement 条件

令 x=(s,c)，L 为待认证的 law 集合。对 baseline B，若同一个动作选择满足

\[
Q_B^\ell(x,\pi(x))-V_B^\ell(x)\ge0
\quad\forall x,\ell\in L,
\]

则 finite DAG 反向归纳给出 `V_π^ell(x) ≥ V_B^ell(x)`。终端项直接成立；continuation 由已证明的 successor 非退化和非负概率期望传播成立。若要求 native policy 不读入 c，则同一 s 的动作必须对其全部 c 成立。

如果要同时保留 B 与 J 的逐状态上包络，可定义 `F^ell(x)=max(V_B^ell(x),V_J^ell(x))`，并要求 `T_a^ell F^ell(x) ≥ F^ell(x)` 对所有 law 成立。baseline 自身总能保证 baseline retention，但不保证 J 的 root 增益；两者必须分别认证。本例 WAIT witness 给出一个更强、可完整检查的可行解。

## 6. 证据、失败保留与资源

主评价 CPU 5.93 秒；独立 audit CPU 4.69 秒；最初 policy feasibility discovery CPU 6.92 秒；加入 WAIT witness 和局部盒证书后 CPU 8.45 秒。每个过程单核、60 秒 CPU/墙钟限制，零 gradient steps、零新 model/native calls。

主评价的第一次尝试在 DP 前因非法动作对应空 branch list 未跳过而触发 assert，未产生 utility 结果；该 attempt 的 plan、代码、stdout/stderr 原样保留。第二次仅修复跳过空列表及断言上下文，不改候选、环境、目标或评价门。Discovery 阶段的初版 policy-space 结果也单独保留，后续加入 WAIT，没有覆盖 v1 的失败。

关键文件：

- `PLAN.json`：在 utility 计算前冻结的候选、reference、public/source 输入及语义。
- `RESULT.json`、`DETAILS.json.gz`、`DERIVED_LAW.json.gz`：五个冻结策略的完整新环境结果、exact values/deltas、严格数值 probability bands。
- `INDEPENDENT_AUDIT.json`：独立高精度过滤与 Fraction vertex DP。
- `COUNTEREXAMPLES.json`、`COUNTEREXAMPLES_EXPANDED.json`、`NEGATIVE_CONTEXTS.json.gz`：原失败、详细状态、全部负比较与可达路径。
- `ROBUST_POLICY_ANALYSIS.json`：两 law 的三种 policy-space witness、所有 comparisons、continuous-cost 和 local posterior rectangle 证书。
- `evaluate_environment.py`、`audit_environment.py`、`robust_policy_analysis.py`：可审计实现。

冻结 `ROBUST_POLICY_ANALYSIS.json` 的 SHA-256 为 `e1ebea7d53fbe3757ff3ba8ffebead2b4098bda59b1525d233576c79d4852a54`；脚本 SHA-256 为 `9359213da649736fa1bab001dbf546067811d71509e97c85e51b5a31bbea5393`。本报告不把动作可行性当作后续 v2 的实际 native 验证结果；后者必须在新证据文件中明确给出。
