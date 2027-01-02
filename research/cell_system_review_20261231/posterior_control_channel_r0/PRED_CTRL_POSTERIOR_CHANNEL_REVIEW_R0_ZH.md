# PRED→CTRL 的最小后验反馈通道：精确合同与架构决定

会话日期：2026-12-31，America/New_York。本文使用仓库固定提交 02c3b793b039c6cd8d9e0cb6101017063ca049c3 的最新源；保留源文件自身的原执行日期。

## 1. 本轮实际结果

新增纯有理研究参考头与一次有限合同运行，exit 0。1,080 个向量情形、2,520 个坐标均与直接从物理梯度定义的二次 Hamiltonian 最小值一致；12 个不符合输入合同的案例被拒绝。对价值 \(V=\tfrac73p\) 的子集，正确动作全部为0，而旧 Z-only 公式在162个信息性、活动且幅度非零的坐标给出严格较大的局部控制费用。还保留两个相同 Z 却需要不同动作的精确例子，以及先限幅再补偿的反例。

这是固定局部控制接口的精确代数资格。没有生成物理轨迹，没有训练或调用模型，没有执行 HIA/native，没有采用参数或操作设备。它不求一般 HJB，不测任务净收益，也不重新执行已有 Colab 过滤资格。源/协议前后字节相同。

| 原运行量 | 实际值 |
| --- | ---: |
| 候选源／驱动／协议字节 | 1,631／8,401／1,350 |
| 原完整 RESULT | 2,091,684 B |
| RESULT SHA256 | 090ce96d5a505f63e6afc194dd08a13e05d7043db1fad34ff6c97f2aa0f586ef |
| 求值与检查至写结果前墙钟 | 1.23957229500229 s |
| 同口径 CPU | 1.226110848 s |
| maxrss | 16,384 KiB |
| CPU soft/hard、AS、单文件、alarm | 20/25 s、512 MiB、16 MiB、30 s |
| 外层 timeout | 40 s，超时后3 s强制终止 |
| 重试、模型、轨迹、native、物理动作 | 均为0 |

完整结果保存每一例的输入、原价值梯度、创新系数、输出、独立最小值和旧公式费用。数值表是预声明三种局部价值场及小范围参数的有限检查；下面的线性代数结论另作解析证明，不能把表格数量当成一般模型能力。

## 2. 为什么需要额外通道

固定活动开域，原共享隐藏漂移模型有 \(q=p(1-p)\)、\(s_i=\sqrt{2D_i}>0\)，创新系数为

\[
Z_i=s_iV_{x_i}-q\Delta\beta_i V_p/s_i.
\]

在对称独立动作盒及原费用 \(\lambda u_i^2/(4D_i)\) 下，同一个受约束问题自身的价值场要求

\[
u_i^*=\operatorname{clip}_{[-U_i,U_i]}
\left[-(s_i Z_i+q\Delta\beta_i V_p)/\lambda\right].
\]

不能把另一个无约束问题的价值裁剪后当成有界问题的最优解。共有风险预算、共享能量约束、非对角控制费用和缺失实际价值导数都在本参考头的范围外。它们需要相应状态与最优性条件，不能输入一个新 cap 后继续沿用这里的资格。

上式来自仓库的[共享漂移匹配障碍](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/02c3b793b039c6cd8d9e0cb6101017063ca049c3/tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/PARTIAL_OBSERVATION_MATCHING_OBSTRUCTION_ZH.md)，原 blob 9524c349745f55ff0f00e166080aa1f34892543b；[独立静态审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/02c3b793b039c6cd8d9e0cb6101017063ca049c3/tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/theory/PARTIAL_OBSERVATION_MATCHING_STATIC_REVIEW_ZH.md)为4f04c5de35adc9ddd847e51a970ee4d3f0a78633。根代理全文核读两件，保留其支付、可行集合、正活动时间和零幅度例外。

### 通道数的点态最小性

令 \(g\) 为同一点的价值梯度，\(L=G^\top\)，\(M=B^\top\)。一个通用线性读出能从 \(Lg\) 恢复 \(Mg\)，当且仅当

\[
\ker L\subseteq\ker M
\quad\Longleftrightarrow\quad
\operatorname{row}(M)\subseteq\operatorname{row}(L).
\]

必要性：若 \(v\in\ker L\) 却 \(Mv\ne0\)，则 \(g\) 与 \(g+v\) 的输入相同，要求的物理梯度不同。充分性：行空间包含意味着存在矩阵 \(A\) 使 \(M=AL\)。

若允许再传递 \(d\) 个线性梯度读出，最少数量是

\[
d_{\min}
=\operatorname{rank}\begin{pmatrix}L\\M\end{pmatrix}
-\operatorname{rank}L
=\operatorname{rank}(M|_{\ker L}).
\]

下界由新增一行至多增加一个可辨识维度得到；上界由在 row(L) 上扩张到 row(L)+row(M) 的一组基实现。该论证是固定状态点、任意局部梯度类别的线性代数，不自动提供全域光滑基或学习到这些梯度的方法。

