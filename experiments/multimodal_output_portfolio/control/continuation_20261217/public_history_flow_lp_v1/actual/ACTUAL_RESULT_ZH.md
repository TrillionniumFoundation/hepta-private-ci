# Public-history flow LP：实际有理数原/对偶与离散验收

正常任务 `1a28e247d88-774e-8798` 已退出0，无timeout/retry/cancel；stdout134B完整、stderr0。**10个解析例、2,116张独立完整count表、211/211项检查全部通过。** ROOT已完整接收16原件，共120,082B，逐件核全SHA、长度及原manifest；执行源码SHA为5bd40b0bc75e5e825d092a95fa1bf2f399220d77557e619c19de8977486a4935，与正常部署源一致。

## 真实解决的问题

LP以完整公开历史为策略信息，原chance/失败law与质量、partition同源；精确有理数两阶段simplex的候选必须经过原稀疏矩阵primal/dual或Farkas独立验证。再从原latent forest递归核全部质量、失败概率和partition，不以tableau内部状态代替验收。

原九例仍为6可行、3不可行，原2,101张count表未改；新增51/100例只有15张表，其中7可行。错误维数、bool/float、错误primal/dual/Farkas、12种非法原输入均按固定检查拒绝。资源截断保留已验证的可行点或边界；无法完成时报告unknown，不把资源不足当成数学不可行。

新增例给出实际不同的连续与离散结果：

- 连续最优text概率49/100、STOP概率51/100，恰满足质量floor51/100。
- Hamilton舍入为8/16、8/16，质量仅1/2，实际被判不满足floor。
- 事前固定的7/16、9/16策略重核后可行，质量9/16；未改floor以接受舍入。
- 原完整枚举器独立确认它是本例整数最优策略。
- 连续与整数partition严格差为(21/400)(exp(−1)−exp(−2))。手构dual和独立有理Taylor32/33包络均与实际结果相符。

这关闭了有限解析域内“只做连续优化后无条件舍入”的错误路径。一般真实数据上若无可行整数witness，LP仅提供已核下界，不能虚构整数上界或声称共享NN最优。

## 实际资源

共享work539,286，低于原2,000,000。发布前wall1.2954157134518027秒；user CPU1.220916、system CPU0.012018，合1.232934秒；峰值RSS22,048,768B。60秒正常外窗、45秒共享计算窗、55/56 CPU、256MiB、1MiB输出及所有原parser/LP门保持。源里的nice增量与外层nice累计；固定setrlimit赋值不能被概括为任意平台上都仅收紧。

这些是小型有理数解析验收的实际成本，不是大模型训练吞吐、BP替代速度或真实多模态部署收益。

## 资源顺序与实际执行身份

先通过HeptaRuntime正常Colab plan：任务1a28e1e93cb-774e-8754退出2，NO_READY_ACCOUNT；qiqian authenticated/eligible=true但已有runtime需显式绑定。当前已安装router的plan帮助及固定源码均没有bind/attach入口；其owner门不允许把其它request已有runtime当成本任务拥有，故没有接管或改锁。

随后正常Kaggle只读evaluate：任务1a28e21e715-774e-8776正常返回；qiqian、sunfo、tomas三候选均ready=false、authenticated=false、HTTP_ERROR。本次记录没有提供具体HTTP状态，不将它补成401/403。

因此另立desktop来源，仅四处环境适配：说明文字、fresh绝对输出路径、实验标签、CPython3.13.18→3.12.3。六个算法/检查嵌入、原九例与新例、预算控制流逐字保持；Cloud未启动科学子任务。原Colab准备包和失败记录完整保留。

## 原件入口与下一步

[report.json](originals/report.json)汇总实际211项检查；[case_09.json](originals/case_09.json)保全部primal/dual、连续策略、违规舍入、可行整数策略和独立枚举；[unknown_cases.json](originals/unknown_cases.json)保预算停止结果；[manifest.json](originals/manifest.json)绑定其余15原件。报告中的written SHA与ROOT后续完整接收核对分别保存。

当前96变量/160行等限制仍明确。下一步通过精确消去终端流变量减少真实四模态树的规模，重构全部流并重新核原latent law；这项扩展不回写本次已验收V1。共享神经网络表达能力、完整生成器训练、自然总体质量及生产调用链不由这些解析测试自动解决。
