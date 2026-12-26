# V4 有界权重程序：一次本地资格实际结果

冻结源码在一次实际运行中通过 **25 / 25 个具名测试**，错误和失败均为零。完整记录位于 [qualification/actual_v1/RESULT.json](qualification/actual_v1/RESULT.json) 与 [UNITTEST_OUTPUT.txt](qualification/actual_v1/UNITTEST_OUTPUT.txt)。源码执行前后 SHA 完全一致；没有启动新的 GPT editor、目标模型、GPU 或云端任务。

这个结果关闭了本研究中“有界数组程序尚无本地实现和有限功能验证”的缺口。它支持继续冻结真实 A/B worker，但不代表已经生成新 GPT 补丁、提高 Qwen 质量、完成 HeptaRuntime 原生 3072 事务，或验证 HeptaTrader 端到端收益。

## 实际检查内容

解释器采用 **F64 中间计算、显式 F32 输出舍入**。小型已知数值案例覆盖 18 个原语及形状推导，包括矩阵/向量运算、广播、切片、归约、稳定 sigmoid/SiLU、固定正则小型线性系统求解和 F32 舍入。异常数值、奇异系统、未知引用、数组字面量、过多常数、超运算量和超数组账本预算均按冻结合同处理。详细逐节点形状、数值前缀、摘要与耗时见 [EVIDENCE.json](qualification/actual_v1/EVIDENCE.json)；这是有限功能证据，不是跨 BLAS 数值等价的普遍证明。

精确候选检查在 FP32 字上工作。资格确认每坐标 `1/4` 边界通过，下一可表示值被拒绝；平方范数恰为 4 通过，而在其他坐标增加最小次正规 F32 差值后，`4+2^-298` 被拒绝。该判定不依赖浮点显示值，也没有隐式缩放或投影。`+0` 与 `-0` 的字差异和数值差异被分别记录。

本地事务案例将已经保存的真实 2688 个原始支持字嵌入三个**合成的小型完整矩阵**，另加一块不编辑矩阵。实际执行了全部 2688 字的有界修改和原字恢复，核对完整状态与支持外字节。它还验证了另一合法代次出现后，恢复请求返回明确冲突且不覆盖当前状态。小矩阵不是 Qwen 的真实 tensor 形状；这份资格不能代替真实全模型 manifest 和恢复验证。

## 唯一正常受限子进程

一次 no-op 图实际经过 `run_graph_once.py`：先冻结源码/输入并写 intent，随后启动唯一子进程，终态 exit 0。输出 10752 字节与 before-only 原始支持完全相同，SHA256 为 `28ee975e5e73e078b21a9737d9ecb1951b54c0c2b2f922ca574b775a0392fb28`，候选数值变化与字变化都为零。它验证了正常封装通路；没有把无变化 fixture 说成 Agent 发现了改善模型的编辑。[STATUS.json](qualification/actual_v1/driver_fixture/actual/STATUS.json) 与 [CANDIDATE_BUDGET.json](qualification/actual_v1/driver_fixture/actual/CANDIDATE_BUDGET.json) 保留实际结果。

| 观察范围 | 原记录 |
|---|---:|
| 25 项资格 wall time | 1.515112708 秒 |
| 资格主进程 CPU time | 0.287131213 秒，不含 child CPU |
| 正常子进程父封装 wall time | 0.974463974 秒 |
| 子进程中 DAG 数值段 wall time | 0.000930256 秒 |
| 子进程中 DAG 数值段 CPU time | 0.001408349 秒 |
| 子进程已观察到的 peak RSS | 27553792 字节 |
| no-op 图逻辑数组账本上界 | 144896 字节 |
| 新目标 forward / backward / optimizer / editor | 0 / 0 / 0 / 0 |

这些数值来自 [EXECUTION.json](qualification/actual_v1/driver_fixture/actual/EXECUTION.json) 和主结果。它们的计时边界不同，不能相互替代，也不构成与训练或 GPT 总发现成本的速度比较。正常子进程启用了 CPU、地址空间和单文件限制；本轮没有进行超时、资源耗尽、磁盘故障或 crash 注入测试，所以没有宣称这些故障路径已得到实测覆盖。

25 个测试的证据中包含 28 个声明不合法输入的拒绝回执、7 个有限数值 fixture、1 个精确范数边界记录、1 个本地 2688 字事务、1 个正常代次冲突、1 个保留前缀轨迹的数值失败，以及 1 个正常子进程记录。具名测试数和内部案例数分别陈述，避免把这些分类加总后冒充更多独立测试。

## 当前后继边界

真实 activation capsule 仍须由审过源码、正常计划的 A 阶段两次 forward 产生。编辑器必须在收到该实际证据后自行写唯一程序，不能重放公开补丁并改称自主发现。B 阶段必须真实加载同一 Qwen、校验支持外全部参数、报告四种格式与同 24 个 PPL 窗口、执行原字恢复；当前本地资格没有替它完成任何模型质量门。

原生接口调查见 [EDITOR_ROUTE_SOURCE_REVIEW_ZH.md](native_route/EDITOR_ROUTE_SOURCE_REVIEW_ZH.md)。固定 HIA catalog 支持 Agent 提交 source/patch 后的候选导入和验证，但本次没有找到可直接调用的 GPT completion 路由。可行的 `fork_turns=none` GPT Agent 分支只承诺冻结传入内容和可见轨迹；工具/共享目录并未硬隔离，未知 token、精确部署 ID 和费用应如实保留。计费接口不完整不会阻止本地或 A/B 源码准备，也不能用来声称等总成本优势。
