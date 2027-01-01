# Phase 仅改 forecast／readout：现有接口边界

只读基线：`d10cb2a86fcf6ee10514ae9a62abb18f582a4bf9` 的 `phase_belief_cell.rs`、`phase_belief_clone.rs`。未改代码、运行或新增资格。

## 当前 API 的答案

现有 clone 只接受相同 `numeric`、`model_digest`、`runtime_digest`、`clock_epoch`、`normalization_digest`、state schema、候选集、角色／指标语义和限制；只重绑获允许的子 identity、scope、generation、bundle、lineage。
`numeric` 明确包含 F32 rate／发射 bits、max-gap 和 forecast horizon，所以**只改 horizon 也会被当前 clone 拒绝**。
model_digest 又绑定整个 numeric JSON 的实际字节；即使解析后的数值相同，改变序列化字节也不能自动通过身份相等性。
checkpoint 保存 config digest，后续 validate_frontier 拒绝与新 config 不符的旧状态；直接把旧 checkpoint 交给新配置也不成立。
任意新 readout 权重目前不在该 profile 中。实际读出是 `forecast[0]+forecast[1]` 再量化成 Q24；改代码以改变该读出会涉及新的运行实现身份，不能只换 role 名称便声称消费了新读出。

## 数学上何时不需要历史重放

代码先传播／观察并归一化 posterior，再另外计算 forecast；checkpoint 的 p4 bits 来自 posterior，不是 forecast。
因此，在 Q、发射、完整 latent、过滤初始条件、实际已消费历史及其时间语义都不变时，修改未来只读 horizon H 或终端读出不要求重新计算这个 posterior。
目标输出应由同一个完整 `p_t` 计算，例如 `p_t exp(QH)` 后取声明的读出；这是一项条件性的状态复用事实，不是当前生产迁移 API。
还必须满足新 horizon 的有界域与绝对 `u64 time+H` 不溢出；改变输出不能靠伪造推进 observation time 来规避拒绝。
新的 role/objective、输出单位、归一化／量化、参数与运行身份、采用回执和版本映射都须显式成立。旧实际动作与回执不能按新读出追溯改写。
若 readout 实际参与历史过滤、状态反馈、encoder／传感器选择模型或隐含状态定义，前述条件不再自动成立；按真实历史或已证充分统计量重新判断，不能只看函数名叫 readout。

## 是否增加能力

仅修改名称、scope、代际或 bundle 标签而保持实际数值函数不变，是身份／组织变化，不提供新计算能力。
不同 H 一般会改变实际预测值；不同的真实读出也可能提供新的决策量。这可以是同一 belief 的时间或任务专化，并非纯 metadata。
但它仍使用同一 latent 与同一已学／手写信息，不产生新的语义表征、多模态 encoder／decoder 或未知知识。是否增加任务能力须验证新输出被真实消费且改善指定指标。
两个不同 horizon／readout 的子代仍共享祖先证据；不能因此当作两个独立信息源融合。
最小未闭合项是“保持过滤身份但允许独立读出身份的受控状态迁移与真实消费”，当前同模型 shadow clone 尚未实现这一项。

来源：[数值核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d10cb2a86fcf6ee10514ae9a62abb18f582a4bf9/codex-rs/hepta-neuron/src/phase_belief_cell.rs)、[clone 校验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d10cb2a86fcf6ee10514ae9a62abb18f582a4bf9/codex-rs/hepta-neuron/src/phase_belief_clone.rs)。以上结论绑定该固定提交；本文件没有改变 clone 校验或扩展生产准入。

## 后继实现与历史合同

以上记录实现前的既有接口。原strict clone保持该限制；后继新增独立forecast genesis，将相同过滤器的完整后验用于不同canonical预测视野，真实target重新绑定而不放宽原clone。生产采用bbb9e0baf08b65643442136f7ff8ae73a958d51d，测试采用8e5390d23fde8261f67c2dddbd7ead86122358da；冻结V2实际定向4及完整包512通过/1跳过。新校准、异过滤权重历史迁移、fencing与业务采用仍分别验收。完整结果见[实际资格原件](evidence/rust_phase_forecast_v1/README_ZH.md)。
