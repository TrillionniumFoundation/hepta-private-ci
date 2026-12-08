# Bernoulli 组合 engine 的独立审查

审查对象是 `bernoulli_tilted_engine_v1.py`，SHA-256
`610deeb30cc287645b6f391869df5056fb0a7625c620b6d15a5252cc2d09070e`。
原六项测试源码 SHA-256 为
`c2885154b5930253df7c6b601a99f7f187ed425f4b62fd71138e04ff5f7fc8c4`。
本次完整阅读源码并独立执行原六项 scripted tests，全部通过。
执行收据为同目录 `TEST_RUN.json`，SHA-256
`ed2a4a6ea1fb32b0dba98bf4a73cf129a6d5ad9829b94067b7d5d77ff7646889`。
源码、原测试及原执行收据在此次运行前后逐字节不变。没有随机采样、
神经模型、optimizer 或 provider 调用，没有扩大数学网格。

## 1. 与已证明概率律的一致性

`_query` 的非终端循环在同一个 parent 上重新 proposal。child 返回 1 时
直接返回 1；child 为 0 时用独立 fair coin 决定返回 0 或继续。若
`q=E[C_child]`，则成功概率满足 `C=q+(1-q)C/2`，即
`C=2q/(1+q)`。leaf 的随机 `1/G` 与其后的独立 Bernoulli 组合，允许正确
条件律下的随机终值；它不是把固定 hidden target 当成已证明的条件 oracle。

outer 的 race coin 在每次 proposal 前执行，alive 一经成立就保留。
失败 query 回到同一个 parent，成功且仍在 race 则吸收，成功且 alive 才
返回外层 edge。因而在正确 callback 契约下，对应已证明的
`kappa=1/(1+q)` 和 `nu(edge) C_child/q`。接受 edge 后的下一外层迭代
重新 proposal，不复用内部 oracle 已抽出的 future。

只有实际返回的外层 edge 进入 `gradient_edges`。内部 proposal 必须没有
score token；外层 proposal 必须有 token，但被拒绝和被辅助 kill 的当前
proposal 不会进入返回梯度。先前已经接受的 prefix 在正常 auxiliary kill
时保留，符合 killed-path 的 score 累加；调用方应计算这些 token 的**负和**。
engine 本身没有求导，也没有声称 token 已通过 actor-score 资格。

## 2. 成本、cap 与异常

每一个 outer proposal、每一次内部重试 proposal、每一次 leaf 查询都在
进入相应 callback 之前调用同一个 `_charge`。因此内部失败子树、外层
拒绝，以及最后成功前的所有工作都进入同一个 primitive 计数。
leaf 计数包含完整 terminal-query 的逻辑入口；其中 emission、codec、
observer、wall time 和文件费用仍须 callback 的实际 ledger 完整记录。
primitive cap 不是时间、内存或媒体字节的硬界。

超过 cap 的下一项工作尚未开始时，engine 抛出自身唯一的 cap exception
实例。即使已经接受了 prefix，cap outcome 的 `gradient_edges` 仍为空，
整个梯度为零；`completed_outer_edges` 保留原已完成工作数量，不能把它
解释为仍可使用的局部梯度。它与整体 cap-zero 估计器的证明一致。

只有自身 `_cap_signal` 能转换成 cap-zero。callback 抛出的同类型其他
exception、算术错误、事件写入错误、terminal 判断错误等都会继续传播。
测试中的原算术失败确实不产生 `path_finished` 或伪成功。异常前的 trace
能否持久化，由 `emit`/外层任务 envelope 保证，engine 没有暗中吞错。

## 3. 通过范围与未完成的接口条件

未发现阻止这个 **i=beta=1/2、固定 STOP** callback engine 使用的数学或
计数错误。六项测试证明的是给定 scripted callbacks 的控制流；它们不证明
native 条件转移、随机数独立性、隐藏 target 的 posterior、score 正确性或
部署质量。新一般 beta、learned STOP lift、root-success 后端均未在该源码实现。

实际 adapter 仍须逐项落实：

- proposal 不修改 parent，使用完整声明的信息状态，且 rejected proposal
  不推进 parent 的物理时间或剩余预算；全部 planner 成本另外真实计费。
- `call_id` 与 role 驱动独立 owned streams；fresh query 使用 frozen child
  state 的新随机后续，不能引用上次内部树的返回值或共享隐藏随机 suffix。
- terminal 固定且 actor 参数无关；时间/预算包含在 state，使 horizon 减少
  与实际转移核一致。全局初始 STOP 的零梯度不包括优化 STOP 边界本身。
- `leaf_probability` 使用正确条件终值律并返回原始 `[1/2,1]` 值；验证失败
  不得通过裁剪、丢弃案例、改变 target-conditioned profile 来隐藏。
- accepted outer token 确实是 `grad_phi log pi(a|state)`，而非 pathwise
  native-generator 梯度；只在已声明参数范围内采用相应 B 或 L2 界。

这些是 source 中已写 callback 契约的实际 qualification 条件，不是本次
六项测试已经证明的性质。本审查未修改 candidate、未启动新的科学任务。
