# Hepta Weight-Space Programming：V46 研究与实测

本目录保存本轮完整结果、数学方法、源代码和失败记录。汇总入口为[当前主报告](../wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md)。它接续V45，不重跑已完成的科学实验来替代丢失记录。

## 核心结果

新F32端点e6只修改Q147的坐标56。它通过原49世界的11项结构／价值谓词，但完整177世界的逐根和逐状态保留不通过。扩展IID64相对R3，independent／learned平均根增量为+0.04463398／+0.04517538，退化根6／5，退化状态318／312；扩展OOD64无退化根，仍各有128退化状态。全部177世界各有446／440负状态。

与保存的R1、Adam1000末点的比较使用相同固定世界和law，完整保留了不利结果。研发、选择和训练预算不同；本表不支持总体速度或泛化优势。全部177世界均已曝光，Fresh6未读取。

- [四端点质量报告](Hepta_Fixed177_New_Edit_Quality_Comparison_20261221_ZH.md)
- [分层图](saved_comparison/Hepta_WSP_Fixed177_Quality_Comparison_20261221.svg)
- [42行CSV](saved_comparison/Hepta_WSP_Fixed177_Comparison_20261221.csv)
- [含精确有理均值的展示JSON](saved_comparison/SAVED_STRATIFIED_COMPARISON.json)
- [新端点原RESULT](actual177/scientific/RESULT.json)
- [原49世界谓词](actual177/scientific/ORIGINAL49_PREDICATES_DIAGNOSTIC.json)

## 数学与原生规划

[有限坐标价值规划](research/Hepta_HIA_Finite_Coordinate_Value_Planning_20261221_ZH.md)利用固定顺序读出电路的单坐标单调性，把参数枚举转为策略区间。完整闭包端点同策略时，该根价值可以在整个区间复用；具体原生端点检验仍须执行。

[祖先闭包和目标补充](research/Hepta_Coordinate56_Objective_Capture_And_Ancestor_Addendum_20261220_ZH.md)区分行为常值、参数代价、硬floor与全局目标。[原95族推广V2](general95/Hepta_Q147_Original95_Family_Root_Closure_V2_20261220_ZH.md)要求原父工件563a；保留e6的56坐标再改其他坐标属于新的双坐标问题。本轮没有再次枚举95族或将准备中的iid_17结果写成通过。

[NDU目标桥接](ndu_bridge/Hepta_NDU_Policy_Cell_Objective_Bridge_20261221_ZH.md)及独立静审补齐当前真实消费者的贡献结构、硬门、Pareto、Q32误差和策略区间复用条件。该项为数学与源码结果，未新增模型或DP，也未改原177世界目标。

## 真实失败与证据状态

| 事项 | 实际状态 | 可复核材料 |
| --- | --- | --- |
| policy/DP18 | 内部数学例完成，但6次未准入pyc读取导致整个合同exit2，末尾检查未到达 | `policy_dp18/`完整原包内容 |
| loader6 | 内部6例完成，但SyntaxError诊断尝试读取未绑定origin，整个合同exit2 | `loader6/`及保存的CPython来源 |
| origin-only2 | 当时观察exit0，原执行字节未及时保全后丢失 | `origin2_gap/`仅二级观察记录；不冒称完整原件 |
| e6固定177 | 原job succeeded/exit0，无科学重启；13件原metadata已恢复 | `actual177/`、原汇总、原归档摘要 |
| typed value owner | V3唯一离线库构建已成功，实际ELF已绑定；五patch事务测试尚未执行 | `owner_build/`、`root_review/`及下方runtime提交 |
| Pocket4 | 纽约12月21日00:42：114 completed、2 failed、0 running/admitted；当前段275失败、0报价 | `pocket4/`公开摘要，原字在private Library |

typed owner构建准备已发布到runtime [b811b092](https://github.com/TrillionniumFoundation/hepta-runtime/commit/b811b0926dffbf1b971708b0597981f2fc983a9a)。真实24图价值界结果已在[bf6114fa](https://github.com/TrillionniumFoundation/hepta-runtime/commit/bf6114fabeaa41f2aadf0911abb9b433fd610c2b)。研究F64核、typed owner和live HIA工具入口是不同完成范围；本版没有将它们称为生产端到端系统。

## 原件保全

新177实验原完整ZIP为32,723,568B，SHA256 `9e88158d8df3ad057a1ebaccff02de5b23053913a139187c275e623b78a3adfe`，其原远端身份再次核对一致；全档仍在按原offset传输。13件原metadata由已验证ZIP前缀恢复，另存Library：`libfile_fde3_f-fed74bf558dc819190740d565356b0fd_8da960a3c0b48191a74898256d846263`。完整图表和原报告早已保存后按原SHA恢复。

旧177完整归档为14,585,276B，SHA256 `5ac814cec5b5787d5507f1a370073467d17d72f3633a77bd461c3d8ada0fa291`，已从Library恢复。这里只抽取其原分层摘要用于对比。新展示JSON由两份原摘要重建，42行的全部7项数值与原CSV逐一相同；它不冒充丢失的旧展示JSON原字。

保全索引见[Library原件索引](LIBRARY_ORIGINAL_RETENTION_INDEX.json)，具体恢复范围见[字节恢复回执](actual177/BYTE_RECOVERY_RECEIPT.json)和[展示重建回执](saved_comparison/PRESENTATION_RECONSTRUCTION_RECEIPT.json)。

## 一手文献

[最新来源补核](research/Hepta_WSP_Primary_Source_Refresh_20261221_ZH.md)核对了WSP作者实验、Turing复现札记、WISP官方页与作者自建MuJoCo记录，并区分作者报告、可访问代码和本地实际复现。官方代码未发布的内容仍列为未复现。
