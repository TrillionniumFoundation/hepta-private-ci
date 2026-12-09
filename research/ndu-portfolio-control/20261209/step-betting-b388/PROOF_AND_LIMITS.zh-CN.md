# 成对 proper-risk 的 anytime betting 准入

这是独立于 `ndu-step-admission-b388` 的新版本。原版本的 Hoeffding / empirical-Bernstein 区间、结果和 seal 保持原样。本版本针对一个固定的一侧候选假设，取消 repeated looks 的 alpha 分摊；它不输出一般均值置信区间，也没有对新神经候选执行试验。

## 1. 不变的实际风险对象

每一块先从冻结的 FIT/qualification 输入 law 独立抽一个公开输入。候选和 incumbent 各产生四条完整多模态路径；模型内部四粒子独立，两模型允许共享同一组新的外生创新。完整外部 Q 在实际交付后读取。

沿用原生核 k∈[0,1]，每臂 T=PP−2PQ∈[−2,1]。两臂同一输入的 QQ 项抵消，成对差 D=T_candidate−T_incumbent∈[−3,3]，且 E[D]=Delta 是所注册 proper joint risk 的真实差。六个学生 pair 不能当成六个独立样本；一整块仍只有一个统计单元。

`proper_kernel.py` 和 `base_admission.py` 从已独立审查的 v1 按原字节复制，来源和 SHA256 在 `COPIED_SOURCE.json`。所接的是实际媒体 kernel interval、完整 rational Q 与冻结模型/目标/人口身份，使用新的 evaluator seeds，禁止正式 TEST 参与挑步。

## 2. 固定候选的一侧 null

注册最低改进 tau≥0，待排除的 null 是

\[
H_0:\quad \Delta+\tau=E[D+\tau]\ge0.
\]

也就是“候选没有达到严格优于 incumbent 至少 tau 的要求”。令 Y_i=D_i+tau，F_(i−1) 包含候选提出前历史与所有已完成的 evaluator blocks。固定候选后新的 IID blocks 使 null 下 E[Y_i|F_(i−1)]≥0。

取 **在观察当前 D_i 之前已经确定** 的下注量

\[
0\le\lambda_i\le\frac1{3+\tau}.
\]

于是 1−lambda_i Y_i≥0，而且

\[
E[1-\lambda_iY_i\mid F_{i-1}]
=1-\lambda_iE[Y_i\mid F_{i-1}]\le1.
\]

所以 M_0=1、M_n=prod_(i≤n)(1−lambda_i Y_i) 是 null 下的非负 supermartingale。这里的 predictability 是实质条件：看过本块差值后，才选一个有利 lambda，会破坏不等式。

当前代码实现的是更易审计的固定 lambda，而不是开放的自适应下注 callback。上面的证明给出它属于哪一类合法过程，并不意味着所有自适应实现都自动合格。

## 3. Ville 边界为什么允许每块查看

令 sigma 是首次满足 M_n≥1/alpha_j 的时刻。对有限 N，由非负 supermartingale 的停止性质，

\[
1\ge E[M_{\sigma\wedge N}]
\ge\frac1{\alpha_j}P(\sigma\le N).
\]

再令 N 增大，得到

\[
P_{H_0}(\exists n: M_n\ge1/\alpha_j)\le\alpha_j.
\]

因此无需为十个检查点各分一次 alpha。任何采样上限、资源停止或观察历史决定的停止都可以保留 incumbent；只有真正跨过边界才形成拒绝 null 的证据。

这不是“概率 1−alpha_j 断言参数已经真改善”的 posterior，也不是 Delta 的一般 confidence interval。它控制的是 null 成立时整个序列曾误过界的概率。

## 4. 多 lambda 必须预定加权平均

对固定 component j，构造 M_n^(j)。用观察当前候选资格数据前确定的权重 omega_j>0、sum omega_j=1，定义

\[
\overline M_n=\sum_j\omega_j M_n^{(j)}.
\]

线性条件期望保证它仍是初值为一的非负 supermartingale。当前示例为 lambda_max 乘 (1,1/2,1/4,1/8,1/16)，五项等权平均。

不能用 max_j M_n^(j) 替代平均并保留同一阈值。每个 component 单独合法并不使事后最大者仍是 e-process。也不能分别运行 single-max 与五项 mixture，各用完整 alpha_j，再按哪个先成功来接受；应在本轮数据前选择一个注册方法，或者支付相应 multiplicity / 预定组合成本。

