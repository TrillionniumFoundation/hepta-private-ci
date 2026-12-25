# 保存值诊断：字段、范围与可证结论

这是固定robust96试验的后处理接口说明，不是新owner或当前请求变更。尚未执行下面任何有理/数组诊断；Root决定是否另行冻结有限保存值程序。零模型/AD/LP不等于零I/O或零算术费用。

## 1. 先按真正完成的范围分类

从同一运行的SOURCE_FREEZE、外层RESULT、内层RESULT/DRIVER_RESULT、SEARCH_RESULT、各TRIAL_RESULT/DECISION/SUMMARY、MODEL_ROLES和manifest建立唯一seed/k集合。每种子最多8槽、共24；未开始、word未决、word拒绝、cheap拒绝、CE拒绝、accepted、incomplete分开。

来源沿本次原checkpoint、70文档及54word API闭合；不按文件名猜方向，不复制旧实验数值。baseline cache只沿本次完整origin和实际pin回读；missing原件不得靠重建旧TRACE或新模型补齐。r2只修parent dispatch schema；v1未执行，不能把源码阻断记成实际模型失败。

## 2. 每个完成候选的最小诊断记录

| 量 | 保存来源 | 结论范围 |
|---|---|---|
| seed/k、512 ID、96顺序、两role父子SHA | 来源准入、PROPOSAL、MODEL_ROLES | 同一实际对象；不混不同checkpoint |
| ideal u、actual s、rounding e、||s||∞、inward索引 | slot.direction/radius/actual_steps及两组原/新words | 字值变化；g·e需原g再做96项有理乘加 |
| p、p/4 | root_reference_prediction、armijo_reference_threshold；DECISION独立解析 | uniform目标斜率与冻结阈值 |
| 1536 hard_bounds、512 root_bounds | word form/check | actual s的参考外包余量，不等于物理非线性门 |
| 5项mean_delta及negative_counts/rows | SUMMARY和完整TRACE标量 | quality/正确率/pixel/MAC/reward均值及个体损失 |
| G、mean conditional gain、root_moment两端 | 仅evaluated的SUMMARY | ΔJ−p、Armijo deficit、moment变换项、context风险折扣 |
| 每行两moment/条件CE与payload pin | CE_TRACE_000到480，每卷32完整行 | 固定epsilon全部顶点，需匹配同ID/role及reward+law SHA |
| history_qplus_TV、output_bytes_qplus_TV、Pstar_history | 物理TRACE的paired和endpoint.metrics | 概率移动与图像字差分开 |
| 叶数组与完整ZIP库存 | ARRAYS各卷及本次origin | law/payoff、pixel I/TI、MAC归一/整数差、reward舍入恒等式 |
| observed_work、copy/I/O、owner时间、上游reverse | TRIAL_RESULT、MODEL_ROLES、父账和实际H | 实际费用，不填计划最大值当实际 |

单位独立保存：p/G/CE为原净reward效用单位；quality/pixel为评分单位；MAC为注册Linear MAC；CPU/wall为时间。不可直接相减。参考行如果正缩放过，先按来源还原单位，再与原MAC/quality差比较。

## 3. 零新 exp/log 的标量层

对每个evaluated trial，沿SUMMARY的原interval图计算
\[
E_{\rm total}=G-p,\quad A_{\rm deficit}=G-p/4,\quad
\Delta\Pi=\text{mean_conditional_net_CE_gain}-G .
\]
再用root moment的正区间比值算正文Y、E_M、K_log。区间相减可能因相关性变宽，不得删端点求更好符号。区间整数以2^160为分母，保留十进制/hex整数字符串lossless解析，不能经JS Number改写。

hard_bounds=[l,u]变成signed改善余量[-u,-l]；root_bounds已是改善余量。零hard上端虽合格，零余量仍保留。记录每组最小下界及全部tie索引；actual cheap失败只说明该点的实际指标与参考保证之间有偏差，未指出误差发生在哪层。

