# 编码消耗、真实生成与 Q2 交接：固定 HEAD 源码审计

状态：SOURCE_ONLY。固定研究 HEAD 为 bf3742338d4ca4ba6f6c3f16ec89dd6d70667d33。本包没有运行 Python、AST、Torch、模型、风险核、H、HIA 或 provider，也没有修改普通 Git ref。Q2 的远端成功/停止信息仅来自 Root 的原任务消息；Root 后续已报告原 25/26 产物与 manifest 接合（缺 remote submitted-source 副本），saved-byte 独立验收仍在进行，本审阅没有读取或接受私有实际张量。旧 R381 UNKNOWN 身份不改变。

## 1. 主要结论：已有输出控制器，缺的是新旧输入状态的真实交接

本仓已经有一个明确的、编码完成之后继续改变输出的控制器。不能把它描述为只有输入游标、没有生成过程。

原 ContextStream.encode_once 一次读取完整图像或语音，得到固定 C32，并初始化两层 boundary/ready 快状态。之后 advance_one 将同一个 C32 反复送入原 HCSN；decode 从当前四份快状态调用真正的 image/speech decoder。LiveCompositeEpisode.tick 和 tick_fixed 只推进选择的模态，另一模态保留已有输出；STOP 返回同一事件的两份输出并作研究评价。[S01,S02,S03,S04]

Q2 是另一个已写成真实 consumer 的 plant。它保存全部规范化 binary64 输入、有效长度与顺序，每次把一个 raw32 token 真正送入第一层 _forward_blocks，直到全部有效坐标已被读取，然后只作一次 decode_terminal 并关闭。这个读取时钟是编码覆盖进度，不是原 R381 的 C32 条件化生成时钟。[S05,S06]

因此本轮增量不是重造已有控制器，而是：成功完整编码留下的 raw32 memory、四份实际快状态和实际 decoder 输出，怎样进入一个独立计时、保持同一 checkpoint 的输出生成 episode。现有 Q2 明写 retained_evidence_bytes 不是 resume API；原 R381/registered-control 则要求原 ContextStream 的 C 与旧 prefix 身份。两者之间不能靠改一个 cursor 或 class label 接合。[S01,S05,S07,S08,S09]

## 2. 固定来源与读取口径

固定 dynamic_joint_generation 树为 cd38b88d226a992fba248fe98e8153b6669fc946，共 573 条 tree entries，truncated=false。这只是完整目录发现，不能算 573 份源码已读或测试通过。

本次从固定树内 PUBLIC_PACK.json 4b0b8e23593b0e251dbfad56daf0d99ca08a5ebd 取得完整旧 R381 源及嵌入的 33 份父源，从固定 full_input_bank_r383 及 Q2 已封物理包取得同字的 bank/consumer/restore，从固定 registered_control_r383 和 terminal_blend_r383 包复接消费接口。五个已装载包的 136 个成员全部核对 bytes/SHA；语义全文读取范围另列 SOURCE_READ_LEDGER.json，不能把机械核 pin 当全文语义审计。

原 SOURCE_MAP 使用较早研究提交的展开路径。那些路径在本次 fixed HEAD 的 direct fetch 返回 404，原回执保留。该 HEAD 已保存完整 PUBLIC_PACK 内嵌原件；本审阅以该固定包及其逐成员身份为来源，没有换用当前 tools/hcsn 路径下不同版本的 model.py，也不将历史展开路径不存在误称为 forward 缺失。

## 3. 逐接口区分两种时钟

| 接口 | 真正读取的内容 | 改变的状态/输出 | 合法时钟与限制 |
|---|---|---|---|
| 原 ContextStream.encode_once | 全部 28×28 图像，或 4096 PCM 与有效长度 | C32；两层固定 .5 初态 | 一次 mandatory encode；不是反复逐输入坐标读取 |
| 原 advance_one | 同一个 C32 | 两层 HCSN 快状态 | generation slot；图像最多 28，语音最多 64，短语音还受 valid_steps 冻结条件 |
| 原 decode | 拼接后的 128 个快状态坐标 | 真正同模态 decoder 输出 | 可在部分 generation prefix 解码；无 input/target skip |
| 原 LiveCompositeEpisode.tick/tick_fixed | 实际已有 C/状态/预算；固定或随机 mask | 只更新选中模态，保留另一输出 | joint budget=2、ticks=2；00 花 tick，STOP 不花 continue tick |
| Q2 capture_once | 全部规范化原字与有效长度 | 完整不可变 bank；两层 .5 初态 | 无 input_projection/ContextHead/decoder 调用 |
| Q2 advance_one | 下一地址的 raw32 原字 | HCSN 快状态；覆盖游标 +1 | image 25 次；speech ceil(valid_length/32)，最多 128 |
| Q2 decode_terminal | 完成全部 raw32 消耗后的四快状态 | 一次真正 decoder 输出 | coverage 未完成拒绝；成功后 closed，不能继续或重试 |
| terminal blend 后继 | 本 episode 真正生成过的同模态两份 prefix | 终端凸组合输出 | seal 后禁止 tick/旧 gate_features；不回灌 hidden |
| 本轮 handoff 候选 | 已成功关闭 Q2 的实际 memory/state/output 证据 | 新输出生成 episode 的初态 | 原 encoder cursor 固定；另开 generation counter，不重开旧流 |

