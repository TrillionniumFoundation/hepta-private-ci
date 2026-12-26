# Q24 critic 导出误差：由已计算状态的精确范数收紧

## 1. 结论与适用范围

原通用上界 `25728 / Q24` 保留。对于同一个已经计算、已付费并绑定来源的左右 384 维 Q24 状态，可以直接由整数平方和导出更小的逐状态上界；不需要重新调用 encoder，也不需要读取标签、CAL 或 TEST。原 packet 没有“量化后 L2 范数 ≤ 1”的证明字段，因此本补充不将该结论设为默认前件。

这是同一组 F64 系数所定义的精确实数仿射函数与原 Q24 执行函数之间的误差界。它不证明拟合误差、teacher 准确性、任务风险、actor 最优性、真实 NDU 改善或任何物理费用。实际 F64 BLAS 求和输出若也参与比较，其舍入误差必须另列；下文不把它设为零。原 stable fitter、exporter、selector、200 步及正在准备的执行包全部不改。此补充没有调用新旧候选。

## 2. 原代码中已经具备和仍缺的字段

| 来源 | 原行为 | 本补充可直接消费的内容 |
|---|---|---|
| S1 frontend | 每次保留 `embedding_f64_be` 的 384 个原 F64 词及 `feature_q24` 的 384 个整数；量化为精确 RNE | 固定 packet 原字身份、Q24 向量；可选的量化逐词核验 |
| S2 encoder | mask mean 后调用浮点 `np.linalg.norm`，分母取 `max(norm,1e-12)`，检查 finite | 不能单凭这段浮点实现推出量化向量的精确单位范数 |
| S7 saved adapter | 完整 pin 接合，核 384 个整数及各坐标绝对值 ≤ Q24 | 当前没有额外的 L2 范数门；可从这些同一整数计算平方和 |
| S3/S4 readout | 两个零 query/key、value=local 的单行 head；control 总点积一次 RNE；最后固定 clip、尺度 64 | 正好三个点积舍入项；原工作、paid mask、预算不变 |
| S6/S8 export | 每个 F64 系数精确 RNE 到 Q24；保留精确误差及 head 身份 | 可用统一半 ULP，也可用每个实际系数误差 |
| S5 reference | fit 状态为两路各 384 维加原 32 controls，按完整 history/P/预算生成 | 状态与 feature 必须同源；不得把未来 full packet 当当前 prefix |

原 fit cache 的 256 个 packet 足以重建其 64 个输入、每输入 5 个 Ready history 的原 320 个特征行。只在这张已列明的有限 fit 表上取最大范数，所得是有限表界；它不自动成为新输入、CAL、TEST 或生产所有状态的界。在线逐状态界则须核当次实际可见 packet 和实际 controls，包含计算与记录的费用。完整源码身份见同包 API 的 sources；本审阅未打开真实 packet、CAL 或 TEST 内容。

## 3. 固定函数和精确逐状态上界

记 Q=2^24，左右整数向量 pL,pR∈Z^384，control 整数向量 C∈Z^32，且逐坐标 |p|,|C|≤Q。令 xL=pL/Q，xR=pR/Q，c=C/Q。对一个固定 action a，F64 系数按其精确 dyadic 实数解释为 wL,wR,d,b。比较的函数为

```text
F_a(x,c) = 64 · clip[-1/16,1/16]( wL·xL + wR·xR + d·c + b ).
```

令原 Q24 程序输出为 Fhat_a；即原 `scores_q32[a] / 2^32`。每个系数的 RNE 误差不超过 1/(2Q)。给定任何已经核准的有理上界 RL≥||xL||2、RR≥||xR||2，得

```text
delta_geom
 = 64 [ sqrt(384)/(2Q) · (RL+RR)
        + (||c||1+1)/(2Q) + 3/(2Q) ].
|Fhat_a - F_a| <= delta_geom.                                      (N1)
```

