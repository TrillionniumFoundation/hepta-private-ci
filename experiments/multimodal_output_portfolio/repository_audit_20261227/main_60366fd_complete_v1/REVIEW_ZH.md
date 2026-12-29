# 最新 main 差量审计：固定到 60366fd8

## 结论

本次完整核定了 `1dc642a0fa2ed57099c962476e4bbdd75de66ce9` 到 `60366fd8c451991e185c54c8b2bdc4eb9c125439` 的 **21 个线性提交、412 个变化路径：402 新增、10 修改、0 删除**。完整性指变化路径与 Git 对象身份；语义审阅按下文与 `SEMANTIC_COVERAGE.json` 明确限定。没有把检索到的所有文件都记为全文语义审查。[证据：FINAL_TREE_DELTA_VERIFICATION.json、SEMANTIC_COVERAGE.json]

本次实际生产实现变化只有 `hepta-plasticity/src/generator_v3.rs` 的两项上下文检查和新测试模块。Runtime、NDU、types、native gateway、agentd、contracts 等相关子树与基线逐 Git tree 身份相同。现有 CPU-28/N7 冻结源不需要因这份 main 差量做接口修补；这也没有解决原环境镜像、UNKNOWN 状态或待完成的源码安装，更不证明当前任务已经可运行。[证据：API_IMPACT_MAP.json、CPU_N7_INTERFACE_REFERENCE_CHECK.json]

研究目录有实质进展：保存了 T4–T7 的有限比较、T8 的执行前停止规则、HCSN 的前向灵敏度与双目标优化研究，以及尚未应用到生产代码的 Objective/Prompt 候选。它们分别受固定模型、数据、成本与未完成验证的范围限制。本文引用的是保存源码和有限公开元数据；没有重新执行其科学计算、native 调用或 CI。

## 1. 覆盖边界与方法

上一份完整审计位于本分支 `repository_audit_20261227/main_dae7_to_1dc6_complete_v1`，其终点为 `1dc642a0…`。历史覆盖为 241 个路径、54 份 Python、42 份实质文档、127 份 JSON、3 份小型生成文本，以及明确未解码的 15 个二进制/图形；8 份旧嵌入依赖另有审阅。本次读取其 HANDOFF/REVIEW/中文报告并保存原字，不把它的全部审阅重记成本轮工作。[证据：prior_boundary/、SEMANTIC_COVERAGE.json 的 prior_complete_boundary]

正式 GitHub connector 首次读到 `66837aac…`。compare 返回的 300 个文件有截断，因此没有把 compare 列表当完整目录。沿不相同的非递归树逐级展开，重算完整 Git tree SHA1，恢复初段 334 个路径，包括 compare 未列出的 34 个。封口时再次读取 main 得到其唯一直接后继 `60366fd8…`，随即补齐这一提交的 81 个路径（78 新增、3 修改）。两段合并后为 412 个路径，91 个树对象全部由保存的完整条目重算相符。提交父链由正式 Git 元数据核定；本文没有声称重建了签名 commit 对象的全部原始字节。[证据：evidence/、tail_60366/evidence/、FINAL_TREE_DELTA_VERIFICATION.json]

本次正文取得量为 **188 份有版本的原件、2,095,127 B，对应最终树 186 个不同路径**；另外 226 个最终路径只核树身份，逐一列明。两份文件在封口提交更新，因此同时保留旧、新版本。每份已取原件都核完整长度、SHA256 与 Git blob identity。65 份 Python 仅做 AST 解析，50 份 JSON 完整解析并检查限定元数据；没有导入候选程序。AST、JSON 解析、全文取得与语义审阅各自分列，不能互相替代。[证据：CONTENT_IDENTITIES.json、tail_60366/CONTENT_IDENTITIES.json、STATIC_STRUCTURAL_REVIEW.json、METADATA_REVIEW.json]