原 ContextStream 的内部 HCSN dt、输入覆盖次数、经济 continue 的 delta/tick_rate 与实际墙钟是四种不同量。本轮没有把它们等同。

### 3.1 原输出 controller 的正面调用链

composite_refinement.CompositePrefixTable.prepare 在离线表里实际计算两模态各 0/1/2 前缀，供固定参数下的研究估值与梯度使用。prefix0 的输出是训练均值图像和静音，绝不是由 .5 快状态假装已经生成的 decoder 输出。[S03]

composite_live.LiveCompositeEpisode.start 新建并编码两份 stream；tick 从真实 gate_features 得到 joint mask law，用外部 uint32 word 选择 mask；tick_fixed 跳过 gate/随机抽样。被选模态各执行 advance_one 然后 decode，未选者保留原输出。state=(i,j,b,n)；00 仍扣一个 tick，budget0 或 ticks0 强制 STOP。[S02,S03,S04]

joint_runner.run_one 在离线表完成后、唯一 backward 之后，新建 fresh live 路径，并按保存 prefix 对照输出与状态。代码里存在这条可执行链，但 driver/source 的存在不能把原运行 UNKNOWN 改写为真实验证完成。该 driver 也明确 parameter_updates=0；它不是已经完成的一轮联合训练优化。[S10,S11]

### 3.2 原控制的 law、exposure 与生成内容不能混名

composite_training.JointGate 是新的 324→6 层，特征来自两 C、四组快状态与预算。allocation 改变两模态执行 mask 的概率，不能直接解释为把图像和音频数值相加，也不能说它已经实现用户指定的效用权重或任意资源 portfolio。[S04]

原固定策略递归实际使用同一个 mask 上的 child continuation 与费用，再调用原 F/H；STOP 单独取当前质量，setup 是另一个一原子 backup。这里已有真实受控 output-generation process。原 fixed_policy_value 没有执行全动作 max，differentiate_context 只对固定政策求完整 path/law 梯度，不保证共享 NN 全局最优。[S04]

已存在的 registered_control 将 STOP、FixedMask、SHARED_GATE_MASK_LAW 接到实际 live；FrozenStateActor 是冻结表策略，不能称为已经训练好的共享神经 selector。其 live 路径拒绝 retrospective target oracle。PHYSICAL_CONTROL 仍显式拒绝。[S07,S08,S09]

### 3.3 Q2 的 full-word 覆盖解决了什么

FrozenInputBank 保存图像全部 784 字及 16 个 padding zero；语音保存全部 4096 字、真实有效长度与已规范化的零后缀。Q2 第一块输入 cache 必须逐字等于被读 token，状态/实际输入历史被保留；覆盖完成才允许终端 decoder。[S05,S06]

这解决的是输入存储和真实读取端口。它没有证明 decoder 能重建全部输入，更没有把直接复制输入算成生成能力。旧 C32 瓶颈证明已经说明“多迭代旧 C”不能恢复被压掉的信息；本轮不重报该定理。新 memory 必须继续可被 forward/actor 实际读取，才不是另一份无消费者的 side archive。[P01]

## 4. 已有接合不能直接复用的具体原因