证明：两个 head 的系数误差向量各有 384 个坐标，因此其 L2 范数 ≤ sqrt(384)/(2Q)。Cauchy–Schwarz 给出左右误差不超过该数乘 RL、RR。control 项误差不超过 ||c||1/(2Q)，bias 误差不超过 1/(2Q)。原 head 的整数权重 L1≤3Q、输入绝对值≤Q，所以其点积 RNE 后仍在 ±3Q，内部 ±8Q 的 clip 不活动；query=key=0、value=local，单行 attention 与平均没有新误差。左右 head 各一次 RNE，control 总点积一次 RNE，合计 ≤3/(2Q)。最后 clip 是 1-Lipschitz，乘 64 即得 N1。Q24 到 Q32 的左移及乘 64 是原整数运算，不产生第四次舍入。证毕。

该证明不以浮点归一化结果的理想单位范数为前提，也不以 F64 训练损失为前提。原两路 head/control 的可行系数门和相同函数、相同 clip/scale 是必要条件。

### 3.1 无浮点、无小数平方根的可实现式

计算 NL=ΣpL_i²、NR=ΣpR_i²、C1=Σ|C_j|。令 rL、rR 分别为 NL、NR 的最小整数平方根上界：

```text
s = integer_sqrt(N)
r = s + (1 if s*s < N else 0)
R = r/Q.
```

采用固定有理上界 sqrt(384) < 98/5，因为 384·25=9600<9604=98²。于是可全用整数计算

```text
A = 32 · [98(rL+rR) + 5 C1 + 20 Q]
D = 5 Q²
delta_state = min(A, 128640 Q) / D.                               (N2)
```

第二个分子恰是原通用界 `25728/Q` 在共同分母 D 下的表示。N2 是两个已经证明有效的界之较小者；未证明输入范数较小时，仍不会劣于原通用界。分子/分母可不约分，比较用精确交叉乘法；消费者应保留原整数而不是经 JavaScript Number 转换。

这里每个 N≤384Q²<2^57，r<2^29，A<2^42，D<2^51；计算不需要一般大整数除法或浮点平方根。最大固定主工作为 800 次坐标准入、768 次平方及累加、32 次 control 绝对值累加、2 次 ≤57-bit 整数平方根及其最小性检查。逐状态、四 action 共用 N2；不能把这些额外工作混入已有计量而声称零成本。

### 3.2 什么时候严格收紧

只要检查到 N2 的 A<128640Q，严格收紧已由整数式判定，不依赖数据分布推测。例如，若实际两路平方和均满足 Ns≤4Q²，则可选择 RL=RR=2；即使 ||c||1=32，也有

```text
delta <= 18304/(5Q) < 25728/Q.                                   (N3)
```

这是一个条件代数结论，不是本次已测范数。若两路 Ns≤(Q+1)²，则可得更紧的

```text
delta <= 12032/(5Q) + 6272/(5Q²).                                (N4)
```

N3/N4 只说明具体前件能产生严格改进；本包未对当前保存数据声称这些前件成立。原单位范数浮点归一化、当前 source label 或有限 fit 平均值都不能代替逐字的 Ns 检查。

## 4. 实际系数误差还能进一步收紧

若实际 MASTER/EXPORT/Q24 全 pin 已接合，可取精确有理误差 eL,eR,ed,eb，定义

```text
HL = (Σ eL_i²) · NL/Q²
HR = (Σ eR_i²) · NR/Q²
delta_coeff = 64 [ upper_sqrt(HL) + upper_sqrt(HR)
                   + Σ |ed_j| |C_j|/Q + |eb| + 3/(2Q) ].         (N5)
```

其中 upper_sqrt 是明确有理外包。例如对 H=n/d≥0 和固定整数 G=2^g，取
k=ceil_sqrt(ceil(n G²/d))，返回 k/G。逐步有 k²≥ceil(nG²/d)≥nG²/d，因此该值确为上界。除以 d 的向上取整必须准确；不能先用浮点 sqrt 再声称向外包。

由相同 Cauchy–Schwarz 证明 N5。可再与 N2 和原 S6 的实际系数 L1 误差界取 min。此 min 不是在测试结果上选政策或改阈值，只是同一确定函数的多个已证明上界。它不改变任何 actor、效用、同 μ 或风险门。N5 的额外精确有理工作必须另有固定帽；本次仅给接口，不向正在冻结的运行增加该计算。

