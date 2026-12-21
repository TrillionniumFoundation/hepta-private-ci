# 自由价值下界、真实负优势路径与原生验证接续

日期：2026-12-20（America/New_York）。本目录保存已完成数学推导、既有177世界结果的展示和源码完整回读；不把后继准备记成科学实验完成。

## 已完成

- 自由下界 W_l <= T_{πθ,l}W_l、受保护点 W_l >= floor，在完整候选动作族的有限DAG和准确共同参数语义下，等价于实际候选的价值保护。证明保留多law共享θ、真实存储/同分/数值条件，并明确固定旧值非负优势只是充分策略族。
- 残差不为零时的负值差恒等式，以及零残差下负根到负局部优势的正概率路径存在证明。路径不是完整占用贡献，实际负根ID必须从保存结果核验。
- 177世界已保存精确有理数的分层均值图。两条law分开、横轴尺度明确不同，没有跨stratum池化、置信区间、未见世界或交易收益宣称。源、完整显示数据与原正零负计数一起保留。

![177-world stratified quality](Hepta_Fixed177_Stratum_Quality_20261220.svg)

实际来源是 [fixed177原件](../wsp_research_continuation_20261220_v41_6016/fixed177/STRATIFIED_VALUE_SUMMARY.json)，原冻结native为单轮端点。两候选的完整门均失败，累计八轮没有替换它。

## 原生与原件保全

累计八轮独立复现已经完成额外189次调用，wait4子进程CPU25.704282秒。它重现最终215输出、147字x、乘子和精确后验的原字身份；最小slack改善但46条内域违规，可行性/KKT仍false。累计实际native调用为旧27 + 原续接189 + 新复现189，不把复现称为旧raw恢复。完整81成员新实际包已保存Library，见runtime提交5a6dfd7f94f22255cac6e35478878cd8d4123f13。

root完整回读该runtime提交32文件299757B，逐件SHA256和Git blob一致。完整回读记录在本目录；一次prechild权限失败和后继实际成本也保留于该提交。新的RN32/原46686评价属于另一份后继合同，本目录不宣布它通过。

新的有限DAG F64_PAIR_DOMINANCE验证器源码在runtime提交327bc6dc3bdf9b1579070f452ef2a89e6ddb046c，共21文件180803B，root完整回读匹配。已静审原12生成/辅助源、ABI和新的独立整数reference/codec/32项矩阵。32项为18个结构合法例（11充分条件接受、7数学拒绝）与14个preflight拒绝，最大4096节点/16384边。原生编译和执行仍待单独绑定。

该F64入口不直接覆盖177世界、76984状态的非dyadic Fraction。旧source-only README中的“177-state”计数措辞应读作177-world；原snapshot不改写。新接口中的source/NDU/production标记仍为零，原owner的恢复artifact也不等于live模型部署。

## 文档与复现

- [自由价值下界证明](Hepta_Free_Value_Potentials_And_Shared_Weight_Programming_20261220_ZH.md)
- [实际退化到权重约束的负路径推导](Hepta_Negative_Advantage_Path_To_Weight_Constraints_20261220_ZH.md)
- plot_fixed177_strata.py 只格式化 fixed177_plot_data.json，不运行模型、DP或求解器。
- LIBRARY_RETENTION.json 给出两份独立文档、PNG和完整9成员包的已成功保存身份。
- ROOT_THEORY_AND_FIGURE_MANIFEST.json 保存生成图表与文档的完整字节身份。

下一步骤是实际负根诊断、累计八轮RN32原门验证和HIA固定32资格。共享权重可表示性、全局最优搜索和部署环境收益尚需实质结果；本文没有以定时任务替代推进。