完整CE_TRACE按保存行序累加512个160-bit moment，再沿原over(512)外向除法重核SUMMARY的root_moment。不得平均CE替代root，不换成浮点mean。若要重演root ce()本身，则新增log必须另计；零新log层只核保存标量之间的有理一致性。

固定epsilon hard的充分统计是每项完整signed vector的mean、max及全部argmax。root严格符号可用正文式(20)的moment差上包围，无须log；完整两端moment可给比值上界r_U及零新log的保守量级下界(1−r_U)/5；直接评估或收紧−log比值才另计log。单个max Δmoment仍不能替代完整paired ratio的量级计算。

## 4. 不追加模型，但需数组/TRACE的精确层

每trial有512×320=163840个paired叶；24上限为3932160个paired叶。这是遍历尺寸，不是已执行费用或Fraction操作上界；未固定解析/checked Arithmetic/输出实现前，不声称算术预算已闭合。

每行先保留两端q+总分子D=2^208、320叶标签/费用、完整shape/dtype、同上游门，再计算：
1. 式(9)三项law/payoff分解及式(10)Pstar/q+分解，逐行及均值恒等式残差精确0。
2. pixel的I/IT同字；10个I与100个TI归并式同320叶差精确0。前提失败即报告契约/证据问题，不能使用抵消。
3. MAC的10prefix整数式同320叶成本差精确0；按保存actor2权重归一化，再核ΔM_norm和paired量化残差。原p_T投影的normalization差单列。
4. 保存reward、quality、整数MAC、固定τ形成score rounding δ；式(16)恒等式残差精确0。
5. 每端Pstar/q+ TV及paired history TV；Pstar仅从原F64权重归一，不算新softmax，不称理想实数模型概率。

这层有完整read、ZIP/NPY展开、Fraction和写出费用，都需登记。任何partial/位帽/I/O失败仍incomplete，已过若干恒等式不能覆盖未完成全量。

## 5. 仅有现存moment不能识别的部分

两端moment不足以分开CE的leaf payoff与law项：反事实如sum(q0 exp(-5R1))没有作为独立表保存。原每pair exp cache是内存对象，不持久化为逐leaf exp表。[S01,S03,S07]

若需要该反事实，应另声明读取原reward并新算exp/向外log的有限保存值诊断；不称零新exp，也不以新模型输出替代原字。即使计算，也不能独立识别原光滑图曲率与全部F64桥接误差。

以下仍未知：真实q+图导数、步附近统一Hessian/paired bridge界、策略类实现误差、一般含Z递归NDU比较原则、跨状态/预算统一policy improvement、未曝光输入泛化。两端观测不补造这些条件。

## 6. 成本收益和方法判断

通过候选至少并列：
- p、真实G和比例区间（仅p>0时相除），不能只报布尔通过；
- mean conditional gain、ΔΠ、CE/quality/correctness/pixel/MAC负项行数与完整索引；
- 实际trial数，origin/hit的forward账、恢复/copy、CE/exp/有理算术、父端重验和外层时间；
- 全部前序拒绝及后序not_run，不把first-feasible改称argmax。

若成本口径一致、部署输入分布固定、参数可复用且每请求MAC确实节约δ>0，额外搜索MAC为C，则形式摊销条件Nδ≥C。它不替代CPU/exp/I/O成本、延迟或效用收益，不容事后发明效用价格。δ跨零或无部署复用条件时break-even未知。原净reward已扣路径费，不可再重复扣同一费用。

全部拒绝时，优先说明已识别的具体残差：pixel I/TI、MAC normalization/quantization、CE moment变换项、context风险折扣。哪些是精确分解、哪些仍混合写清；不以“曲率/量化”统称全部，也不以继续缩t代替参考错配判断。

本报告没有新增可执行预算、资格或owner，没有读取本轮模型结果后选择阈值。后处理只分析当前固定选择；下一方法修改需要独立冻结的新假设与验证范围。
