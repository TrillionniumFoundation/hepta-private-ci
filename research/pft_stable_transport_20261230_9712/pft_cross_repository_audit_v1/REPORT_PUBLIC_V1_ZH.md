# PFT、实际权重执行与 Cell 接口：固定版本跨仓库审计

## 结论与审阅范围

已存在真实模型和 F32 执行路径，也已存在成功与失败都保留的有限编辑结果。当前最直接的实现缺口是把已有模型 Provider、完整词表输出、hidden-only 路由与生产 Cell 的版本/租约/恢复合同接起来。不能把这个缺口描述成“所有真实后端均不存在”，也不能用研究资格或已暴露点上的成功替代生产采用和未见输入质量。[S06] [S07] [S08][S14] [S15] [S16] [S17] [S18] [S19][S25] [S26] [S27] [S28][S33] [S34] [S35] [S36]

本次先列出可访问组织仓库，再固定各 ref。完整路径库存与全文语义阅读严格分开：下表所列主分支是完整 Git 路径树；研究分支只清点指定 PFT 子树。全文读取 34 件公开正文/源码/保存结果，另定点读取 2 个 HeptaTorch 大模块。完整来源、SHA256、Git blob、读取范围见 READ_IDENTITIES_PUBLIC_V1.json。路径数不等于检查数；结果报告的历史实际值不是本次重跑所得。

| 仓库/范围 | ref | 固定 commit | 路径 entries / blobs | 筛选相关 blobs | 全文 / 定点 |
|---|---|---|---:|---:|---:|
| Hepta | main | 7c26bf8cd6aa828defca7fdcecd9f8422925d5fc | 8028 / 7460 | 797 | 2 / 0 |
| hepta-private-ci | main | 6e093a56d1c6c2daa9f5300a8c65804cd3ad8310 | 62640 / 53707 | 4981 | 13 / 0 |
| Trillionnium-Chain | main | 660e56ddb933c9a30740599d86ea932d07dc6f5e | 46409 / 41872 | 48 | 3 / 0 |
| HeptaKernel | main | 3b588d19af66c48e1cb041f41afbed40c9f04fcd | 34558 / 30933 | 5 | 1 / 0 |
| hepta-runtime | main | 9524d53c1e885dc73cfe247a4ec5753f4298582a | 14038 / 12519 | 105 | 7 / 0 |
| HeptaTorch | main | 392fa40853feb160976d5d84d70239042cf256c8 | 268486 / 236152 | 117 | 4 / 2 |
| hepta-private-ci（PFT 子树） | 研究分支补充 | 8e8258f4b51a0783328c366be0834b7376a0ec0c | 4534 / 3812 | 3812 | 4 / 0 |

“相关”是 RELEVANT_PATHS_PUBLIC_V1.json 中公开的字面路径过滤，不表示这些文件全部读过。所有固定树均收齐且无剩余截断或 pending 子树；16 次递归读取失败按非递归子树展开恢复（其中只有公开失败进入公开索引）。早期 checkpoint 保留原状态，最终公开库存以 INVENTORY_INDEX_PUBLIC_V1.json、401 个补齐的顶层路径和分片并集为准。大文件内容未下载；模型/数组未读取。

公开主分支固定在 hepta-private-ci 6e093a56…；研究分支固定在 research/pft-joint-transport-20261229-9712 的 8e8258f4…，仅完整列举 research/pft_stable_transport_20261230_9712。后者的编辑、gate 和 rank128 结果不能写成已合入 main。Root 后续报告 b75a2d07…/tree80af4dc8… 的 35 文件增量保留为审计后边界，本次不继承该增量的全文覆盖，也没有执行部署。

## 1. 真实 F32 后端已经存在，接口限制各不相同

### Runtime 的可复用路径

workers/weight/weight_runtime/providers.py 中 TorchProvider 是真实 CPU torch.nn.Module Provider；它加载参数、建立别名映射并调用模型。temporary_patch 在进入时复制并写入替换值，finally 写回原值；它不是只有 cfg(test) 的数值替身。load_sequential 支持声明式 Linear、LayerNorm 等有限模型，LayaProvider 提供实际编码器/分类器路径。qwen.py 的 QwenProvider 调用真实模型，use_cache=False，取 last-nonpadding-token 的完整 next_token_logits。源码明确不实现文本生成和完整 benchmark。[S14][S15]

