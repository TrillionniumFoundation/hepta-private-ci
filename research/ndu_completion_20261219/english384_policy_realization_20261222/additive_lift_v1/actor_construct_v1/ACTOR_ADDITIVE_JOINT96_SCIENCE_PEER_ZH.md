# joint96 加性 actor 构造：七个新增模块的独立源级审阅

## 1. 结论与范围

本限定审阅未发现新的、确定会使正常完成结果不可信的数学或原接口接合缺陷。源码确实把实际存储的 F64 master 作为残差、缩放和量化误差的对象；没有仅验证理想的 αW 后就把它当作实际导出权重。实际感知机收敛、三个数值 Gram 准入、公共尺度可用以及全部240行 Reader 匹配仍然未知。本报告不是编译、运行、可分性、原生 Cell、NDU 重算或自动采用的通过记录。

本次只完整获取已授权的一个 immutable blob；未增加 Git 查询、修改 ref、执行 Python/V8 候选、编译、调用 H、fit、export、Reader、selector、模型或 flow。所有候选 actual 槽保持原来的 null。校验报告原字的 UTF-8/SHA 与阅读源码不是执行候选。

输入包：
- Git blob：cb908a7677b25223e9579304bdba45d0f5f09c03。
- 长度：790513 B。
- SHA256：a290a8459a86743ed3cf7a14d6022489f38b181ada5bd20075df37a672538c71。
- 28个 payload 合计685273 B，逐件长度及 SHA256 与包内声明一致。
- 父科学实际 normal commit：877feda3aeebb0769e93dce00d16da0eb722d29a。这里只沿冻结输入合同使用该来源；没有重新执行该实际。

语义重点是七个新增模块及其直接调用的原数学、导出、Reader、selector 定义；同时读了 CONTRACT、OBJECTIVE、NORMALIZATION、BUDGET、OUTPUTS 和 STATIC_REVIEW。Root 单独审阅 materializer、资源及完整发布来源；本报告不把28个 payload 的字节验收冒充28件全方位语义复核。

## 2. 七个新增源的精确身份

| 文件 | B | SHA256 |
|---|---:|---|
| source_v1/actor_entry.py | 16242 | 3c0d2cfeece404ffb29a05d2004c0db4c8486471e4eef86dd37cbebf55816c28 |
| source_v1/actor_gram.py | 5511 | 1f8998895d3e97bb264ff1eaa2419c5b6bbed79cf708e049c57c2ee3a09d15f0 |
| source_v1/actor_inputs.py | 7275 | 218f19262ca30b8543ea3bb086345b15df33768057987bd8da36e2d7bcaa3ab2 |
| source_v1/actor_io.py | 7767 | 264dc5eb9f884713a98afa4559521831a30de3df87547a0f3b91e46d599dd60c |
| source_v1/actor_potentials.py | 3110 | ad19a1756ab285a3c2ec26513c81c78e992653ccc3b11d44ea281199fe55a6e1 |
| source_v1/actor_reader.py | 6124 | 66fadc253e3c445684473d6001d0bd4ade86e257234d393c359042290d166c52 |
| source_v1/actor_scale.py | 3733 | a2aec1a23ad284f0136dd9cb790e829abaa0c08cd39ae41a23ac74db63813854 |

直接核对的原接口包括 english_pair_math.rnd/quantize/head、english_pair_fit.quantized_critic/critic_projections/critic_scores、english384_head_export.export_head、common_clock_reference.check_state/selected_action 及实际状态转移定义。原7个支持文件的身份来自本包；没有把作者意见或旧 qualification 代替本次源码推导。

## 3. 公开输入、字典和四列目标

actor_inputs.load_originals 只展开固定的5个逻辑件：图、共享策略、两个原 task HEAD 和原 OUTPUT_MANIFEST。25件原档案全部索引，但未展开的20件被明确标为未重算。物理档案及原辅助文件由入口按固定整件 pin 读入，末尾再完整读回核身份。

admit 将原240个 canonical_public_key=[800 Q24 words, legal4] 与图、共享表和固定 geometry 逐行相接。检查包含完整800坐标、合法菜单、目标槽、gid、公开键哈希、三类字典索引及控制组分区；还遍历所有 queried choice occurrence，确认每个相同公开键的目标相同。因此不能通过 audit gid、world 或训练行编号给同一公开状态部署不同动作。