1. Q2 的 24/模态 registry 包含原 22 model tensor 与 2 ContextHead tensor；它真实 forward 跳过旧 input_projection 和 ContextHead。拥有同 48 个 checkpoint tensor 不等于执行了原 C32 网络。
2. 原 gate_features 需要两 C32。Q2 没有这些 C；把任一 raw32 token 当 C 喂给旧 324→6 gate，会改变特征语义和 plant。源码里没有完成这项 trained-policy 资格。
3. 原 prefix table 的 key=(i,j,b,n) 只在固定输入、参数以及每模态唯一前缀演化下充分。新输出动作若能选不同 memory address，相同步数可得到不同快状态/输出；必须保留实际地址历史或完整状态，不能撞用旧 cache key。
4. 原 control_event_join 要求 live state/output 等于原 C-prefix 表原字。新 raw32 handoff 或 terminal blend 都需要新的 join；单增一个 action 名称不能沿用旧等值断言。[S09]
5. 原 CostContract.setup_cost 固定含旧 image53760/speech196608 encoder MAC。Q2 编码读数、完整参数复制/hash、memory 保存和状态历史成本不同，不能只换初态而保留旧 setup fee。[S12]
6. terminal_blend 的 seal/cache/mix 是独立终端候选；它明示不能继续按未混合 hidden 推演。它没有替代 raw32→generation handoff。其 capture_successful_tick 还严格要求 type(stream) is ContextStream、原 slot 和相邻 advance/decode receipts；本候选不能直接冒用为其资产来源。若以后接真正同模态 exposure portfolio，必须另接新实际 decoder-prefix words、费用和 seal 条件，不能从旧 counterfactual 表取资产。[S13,S14]

## 5. 本轮给出的具体后继

raw32_generation_handoff.MemoryGenerationStream 从一个独立已验收的成功 Q2 evidence 接原 bank、四快状态和真实 decoder 输出。它创建新对象，不写旧 InputBankContextStream，不调用 capture/advance_one/decode_terminal，不 re-zero 快状态，也不重新运行父 encoder。父完整原字与声明费用另保留；新 tariff 的 assigned model fee 必须为 0，不能再扣同一份原模型 setup share。

admit_handoff 会核：全部父 report/raw fingerprint；成功的 capture→完整 reads→decode_terminal 生命周期；有效长度与全部 consumed ordinal；逐原字 memory 接合；最后四状态身份；初始 decoder 输出身份/范围；同完整 checkpoint/configuration/invoice 引用。随后实际恢复四份快状态的保存 words，并由原 _state_snapshot 逐字核对。任何父失败/不完整 coverage/UNKNOWN commit 都拒绝。content fingerprint 只证明内容接合。原 Q2 normal collection 当前仍为25/26，缺少远端 SUBMITTED_SOURCE.py 副本，不能宣称完整 COLLECTED 验收已闭合。已恢复25件中的父 source/input/runtime/actual-word 原件可以另作独立 saved-byte 来源验收；该验收是新 handoff 的准入前件，不会补造缺失文件或改写原 normal 状态。

generate_from_memory(address) 在 generation budget 内实际读取该 raw32 地址，接原 stem._forward_blocks，再调用原 model.decode。encoder cursor 不变；新状态、输出与地址历史一并留存。代码沿用原 guarded meter、前后完整参数/配置核、first error 与 partial-commit observation；失败对象不能继续。只有本轮新流上的 stop_outputs 关闭输出，它不调用 target、H 或新 decoder。

memory_generation_live.MemoryGenerationEpisode 只提供确定的 mask+address 与 STOP。两个原 checkpoint 必须同 generation/container；两种输出初值都是父 decoder 真正产生的原字，不再取旧均值/静音，也不复制 input/target。全局仍是两个 generation tick、两份 advance 预算；00 仍 continue。新 actor 未提供、未训练，旧 gate 权重不被隐式加载。

决策视图 actor_observation 只给完整已知输入 memory、有效长度、当前位置/快状态、当前输出、地址历史、预算及预先冻结的公开价格。generation/hash、artifact ID、计时、invoice、target 质量与父 report 均不进入该视图。绑定观察和证据可保留这些 metadata；这不是 Python 权限隔离证明，可信调用者仍须遵守信息合同。

## 6. 模态范围与未完成事项

图像接口是单张 28×28 规范化图像；语音是 4096 PCM 字及长度。两者是当前受审 joint/Q2 端口实际支持的全部模态，不是已训练的全模态 foundation model。

原 text_models.py 和原 HCSNLanguageModel 有 token/state/logit 的语言模型部件。它们没有出现在此 joint/Q2 的 KINDS、checkpoint、budget、terminal、actor 和 event-join 中，因此不能称为该控制器已支持文本生成。视频不在这些已读注册接口中；这里没有推断全仓所有视频工作都不存在。[S15,S16]

自然语义图像—语音配对、text EOS/语音 streaming/video 时间状态、未知环境的 joint law、任务外泛化、真实硬件费用、完整错误/中断终值、共享 actor 可实现性与全局 NN 优化仍是独立义务。Root 已有 encoder 误差、固定 θ 控制、严格 F/H 和 HCSN 参数模量结果可在相应前件满足时消费本端口；不能因本候选保存全 input 就把这些误差设为零。[P02]

本轮可验收的是源码事实及一个具体、未执行的交接候选。原主任务继续推进，但没有以长时间空跑、重复旧作业或假实际 PASS 代替这些未闭合条件。
