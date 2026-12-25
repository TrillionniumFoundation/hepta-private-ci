# 最新主分支：实际权重改善、全局风险目标与强训练对照

固定主分支为 `781e41f8f1dcfaf425004649ea9c114b1a8fdeca`，比上一轮 `2ffcf440` 新增18个提交。本轮完整阅读12份主要报告与推导，另外取回6份QP协议／结果／参数补丁，并独立检查实际选中checkpoint和完整1138件归档。来源路径、Git blob和SHA256见 `PRIMARY_READBACK.json`、`qp_primary/PRIMARY_READBACK.json` 与 `qp_archive/PRIMARY_DOWNLOAD_READBACK.json`。上游已完成实验、本轮完整性核验和新存储诊断分别记账，没有重新运行上游模型、训练或概率图。

## 1. Continuation Q已有实际权重改善

新QP V3固定E6的85→48 tanh表示、解析核心及49个Belief参数，只编辑前三个Continuation读出行和偏置，共147坐标。101个预定根目标中，44个有常数冲突，46个被精确仿射／半径见证排除。其余11个在V2中虽有求解器成功状态，实际F64 Actor仍各有6–39个BAD动作；这些失败与未保存最终失败向量的缺口继续保留。

V3只对原来11个目标增加固定 `2^-30` 安全间隔。11个候选均通过76,984状态原Actor、缓存动作一致性、双法则BAD=0、177根完整DP／PMF和预定均值、总体风险、调用门。原选择器选出 `target_012`。这已是实际共享147权重的开发集改善，不能继续把全部主分支进展写成“只有状态过滤器”。

| target_012相对E6，177开发根 | learned law | independent law |
|---|---:|---:|
| 平均收益变化 | +0.0061705361 | +0.0061282784 |
| pooled CVaR95 loss变化 | −0.0029381270 | −0.0028829059 |
| 平均决策调用变化 | −0.0493245293 | −0.0493003008 |
| 收益正／零／负根数 | 11／166／0 | 11／166／0 |
| 单根CVaR上升根数 | 2 | 2 |
| 最大单根CVaR上升 | +0.03 | +0.03 |
| 相对旧Adam平均收益变化 | −0.0014615464 | −0.0013415469 |

固定开发分布上的 `mean − γ·pooled_CVaR_loss − c·calls` 对所有非负γ、c均优于E6；与旧Adam仍有收益、风险、调用取舍。QP使用额外双法则精确安全信息，不是与旧Adam信息匹配的算法比较。总体风险改善没有闭合每根尾风险门。新的 `PER_ROOT_RISK_SELECTION_PROTOCOL_V1.json` 仅冻结原11候选的后续PMF重算和第二开发选择，本轮未执行这个选择，也不改原target_012。

V3原实际工作为104次SLSQP、1,154,760次原Actor前向、2430个独有完整DP／PMF；CPU62.6930秒、wall64.3351秒。V2的25.2640 CPU秒与26.5705 wall秒另计。没有神经梯度不等于没有求解、前向、反馈或成本。

这份E6父、半径约0.629、F64序列化及根目标安全合同，与本分支的R3／原P196预算／固定8槽／RN32域不同。可以复用其成功实证，不能据此宣称原18545个约束可行。

来源：[QP结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/781e41f8f1dcfaf425004649ea9c114b1a8fdeca/research/wsp_root_policy_edit_20261222_a467/QP_V2_V3_RESULTS.zh.md)、[F64 guard](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/781e41f8f1dcfaf425004649ea9c114b1a8fdeca/research/wsp_root_policy_edit_20261222_a467/QP_GUARD_METHOD_V3.zh.md)。

## 2. 本轮实际checkpoint核验

独立保存工件分析将1138件原档案共12,315,092 B全部恢复原字节；未再展开完整持久副本。147个旧／新F64字节、float.hex、许可支持与完整模型体均一致，正向得到选中模型，逆向得到父模型；实际位移平方约0.154283645257，在原预算内。压缩容器的逐字恢复仍需原父blob。

147个新值全部不能由F32精确表示；受保护网络4177值仅48个精确F32。整网转F32会改变冻结的表示和Belief。即使假定原隐藏完全不变，仅头部存储舍入分差上界仍为1.75e-7至2.04e-7，是非根guard的188至219倍。这是通用界不足，不是实测F32动作失败。原F64成功不能直接转写成F32成功，需要保留原数值合同或另验实际转换后的producer。

