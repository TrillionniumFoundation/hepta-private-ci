# B63 与受控生成实验的接口边界

## 核心结论

本批源码可以作为 NDU / 多输出 portfolio 实验的执行与观测层；它没有定义 neuron、encoder、NDU、SDE/ODE 或训练目标。应让研究模型决定状态与策略，让运行时提供可验证的执行事实。不能把运行时状态 Ready、handoff 成功或 process Exited 等同于研究 blocker 已闭合。

## 应保留的执行事实

1. 资源与所有权：记录 provider、实际 environment / host / session identity、固定源码与输入身份、process handle/generation。选中 Colab/Kaggle 配置和真实在该资源上运行是不同事实。
2. 退出：只有实际观察到的 native status 可称 observed exit。Lost exit、timeout、cancel、policy denial、recovery gap 分别记录，不能把 local_process 的 -1 自动升级成真实 native exit。
3. 生命周期：root 退出、同组 descendants 已清理、stdin 关闭、stdout/stderr tail 排空和 transport 断开分别确认。B63-03 与 B63-04 正是长时任务仍可能失去有限取消或残留资源的边界。
4. 制品：以完整 EOF、预期长度、Git/object identity 或独立 content digest 验证实际冷读。remote file block 成功或首块存在不足以授予全部制品覆盖。
5. 恢复：最多 25 秒的 client recovery、30 秒 session detach TTL、有限 replay 和 write-id 缓存只提供有界保证。超出窗口应显式失效／重跑，不可补造连续输出。
6. 预算：把 active requests、pending tasks、pending bytes、stdout frame cap、stderr line buffering 和 GPU/CPU budget 分别定义。已有 semaphore 或输出 cap 不能推导全系统 RSS bound。

## 原目标的实验 receipt

一次有效的受控生成实验应把共同参数 θ 与 checkpoint、encoder 输入与初值、policy/action trajectory、objective/constraint 版本、训练与评估 split、最终 model outputs、外部评价器和资源／生命周期事实绑定在同一 run id。B63 不向任何这些模型内容授予“已实现”“已训练”“最优”或“全模态”结论。

对于固定 θ 下求 portfolio policy、交替优化 θ 与 policy，以及端到端共同 θ 训练，需要单独实验设计与独立数学假设。本批只能建议把 runtime receipt 与 science receipt 分开，并在最终 admission 中同时核验；不能用 heartbeat、持续 20 小时的空等或任务数量替代方法论进展。

## 最小修复顺序

先修 openpty 的 RAII 错误路径和主动 TERM 后残留进程组清理，再做 command/exec 写入与取消分离，以及 macOS 稀疏高 FD fallback。每个修复必须绑定 exact before/after blob、有限回归源码、实际执行环境与退出/输出 receipt。native 未运行时仅登记 source-confirmed / patch-proposed，不得关闭运行层 blocker。

dispatcher pending bytes、stderr cap、lost-exit 和 handle generation 等事项应先与前批编号合并，再逐项编写能区分旧／新行为的有限测试。测试跳过、mock pass 和源码检查分别记录。

## HIA 的边界

这些 50 个文件不含足以评估 HIA 科学语义或编译正确性的材料，因此本批没有给 HIA 可用性作新的全局判定。若 HIA 成为实验描述层，应要求它编译出的请求保留上述状态、预算、取消和制品身份；不能让一个语法层抹去 unknown exit 或把 handoff 当成完成。其价值最终仍需由研究语义、编译一致性和真实实验结果共同支持。
