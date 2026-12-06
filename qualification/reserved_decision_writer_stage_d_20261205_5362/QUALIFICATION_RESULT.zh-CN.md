# Stage D：真实签名的 Reserved Decision V3 durable writer

本切片已完成实际原生资格：159 个 Ledger 用例、8 个 Agentd 关系用例通过。另 1 个原有 ignored Ledger 用例未执行，JUnit 的 159 个实际用例没有 skipped/error/failure。现有输入 reservation 的原始祖先、Generator 身份、签名域、当前 trust/policy 与原始 ledger 都不能被另一份断言替换。冷读回和丢失 ACK 只确认原签名历史。

## 冻结源码与发布基底

原生通过及最终树为 5986d216d5ca31e38e3d279ca9515f1a2e0d6d96（11801 叶）；本地 formatter 基底提交 a5bca6b4497571cff6feac2a4d18f85a4a3bc281 的树是 C 原生树 65af794fa946ac569aba6afea3c052c12d2bb3a8（11798 叶）。发布父提交使用实际已发布的 1e87777f908da639e49467d1f07f8d644f598a22，父树 fa3eef0da51335882f3e6c69fa9978b6ffcd3922（11867 叶），base 分支 fix/learning-reserved-decision-core-audit-20261205-5362。两份 C 树全部 source/build inputs 一致，70 项差异仅在 qualification 文档，完整映射已保留。

7 份冻结文件中有 6 份 Rust 与 1 份原始 README。四个已有 Rust 文件仅新增原计划的 12 行 hooks，无删除；两个新增 Rust 模块是实际 durable writer 和其测试。全部 7 份 bytes/modes 等于 ready、两个原生门和 final export。本包保留原 README 的历史阶段文字，当前资格以本报告和原始 final/门禁证据为准。

## 原始执行和失败历史

Ledger 原 job 为 1a2457bc96c-e37d-e9f9，实际 command wall 69.54534883401357 秒；关系门为 1a2457f2af5-e37d-ea4d，实际 command wall 546.1486988910474 秒。JUnit 的 test elapsed 分别为 55.634 / 4.208 秒；这两种计时分别保留，不能混作算法加速数据。13 个指定 Ledger 用例使用 JUnit 中实际完整名称验证，关系用例 8 个全部验证。

原 preparation job 1a2455df301-e37d-e6cd 因 umask 077 下文件 mode 0600 与预期 0644 不合而失败，发生在 overlay 前。原失败、只读诊断、全模式清单、受控恢复与未重 clone/未删除 source 或 target 的事实完整保留。root 最初检查 test 名遗漏既有完整 namespace，后来按同一份 JUnit 补齐，没有改源或重测。

initial fix/fmt 对新两模块作格式和两处 last-use clone 清理，原断言和测试名保留；完整差分与两个原始审查附在控制证据。final fix 的原 receipt 明确 source_unchanged=false：曾临时改动两个已知无关文件，随后逐字恢复原基底；最终 fmt 的 source_unchanged=true。最终 7 份候选与两份恢复文件均由 root 实际读回核对。final fix/fmt 后没有重测。

离线证据封包 v1 曾把 root 最终 review 的 mode 错写为 0600，实际是 0644，因此在写输出前拒绝。实际失败、原脚本与原配置保留；v2 仅更正该 mode 并附带失败历史，原生源码和通过证据未变。这不是一次原生测试失败或重测。

## 内容与权限边界

38 份原生证据和 52 份完整控制证据逐成员核对，包含原 36 份控制文件。压缩档按 262144 字节切片存储，seal 列出准确顺序、长度和摘要。全部原生 JUnit、stdout/stderr、执行 receipt、ready/final 全树与源码、失败恢复资料都在档内。

本资格只覆盖 actual production V3 Generator authentication, exact original reservation ancestry, durable writer/witness and historical receipt; no sealed worker execution, training or reward authority。尚不能据此声称 sealed worker completion、实际训练入口、训练授权、奖励发放或完整 PoUW 已闭合。发布程序尚未调用；当前只有离线完成且可审查的候选材料，GitHub 后续请求由 root 独立审查后统一执行。
