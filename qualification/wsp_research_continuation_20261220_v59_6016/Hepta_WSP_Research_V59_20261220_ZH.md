# Hepta Weight-Space Programming V59：四状态双重价值比较与 HIA 逆加法

用户日历基准：2026-12-20，America/New_York。设备与来源文件的12月21日标签作为来源时间保留。

## 一、当前结论：V59

本版把“解析算子正确而端到端收益不足”的一个具体失败，推进到有精确依据的行为修复目标：在已保存 iid00 世界、共同278状态和两条固定评价 law 下，恢复4个负局部优势状态的R3动作，其余保留e6，可同时逐状态不低于R3和e6。另完成HIA逆加法48项实际功能验证，并把源、成功结果、先前封装失败和费用推送hepta-runtime。实现同一行为目标的共享机器权重仍在构造；没有将抽象策略的结论写成已改善生产checkpoint。

### 1. 从最终损失定位到四个直接动作缺陷

原保存差值为 Δ=V_e6−V_R3。前一轮原177世界评估显示e6仍有446/440个负价值状态，平均收益不能覆盖这些退化。本版在其中已经曝光的iid00固定世界，用原始law的精确概率归一化，完成

\[
a=(I-P_{e6})\Delta=r_{e6}+P_{e6}V_{R3}-V_{R3}.
\]

两条law的负a集合均恰好为B={11,14,17,20}。另8个动作变化点30、43、59、73、101、114、150、153的a均正；532个动作未变化的检查全部精确为零。两个law各278行、合计556行完整保全。

两law的负Δ集合为{1,3,5,6,8,11,14,17,20}。前五点的a为零，损失主要由后续传播而来。因此，直接把全部9个负价值点当成9处局部权重缺陷，会混淆直接动作贡献和后续传播。现在得到的四个直接目标与此前T4/C593仿射分离中的四点完全对应。

这次扫描实际执行了2次全law归一化、578条合法动作边检查、5050个原词解码、306次选定边乘法/累加和556次减法。没有重跑Actor、DP、训练或神经权重生成。child wait4 CPU为0.162758秒，parent含归档0.124046644秒。此前V2因为错误地把任务文件owner条件用于平台解释器而在Popen之前失败；0子进程的原失败及费用完整保留，V3只改为严格核验平台解释器原有uid/gid/mode和完整字节，科学源、输入与资源门不变。参见[完整因果定位报告](../wsp_research_continuation_20261220_v59_6016/causal278/actual/Hepta_Saved278_Actual_Local_Advantage_Report_ZH.md)和[原实际字段](../wsp_research_continuation_20261220_v59_6016/causal278/actual/RESULT.json)。

### 2. 八行新比较：恢复方案同时保住两个端点

设π_B在B内恢复R3动作，其余保持e6。只恢复负a可证明V_πB≥V_R3，却未必保住e6原有收益；本版给出并实际检查第二层比较：

\[
b=1_B(P_{R3}-I)\Delta,\qquad
V_{\pi_B}-V_{e6}=(I-P_{\pi_B})^{-1}b.
\]

在共同有限DAG上，逆算子是非负矩阵的有限和。本次两条law、四个状态共8个精确b全部严格为正。因此，在原保存价值满足同一Bellman关系、共同DAG、合法动作、支付和固定law身份成立的前提下，

\[
V_{\pi_B}\ge \max(V_{R3},V_{e6})\quad\text{逐状态成立。}
\]

四个恢复点本身相对e6严格改善。其他起点的严格改善还依赖新策略到达正b点的概率；本次未求新的到达概率或新价值向量。共同状态策略仍是原278字节计划，SHA c6edf7055a137ac07414cd067bcc33c8739d44f76ac4a058d7368f4ea858d43b。

本次观测到的执行为f3caf7、exit0、1次child launch。仅处理8条基线动作边、16次保存Δ解码、各8次mass加法、概率除法、乘法、累加和减法；0全law归一化、0 Actor/训练/DP/LP、新神经参数0。child CPU0.145080秒，parent含归档0.311067511秒，完整父墙钟0.664045555秒。原ZIP140299 B、PROCESS4817 B及续接观察立即保存Library，随后只做40成员完整字节复核。

续接时曾出现工具返回缺失：摘要称末次调用执行过，但原返回不可读，冻结claim/output均不存在。原父进程的独占claim写入和fsync在唯一Popen之前，且没有删除分支；这是有文件系统连续性前提的未launch证据，不能无条件把历史执行数记零。该未知前缀单独保留；本次原源码、限额和独占claim门不变，得到完整可核验终态。本版只对可观察调用计费，不虚构缺失历史成本。

