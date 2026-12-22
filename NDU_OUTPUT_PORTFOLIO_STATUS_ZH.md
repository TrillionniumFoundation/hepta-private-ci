# Hepta 多模态输出组合：R22 实际修复、全域界与研究进度

## 本轮结论

**encoder → 共享前向状态 → 全局递归 NDU → 动态输出/计算组合**可以构成训练与推理框架。当前最重要的科学工作是把共享参数的根目标、真实联合输出、质量约束和计算费用连成可执行闭环，再与同预算的独立均值目标训练比较。现有证据不足以宣布全模态 foundation model、普遍性能优势或全部 blocker 已闭合。

本轮有两项实际工程结果：四处交叉熵公共偏移缺陷已修复并推送 main；一个 JSON 最终文件名发布竞态在六处源码被实际复现，修复后的全部行为子测试通过，已形成保留旧归档的新 qualified 版本。数学方面，新得到了原参数球和原始质量下限下的全状态必要界，并明确了旧实验为什么会偏向立即结算，以及哪些新结构仍值得实际实验。

本交付是持续工作的固定检查点，不是一个定时续研任务，也不以长时间空跑代替研究。未声称已经连续运行满 20 小时。原始 Colab 任务的未知状态、仍未完成的全仓路径及真实训练缺口均保留。

## 1. 已发布 main 的 CE 修复

main 提交：[7de66ac4127a4053dd6722c56c65fb0a0d2e3266](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7de66ac4127a4053dd6722c56c65fb0a0d2e3266)。

改动为四处 CE 实现及四个回归测试文件。将损失计算中的公共偏移先消去，避免巨大但有限的共同 logit 偏移使相同分布的损失被误算、从而误触模型选择规则。梯度与普通样本行为同时被保留。

这项结论来自实际原生执行：

| 阶段 | 结果 |
|---|---:|
| 旧实现普通行为控制 | 4 个方法通过 |
| 旧实现指定数值语义反例 | 6 个方法按指定原因失败 |
| 修复后 | 10 个方法通过，零跳过 |
| 规定格式入口 | 实际完成，源码字节与通过测试时一致 |
| ROOT / 独立复核 | 589 项 / 764 项通过 |

旧 Rust 偏移测试在第一个失败偏移处停止，因此没有把未执行的后续旧偏移误计为反例。先前两次 LLVM 资源失败保留为基础设施失败，不计入上述语义反例。成功版本仅给受限编译进程配置已验证的分配器设置，原 CPU、内存和时间限制保持不变。

推送前对最新 main 的 19 个源码文件、5 个支持文件及4个新增路径重新核对，使用预期父提交进行非强制更新；提交后八个文件均按固定提交全文读回。研究分支缺少这些源码的原目录，所以交付中保留 qualified 载荷与验收材料，实际产品修复位于 main。

证据：[main 发布读回](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/ce01/main_integration/PUBLISHED_READBACK.json)、[实际结果](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/ce01/allocator_revision/actual/RESULT.json)、[ROOT 验收](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/ce01/allocator_revision/actual/ROOT_ACCEPTANCE.json)、[独立验收](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/ce01/allocator_revision/actual/INDEPENDENT_ACCEPTANCE.json)。

## 2. JSON 发布竞态：六处实例的一项缺陷

旧函数先用独占创建打开最终 JSON 文件名，再生成并写入内容。原读取逻辑只等最终文件名存在，因此存在读取到零字节文件的实际窗口。

新版本将完整 JSON 写入同目录的临时文件，flush/fsync 后关闭，再用不可覆盖的硬链接发布最终名字，成功后移除临时名字。已有目标不会被覆盖；失败时保留诊断临时文件。这里确认的是成功硬链接发布时的可见性，不扩张为断电持久性或任意文件系统保证。

实际 job：1a29c8307c1-d253-86b5；工作耗时 6.9003 秒。保留 1 CPU、512 MiB 和原全部时间上限，无模型调用、安装或完整训练入口执行。

| 实际阶段 | 方法执行 | 源码子测试 | 结果 |
|---|---:|---:|---|
| 旧版普通控制 | 2 | 12 | 全通过 |
| 旧版发布反例 | 1 | 6 | 全部指定语义失败 |
| 新版本 | 3 | 18 | 全通过，零跳过 |

旧版六处均观察到最终名字提前出现、零字节内容、原读取语句真实产生 JSONDecodeError，且两个线程均已收束。新版本六处均观察到最终名字尚未出现、读取方确实等待、发布后读取成功。42 份实际 fixture 文件完整保存。

实际执行了原 just fmt；这七个研究 Python 路径不在该选择器的 Python 格式化范围内，故不将其称为“Python 已格式化”。后像字节未变，格式步骤后未重跑测试。全部 135 份原件、2,753,446 字节通过普通 Git 全文身份验证，独立检查器的 517 项检查也由 ROOT 精确重放。

