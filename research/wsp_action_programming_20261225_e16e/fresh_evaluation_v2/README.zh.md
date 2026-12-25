# 第二批512世界：占用加权与三路偏置的确认

第二批确认固定全部六个既有base和六个共同bias结果，再取得一次entropy。它排除固定6992条历史签名，包含256个IID和256个OOD新世界；12个参数标签加E6、zero159、固定eta teacher共15标签。original-support Adam的bias为零，重复标签保留，故只有11组不同编辑参数。

本轮用348.035247325 CPU秒、352.211738781墙钟秒完成。实际原Actor调用233637次，单状态residual前向3183687次，fee扩展状态244899个，完整去重PMF12918个。两套law共1024个图在编辑策略执行前已保存。没有新梯度、确认后重选参数或生产采用。

## 主要结果

六个bias结果中五个在pooled512满足双law、双基线的四预算；原support direct仍失败。分域检查后，只有teacher-occupancy direct/Adam两个bias结果在IID与OOD都通过相同经验预算。这里的通过指固定样本内mean不降、pooled CVaR95不升、calls不增、J严格提高；不是总体或真实市场收益保证。

| 方法，learned law | Mean | Pooled CVaR95 | Calls | J |
|---|---:|---:|---:|---:|
| 原E6 | 0.183131850 | 1.258104975 | 4.389101200 | -0.175285406 |
| 真正父策略zero159 | 0.199735421 | 1.214383150 | 4.545011674 | -0.149310483 |
| 原support direct base | 0.197400298 | 1.215323700 | 4.331481577 | -0.149745443 |
| 原support direct+bias | 0.197310272 | 1.215031207 | 4.324266281 | -0.149690192 |
| 原support Adam base/bias | 0.205793653 | 1.206906370 | 4.302267805 | -0.138955617 |
| teacher-occupancy direct base | 0.210947093 | 1.217683666 | 4.804734345 | -0.141521167 |
| teacher-occupancy direct+bias | 0.212393938 | 1.192512993 | 3.963185951 | -0.125366170 |
| teacher-occupancy Adam base | 0.199902236 | 1.219153069 | 5.124230859 | -0.156128340 |
| teacher-occupancy Adam+bias | 0.212247133 | 1.190270462 | 3.948344743 | -0.124803930 |
| all-policy-bound direct+bias | 0.205122721 | 1.202536452 | 4.345511377 | -0.138966505 |
| all-policy-bound Adam+bias | 0.208512251 | 1.202496850 | 4.341279696 | -0.135524758 |

teacher direct+bias相对zero159，样本mean增加0.012658517、CVaR减少0.021870156、calls减少0.581825723、J增加0.023944313。matched Adam+bias的mean略低，但CVaR、calls和J略优；本结果不支持直接法全面优于Adam。两个all-policy-bound方案在pooled通过，但OOD相对E6仍超calls预算，故不能用混合结果遮住分域问题。

OOD learned-law中，teacher direct+bias为mean0.167701327、CVaR1.131228810、calls2.138094705、J-0.136486823；相同域zero159为0.157091740、1.194508440、2.643821260、-0.167973583。两套law的完整全部标签、三个cohort数据均在 `RESULT.public.json`，没有按表现删表。

## 严格统计和独立复核

原主协议固定96项mean/calls单侧同时Hoeffding比较，family alpha为0.05，分别使用差值范围宽度8/12。结果是**mean0/48、calls0/48下界为正**。现有样本没有通过该保守的总体改善门。4000次配对分层bootstrap只作逐比较的近似描述，不能替代同时界；没有总体CVaR/J或跨研究迭代95%结论。

独立标准库验算用6.821317105 CPU秒核对90组分布、540项精确指标身份和全部预算。它采用独立loss-CDF，未导入原risk_summary；四个顶层manifest、各512份world/action/PMF成员、6992历史签名、12份参数和精确norm均通过。192个保存bootstrap分位值独立排序核对，最大差约1.50e-16；没有独立重抽bootstrap权重。详见相邻 `structural_methods/FRESH2_RESULT_REVIEW*`。

## BP对照的隔离

完整编码器BP对照在读取本批结果前完成4096步和参数冻结。放行回执为 `full_bp_evaluation/ACCESS_RELEASE.json`，时间2026-12-25T11:33:21Z。该4287参数对照属于单独的secondary实验，不修改本12标签主族、96项统计或上述结论。它的更大非线性可编辑类和成本单独报告。

## 保留的provenance缺口

原执行间接读取 `ndu_ray_search/PROTOCOL.json`，没有把该依赖加入原INTENT的预执行hash。独立审阅确认当前版本身份与此前一致、未观察到定义变化，但当前检查不能补造历史pin。

相邻 `fresh_evaluation_v2_replay` 明确固定该依赖及scientific/evaluation协议，使用同一512个图和全部冻结参数重新执行动作与完整PMF，并要求1026份记录／manifest逐字节一致。其结果单独保存，原INTENT、原失败／缺口记录和原主统计保持原样。成功重放只能证明显式固定的实现重现保存输出，不能声称原过程已经记录缺失项。

这些世界是程序生成的有限控制模型，不是未来行情成熟标签。固定eta teacher的最优性也没有自动带上多项硬预算。任何模型采用须同时解释经验质量、统计范围、实际编辑成本及运行时身份。