这说明可从真实 Provider 继续做固定 Pythia 接线；尚不能说当前已审接口具有 Pythia/50304 完整词表的 Cell 合同。temporary_patch 的恢复代码也不等于已核完整状态逐位恢复、并发读者固定版本或生产 CAS。Laya 的 effective scorer/LoRA 目标、Qwen 的 BF16/alias 条件与本研究 untied F32 lm_head 并非同一模型语义。

Runtime 的 Rust native linear 更具体：src/mcp/weight_forward.rs 第 16–19、72–78、132–183 行限制两个维度均不超过 4096、权重不超过 1,048,576、输出值不超过 16,384，并以 F32 顺序累加乘积。50304×128 词表头超过现有尺寸与权重门；不得把失败改叫已支持，也不应静默提高旧限制。原同 FD 全文件身份核验、有限数组验证及 bounded owner 可复用为新版本的基础。[S06]

NATIVE_ARTIFACTS 的不可变 checkpoint patch/restore 是文件对象层；RUST_OWNER 的租约、durable intent、原 request 只读恢复是执行生命周期层。二者都值得直接复用，但不可把 artifact 恢复直接当作驻留模型恢复，或把相同文件 SHA 当作质量 Outcome。[S04][S05]

### Hepta 与 HeptaTorch 的差别

已全文读取的通用 HIA scalar opcode catalog 没有 FP32/F64 标量运算；因此现有 raw-bit gate 的整数准入不能自动证明浮点 head。这个事实不应扩大为“整个 HeptaTorch 没有 F32”。[S10]

HeptaTorch current110 的 client14 已有真实 HIA tensor 路径：linear 调用 native command 15，softmax/LayerNorm 也映射到具体 native 操作。_native.py 绑定实际 executable 的身份，串行化 owner，保留 unknown/no-retry；其请求/回复 MAX_BODY_BYTES 为 1 MiB。完整 50304×128 F32 头权重约 25.76 MB，不能通过一次现有 tensor literal 请求直接送入；完整单行 logits 约 201 KB 则是另一项尺寸问题。需要明确的已验证权重存储/分块载入和形状合同，不能从函数名称推出整个模型可运行。[S16] [S17] [S18] [S19]

current110 文档记录了 110 份普通源码、64 个独立对象和两次同 SHA 的完整 build/link。新 image 的成功构建与 machine proof 是实际进度；针对新 image 的 API、numerical、copy/fixed-source 资格仍需分别绑定。旧 canonical image 的 16,365 检查、旧 R46 当前状态不能迁移到新 image，也不能反过来否认新 build。此轮没有全文阅读约 33 MB 的全部 kernel，也未进行任何 Pythia/HIA forward。[S12][S13][S16][S17]

## 2. Cell owner 有生产合同，但旧 head 不是词表 head

CellHeadV1 位于普通 Rust 模块，不应误标为仅测试代码；它使用 signed Q24/i128 整数运算，action_width 上限 16，input_width 上限 4096。其 head_digest、encoder_digest、generation 与参数形状共同约束的是这一模型类型。NeuronFeatureRequestV1 的 feature_vector_q24 和 drive/prediction 输出不是 F32 hidden 与 50304 logits 的可替换别名。[S07][S08]

cell_inference.rs 已实现先 durable admission 后 dispatch、重新核对租约/原截止时间、未知终态只恢复原 request，不允许推定“没有计算”再派发。应保留这些语义，给新 F32 field bundle 一个真正独立的版本化 input/output 类型，而不是把 logits 塞进已有 action 字段。[S08]

cell_parameter_bundle_owner.rs 的 publish 检查 expected current、幂等 operation、scope、successor 和完整 component；rollback 创建新的 successor generation 指向旧 immutable bundle。它是具体可用的发布合同。该文件本身的 records/receipts 状态不能单凭源码描述升级成跨主机持久 CAS 已验证；其 authority 保持 DENY_ALL。production_cas.rs 的 ArtifactCasOwner 是 content-addressed artifact 与 receipt 接口，与模型头并发 compare-and-swap 不是同一个“CAS”。[S25][S26]

下一接线必须覆盖从 body hidden、gate 选择、patch/head 读取到输出完成的同一代际租约；只在请求开始核一次 head，随后允许另一线程替换它，会使已经验证的整条场定义失效。失败恢复也必须保留原 durable 身份、部分成本和 pending，不应借格式适配重跑未知任务。这是从现有合同导出的具体集成要求，不是本次观察到的生产故障。