左/右各48个字典项确实是完整384维向量，且不允许同一个向量被拆成两个训练 ID。第三矩阵是5个实际32维 control 行追加常数 Q；归一化后是控制向量与偏置1。合法 mask 用于菜单和目标约束，不另加模型坐标。若两个 mask 对应相同可用控制而目标冲突，现构造并不会借额外的 group ID 在推理时解决它；相应 Gram/残差或最终 Reader 门必须真实处理或失败。

world/history 的 true_p 表只恢复原 selector 的完整 state 校验。原图构造在 refine 完成时已同时更新 history 和 true_p，preference 服务随后只公开 p_hat，所以“一 world/history 一个 true_p”的接合没有错误地把 pre/post-preference 当成两个真 P。未来 P 条目不进入800输入、四列 logits 或比较。实际推理分数来自公开 x；没有把隐藏表当新增预测特征。

四个目标列固定为 emit、left、right、abstain 对应的槽0、1、2、3。原 root 槽0仍代表带原收费的 fixed-LR 后续程序，child 槽0仍按原状态含义执行 heads；导出角色中的字符串 emit 不会将它变成免费的立即输出，也没有将优化采样权重 q 当作输出动作。

## 4. 势更新和有限停止条件

actor_potentials.construct 的三个整数表均从零开始。每行只在合法非 target 槽中选当前最高竞争者，平局取最小槽。若目标间隔小于1，则对左、右、控制三个对应表项分别执行 target +1、competitor −1；其余项不动。这正是三块 one-hot 特征上针对该对动作的整数感知机更新。

上限4096 pass、100000 update 不依赖未验证的可分性。只有完整一轮零更新，且最后240行全部 margin≥1，才允许继续。即使某个上限处最后一次更新恰巧已修好全部行，代码仍可能保守拒绝，因为没有再完成零更新 pass；这不是假阳性，也不是不可行性证明。

源级计数与循环吻合：训练最多983040 row visits，另240最终验证；四列三项和最多7866240次二元加法；每次更新六个整数项，最多600000项增减。每个表项绝对值不超过更新总数。正常固定输入从全零有合法竞争者，至少产生一条 update intent；输入或时间失败仍可能发生在首条之前。

journal 在修改内存表前写 intent，256条批量 fsync；正常关闭时再次同步。written_intents、fsynced_intents 与实际 updates 是不同计数，源码没有将尚未应用或未同步的尾部当成已完成更新。未收敛、耗尽上限或中断保留 unknown/failed_candidate，不改目标、不删困难行、不自动再训练。

本构造要求 target3也严格超过其他合法槽，虽比原 selector 对3的某些 tie 情况更强，但只是充分生成路线。不能从本次受限路线失败推出原 tie-to-3 参数类无解。

## 5. 三个 Gram：F64 提案与实际 dyadic 后验门

actor_gram.fit_one 构造原 Q24 整数 Gram 分子与 Q²共同分母，保留完整精确表；实际 LU 接受 F64 Gram，按绝对值最大主元、最小索引定序换行。完整 LU 行互换包含此前 L 分量，RHS 使用同一排列，前代与后代四列相接。没有发现排列或四 RHS 错列。

左、右为48×384，控制为5×33，偏置坐标包含在后者。若实数矩阵满行秩，Xᵀ(XXᵀ)⁻¹T 的最小 Frobenius 范数陈述成立；实际数值提案本身不证明精确满秩或精确最小范数。固定 pivot 阈值只是一项数值准入/拒绝规则，源码和合同均保留此区别，不以数值拒绝断言数学奇异，也不添 ridge。

重要的是 L93–110 检查实际 columns 中每个 F64 值的 as_integer_ratio。设该列存储为 p/d，对每个原矩阵行验证

|Σ_j p_j x_ij − T_ia dQ| / (dQ) ≤ 1/64。

该分子使用真实返回、随后序列化成 master words 的权重，不是理想 LU 解、dual 残差或 normal-equation 残差。四列共404个插值输出都经此门：左右各192，控制20。