## 5. margin、selector 与递归误差接口

在同一可行 action 菜单、同一个 history/状态和同一 law 下，设真实 action value Qa 与理想系数函数 Fa 的误差已由独立前件给定：
|Qa−Fa|≤epsilon_a。令 ea=epsilon_a+delta_a，delta_a 可采用本补充的有效界。则

```text
max_b Qb - Qselected
 <= max_b e_b + e_selected + alpha_selected,
alpha_selected = max_legal_b Fhat_b - Fhat_selected >= 0.          (N6)
```

证明：取真正最优 b，用 Qb≤Fhat_b+eb、Qselected≥Fhat_selected−e_selected，相减并代入原菜单上的最大值。有限最优存在；若用 supremum 可按极限同样成立。用共同 emax 时为 2emax+alpha。原 tie-abstain 若不是 argmax，alpha 仍必须实际计算，不能用“平局”将它删除。

若某被选 action s 满足对全部其他合法 b：
Fhat_s−Fhat_b > e_s+e_b，
则 Qs>Qb，得到该状态真实唯一 argmax。若只已知 delta 而未知 epsilon，只能证明 F64 系数函数与 Q24 选择的关系，不能宣称真实任务 argmax。

本补充只替换已有递归误差链中的一个数值误差项。对于同核 L_v-Lipschitz 的有限 Bellman backup，若 u 与其导出 uhat 满足逐节点 |u_v−uhat_v|≤delta_v，则

```text
rho(uhat)_v <= rho(u)_v + delta_v + L_v max_child delta_child.     (N7)
```

由三角不等式和 max/backup 的同一 Lipschitz 前件直接得到。随后沿原有限 DAG 的完整结构支持逐 child 传播；不遗漏零频率可能分支、不替换风险资本或资源状态、不把不同 μ 的最坏值相减。encoder 表示误差、joint kernel 误差、teacher/critic 残差和动作 gap 的原前件仍各自保留。MSE下降不能填补未知 epsilon，也不能保证两路风险不劣。

## 6. 最小接入与审阅边界

无需改原拟合或 reader。后继解释性消费器从同一 FIT packet 取 pL,pR，从原 history/P/预算重建原 controls，先核完整 pins 与坐标域，再算 N2；对完整 fit 状态取最大值必须保存实际覆盖的行/包身份。对未见状态只能逐状态重新核，或另给覆盖所有部署状态的几何前件。任何新 policy 评价仍保留 paid heads、实际预算和同 μ baseline。

建议新增的仅是 `geometry_bound` 字段：两个 packet pin、history/boundary pin、NL/NR/rL/rR/C1 的十进制整数、共同分子分母、适用域、是否小于原界，以及 unknown 的 true-Q/model/calibration 误差。不把 observed=false 改为0；不新增测试族、不读取 CAL/TEST、不运行模型或拟合。本包的 API 是未执行补充合同，不是对 stable 运行的隐藏修改。

## 固定源码依据

S1 frontend 88b674fb5da2102d04979affca2e7eb6fe9bddd9；S2 encoder 4d5bd376f006ffae458822005bc27584421a1874；S3 math b29f218ea73b73a065c147381ddf64ddbd823594；S4 fit adef4898506466d96e14e4b4e5393aa9f29d66eb；S5 reference a9ff8ae53ab5f0810d46d86fa5069b03a964a2df；S6 certificates 38cabc3b01a09a63b7ddb1f730f31d1e479de2db；S7 adapter 36c59192c5dd78a0634729e9301e4bd601cdd971；S8 exporter f60fdadfc5ea5aa283585f3f5026507b9ab64021；S9 NORMALIZATION 4630cb3779f55d82ee2f17c7c521ab7562836edf。仓库统一为 TrillionniumFoundation/hepta-private-ci。完整 bytes/SHA 与实际读取范围在 API 的 sources。所有 source/科学 actual 字段与原包独立；本包执行次数为0。

## 7. 独立纯函数后继：实际 words、系数和失败前缀

第1–6节保留父数学补充的原文和当时交付范围；第4节“仅给接口”、第6节“不新增测试族”描述父包。依本次新指令，本节实现该接口并新增独立16个手算算术案例，不改或重跑任何旧资格。

