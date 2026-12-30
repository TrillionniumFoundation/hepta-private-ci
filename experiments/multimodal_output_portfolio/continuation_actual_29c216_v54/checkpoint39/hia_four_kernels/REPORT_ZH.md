# 四个 HIA 小算子的实际编译、核验与条件采用

四个冻结标量程序已走完实际 Core 准入、直接 native 发射、native 验证、固定工作负载测量与条件采用。完整原始工具响应、分页读取、失败与等待返回都保留；各阶段使用原请求身份调和，没有把 accepted 当成 completed。根的汇总为 `ROOT_FOUR_ADOPTIONS_COMPLETE.json`。

| 程序 | 不同固定案例 | Native 字节 | 采用后的 generation / epoch |
|---|---:|---:|---|
| grid56_decode | 17 | 13,720 | 1 / 1 |
| mask_top | 6 | 13,712 | 1 / 1 |
| compare128_fold | 8 | 13,720 | 1 / 1 |
| cdf_rank_step | 6 | 13,720 | 1 / 1 |

37 个不同案例分别有 VM/reference 与 native 对应观察，全部完整且无 mismatch。测量包含 baseline 和 candidate 两个 native 臂，共 74 次原 native 调用；两臂使用相同保留 artifact，目标指标为 artifact bytes，结果均为 unchanged。这里没有优化速度或净收益结论。

## 核验到底说明什么

每个程序的一项 Core claim 是安装版本的完整程序检查器接受精确 canonical Core。两项 native claim 分别为完整重发射字节一致，以及独立 lowering refinement 检查器在声明模型中的返回、异常、内存、ABI 和终止关系。直接后端和现役 helper bundle 都有明确来源 pin。

这些程序属于无 foreign buffer、无 borrowed export 的无环 unsigned scalar 子集。证明仍依赖所标识的 Python 检查器、Core/x86/ELF 模型、求解器、正确装载权限、有效调用栈和非返回 abort 等明确假设。Core admission 不是整个 HIA 语言的安全定理；encoding 的同实现重发射也不能单独排除共享实现缺陷。原证明的 assumptions、unproved obligations 与 execution_authority=false 均原字保留，没有改写成全语言安全或执行授权。

新补全的 33 件 evidence/assumption/diagnostic/object/adoption 原 artifact 已全部按分页 cursor、完整字节和 SHA 读取，另复用了已完整保存的一个 object。全部四份 cost ledger 也已从第一页读到 EOF：grid 为 7,098 项，其余各 7,197 项。保存的是截至 evaluation 的实际请求前缀，包含未能唯一归属的早前 discovery 成本；未来调用、完整外部模型成本和后续采用成本不在这些旧 ledger 内，不能宣称全搜索成本已闭合。

## 采用与执行分开

四次采用都由服务检查当前权限、原验证/评估关系以及 expected generation=0、epoch=0 后完成。该 0/0 是条件前置，不是根事先观察到 slot 不存在的证明。返回完整显示 0/0→1/1、future_calls_only=true、in-flight versions retained=true。槽位均在本任务的 nonproduction 命名空间。

此处没有新 acquire_slot、invoke_lease 或 release_slot。完整 225/340 原样本组合的 retained outer 科学调用仍需正式实际；本目录不会把条件采用改称其已执行。

## 继续集成的具体边界

公开 release 源码、原 helper manifest 路径及三份子 manifest 已完整取得。原 MCP provider 的完整启动参数和 administrator artifact root 路径尚未取得。已保存 artifact authority profile 明确包含一个 root；把新 Python client 的 artifact_roots 设为空会改变该 profile。因此原严格 retained outer 的六 profile 门不能通过省略这一项来闭合。

当前推进两条证据明确的工作：继续使用合法公开接口定位原配置；审阅在全新 task-owned state/artifact root 中建立独立 HIA 实验的可行性。后一条若实施，必须重新产生全部新上下文、证明、评估和采用证据，不能冒用这四份既有 authority。旧配置未知的事实与本次四个小算子的实际成功同时保留。
