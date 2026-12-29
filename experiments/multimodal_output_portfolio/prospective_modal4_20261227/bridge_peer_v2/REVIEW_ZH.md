# 前瞻桥 V2 独立源码审阅

## 结论

在本次完整静读范围内，未发现新的确定源码阻断。原 V1 的 PBR-01 归档返回检查缺陷已在 V2 修正；V1 源码和 HOLD 收据保持不变。审阅不代表 B 恢复已经成功，也不授权检查点导出、前瞻窗口准备或七视频科学执行。

固定来源为 `ndu_modal4_prospective_bridge_v2/HANDOFF.json`（1,638 字节，e3ee857fa57d75eeb717688218cffec70232248f49174e37302251dc29eb32d7）及其 12 成员 SOURCE_MANIFEST（9e46e4fb0b15e9150cf598ce8e18d146ac605640be5c581b4f5fb689ac55f268）。本次完整读取 7 个 Python 模块、5 个契约/元数据/模板成员及最终差分/交接；199 项文件身份、依赖映射和静态接口检查通过。四个推理/评分/公开输入模块与 V1 原字相同，三处运行时修改与交接一致。全部 80 个 B2 source 与 6 个 executor 依赖的文件身份也与完整新 MF 相符；这不意味着重新全文审阅这 86 个依赖。

## 1. 归档返回失败现在会阻断

原 `mm4_archive.preserve()` 会返回失败字典而不必抛异常。V2 在输出目录之外 create-only 保存完整 `.ARCHIVE_RETURN.original.json`，然后检查 `preservation_passed`、空 errors、完整成员 SHA/EOF/CRC 标志及实际 archive_record、verification 对象。任何失败进入最终 receipt=false / exit1。保存位置不改变已经封口的 ZIP 成员集。

`PROCESS.json` 仍表示归档前工作结果，并明确要求最终归档及正常终态。下游必须合并实际 normal、最终 receipt、完整 manifest、整档身份与成员读回；不能独取 EXPORT_RESULT 或 PROCESS 的 passed 位。依据冻结 preserve 的实现，成功 verification 来自实际 verify_archive 返回；本审没有通过模拟失败执行该路径。

## 2. 原 A 与恢复 B 的来源分别准入

原 A 保持 source d0001b60… / executor a3d11635…；新 B 只接受 source 128951c0… / executor fa9ac57a…、新 `first_training_recovery_q1` 输出及固定恢复 key。A 的实际 normal、完整两档、typed192 与 live restore 使用原 A 身份。

B 除了正常四原件、child、source-after、六相位与完整两档，还要求实际 `RECOVERY_SOURCE_BRIDGE.json`。冻结 helper 把原 A generation、handoff capture、原失败 B job 与精确源码兼容映射共同核对，原 A 不被改标为新 source。结果继续要求原失败 B 保持 FAILED、成功 A+B 为 3887、加原失败 8 次尝试后为 3895。这里审的是这些源门，未读取新 B 结果、没有填造成功 pins。

## 3. 58 数组及四臂冻结

检查点由原 base23、独立 kernel2、baseline/shared/direct 各 joint11 构成，共 58 数组。导出前从实际保存的 A/live 与 B/training 图恢复；NPZ 通过完整 member set、dtype、shape、原始 F64 bytes 对照后封存。未来恢复继续核原 base/kernel 和各 text/actuator/critic identity，以及原 beta 与 source 身份。

四臂沿原固定 50 项开发菜单选取：原静态、shared 同 owner 最佳固定子集、独立训练 Direct 的最佳固定子集、开发阶段已选全局模式。`pe_contract` 没有读取前瞻分数或重选菜单；旧常量更名后，7 模块的本地 import 符号均存在。独立 Direct 是同容量、同预算下事前规定的一次候选，不是所有 Direct 权重的全局最优。

实际推理继续由每行 observed mask 取得 selected positions；固定臂执行所选 actuator，动态臂运行实际 common-static、可见 critic、八个带物理 state/head 的 paid branch。固定臂不收 critic/C0 费用，动态臂保留完整费用。离线完整支持枚举的计算量与随机选中路径的费用没有合并为同一计量。

## 4. 前瞻输入与目标边界

模型、模式、费用和公开 producer 计划必须先冻结。`pe_prediction.generate` 无目标读取器参数；完整 7 行×4 臂均须封口。`verify_all_predictions` 逐相位读所有 typed 原件，再逐输出读取真实 bytes 并核 SHA，拒绝部分 cohort。此内部证明返回 `target_release_authorized=false`，还须后续独立 normal、两完整归档及 source-after 准入。

本桥没有实现完整 N7 normal/target-source envelope，并且正文、模板和返回明确保留该外部门。因此本审不把源码片段当作已经可启动的前瞻实验闭环，不把尚缺的 producer 或模型导出标为成功。模板实际 pins 保持 null、授权/来源成功标志保持 false。

## 5. 评估单位与可声明范围

P17 的 4 个视频每个权重 1/8；P37 的 3 个视频每个权重 1/6。两组分别合计 1/2，总和 1；独立参与者簇只有 2。模型和费用在新输入前固定，能支持有明示历史边界的描述性前瞻比较。完整 annotation CSV 的历史读取已披露；全项目 owner 历史、具体未来目标是否曾用过、基础模型预训练重合仍未知，不能据此声称从未接触标签、7 个独立参与者或 IID 总体泛化。

## 6. 审阅边界与记录

本次只有既存本地源码/元数据读取、文件哈希、7 模块 AST 解析与小型精确计数。没有候选 import、模型/native/codec/评分、目标/媒体/F32/权重正文、新 B 结果、远端 START、Git 写入或冻结源修改。资源上限不等于实际能完成的性能保证；实际执行仍由 root 绑定并另行准入。

静态审阅脚本第一版把 AST 中未直接 literal_eval 的 PARTICIPANTS 表达式误当作已抽取常量，触发 KeyError，尚未写出检查报告。随后独立以固定两簇顺序比较，未执行候选表达式、未改变任何源或门；该审阅工具纠正另存 REVIEWER_METADATA_CORRECTION.json。最终 199 项检查均通过。