主仓路径组如下，计数来自完整差量，不是关键字搜索：

| 路径组 | 变化路径 | 本次主要语义覆盖 |
| --- | ---: | --- |
| `codex-rs/hepta-plasticity/src` | 2 | generator 两版、实际 diff、新六测试完整审读，并有独立 peer |
| `qa/meta-network-scale` | 2 | validator、完整测试源码与实际差分 |
| `docs/learning` | 1 | 新增 64 行与完整 patch；旧文档主体只核身份 |
| `research/cell_system_review_20261227` | 295 | T4–T8 主算法/部分运行链、架构和接入文档、有限结果元数据、Objective 候选生产部分 |
| `research/hcsn_audit_20261227` | 67 | 阻断记录、runtime/Q30/云保存范围；其余辅助文件按 coverage 限定 |
| 五个新 HCSN 工具研究目录 | 44 | 五份核心实现、相关理论与结果；辅助资格器不冒称全读 |
| HIA Q30 旧目录 README | 1 | 更新后的全文及原/public receipt 区别 |

`sources/` 中两份早期转写多了一个 LF，已保留 `SOURCE_PROJECTION_CORRECTION.json`，没有将它们当 Git 原字。结论使用 `canonical/` 与 `read_sources/` 的已核原件。没有修改远端或原研究源码。

## 2. 生产 generator 与 QA 的实际变化

`canonicalize_profile` 在 mutation policy 验证后、逐 signal 授权之前，新增无条件检查：policy 与 profile 的 `selected_artifact_digest` 必须相同；完整 window 类型必须相同，包括 ID 与 digest。旧版在 signals 为空时跳过逐 signal 授权，因此这个分支也可能构造 no-change 候选；新版先拒绝上下文不一致。零 signal、零 delta、零 scale 不会豁免此门。[源码：canonical/generator_v3.patch；固定 main 源链接见文末]

这是无效输入接受范围的收紧。对上下文原本一致的输入，排序、Q32 乘法、clamp、信赖域过滤、去重及 candidate ID 的代码保持原字。没有新模型、kernel、发布权限或调用协议。错误优先级须精确表述：原 `validate_header` 仍最先运行，其后才是 policy 完整性与新增 context 检查。新六测试仅被阅读，没有在本任务编译或执行。独立 peer 对 canonical 原件、两份 patch 和六测试的范围结论是未见确定阻断。[证据：peer_generator/REVIEW.json、READ_LIST.json]

规模 QA 新门要求顶层为对象、cell size 为注册的真正整数（拒绝 bool 和浮点同值）、各 metric 为有限数字、资源项非负，RSS/count 项为整数；utility 仍允许负值，整数不先转 float，故不会为有限大整数造溢出。CLI 对非法 JSON 给明确失败返回。测试源码涵盖 NaN/Infinity、bool、缺 metric、负资源、分数 count 和超 float 范围整数。这个工具只验证结果形状：`evidence=true` 仍不能认证真实执行、数据来源或科学结论。[源码：read_sources/qa/meta-network-scale/{scale_matrix.py,test_scale_matrix.py}]

## 3. CPU/N7 与现有 Runtime/HIA 接口

以下树在本次前后完全相同：Runtime `7cd35a81…`，NDU `ac84a4dd…`，types `a950cb06…`，native gateway `f5d63e8f…`，agentd `cbbf8a65…`；完整身份及 contracts、supervisor、infer-core、PromptRegistry 等列于 `API_IMPACT_MAP.json`。`.github`、apps、scripts、experiments 也未变。由此可判断本次增量没有修改这些接口的源字节；不能由此判断运行中的服务、依赖安装或 HIA manifest 已恢复。[证据：FINAL_TREE_DELTA_VERIFICATION.json 的 unchanged_boundary_entries]

