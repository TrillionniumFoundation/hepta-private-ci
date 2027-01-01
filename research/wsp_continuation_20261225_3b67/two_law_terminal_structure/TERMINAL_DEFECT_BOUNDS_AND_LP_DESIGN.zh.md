# 五处终端缺陷的精确包围与共同策略 LP 设计

状态：数学设计，尚未建立或执行新 LP，尚无新候选。所有事实输入来自已完成且独立复核的 POTENTIAL q1；不改它的源码、原结果或任何 law。第一阶段只考虑 eta0=eta1=1。这里的 LP 上界限定在这个固定 hinge 问题，绝不是全部 CVaR 策略的全 eta 全局上界。

## 1. 已保存的有限图结构

原 primary 流有 396 个节点、1453 个合法 state-action 列。所有 continuation 都使 tick 恰加 1；tick 在 0..6，终端动作终止回合。437 条聚合边中只有五处残差非零，且均严格为正：

| 缺陷边 | 父节点 u | 子节点 v | 动作 | P0=P1 | residual delta 的 Q64 外包 |
|---|---:|---:|---|---:|---|
| 174 | 72 | 167 | WAIT | 1 | [17391,17392] |
| 215 | 84 | 202 | WAIT | 1 | [13324,13325] |
| 256 | 96 | 238 | WAIT | 1 | [18432,18433] |
| 297 | 109 | 272 | WAIT | 1 | [17391,17392] |
| 344 | 123 | 312 | WAIT | 1 | [13324,13325] |

五个父节点不同，均 tick5；五个子节点不同，均 tick6，合法动作只有 {0,4,5}。每个缺陷子节点只有一条残差非零的入边，其他所有入边残差精确为零。原 Fraction 字典提供实际 delta，表中界仅便于阅读。后续矩阵必须使用原 Fraction，不能把 delta 改成 0。

## 2. 对任意共同 Markov 策略成立的恒等式

令 x(s,a)=d0(s)pi(a|s)，rho 为 q1 保存的 canonical 势。由于所有通往 tick<=5 的边精确满足势等式，对任意同一 pi，非终端以及其他非缺陷节点均有 d1=rho*d0。

任意终端 v 的精确偏差为

`epsilon_v = d1(v)-rho(v)d0(v)`

`          = -sum_{u,a->v} x(u,a)[rho(v)P0(v|u,a)-rho(u)P1(v|u,a)]`。

因此对缺陷 v，令 t_v=P0(v|u,WAIT)x(u,WAIT)=x(u,WAIT)，g_v=delta_v/P0=delta_v，有

`d1(v)=rho(v)d0(v)-g_v*t_v`。

共同终端策略仍须满足

`x1(v,b)=rho(v)x(v,b)-g_v*z(v,b)`，`z(v,b)=t_v*pi(b|v)`。

这个 z 等式是剩余共策略耦合，不能删除后声称精确实现。若 d0(v)>0，pi(b|v)=x(v,b)/d0(v)；若 d0(v)=0，流量守恒强制 t_v=0，选任意同一个合法 fallback 即可，无除零问题。source state+exact-fee 身份无别名，所以此策略无需 law 标签或历史扩张。159 特征/权重能否实现它仍是后续独立门。

## 3. 保留局部质量守恒的线性外松弛

对每个缺陷 v 引入三个非负 z(v,b)，保留

`0 <= z(v,b) <= x(v,b)`，`sum_b z(v,b)=t_v`，

`y(v,b)=rho(v)x(v,b)-g_v*z(v,b) >= 0`。

其他节点定义 y(s,a)=rho(s)x(s,a)。用 y 计算 secondary 的指标，用 x 计算 primary 的指标，各自使用原 terminal posterior。这只是放松 z=t*pi；每个真实共同策略都可按真实 z 提升到这个集合，所以它是外松弛。

五处终端的 y 总量仍精确为其原 P1 入流。前层 P1 流量守恒精确成立，其他节点亦然。因此 y 有正确总质量与合法非负 flow；不需把有质量偏差的 rho*x 伪称为概率 law。松弛允许的终端动作分配未必来自同一个 pi，所以不能直接部署 LP 的 x/y 两套输出。

## 4. 从松弛点恢复共同 pi 的严格误差界

