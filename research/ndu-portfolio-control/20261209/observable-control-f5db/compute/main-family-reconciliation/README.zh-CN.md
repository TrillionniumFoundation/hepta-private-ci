# 既有确认家族与拟议联合主门：alpha 账本核对

## 结论

原 ROG 研究是一次真实的四项固定模型风险差值确认研究。四个 alpha slot 都已预约，每个为 1/80，总计 1/20；原确认已经完成 2,048 个 block。原 ledger 不能退款、改名后重开或接入第五个候选并继续声称原来的 0.05 家族保证。

本轮拟议主门检验的是另一项固定候选的 **harmonic inverse objective 改善与绝对 proper risk 阈值的联合条件**，不是原四个风险差值假设之一，也不是原四槽计划中的第五个检验。因此可以将它登记为另一个明确限定的科学家族，保留旧家族和全部历史支出，并明确合并后的保证范围。不能因为目录、schema、环境或 SHA 不同就宣称重置了全项目的 0.05。

目前已知的原家族预约量为 0.05。若新家族按原联合计划预约第一个候选，其联合预算为 0.025，则这两个已知家族当前预约支出的保守并合上界为 0.075；若新联合家族未来用完它完整的 0.05 预算，则两个家族的总并合上界为 0.10。这里不假设两项研究相互独立，也不声称已经找到全项目所有历史家族。相应统计结论仍依赖各自声明的随机源、完整执行规律和 kernel 假设。

`SCIENTIFIC_FAMILY_COMPARISON.json` 保存了逐字段比较，`ORIGINAL_RETRIEVAL_MANIFEST.json` 保存原件的 host、绝对路径、完整 SHA、大小与不可变读取版本。所有原件都已逐字节核对。

## 旧家族实际检验什么

原 ledger 位于 ROG：

`/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-model-betting-b388-rog-v1/freeze/alpha-ledger`

虽然旧 BettingPlan 的兼容字段是 `role=fit_qualification`，原 PROTOCOL 明确说明其实际科学用途是 **independent post-selection confirmation**。这个兼容标签不能用来把既有支出重新解释为不计 alpha 的 FIT 练习。

令 $R_e(\theta)$ 表示在冻结数值环境 $e$、原公共输入分布和原条件目标 Q 下的 native-media joint proper risk。旧研究检验四个固定假设：

| index | candidate | reference | 原零假设 | alpha |
| --- | --- | --- | --- | --- |
| 1 | cv701 | ancestor | $R_{ROG}(cv701)-R_{ROG}(ancestor)\ge0$ | 1/80 |
| 2 | cv702 | ancestor | $R_{ROG}(cv702)-R_{ROG}(ancestor)\ge0$ | 1/80 |
| 3 | cv701 | matched raw701 | $R_{ROG}(cv701)-R_{ROG}(raw701)\ge0$ | 1/80 |
| 4 | cv702 | matched raw702 | $R_{ROG}(cv702)-R_{ROG}(raw702)\ge0$ | 1/80 |

候选对应 `cv-lr0.0001-seed202612090701` 和 `cv-lr0.0001-seed202612090702`，模型 SHA 分别是 `e43e0d60c5e12d1d007a636d49c625657bcb80a0312700123014e9409827a78a` 和 `286fd1e29963f30b1a04c4e9fdac3600a8ef6a08a21abd92f04467d9e7c0ec89`。原模型名称、两个 raw reference 和全部模型绑定在原 FROZEN 与四个 claim 中。

每个模型使用 4 个完整输出，五个模型共同使用跨模型随机创新。风险差值由 6 个 PP 对和 4 个完整 Q 项构成；因为同一个公共条件下的 QQ 项完全相同，它在候选与 reference 的差值中抵消。该差值的注册区间为 [-3,3]。这不是对绝对风险低于 0.65 的检验，也没有检验 harmonic NDU/inverse utility。

原 terminal `analysis/RESULTS.json` 记录 82 个完整 shard、2,048 个完整 block、0 个失败 shard。前三个假设在 block 773、1,526、1,005 首次 crossing；第四个最终 inconclusive。这里核对了原 terminal 与 ledger，并未重新运行它的 40,960 条旧神经路径。无论这些旧结果是显著、失败还是 inconclusive，原 claim 都明确不退款。

## 公共输入相同，数值生成规律不能混同