当前 CPU source MF `9279fbd4…` 的 29 个非 self 成员、N7 MF `d7047eba…` 的 162 个非 self 成员均重新核完整身份。限定文本检查没有发现它们引用 generator V3、相关 profile/policy 类型、hepta_plasticity 或 scale_matrix。它不是任意反射/动态调用的全程序证明，但结合精确树差量，未见当前 CPU/N7 必须调整的新增接口。[证据：CPU_N7_INTERFACE_REFERENCE_CHECK.json]

未来若接 Rust 参数候选生成器，应从同一实际准入来源构造 policy/profile 的 artifact 与完整 window，不能为了通过检查给旧 owner 重新贴身份。HIA 的 Q30/Q32 整数词、F32 embedding、F64 state/adjoint 仍是不同 ABI。此次文档和研究 delta 没有新增浮点、特殊函数或反传内核，不可把整数 native 成功改写成完整 HIA 训练成功。

## 4. T4–T8：有边界的研究进展

**T4 与 T5。** 已读两状态、两动作的固定有限模型，策略为 `(1±theta)/2`，递归包含 `c + beta*z + gamma*z²`。T4 比较递归 credit 与独立 Bellman sensitivity 及其他固定/广播 credit；T5 对方向做 max-abs 归一化再投影，用于分开尺度混杂。真正 native 执行的是 Q32 参数 delta，host Python 仍计算 forward、gradient 和评价；源中 native intent/返回保留和 exact integer 对照不能转化为“整个 NDU 在 HIA 上运行”。保存元数据所报 native 次数两者各 9,216，本审未重读完整 raw 调用档。[源码：t4/source/ndu_model.py、native_updates.py、native_journal.py、run_ndu.py；t5/run_normalized_ndu.py]

**T6。** 固定共享/绑定参数的 Armijo 线搜索与有向区间接受门改善已披露旧循环案例的被接受训练步；失败候选与费用保留，达到有限数值门不自动称驻点。24 个新 family 比较全部 tie，另有一个 assessment family 变差，源报告对此保留限定。保存计数为 3,120 次新 native 调用；旧回归复用另有标记。这支持该有限训练接受规则，不支持跨任务普遍优势、泛化单调或 RSI。[源码：t6/run_monotone_ndu.py；保存 t6/local/RESULT.json]

**T7。** 24 个构造 family、每 family 三个固定 jitter 的 72 个拟合，比较固定步、无条件变化/门控和回溯规则；按旋转顺序执行并在 assessment 前保全所有拟合。保存记录报告 4,458 次 native 调用，其中自适应 1,754 对固定 400，约 4.385 倍。该成本不能隐去，构造目录也不能视为新的未知任务分布。[源码：t7/interior_worlds.py、rules.py、run_interior_ndu.py；t7/local/README.md 与 RESULT.json]

**T8 在最终 main 仍未科学执行。** 新 guard 对固定二状态结构与整个参数盒给强凹常数 `mu` 的保守区间，在当前 tied derivative 上取大小界 `M`，以 `(9/16) M²/(2 mu) < 1e-12` 作为充分停止条件；等号不停止，未证明 `mu` 时继续。源码使用 Decimal 有向舍入并保留完整 guard 会话与计费。预声明比较还要求与未提前停止路径的共同前缀、端点及跳过的拒绝后缀对应，不能仅以少调用数量为成功。[源码：tail_60366/.../t8/guard_curvature.py、guard_session.py、run_online_guard.py、METHOD.md]

T8 恢复记录区分已核的固定源码、缺失的旧字节与新建 recovery preflight。冻结计划为 72 fits、3 arms、48 个候选上限、最多 6,912 次 native 调用，CPU/wall 等均为上限而非已完成保证。这里没有宣称新的停止规则已省时、保留效用或达到一般驻点；也不能把它直接移植为当前 N7 的同一 utility 算子。

## 5. HCSN 的方法与计费边界

五个新增研究的主实现均已全文静读，辅助资格器和大量保全/图形文件则保持各自 coverage 限定。

