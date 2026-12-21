# B43 主目标源码附录：从真实输入到联合输出，再到 Hepta 执行消费

## 结论与版本范围

当前研究代码已经实现一个可具体检查的四模态小模型：预编码的四组向量进入可训练 adapter，得到初值；共享状态驱动四个输出头和反馈更新；有限树上的每个终端都保存四模态输出组合，再计算联合净收益和递归 NDU。这里存在真实数值模型、完整 F32 权重 loader、实际 codec 和联合叶效用，不能把它描述成只有类型或只有动作标签。

仍未接通的关键链是：在线基础编码器与其联合反传、当前 827123 参数模型到 Hepta cell 的准确 artifact/model-port 适配、研究递归 NDU 到 runtime ActionValue producer 的数值接线，以及原 κ 条件全部满足后的优化与实际验收。当前恢复任务本身不是已完成的全局 NDU 最优化。ROOT 最新任务消息报告 half 候选仍有 17 个 κ 条件未满足，thetaF 为 null；本附录没有重跑或重新读取该科学结果，以 ROOT 观察为状态来源。

固定仓库源码版本仍是 9b849ab60cb26677831b3fcac409317093e9585e。当前研究输入单独固定为 Git blob 7f805d59a8dd4bfe1198d05fb5f59de3b9d96800，不能当作同一旧树里的生产代码。一次正常只读 main 查询返回 7e6060e2290d126527565933ba74a50836990ed0，与 ROOT 给的前值相同；完整响应保存在 MAIN_HEAD_READONLY.actual.json。没有据此迁移任何覆盖信用。正式审计保持 B36 的 fixed 1793 / DD25 snapshot 1795；B43 并集 2143 / 2143 仍待 ROOT 独立接收，不能称全仓完成。

本文是具体消费路径的静态结论，不是全仓所有路径不存在某种能力的证明。来源与可见读取范围见 GOAL_CHAIN_SOURCE_MANIFEST.json、GOAL_CHAIN_READ_LEDGER.json 和 GOAL_CHAIN_PAYOFF_ADDITIONAL_READ.json。上下文不增加 B43 固定 50 路径的信用。

## 1. 输入到初值：已经有 adapter，基础编码器在 bank 的上游

当前实际入口是 run_anchored_restoration.py 的 load_training_packets（505–525），它调用 worker_helpers.load_bank（147–241），随后 actual_cohort（446–499）把 packet.embedding 与 packet.mask 传入 build_tree_text_memory。load_bank 读固定 BANK_MANIFEST，检查四模态 input/target 字节，并解码这些媒体；真正进入模型的数值来自 embedding 文件里的 3072 个 F32 字，reshape 为 4×768。每行绑定原 input_sha256、unit_f32_sha256 和 forward_record_sha256。函数返回信息明确写 encoder_forward_reexecuted=false，且不把字节绑定当外部 producer 的认证。

neural_media_model.py 79–85 的 initial 对每个模态做 768→4 仿射变换、tanh 与 mask，然后拼成 16 维初值。因此“由 encoder 结果确定 forward process 初值”的小模型结构已经存在。它不等于本轮重新把原始文字、声音、图片和视频送过基础编码器，更不等于基础编码器参加本轮梯度。当前 coordinator 1475–1490 明确 foundation_encoder_forward_or_train=false，INPUT 的 foundation_encoder_forwards=0。

对应 Rust 端的 SharedEncoderRequestV1 本身接收 input_features_q24；SharedEncoderOwnerV1::encode_for_cells 校验请求后调用外部 SharedEncoderDriver::encode 一次，再向多个 cell 分发同一 Arc feature batch。它提供的是可靠的共享消费边界。已读的真实 consumer hepta-cell-population/models.rs 136–180 构造的是 IdentityEncoder：它把请求里的 Q24 特征原样复制为输出，不是基础多模态 encoder。

multimodal_stem.rs 178–210、344–427 已实现四模态 Q24 仿射投影、缺失模态零填充与 mask；这也是真运算，但输入仍是数值特征。它与研究模型的 F32 tanh adapter 不是同一个算子，不能仅凭维度或 encoder digest 名称相似就宣称一致。