本节为上述证明的 source-only 实施补充。父文不变；新模块没有导入或覆盖原 stable 24 文件。入口为 `q24NormExportBound(inputText)`，输入是完整、ASCII、canonical JSON，最多 65,536 字符。左右 384 个实际 feature words、32 controls，以及两路 384、control 32、bias 1 共 801 个实际 master/export 系数均完整提供；原 Q24 整数用十进制字符串，master 用原 16 位小写 little-endian F64 hex。action 和 work_limit 是有界安全整数。

### 7.1 纯函数与来源接合的边界

输入携带两 packet、state，以及六个 master/export 原件 pin。函数检查 pin 结构并在结果原样保留，**不读取原文件，也不声称这些 pin 已由本函数认证**。接到真实 pipeline 时，原 Reader 必须先核原字节、提取对应 words，并核原 readout 的 query=key=0、value=local、bias 及 clip/scale 等条件。当前函数定义的是这一固定 readout 的算术证书，不能用它给任意不同的 HEAD 程序背书。

state pin 必须绑定实际 history、P、used/held/remaining、paid mask、completion、controls 和可见 packet。pure function 不判定真实动作可行性；未知 ε、α、F64 evaluator 舍入和物理费用始终为 null。源包的手算夹具使用显式合成 pin 形式，绝不冒充真实文件身份。

### 7.2 完整 F64 解码与 RNE 核验

令 D=2^1074。有限 F64 字的符号为 s、biased exponent 为 E、fraction 为 f，则

```text
normal:    K = (-1)^s (2^52+f) 2^(E-1),
subnormal: K = (-1)^s f,
value = K/D.
```

E=2047 直接拒绝；负零按原字计数，但其有理值为零。只将 11 位 E 转成 JavaScript Number，不把完整 F64 words 或大整数经 Number 重序列化。程序逐个核：

- 两个 head 的每个 master |w|≤1/8，整块 Σw²≤1/64；实际 export 各坐标 |q|≤Q、整块 Σ|q|≤3Q。
- control master L1≤1/2，实际 export L1≤Q/2；bias master≤1/8、export≤Q/8。
- export 恰等于 K/(D/Q) 的带符号 nearest-even 整数；误差 E_i=q_i(D/Q)−K_i 满足 |E_i|≤D/(2Q)。

这里的 E_i 为整数误差分子，不是 biased exponent E。所有比较使用精确整数。只有全部 801 个系数及四块门闭合，`all_coefficient_prerequisites` 才设为 true。无效 source/word、错误 RNE、坐标/范数越界及工作帽失败都返回 complete=false、result=null，不“自动退回”通用界。已计算的 geometry 仅保存在 partial，并明示未完成所有系数前件时不可用。

### 7.3 实际系数 L2 外包的固定算式

固定 G=2^48。对每侧 s，令 Es=ΣE_i²，Ns=Σp_i²。由 N5，

```text
H_s = Es Ns / 2^2196,
k_s = ceil_sqrt( ceil(Es Ns / 2^2100) ),
upper_sqrt(H_s) = k_s / 2^48.                                   (N8)
```

因为乘 G² 后的分母是 2^(2196−96)=2^2100，N8 的两个向上取整都不能反向。程序以右移加非零余数标记实现第一次 ceil，以整数二分和上下平方不等式核第二次 ceil。非零 subnormal 也不会被浮点 underflow 吞成零。

使用共同分母 DQ=2^1098：

```text
delta_L2 numerator =
 64 [ (kL+kR) 2^1050
      + Σcontrol |E_j| |C_j| + |E_bias| Q + 3D/2 ],
delta_L1 numerator =
 64 [ Q Σall801 |E_i| + 3D/2 ].
```

两个分子各除 DQ。程序计算四个已证明有效的界：universal、geometry、actual_coefficient_l1、actual_coefficient_l2，全部精确比较后取最小；相等时按上述固定顺序保留首项。不通过前件或任何后期计量失败时，不能输出这一 min。

### 7.4 极端范围和计量

