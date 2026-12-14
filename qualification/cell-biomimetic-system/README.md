# Hepta Cell 系统研究与验证

本目录整合2026-12-14的固定源码审计、七类Cell进度、机制研究及HIA开发决策。
基线为main提交7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6。新增代码与证据属于研究资格，尚未构成生产采用或RSI证明。

| 阅读入口 | 内容 |
| --- | --- |
| [完整系统审计](AUDIT.zh-CN.md) | 三个核心问题、七类真实进度、架构边界、新旧实验、已关闭及剩余事项 |
| [源码覆盖范围](SOURCE_SCOPE.zh-CN.md) | 全树12,550路径、40模块映射及5,807分支清单的范围区别 |
| [机器可读清单](SOURCE_INVENTORY.json) | 每个模块的路径、来源与生产标志 |
| [神经科学依据](NEUROSCIENCE.zh-CN.md) | 20项一手来源、七类可证伪实验和HIA边界 |
| [基础干细胞选型](STEM_SELECTION.zh-CN.md) | 共同契约、两family、共享encoder候选与持续学习时标 |
| [验证范围](VALIDATION.json) | 实际检查、实验记录及明确未验证的能力 |
| [角色辨识诊断](../cell-role-identifiability/README.md) | 25项测试重跑、原六cue消融和完整闭环证据 |
| [HIA状态到塑性链](../cell_biomimetic_kernel/README.md) | 18,680次native调用、固定源码与原始数值语料 |
| [HIA向量资格迹](../cell_biomimetic_kernel/VECTOR_STATE.md) | 全局径向L1缩放、2,928次native调用、完整宽度与历史 |
| [冻结信用实验](../cell-credit-assignment/RESULTS.md) | 36条件本地确认、同假设单体控制、147个原文件归档 |
| [原云请求对账](../cell-credit-assignment/cloud/RECONCILIATION.json) | 真实429/403证据；云接受与执行仍未确认 |

数值通过、任务收益、生产接线和改进器能力分别报告。
已有研究贡献均归于对应固定提交；不将旧方案、旧实验或重复执行包装为新发现。