## 3. 有限真实编辑已完成；未见输入与任务效用仍是独立门

已全文读取公开研究分支四份原结果报告：

| 已保存对象 | 正面证据 | 同时必须保留的边界 |
|---|---|---|
| joint76 native88 | 88 forwards / 680 positions；12 个 teacher margin≥1；64 个已曝光保护点均通过原 1/5000 门；4 条递归含 EOS；76 参数完整恢复 | 固定 Pythia/软件/候选；不是全分布或历史权重识别。完整 child CPU 19.244355 s，不以 solver 片段代全成本 |
| 后续 retention64 | 完整 128 个父/候选 forward、1792 positions，完整词表原输出保留、父恢复 | 新输入严格门 0/64、argmax 63/64；KL 为报告中的近似统计。是 completed_negative，不许只摘 argmax 通过项 |
| 固定 gate native88 | hidden-only gate、一次 body forward，teacher/free 选 W1，64 点选 parent；12 margin、4 EOS、完整词表选择和全恢复通过 | 该 64 已曝光；0 路由不代表旧编辑能力，必须同时保留 teacher 选 W1 的成功。不是新 12-patch 场的 native 证据 |
| protection rank128 | 固定整数化 F32 矩阵的模数证书 E A=I，推出原实矩阵 rank128 | 只说明固定同一 head/body 下精确 ΔW Hᵀ=0 ⇒ ΔW=0；不推出 1/5000 容差、native 位值保持或全权重不可编辑 |

来源分别为 [S33] [S34] [S35] [S36]。本次只审保存报告和身份，没有再解数组、重算 certificate、调用模型或增加样本。两份正面 native 结果与 new64 的负结果可同时成立；有限训练/保护约束不自动延伸到新输入。Conditional 浮点误差上界未能保证，也不等于实际 native 失败；反之，某个固定 kernel 实测通过不替代全 kernel 证明。

公开 WSP v6 是另一项必须保留的负证据：Direct、HeadAdam、APG 在同一固定 hinge/ridge/ball 合同比较，TRAIN 有正项而 SELECT 未过，最终五家均回退父字节；没有新 TEST 世界或最终质量提升。Direct 使用解析梯度，不能笼统称“无导数”。v7 的已曝光世界只改 decoder offset，不是权重学习，选择集增量为零。应以完整 objective、split 和全 child 成本作比较。[S31][S32]

## 4. HCSN 已有真模型与 native 小步；真实观测和跨 owner 条件尚需接线

研究目录与实际摘要显示已知生成律下的 Phase-Type 模型、独立轨迹、完整观测、有限 native whole-step 调用，以及 Rust PhaseBeliefCell 生产模块。phase_belief_cell.rs 并非只在 cfg(test) 中实现；它固定 sensor/phase 形状、rate/emission、posterior/time 与 generation/runtime 身份。不能再把整个 HCSN 标成概念草案。[S09][S20] [S21] [S22][S27][S28]

其范围也很明确：known-law 直接系数赋值不是从现实文本/像素反推完整未知 LLM；重复 HIA 输出核验不增加统计独立轨迹数。212 个 whole-step 资格里有 179 个数值 case 和 33 个 ABI case，重复执行需计成本；Rust 的同进程 drop/reopen 不等于新的 OS 进程冷恢复。研究报告明确尚未由这些步骤完成独立跨 runtime 位级关系与全部 owner 准入。[S20] [S21] [S22][S27][S28]

同一 belief 的各证据片段需共同先验/时钟/上下文；物理参数分块与样本分片是不同的统计对象。缺失真实 observation encoder 或全域误差界时，不能把局部 symbolic/raw gate 的成功归为完整自主 Cell 学习闭环。

HeptaKernel 的 wait4-native-owned-host 文档已报告有限 host owner 执行与失败 guest 前缀，且明确不是完整 Linux/default runtime 替代。它可提供原请求收尾与成本语义参考，不是已验证 ML 模型 backend。[S30]

## 5. Chain 的 read-only join 是可用消费边界，不是学习采用授权

Chain 的两个 Cell 文档与 cell_learning_local_use_join.py 确实把旧 checkpoint/选中 bundle/完整来源对象连成 completed-use receipt，并区分 Adopt/Defer/Retain 与 NoUpdate。reader 对记录的一致性核验有实际实现。[S23][S24][S29]