每个完整行动分数由三块相加，故其对整数势的误差≤3/64；target 与竞争者差的误差≤6/64。势 margin≥1 推出实际未缩放 F64 仿射 margin≥29/32。此证明不需把 Gram 数值求解误认为精确，也不将 small equation residual 冒作 predictor 正确。

固定算术计数也与三系统的循环一致：Gram 上三角乘项903663，LU 更新71470/除法2266，三系统四 RHS 三角乘项18128/解除法404，提案权重乘项148116，精确残差乘项148116。它们是新训练/参数构造工作，入口明确记一次势 fit 加三次 Gram，不写成0 fit。

dyadic 的4096位检查约束共同分母和系数分子本身；平方范数、交叉乘积可更宽。报告不能把它扩称所有中间运算≤4096位。本包实际是有界 binary64 系数和固定维数上的 Python 整数运算，未声称已经是 u64/u128/HIA 实现。

## 6. 公共缩放确实绑定实际存储 master

actor_scale.select_scale 在 k=0,…,63 中按序选择唯一第一个合格的2^-k。每个 math.ldexp 后的实际 F64 y，与原 F64 x 分别化为 n/d，并逐系数检查

yn · xd · 2^k = xn · yd。

此条件作用于全部4×801系数，所以接受时实际存储 y严格等于 x/2^k；不是依据普通浮点“应当只移动指数”的推测。下溢造成舍入或非零变零不能混过此门。原零值统一为+0不改变精确有理值。

实际缩放列随后逐列验证两侧 L2≤1/8、control L1≤1/2、|bias|≤1/8；原 quantized_critic 再检整数参数帽。各列没有独立选scale，bias也处于同一个公共正scale。因而实际接受的存储仿射分数保留未量化严格排序。

记录中的 ideal_affine_tick_numerators/denominators 虽沿用 ideal 字样，接受时分子 N与分母 d·2^k经过上述 exact_common_scale 接合，正是实际存储缩放 master 的精确仿射 tick；它不是另一个未验证的理想模型。不得在后续消费时脱离 chosen_exponent/exact_common_scale 把失败 attempt的这些量当已接受参数。

选择只依赖固定几何、clip和原量化帽；原 Reader 仅对首个合格尺度运行一次。若最终整数动作不匹配，不会自动尝试后续尺度。这是固定候选，不是根据240行成功率反复调scale。

## 7. 系数量化、bias 和三次 RNE

令Q=2^24、x为原800个整数坐标。相对于实际存储仿射 master 的 tick，四列分别有保守误差

E_i = Σ_j |x_ij|/(2Q) + 2 ≤ 402。

前项是800个权重各半 tick量化误差乘原归一化输入；后项包括 bias量化半 tick及两侧head、控制合成共三次RNE的1.5 tick。此处比较的是clip之前的 normalized Q24 score。原最终返回再乘16384转换为带utility_scale64的Q32；不能把402误写成该最终返回单位的402。

原 head 在单行、query=key=0、value=local且bias0时，重复的value/local投影相同，relation精确返回该值，二者平均精确；它的数值误差只相当于该侧一次点积 RNE。原整数L1≤3Q确保±8Q的中间clip不激活。原循环仍真的执行四类投影，不能把数学简化当作省掉实际计数。

control 部分沿原 critic_scores 保持

RNE((BQ + Σ_j W_j x_j)/Q)。

bias 在第三次RNE的分子内，没有错误地改为 B+RNE(ΣW_jx_j/Q)。对 ties-to-even，一般不能无条件把整数偏置移到舍入外；本候选没有做该变换。左右typed head偏置固定+0，唯一真实偏置来自控制33维提升的最后一项，没有二次加bias。

缩放门

2Q|N_ia| ≤ (Q²/8−Σ|x_ij|−4Q) · d_a·2^k

精确等价于实际 master 绝对 tick + E_i≤Q/16。故在正确原量化/Reader下最终clip不应激活。read_all仍对实际返回值独立核clip计数0及每行动误差不等式，不只依赖前面的推导。

此误差界只控制分数差异，不单独保证量化后严格排序。源码保留最终240个真实 selector 结果的逐行验证；公共缩放过小造成tie或不匹配会如实失败。没有把29/32的未缩放间隔直接冒成缩放后原生间隔。

## 8. 八个真实导出与240次原 Python Reader/selector

