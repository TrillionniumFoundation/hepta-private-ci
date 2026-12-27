# B2 V4 实际采用与第二代消费：限定静态审阅

## 结论与本次边界

本次沿已冻结 V4 的 generation_optimizer → selection_coordinator → chain_bridge / StudyChain → retained state → generation 2 逐段核对，没有发现确定的新接线阻断。V4 的当前代 V{generation}[0] 会进入普通 next_use / owned_chunk，后续没有要求它属于 T2 的断言；原 ledger 的 V1∪V2 ID 白名单与 operation / receipt 去重保持。此结论不增加一次资格或正式研究准入门。

这是条件通路审阅，不是一次已观测 ACCEPT。当前唯一正式任务由根代理控制，job 为 1a2a6aec3fa-d253-18d85；本审阅未派发、监控或改动该任务。研究账本的 ACCEPT、实际参数 owner 读回与普通 committed Reader 消费应分别报告，不能合称新的生产 Final-use / effect 授权。

读取范围为 21 份 V4 Python 生产/原参考源码与 4 份实际 A2 原 Rust 源，全部完整文本已读。21 份与 V4 manifest 匹配；4 份 Rust 来自原 V9 冻结目录，但逐份 bytes / SHA 与当前 B2 source manifest 相同。当前 A2 的 512 MiB contract 差异没有被旧路径替代。全部路径、bytes、SHA 与符号位置见同目录 ACCEPTANCE_PATH_SOURCE_PINS_V4.json。

V4 source manifest：bd02fc7f6d35c0682084cd510229203647a80009599542f649aa245be4db08e7。
当前 A2 source manifest：636b7b3f36ac77abe2d48b1f4a29308dc2fdca12fc874599d8e87b68301089f1。

本次 0 科学模块导入、0 case、0 Reader / native / 模型、0 正式 E 内容读取、0 源码/GO/ref 改动。报告中的数字和路径都是固定源码条件，不是本次实际运行结果。

## 1. 候选必须来自原父状态与固定轨迹

generation_optimizer._parent_from_costed_original 重新走 original_invocation，并显传 session.config 的 capacity context。它核同 unit / arm / seed / generation / profile、合法的 owned_chunk 或 owner_head_readback、原 validation_parent / next_use 阶段以及完整 head bytes。原 cost row 必须已经存在于 session.records，状态为 COMPLETE，phase ID 与实际 invocation 相同；一个外部自报 theta 或只有 PASS 的对象不能替代它。

_prepare 与 training_binding 要求第一代完整原 T1、第二代完整原 G2 的 256 条顺序以及原 schedule。这个 T1 / G2 角色断言只属于 train 路径，既不要求 next_use 属于 T2，也不拦截第二代的 owner-only reload。

immutable_heads 将 parent、training role、whole-file pin、schedule、unit / generation 与固定步数绑在 create-only slot。每一步读取真实方法返回，检查来源、步序及完整前一 head；finish_candidate 只接受完整固定轨迹的最后一个 head，不选择轨迹中最好点。六个更新臂的固定循环和 frozen 无候选逻辑均未修改。

head_artifacts 分开核完整 JSON bytes / SHA、numeric49 LE SHA、固定 Q/K 的 qk24 SHA、原六个编码摘要和逻辑 cell ID。head JSON 没有 scope / learning_generation 字段。只有 25 个 V / local / bias 数值可改变；Q/K 与编码、任务形状保持原条件。这些摘要分别有实际来源，不能彼此替代。

## 2. 独立选择材料与真实 next-use

selection_facts.evaluate 和 chain_bridge.evaluation 按 Vg 的原完整顺序收集所有 ≤64 窗口 chunk；先有原实际预测，之后才由 curator 提供标签给独立 exact_metrics。整个评价只用同一个实际 head，不能省略一部分窗口、混入其它 unit 或用 next-use 单窗替代独立验证收益。

selection_coordinator.generation 的 numeric_gate 先用原冻结阈值对完整父/候选指标作判断。NUMERIC_REJECT 不发候选 next-use，最终保留父状态；frozen 不构造候选，走 NO_UPDATE。

