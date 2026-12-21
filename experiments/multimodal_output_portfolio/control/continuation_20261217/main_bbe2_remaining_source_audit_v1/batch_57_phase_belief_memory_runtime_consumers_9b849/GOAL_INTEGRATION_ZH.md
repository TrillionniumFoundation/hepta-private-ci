# B57 对原始多模态 NDU 训练/推理目标的接线复核

## 1. 可行方向与当前源码事实

用户目标是原始文字、声音、图片、视频经 encoder 形成 forward 初值，再按动态资源/动作选择优化全局递归 NDU，并使该目标反向更新数值模型。B57 的新源为这个方向补上若干明确可接接口，但没有得到一个已完整接通的全模态产品。

当前研究模型“每个叶已经产生四路输出、以联合 mean/min 计分、最多两次 refinement”的事实保持不变；B57 没有重新执行或改写该研究结果。此前 B55/B56 的目标附录分别为 f040100daa51f1dae02e2d04dcf0f8853d06c986、3c72bb51470bd47bfe2add19a395350127f638e8。本批不重复旧的“没有联合四输出”说法，也不把固定小组件证书当 fullθ 的全局上界。

## 2. 本批实际可定位的接口与缺少的连接

| 环节 | 已读实现和直接消费 | 本批能确认的能力 | 仍需具体接通 |
|---|---|---|---|
| 原始输入 → 数值特征 | qualification/wsp_hcsn_phase_repair_20261201/src/lib.rs 的 features；main.rs 的 --features/PENFEA01 | pen 的 8×2 raw 坐标经真实 first-hit/reset 编码产生 48 f32；predict 实际复用 | 当前四模态原始 encoder adapter、统一维度/单位/mask、其权重和输入来源 |
| 历史 → 充分 state | wsp_first_hit_memory_rust 的 event_filter/mechanism | hit memory 与物理 reset 分离，有限 belief 更新 | 当前 forward 的 history、pending、budget、停止/跳跃信息是否使转移和 reward 充分 |
| state → 动作/分支 | wsp_homogeneous_belief_circuit 的 compile/evaluate、独立 reference | Input/Linear/ReLU policy DAG，显式历史/预算/费用 | 当前模型的条件分组 law、共享 θ、方差和隐式 utility 的实际 evaluator/VJP |
| 差值/边界证书 | general_delta、normalized_delta、transport/reset_resolvent | 对明确外部输入、固定 law/误差条件给出有限数值证书 | 新 checkpoint/codec/概率输入与这些前提的绑定；非线性 NDU 对应算子 |
| 数值参数表示 | wsp_scalenet_selector_affine 的 raw F32 buffer 编译 | 指定 affine view 到投影/head buffer 的逐字构造 | 全参数与 optimizer state 的 checkpoint、真实 cold loader、F32 运算顺序证明 |
| 生命周期/内容承载 | CodeMode cell actor、callback、cell ID generation | 实际 JS cell 生命周期与工具内容路由 | Hepta neuron/cell 数值后端、张量/梯度 ABI、HIA 支持算子/精度合同 |
| 持久文本记忆 | external-agent-migration → resources → consolidation | 普通 Markdown 记忆同步及任务排队 | 它不承载数值模型权重；需要另有可追溯的训练反馈/参数消费链 |

完整 Git 身份在 SOURCE_IDENTITY_MANIFEST.json 和逐文件 notes 中。主要数值接口 pins 为 pen lib b13ff0efc0df25b2a37dafe1e6441eafd83d434d、pen CLI 67bae48b8bcc73c03cd04017de54228b096ff404、belief circuit 16040224f56df503a1c6cc5a78b9b2095f233097、first-hit mechanism 157b8737f785eed9b1c902a5099e65f073a27eb9、affine compiler 81628558dfce55670378aeada61a51073786598e。这里的“实际实现”只指源码有完整数值计算与调用；本批没有运行它们。

## 3. encoder 初值应包含什么

pen features 提供一个小但具体的 raw-input 接口，能够作为 adapter 的起点。要用于用户的动态控制表达，必须明示 state 对未来转移和 reward 的充分性。first-hit 参考代码给出了必要的边界：物理状态被 reset 后，是否曾 hit 的事件记忆仍可能影响收益。因此不能只由 encoder 存在推断 Markov 性；应把必要历史、belief、预算、已完成输出、pending 任务和终止信息纳入 state，或明示受限历史模型。

