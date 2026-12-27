# 两 law 的观测边界与加权势残差：只读来源澄清

本说明只读取已经冻结的源码和保存结果，没有新图遍历、策略评估、PMF、模型调用或 LP。下述路径概率公式是既有精确恒等式的代数推论，不是新数值实验。

## 1. 先更正一个不成立的前提

437 条聚合控制边中，432 条通过的是

ρ_child P0(parent,action,child) − ρ_parent P1(parent,action,child) = 0。

这不是 P0=P1。只有附带 ρ_child=ρ_parent 时，才可据此推出该边概率相等。五条非零残差进入 tick6，不能据此说两个 law 在 tick6 前完全相同，更不能把五处小残差上界 D 当成完整可观测路径分布的 TV 上界。

原 POTENTIAL_Q1 的 aggregate_edge_checks[1] 记录 root READ2→node1，两边概率均为 1。其 [2] 记录 node1 WAIT1→node3（tick2），原概率的保存 Q64 区间分别是：

| 量 | 下端 | 上端 |
|---|---:|---:|
| P0 × 2^64 | 8363196593743459003 | 8363196593743459004 |
| P1 × 2^64 | 8355151386269099262 | 8355151386269099263 |

两区间不相交。共同策略“root READ，再 WAIT”的 tick2 child3 事件，给出 TV 至少 8045207474359740/2^64 的直接下界。这个整数下界远大于 18433/2^64。无需重新传播整张图就能否定“TV≤D”的原提议。

原记录中的 equal_exactly=true 指上述加权势等式。child 的 ρ 也不是 1，其 Q64 区间为 [18428998719808576253,18428998719808576254]/2^64。

这条反例的原 JSON 连续字节切片、源成员 hash/offset、完整 Fraction 原对象已封存为 COUNTEREXAMPLE_RAW_EXCERPTS.private.zip（7117 B，f02c0eac83cc767051ae45856bd34f5e1732a511bcb0a5588a47158f1e9a3a95）。没有经 JavaScript 大整数数值通道重新序列化。

## 2. 实际 policy-facing 输入

原 joint_task.py（12845 B，51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5）定义固定 deadline6 任务。READ 在完成边界观测当时隐状态符号；public future drives 和 prior 为共同信息。源文件明确区分 Oracle 与 Owner。

Owner 状态包含 tick、budget、pending、broken、last_symbol、last_reliability、history、elapsed、charges、terminal、submitted。合法完成后，history 追加 source_tick、observation_tick、二值 observation 和 reliability。没有 teacher belief、teacher Q 或最终真实标签字段。evaluate_terminal(state,fixed_deadline_label) 要求 terminal=true，标签是评估器输入；它没有被 successor 提前写入决策状态。

原 NumpyPolicy（joint_deploy.py，4445 B，c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26）从固定 artifact 的 prior、转移表或 GRU、confusion 与已经完成的观测历史生成 mass/bank，再以 public43+mass33+bank9 进入 85→48→4 head。belief 是该固定网络输出的 sigmoid。predict(public,state) 没有运行时 law selector 参数。

因此，对原 E6，该 belief 是固定模型对观测的函数，不是评估器将“当前真实 law 的后验”直接交给 policy。

## 3. 159 解析终端控制器需要单独说明

policy.py（990 B，5d457ed876993a595328294c9015e6442bf3ffd408323f613a746655e2f1fe93）的 action 接口确实有显式 posterior 参数，不能笼统称所有 belief 都是 head 内部输出。

但实际 continuation159_v1/SOURCE.py（27372 B，607879b1b3c74f3adf66a20908040267b065f87f0269a2b1061be68183a47d83）固定读取：

posterior = Fraction(float(world["raw_laws"]["learned"]["posterior"][state]))

缓存分支逐字核该同一后验，重建分支也用同一值生成终端分数；随后原 policy.action 使用保存 row.posterior。它没有根据当前评估的 primary/secondary law 切换 posterior。prepare_teacher.py（6920bd48553ed0652bdd3324ab11ce9371d8e8823ac2372bd6a2c7e89ed78eae）同样固定 consumed_law=learned_only。

