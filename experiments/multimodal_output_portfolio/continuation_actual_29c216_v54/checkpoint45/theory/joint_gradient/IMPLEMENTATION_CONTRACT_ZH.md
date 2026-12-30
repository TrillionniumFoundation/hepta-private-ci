# 联合训练最小接线与独立校验合同

## 1. 本包实际完成到哪里

已写入但未执行的可调用源：

| 文件/函数 | 可审实现 | 不能据此声明的事项 |
|---|---|---|
| `jg_reverse.produce` | 规范有理输入；全参数盒概率/值域归纳；Q96 风险值和 q/g 区间；共享 DAG 逆向；有统一二阶上界的中央差商 | 实际 400state、真实 encoder/actor、完整 hard-J 梯度 |
| `jg_directional.directional` | 独立 Fraction 区间、整数二分开方、raw-moment JVP | 所有保存档/运行身份已准入 |
| `jg_directional.compare` | 同 input hash 的方向包含区间必要一致性 | 重叠本身是完整反向实现证明 |
| `jg_local_interfaces.law16/law_vjp` | 固定六系数十六原子、4 个 u Jacobian、6 个 c 诊断列、准确模态置换 | 原 kernel 已执行、c 可训练、340 位/HIA 资格 |
| `jg_local_interfaces.exposure_vjp` | 真 simultaneous exposure 的全部 drive 与份额余切 | 16ticks/ActiveStep 的真实 VJP 已资格 |
| `jg_local_interfaces.softmax_seed` | 已绑定概率输出到 logit 的归一化链 | logits 到概率的实际机器实现已准入 |

这些模块在 import 时没有候选调用或写入。未构建 host/cloud 载体，未创建部署 normal，未调用任何原模型/保存 reader；future contract 的资源数值只是待审建议，不是已注册 profile。第二路径有独立代数和开方实现，但完整外层 saved reader 仍是明确待办，不能把 compare 的布尔重叠当成它。

## 2. 对当前原源的准确对应

完整读集见 `READSET.json`，原字在 `provenance/`。其中：

1. `ds_value.value_row` 对 optimal 子包络和 selected own-policy 分别递推；`dsr_value.verify` 重新核全节点/全类、九对静态比较、原 hard 记录。新的梯度仅固定一份 own policy，不能从 optimal-child 包络拼装一份不存在的部署梯度。
2. `ds_value.aggregate` 对固定 μ 用 initial risk G，而 parent ν 仅诊断。原函数中 `outer_risk_is_explicit_static_request_risk=True`。本轮目标 (1) 保留 q0；均值目标是独立命名的对照，不能混换。
3. `ds_contract` 声明 JOINT_REVERSE_ALLOWED=False、WEIGHT_PROPOSALS_ALLOWED=False；三固定份额 U/TA/IV，root U warmup，第二层仅原子 0/15 允许完整后续候选。这个源不已实现 continuous actor。
4. `ds_generate.generate` 显式 `result.keep_live=False`，`active_child(..., False, ...)`；它没有为新训练保留原 ActiveStep 上下文。因此不能仅调用继承 reverse 让已有档案变成可反向的 actual。
5. `jw_adjoint._physics` 按 0.25 拆 held seed，且记录 portfolio_gradient_or_optimization=False；这只匹配原固定 quarter。DS 的 TA/IV 或未来连续 α 必须用真实 forward 份额并新增 actor path。
6. `ds_transition.signals` 先以真实当前 cache/encoded/clock 调四次原 kernel，`ds_mix.physics` 后按份额构造同一 held、16 步真实物理、重 compose 与全四头 ActiveStep。概率本行没有直接 α 输入，但后继 law 受 α 所改变状态影响。
7. `jw_projection_bridge.backward` 收两组完整 F64 embedding seed，按注册顺序相加、一次 F32 转换、一次 shared W VJP。它不是 foundation towers 的反向；原源 foundation_tower_VJP_calls=0。

以上是本次静读原字的事实，不是对仍变化 DS 草稿的整体 source freeze 或实际执行准入。

## 3. 新真实 adapter 的最小类型接口

每个 endpoint 固定并保存 owner W SHA、encoder/actor 版本、同一两请求身份、价格源词、μ、h/β/γ、mask、图秩与节点/历史身份。所有已产生值和余切关联同一 endpoint、row、节点、law 及唯一实际 tape。

建议新增一个明确的 `joint_training_record.v1`，其必需字段为：

- `parameter_owners`：W、actor 等各自完整源/权重/shape/dtype；未训练的 body、drive、heads 不得出现在更新列表。
- `observation`：actor 实际可见的当前 state/budget/clock/prefix 字段及来源；不含 target、未来 atom 或离线 hard score。
- `actor_forward`：实际 α 或合法离散 action，logits/temperature、完整 mask、输出词、真实 forward receipt。
- `law`：四个原 kernel 概率词、T/A/I/V 顺序、16 个 P_b、全 du 列和固定 c、源/owner/tape；不能只保存四边缘。
- `physical`：本次全部 drive、实际 α、RN64 求和顺序、16tick trace、cache、ActiveStep、carry/raw/output、current/origin 各自身份。
- `own_value`：本次固定符号 policy、完整 own children 值区间、费用实际位置与两层风险参数；与另存 optimal 上界分栏。
- `local_adjoint`：父 λ、q 和 g 的区间与机器 seed、对应 child/概率/费用/份额/drive 种子；任何舍入与原语误差未资格时保持 null，不填 0。
- `shared_accumulation`：全部到同一 owner 的来边顺序和原始 seed，最终唯一 VJP 请求/返回；共享 origin 与 reset 路径不可遗漏。
- `actual_endpoint_gate`：原 ordinary 五词与实际 J，候选自身完整 hard 表、own U 区间；所有负控/HOLD/失败保持。

