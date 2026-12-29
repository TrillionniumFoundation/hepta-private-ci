# 原始输入到单个真实选中分支：实现与边界

本包交付一个可以由根独立调用的 **N1 单续步源码候选**。它使用真实成功 V5 encoder F 的完整保存返回，重新建立初始 400 维状态、执行 common 四模态块，然后抽取一次 action。Stop 保留 common 输出；非 Stop 只计算所选模态的一次 event law、只执行所抽 sign 的 16 个真实 `q.step`、一个新 readout/head cache 和一个 `ActiveStep`。随后只为本次选中节点的首个可见文本槽准备 ASCII94 law、抽一个字符，再运行原四模态 codec。这里没有保存八分支图、hard terminal table、未来 target、C0/native worker 或质量评分输入。

这不是已经运行成功的实验。作者只做读源、原字来源核对和 AST/compile，没有调用新入口、encoder、NDU、sampler、codec、reader 或科学资格。原 FULL94、B、GC 三路、Agentd 与其实际输出均不修改。

## 1. 原 API 与新接线

| 关系 | 原冻结 API | 本包调用及范围 |
|---|---|---|
| 成功 encoder 原件 | 实际 V5 `desktop_admission.completed_unit`；`ep_readback.complete_readback` | 完整 normal/两流/receipt/源/全 ZIP，再完整 42 captures、44 frames、12 原边界调用的保存数据连接。不是仅信 `passed` 字段。 |
| 原始四输入 | F 的 `observed_0..3.original.bin`；`natural400_media.admit_packet` | 从已完整核同的实际 F archive/standalone 读原字；真实运行四个 decoder，再验证 packet identity。 |
| Encoder → NDU | `ep_boundary.admit_for_ndu` | 同 raw SHA、同 packet 的四组 unit-F32 原词精确提升到 F64；不重归一、不运行 tower、不把提升视为实数导数。 |
| 冻结权重 | `eg_public_checkpoint.load_checkpoint` | 原 58 数组 NPZ、7,039,982 B 全 SHA/原词、63 次既有恢复调用；真实恢复 base/kernel/actuator/critic owner。没有新随机初始化。 |
| 初始完整状态 | `modal_execution.prepare_root` | 实际 `natural400_input.forward`、`initial_walsh_field.forward` 和 readout/head；400 状态为 boundary8 + active320 + age64 + escape8。 |
| common 四块 | `modal_execution.common_static`，`h2_raw.root_from_actual`，`gc_forward.root_parent` | 四个 common 模态块都实际计算，视为真实沉没前缀成本；不宣称只计算一个总模态。原 helper 的 N2 文本 tag 只是继承结构标识，本执行不构造 N2 图。 |
| 可见 actor | `visible_modal_critic.forward/soft_policy` | 22 个可见 feature（head16 + missing4 + budget2）；不是完全观测整个 400-state。仅使用输入、当前 cache 和预算，不接受 target/reward/table。 |
| 机器 action/event | 原 sampler `prepare_log_words/prepare_event_words/draw/draw_system` | action 五支持；若继续只准备所选模态的两个 event。完整 CDF、Q192 计算、原字随机词、原 request/return 均保存。 |
| 物理状态 | `gc_forward.physical_child` 的原 suffix，`validate_physics` | 新 `physics_after_event` 仅把 actor/kernel 前缀提前供抽 event；保留原 drive、16 个 `Step`、完整 `Rollout`、root.state copy、held drive、末 state/cache。 |
| 单块 flow | `gc_forward.carried_parent`；`ActiveStep.forward(mask=1<<mode, keep_live=False)` | 保留非活跃 raw/output 对象和原词；只计算一个 conditional candidate、一个 exp、一个 expm1；数值模态一次 flow tanh，T 保留 logits。 |
| 所选文本输出 law | 原 sampler `prepare_log_words('ascii94', ...)`；原 retained-route 同一输出适配方法 | 仅从所选新 node 的首个可见文本槽读取 94 个完整 logits，准备一次完整支持 law 并 draw；不准备其他八个节点或其余三个文本槽的 law。 |
| 结束输出 | 原 `natural400_media.compose` + 原 `codec_hooks` | 把上述字符通过独立复制的一个 94 槽窗口强制传给原 codec；不修改原 raw/state。实际四个 serialize、四个 decode、四个 visible-check，加一 compose；无 target。其他文本位置及三个数值模态使用原完整输出。 |