最小接线应明确原始媒体规范、预处理、基础 encoder 权重版本、输出 shape/dtype、缺失模态语义和真实 driver；若目标是端到端联合训练，还要保留编码器计算图、可更新参数、optimizer 状态和冷恢复格式。若仅训练 adapter，应准确保留这一较窄目标。初值也只有在对未来转移与收益构成充分状态时才支持 Markov/HJB 表达；现有 encoder 名称本身不能证明充分性。

## 2. 当前小模型确实输出四模态组合

build_tree_text_memory 410 行先调用四个 emission，生成完整 initial portfolio。随后每个动作修订一种模态，最多两次。每个终端保存四个 payload_ids；修改某一模态时，其余输出沿当前组合继承。固定物理树包含 76 个 payload、9 个 actor 节点、73 个叶，Hamilton 物理计数总和为 1024。不能把这个两次修订上限误写成“每个叶最多只有两种输出”。

emission 真实调用 model.head、codec.emit、codec.decode 和 codec.feedback。第一次实际输出的反馈进入 model.advance，改变下一步公共状态。文本采用独立且明确的 memory 路由：c 是本棵树刚计算的 initial 结果，文本 head 始终读 c，非文本 head 读当前 h；c 不是缓存的文本 payload，也不是新一次基础 encoder forward。tree_record 467 行把 Markov state 写成 persistent c plus current public h，actor 仍只读原 h。

当前联合质量为：

    joint(q_text,q_image,q_audio,q_video) = sum(q_m)/8 + min(q_m)/2

这是跨四模态的瓶颈型联合效用，而非四个独立分数的无条件相加。文本质量采用编辑距离，其他模态采用解码数值的归一化平方误差；fee(depth) 只在终端净收益扣一次。actual_ndu_assessment.snapshot 145–149 又独立对齐 joint、depth、fee 和 Q32 取整。

这些事实支持“已经有一个有限、实际四输出 portfolio 生成实验”。它们不证明图文语义一致、音画时序一致、开放域指令遵从，或任意长度生成的全局最优。要扩大目标，需要额外明确真实跨模态约束与评价数据，保留现有局部 codec 指标作可核对分量。

## 3. 研究 NDU 与 Rust NDU 的运算并不相同

actual_ndu_assessment.py 224–283 按真实公共 root key 和 continuation key 合并条件组。子组的权重先归一化求局部风险效用，组总质量再作为上一层权重；STOP 终端也在完整条件 law 中。对 implicit profile，局部算子是：

    mean = sum(p_i x_i)
    variance = sum(p_i (x_i-mean)^2)
    h(u) = 9u/8 + u^3/64
    u = h^{-1}(mean - variance/4)

inverse 177–198 用固定 80 位整数网格包围根。recursive_ndu_adjoint.local_value 65–140 提供 child、未归一化 weight、softmax logits 和 profile 参数导数；evaluate 167–229 累加 DAG 的所有使用路径，同时明确“同一观察 continuation 的等价性由 caller 负责”和“共享神经参数还需进一步 Jacobian contraction”。所以库里有伴随，不代表每个产品调用已把梯度接到全部权重。

固定 Rust hepta-ndu/src/recursive.rs 1–143 则明确是有限时域、标量、零噪声递归，执行 instant + discount×next 后投影；它不是上述条件方差与隐式三次逆。modality_portfolio.rs 的 MP1 owner 接收外部五个 ActionValue，核成本与状态后做可行动作 argmax；文件首部明确不解 Bellman、不执行模型内核。把 Python NDU 分数当作 MP1 ActionValue 的 producer 需要新增并绑定具体接口，不能用同名“recursive”作为数值一致证明。

建议新增有明确版本的 NduEvaluator/ActionValue producer，传递同一公共信息分组、叶 law、组质量、成本与模型身份，再经过原 owner 选择和实际输出确认。正常回归应覆盖相同历史的同一动作、零 reach、STOP、成本只扣一次、完整概率质量、组内及组质量的参数导数。继续保留旧标量接口的原用途与所有 admission/fence/UNKNOWN 边界。

