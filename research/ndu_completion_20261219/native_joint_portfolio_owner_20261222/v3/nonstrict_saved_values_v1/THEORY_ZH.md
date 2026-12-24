# 保存真 Q* 区间的非严格最优准入

## 充分条件与唯一性的区别

设同一状态完整合法菜单为 A，保存的真实最优续值动作价值满足 Q*(s,a) 属于 [l_a,u_a]。
所有端点均为整数除以共同 2^160；比较使用整数，不引入 float、容差或 exp/log 重算。
给定被选动作 a，若 A 只有一个动作，或 l_a >= max_{b!=a} u_b，则对每个 b 有 Q*(s,a) >= l_a >= u_b >= Q*(s,b)。
因此 a 是最优动作。严格大于提供唯一最优；非严格等号只提供最优，不能宣称唯一。
若两个不同动作同时通过非严格门，则 l_a >= u_b >= l_b >= u_a >= l_a；两区间都必须退化到同一精确点。
这解释为何已知点值平局能准入，却不允许将一般重叠直接放行。
例如 [0,1] 与 [0,1] 均不能准入；[1,2] 对 [0,1] 可准入前者，仍不能证明唯一最优。
本门不要求所有准入都是点值；要求的是被选动作下界真实支配全部其他动作上界。

## 有限图政策结论的额外条件

在完整可达有限 DAG、终端价值精确 0、同一固定条件联合 (reward,next_state) 法律、完整合法菜单和可按节点拼接的政策类下，所有节点各选择一个通过真 Q* 门的动作，后向归纳给出该有限图的全局 entropic 最优政策。
本轮 eta 固定 1，深度最多两次 refinement 后 paid Emit，rank 为 3-depth。结论不用折扣与收缩。
菜单和转移必须保留 policy 限制、refinement 计数、remaining_macs、paid Emit 的 330240 单位费用、8704 refinement 费用及完整结构工作预算。
一般共享参数政策族、跨节点不可分约束、未枚举动作或真实 backend 未提供的联合律，不能直接套用此结论。
若输入只是冻结目标 Q_barV，门只能证明冻结目标的最优；因此 runner 只消费保存 RESULT.json 的 optimal_trace，且每行 quantity 必须是 optimal_value。
FROZEN_CONTINUATION、frozen_trace、old_frozen_trace 均不作为新门的价值输入。

## 与实际 v1 证据的关系

参考 producer 源 commit 84bbc56be2219bcb87d5bb4808da717672e57f3a；结果发布 commit ef6d45c517b2513c1faca14cf06c34623a18d503。
原 producer SOURCE_MANIFEST SHA 2b6a8fb95c29b2bb747d62ccc5d6460c5f6659365907a6169401e35d716d4216；根 RESULT SHA 0854ed4573296160f79a70cd3530a64eb474c83ec73087a55b28ca65a706e963。
其 entropic_solver.py evaluate 在 fixed_values=None 时保存真 Q* 的包含区间，原 certify_argmax 使用严格分离。
本轮继承该已发布包含性证明与固定原件身份，不重算区间包含性，也不更改 v1 的 unresolved 标签。
新增证书保留原标签，并并列记录新非严格门结果，避免把历史未证唯一性改写为旧试验成功。
所选参考政策使用已核完整菜单内第一个准入动作；Emit-first 仅是确定性平局顺序，不是 Native 运行结果。

## 六组预定预期与未闭合项

固定六图合计 103 个 Ready 节点、195 个合法动作、199 个联合原子。符号结构预期允许 146 个动作通过新门，并覆盖原先 11 个点值平局节点。
这些数字是已知合成 fixture 的预注册预期，当前不是新 runner 的实测结果；实际不同必须原样记录，不调整精度、菜单或阈值。
原生 V3 的比较规则包含 1e-12 阈值；参考 Q* 门不替代实际 F64 计算误差和 selector 的独立验证。
即使新门完全通过，也不能据此宣称 Native constructor/digest、state id、owner choose、真实 paid-stop 执行或真实多模态 backend 已闭合。
Source-derived 结构费用验证只证明该注册模型下的完成上界，不证明真实模型 MAC 或墙钟完成。