新分析CPU2.331775412秒、wall2.349458747秒，0模型、0梯度、0QP、0新世界、0PMF和0选择。见 [实际存储审计](qp_archive/STORAGE_AUDIT_FINDINGS_ZH.md)。

## 3. 四约束NDU已落实为有限策略优化

新研究同时保留父策略平均收益、完成率、平均调用和总体CVaR上限。在原两个开发世界、两法则分别求κ∈{0,1/4,1}、c∈{0,1/100}的12组问题，全部达到事前1e-9容差，最大精确上下界差约1.96646e-17。

低风险learned平均收益由0.162340338升至0.223679826，调用由5.5降至1.497905024，完成率保持1，pooled CVaR保持1.05。independent收益增量约0.059705951、调用1.500441612。κ=1时一次终止Call／Put完成任务，与STOP语义不同。

求解域是完整有限策略的轨迹级混合；四约束加归一化使基本混合至多含5个确定策略。两法则分别最优不等于共享权重可实现，更不能平均两份网络权重冒充轨迹混合。固定η时父策略未必可行，原实现用Phase I与完整定价上下界处理；κ=0也保留阈值，因为风险是硬约束。这个实际进展关闭了旧三约束放任总体风险上升的特定缺口，共享权重和跨法则共同可行性仍需验证。

原运行18,366次完整DP、151,390个精确基本方程，子CPU188.6036秒、双并发wall95.5327秒；本轮未重算。来源：[四约束报告与理论](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/781e41f8f1dcfaf425004649ea9c114b1a8fdeca/research/wsp_four_constraint_ndu_20261222_a467)。

## 4. 强BP结果更新了因果解释

原65标签的五类强BP做完3000次更新后，开发选择均选回父模型。新两条300步真实Adam加入2000条固定语法监督，共2065条，八次开发查询选中LR0.001、第300步：历史新组合2556/2568，旧任务952/1000，改变757862个F32字。父为0/2568与996/1000；既有257字WSP程序重放为2563/2568与996/1000。

目标信息不足是旧短监督对照的重要解释。BP得到语法监督后恢复了大部分能力，同时发生旧能力损坏；不能据旧训练失败断言梯度学不到组合规则。WSP在这个实例上的稀疏定位和保护有优势，但首次LLM发现、语法先验、查询曝光与计算合同不相同，尚非普遍或等成本优势。

拟合与历史新测试输入重合684条，全部正确；余下1884条正确1872条，整个测试仍已曝光。本轮不称新盲测。两条语法训练子CPU5875.2987秒、双并发wall2948.0609秒。上游另做同2065标签、同LR／步数、只允许WSP定位257坐标更新的消融；固定提交内还没有其正式结果，不重复训练也不预设结局。

来源：[语法监督强BP](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/781e41f8f1dcfaf425004649ea9c114b1a8fdeca/research/wsp_scan_grammar300_20261222_a467/GRAMMAR300_REPORT.zh.md)。

## 5. 原生选择器和固定方向的边界

新HIA `wsp_bounded_select_v1` 已完成16个正式baseline／candidate native及VM样本、102个独立参考对照、103次保留lease调用，以及合成147字对象的2次F32页正／逆操作。指标比较、阈值、编辑域、平局、逆索引在HIA原生执行；模型指标真假、持久成本、整对象CAS和发布仍由宿主负责。输入声明不能替代模型NDU验证。

它使用catalog28673，与本分支保留owner的catalog61325不同；算法和资格可复用，安装、ABI和owner仍要各自绑定。本分支继续闭合实际来源接合和完整safetensors对象事务，不重复开发已有选择器。

固定q147射线的候选可达安全集合也已精确求完：最大步长仍约3.168e-11，实际producer所有动作不变。只放宽不可达状态约束没有释放这条方向，继续缩放同一方向缺少依据。另一个7臂成本前沿仅在固定过滤控制器与非负查询／门价格内排除5臂，保留PGD20和Belief49；不是全参数域最优，也不替代真实部署费用。

来源：[原生选择器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/781e41f8f1dcfaf425004649ea9c114b1a8fdeca/research/wsp_bounded_selector_20261222_a467/README.zh.md)、[可达安全射线](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/781e41f8f1dcfaf425004649ea9c114b1a8fdeca/research/wsp_actual_reachable_safe_ray_20261222_0b80/RESULT_REPORT_ZH.md)、[7臂成本前沿](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/781e41f8f1dcfaf425004649ea9c114b1a8fdeca/research/wsp_filtered_ndu_cost_frontier_20261222_0b80/REPORT_ZH.md)。