只有 NUMERIC_ADMISSIBLE 才以 candidate_rows[-1] 的实际 owner selection 发新的 ordinary committed use。V4 唯一源码替换为：

    probe = curator.rows("V" + str(generation))[0]

这个选择是预先确定的当前代验证集合首窗。它只验证所选参数能继续真实使用，不增加一个独立效用样本，也不把先前验证结果复用成下一次 execution receipt。

invocations.assemble 将它编码为 stage=next_use、slot=selected_next_use、ordinal=1、mode=owned_chunk。T1 / G2 的 train 角色检查不进入此分支。raw_projection 继续验证原 invocation、shared profile、原模型/参数 bytes、当前资格的 source/binary/q pin、CURRENT 两次观测、全部 committed checkpoint、journal/witness、真实 axis0 与实际 score 一致；没有 caller-PASS 快捷入口。

## 3. ID、操作与 receipt 的去重条件

固定 operation 编码包括 arm、seed、learning generation、stage、slot 与 ordinal：

    a2.a{arm-index}.s{seed-index}.g{generation}.{stage-code}.{slot-code}.{ordinal:03d}

候选验证是 vc.c.NNN，采用消费是 nu.sn.001；下一代父读回是 g2.nu.pl.000，下一代父验证是 g2.vp.p.NNN。它们由真实调用处分别 create-only 创建，窗口 ID 再次出现不等于复用原 operation。

chain_records.next_use 要求恰好一个预测，ID 属于原 V1∪V2；V4 选择的 Vg[0] 满足该固定域条件。fresh_claims 同时拒绝同一提交内和整个研究账本已用过的 operation 与原 receipt SHA。它并不禁止合法集合内的窗口在新的实际调用中再次使用。

第二代零 Reader 的 owner readback 也有实际 RESULT，不是固定常量回执：A2 Ledger::finish 包含原起止/CPU 计量、实际 head identity 与读入/解码字段。源码没有导致每次零调用回执必然相同的常量构造；真正的 receipt SHA 与 operation 新鲜性仍须实际原件通过原门，静态审阅不预言哈希值。

## 4. 单次研究账本提交与 retained state

chain_bridge.close_success 再次计算原 numeric gate，并要求 parent_evaluation 对应账本当前 head。非 frozen 的 ACCEPT 必须同时有 candidate head、真实 next_use 的同 unit / generation / phase / slot / owned_chunk、恰好一窗及原完整参数身份。StudyChain.close_generation 还要求 numeric49 确实改变、Q/K 与固定 profile 不变、代际顺序正确、完整 V 证据与全部 fresh claims 成立。

selection_coordinator 先 deepcopy 纯离线研究账本做 preview，保存 READY_RECORD，并完成这一步的 host 成本结算。它随后核原 events digest 未变，对同一个真实 StudyChain 调用 close_generation 一次，并要求真实 event 与 preview 相同。这里复制的是无生产权限的研究记录，不是参数 owner 或 effect 权威。

提交后立即核账本实际 heads[-1] 等于 selected_retained.canonical_head，再保存闭合记录。ACCEPT 的 selected_retained 来自新的真实 next-use 返回：完整 SELECTED_HEAD bytes 和其实际 owner selection；REJECT / NO_UPDATE 则保留本代实际 parent validation 的完整 bytes 与 owner selection。

committed=True 之后的 WorkFailure 直接传播；代码不再 close、不把已发出的 ACCEPT 改写为拒绝，也不偷偷再试。若提交前失败，原 failure projection 与成本保留，返回 FAILED_OR_UNKNOWN。因而“链已提交”与“随后完整留存成功”仍需分别核原件，不能用一个 CLOSED 标签替代全部事实。

## 5. 第二代确实读取上一代保留的原 owner bytes

study_driver.selections 只在第一代返回 CLOSED 时进入第二代；否则为第二代写未启动结局，不调用优化器。CLOSED 包含 ACCEPT、REJECT、NO_UPDATE 三种合法选择结局，报告必须从实际事件区分，不能把所有 CLOSED 都算改进。