仅保存理想实数 Jacobian 的参考原型不生成上述实际 receipt。真实 adapter 应在 forward 时按新资源合同保留 tape，或另作有独立同点匹配门的重建；不能伪造已关闭的 tape。

## 4. 两条合法训练路线要分开

**离散三动作 actor。** 保持原 U/TA/IV 和当前 graph；shared actor 只根据 target-free observation 预测合法动作。其实际完整 policy 重新求 own value。可以以离线矩形 oracle 监督，也可按 repo_audit 的 e905 策略改进门验收，但硬 action argmax 的普通梯度不因此存在。概率化抽 action 若放入递归 G 内，将改变控制语义，不是原 max 的无成本“平滑实现”。

**连续 exposure actor。** α∈Δ4 实际进入四个 drive 的同时组合；原所有16 atoms、所有heads、fees不因某个α_m=0自动删除。新 profile 固定 h/γ、预算、时钟和合法动作域。在固定 topology/policy/质量条件下，新增份额 VJP，并与 kernel/state/encoder 余切累加。变成连续控制不自动提供全局 actor 最优；原有限动作最优也不是新连续问题最优。

第一真实训练资格应只选择其中一条并固定，不能先用连续梯度提案、再用原三动作 source 标签解释前向。与 e905 的非矩形策略实现性、误差传播和 target-free oracle 分栏保持一致；本包不重做其策略改进定理。

若 ordinary J 的原路径不读取新 actor，固定 W 的 actor-only 资格不会使原 J 严格增加；因此该阶段不能冒充原双门接受。联合 W/actor 候选及两个真实 endpoint 需在后续完整合同中同点绑定。

## 5. 参考 affine-data 图的具体读取方法

未来仅在单独 root 审阅后调用：

```python
reference = jg_reverse.produce(input_record['model'], input_record['theta'],
                               input_record['directions'])
comparison = jg_directional.compare(input_record['model'], reference,
                                    input_record['directions'][0])
```

这是调用接口示意，本次没有执行。`REFERENCE_INPUT.json` 固定十节点、五 risk、四叶、一 reset、三共享参数。它把全子图 Jacobian 当成 affine 数据；叶为合成可微 continuation，不能称作实际 hard codec 导数。费用使用合成固定 offset，不能称作原价格逐字回放。两个请求末层用固定 μ 的风险，重复 child 同时通过直接和 reset 路径检验共享 seed 相加。

解析器先证明整个 θ 盒中 p>0、Σp=1、每 Jacobian 列和为0、每节点值在同一 K，才允许 q 的非负性。它不会以单点检查代替完整盒。标准 G 的单调/常数保持证明 min/max 范围，再经 γ 和真实 offset；空交集立即拒绝。

每一次 sqrt 给 Q96 两个有理端点；第一实现用整数 isqrt，第二实现只用整数二分和平方比较。反向保存全部节点，不只根的最终梯度。有限差分记录正负端点的全部 forward 轨迹、统一 B1/B2、余项和必要重叠；未见真实结果之前不预填成功。

## 6. 第二读者的剩余实现门

当前 `jg_directional` 是独立计算路径，不是完整保存 reader。需要后继另建标准库保存消费者，并完成：

1. 全 source/input/normal/lifecycle/输出 SHA、完整全图与规范 rationals。
2. 每个保存根端点的平方方向、m/variance、forward lower/upper、q/g 区间、逆序 seed 相加与最终各参数和；不能只核全文件 SHA。
3. 独立 raw-moment JVP、每个给定方向的完整余项界、有限差分值包络；只满足 overlap 的造假宽区间不能单独通过梯度精度门。
4. 梯度精度若作为正式目标，须预声明最大包含宽度；不满足就 HOLD。当前 reference 没有预先伪造真实模型误差帽。
5. 八负控按原谓词检查，保留不适用/未分离项；不能因为某个对照在退化点碰巧相等便宣称接口正确。

根/源码同行审与真正独立实现完成之前，`whole_saved_reader_admission` 始终 null。调用本包原型也不会解锁旧 DS 的 JOINT_REVERSE_ALLOWED。

## 7. 明确的剩余科学 blocker

真实 target-free actor 的实际可见输入/前向和参数 owner；动态份额的物理 VJP 与 seed 误差；encoder tower 的真正参数链；hard decoder/quality 随参数变化的遗漏项；真实值对旧任务/目标的独立区间接受；状态压缩的充分性/误差界。已有矩形表、held-hard W 方向、这份 affine-data 原型或小图 FD 均不能单独关闭这些问题。
