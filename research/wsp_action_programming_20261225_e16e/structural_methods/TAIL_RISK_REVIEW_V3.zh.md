# Tail v3：源码费用集合、非均匀阈值族与规划结果的独立审阅

## 结论

固定生成器源码、已审阅的状态机归纳及原图费用语义下，v3 的全局名义费用集合覆盖和 `2^-38` 网格惩罚成立。代码实际使用逐步 duration 的所有和及 pooled 并集，没有将 pilot 原子或全程单一 duration 当作总体支持。

独立核对得到 full-effect **总N=56234、每域28117**；旧15-label流水线线性 CPU 估计 **10.6181717112小时**。没有发现阻断当前数值 planning 结果的错误。它不是总体准入或 power 保证，不涉及新世界、Actor、PMF计算、拟合、熵或 Git。

## 独立重建覆盖集合

`alphabet.py` 第16、30、32、34行枚举所有重复和及计数。原状态机保证 continuation数≤6、READ数≤3、REPAIR数≤READ数，且 READ/REPAIR各占一个continuation，因此 `reads+repairs<=continuing`。忽略 delay 等可达性约束只增加额外组合，不能删掉真实路径。

独立 verifier 不调用作者 alphabet/helper，而将名义费用放在整数格上，枚举各类别的计数向量。IID整数分母800，OOD分母100。每域40种允许的三计数组合得到：

| cohort | 名义费用数 | 不同名义损失数/父阈值数 |
|---|---:|---:|
| IID | 160 | 480 |
| OOD | 102 | 300 |
| pooled | 两域集合并集 | 729 |

费用包括每次 READ 的价格、每次 REPAIR 费用、每个 continuation 的 latency×duration；终止支付只有−1、0、1，故损失为fee−payoff。calls的独立目标成本不混入这项 payoff/CVaR 支持。

`Fraction(str(value))` 用于固定 JSON 数值的名义输入；二进制原字仍由 `Fraction(value)` 表示。源输入误差分别为：

```
IID: 3/144115188075855872
OOD: 129/3602879701896396800
operation allowance: 24/2^52
```

这两域的 input error 加 operation allowance 均严格小于 e=`2^-39`。latency误差比较的是两个精确输入乘积，浮点乘法误差已在24项中另计，没有漏掉或重复计算。状态机/局部费用证明和后续源绑定详见 `TAIL_RISK_REVIEW_SUPPORT_V2.zh.md`，不把后续审阅绑定冒充原run1已有的记录。

## 为什么大间距不妨碍这个 CVaR 界

每个真实损失原子 x 对应某个名义损失 l，满足 `|x-l|<=e`。固定阈值 g=l+e 因而满足 `0<=g-x<=2e`。有限总体损失支持下，CVaR的一个最小化阈值可以取在某个损失原子 x_star。

令 `F(eta)=eta+20 E[(loss-eta)+]`。对 d≥0，hinge非增，故 `F(eta+d)-F(eta)<=d`。于是：

```
CVaR <= min_g F(g) <= F(g_covering_x_star) <= CVaR+2e
```

该证明依赖逐原子向右覆盖，不依赖最大相邻网格间距。父策略真实CVaR与冻结候选阈值仍满足：

```
C_parent-C_candidate
>= min_g E[f_parent(g)-f_candidate(frozen_eta)]-2^-38
>= min_g coordinate_LCB-2^-38
```

所有期望均针对对应 cohort 的世界与条件轨迹混合分布；pooled仍以同一阈值处理混合分布。

实现对网格转成 F64 来算 pilot 矩。独立检查得网格最大转换误差为 `1/5629499534213120`；每域完整 input+operation误差再加该转换误差，仍小于 e。因此本数据定义下，转换后的 F64 父阈值也保留向右≤2e覆盖。这个额外事实**不**为 F64 概率加总、样本矩或根号提供总体置信的向外包络。

## Family 与范围

每 cohort 有2候选×2law×2parent=8组，不同 cohort 即使阈值相同也不是同一个均值坐标。风险坐标共 `8*(729+480+300)=12072`，加48个mean/calls坐标，总 M=`12120`。alpha=1/20给出delta=1/242400。独立正项指数级数算至64阶已严格超过484800，故 log上界131/10有效。

风险宽度继续是 `20*(max(U-g,0)+max(U-eta_c,0))`；pooled U取域最大值。v3第126行使用精确Fraction宽度及v2向上转换。独立逐一核对12,072个宽度，均为不低估精确宽度的最小F64字。