[实际结果](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/scan_publish/actual/RESULT.json)、[独立复核](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/scan_publish/actual/INDEPENDENT_REVIEW.json)、[ROOT 验收](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/scan_publish/actual/ROOT_ACCEPTANCE.json)、[全部原件及其 manifest](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/scan_publish/actual/ORIGINALS.zip)、[原件包逐成员核对](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/scan_publish/actual/ORIGINALS_ARCHIVE_CHECK.json)、[新 qualified 载荷](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/scan_publish/qualified_payloads/research/wsp_scan_backprop_comparison_20261221_a467/)。

原 research archive 路径及历史结果保留。未来完整模型运行应使用明确的新源码/协议/输出根；本次函数测试不证明历史研究失败由此竞态造成，也不充当一次模型训练结果。

## 3. 全仓审计的真实覆盖

本交付 ROOT 已复核的固定快照为 22e9f7df460818ba9aaeadd0e08961ca1e81abda：

| 范围 | 已完成 | 分母 / 剩余 |
|---|---:|---:|
| 全路径完整语义审计或同对象继承 | 3,476 | 15,206 / 剩余 11,730 |
| 782 个变化路径 | 112 | 剩余 670 |
| 可识别的变化可执行源码 | 89 | 156 / 剩余 67 |
| 此批新增完整语义审查 | 15 | 13 个变化文件 + 2 个实际依赖 |
| ROOT 核对 | 13,932 覆盖检查、174 树检查、46 历史记录检查 | 全通过 |

15,206 是固定版本树增量链推导的分母，不冒称刚刚抓取的最新 main 全量目录计数。后续 main 的并发进展和下一批源审仍在接续。因此这里明确没有宣布全仓审计完成。

本批发现还包括一个独立的 CE05 源码候选，以及历史 feedback 协议封存的 training_common 与当前文件不一致。历史执行 manifest 对应的是封存时的 5,014 字节版本，当前文件为 4,953 字节；六个其他封印一致。这不足以否定旧执行，也不能修改旧协议的 hash 来让当前版本冒充历史输入。

历史 feedback 记录确实包含四个候选探测、按 fit 选择 -1 系数、2,519 次新增前向示例、32 个可变参数和 134 个冻结参数。它的最终 development 结果曾被查看，不能改称未使用过的 heldout；祖先端到端成本未知就保持未知。相关训练源码中的局部 CE、raw logit SSE、站点条件或后评收益，不自动等于已经实现根 NDU 训练。

[完整覆盖索引](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/audit3476/COVERAGE_INDEX.json)、[本批语义审查](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/audit3476/SEMANTIC_REVIEW_ZH.md)、[剩余清单](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/audit3476/PENDING.json)、[ROOT 复核](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/audit3476/ROOT_REEXECUTION.json)。

## 4. 新证明：旧基准的结构性限制

本轮重新执行了五组完整数学/记录核对，共20,682项：真实材料提取、固定目录排序、NDU导数、video别名及共享头秩。其输入来自原始实际结果与完整种子树。

固定441个策略表中，117个通过必要条件，38个通过旧32条质量/费用条件；703组比较中，均值与NDU排序一致。这是有限表及相应固定输出的结果，不是共同神经参数的全局解。实际标为 mean_lambda_1 的旧材料也不能当作重新训练的独立 mean arm；已有207次事件全部来自通过预筛的菜单，不能据此声称证明了新的预算权衡。

新的全状态论证保留原始参数球、32条质量下限、初始policy words和分配语义，得到精确实数域上的界：

\[
p_{\mathrm{nonSTOP}}\le347/966<4/11,\quad
p_{\text{指定模态}}\le5/16,\quad
\alpha_{\text{两步未更新}}\ge63/128.
\]

这给出八个上下文的初始停止值下界，均高于原两步结构最乐观的继续 NDU 上界，最小间隔大于0.01226。单纯增加单模态事件数时，未更新质量下界趋于1/6；原费用等条件不变时，至少context0仍被这一必要条件排除。

**停止价值更高与策略参数族是否能实现纯STOP，是两件不同的事。** 若原分配要求五个行动各至少1/16，则纯STOP可能不属于同一参数族；该比较不能独自证明该约束族内没有最优组合，也不能判定旧N12目标不可行。共享参数可达性仍单独处理。

联合四模态推进没有被同一必要条件排除，但其实际费用、共同参数实现和真实质量还待实验。全局目标不要求八个上下文全部非平凡；有些上下文最优停止完全合理。

精确实数的原始界179项、独立49项、结构扩展430项及有限F32误差预算17项均已重放。实际后端统一误差桥仍开放：充分条件给出的规范化概率误差上界约0.00028623，严格允许界约0.00442311，但尚未证明实际Torch/BLAS/tanh/softmax全域满足这些条件。

