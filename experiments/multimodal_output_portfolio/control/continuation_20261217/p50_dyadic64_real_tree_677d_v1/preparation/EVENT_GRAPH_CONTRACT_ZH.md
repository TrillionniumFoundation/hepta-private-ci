# 公开事件图接口（给独立递归 evaluator）
本图按固定已选 J 条件化。actor信息域与评价者何时看见J分别声明；不能把 private_column_id 自动当公开观察。

| 保存对象 | 字段与精确含义 |
|---|---|
| 根 | controller.policy_root_key_hex 为旧 h0/mask frame；root_mask_f32_hex 与初始四 payload0..3 足以重建新的 ROOT 公开帧 |
| payload | 每个实际 output 的 mode、raw_hex、decoded_valid、decode_status、structural_complete；quality只在完整生成后评分，不能参与早期键 |
| 127事件 | BEGIN1、ACTION45、OBSERVE8、TERMINAL73；history_action_payload_ids和current_payload_ids引用本图完整raw，不把ordinal当观察 |
| 9决策 | policy_nodes.observation_event；integer_counts/16、实际legal/complete/remaining；reference NN概率独立字段 |
| 45决策边 | from_observation_event→to_action_event；physical_probability=对应count/16 |
| 81机会/终止边 | 每个generation动作恰2条1/2；STOP恰1条1；目标可能是OBSERVE或TERMINAL；隐藏chance只由存储边区别 |
| 73终端 | terminal_leaf_links映射事件到原叶；gross quality、fee、net reward与reward_q32_raw独立保存 |
| 外层混合 | plan内每根p64或动作前错误A；根先验1/8，不能按成功条件重归一化；没有真实source发生记录 |
| 当前未实现 | promise_value=None；duration_seconds_measured=None；R调用0，真实随机源质量/费用未测 |

## 完整公开帧
所有 frame(parts) 均逐项使用8字节big-endian长度＋原bytes，最大384KiB；不以SHA代替等价判定。
OUTPUT = frame("OUTPUT", mode单字节, raw, valid单字节, status UTF8, complete单字节)。
OUTPUTS = frame(按模态0..3的四个OUTPUT)。
ROOT = frame(schema UTF8,"ROOT",真实h0的64字节,真实mask的16字节,remaining单字节2,初始OUTPUTS)。
第一generation后 = frame(schema,"AFTER_GENERATION",ROOT,action单字节,实际OUTPUT,remaining单字节1)。
STOP终端 = frame(schema,"STOP",当前公开帧,action单字节4,空bytes,当前remaining单字节,当前OUTPUTS)。
第二generation终端 = frame(schema,"BUDGET_EXHAUSTED",当前公开帧,action单字节,实际最后OUTPUT,remaining单字节0,当前OUTPUTS)。
原root/current h的actor-feature bytes另列，不把该粗feature当完整promise历史。第一step后完整公开帧可由ROOT、history唯一首action与真实payload还原；terminal的两次history只是存储引用，不使用sigma。

## 经济与信息边界
初始四媒体已产生的root观察时点对应原startup10/64。每个generation action与其observe属于同一原行动过程；phase不产生额外正时长。STOP是当时结算，不推进generation时钟。
图给出gross/费用分解与原net两种字段，为核对提供数据；evaluator必须选择明确口径。对本次全complete域，两generation累计10+5+4=19 over64；不得既把net当终值又扣同一分步费用。
对隐藏J的公开评价，先按完整公开帧合并同历史后验，再使用所声明R；对揭示J的新信息版本，须明确揭示时点。不能先按J计算非线性R再平均并称隐藏J的值。
相同public frame的多个canonical outcome仍是同一个公开观察。private列字段、存储事件编号、叶path的sigma不增加信息。
控制器组件不为UNKNOWN/抛出异常虚构terminal payoff，也不把它们改成A；根错误→A只覆盖已完成的动作前源结果。当前complete输出需全列后验门；未完成图不能由删除路径变成完整law。
