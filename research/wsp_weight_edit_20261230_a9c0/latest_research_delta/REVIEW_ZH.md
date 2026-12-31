# main 020b83f：十一项 HCSN 新研究的只读综述

固定仓库与提交为 `TrillionniumFoundation/hepta-private-ci@020b83f3208b06d1413e1da5642c6003ea6dd35f`。本次直接取得九目录 28 份文件并逐一核对 Git blob；架构代理另核对两个 Gaussian 目录的 13 份文件。本次新增模型、native、拟合、数据生成和生产变更均为 0。此处是既有证据审阅，不是独立重跑或全部证明的形式验证。main 后续前进不改变本轮固定证据。

## 1. 十一个目录的完成边界

| 目录（均在 tools/hcsn） | 实际完成 | 尚未证明 |
| --- | --- | --- |
| feature_identifiability_20261230_r2 | 条件下完整精确 Call/F/G 族七坐标重构；13项检查通过 | 有限含噪数据或任意网络权重可恢复 |
| feature_window_inverse_20261230_r2 | 七固定观察、缩放半径1e-10盒上的统一逆界 | 宽域或实用噪声下反演 |
| feature_centered_inverse_20261230_r2 | 同一观察和A，严格盒扩大到1e-5；点值误差门 | 整个参数域可逆、全程序HIA误差界 |
| feature_target_inverse_20261230_r2 | Colab上5目标各3步；2负目标明确区分 | 无导数算法、通用权重编辑、任务收益 |
| phase_adjoint_20261230_r2 | 短区间和一个参考周期时长资格 | 三倍时长通过、周期分支导数或提速 |
| phase_orbit_20261230_r2 | lower/upper两片实际通过，各28扰动点 | 区间存在唯一性、直接编辑已执行 |
| phase_response_edit_20261230_r2 | 保护性编辑源码、证明和前置门 | 本目录尚无实际编辑RESULT |
| task_edit_20261230_r2 | Colab正式面板、真实F32、冷消费和存储审计 | 八候选全拒绝，任务保持仍失败 |
| task_margin_edit_20261230_r3 | TRAIN LP诊断及两固定修复集合精确下界 | 所有修复集合不可行或新未见任务结果 |
| hia_gaussian_20261230_r2 | 软件binary64原语及实际数值结果 | 整个HCSN原生化；标量实测更慢 |
| hia_gaussian_fixed_20261230_r2 | 独立Q58/Q62原语和实际数值资格 | 无成对基准，不能宣称加速 |

## 2. 七坐标状态参数：从可辨识性到真实局部反演

**完整观察与有限数据必须区分。** identifiability固定金融期限、票息参考和物理资产单位，按阈值、Gaussian远尾、股权指数尾及两点ODE jets重构七坐标。条件包括正边界/继续区、停止条件、尾系数K≠0及非退化两点系统。所验盒内 -47<K<-34，行列式严格下界>4e-7；13项通过。仅F/G可几乎不变而Call改变约1.83377e-4；binary64在x=40已经Call=1、F=G=0。精确函数含有的信息可能在数值表示中丢失，不能推广到任意模型电路。[I]

固定观察为 F(80)、F(90)、Call(100)、Call(150)、G(80)、Call(80)、F(100)，资产位置不随内生边界b移动。window以固定尺度S和有限小数矩阵A证明 sup||I−A Df||∞<1/2、||A||∞<70000，逆常数可取140000；最初仅在||z||∞≤1e-10通过。R11实际值差约3.94e-15，已经暴露盒尺度反演的数值精度限制。九个预定半径及失败均保留。[W]

centered保持同一观察/尺度/A，以中心化二阶包含把半径扩大100000倍到1e-5，q上界约.2872433；关闭节点Taylor收紧，同半径q约6.8698，失败。保证依赖mpmath.iv外向运算，并未形式验证整个库。点值门为
`||z1-z2||∞≤140000(||ŷ1−ŷ2||∞+eps1+eps2)`；
实际两点上界6.5009264e-7通过预算1.25e-6，却拒绝1e-8。两点已知，这一步本身不是未知目标求解。有限HIA误差最大值也不能替代统一七观察误差界。[C]