| 研究 | 已读实现实际做法 | 结论不能扩大到 |
| --- | --- | --- |
| Forward tangent edit | 单 cell、64 步、6 个共享参数中 4 个自由量；固定外生输入，微分对应实际隐式方程的近似根端点 | Brent 迭代本身、整个 IEEE 图、state-dependent 输入特征、任意记忆任务 |
| Forward/reverse cost | 同完整 step tape 的两种梯度方法，保存 5 次配对；forward 中位数 50.269 ms、reverse 45.555 ms，ratio 1.10349 | 整体 forward 更快、无主机干扰的性能实验、一次优化器反向计时即一般结论 |
| Feasible targets | 逐时刻逆构造几何可达 target，再研究共享参数控制的能力 | 共享控制必然可达所有逐步目标；浮点最小二乘残差不是严格不可达或正损失下界 |
| Pareto shared control | 两个误差目标分别设接受门；61 个候选中 53 次拒绝仍计费 | 把总 SSE 降低等同每个目标改善，或把 0 VJP 次数称无梯度优化 |
| Curvature Pareto | 正定 Gram 加阻尼，正确白化梯度后找共同方向；保存 8 次 unit 接受、无 interior mixture | 全局折中前沿、普遍优于 GN、天然节省费用或 NDU/RSI 已闭合 |

这些区别有实际数值含义：保存结果中 aggregate GN 总 SSE 约从 3.935 到 0.293，同时 Risk SSE 从约 0.040424 升到 0.071342；因此总和下降掩盖了单通道退化。Pareto 方法明确承担额外候选拒绝成本；curvature 变体虽同时改善两项，但其总 SSE 仍明显高于该 GN 结果。这里引用保存表值，未执行优化器，也没有重新读 NPZ 逐值验证。[证据：read_sources/tools/hcsn/ 下五个核心与 THEORY/RESULT/README]

Q30 更新补齐部分 public receipt 的路径脱敏映射，但五份与旧 manifest 不同的公开 receipt 中仍有 format 与 supplemental wrapper 两份缺原件。保存成功日志不能代替缺失的 whole-object 身份证明。README 明确 public-only 包不满足原 build-receipt 字节门，须使用原件或建立新的独立资格。旧整数过程不计算 exp/浮点，Safe Core 下 supplied-ELF refinement 的拒绝也没有被有限测试成功消除。[源码：tools/hcsn/hia_q30_boundary_20261222/README.md；research/hcsn_audit_20261227/runtime/q30_remaining/README.zh.md]

历史 Colab CPU 复现属于其保存的账号/会话与固定源码，不是本任务 qiqian 旧 UNKNOWN 的恢复证据，也不是现在有可用 GPU、可换账户或可接管会话的授权。

## 6. Objective/Prompt 候选与标准验证的准确状态

最终 main 新增的 `recovered_candidate/patch-runtimefix-3bbfb27ed261.patch` 是研究目录内的 17 文件补丁；真实生产 `hepta-agentd` 子树没有应用它。本次全文读其 10 个非 test 文件段与独立 expired-fixture 小 patch，7 个 test 文件段只保留字节身份。

候选的实质接线是：从真实 owner 借用 `AgentdCanonicalObjectiveMaterialV1`，同记录/profile/context/发布源核身份；给实际共享 Prompt Registry 一个读取 facade，不另开 owner、不 adoption；在 product build 中传递实际调用上下文与 deadline，并检查任务前后期限。固定预算与 durable deadline 取较严格者，不把中止 spawn_blocking 的句柄当成已经证明外部计算停止。这些是将来采用候选时需要验证的接口，不是目前 CPU/N7 已得到的新能力。[源码：tail_60366/.../recovered_candidate/patch-runtimefix-3bbfb27ed261.patch]

