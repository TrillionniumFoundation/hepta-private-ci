# Selected-risk 修复独立静态复核

日期：2026-12-21。仅复核原审 R1/R2/R3 及 selected_train.update 的对应修复，没有扩展实现或测试范围。
本次没有 Torch 执行、远程任务、训练或推送；未修改原审文件、原测试或主体代码。
主代理告知旧主体已冻结为 selected_adversarial_red_v1.py 并在 ROG 执行；本复核未读取该运行原件，不独立确认失败数量或退出状态。

## 结论

静态观察到三组原缺陷均有对应修复，未发现本轮修复引入的新增阻断。
这不是修复后测试通过声明；实际资格由主代理保留的红版本和后续修复版本运行证据分别给出。

## R1：冻结参数与 Adam

selected_risk.py:67 对 requires_grad=False 的参数清除 grad 并跳过补零。
因此冻结参数不再因该 helper 被人为赋予零梯度；既有 Adam 动量不会经本次 step 的参数梯度入口继续更新它。
可训练但未访问的参数仍补零，保留 dense/selected 的 optimizer 语义对齐目标。
该修改没有删除 optimizer 历史状态；以后重新解冻如何使用历史动量属于调用者既有合同。
原冻结参数反例的触发链已在源码上切断；没有运行测试确认。

## R3：普通方法属性隔离

dense_risk.py:59 在 copy.copy(model) 返回的视图上覆写 linear，不再覆写原实例。
每次调用的计数列表与包装函数局部独立；异常返回不需给原 model.linear 赋回 bound method。
因此原审的实例键变化和 A/B 非 LIFO 恢复遗留包装器机制不再存在于此实现。
selected_train.py:53 同样只覆写 guarded 视图的 tree；Work、draft、rollout 均使用该视图，身份检查保持一致。
浅拷贝共享原 Parameter、buffer 和子模块；这使反向梯度仍回到原 optimizer 持有的参数，而不是新建权重。
这不是参数快照、独立 optimizer 或并发更新隔离。结论仅适用于冻结 JointLowCost 的普通方法和当前不写共享注册表的调用链。

## R2：概率门禁的实际范围

dense 对 p0/pt/pit 逐项检查有限、严格正和最后一维归一。
actor 检查全部值有限、固定合法列严格正和最后一维归一；非法列的零值由冻结 model.action_probabilities 的 mask 构造保证。
因此原 beta=[0,0,-1000] 的 IMAGE 下溢反例在 dense 也应被拒绝。
full-path mass 当前显式检查严格正和有限，未单独检查 mass.sum(-1) 接近 1；不能将它描述为已执行完整路径归一门。
冻结 terminal_mass 的乘积/拼接结构在合法条件分布归一时数学上保持归一；这不是额外运行过的浮点总和检查。
selected 只校验实际访问的状态和已选完整路径，dense 校验整个枚举 law；因此不存在“所有状态同准入域”的结论。
未访问状态异常可能只被 dense 拒绝。该范围限制应保留在协议，不应以增加 selected 全树计算来掩盖。
新增检查不消费 RNG；dense_leaf 的顺序、route→leaf，以及 OCE/LOO detach 的主体未见变更。

## 固定身份（SHA-256）

| 文件 | 原审身份 | 本次修复身份 |
| --- | --- | --- |
| selected_risk.py | 5bf32068acd2913578c8792af43e370b1bc370f7ac0036cb27535b2d0fd31beb | f2e6807e692939f962215eeb031951cf8e11edae0779e0cbeed1f9a8baf73f96 |
| dense_risk.py | a22118a7bbfe97cd977fd8340caa04cc1015816a1291e84650920a8f9b1a6e5c | 942d18ffb5b4a449298fc8efd819f911c1fd5e73811a192bb65cc595bbd79cc7 |
| selected_train.py | 原审只读 update 片段，未固定全文件 SHA | 3240499e2708623fe105e9808aca859442fc001a904c667f364678218e15586d |

原审文件 SELECTED_RISK_REVIEW_ZH.md：bc41d2da0e92f53cd04002280b1521995a1674d7f3be4a20f0ddf3d31e2a135e，未改。
六测试 test_selected_risk_adversarial.py：8563d4aa2ae9fe3add1083e051d9e9eaac19bffc6eba4149b59f521bc96405fe，未改。
原测试 test_selected_risk.py：0260683c5d4eb8d043ef1ead41dfc01ac7012d7104baf0c3bf442c4da9cc880a，未改。
selected_paths.py：5a8e7c2e63401e80e321745d64a4cfa6788b26504730905b5ffb29836c87b115，身份与原审相同。
path_math.py：20cb52cf059b6555c44900f3da5c8dd84cc2ca702c7d224bcfa4f5b2d57f91ce，身份与原审相同。
frozen_inputs/model.py：a03e34fd752d09268cf530a80f60b82b0b8708f0c124023fa389468254cd8891，身份与原审相同。

以上属于源码推理和身份核对，不提供运行通过数、训练正确性或性能结论；本次复核到此结束。