证明同时修正了路径上界的终端计数：H须使P^H=0并覆盖终止残差贡献；若只计H_c个非终止行，粗界应为(H_c+1)||b||∞。详见[完整证明](../wsp_research_continuation_20261220_v59_6016/theory/SAVED_DELTA_CANDIDATE_DOMINANCE_ZH.md)、[独立静审](../wsp_research_continuation_20261220_v59_6016/theory/Hepta_Saved_Delta_Candidate_Dominance_Static_Review_ZH.md)、[八行实际报告](../wsp_research_continuation_20261220_v59_6016/dominance8/actual/Hepta_Saved278_Dominance8_Actual_Report_ZH.md)与[原RESULT](../wsp_research_continuation_20261220_v59_6016/dominance8/actual/RESULT.json)。

### 3. 由行为目标到共享权重：原锚点与单门几何

此前T4/C593的一次LP加597行精确后验已经证明这四点与其余593点实数仿射可分。归一化方向u的signed margin至少为1。令g_κ(x)=(1+tanh(κu·x̄))/2，则目标欠激活和保护点泄漏均有exp(−2κ)界；单个隐藏单元即可表达一个软门，但释放旧单元的功能损失必须同时计入。

固定被释放单元j和接收单元k，把旧w_j合入w_k、新门读出设为v/2、bias加v/2后，精确实数关系为

\[
\Delta o=w_j(h_k-h_j)+v g_\kappa.
\]

保存H的差不是理想tanh差的自动误差上界；机器计算和来源误差仍须显式保留。即使v的Belief分量取零，第一项也可能改变Belief。因此，固定law的价值比较不能直接升级为修改后模型自身belief/law下的完整NDU结论。

单门body相对原始锚点的平方距离可写为Aκ²−2B_jκ+C_j，固定κ下的读出距离也保留旧w_j合并、bias和原始head锚点的交叉项。这给出无梯度的必要预算下界，以及固定外层选择下的凸读出内层；不证明全外层或NDU全局最优。

新原件谱系核对确认：原R4约束只覆盖196个W2/b2坐标，球心为原parent P的head；R3是初值和价值基线。原W1第3列清零单独计费，在该head半径之外。完整P、R3和e6的原字也已追溯；P只做上述列清零后，全部非head字段与R3一致，e6的非head字段与R3一致。因此新W1/b1编辑不能借用196维R4当全网络预算，也不能偷偷把R3改成新球心。完整385项R3原manifest与56项共同编译manifest已逐字核对，详见[原始锚点报告](../wsp_research_continuation_20261220_v59_6016/anchor/Hepta_Original_Head_Anchor_And_Body_Geometry_Boundary_ZH.md)。

本版发布完整[固定分离射线推导](../wsp_research_continuation_20261220_v59_6016/fixed_ray/Hepta_Fixed_Separator_Ray_Anchor_Budget_And_Safe_Gate_ZH.md)、[输入和算子预算](../wsp_research_continuation_20261220_v59_6016/fixed_ray/INPUT_INTERFACE_AND_OPERATION_BUDGET_ZH.md)与source-only几何内核。新的完整body几何绑定仍在准备，尚未执行新范数、内层求解或权重候选。T4的原一次LP结果与此次因果结果分开保存；旧报告的“因果尚未计算”属于该阶段历史，不覆盖本版的新实际结果。

### 4. HIA逆加法48项通过，真实链接入继续推进

在已完成真实9093次原生投影之后，HIA inverse-add64的首批48项实际功能验证全部通过：32项语义例、16项前置拒绝，完整返回字、输入、输出、832 B工作区和三页哨兵均与冻结期望一致。使用同一46952 B ELF，SHA ec92e22245338bfbed1837743bebb6ea8ab7b412e11458a252d9bdfcf20d4fa4。

内核在有界有限binary64输入上求使RN64(q+c)≥t的最小可表示q，保留ties-to-even和零规范。先前第一次尝试已经完成构建，却因测试工厂struct.pack的8字段只有7个实参而在reference/target之前失败。第二次只补保留零字段，消费原ELF，新增assembly/verify/emit/compile/link全部为零；48 reference与48 native实际完成。原失败的incomplete/unknown标志、异常、事件、构建产物和成本没有改写。

本次144个映射全部关闭，147条事件完整，三条完整页流保全。两次尝试合计父+child CPU1.652323578秒；更早一次source_text生成另计0.024902093秒。局部target CPU记录为零是计时粒度问题，不能称零成本或据此宣称加速。