对当前二环境后验，G的物理对角块可逆，rank(L)=m，核是一维，由
\((q\Delta\beta_i/(2D_i),1)\) 张成。在信息性内域，M在该核上非零，所以恰缺一个标量。传递 \(V_p\) 即可恢复它。p为0/1或所有活动漂移差为0时该缺口退化为0；固定接口可以保留一个明确的零通道。多环境时应按实际共同后验与耦合秩计算，不能仅按细胞数量复制相互独立的 posterior。

**这里需要增加的是 CTRL Value 的一个类型化反馈通道，不是第八个细胞家族。** 状态维度、可辨识方向和物理动作接口决定通道；PERC/MEM/PRED/CTRL/ACT/VERIFY/LEARN 七族与11角色的分类无需因这一修订扩张。

## 3. 两个无需数值近似的必需回归

取 \(p=1/2,D=1/2,\Delta\beta=1,\lambda=1,U=1\)。梯度 \((V_x,V_p)=(0,0)\) 与 \((1/4,1)\) 都给Z=0，但最优动作分别为0和−1/4。因此任何仅看Z的统一点态头都会丢失信息。

再取同一p、D、漂移差、lambda，\(V_x=0,V_p=4,U=1/2\)。此时Z=−1。两项整体相加为 \(1-1=0\)，正确动作0；先把第一项1裁为1/2，再减1得到−1/2。该动作虽然落在幅度内，仍有严格正的额外二次费用。验证输出“没有越界”不足以验证反馈合同。

原运行不靠候选头构造 oracle。它先按三个已声明的多项式价值场解析求 \(V_x,V_p\)，由原扩散矩阵算Z；独立 oracle 使用物理梯度与二次费用的端点导数确定最小值，并比较17个预声明的有理动作点。包含先验端点、零cap、全部/交替活动、正负与零漂移差、不同扩散和能量尺度。

## 4. 下一 HIA 接面的具体决定

建议以独立版本的研究 ABI 接入，保持已有数值 profile：

- PRED给出同一状态/时间切片下的共同后验、漂移假设、活动相位及模型身份。
- CTRL Value输出同一价值场的 scaled-Z \(s_iZ_i\) 与共享 \(V_p\)，并绑定成本及动作域。scaled-Z让局部动作核只需乘、加、除与一次整体限幅；这只是避免该核另算平方根，并非免除生成正确导数的成本。
- 数值核先检查extent、概率域、正能量尺度、幅度与活动标志，再计算全部项；缺后验导数不能默认为0。
- ACT继续从原owner取得实际执行资格、截止时间和预算，并记录真实费用与结果。数值头没有owner权限。
- HIA资格须另测实际F64舍入、溢出/拒绝、抵消误差、ABI完整缓冲及同源构建；当前有理参考未执行这些项目。两项大数抵消时，不能用本次精确0代替硬件0。

该接面可附于既有family-role/typed state机制，无需整体替换原journal/recovery。旧七个四维数值头并未据名字证明具有本合同的 \(V_p\) 语义，不能把某个空输出槽重新命名后转授旧模型资格。

## 5. 本轮完整读入的其他主线增量

[共享静态漂移 Colab 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/02c3b793b039c6cd8d9e0cb6101017063ca049c3/tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/runs/static_drift_colab_v1/RESULT_ZH.md)报告原918项、独立保存件1771项通过，12名义场景17窗口、37拒绝及2个numeric_domain_unresolved保留。共享隐环境必须先条件化再混合；单/双Cell有限资格不授予任意规模、真实观测源或完整风险账本资格。根代理本轮读取报告，未重跑其原科学或重验全部原ZIP。

[同源49状态QVI成本推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/02c3b793b039c6cd8d9e0cb6101017063ca049c3/research/hcsn/qvi_forward_backward_20270102/QVI_DISCRETE_COST_BACKWARD_ZH.md)给出与原FIFO/B3/Euler转移一致的成本backward及对偶恒等式，区分hit费用与等待费用、半格年龄特征与端点价值、escape概率与域外续值误差。根代理全文核读其498行；它是静态推导，尚未执行新成本适配器。固定矩阵路径的价值不覆盖改变完整概率law的反馈Bellman，旧分类checkpoint与新成本接口必须分别保留身份。

[NDU signed有限步读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/02c3b793b039c6cd8d9e0cb6101017063ca049c3/research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/oof_output_portfolio_20270102/signed_support_only_v1/ACTUAL_READOUT_ZH.md)已有四个反向小步的理想实数改善下界；原非负simplex的零最优结论仍成立。四步在其明确的零中心signed PCM16合同下都量化为零。该结果要求LEARN/VERIFY将真实交付编码纳入采用标准，而不是只看实数优化方向。本轮没有生成音乐、音频或波形。

## 6. 闭合位置

本片关闭“共享二环境后验控制头缺少必要方向信息”这一局部接口设计与有理参考检查。PRED的真实观察、同一受约束价值场的可靠求解/拟合、F64/HIA、原owner采用和不同未来任务全成本收益仍由其各自执行门决定。不可把一个已知解析支付上的控制头检查汇总成通用控制、foundation能力或自主RSI。

完整源、协议、原start/terminal与所有1080条输出随私密Library包保存，公开材料保留科学源和不含设备标识的结果；历史失败和并发主线源不被覆盖。

