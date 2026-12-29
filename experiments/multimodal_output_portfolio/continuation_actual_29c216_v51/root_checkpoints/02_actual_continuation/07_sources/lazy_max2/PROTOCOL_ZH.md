# 真正最多两 paid 续步：独立有限 profile

本包只准备源码，不执行H、模型、sampler、codec或资格。旧df047 N1及其实际失败、7c11 fresh-F consumer、544f fresh F本体和b01a typed-identity R1均不改。本profile是 `ndu.lazy-full400.max2-paid.v1`，不是将原N1调用两遍后改一个标签。

## 一次实际调用

Root选择一行02或03、一个真实完成的F和一组新key/output。runner先按原完整source、normal/receipt/archive/typed票据核F，再做原packet四decode和原checkpoint恢复。F来源只允许08d原V5或544f独立fresh F，实际whole source/normal/ticket必须各归其原身份。这里不再调用foundation模型，不把旧返回称新F；需要fresh时，先由独立544f normal真正计算四tower，再用它的实际原件绑定本profile。

原 `prepare_root` 和 `common_static` 各一次，建立完整400 state、真实composed cache及四root raw/output block。之后循环至多两次：当前critic→action整数CDF抽样；Stop立即结束；paid只计算其一个event law、一个sign、16个原q.step、一次composed和一个原ActiveStep候选/flow。首步完整返回和ACK先保存，再将其 state/raw/output/cache/路径/预算/owner作为第二步输入。不会重新prepare_root/common4，也不从旧checkpoint重建首步后的state。

第二次paid完成后原因是`horizon`，没有第三次actor/critic，也没有伪造一个Stop随机返回。第一或第二次真正抽到Stop则原因是`stop`。终点只作一次与N1相同的ASCII94待补文本槽适配、一次原四模态codec；中间raw/output不经过codec修改，第二步消费的是首步真正flow返回。

## 新入口与原API的真实边界

原`gc_forward.physical_child`固化`root.state`和depth0，故不能直接用于第二步。新`ld_current.physics_after_event`保持原drive/q.step/Rollout/readout/composed算子，初态改成当前parent四个真实数组的q.State副本；depth仅0或1，调用已存在的`core.actor(...,depth,False)`。原actor函数本来支持0/1/2，本profile不发depth2 actor。

原`critic.forward`只接受`modal_execution.Frame`，而真实raw-flow输出不具有原paid Frame的actuator_tape语义。因此不伪造Frame。新`current_critic`仅移接已读原22特征算式：当前composed16、原input missing4、当前实际剩余工作2。它保留原Owner、weight/bias/sigmoid/value范围、原value-tape校验及`soft_policy`函数；outer明确新的current-parent来源和snapshot identity。原value-tape中的frame_identity只是该原ABI字段名，其实际值明确是新snapshot identity；记录中明确没有构造原Frame。critic仍是近似value predictor，无质量误差证明、无target或未来hard-table输入。

原`gain_parent`允许显式origin_path/kind。每次physical carrier保留旧raw/output原对象，随后原ActiveStep在所选位置计算新raw及activation，非所选数组保持原alias。新`adopt_flow`要求state/raw/output就是实际flow返回对象、cache就是实际physics cache，才生成下一current parent。snapshot对完整父状态、路径、前驱identity+ACK、原input/encoder ticket、source、四owner和已完成预算封存。第二轮入口再次逐字段验证这些来源。

## StateWords ABI修复继承

新profile复用b01a的`ld_identity.state_items`原字。StateWords.arrays()是具名对，q.State.arrays()是裸array；二者不混用。full state的boundary/active/age/escape用getter取原< f8数组，形状(1,8)/(1,8,40)/(1,8,8)/(1,8)，不cast、不丢整型元数据或alias。q.State物理trace也按字段名封存。终点identity直接涵盖这四数组及四raw/四output完整词。alias拓扑由原typed Store/GraphView核验，不把word hash说成alias证明。

## 输入、随机词与费用

固定词模式有两action、两event和一个text128-bit big-endian原词。进入过的slot有唯一(role,depth)账；Stop之后未使用的固定slot仍作为原输入保留，不能计作已抽样。OS模式每个实际draw只读一次os.urandom(16)，保留原请求/字节/返回；这不证明物理均匀或独立。机器CDF、原F64 log/p词和实际输出都保存，不把定点输入当新增随机实验。

每个critic读取实际已完成primitive余额；原actor reference clock另存depth/2、core.remaining(depth)/CAP，不拿现金余额替换。规范tariff按原Fraction组件拼接：common静态前缀一次、第一次paid的dynamic-entry P一次、每实际critic P、每paid原refine词+完整flow P、最后原emit词一次。原1/16 cash cap保持；每个待选action都必须预留完整finish/emit。未执行分支不计费，也不从实际执行账退款。sampler、hash、读写、ZIP、文本copy和独立F成本继续分栏，规范费不冒充硬件测量。

## 完成与失败

成功只有Stop、paid→Stop、paid→paid三个有限形状。实际调用计数、原Recorder reserved/returned、每ActiveStep candidate/exp/expm1返回、完整流式ACK、owner全身份、所有sampler原件、Store全typed读回、四来源前后、全archive CRC/SHA/EOF及完整normal必须同时成立。任意失败停止新步骤，保留最后真实snapshot、ACK、entered/returned明细、未完成计划和原异常；不重新初始化、不回退旧graph、不自动重试。

局部predecessor journal只是同一进程里的完整状态延续证据。它没有Agentd generation/fence/opaque token或外部commit权限。没有新训练/VJP、目标质量、全400 HIA替换、长期递归收敛或完整概率模型声明。实际未执行，不声称墙钟/内存可保证通过。