当前公开合同仍明确 DENY_ALL、NOT_EXPORTED、HOLD_NO_GO；它不授予真实模型质量、训练完成、物理部署、独立控制方采用或低成本 Outcome。普通来源/签名验证的边界也应独立记录，不能把 reader 的结构接受当作源头真实性或所有链共识已通过。本次未分析任何密码学保护的攻击、复杂性或数学安全基础。

## 6. 五个优先可闭合接口

| 具体接口 | 可直接复用的代码 | 下一份有区分力的证据/门 | 目前不能声称 |
|---|---|---|---|
| 固定 Pythia F32 Provider 与完整词表输出 | TorchProvider / QwenProvider 的真实模型入口、raw sidecar、模型/软件身份 | 独立版本的固定 checkpoint/tokenizer/body/untied head/50304 shape 合同；真实 parent/candidate 原 logits 与 hidden、完整恢复及总成本 | 旧 Q24 action16 或 Rust linear4096 已经兼容 |
| 同 generation 的 body→gate→head 请求 | cell_inference durable admission/recovery，bundle publish/successor | 一个原请求内原模型、gate、patch、kernel、lease 连续一致；故障与 stale-generation 拒绝，不重派 unknown | 研究纯 schema 资格即真实跨主机采用 |
| 未用于设计输入上的质量/保持 | 现有完整 raw 保存与负结果方式 | 预冻结 finite/fresh 合同、完整词表与原阈值、全 objective；失败也收齐 | 现有 64 gate 未命中等于分布泛化 |
| HCSN 观测→belief→真实 consumer | 已有 PhaseBeliefCell/known-law/native-step | 具体真实 observation source、同 ancestor/clock、跨进程恢复与独立质量/成本 | 所有 encoder/域外误差已被直接系数赋值解决 |
| 完整 Outcome→采用→回滚 | bundle owner 与 Chain completed-use reader | 实际授权方、原始质量与成本、完整 bundle 身份和持久发布/回滚 receipt | DENY_ALL 的 read-only join 自动授予生产权限 |

这是当前代码与证据的差异清单；本报告不启动上述任务，不更改任何阈值、已有来源、权限或生产 receipt。

## 来源与保全

逐件固定链接、blob、SHA256 与实际读取范围列于 READ_IDENTITIES_PUBLIC_V1.json；本报告 [S01]…编号与该文件一致。INVENTORY_INDEX_PUBLIC_V1.json 记录完整路径树的固定 refs、分片身份、根条目补齐和读取失败历史。RELEVANT_PATHS_PUBLIC_V1.json 仅为词法筛选。所有新产物为未被分支引用的 Git tree；0 commit/ref，0 H/SSH/CI/model/scientific execution。私有论文、内部 ledger 与私有 repo 的分析只保存在独立 private hepta-papers 包中。

