# A 路 15 项目录：独立源码与有限结构资格

## 实际接入修订

本包保持 known-frame3 reconstruction 目标，原冻结不改。R4 implementation/live_session.py 的37/44/61/72行和R5对应38/45/62/73行，明确注册 image、video、decision 三个非controller成员；加controller，共四个durable process。A新增 image_copy 后是 **4个非controller成员／总5个durable process**，不泛指其他 FourModal 实现。

JointForward.register 的 len(adapters)≤4 不含controller。restore_portfolio 必须以controller在前恢复全部五个process，并保留每个实际process key。COPY_TASK_ALIGNMENT_ZH.md §4早期组合adapter/copy_known方案保留为设计历史；实际实现选择第四成员 image_copy，旧 bridge 的“仅 initialize 可带raw”门不变。

catalog15.py枚举 omit/neural/known_copy × video0..4。neural在slot0 initialize、slot1 readout；copy只在slot1向image_copy执行原initialize。三项progress对应 image/image_copy/video 的真实action_index。copy quote仍为[0,0,0,3136]；CPU验证、两次克隆、序列化/留存成本仍需单独观察，不称免费。

registry15.generation_members直接复用原NeuralAdapter、KnownImageCopyAdapter和VideoAdapter。owner key=image_copy、adapter.kind=image：require_binding只核完整不可变binding，原bridge按adapter.kind校验Tensor；restore按process key与binding读取。只有输出序列化映射回image，frontier、receipt与outbox不得改名。collect_histories拒双image emission和错误数量。raw_for_member把image_copy映到原CaptureRegistry.raw_input(image)，原image全局一次读取门仍在；未选成员只stop、不读raw。

新task/resource/binding/catalog/choice身份独立。choice wire仍DENY_ALL，不能授权执行。dispatch15要求真实已提交controller与新decision payload绑定同一choice、paid query与四成员；再按实际预算、owner操作数及三成员进度调度。原cleanup_and_close复用；恢复到已提交CLEANED只close，不重复cleanup。

**明确未闭合依赖：** 新四非controller成员paid decision adapter/critic response尚未实现；dispatch15要求hepta.copy-catalog-decision-state.v1，旧R4/R5 payload不能通过。现包是目录、真实adapter组合和执行门实现，结构资格不是完整owner科学资格。R5仍缺11件精确原输入，不重跑。没有产生十五项NDU values/JVP、未来图像law或新内容生成结果。

## 费用与范围

全部原十条NDU路线多一次未选image_copy stop，cleanup_owner_operations加1、末槽fee_rate_ticks加100000，四轴物理量与其余槽不变。copy路线也stop未选neural image。full neural含已付setup/decision三操作后总25 owner operations，full copy总24，均≤32。

历史fixed copy参考仅有image-copy/video两个非controller，没有decision。新full-copy相对该参考的末槽增加unused neural image和decision两次stop，即+200000 stage ticks；setup与新决策费用另待真实回执。不能沿用旧fixed已结算setup，或误写仅+100000。

本轮保留15物理候选，pruned_plans=0。待合法域、单调profile、实际copy目标身份和逐槽费用/可行性支配都核准后，可另立5条neural支配归约；不计算/伪造被剪枝值，不运行81或121根。

## 预声明有限资格

qualify_catalog15.py在全新输出目录一次运行：内部60秒alarm、外层70秒；不加载Torch，不读取私人媒体/权重/bank，不实例化模型或owner，不执行逆求解。原catalog/return_contract/__init__三份纯Python按冻结字节复制。13项实际依赖pins见BASIS.json，真实执行仍需这些原依赖及精确输入。

预声明325项：15目录，旧10项精确投影和末槽+100000，历史copy物理回执与两次额外cleanup，16资源角点，各计划精确预算/少一单位拒绝，120合法槽位与90个进度/预算/owner-clock篡改拒绝，输出映射/双image拒绝，以及旧schema/权限/未来标签等拒绝。夹具是合成身份元数据，不是媒体数据，更不是真实paid owner authority。

预计入口计数为catalog_attempts=545、plan_attempts=8175、plan_completions=8175、choice_encodes=257、choice_validations=244、step_validations=210。硬帽400检查、1000catalog attempts、15000plan attempts。实际差异或失败都保留，不据结果改预计。计数只覆盖所命名入口，不称为全部CPU指令。elapsed覆盖入口至后置身份写入，不含最终RESULT/stdout序列化，外层另测整进程。

命令：python -I -B qualify_catalog15.py --freeze-sha256 <精确SOURCE_FREEZE原SHA> --output <全新目录>。一次执行，不自动重试；源前后SHA、实际计数、失败、stdout/stderr/exit保留。四份新Python均少于500行。本资格只覆盖目录/费用与纯准入逻辑；真实adapter执行、五process完整恢复和outbox仍待单独资格。

源码准备的一次executor transport closed发生在写更新/协议时，正式资格未运行；functions.store的完整4源与依赖记录已保全Git。该准备失败不当成科学失败或通过。
