# 正root暴露权重编辑与同容量梯度对照

177个已曝光开发世界：LP改变11动作，两个law均4正根/0负根/173零根；BP两臂均2动作，1正根/0负根/176零根。三臂相对E6全部状态不退化，有害动作变化均0。平均根收益：LP independent +0.005988804116、learned +0.006210268324；BP +0.002615204095/+0.002673959143。原R3地板仍失败：LP5/4负根、436/430负状态；BP6/5负根、446/440负状态。

全部177数据上按精确正root占用×双law正WAIT优势唯一选择iid30/state33，原READ→WAIT，两law到达率1。共享22545保护标签+1目标标签、86自由度加固定alpha1。LP是硬约束最小L∞；BP是平方hinge+L2，各10000Adam后L-BFGS。同容量和标签池，目标、停止标准、实际compute不同。LP约4.13秒、BP1.63/1.82秒，不能宣称免梯度更快。

所有保护上界都正，最小1.128812984e−7，所以两个BP保护损失相同；两臂177个完整动作向量和两law逐状态价值也全相同。L-BFGS按相对函数下降停止，未达到请求gtol=1e-12。LP8个微小线性约束残差约5.9e−17；两BP目标下界欠约2.3/2.7e−9，仍留约9.51e−7真正动作翻转余量。最终资格依赖实际scalar门和精确DP，不以近似残差代替。

## 成本与净收益边界

扫描消费153968个旧teacher值、逐项Bellman一致、354次占用传播，CPU11.098秒。三臂完整177评价CPU91.972秒、wall92.413秒，执行230952次残差门和1062次候选DP；父Actor输出在此开发事件复用原缓存。本轮独立新64世界另执行真实E6/R3全图，不混称历史epoch逐字相同。

LP平均每根门调用4.44693/4.44698次，177等权混合的每次额外价格break-even为0.001346726941/0.001396513943。BP为约4.43578/4.43587次，break-even0.000589569853/0.000602803228。逐根净不退化的统一价格上限对三臂均为0：任何严格正的每次额外门价格都会让173或176个零raw收益根出现净损失。因此不能称生产NDU通过。每root精确收益、占用、调用与break-even均在EVALUATION_ALL_CASES.json，汇总在COST_SCOPE_ANALYSIS.json。

## 可复核文件

SCAN_PROTOCOL/SCAN_RESULT保存目标选择，FIT_PROTOCOL/FIT_RESULT保存构造和成本；三份PARAMETERS.f64le是冻结候选。EVALUATION_PROTOCOL、evaluate.py、EVALUATION_RESULT、EVALUATION_ALL_CASES与OUTPUT_MANIFEST绑定实际前向和DP。完整输出在/tmp/wsp0b80-neuron-bulk/root_candidates_qualification_v1。独立只读审查位于相邻weight_space_review。

原程序development_qualified_vs_e6布尔只编码全状态非负和正根；协议另要求无有害动作变化，本次三臂该计数实际均0，所以完整合取也通过。保留原文件，不把字段本身描述成自动检查了全部条件。全部177仍是开发/资格集，LP和BP目标不同，本结果不证明全局最优、通用方法优势或所有blocker闭合。