[S01]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e093a56d1c6c2daa9f5300a8c65804cd3ad8310/AGENTS.md
[S02]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/9524d53c1e885dc73cfe247a4ec5753f4298582a/README.md
[S03]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/9524d53c1e885dc73cfe247a4ec5753f4298582a/docs/weight-runtime/NATIVE_LINEAR.md
[S04]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/9524d53c1e885dc73cfe247a4ec5753f4298582a/docs/weight-runtime/NATIVE_ARTIFACTS.md
[S05]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/9524d53c1e885dc73cfe247a4ec5753f4298582a/docs/weight-runtime/RUST_OWNER.md
[S06]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/9524d53c1e885dc73cfe247a4ec5753f4298582a/src/mcp/weight_forward.rs
[S07]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e093a56d1c6c2daa9f5300a8c65804cd3ad8310/codex-rs/hepta-neuron/src/cell_head.rs
[S08]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e093a56d1c6c2daa9f5300a8c65804cd3ad8310/codex-rs/hepta-neuron/src/cell_inference.rs
[S09]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e093a56d1c6c2daa9f5300a8c65804cd3ad8310/research/hcsn/README_ZH.md
[S10]: https://github.com/TrillionniumFoundation/Hepta/blob/7c26bf8cd6aa828defca7fdcecd9f8422925d5fc/hepta/hia_opcodes.py
[S11]: https://github.com/TrillionniumFoundation/Hepta/blob/7c26bf8cd6aa828defca7fdcecd9f8422925d5fc/docs/CURRENT.md
[S12]: https://github.com/TrillionniumFoundation/HeptaTorch/blob/392fa40853feb160976d5d84d70239042cf256c8/docs/current-runtime.md
[S13]: https://github.com/TrillionniumFoundation/HeptaTorch/blob/392fa40853feb160976d5d84d70239042cf256c8/docs/current110-production-build.md
[S14]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/9524d53c1e885dc73cfe247a4ec5753f4298582a/workers/weight/weight_runtime/providers.py
[S15]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/9524d53c1e885dc73cfe247a4ec5753f4298582a/workers/weight/weight_runtime/qwen.py
[S16]: https://github.com/TrillionniumFoundation/HeptaTorch/blob/392fa40853feb160976d5d84d70239042cf256c8/runtime/current110/README.md
[S17]: https://github.com/TrillionniumFoundation/HeptaTorch/blob/392fa40853feb160976d5d84d70239042cf256c8/runtime/current110/client14/heptatorch/_native.py
[S18]: https://github.com/TrillionniumFoundation/HeptaTorch/blob/392fa40853feb160976d5d84d70239042cf256c8/runtime/current110/client14/heptatorch/_functional.py
[S19]: https://github.com/TrillionniumFoundation/HeptaTorch/blob/392fa40853feb160976d5d84d70239042cf256c8/runtime/current110/client14/heptatorch/_tensor.py
[S20]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e093a56d1c6c2daa9f5300a8c65804cd3ad8310/research/hcsn/20270101_phase_type_stem/evidence/native_full_v1/SUMMARY.json
[S21]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e093a56d1c6c2daa9f5300a8c65804cd3ad8310/research/hcsn/20270101_phase_type_stem/evidence/pft_metric_domains_v3/SUMMARY.json
[S22]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e093a56d1c6c2daa9f5300a8c65804cd3ad8310/research/hcsn/20270101_phase_type_stem/evidence/rust_phase_clone_v1/SUMMARY.json
[S23]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/specs/pon/CELL_LEARNING_COMPLETION_JOIN_V1.md
[S24]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/specs/pon/CELL_LOCAL_DECISION_COMPLETED_USE_V1.md
[S25]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e093a56d1c6c2daa9f5300a8c65804cd3ad8310/codex-rs/hepta-learning-artifacts/src/production_cas.rs
[S26]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e093a56d1c6c2daa9f5300a8c65804cd3ad8310/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs
[S27]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e093a56d1c6c2daa9f5300a8c65804cd3ad8310/research/hcsn/20270101_phase_type_stem/README_ZH.md
[S28]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e093a56d1c6c2daa9f5300a8c65804cd3ad8310/codex-rs/hepta-neuron/src/phase_belief_cell.rs
[S29]: https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/scripts/cell_learning_local_use_join.py
[S30]: https://github.com/TrillionniumFoundation/HeptaKernel/blob/3b588d19af66c48e1cb041f41afbed40c9f04fcd/validation/wait4-native-owned-host-20261226/README.md
[S31]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e093a56d1c6c2daa9f5300a8c65804cd3ad8310/research/wsp_continuation_20261226_e044/safe_action_margin_v6/execution_result/V6_RESULTS.zh.md
[S32]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6e093a56d1c6c2daa9f5300a8c65804cd3ad8310/research/wsp_continuation_20261226_e044/terminal_offset_development_v7/result/RESULTS.zh.md
[S33]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e8258f4b51a0783328c366be0834b7376a0ec0c/research/pft_stable_transport_20261230_9712/cell_gated_native88_actual_v1/ACTUAL_RESULTS_V1_ZH.md
[S34]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e8258f4b51a0783328c366be0834b7376a0ec0c/research/pft_stable_transport_20261230_9712/joint76_new_retention64_actual_v1/ACTUAL_RESULTS_V1_ZH.md
[S35]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e8258f4b51a0783328c366be0834b7376a0ec0c/research/pft_stable_transport_20261230_9712/protection_hidden_rank128_v1/actual_v1/ACTUAL_RESULTS_V1_ZH.md
[S36]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e8258f4b51a0783328c366be0834b7376a0ec0c/research/pft_stable_transport_20261230_9712/joint76_native_actual_v1/ACTUAL_RESULTS_V1_ZH.md