v3是未来固定选定的一组阈值族。不能观察未来结果后在v1/v2/v3之间择优而仍只计M=12120。当前通过已暴露pilot选择未来版本，且未来样本未用于选择，不要求把尚未执行的旧候选协议自动并入未来族。原primary96结果没有重标。

## 反例检查

1. **漏掉混合duration会破坏覆盖。** IID四次WAIT的duration依次0.5、0.5、0.5、0.25，名义fee为7/160。错误的“t倍同一个duration”全局集合缺此值。按原F64运算次序得到费用 `6305039478318695/144115188075855872`；到错误网格下一点距离约0.005，远大于2^-38。实际v3使用所有重复和，包含此路径。
2. **pooled取交集错误。** 两域损失交集只有51点，会丢掉IID原子−159/160；实际v3取729点并集。
3. **只知±e误差时，名义点不加上覆偏移不能沿用2e证明。** 对确定性损失l+e，在阈值l的CVaR函数偏差为19e>2e。这是关于一般±e合同的反例，不声称固定源的更小实际误差已经触发该错误；v3有正确偏移。
4. 仅使用pilot观察到的原子不能推出总体逐原子覆盖。作者对12,294个保存原子的检查是补充一致性证据；总体保证来自固定源集合及误差证明。

## 输出独立复核与边界

`TAIL_RISK_REVIEW_v3.py` 一次执行完成，**0.231232069 CPU秒**。只读源、source grid、聚合NPZ与结果；不调用作者helper，不读取科学PMF。完成4,527个覆盖端点、12,072个精确宽度、72条规划、216个分量的N/N−2核对、432个精确当前点/前驱不等式以及三情景汇总。

| 效应假设 | 总N | 每域N | 旧15-label线性CPU小时 | 限制组 |
|---|---:|---:|---:|---|
| full | 56234 | 28117 | 10.618172 | pooled、independent、teacher_occupancy_direct__budget_bias 对 zero159 |
| half | 128374 | 64187 | 24.239734 | OOD、independent、同候选对 zero159 |
| quarter | 320568 | 160284 | 60.530036 | 同上 |

本版固定M、pilot矩及效应假设下，full-effect 的mean/calls单独family最小N为54628；half/quarter已经由mean/calls限制。它们不是允许修改统计族后仍不变的普遍样本量下界。

作者24个完整cohort精确瓶颈矩检查及12,294个保存原子覆盖检查，本审阅读作已报告证据，没有重新执行。精确N验证把保存的F64 pilot矩当作精确规划输入，不能称作真实矩区间认证。

### 尚未关闭的可复用实现问题

- **mean/calls聚合未另存。** v3 `plan.py` 第133行只保存在内存；第138行的NPZ仅含risk_mean、risk_variance、width。独立复核借用了同一冻结数据和完全相同求值表达式的v1 `PILOT_MOMENTS.public.npz` 的mean_calls数组，全部对应整数计数一致。该文件SHA `d3ea359db4395c660a7da94b53a3d6240aba25a9bee2cf88409dbf38956ca012` 是公共重放所需依赖；不能仅交付v3 NPZ后声称独立完整重放。无需改写历史，可在后续清单列明依赖。
- **不可行分量通用分支。** 第171行允许joint N为None，但第173行仍无保护地对mean/calls的计数取max。未来若mean或calls计数为None，会抛TypeError而不是完整给出不可行规划汇总。本次所有这些计数有限，未触发，不影响上述结果。
- **未来置信API。** 仍需保守均值下界、方差/支持/log上界及平方根向上界，必要时给全族数值误差留量。当前2e网格证明、向上宽度与选点exact checks不能替代这一项。固定N、独立世界、冻结历史排除集/候选/阈值等采样前提仍需保持。

## 来源绑定

结果SHA `b3d28db85d373d53584bbeb77cf541f68be38abd2d4d5b7a2581fd7eb8413b23`；源grid SHA `58be43f94a2d06d8b99e9672bc39e4a46d513c58c74dd2f0381a68f244c27e25`；aggregate SHA `a83c60a1c8cf278198353af90206ab6c6d7ca82d65ed0692bffa3eee60b3594e`。8个本版及传递源均与冻结快照一致，包含原v1 plan/reference/protocol和v2 numerics。该审阅没有修改v1/v2/v3任何源或结果。

完整机器可读计数、反例、source pins和重放依赖保存在独立结果/receipt；public allowlist仅列新独立源码、报告、哈希和聚合结果，不包含原始私有数据。
