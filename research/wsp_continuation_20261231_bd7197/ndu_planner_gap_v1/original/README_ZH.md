# NDU planner 最优性间隙与编辑接受：源级闭合包

这是数学与纯有理接口包，没有新数值实验。完整收益、beta/Delta、真实支持界、信息结构及受保护参数类固定后，正文给出五层误差：外层覆盖、近似 Bellman/Q、神经参数可实现性、cluster 矩统计、真实/代理 payoff-law 耦合。

事后规则使用真实目标类上界与实际可行候选下界的差。未知实现 gap 不会被填零；即使 gap 未知，保守的 full-feedback upper 与 feasible lower 本身也可形成有效全局差。代理转移未知时保留 null；仅真实支持界提供的 J<=U 被单独标为 SUPPORT_ONLY。

指定子/父严格增益和全局停止是两个独立判定。新接口没有采用权限，现有 AlwaysRestore 不变。来源字节、原证明与旧审阅保持各自身份；48字段没有被改称金融 Continuation Q。

## 内容

- THEOREM_AND_STOPPING_RULE_ZH.md：完整推导、八个有限解析反例与真实48字段有限子类条件。
- source/planner_bounds.py：条件有理账本，三个纯函数；从未 parse/import/运行。
- INTERFACE_CONTRACT_ZH.md：字段语义、未知传播、共同事件及权限边界。
- FUTURE_FINITE_CHECK_PROTOCOL.json：24个未来有限语义病例；不是已执行夹具，也不是可直接派发请求。
- SOURCE_BINDINGS.json / references：原字来源。
- SOURCE_FREEZE.json / MANIFEST.json / REMOTE_READBACK.json：源字节闭包与 Git 回读。

本包不提供新的实际 L/U/beta/Delta、epsilon、全域残差或 realizability gap。后续有限执行必须另冻完整夹具/owner/环境并经 Root 准入。Git refs、H、normal cloud、SDK、VM、native 均未操作。