## 4. MP1 支持联合交付协议，但还缺准确模型适配

MP1 并非完全没有多模态结构：它保存四 latent，支持四种 Refine 和一个 Emit，最终 confirm_emission 要求四个 output digest 与当前 joint digest。它管理的是交付状态与预算。confirm_refinement 254–277 还明确禁止一次单模态修订改变其他模态 latent。若后继算法要将四模态 latent 同时耦合更新，必须建立新的明确联合转移合同，不能直接移除此不变量。

研究树的“共享 h 更新”和 MP1 的“四个独立 latent，单次仅改一个”需要具体映射。可将公共生成状态、每模态最后输出、记忆 c、剩余预算分开表示，并固定每次动作允许改变哪些量。最终确认必须来自真正四 decoder 的输出，不应由四个预填 digest 替代执行。

这里还存在权重格式的明确差异：

| 路径 | 已实现的数值能力 | 与当前研究模型的差距 |
|---|---|---|
| neural_media_model.from_checkpoint，126–156 | 完整 827123 个 F32 参数、16 blocks、layout/finite/box4 校验、逐字回发一致 | 是研究 Python 模型的 loader |
| CellHead，134–241 | Q24 affine action logits/value/uncertainty | 不是四个媒体 decoder 和 44→32→16 flow |
| task_head_native，100–260 | 真正 gate/down/up/task F32 前向与 artifact 校验 | 结构、payload 和输出不同，保持 shadow/deny-all |
| cell_inference，54–153 | admission 后进入 model.execute_feature_view，绑定模型/特征/权重身份 | 需要此研究模型的具体 model port |
| runtime_prepared，52–155 | 调用模型、准备 journal tick、按 owner/frontier 提交 | ndu_snapshot_digest 是绑定元数据，不会自动计算研究 NDU；journal checkpoint 也不自动成为 F32 权重 checkpoint |

因此应为当前模型建立单独的 artifact/layout/weights binding 和后端适配，再验证“原输入→encoder→同一完整 checkpoint→真实四头→NDU→owner→输出确认→冷恢复”。本附录没有将现有容量上限、访问控制或影子边界改成可绕过条件。

## 5. 当前恢复算法不能被当作已完成 NDU 训练

current coordinator 1475–1483 先完整加载 anchor，再对全部 16 个参数 blocks 开启 autograd，包含 loader 原先冻结的 115 个 policy 参数。它同时明确四个 protected blocks 只求导、不实际更新。不能沿用旧 from_checkpoint 的默认 freeze 就断言本轮 policy 没有 VJP。

1495–1544 收集 fresh 48 个 VJP，构造固定一次 LP 的方向；1546–1587 冻结三个完整 F32 endpoint，重新加载并逐个构建实际树、计分、检查 quality 与结构。代理模型通过不能替代实际 endpoint；实际 checkpoint 不变性也单独检查。这是实质方法实现，不是只对旧候选重新包装分数。

但是 INPUT.selection 明确 target=original_kappa、NDU_used_for_restoration_selection=false、heldout_or_NDU_used_for_ranking=false，objective arms=0。该阶段解决的是原 κ 下的可行性恢复。ROOT 当前报告的 17 个未满足 κ 与 thetaF=null 必须保留。后续需先得到真正可行点，再按预声明同预算比较 mean/NDU 目标；没有可行点不能将部分恢复写成 optimal portfolio choice。

尤其 actual_ndu_assessment.recursive 283 行明确 old_fixed_catalog_global_upper_applies=false。全权重改动会改变实际输出、质量和公共分区，先前固定 catalog 的上界不能直接用于当前模型的全局最优证明。成功执行有限 LP 或有限网格也不等于证明整个共享网络参数类最优。

## 6. 两个必须保留的数学与数值边界