四个新增风险特征是 canonical fee、剩余 tick/6、风险 shift、scale。它们和 η 控制不携带被评估 law 的身份。旧 risk_graph.py 的 teacher/PMF 函数分别使用传入 law/posterior，这是离线 teacher/evaluator 路径，不能据函数签名推成 policy 可见输入。

所以本轮 159 与 native fixture 的正确范围是“固定 learned 后验解码器，对两 law 共用同一状态动作函数”。把它换成实际被评估 law 的 posterior，属于新的信息/控制合同，现有共同策略结论不能无说明地继承。

原保存 PRECHECK 记录 396 个节点的两个 terminal posterior 均不同。控制转移的势关系没有给出 terminal label/reward 的同分布结论；把停止后奖励也加入历史时，必须另行包含各自的条件终端分布。

## 4. 可以成立的路径公式

限定信息为同一个固定 public、源图中的规范可见状态/精确 fee、合法动作和完成观测；策略的初始随机性独立于 law。对同一正概率历史 H，同一个策略核在 P1(H)/P0(H) 中消去。此前所有聚合边的两 law 支撑均为正，源 precheck 已保存这一事实。

在五处缺陷之前，逐边加权势等式给出

P1^π(H)/P0^π(H)=ρ_terminal_state(H)。

右端一般不等于 1。它说明当前规范 state+fee 在该前缀上携带路径似然比，而不是完全没有 law 信息。

五条缺陷均在最后一次控制转移，且原记录 P0(e)=P1(e)=1。记其正残差为 g_e，则经过该边的历史比率是 ρ_child−g_e；不经过缺陷的历史仍为 ρ_end。对一个已停止的、尚未加入 terminal reward 的完整规范历史，可写

L(H)=ρ_end(H)−G(H)，

其中 G(H) 只可能取一个对应 g_e 或零。共同策略至多经过一个同 tick 的缺陷边。这给出对加权势近似的误差控制，而不消除 ρ−1 的主体差异：

TV(P0^π,P1^π)=1/2 E0|ρ_end−1−G|，

|TV(P0^π,P1^π)−1/2 E0|ρ_end−1|| ≤ 1/2 E0 G。

这里 ρ_end P0 本身未必归一为概率测度；不能把最后一式偷换成与一个已归一第三 law 的 TV 三角界。上述等式依赖明示的共同策略/规范历史接口，尚未把任何新历史策略类加入旧 LP 公开结论。

## 5. 本说明不能推出的结论

当前观测已有非零 law 区分信息，因此不能据五个很小的残差声称“再调权重也无法推断 hidden law”。相反，共同 controller 可以利用已有观测作统计推断；它能达到多大共同增益由相应策略类和预算的优化问题决定。

规范图接口也不覆盖任意 host 文件读取、Owner receipt 的墙钟/CPU/content 元数据、外部环境标识或跨 episode 已揭示标签。原 NumpyPolicy 实际只接受 public/state；若讨论更广 Agent 的完整信息流，须另行列出所有通道及其分布，不能从本图直接做零信息或 TV 声明。

若以后增加经认证的环境标识、额外观测或跨 episode 校准历史，应显式扩展信息合同并重新验证。这里没有证明这种扩展是改善模型的必要条件，没有建立新的全域泛化结论。

当前原公开两 law 材料应保留“ρ 加权残差精确为零”的限定。此说明不把对一个保存反例的只读核验冒充全仓库措辞扫描。


公开文字整理仅删除与本研究无关的一段否定性列举，数学内容不变。原说明SHA256 ed7daaaf5119fe606d9e62c625cbb45c4bc46a347bfae9a90c6d017267b2bd19。共同历史策略后续证明见同目录COMMON_HISTORY_SCOPE_PROOF.zh.md与ROOT_HISTORY_REVIEW.json。
