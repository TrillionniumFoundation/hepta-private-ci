# V44：实际隐藏表示、原生值验证与存储可行修复

日期为2026-12-20（America/New_York）。本批完成三项独立实际任务，并将新单坐标编辑方法保留为明确的源码阶段。研究分支继续在原提交之后增量推进，不修改Pocket4生产权重或交易执行状态。

## 实际结果

| 工作 | 本批结果 | 科学范围 |
| --- | --- | --- |
| 三处负路径状态的H捕获 | 3个R3完整Actor、3个native仅头，300/300原输出字一致 | 同一原ai395数值平台；没有新候选或DP |
| HIA raw-mass Bellman | 36/36功能用例符合预期，15数学成立/5数学拒绝/16预写拒绝 | 新66-limb乘加与全图预检；尚未取得真实图/NDU资格 |
| F32秩与球交集 | 18/18固定用例，17区间中10非空/7空 | 不读取科学数据，不重跑旧25项 |
| 完整单坐标族 | 方法与两新辅助源静审通过 | 147族的真实分析、参数输出与旧门后验尚未执行 |

三状态报告在 [Hepta_Three_State_H_Capture_Actual_Report_20261220_ZH.md](three_state_h/Hepta_Three_State_H_Capture_Actual_Report_20261220_ZH.md)，raw-mass报告在 [QUALIFICATION_REPORT_ZH.md](rawmass36/QUALIFICATION_REPORT_ZH.md)，新区间结果在 [Hepta_Q147_One_Coordinate_Rank_Ball_18_Actual_20261220_ZH.md](rank_ball18/Hepta_Q147_One_Coordinate_Rank_Ball_18_Actual_20261220_ZH.md)。每组同时保存完整协议、代码或其已发布入口、结果与根节点独立复核。

## 为什么沿这条方法继续

固定177的保存值残差已经严格为零，选定负根路径上的故障落在下游WAIT/READ排序；原非Q参数没有变化。新H捕获把坏排序连接到实际读出输入，后继可以计算精确实数基点和共享参数约束。三个点仍不覆盖状态447及其他退化，不能把三个局部修复当作全局NDU改善。

旧唯一线段候选563a在连续域可行，F32存储后却有一条原门失败。新方法直接求每个坐标的完整可表示可行区间：原线性行、外盒、完整196球共同约束，F32数值序的两侧二分不使用sqrt。147族中最近原R3的点仅是support<=1并集的最优；全147维、完整Actor或NDU最优仍是其他问题。必须保留147族及其隐式假设数量，不能因只写一个模型而隐去规划成本。详见 [METHOD_DRAFT_ZH.md](one_coordinate_source/METHOD_DRAFT_ZH.md)。

新的原生值内核消去原始质量的归一化分母，用精确整数乘加判断下/上值势。不把数学拒绝当实现失败，也不把功能通过当真实模型采用。真实图桥接需绑定原world、两共同law、动作、tick、raw mass/fee、终端奖励和保存值。按已读producer源码，终端奖励来自原F64字，仍需逐实际字验证后才可调用。

## 成本与限制

三状态捕获的wait4 child CPU0.273212秒、wall0.880023197秒；raw-mass36的wait4 child CPU1.285623秒、wall1.349068488秒。新rank/球资格的CPU快照0.12619166秒与模块wall0.085527126秒采用不同计时范围，不当作wait4。各阶段有包含关系，不把数字直接相加成总研究成本。

raw-mass36的native调用wall合计0.219474856秒，独立参考wall0.040481220秒。35小case的CPU差为零不意味着无成本。没有按这些功能用例宣称训练或端到端加速。

原单轮native、累计八轮、Adam及唯一线段的所有负结果保持。固定177全部曝光；Fresh6未读取。本批没有新的Pocket4观测，其最近记录仍是21:48–21:49等待成熟标签、采集连接失败。生产采用与实际收益仍未闭合。

## GitHub与完整原件

HIA实际完整源码/结果已推 [hepta-runtime 0142d348](https://github.com/TrillionniumFoundation/hepta-runtime/tree/0142d3481a2e5c3d928b0a8e3aec7ab019bb89fe/experiments/weight/hia_rawmass_bellman_qualification_20261220_v1)。44原文件和后继计时限定均完整回读；根另独立回读报告、RESULT和Library保全记录。遇到并发分支更新时保留原增量后正常CAS，无force push。

三状态完整65成员包为1126730B、SHA256 7d12e7fc1411aa623daf602904d0998e03a68c2b6bd9bc405d2d59fecf930dc8，Library ID libfile_fde3_f-65d73e352348819186e7bc7e76b310a9_8da960a3c0b48191a74898256d846263。raw-mass完整282成员包537810B、SHA256 9fa0c6baaadb1f96fc5b9b2f681eeb34c769490a12201224e4d2108d1ff3a5a1，Library ID libfile_fde3_f-c812002e22508191bfca910fc7e1bbc1_8da960a3c0b48191a74898256d846263。新区间完整实际包93072B、SHA256 0dfa6fca01888db2646ee637e014c20c0f456a145ecdcef52ee20092714a4bc5，Library ID libfile_fde3_f-a2dfb2a72864819198d83f27f81724e7_8da960a3c0b48191a74898256d846263。

主研究文件在 [Hepta_Weight_Space_Programming_Research_20261218_ZH.md](../wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md)。它保留完整文献复现、严格消融、实际checkpoint、失败与成本记录；本目录只记录本批增量。