取 primary x 重建同一个 pi，重新定义 z*(v,b)=t_v*pi(b|v)。由于 0<=t_v<=d0(v)，z* 也满足 0<=z*<=x 且总和为 t_v。z 与 z* 是相同总质量的非负向量，故其差的正部总和、负部总和各至多 t_v。

每个 leaf 的三个终端动作收益都在 [-1-fee,1-fee] 内，区间宽度 2；固定 eta 的 hinge 对 loss 是 1-Lipschitz，三个条件 hinge 系数范围宽度也至多 2。因此令 `D(x)=sum_v g_v*t_v`，松弛 y 与恢复出的真实共同策略满足：

`abs(mu1_shared-mu1_relaxed) <= 2D`，

`abs(F1_shared(eta)-F1_relaxed(eta)) <= 40D`，

`abs(CVaR1_shared-CVaR1_relaxed) <= 40D`，

`N1_shared=N1_relaxed`，`abs(J1_shared-J1_relaxed)<=12D`。

CVaR 界来自对所有 eta 都成立的 hinge 界再取 inf；alpha=.95，20=1/(1-alpha)，J=mu-CVaR/4-N/100。逻辑 calls 相等，因为仅改变同 leaf 的终端动作分配且总质量不变，所有终端动作都消耗一单位 call。primary 的所有指标完全不变。新控制器的实际 RNG/编码/运行时间未算成原逻辑 calls；这里没有质量采纳结论。

五个 t_v 对应同 tick5、不同父节点上的 WAIT。每个路径同一 tick 至多访问一个节点；原 P0 行归一且可提前终止，因此 `sum_v t_v <= sum_{tick5 s}d0(s) <= 1`。这给出不依赖策略的严格界：

`D <= max_v g_v < 18433/2^64`，

`mean error < 36866/2^64`，`CVaR error < 737320/2^64`，

`J error < 221196/2^64`，`calls error = 0`。

这是来自已保存精确外包的数学界，不是以该量级设置数值容差，更不是“这些残差不重要”的经验判断。

## 5. 固定 eta=(1,1) 的两个 LP

对每个 law 分别保留原 E6 mean 下限 M_i、CVaR 上限 R_i、calls 上限 C_i，以及该 law 自己的既定根终端基线 B_i。定义 `F_i(1)=1+20*sum h_i(s,a;1)occupancy_i(s,a)`，条件 h_i 仍用各 law 的原终端分布。

外 LP U11：primary P0 流量守恒、x>=0、上述 z/y 约束，以及两 law 各自的

`mu_i >= M_i`，`F_i(1) <= R_i`，`N_i <= C_i`，

`mu_i-F_i(1)/4-N_i/100-B_i >= tau`。

最大化自由标量 tau。每个原共同策略在固定 hinge 问题中的可行解可提升进此 LP，所以它给固定 hinge 最优值 V11 的上界。**U11 不限制 eta≠1 下的真正 CVaR 策略最优值；即使一个策略也满足 F_i(1) 预算，其真正 J 也可能高于使用 F_i(1) 的目标。** 不能漏掉这个区别。

内 LP L11：保持相同外流结构，但 secondary 条件收紧为

`mu_1-2D >= M_1`，`F_1(1)+40D <= R_1`，`N_1 <= C_1`，

`mu_1-F_1(1)/4-N_1/100-B_1-12D >= tau`。

primary 条件不变。由第4节，任何精确可行点重建出的共同 pi 都满足原两 law 三预算，并且固定 hinge 共同增益至少 tau；真正 CVaR 下的 J 不更差。因此 L11 的精确可行目标可作 V11 的下界，并间接为真实 CVaR 问题提供可行策略下界。任何新候选仍须在原两 law 上精确验收；不直接采用浮点 LP 输出。

条件 LP 有 1453 个 x、15 个 z 和一个自由 tau；y 可作为线性表达式消去。所有原合法动作暂保留，此类可能改变 root 和 continuation。未来如执行，应给它独立候选身份，不覆盖已冻结 K32/159 候选，不把它称为原 159 参数的实现。

## 6. 精确上界不能只依赖求解器状态

每个原路径最多在 tick0..6 选择七次动作，所以 primary 占用满足 `sum x <= 7`。第4节由五个不同 tick5 父节点证明 `sum z=sum t<=1`。因此可在两个 LP 中显式加入冗余行