合法 feature 平方和 <2^57；几何 root <2^29、geometry numerator <2^42、denominator <2^51。所有系数 RNE 通过后 |E_i|≤2^1049，所以 Es≤384·2^2098。结合 Ns≤384·2^48，第一次 ceil 的参数最多为 147456·2^46<2^64；四个整数 root 每个至多 64 次二分，实际数学位长还可给更小迭代数。

即使输入为最大有限 F64，解码 K 的位长也不超过 2098，随后在 master 坐标门拒绝；不会先对它进行不受限的平方。通过坐标门后的 head 部分平方和最多 2151 bits。系数误差/外包及分数交叉乘法均在 4096-bit 帽内。每个 Euclid 最多 4096 步、四次合计最多 16384；global instrumented integer attempts 最多 250000，调用者可给更小帽。固定计数包围可保守按每系数 64 个基本算术、每坐标/累加 16 个、root 和 gcd 固定帽合计，仍小于该默认帽。

计数是显式包装的数据整数运算、结构访问和完成前缀，不是全部 JavaScript VM 指令、内存分配或物理 CPU 费用。固定常量构造、原 JSON parser、源码加载及数组/字符串开销另受源码、输入长度和固定循环界限制；本包没有实测 RSS/耗时，也没有 HIA/Rust 性能结论。

attempt 在操作前计，超帽的那次操作不执行；completed 只在实际运算返回后计。报告保留 stage、已完成坐标/master/RNE 数、checked_blocks、partial geometry、完整工作计数。complete=true 在所有分数、min 和字段构造成功后才设置；catch 始终恢复 false 并清空 result。资格入口按固定顺序 first-unexpected-stop；预期拒绝是成功核验的边界案例，不重放或改源再跑。

### 7.5 固定手算资格计划，尚未执行

8 个接受例的最终有理上界如下。所有带“half-ULP”的 master 都为精确 F64 dyadic，export ties-to-even 逐字固定。

| 例 | 构造 | 手算最终上界 | 首个最小界 |
|---|---|---|---|
| A01 | 全零 | 3/524288 | 实际系数 L1 |
| A02 | 左右 unit，各一个 head half-ULP；32 control 与 bias half-ULP | 19/262144 | 实际系数 L1 |
| A03 | 所有 feature/control=Q；801 master 均 half-ULP、export=0 | 201/131072 | 原 universal |
| A04 | head 全为可表示 2^-9；control L1=1/2、bias=1/8 | 3/524288 | 实际系数 L1 |
| A05 | 正负 half-ULP→even zero；bias 3/2 ULP→even two | 3/262144 | 实际系数 L1 |
| A06 | 正负最小 subnormal、负零 bias | (3·2^1048+1)/2^1067 | 实际系数 L1 |
| A07 | features/control=0；所有 master half-ULP | 1/131072 | geometry |
| A08 | 左 unit feature；256 个 left half-ULP master | 19/524288 | 实际系数 L2 |

A03 中每个 head 的 Cauchy 项精确等于192/Q，因此实际 L2 与 L1 界均等于原通用界。A08 的 head 误差 L2 为8/Q，得到64(8/Q+3/(2Q))=608/Q。A06 的 L1 为96/Q+128/2^1074，严格保留 subnormal 正贡献；粗 grid L2 外包更大，所以选 L1。这些都是解析值，不是运行 oracle 得出的预期。

8 个拒绝例分别为：feature=Q+1；NaN master；错误 half-ULP export；head 每坐标合法但整体 L2 超限；control 每坐标合法但整体 L1 超限；integer work_limit=1；383-word 不完整向量；全零 SHA pin。每例固定首错 code/stage 与已完成前缀。16 个完整 canonical 输入和 hand expected 随 FIXTURES.json 冻结；没有生成随机样本或访问任何实际 data。

固定入口预计16调用=8 complete+8指定拒绝，共104项检查。输出保存每个原 input_text/input_pin、expected、原 result 和计数，出第一项非预期差异即停止后续调用。两新 JS 仅做过语法编译检查，函数体调用数0；16/104实际结果仍为 null。Root 全读、冻结与授权之后才可执行一次，未授权前不运行。
