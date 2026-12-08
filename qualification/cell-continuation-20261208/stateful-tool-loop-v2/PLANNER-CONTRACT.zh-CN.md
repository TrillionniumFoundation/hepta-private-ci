# 条件规划器的可复用接口、证明边界与实际 owner 接缝

`experiments.stateful_tool_loop_v2.planner.decide(state, goal, raw_steps, read_intents)` 是纯公开函数。state 是完整可重算的 v2 checkpoint，raw_steps 是本次任务前缀的完整 canonical public body bytes，长度 1..5；read_intents 精确对应第 1、3、5 步的已发起新 read。接口既能由普通学习 agent 调用，也能由未来实际 Hepta adapter 调用；当前没有另一个被弱化的 ordinary planner。

read intent 精确为 `{schema:"hepta.current-tool-read-intent.v2",context_id,world_id,episode_id,request_id,object_key}`。实际 owner 必须在对应 read 发出前固定此值。Python 校验 actual public body 与完整 intent 的一致性、resolution=new/status=OBSERVED、context/world/episode 一致、每一步 request/source ID 不同且不属于 checkpoint 历史曝光。它不能证明调用者真的先冻结 intent，也不能以一个字段把历史结果变成 native fresh custody；这部分必须由未来真正的 Rust owner/Observer 持有。

精确 next_action 仅有 operation 和 arguments。read 参数是 object_key；stage 是 object_key、所选 token、expected_version、expected_stage_revision；commit 是 object_key 与两项 expected counter。request ID、schema/profile、实际世界承诺由 owner 的工具 adapter 添加，私有路由值不经过 planner。decision 的 native_authority=false、qualified_risk=null、NO_ADOPTION 始终固定。当前 schema 只产生普通条件提案，没有 native 权限、外部副作用成功或独立科学 N。

## 前缀不变量

1. 第一次实际 read 给出 x/v/r 且 stage 为空。条件集合 B 非空时，token t 仅当所有 f∈B(t) 都满足 f(x)=goal 才入候选；取候选 token 的字典序首项。由全称条件，在声明假说空间和实际 context 不变的假设下该 stage 值满足目标；无候选或域/计数容量不足即 HOLD_UNKNOWN。
2. 返回 stage proposal 后，第二条必须是与 proposal 参数完全相同的真实 new ACCEPTED，回执给出 v/r+1。此时只允许发出 fresh read，不能把 ACK 当作值观察。
3. 第三条真实 fresh read 必须恰为 durable x/v、stage goal/base=v、r+1。这样 stage 的实际结果经过外部回读，不依赖预测正确；commit proposal 使用这条实际 read 的两项版本。若中间已有别的成功 stage/discard/commit，实际 SQLite 事务因 r 改变拒绝；同值 ABA 也不能复用。
4. 第四条必须与 commit proposal 完全匹配且 new ACCEPTED v+1/r+2。此时只发出另一 fresh read，不能将 ACK 视作 goal/stop。
5. 第五条 fresh read 必须恰为 goal/v+1/r+2 且 staged pair 均空，才返回 OBSERVED_GOAL_STOP。结论是此读取时刻目标已被实际观察，不保证之后世界永不改变。其他值、版本、拒绝、replay、未知或跨 episode 一律不授予 stop。

初始 fresh read 已经观测目标且 stage 为空时，可直接 OBSERVED_GOAL_STOP；此路不执行任何不必要的动作。初始已有 pending stage 时 HOLD，不擅自清除另一个 writer 的状态。当前 prefix 中的先前读可作为该任务内已发生的历史依据，新的阶段仍必须使用新的 read；checkpoint 历史读不能进入当前 prefix。

同一条件状态、同一 goal、完整相同前缀与 intent 决定相同 next_action。若普通 agent 与分工实现共享本函数、相同信息、调度和环境观测，归纳每一步得到相同动作和结果；源码拆分或角色命名自身不证明系统收益。CPU 开销须以实际调用计，不从此等价命题推导同物理成本。

## 与原生链条的明确缺口

future native Memory source 应保存完整公开 v2 body；私有原始 receipt/journal/signature 留在实际 owner/Observer 端，不能让 child 先读私有材料再只在输出遮蔽。现有 generic current replay source 和 current Artifact guard 能提供真实读取权利，但尚不能因本 Python ABI 存在就宣称它们已接通。运行边界将记录完整公开当前 source set、artifact、实际 read manifest 与提案；native read/adoption/CURRENT 的权限仍由 root/runtime 工作线实际接入。

本阶段单元测试只是手写公开 prefix 与纯计算，保留 replay/UNKNOWN、错误 intent、历史 read 再用、stage/commit CAS 拒绝、实际 staged 值偏差、final goal 偏差、pending stage 与跨 episode 的负例。它们不算真实工具结果；真实 14 调用按先前协议在完整源码冻结后单独执行。
