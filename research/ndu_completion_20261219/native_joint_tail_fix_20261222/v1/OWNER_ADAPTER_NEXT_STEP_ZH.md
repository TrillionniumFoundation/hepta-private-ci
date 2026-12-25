# Joint action table 到普通 owner：下一组可施工接口

## 定位

这是基于固定 main8ff 实现的后继工程方案，没有实现或运行 adapter。来源身份见 SOURCE_READ_IDENTITIES.json。当前小补丁只修 standalone evaluator 收尾控制。

MP1仍是research binary的私有模块；Agentd已依赖Bellman及NDU，但普通ranker只装载LoadedTabularOperatorV1。添加public类型或未调用trait不能算普通生成接线。应先确定实际ordinary入口的所有者，再把其真实snapshot/当前选择交给适配器；不能从研究CHOOSE文本直接获得生产价值。

## 第一施工组：冻结完整绑定与合法菜单

建议在普通host适配模块里用私有构造的evaluation binding，由已有已验证上下文产生，至少包含：

| 对象 | 必要内容 | 不能省略的原因 |
| --- | --- | --- |
| 会话身份 | session、owner generation、snapshot version、phase | 异步结果不得用于已经推进的owner；这不是新授权签发 |
| 可重复模型状态 | 四latent/body digests、剩余预算、refine counts、phase、目标/单位身份 | 现joint_digest只有四latent，不能区分不同完成预算 |
| 当前模型 | artifact/body generation、joint model digest、dataset digest | 有效旧模型不自动等于当前选择 |
| 固定目标 | target/contract digest、eta、continuation来源/版本 | 同一f64值不能换费用、折扣、偏好语义 |
| 完整菜单 | Emit及每个实际可完成refine；明确顺序、action ID映射 | joint table只保证调用者请求集合完整 |
| 工作控制 | 同一绝对deadline、取消句柄、结构总预算、真实worker slot | 每动作新控制器会重置预算；3N不是费用账单 |
| 费用语义 | 质量单位、已收/待收费用、terminal/STOP口径 | 防止重复扣费、免费规划或遗漏失败成本 |

状态编码应对可重复物理状态稳定；session用于最终使用绑定，不能直接替代可泛化的learned state key。新session名字不能制造模型支持，未知状态不能回退成已有分值。

MP1顺序为text/audio/image/video；旧E64是text/image/audio/video，必须按具名modality映射，不能裸搬数组下标。费用表按同一具名映射验证。

MP1目前要求五个value输入。适配器需要区分“非法动作占位”和“合法动作缺价值”：保留原非法动作规则，合法Emit/refine缺支持则整个请求拒绝，不填0、不删掉该动作缩小菜单。Emit的终端净回报必须已冻结；STOP不默认零价值。

第一组可限一个小适配模块及独立测试，保留旧wire。若需把MP1状态读接口从binary移到库，应单独提交并保留资格层声明，不能把导出当作生产authority。

## 第二施工组：受管工作和实际回执

1. 由真实请求/已认证上下文取得owner snapshot、当前模型选择、合法完整菜单，固定请求身份。
2. 在真实工作槽内，用同一WorkControl评价整表。缺状态/动作/continuation、数值失败或资源失败均返回完整失败，不交出部分可选表。
3. 完成后重验owner snapshot/version、当前选择、deadline/cancel、费用状态；不得在检查与使用之间无条件接受已推进状态的旧结果。
4. 按有效数值/统计误差预算决定能否采用。None不能当0；若只做点估计研究，明确无严格改进保证。
5. owner只选择和扣费一次；真实generator/evaluator执行后才确认新latent/output digests。失败和取消保留已耗费用，不因无输出而归零。
6. 在既有final-use与持久化合同下提交。未知终态不能通过换key重放。

保留现有授权/信任校验，synthetic DENY_ALL不会被适配器升级。Agentd当前artifact/body generation校验可以复用，但必须存在实际ordinary dispatcher调用点和后端；复制类型名称不能替代执行。

## 根目标与训练接口

跨输入根CE需固定输入分布及共同eta/收益单位，先平均指数矩后取log；逐输入CE均值另列。原affine NDU或一般driver需明确新的目标/导数/误差合同，不能改名复用fixed entropic target。

真实encoder/generator/evaluator联合记录应在同一观察事务内绑定状态、动作、next-state、净回报、实际成本、物理时钟、版本和观察者。相同evidence ID集合不会自动补出这些字段。

共享参数训练还需要模型的score/pathwise链和全费用。frozen-continuation tilted weights只是固定经验律下的sensitivity，不是物理采样概率，也不是generator/encoder完整总梯度。

## 必要回归与实际闭合标准

- 同latent但预算/refine counts/phase不同，状态身份或可行菜单必须不同。
- 评价后model/target或owner version改变、取消/超时，旧结果不能选择。
- 非法动作不会被零值占位变成合法；合法Emit/refine缺支持则整个评价拒绝。
- 两种模态顺序的错误交换被识别，不能静默对齐成另一成本表。
- 整表共同预算不得被单动作各自重置掩盖。
- 已含净回报费用与owner登记费用分别核；失败也记实际耗费且不重复。
- 测到普通入口真实调用适配器、消费backend回执；不是只测试未调用trait或纯helper。
- 恢复/replay时保留当前版本、原请求身份和已支出费用。

当前真实模型/样本合同与普通路由尚未指定到可运行后端。因此本轮不伪造缺失字段，不把小控制修复或208/66各自通过写成普通四模态生成/训练已闭合。