验证记录必须逐版本保留：初版缺 `pretty_assertions`，第二版错误删除 `AuthorityPostureV1` import，两轮都在编译阶段失败，未执行测试。第三版已编译，保存元数据为 23 个 binary、331 个 selected tests、296 通过、35 失败，另有 6 个原本 ignored；失败归因包含 socket 路径限制、缺真实 codex、expired fixture 及 mock 未收到请求。新的 `3bb…` patch 修正 fixture 的观测时刻，不降低 deadline/auth/WAL 门，但在最终快照没有 Rust 重验。raw 第三轮 archive/JUnit 的完整转运也未闭合，现有观察不能替代它们。[证据：tail recovered_candidate/README.md、THIRD_GATE_OBSERVATIONS.json、SOURCE_TEST_BINDING.json]

另一方面，generator 标准 workspace 保存报告为该限定 target crate 的 86 通过、0 skip，绑定 289 文件和五个 pinned Git 依赖。本审只核了源/公开元数据与范围，没有重跑这些测试；86 不是全 main CI，通过的 generator 也不能替失败的 Objective 候选背书。[证据：validation/generator_workspace/README.md、FINAL_VALIDATION.json]

## 7. 对当前工作的处理结论

1. **不因本差量改变 CPU/N7 的冻结科学源。** 保持现有 source/env/model/checkpoint/目标释放和原 remote UNKNOWN 的门，待既有合法通道恢复后按原准入继续。
2. **未来 Rust generator 桥增加同源上下文约束。** 传实际 artifact 和完整 window，不借无 signal 分支省略身份检查；F32/F64 与 Q32 映射仍需独立协议。
3. **Objective 候选仍是未采用版本。** 若要推进产品接入，应先形成真实 applied tree 与标准 gate，完整保存原失败和缺失 raw 证据；本报告不启动或代做它。
4. **研究结果按其固定问题使用。** T8 可作为停止规则的待测方案；HCSN 可作为固定输入、同目标且完整计费的局部比较；没有据此增加模型/目标执行或宣称当前 HIA 浮点训练已实现。

## 8. 明确未覆盖与交付

本轮没有 H 调用、远端 START、源码 candidate import、Rust 编译、测试/CI、模型/native/VJP/FD、媒体/目标读取、Git/ref 写。完整路径差量不等于完整语义审计。226 个未取正文路径，已取但未完整语义审读的 helper/qualification/plot/文档，以及所有 raw binary/archive/NPZ 的未复验范围都在 `SEMANTIC_COVERAGE.json` 逐项列出。

根代理可据 `DELIVERY_MANIFEST.json` 取本轮完整原件与报告。`peer_generator/` 是 sibling 的独立限定审阅；五个 HCSN 目录没有新增独立数学 peer，不能把旧 19 项 peer 追认到当前提交。本次结论固定到 `60366fd8…`，不声称封口之后的 main 已覆盖。

### 固定来源链接

- [最终 main 提交与差量](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/1dc642a0fa2ed57099c962476e4bbdd75de66ce9...60366fd8c451991e185c54c8b2bdc4eb9c125439)。网页 compare 不作为超 300 路径完整性的唯一证据，完整树在本地原件中。
- [generator V3 固定源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/60366fd8c451991e185c54c8b2bdc4eb9c125439/codex-rs/hepta-plasticity/src/generator_v3.rs)
- [七功能族与证据边界追加](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/60366fd8c451991e185c54c8b2bdc4eb9c125439/docs/learning/NEURAL_BIOMIMICRY_SPEC.md)
- [cell 系列研究目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/60366fd8c451991e185c54c8b2bdc4eb9c125439/research/cell_system_review_20261227)
- [HCSN 研究目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/60366fd8c451991e185c54c8b2bdc4eb9c125439/research/hcsn_audit_20261227)
- [尚未应用的 Objective 候选](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/60366fd8c451991e185c54c8b2bdc4eb9c125439/research/cell_system_review_20261227/validation/canonical_objective/recovered_candidate)