`sum(x,z)<=8`。

不能用旧的仅覆盖 x 的 calls 行修复新增 z 列。这个质量行覆盖全部 1468 个非负变量；tau 是自由变量，不在其中。

对 primal 最大化 tau 的 LP，两个增益不等式的非负 dual 权重 lambda0、lambda1 必须满足 `lambda0+lambda1=1`，以精确满足自由 tau 的 dual 等式。其他不等式 dual 取非负有理数，flow 等式 dual 可自由取有理数。用原 Fraction 矩阵逐列重算 dual slack；若 x/z 列的最小 slack 为 -r，则 r=max(0,-min slack)，向质量行 dual 加 r 即可修复全部非负列，dual 上界增加 8r。必须再次精确核所有列。

这不会修复 tau 列；lambda 和为 1 的条件必须另验。数值 dual 转换为有理数、调整合法符号、选择 lambda 的步骤须在未来执行协议冻结；即使转换很粗，只有通过原矩阵全部精确不等式的 dual 才是上界。不能把 HiGHS 的 success、浮点 residual 或浮点 gap 当作严格证明。

精确可行点与严格 dual 都要记录源矩阵、输入 Fraction 身份、目标常数与修复量。旧研究的单 law 三随机自由度恢复规则不能直接复用：现在有两套预算、minimax 与 z 约束。若精确 basis/flow 恢复失败，保留失败；不能只把负占用截为零后称原 LP 可行。

## 7. 最小后续预算与验收门（本文件不授权运行）

建议下一次独立冻结协议只允许两个数值 dispatch：U11 和 L11，各一次；不枚举 276^2 个 eta 对，不反复挑 solver/seed。限额建议为单线程、总 120 CPU 秒、180 wall 秒、1 GiB；先确认既有 Colab/Kaggle 可用资源，不能抢其他会话。精确 stdlib 证书检查可在隔离 CPU 环境有界执行，实际依赖版本、失败与准备成本分开记账。

数值阶段最多导出一个独立共同 Markov 候选。导出/有理化/零占用 fallback 规则必须在求解前冻结，不能看验证结果再搜索新的量化或选择 root K。随后仅做这个候选在原两 law 上各一次精确分布验收，核 mean、CVaR、calls、各自基线 J 与固定 hinge 值；0 新 model forward、0 原 159 再训练、0 native/adoption。若精确验收失败，本预算止于失败记录，不能自动增加候选。

只有原两 law 的三预算全部通过且共同增益严格为正，才能称这个已曝光源世界的可行共同改进。即使 U11-L11 很小，也只关闭 eta=(1,1) 的固定 hinge 子问题。全 eta/global 范围可继续引用旧 primary 全局上界，但不能用本子问题的 dual 上界替代它；新世界和真实 checkpoint 质量完全另论。

## 8. 前瞻新 world 设计前的只读工作

下一步应定位旧 generator 的精确 commit/源文件、旧 development/confirmation/512-world 的 seed 清单、两个 law 的生成合同及策略可观测字段。先建立已用 seed 身份集合，核是否存在用户可提供且尚未曝光的 holdout 来源。不能把已曝光 law 的混合当成新世界，也不能看见新 world 后重新挑参数。

在任何新 world 生成/读取和泛化评估前，冻结待评策略的完整字节、允许输入、编码器、随机数规则、baseline、指标与失败准则；确认 source state+fee 表策略是否能跨 world 定义。若它依赖本396节点 ID，就没有可合法直接迁移的新世界策略，必须先定义可观测特征映射或证明159实现，不能拿本世界表查找假充泛化方法。此处只列规划，不生成新 seed、不运行 generator 或评估。

## 9. 本设计引用的固定证据

输入 archive SHA256 `fc1072463d66ab1a85eddde2353db431b0dc0f5c6756c58c92caec577cd31a94`；POTENTIAL RESULT `850a5f7ed41b4406a67891c965b33e55e0d00c9128689e7dbf3ab0bacdca64bb`；Fraction 字典 `fe048d7b238c89f2394a90fc69cd07d4b7e815a710c92c276371949d28353812`。原 sole-run 执行、两份静审及 root 的只读源重构均保留。本设计没有更改这些科学结果，执行计数仍为 0 新 LP、0 新候选、0 新分布验收。