两个研究都使用独立均匀 mask 1..15 和新鲜均匀 63-bit seed，经原 `TargetTable.public` 生成公共输入；原 data result 身份同为：

`f2525114a7c3aba5db0641f71969b08569e915f79351b56d23799179cbe8c076`

它们共享原有限公共 renderer 和完整条件 Q。这不是因为人口定义 SHA 不同就出现了一个新的自然数据总体。新协议的 `nu_seed` 名称更明确地表示这个 seed pushforward；不能据此抹掉与旧研究共同的输入合同。

两项研究都以原 v5 sampled-core、固定 3 次 shared 加 STOP 为生成路径，使用实际离散文本与实际图像、音频、视频，以及原 native multimodal kernel。旧研究的冻结数值环境是 ROG Python 3.12.3 / Torch 2.10.0+cpu / NumPy 2.2.6 / Pillow 13.0.0；本轮为 AI395 Python 3.14.4 / Torch 2.13.0+rocm10.0.0 / NumPy 2.5.2 / Pillow 12.3.0。两个 backend 上的完整数值生成规律不能仅凭代码血缘视为逐点相同。旧确认样本不能直接成为本轮主门的统计观测。

这些共同点与差别都已保留；区分科学家族的主要理由是**被检验的模型和参数/假设集合确实改变**，不是环境换名。

## 新联合主门检验什么

新固定候选 `cv_fixed_risk-seed202612091801` 的模型 SHA 为：

`c4b12b98227a5d59804e392fec378bfef3102b794a189bf4b099b24855b56e32`

候选来自原 960 更新研究中的预先固定 FIT 规则，不是旧四个 claim 的候选。第一个 reference 为共同祖先模型 `c6bdc0649541a2062f41470b7dc2501015db09d9390ebd3faf223fd96fd88966`；共享祖先本身不能令两个不同目标变成同一个检验。

新 inverse objective 为 $J_e(\theta)=\mathbb E_{X\sim\nu_{seed}} W_\theta(X)$。原递推使用三次信息揭示、`income=1/16`、`beta=1` 和 $f(z)=z/(\mathrm{income}\,z+\beta)$，终端取完整 Q 下的 $1/G$，其中 $G=1+k_{native}$。主门使用既定 L4 positive RR 估计与固定 cap-bias 补偿，检验候选相对 incumbent 的 $J$ 严格降低。这个 $J$ 不是旧 proper-risk 的另一种写法。

第二个条件要求候选的绝对 proper risk 严格低于 $\rho=13/20$。它必须保留完整 QQ，不能用旧研究中“QQ 在差值里抵消”的算术代替。候选优于祖先并不推出其绝对风险小于 0.65；harmonic inverse objective 改善同样不推出 proper-risk 阈值已经满足。

两门都通过才构成新计划中的候选接受。既定计划按

$$
\alpha_j=\frac{1/20}{j(j+1)}
$$

分配每个新候选的联合预算，再各分一半给 NDU 和风险门。第一个候选联合预算为 1/40，两门各 1/80；无限序列总预算为 1/20。上述预算只属于这个明确注册的新联合家族。

## 必须保留的范围限制

- 原四槽确认家族已经耗尽注册槽位，保留其绝对目录、原 FAMILY 和四个 claim。
- 新联合家族应有一个持续保留且绝对路径固定的 canonical ledger；后续候选沿该 ledger 递增，不能通过换目录、重命名失败候选或更换 source alias 退款。
- 新主门的 freeze 必须在任何新科学 issue 之前声明旧家族、全部历史支出、新假设的范围以及 0.075 / 0.10 的已知并合界。
- 如果要求覆盖这些既有结果和未来结果的同一个全项目 0.05 保证，现有旧预算已经用完，不能追溯把旧支出减半或从新目录免费获得另一个 0.05。
- 同一个输入分布不意味着必须把所有参数检验塞进同一个固定四槽登记；不同科学目标也不意味着可以继续把跨家族错误率说成 0.05。
- 本核对未启动新主门、未占用新 alpha slot，也没有读取或更换新主门随机观测。

ROG 的 namespace 只读扫描覆盖其当时已有的 `ndu-*` 根和每根下面最多 4 层目录。AI395 的观察也有明确范围。它们帮助发现这一历史 ledger；不能被当作全设备、所有目录和所有历史研究的穷尽证明。