第一，当前 phi 直接是净回报的 Q32 值，不是加一除二后的移位值。snapshot 150–154 对 reward 或 phi 不在 [0,1] 的叶记录 domain failure，recursive 225–229 返回 unavailable，不剪裁、不做部分平均。若未来要容纳负成本净回报，应采用独立且明确的有符号效用合同；不能静默移位或截断后继续称为同一递归 NDU。

第二，当前实际树最多两次修订，是有限时域离散控制。把它扩展为连续时间 Merton 类问题，还需要步长缩放、jump/STOP hazard、状态充分性、稳定性与误差合同；共享网络参数也不具有逐节点独立选择的 rectangular 结构。连续时间理论可指导实现，但不能回填成本轮产品已运行的能力。

HIA 的合理位置是为明确的小算子、单位、资源、停止/跳跃和梯度接口提供可核验执行合同。这个附录没有新读取当前 HIA live catalog，也没有据语言存在宣称 F32 encoder、全部 decoder 与反向传播已获 native 支持；原 HIA 静态映射及 UNKNOWN 操作应继续以各自固定证据为准。

## 7. 可执行的接线顺序与验收含义

建议 ROOT 将后续工作按实际消费接口排序：

1. 保留当前实际模型与原 κ；先完成当前可行性恢复和独立真实输出验收。未满足的条件继续显示为未满足。
2. 冻结 raw-input/encoder/embedding/adapter 的精确接口，再决定基础编码器只推理还是参加联合训练。对两个目标使用不同的参数与 checkpoint 范围声明。
3. 为当前架构实现具体 cell model adapter 和完整权重 loader，保留 owner、resource、fence 与 UNKNOWN 语义；以正常前向和冷恢复对齐研究路径。
4. 接入真正的递归 NduEvaluator/ActionValue producer，让 MP1 或显式新版本 owner 消费同一生成状态与成本 law，再确认四输出交付。
5. 在上述闭环上比较 mean 与 NDU 训练，并扩展跨模态质量、时域和未见数据验收；将有限类证据与全参数最优问题分别报告。

以上是普通功能与数值一致性计划，不是放松资格条件、重放未知任务或跳过原门。B43 附带的 SQLite cleanup 及文档修正仍是独立最小提案；它们不会自动完成本节模型接线。本轮项目执行、测试、H 调用和 ref 写入均为零。

## 8. 关键不可变来源

- 研究 INPUT：7f805d59a8dd4bfe1198d05fb5f59de3b9d96800。
- 模型：281650ab9c84f747bf87d44b771c5837e12ae51b；树：ae8ae423f7811f6b896e9da2039fe07a426b9b0f。
- bank consumer：97481871a5e3907985dc8bc9cbfa88364450a4d8；codec：1e6ede5207f0a41ab642e5d551460e025e1b5f97。
- 当前 coordinator：c9fc25b68862716430dbc495baef5af68bf64608；实际 NDU：496220f29ebef58f818ae9a0331ce38c8f664295；伴随：12d44ff17840810bf24348e1d89343cb5563cf9f。
- SharedEncoder：de693d7e60bbee25ce132f63c6c93d643e65f5a7；population consumer：f8ccc8057eb200f8be88d5607e53005ccb2312cd；stem：624e4fcbd86d3d0b6604015db547d0a416b3afa9。
- CellHead：43e2259fd71a000c953cad69b85f024e506de1e3；task-head native：de86c6716dc495f257f16b3f17fea66d13f7b232；cell inference：6a3eca4f35dfe570c514836b5faf94dbc6fb665a。
- runtime prepared：108f8ba75c2ed18ff796aac36a2448db46676bec；Rust scalar recursive：e471d92e69c160f9f5c82727e1ce6b7a1be0ed2d；MP1：a2413234dc0a53a63b200120699e0f002a4ae126。

所有上述来源均正常全文 fetch 并核完整字节身份；语义阅读仅按本附录的明确范围，不把“取到了整个 blob”当“读完了整个模块”。b43goal017 截断显示保留为零信用，018/019 分别完整补齐 1–80 和 81–162。原固定 50 文件的 111 完整段与 4 拒绝段记录保持不变。