完整源码、两次实际小件、字节复核和Library索引已推送hepta-runtime提交[c1be5e6c6180219f75b120b5480b5ca489ebe3d8](https://github.com/TrillionniumFoundation/hepta-runtime/commit/c1be5e6c6180219f75b120b5480b5ca489ebe3d8)，50件702754 B已完整远端读回。详见[实际报告](https://github.com/TrillionniumFoundation/hepta-runtime/blob/c1be5e6c6180219f75b120b5480b5ca489ebe3d8/experiments/weight/hia_inverse_add64_actual48_20261221_v2/QUALIFICATION_REPORT_ZH.md)。下一步把同一ELF接到原all147保存的18117条真实逆加法链，直接消费原t/c/期望阈值字，不重跑已完成的48例、9093投影或宿主逆像。本版尚未把18117条列为实际通过。

### 5. 直接编辑与训练的质量对照及消融方向

三项已曝光开发任务保持原固定比较结果：W复播官方统计权重构造，G同预处理、同架构、三个固定种子，各1000步full-batch Adam，只取末点。未增加新的AUC或把恢复性复现计成独立样本。

| 数据集 | W 五折平均AUC | G 三种子平均CV AUC | 已观察结果 |
| --- | ---: | ---: | --- |
| Churn | 0.9267693756411562 | 0.872173119447587 | W高于三个固定G种子 |
| Credit-g current-pre | 0.7711130176161062 | 0.7281634637382749 | W高于三个固定G种子；部分fold由G胜出 |
| Blood | 0.750309877955759 | 0.7501676519196542 | 均值接近，G seed1高于W |

Credit-g共享当前训练折预处理的对照已经闭合；历史pre差异和原失败仍保留。下一项最小消融已形成[方法与映射源码](../wsp_research_continuation_20261220_v59_6016/initialization_source/METHOD_SOURCE_ONLY_ZH.md)：每折比较统计W初始化与原seed0初始化，均固定1000步Adam，计划10 fits、10000更新、12 AUC，实际尚未执行。训练折统计量直接复用并保留其原拟合成本，转换到同一标准化坐标；训练前保存初始logits的完整差异，不假设F64函数逐字等价。此实验只识别给定预处理下的初始化效果，预处理贡献仍是独立问题。原程序的类别监督统计位于pre、数值分箱证据位于权重，不能把它描述成无需标签的任意权重理解。完整driver和执行封套仍在准备，不用测试AUC选择种子或停止点。

当前COREWSP相关已观察账本仍为28 build、75 fits、75000 Adam更新、120 AUC。成品program的复播成本不包含历史GPT生成、调试和选择程序的费用，未知部分不记零。详见[上一版完整配对报告](../wsp_research_continuation_20261220_v58_6016/Hepta_WSP_Research_V58_20261220_ZH.md)。此前最新论文、官方代码与复现范围的审查继续保留在后文；本版新实际结果来自本项目，未冒称复现了ASPIRE的全部实验或通用REA能力。

### 6. 六类模块与原目标的实际状态

| 模块或目标 | 本版具体进展 | 仍需闭合的实质问题 |
| --- | --- | --- |
| 状态表示 | 四个直接负优势点可与593保护点分开；原参数锚点确认 | 在实际参数与机器误差约束内实现同一行为 |
| First-Passage / Reset | 固定原图和终止语义纳入因果比较 | 新权重下的动态状态/重置及端到端验收；未声称新修复 |
| Call / Put双通道 | 读出及合法动作、tie顺序纳入构造合同 | 共享参数修改后的通道耦合、对称性及保护集 |
| Belief | 明确零新Belief门读出仍可能有merge影响 | 实际Belief输出、own-law变化及误差预算 |
| Continuation Q | 四状态恢复在固定law下同时不低于R3/e6 | 真正机器Actor实现πB，并验证其他固定世界 |
| NDU全局控制 | 固定law下逐状态价值比较有精确依据 | 风险、费用等非单调项和完整原NDU目标 |
| HIA原生WSP | 9093真实投影、48逆加法功能项通过 | 18117真实逆加法、整个规划/写入/验证/回滚链 |
| 质量与成本比较 | 三任务固定W/G结果和完整费用保全 | 初始化与梯度消融、更强等预算训练及交易效果 |

Pocket4最后一次已保存只读观察仍为HOLD_NEW_TRAINING_FORWARD_WINDOW，114 completed、2 failed、0 running、0 admitted；候选8fe51f…仍是NO_FORWARD_TRIAL、future observations=0，automatic_trading=false、orders=0。原阻塞为host full memory PSI与训练/前向窗口不匹配。该段引用V58观察，不冒充本版重新采集；源时间单列保留，用户日历仍按2026-12-20 America/New_York。见[Pocket4原观察摘要](../wsp_research_continuation_20261220_v58_6016/pocket4/PUBLIC_SUMMARY.json)。

Colab/Kaggle原UNKNOWN上传/执行没有被本地成功覆盖；不从未知状态推出云任务已静止，也不改变原资源门。已完成实验的完整原件优先持久化，source-only任务与实际终态分别记录。下一步沿新权重构造、真实18117接口、初始化消融并行继续；本版不声明所有blocker闭合、生产收益提高或已完成连续20小时研究。