`gc_forward.generate_row`、`validate_row`、`gc_objective.evaluate` 强制完整八 child/九 node 或完整 hard table，**本包不调用它们**。原三路 retained-route PASS 从已生成完整图选取 node；本包在抽 action/event 后才运行所选 branch 的新数值算子，不能把两者的工作成本混在一起。

## 2. 物理拆分为什么不改变选中分支

原 `physical_child` 的顺序是：同 parent features → `core.actor` → `kernel.evaluate` → drive(sign) → root.state copy → 16 个 `q.step` → 完整 `Rollout` → readout/head。前两步不依赖 sign，且使用固定的 `depth=0`、`core.remaining(0)/core.CAP` 和 `LAW_TEMPLATE[mode]`。

新入口保持这些实参和数值操作顺序。在前两步后插入只读的 law preparation / draw / 保全；其余算子只执行一次。被抽 sign 直接来自该次 event draw，draw 的 law 由该次 signal 的 `p` 与 `RN64(1-p)` 原词创建。完整 signal、actor、law、draw、physics 返回都在同一因果序列中保存。随后仍调用原 `validate_physics`，它核 parent、actor15词、原 law template、初态、16步 trace、held drive、末态/cache 及身份；新的代码单独核抽样来源和预算，因为原 validator 没有这些职责。

新 carrier 只替换 physical/cache，保留旧 raw/output。原 `ActiveStep.validate` 核未选模态的对象 alias 和全部原词，已选模态中未选坐标也逐字携带。flow 中的 physical state 是 carrier/cache 的实际对象；它与 physics 的四组状态是全原字相同，而不能错误要求两个独立 cache State 对象的 Python `is` 相同。

该说明是源级等价推导，不是新运行的数值相等结果。它不把事件 reference depth、16 个实际物理 tick、flow duration=1、或 C0 的参考 h=1 合成同一个真实时间/噪声模型。

## 3. Stop、预算与费用

在抽样前，原共同前缀实际 `reserved` 必须恰等于 `gc_budget.prefix()`。新 view 保留原 N2 root 的资源数值，因此送入 critic 的两个 budget feature 相同；scope 文本改为真实一条 lazy 路径，不复制旧 offline-enumeration 声明。

固定第一版允许量为 prefix + controller + 完整 codec + 四个可能 continuation 的逐分量上界。所有五个动作必须可行；本版本没有任意缩小预算时的重新训练/动态可行集语义。Stop 也必须支付真实 common4、critic 和完整 codec。非法预算在抽样前拒绝，不伪造 Stop 成功。

现金原字来自 `mm4_fees.policy/per_row` 与 `gc_budget.fees`。Stop 仍是 `static_total[15]+critic`，继续仍是 `dynamic_root+current[m]+terminal[m]+critic`。terminal 的同一个 P 就是 active candidate-and-flow 的 P，不重复加一次。所有费用仍是固定**规范价格**，不是 CPU 时间、I/O 或实际 MAC 数的统一价格。两次 log-law 的 Q192 算术、随机词获取、额外 64×257 文本复制与 94 次置零/一次置一、encoder 旧成本和保全 I/O 单列；不冒称已被旧 P 校准或退款。文本适配保留 original_outputs 和 codec_outputs 两套原词及其 alias，真实 codec 返回必须在所选位置解出刚才所抽字符。

完整成功时会核实际 core work + 单块 active work + codec work 等于所选路径计划。失败时保留实际 reservation/dispatch/return 前缀，计划不是推定已完成花费。没有 fallback、自动重试、反事实七分支退款或质量保证。

## 4. 随机性与可微性

固定 caller word 模式不读取随机源，也不声称随机分布实测。OS 模式经原 `draw_system`，每次意图后实际 `os.urandom(16)`，保存完整返回词再 draw；调用 API 本身不证明均匀性、独立性或不可预测性。