现代已发表方法背景见 [Waudby-Smith 与 Ramdas, JRSS Series B 86(1), 2024, 1–27](https://academic.oup.com/jrsssb/article/86/1/1/7043257)，以及 [Howard et al., Annals of Statistics 49(2), 2021, 1055–1080](https://www.imstat.org/publications/aos/aos_49_2/aos_49_2.pdf)。本问题所需的条件期望与停止论证已经在上文给全，不依赖把文献中的一般结论直接移植到未知神经模型。

## 5. 向上 D 与向下资本避免数值误接纳

原生物理核和 rational Q 运算为每个真实 D_i 提供向外区间 [l_i,u_i]。使用 u_i 而非 midpoint。由于 lambda_i≥0，

\[
0\le 1-\lambda_i(u_i+\tau)
\le1-\lambda_i(D_i+\tau).
\]

每个 component 的可计算资本保存在固定 Q64 整数网格上。初值整数为 2^64；若乘数是精确有理数 a/b，则下一整数资本为 floor(q*a/b)。逐步归纳说明

\[
0\le\widehat M_n^{(j)}\le M_n^{(j)}
\]

逐路径成立。对 component 作精确 rational 加权平均后仍保持同样的下界。故计算资本达到 1/alpha_j 必然意味着理想 e-process 也达到它；舍入只会损失功效，不会产生本不该有的采用。

代码不使用浮点 log 累积，不以 1e−12 容差决定是否过界，阈值比较完全用整数/Fraction。若有限精度资本归零，它不会被自动重启；重启相当于没有登记的新检验。

## 6. 候选之间仍须支付 alpha

最多 J 个候选时 alpha_j=alpha_total/J。没有候选上限时 alpha_j=alpha_total/[j(j+1)]。每个候选在提出/冻结之后得到新的 evaluator draws；对历史条件化后分别使用上文结论，再对 j 求和，整条自适应候选链的任意错误采用概率不超过 alpha_total。

失败、被拒或 inconclusive 的 slot 不退款。全部候选必须使用同一个被保留的 family directory；序号不能更名后重新使用。v1 与本版本若都用于实际选择，同样属于整体错误预算的一部分，不能各用一次 alpha_total 后仍称总风险只有 alpha_total。

每条 observation 和 decision 保留 model、objective、population identity。应用时仍调用 `verify_current_incumbent` 同时核对三项：相对于旧 incumbent 得出的证据，不能无条件覆盖已经更新的新 incumbent。

## 7. IID 输入是关键，不可用循环 strata 冒充

上文需要 null 下每步条件均值 E[Y_i|past]≥0。固定候选后的 IID 输入与创新足够；单纯“长期平均各 mask 一样多”不够。

反例：两个 strata 的 D 分别恒为 −1 和 +1，总体等权 Delta=0。若先跑许多有利 stratum，再跑不利 stratum，lambda=1/3 的资本先按 (4/3)^n 增长；阈值 3200 会在第 29 个有利块越过。总体 null 完全成立，但当前条件均值为负，所以 Ville 的前提根本没有满足。

因此本 API 要求每块独立抽取一个输入。也可以另设计每块包含全部 strata、按注册固定权重组合的独立大块，但必须改聚合器、range 与实际成本统计。当前每块八条路径的实现不支持把循环 15 masks 偷换成这种大块。

## 8. 确实节省了什么

设 family alpha=0.01，最多 32 个候选，每个候选阈值为 3200。在观测路径始终 D=−0.01、tau=0 时，single-max 的理想资本为 (301/300)^n；精确有理比较得到

\[
(301/300)^{2425}<3200\le(301/300)^{2426}.
\]

实际 Q64 向下实现也在 n=2426 过界。五项平均在 2907 过界。对应的原 EB 示例（相同 family alpha、32 候选、十个 fixed looks）需要 23,802 个 blocks。这里改变的是有效统计证据构造与 repeated-look 支出，不是删去 evaluator 工作或提高目标分数。

| 观测 D 恒值 | tau | single-max blocks | 五项平均 blocks |
| --- | ---: | ---: | ---: |
| −0.1 | 0 | 247 | 295 |
| −0.05 | 0 | 489 | 586 |
| −0.01 | 0 | 2,426 | 2,907 |
| −0.001 | 0 | 24,217 | 29,020 |
| −0.02 | 0.01 | 2,434 | 2,916 |

每块仍是八条完整路径。0.01 示例的 single-max 需要 19,408 paths、58,224 core transitions，按当前父 profile 为 3,590,480 logical credits；五项平均需要 23,256 paths。真实 wall/CPU time 必须另实测。16 次重复仍远远不能从这个规划例子推出微小更新已被证实。

表描述的是整条**已经观察到的常值路径**，不是已知未来方差为零，也不是给定真实改善时保证在这些 n 完成的 power 结论。

## 9. 主要限制

1. **single-max 可能一次归零。** 当 D=3 时 lambda_max 的乘数为零；即便真实平均改善为负，之后也不能恢复这个 component。较小 lambda 的 mixture 缓和了这一点。
2. **有限网格不保证最终成功。** 真正负均值不保证每个固定 lambda 的 E log(1−lambda Y)>0；stake 过大可能长期亏损。有限 mixture 只是覆盖若干选择，不是针对所有小效应与方差的普遍一致功效证明。
3. **数值区间和下舍入会减少证据。** 过宽区间可让真实负差无法显现；很小资本可能落到零。它们只保守，不会被免费重置。
4. **没有解决如何找到好候选。** 通过率低或全不通过时仍保留 incumbent。这个程序没有非凸全局最优、训练成功或自然语义泛化保证。
5. **law 必须定义完整。** 若实际程序在某些创新上可能失败，必须有注册的完整执行 law/失败语义，或把结论限于已证明可执行的域。中止并保留 incumbent 防止免费丢弃坏样本，但“尚未遇到异常”不能证明未来绝不数值失败；本版没有偷偷把失败 media 计为普通完整输出，也没有更改原 kernel 目标。
6. **身份字段不是身份真实性证明。** 原生 evaluator 仍须核实冻结 checkpoint、代码、目标 Q、数据角色和随机源。现有生产 ledger/权限边界照常使用；本研究模块不新增生产写入权。

## 10. 验证与当前状态

`verify_betting.py` 的精确组件已经完成：12 组 fair-null 一步条件均值；256 个世界、2048 个前缀的非零区间与粗 Q8 下舍入支配；单一/五项过程在 64 步所有停止点的精确 false-crossing 例子；predictable 与看当前结果后再下注的反例；事后 max 与预定平均的反例；alpha slot 复用拒绝；lambda_max 的零资本反例。

`sample_budget.py` 已用实际 Q64 下舍入过程复算上表，并用独立精确幂验证 2425/2426 的分界。全部是解析/有限组件计算，**零 neural calls、零 optimizer updates、没有真实候选被采用**。独立子代理 `/root/repo_core_audit` 已只读核查核心公式、区间方向、舍入方向、固定平均、alpha 支出及身份绑定，没有发现新增阻断。