第二代 generation 开头要求 parent_state.selection 非空，先发 g2.nu.pl.000 的 owner_head_readback：windows=[]，预期完整 JSON SHA 等于上一代保留 head。随后读取 ORIGINAL_OWNER_READBACK.json 与真实 SELECTED_HEAD.bytes，经 copy_original_readback 核 reader_calls=0、native_calls=0、CURRENT before==after、完整 SHA / 长度并原字节复制；没有重新序列化“等价” JSON。

实际 A2 publication::read_original_head 按原 selection 的 owner_root、scope、完整 CURRENT、三个原 manifest、profile 与 unit 打开现有 ArtifactOwnerCurrentReader。它核原 CURRENT 精确匹配，不退到 latest；核所有原 manifest 的完整 registry projection 与 eligibility；按原 head digest/长度读取原 payload，再采样 CURRENT 并要求前后一致。它不打开新的 writer owner，也不以重建 owner 伪装历史权威。

该真实入口没有把原 learning_generation 硬要求为新 generation 2；跨代合法的原件读取由 same-unit / same-profile / original-scope / original-CURRENT 绑定。Cell runtime generation=1 和研究 learning generation=1/2 是不同字段，没有被互换。

原 bytes 经实际 JSON decoder 保留为第二代 head，随后用 V2 做完整父验证，训练用 G2。优化器再核 parent_a2 的原读回已计入实际 cost，整条原父身份才进入第二代候选。因此这里不存在 V4 修复之后又被 T2 阶段断言必然拒绝的分支。

## 6. 原预算和失败边界随采用通路保留

两代共用同一 UnitSession / unit envelope；进入第二代不刷新 1200 s。EnvelopeBook.begin 以已用 gross 加已知共享科学份额计算剩余，分母仍为 56，向上取整分摊；最终整数条件仍是：

    56 * unit_gross_ns + shared_science_ns <= 56 * 1200 * 10^9

session.a2 使用原 deadline 减当前样本的剩余区间；原 input、caller clock、phase BEGIN、context 与 ledger 保留相同剩余期限。phase_finalize 验原 operation、generation、stage、reservation、clock / boot / namespace 和同 session deadline，再结算。先持久化 BEGIN / reservation，投影或观测失败不会把已开始工作记为 0；UNKNOWN / inflight 阻止后续 admission。

采用 next-use 的一窗与第二代 0 Reader reload 仍有实际 wall/CPU/I/O/留存开销，由原 phase 和 gross 记录，不能因 Reader=0 免除费用。512 MiB 的整个累计 unit 目录门在 Python 与已资格 A2 binary 同时生效。固定训练调用预算、两代完整路径以及原 72 h owner lease 不因采用而扩展。

phase、A2 内部 timing、unit gross 是嵌套量。汇总科学成本只能使用原合同规定的非重复 envelope 加 shared；不能把这些嵌套时间全部相加。末端 instrumentation 与历史未知继续分列。是否实际在期限/容量内完成仍由原运行终态判断。

## 7. 实际结果还必须证明的事实与可报告范围

只有未来原件才能说明：严格数值门是否允许某个候选；真实 CURRENT、lease 与 owner readback 是否通过；新 operation / receipt 是否齐全；链 event 是否实际提交且留存；第二代是否真的使用上一代完整 bytes；是否无 UNKNOWN、56 个完整单元 / 112 个合法代际终态和最终预算均成立；以及 E 是否在原112门之后只解封一次、三槽均使用各自真实状态。这些都没有由本静审替代。

七臂是 frozen、hia_local、reverse_mode、box_lsq、two_sided、last_row、shuffled_credit 七种预先固定的参数改进方法，不是七类细胞。最强可支持结论是固定特征族中、原 Reader 与完整实测成本可核后的有限方法比较。reverse_mode 的 affine surrogate AD、BVLS 的连续 box ridge 后唯一格点投影和 HIA eligibility 各有原适用范围；它们不自动成为完整网络导数或离散全局最优。

两代真实 ACCEPT + next-use 可以证明预定规则产生的数值候选被连续采用。它不证明优化器自行改进、时序表示被学习、未来世界预测或一般 RSI；本轮规则、阈值、候选名册并不进化。当前代验证首窗的 next-use 不单列为独立收益。

本报告只修复结果解释与指出条件链，V4 源码保持已冻结字节，不要求额外案例或运行。