action 的严格 reference 是 **保留的 F64 log-policy words 当作实数系数**后的 exp-normalization。原 sampler 的区间/整数 CDF TV 界相对于这个 reference；不包含上游 F64 soft-policy、libm log 或模型误差。event reference 是原 `q,p` 词的精确归一化，不能悄悄把 sampler 的 CDF 计数当成旧 native wire q/p。每个支持都有正整数区间，使用完整 u128 partition，无 modulo/rejection。

若未来在相同有限域上比较 ideal 与机器 law，单路径耦合可用 action TV 加上所选 action 条件 event TV 的上界。本文没有给全部长期递归 value/gradient 一个未经证明的界。整个机器 draw、hard codec、所有 F32/IEEE 算子并没有被宣称为精确实数可导。

更具体地，令 M=2^128。五 action 的整数分配误差不超过 13/(2M)，另加实际保存的 Q192 interval-TV；二 event 的整数分配误差不超过 2/M，且 raw-q/p reference 没有 exp 区间误差。因此，在同一输入、同一确定性分支算子以及所有被比较分支均在声明域内的前提下，一次 action→event 的联合 law 可用 `min(1, interval_TV_action + 17/(2M))` 作保守上界。这个不等式不要求执行其他七个分支来计算整数分配的通用上界，但也不证明未执行分支的模型算术一定成功，更不提供其质量值或完整长期 value 界。

对于本次选中 node 的一个 ASCII94 law，完整正支持的机器分配误差不超过 `140/M`，另加该次实际 Q192 interval-TV。该 local law 把刚生成的 F64 logits 当作精确实数系数，仍不包围模型的上游舍入误差。一次运行只准备此 node 的文本 law，因此没有观察其他未选 node 的 interval-TV；不能用本次单个局部界冒充所有输出路径的统一 TV/value 界，也不是四文本槽的完整自回归生成实现。只在另行证明所有可能节点的统一文本区间上界时，才可把它与上述 action/event 界作全路径耦合。

训练仍由原 N2 common-pullback / 五列 R 接线承担：target 仅在原显式训练阶段释放，完整 encoder cotangent 到共享最后 W 的 F32 VJP 与新的推理过程分栏。本入口只消费已冻结 checkpoint 和成功 F；没有训练、梯度、target、optimizer 或新自然质量 PASS。

## 5. Owner 与部署的准确边界

本 runner 是独立单进程、一次、单 CPU，owner 从完整原 checkpoint 恢复，开始和返回时重新 validate 完整身份。输入 packet、F ticket/source/job、当前 owner、draw、选中全状态和输出原字均进入同一个 typed ledger。它不给回调额外 target 能力，也不把旧 saved GraphTape 当活跃 tape。

返回的 `selected_transition_ack` 和完整 400-state 是后续产品 owner 提交所需的材料，但**本包没有对 Agentd journal/currentness/witness 执行 commit**。现有 Agentd 生命周期实现仍须在其当前 snapshot/期限/一次 commit 约束下显式消费这个 prepared return；不能仅凭 local `passed` 推进产品 owner。此处是一个新的有限 N1 execution backend，不是已完成无限期线上 agent 部署。

输入域目前明确为成功 V5 F02/F03 两个原 packet、既有 support geometry、B2 checkpoint。`ld_step.run_once` 的数值边界没有 target 参数，但对任意新媒体运行本 outer 仍需真正的新 F provider、完整 normal/typed admission 和相应新输入合同；旧两份 F 不能变成任意新输入的 encoder。

## 6. 真正可运行部分和待补实际槽

`ENTRY.py` 包含完整有限外层；`BUILD_BINDING.py` 仅把根提供的真实 descriptors 序列化为 create-only binding/normal。使用已经安装的 58b6、V5 08d、sampler 2b7a 三源，不另复制模型权重，不修改任何原源码。源和实际输入必须在本机全字核同后才导入数值模块。

模板保留所有实际 F normal、checkpoint、current environment、源绝对路径为 null。没有预填 PASS、实际 job 或未来回执。根审后填写已有实际原件并选一个新 output/key，即可独立调用；本作者没有运行 builder 或入口。
