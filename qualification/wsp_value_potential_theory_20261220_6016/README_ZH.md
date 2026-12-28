# 自由价值下界、负优势路径与可行锚点规划

当前修订：2026-12-20 V43（America/New_York）。完整本轮结果见[研究接续索引](../wsp_research_continuation_20261220_v43_6016/README_ZH.md)。本目录保留数学推导与177世界分层图；原 V41 文件及生成 manifest 的历史身份保留于提交 c687900831e41756800d3360324cd6600306908a，当前修订由 V42 manifest 和各 revision record 标识。

## 当前推导

- [自由价值下界与共享权重](Hepta_Free_Value_Potentials_And_Shared_Weight_Programming_20261220_ZH.md)：完整有限动作族、共同 DAG、实际存储策略下，存在价值下界与实际价值保护等价；本版落实有限动作及带符号区间边界。
- [独立数学审阅](Hepta_Free_Value_Potential_Independent_Static_Review_20261220_ZH.md)：主证明通过，修改记录见 FREE_VALUE_THEORY_REVISION_RECORD.json。
- [真实负根到局部负优势路径](Hepta_Negative_Advantage_Path_To_Weight_Constraints_20261220_ZH.md)：完整零残差前置、正概率路径及不能由单一路径推出的结论。
- [可行锚点存储线段修复](Hepta_Feasible_Anchor_Stored_Weight_Repair_20261220_ZH.md)：精确连续最小点、直接有理 RN32、signed-zero、球域与保守舍入域边界；修订记录见 ANCHOR_THEORY_REVISION_RECORD.json。

939b 同原门来源已关联；直接有理数RN32的25项功能已通过。唯一解析线段点实际原门旧0/新1失败，仍拒绝，详见V43的anchor_segment目录。累计八轮末点已完成原46686并拒绝，旧38/新7比较失败。新的 HIA 有限 DAG 成对门32项实际功能已通过，真实一般 Fraction 及 NDU 来源仍待后继研究。详见接续索引。

## 固定177结果图

![固定177分层质量](Hepta_Fixed177_Stratum_Quality_20261220.svg)

图来自已保存的三臂固定177结果，原 native 为单轮端点。累计八轮没有替换该臂。不同 stratum 和两 law 分别展示；全部数据已曝光，无跨组池化、未见环境或交易收益声明。plot_fixed177_strata.py 仅格式化保存数据，不运行模型、DP或优化。

## V43新增推导与实际诊断

- [二进制值势与无分母Bellman](Hepta_Dyadic_Value_Potentials_And_Denominator_Free_Bellman_Check_20261220_ZH.md)：完整符号、原raw mass及66-limb中间量界；独立静审见ROOT_DYADIC_THEOREM_PEER_REVIEW.json。新增乘法原语仍待独立实际资格。
- [三负路径读出修复条件](Hepta_Three_Negative_Paths_Readout_Repair_Constraints_20261220_ZH.md)：精确全局加性校准矛盾及状态表示界；保存F64分数和真实重算head分开。
- 固定177保存值诊断已完成307936零残差与六个路径见证，见V43接续索引的causal目录。不是一次新Actor或DP，原拒绝不变。
