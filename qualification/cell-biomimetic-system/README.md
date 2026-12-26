# Hepta Cell 系统研究与验证

本目录整合2026-12-14的固定源码审计、七类Cell进度、机制研究及HIA开发决策。
基线为main提交7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6。新增代码与证据属于研究资格，尚未构成生产采用或RSI证明。

| 阅读入口 | 内容 |
| --- | --- |
| [续研实际进度](PROGRESS.zh-CN.md) | 互补性、事件时间、原 owner 接线、HIA 学习、规则版本化及未闭合事项 |
| [最新 main：学习与 NDU](MAIN_LEARNING_DELTA.zh-CN.md) | 固定 7f467ab 的学习协议、更新范围、bundle 与调用缺口 |
| [最新 main：原生与状态](MAIN_NATIVE_DELTA.zh-CN.md) | 投影、Stem、Worker、状态读回及实际编译边界 |
| [最新 main：记忆与恢复](MAIN_MEMORY_DELTA.zh-CN.md) | Engram、inventory、TaskFlow、planner 与 provider 的真实调用链 |
| [主线增量清单](MAIN_SOURCE_INVENTORY.json) | 145 个提交后的 58 文件净变化与固定对象哈希 |
| [架构与数学边界](ARCHITECTURE.zh-CN.md) | 干细胞契约、计算等价、信用、稳定性、版本边界和 RSI 验收 |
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
| [MEM/PRED 互补性](../cell-complementarity/RESULTS.md) | 48 个训练条件、96 个确认条件；平坦对照和长度失败均保留 |
| [事件时间后续研究](../cell-complementarity/mask_followup/RESULTS.md) | mask 与显式事件机制的冻结比较，原始存储中断另行披露 |
| [联合版本采用](../cell-joint-adoption/README.md) | 既有 owner 内的原子 cohort、竞争、故障与消费者恢复 |
| [HIA 状态持久化](../cell-hia-state-integration/README.md) | 实际 native 状态、绑定、游标与明确重置 |
| [原 owner 全路径](../cell-system-integration/README.md) | 已提交观察到训练、联合采用、后继消费与重放 |
| [HIA head 学习](../cell-hia-head-learning/RESULTS.md) | 原生参数更新的整数参考及固定任务确认 |
| [学习规则版本化](../cell-policy-evolution/RESULTS.md) | 规则与模型分别采用、旧句柄 fencing 和失败历史 |
| [预算内 native 接线](../cell-native-policy-integration/README.md) | 保留 1,024 步原预算，独立冻结新规则并验证后继使用 |
| [学习试验账本](../cell-learning-trial-ledger/RESULTS.md) | 13 项正式故障/重放/预算用例，未知执行保持最高预留 |
| [主动观测推导](../cell-active-sensing/DERIVATION.md) | 单次探测的成本、收益、Q24 算术及量化边界 |
| [相关信念推导](../cell-active-sensing/JOINT_DERIVATION.md) | 联合信念的原生决策式、边缘概率的锐上下界和反例 |
| [主动观测独立核验](../cell-active-sensing/PEER_REVIEW.md) | 独立潜在状态枚举、46,535 次额外 native 调用与单探针边界 |
| [云入口恢复核对](../cell-credit-assignment/cloud/RECOVERY_READBACK.zh-CN.md) | 恢复旧状态日志；仍未取得原云请求的确定执行身份 |

数值通过、任务收益、生产接线和改进器能力分别报告。
已有研究贡献均归于对应固定提交；不将旧方案、旧实验或重复执行包装为新发现。