最小可审接口应把 raw input identity、encoder weights identity、dtype/shape/units、mask、时间/预算单位、状态历史合同一并保存，再由真实 forward 消费。当前 Python 研究使用已编码 bank 加 adapter 的既有结论没有被这些 pen 文件改变；基础 encoder 联合训练仍须实际梯度和更新证据，不能拿一个独立特征 CLI 代替。

## 4. 动态 output portfolio 的 utility 与资源选择

已有四路输出联合评分意味着输出本身不是简单的“选一种模态”分类。后续控制可以表示各路的生成、修订、停止、计算预算及其耦合质量，但状态中的 action probability、输出数量和资源暴露仍是不同对象。需要把 action 如何改变四输出、预算和成本明确写成转移，并绑定同一全局 NDU 递推。

本批 homogeneous circuit 展示了有限 action/预算/历史编译的可用结构，其 value 递推不是当前研究的条件 variance 与 cubic inverse。因此接线应新增或对齐一个真实递归 NDU operator：条件组 law 与组质量同时进入，terminal 联合质量与 stage cost 各扣一次；共享 θ 对 law 和 payoff 的影响不能被按节点独立 argmax 代替。不能把线性 Bellman DAG 的精确 Rat 结果直接冠为当前全局 NDU 最优性。

general/normalized delta 的输入 law 和 fixed error envelope 需要外部 provenance。扩展到新 codec、F32 权重或新的动态菜单时，必须重新证明所用前提成立，不能仅因为类型相同就继承小参考组件的证书。

## 5. 权重训练与冷加载是独立闭合条件

affine compiler 真实输出指定参数 buffer，有精确实数层面的表达用途；但原始 F32 word 映射不自动等价于每种实际 forward 的 bitwise 计算。完整训练链至少需保存：被更新的全部参数和 optimizer state、输入/target/codec/law 来源、原目标和梯度合同、预算、拒绝/接纳决定、完整 checkpoint 及实际 cold loader 对新权重的消费。

bundle planner 的 Keep/A/B/AB 组合说明多编辑互补性可独立研究，且 Unknown 保持 Unknown。它没有现实模型 loader 或 Runtime authority，不能算全参数发布成功。CodeMode 的完成接收和 cell generation 也不能替代模型 checkpoint 的数值身份；文本记忆和 rollout checkpoint 同样必须保持概念分离。

## 6. HIA 与 Hepta runtime 的本批边界

这些新数值参考源使用 Rust/f64/f32/有理数或 byte buffer。CodeMode cell 运行 V8/JS，Text/Image/Audio 转换只是协议层。本批没有 HIA source、native lowering、张量梯度或 Hepta neuron 算子的新执行证据。因此只能提出后端对齐需求：有界整数/有理算术、dtype、roundoff、动态分支、callback/停止/跳跃、预算和梯度 ABI 的合同逐项匹配，再由 ROOT 绑定已授权的真实后端任务。

HIA 的作用可以是使算子、资源、单位、所有权和可复核性更明确；语言名称本身不能替代递归 NDU 数学、真实 tensor kernel 或训练效果。也不能借当前 reference certificate 推出 HIA 已可运行全部模型。

## 7. 最小后续代码工作

1. 将明确 raw encoder adapter 的输出直接接到当前 forward initial state，并保存充分状态条件与来源针；不要用 rollout metadata 假装 θ。
2. 对齐当前四输出联合 terminal score、两阶段转移、条件 law、共享 θ 和全部成本的递归 NDU operator/VJP，保持原验收阈值。
3. 把最小数值更新与完整 checkpoint、优化器状态和 cold reload 绑定，逐项证明消费者确实使用新参数。
4. 对可能复用的 exact circuit/interval certificate 指定严格适用域；新增接口不能默认继承旧小模型的误差界或上界。
5. 产品所有权链继续按实际生命周期保证处理；F57-01 的记忆发布修复属于普通可靠性维护，不能被当作模型训练闭合。

这些是代码级待接线项，不是要求重跑已冻结实验的隐含授权。B57 无训练、科学计算、运行时启动或测试；本包仅静态审阅与元数据完整性保全。正式路径计数仍 2743，候选2843。下一批固定 text-memory 消费者与 exact/coupled/roundoff guard，以继续定位接口，而不把报告数量当成能力闭合。