target进一步使用 `T_y(z)=z+A(y−f(z))`。中心位移严格上界≤5e-6给出自映射收缩；严格下界>1.5e-5排除盒内根；中间只称未验证。Colab首跑5个clean/noisy目标均3步完成，总21严格点值调用（中心1、迭代15、盲评5）。两个负目标分别self_map_not_verified和proved_no_root_in_box，各0新查询/更新。带噪真参数偏移仍约2.136e-9/2.136e-7，低残差不表示噪声消失。[T]

此求解器没有BP/梯度下降更新，但A、Jacobian/Hessian及域证明依赖解析导数，不能称无导数。后来把Decimal abs改成copy_abs，修复极近超盒输入被舍入进域的问题；输入专用回归新增金融查询/求解为0。原科学RESULTS仍绑定d95fb6c首跑，未冒充修后完整重跑。程序先求解后加载真值，是接口隔离而非人工双盲。[T]

## 3. 相位与轨道：导数资格和编辑执行分开计数

adjoint短资格100次模型调用通过，14参数对前向变分尺度化相对差约1.71e-13，并有独立有限差分。伴随使用原前向稠密轨迹；离散观察loss的jump=residual/(2N)不是状态reset。one-period实际完成66次调用、193.7398秒，provider为本地CPU回退，原Colab请求未执行；固定初态和总时长，不是完整周期分支。单次伴随/旧变分耗时比1.07578，短资格也更慢。固定头没有three-period结果，不能记为通过。稠密轨迹存储随接受步数增长，也不具有总内存常数保证。[A][AS][A1]

phase_orbit解四状态与周期共同闭合的bordered系统，不单独求逆奇异M−I。固定归一化相位导数保留
`DηΦ_sT=M(sT)Dηy0+S(sT)+sF DηT`。
**README仍写等待，但实际LOWER/UPPER JSON均completed且acceptance=true。** 来源均e4f92a0f，每片七参数、两步长、正负两侧共28个实际重求周期点；lower/upper完整积分152/118次。lower额外通过事前增加的十倍ODE容差稳定性门。它是数值局部分支资格，不是区间存在唯一性或全局稳定证明。[O][OL][OU]

phase_response源码仅允许上层七参数变化、结构性保护下层自治周期，采用 Δx=P cᵀ d/(c P cᵀ)，有SVD对照及三档目标。它依赖解析导数、前向变分和Newton求根。固定头本目录没有实际编辑RESULT；前置两片通过不能替代本编辑驱动的来源核验或真实候选验证。[R]

这些问题的状态是四个连续ODE量(z1,a1,z2,a2)，两层14金融坐标；继续区光滑、固定切换/观察时刻是重要前提。First-Passage状态触发、事件时间变化和离散reset需要额外项，不能被已有伴随或相位资格自动覆盖。[A][O]

## 4. 真正任务保持：失败已有明确结构和预算解释

task_edit是另一种表示：fast/slow四个boundary/ready差加20个三次单项式，共24手写特征；真实2×24中心化F32读出，不是完整金融Call/F/G参数图。Colab正式面板实际Stem.step共351874，HCSN与同维EWMA各四次直接QR/transport/ridge解，八候选全部在生成留出前被校准拒绝。没有BP/自动微分/梯度优化器，但仍在求监督二次目标。[E]

校准门为静态至少+5pp，两个动态任务各退步不超过2pp。HCSN p0静态+21.875pp而单翻转−84.375pp；p16静态+4.6875pp、单翻转−3.125pp；p256零改进。EWMA同样取舍。保留prior的零退步不是成功编辑；机械检查和存储审计通过也不改变任务失败。[E]

保护矩阵对存储行满列秩，因此若严格保留全部旧实值分数，读出改动只能为零；这不排除近似分数保护、符号保护或新增状态。既有unknown-Bayes观察器在六留出场景实测满足同一+5/−2pp预算，但带额外过程假设和belief状态，不是本轮持久权重编辑成果。下一步必须区分目标过强与状态不足；不能把看过的留出再称新数据。[E]

task_margin开发只读旧TRAIN384行/192对，8次LP、0新核心调用。无保护p0静态达98.4375%，却改变158/256个动态旧预测；保护候选静态仍70.3125%，没有收益。数值/存储admitted不是任务采用。[D]