[原始论证](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/n11/domain/PROOF_ZH.md)、[独立代数复核](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/n11/domain/INDEPENDENT_REVIEW.json)、[结构扩展](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/n11/structure/EXTENSIONS.json)、[F32条件](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/n11/conditional_F32/ASSUMPTIONS_ZH.md)、[ROOT完整重放](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/n11/ROOT_DOMAIN_STRUCTURE_F32_REEXECUTION.json)。

本轮还推导了共享参数的完整根NDU微分，以及明确时间间隔下到HJB的局部一致性关系，见 [全局NDU推导](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/GLOBAL_NDU_DERIVATION_ZH.md)。固定一步的效用折减不能在增加事件数时被忽略；局部PDE展开不冒充实际神经生成器的全局收敛证明。

## 5. N12 原 Colab 任务：仍未知，未重复投递

原任务 ndu-n12-output-portfolio-private-minimax-v1 通过原接口分配了 Colab 资源并绑定原任务。首个1 MiB归档上传请求发生 ConnectionError → ProtocolError → TimeoutError，后续刷新触发 FileNotFoundError。

完整32条phase记录、原类型化错误及独立335项检查表明：这一次原调用没有走到科学wrapper执行步骤，prepare步骤确实发生。部分上传的远端结果仍不能确定。当前stage读取中claim/archive/request/status均不存在，但这不证明端点已消失，也不提供历史非执行的全面保证。

已沿原任务身份调用正常inspect、stage-inspect及严格端点不存在检查；没有获得足以正常退休或完整stage续执行的前提。未重投、未开同目标替代作业、未修改slot/ledger/guard、未把UNKNOWN算作成功。

[原始phase链](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/n12/reconcile3_original_upload/ORIGINAL_PHASE_RECEIPTS.jsonl)、[原始错误](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/n12/reconcile3_original_upload/ORIGINAL_UPLOAD_ERROR.json)、[ROOT链复核](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/n12/reconcile3_original_upload/ROOT_CHAIN_REEXECUTION.json)、[当前stage读取](experiments/multimodal_output_portfolio/control/continuation_20261217/root_r22/n12/reconcile2_stage/OUTPUT.json)。

算法源码中的preconditioned minimax/trust方案、原球、root_8_child_4目标及原门槛保持。没有实际科学结果时，不能发布新的actor通过、质量改善或encoder训练结论。

## 6. 训练/推理实现与 HIA

框架应由真实encoder初始化共享状态，由真实不同的控制推动共享latent和输出，再以原始joint质量、费用、风险及停止规则计算根NDU。共同参数的梯度必须包含后继价值变化和路由概率变化；独立节点最优表不能代替共同模型可实现性。

下一轮使用同初始化、同划分、同更新/评价预算的两个独立训练臂，分别优化NDU与均值目标。所有原始codec输入/目标、模型参数、encoder缓存、候选、拒绝原因和实际调用成本均须记录。缓存输入特征时新增encoder调用记0；历史费用单列。预分离evaluation的历史使用未知时如实注明。真实阴性结果保留，不更改旧费用或旧质量门来制造优胜。

HIA适合承载状态、预算、标量效用递归、参数快照/回滚和受明确合同约束的数值算子。已有三组Q16块、284条操作、18组输入、1,304项检查以及36次VM/36次原生执行证据，仍只覆盖相应标量范围。全模态tensor内核、完整encoder、自动微分、GPU调度和大模型训练尚需实际闭环，不能用语言重写替代方法论证。

## 7. 关闭与开放项

| 项目 | 本轮状态 |
|---|---|
| CE01四处公共偏移数值缺陷 | 实际通过，main已推送并全文读回 |
| SCAN最终JSON名字提前可见 | 六处实际复现，新版本18子测试通过，独立验收与原件保存完成 |
| R21整次发布证据 | 47个完整树、307条路径读回闭合 |
| 当前R22代码格式入口 | 61个新源码路径实际执行just fmt并保持字节，格式后零测试 |
| 固定快照全仓审计 | 未完成；本交付ROOT核对3,476/15,206 |
| CE05等新增源审缺陷 | 已定位，最小实际资格验证接续中 |
| N12原Colab作业 | UNKNOWN，正常原任务核查继续，未重投 |
| 原两步结构的精确实数必要界 | 已推导并独立复核；没有扩张成所有Hepta网络不可能 |
| 原生F32统一误差桥 | 明确充分条件，实际后端全域证明尚未完成 |
| 独立NDU/mean训练与真实joint输出 | 真实载体实现中，未宣称产生新训练结果 |
| 新独立评价表现、全模态泛化及优越性 | 尚未建立 |
| HIA完整全模态训练/推理栈 | 尚未建立，已有标量原生证据保持其真实范围 |

本交付保留旧失败、原协议、全量原始输出和明确的继续工作入口。后续新增审计、真实encoder链核对和joint-forward实验另增检查点，不重写本交付的历史事实。