每个4动作×2侧的 MASTER取实际选中列的对应384段，沿原export_head；role为critic-{action}-{side}，bias=+0，六项encoder identity来自已核左右task HEAD且两侧全等。provenance六项指向本次输入、freeze、构造结果、objective、normalization及实际runtime-before，而不是借旧200步fit的来源。

源码先保存并完整读回 MASTER、HEAD、EXPORT。随后解析刚返回的实际 HEAD bytes，验证value==原量化结果、local==value、query==key==0、bias==0；将这些实际 value_q24回装模型再调用 Reader。没有以未导出的浮点、理想整数权重或mock callback代替这8件导出。

240行每行8个head，实际数学预算为1920 head attempts/returns、2949120 projection乘项、1920 attention pairs、30720 control乘项、960 control returns。每行用原 selected_action；恢复原state只用于合法性/账本校验，不触发transition。末计数要求240 selectors、0flow、0transition，且unique legal max时选该槽，否则3，与原定义相同。

普通target mismatch不会提前截断后续行。所有四列分数、projection、ties、目标和选中槽、精确margin、clip和dyadic误差都记录在完成行。最终匹配门是 matches==240。四列是排名logits，不被声称已校准 teacher Q/NDU；utility_scale64只是原正数单位转换，不是新目标数值除以64。

这里调用的是已封Python整数参考和原exporter，不是Rust/Cell live。8个HEAD不等于8个独立训练，也不构成原生部署资格。CONSTRUCTION_RESULT中的actual_native_reader_result仍为null，与该边界一致。

## 9. 主控、失败前缀和现有验收语义

入口依次完整准入原数据、一次势训练、三个Gram、一次公共scale选择、八组导出及一次240行Reader；没有调用旧fit_matrix/critic_fit/task_fit、encoder、teacher、DP、flow或actor rollout。源与原物理输入的末读及runtime same在完成判定之前，异常只保留负结果，不自动修正数据或扩大预算。

Budget对原 runtime.snapshot 所需的 open/close/tick/bump/read 接口兼容。runtime单件32MiB读帽不被输出MAX_FILE16MiB误套；Budget.read采用调用者的cap，输出save才使用MAX_FILE。运行前导入全部直接模块，snapshot对实际解释器/stdlib/映射文件另作观察，不复用旧数值epoch当本机actual。

正常成功的38成员前缀加RESULT和MF共40文件，与entry、OUTPUTS和合同相接。出口仍要求Root接受H退出、完整双流及所有实际文件；若最后一次输出/close/deadline失败，较早保存的内部complete不保证H成功。

失败计数要按源码字段解释：export returns在原export_head返回后增加，persisted_triplets在三件持久化并核对后增加；二者不能互换。Reader内部若在当前行全部字段追加之前出现输入/状态异常，arithmetic计数可已包含部分真实返回，而rows只含已保存的完整行；不能据rows长度否认已发生的算术，也不能补造未保存当前行。合同现有“完整前缀”表述与此相容，不需要因此添加新候选/新门。

本次依然需要实际结果回答：势是否在固定帽内收敛；三个数值系统和实际dyadic残差是否全部通过；k0…63是否存在可接受共同尺度；导出与240行是否匹配；原runtime和完整收尾是否通过。源码没有预填这些成功。

## 10. 结果可支持什么

若既有全部正常门最终通过，则在这一个冻结公共键域和原菜单上，部署的实际Q24系数经原PythonReader/selector选择与已接受共享表一致。结合保持任务、budget、clock、P、服务费用和assessment的score-erasure操作状态对应，可以复用该固定参考图的同策略路径论证；不要求raw query数值与旧teacher相同。

这不是新的图/NDU或两风险计算，也不建立外部输入泛化、真实wall-time/能耗等同、任意共享actor类可分性或总体最优性。新势训练、三Gram、导出和所有验证的成本已作为本次离线构造单列，不能因为未来选择槽一致就抹除。真实部署若改变query费用、可见历史或内核，需适用其实际合同，不能从当前静态审阅自动继承。

本审阅未要求改动冻结包；也未将任何尚未执行事项写成已通过。若Root继续原固定候选，应按原完整输出解释成功或失败，无需为本审阅另添合成资格或重跑既有实验。