随后每表示仅一个预先固定的修复集合探针，共354条约束。去掉预算后实际F32字段都把静态TRAIN从70.3125%提升到87.5%，动态旧预测0/256改变；实际加权L1代价1612.07575/253.06984，均超预算。独立精确dyadic/Fraction对偶给原始边际问题下界：HCSN>1465.48707、EWMA>230.10001，均严格大于4。[M]

该证书足以停止同表示、同修复集合、同度量预算的重复优化；不是所有+5pp修复集合或新增belief都不可行。此为TRAIN-only，旧R2留出已暴露；新的452226核心调用正式面板未执行。HiGHS是凸优化器，“无BP”不能写成“无优化”。[M]

## 5. Gaussian原生化：组件正确，没有完整网络或提速结论

架构代理核对两目录13份原文件。软件binary64版CDF/导数各8138次实际调用，同7检查通过；各846真值点最大误差8.75375e-17/3.74137e-17。独立Q58/Q62 fixed版对应5.56355e-17/2.72605e-17；27组隔离R11值差最大7.95808e-13，尺度化Jacobian差1.29516e-9，按原门通过。[G][GF]

两版仅隔离替换Phi/logPhi的值和切线；exp/log/sqrt、自由边界装配、solver、状态演化、参数与读出仍在host。切线逼近光滑真Gaussian，不是量化映射处处的经典导数。它们不能替代P1间隔投影或R4矩阵解的资格，更不证明Laya/Pen已有完整Belief/Reset/Continuation/NDU语义。[G][GF]

旧软件浮点同进程九轮标量计时比SciPy/NumPy慢12.9866/12.1457倍。fixed只有benchmark_paired.py，在此头未见成对性能结果；不同环境资格时长2.7829/.5631不能相除称加速。fixed SERVICE_BUILD只有59计划完成及收据摘要，无旧目录同形逐例measurements；本次未把全部非法输入native trap原收据称已独立复核。详细范围另见GAUSSIAN_PEER_REVIEW_ZH.md。[G][GF]

## 6. 与本轮WSP的关系

- 可命名金融参数的局部编辑已具备“小域证明→target-only求解→误差门”的实证路径；不等于GPT识别任意未知权重电路。
- 先检查编辑支持、保护矩阵秩和可达性预算。精确不可行下界出现后，重复相同设置的优化不能关闭障碍。
- 状态改变要明确连续轨道、固定时刻切换与状态触发reset；这几类导数和资格不能混用。
- Belief正对照为新状态研究提供线索，但它是既有解析观察器，信息条件必须公平，不能移称HCSN独有成果。
- 数值求解、F32/ABI物化、历史任务质量和前瞻价值要分别验收；最终仍由完整候选的任务/NDU门决定。
- 本综述未修改任何旧协议或结果，也未重复其执行。28份直接来源与摘要见SOURCE_MANIFEST.json；Gaussian另有13文件独立只读归档。

## 固定一手来源

[I]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/feature_identifiability_20261230_r2/README_ZH.md
[W]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/feature_window_inverse_20261230_r2/README_ZH.md
[C]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/feature_centered_inverse_20261230_r2/README_ZH.md
[T]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/feature_target_inverse_20261230_r2/README_ZH.md
[A]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/phase_adjoint_20261230_r2/README_ZH.md
[AS]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/phase_adjoint_20261230_r2/SHORT_RESULTS_ZH.md
[A1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/phase_adjoint_20261230_r2/interval_results/ONE_PERIOD_RESULT_REVIEW_ZH.md
[O]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/phase_orbit_20261230_r2/README_ZH.md
[OL]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/phase_orbit_20261230_r2/results/LOWER_RESULTS.json
[OU]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/phase_orbit_20261230_r2/results/UPPER_RESULTS.json
[R]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/phase_response_edit_20261230_r2/README_ZH.md
[E]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/task_edit_20261230_r2/RESULTS_ZH.md
[D]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/task_margin_edit_20261230_r3/DEVELOPMENT_ZH.md
[M]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/task_margin_edit_20261230_r3/REACHABILITY_RESULTS_ZH.md
[G]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/hia_gaussian_20261230_r2
[GF]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/hia_gaussian_fixed_20261230_r2
