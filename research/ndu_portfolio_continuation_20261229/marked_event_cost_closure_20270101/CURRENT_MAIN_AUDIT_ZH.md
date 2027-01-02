# HCSN / NDU 全模态输出组合：当前主线审计增量

固定基线：`8403ecd72bcc57559ac3b1a6cea24184d46dd1c1`。本文是目录清点、主目标相关关键实现语义阅读和历史执行证据核读，不是 55,836 个文件逐行审阅，也不是重新运行所有科学实验、所有测试或所有证明。历史存量核读及公开 RESULT 标量投影本身是只读工作。本轮另外实际执行了独立 v2/v3 训练实验，并将相关代码、证据与说明推送到 GitHub；具体成本、更新与结论见 §7.1、§7.2，不能将只读核对与新科学执行混称。当前主线已有多项独立资格，不能用早期版本的缺项清单替代它；连 CONTROL_ARCHITECTURE V10 也未汇总当前全部实际训练和共同 capture 的新结果。

## 1. 全仓结构和范围

固定 Git tree 的完整叶节点清单共 55,836 个 blob，45,220 个不同 blob 身份，同字节内容的额外路径出现 10,616 次。主要目录：research 32,273，codex-rs 12,166，tools 4,945，hia 3,903，qualification 739，experiments 688，scripts 266，docs 246，.github 193。

本目标最相关范围：research/ndu_portfolio_continuation_20261229 19,592 个叶节点，experiments/multimodal_output_portfolio 659，research/hcsn 156，tools/hcsn 4,768；hepta-neuron、hepta-ndu、hepta-agentd 分别为 278、103、525 个叶节点。许多重复内容是运行时冻结源码、依据源码和实际执行回取原件，不能仅凭重复数量删除。

当前 sparse checkout 中读取了完整 Cell 核心路径、MP1 owner、joint protocol、generation control/execution、Agentd 标准入口和配置，以及 FourRegistry、FourModalNduJoint、controller_state、four_contract、portfolio、JointForward、JointOwner、DurableOwner 和真实 text/image/speech adapter。对最新 leased Stem 的时钟结论来自已有完整源码审计及当前接口文档；本文没有重新逐行核读全部 Stem 文件。

docs/modules/MODULES.json 共 40 个模块，只有 objective.compiler 和 cognitive.store 的 production_implementation 字段为 true。这是登记字段，不等于其余模块没有实现，更不等于当前系统整体已生产验收。

## 2. 已有真实能力：需要更正早期审计

### 2.1 真实四模态执行与共同 owner 已存在

`natural_inputs/four_modal_joint_v1/README_ZH.md` 保存实际执行：同一 JointOwner，32 个 round，44 个真实模型 action，最终进度 `[32, 2, 2, 8]`。文本为 16 byte 自回归输出；图像/语音为真实 encoder–HCSN–decoder；视频含过去帧输入、预测和生成反馈。另一次 `four_modal_ndu_joint_v1` 在 H36 图与完成/holding 偏好下运行实际生成，进度为 `[32, 2, 2, 0]`。两者任务合同不同，不能合并成一次 NDU 四输出完整成功。

实际代码确认：模型报价先交 owner 预扣；模型状态、controller 状态和 outbox 在同一个 `complete_batch` 事务中提交；五个成员一起恢复 epoch；恢复不补预算，不重跑已提交前缀；pending 或失败动作不退款。H36 的 WAIT 为 coordinator-only 的实际 slot，仍支付 slot fee 和操作配额，并且 TAIL 一旦选定不再恢复 service。

但这四项是四个独立自然请求，支持声明明确写着 `shared_semantic_context=False`。它们不证明一个共享语义上下文的全模态 foundation model。H36 原始目标是完成偏好和资源/holding 费用，确定性 progress quotient 的方差为零；原始策略不随实际图像或声音内容质量改变。

证据代码：`ordinary_frozen_family_actual_v1/actual_originals/source/basis/source_readback/{four_registry,controller,controller_state,four_contract,portfolio,joint_bridge}.py`；共同 owner 为 `natural_inputs/joint_state_v1/frozen_source/joint_state_v1/joint_owner.py`。这些是当前树内保存的冻结来源，不应原地修改而覆盖历史运行身份。原始源包部分已移到 Git 历史，可用仓库 `scripts/hepta_research_snapshots.py export` 回取指定快照。

### 2.2 Rust Cell 并非只有 Sparse

当前 `codex-rs/hepta-neuron/src/cell_mixed.rs` 第 28–34 行同时支持 Sparse、Temporal、TemporalV2、Program、PhaseBelief；第 194–270 行有实际 kernel dispatch。当前 phase belief 以 17 个 F32 数值权重表示固定四相、双传感器模型，保留 posterior 和观测时间，forecast 不推进保存的 posterior；Rust 与 HIA 后端有不同身份绑定。不能沿用早期“没有 HCSN/phase Cell 可执行入口”的断言。

实际 `cell.rs` 第 175–300 行仍然是 kernel 信号、校准、资源检查、合法候选中正 activation 的 argmax 和 one-hot policy；NDU digest 进入输入绑定不等于全局 NDU 动态优化已经接入。phase belief 的 ambiguity 字段也明确不是实测任务误差或已校准风险。

### 2.3 Rust generation owner 已超出一个最简单 DP

`generation_control.rs` 是 expected / nested-entropic 的有限状态、有限预算参考，采用每个中间态都可立即 Emit 的保守子类。除此之外，当前已经有 `generation_completion.rs` 和 `generation_execution.rs`：允许 incomplete 中间态继续，只要每一个正概率后继在剩余 horizon/budget 中有完成路径；`begin` 先扣 modeled units，实际 caller 通过 observe refinement/emission 才能解锁下一决策；Rejected / Failed / Indeterminate 都结束当前 session 并保留已扣费用。

`generation_execution_evidence.rs` 还保存 owner 自身产生的被动 event trace。但这些源文件明确说明：有限模型和 validator 来自 caller，没有真实 decoder、设备观察、持久 journal 或一般条件律校准。不可把 handshake trace 当真实完整 policy law。

### 2.4 HIA 已有可用算子，但三种数值合同应分开

现有 HIA 不仅是语言设想：已有 Rust/HIA 接缝及 phase belief、affine 等核。leased Stem 路径的 HIA 是 binary64 affine state kernel，指数、矩阵投影、读出、事实规则和 SQLite 事务仍在 host。P256 NDU 的整数/有理区间合同又是另一条数值路径。单个核的资格不能自动转移为自然 encoder、所有 decoder、完整 P256 与共同 owner 的资格。

### 2.5 真实 NDU 训练已经执行，质量结果不利

当前主线 `natural_inputs/global_ndu_training_round_v1/actual/results/RESULT.json` 的 SHA256 是 `d0ee406e8cf6815687c17364471b66a2acc812c700e134a5f590fa4dcb9dc080`。本次直接从固定 Git 对象读回该原件，提取完整四臂数值，而不是依据早期 SOURCE ONLY 文件猜测状态。新只读投影保存在 [OBSERVED_TRAINING_READBACK.json](OBSERVED_TRAINING_READBACK.json)，原结果未改。

四臂 original_mean、original_ndu、context_mean、context_ndu 各完成 6 次真实更新。每模态 train / validation / test 各 64 例；Fashion 使用原 split 前 64 行，FSDD train 使用四个原训练说话者各首 16 例。validation/test 已在开发中被访问，不是未暴露确认集。每次使用图像、语音各 64 个等权原子构成同一个 128 原子 law；两个任务相互独立，不是配对四模态样本。

原继续值为 `Y_image=-0.25-image_MSE`、`Y_speech=-0.25-0.5*valid_PCM_MSE`；`F=mean(Y)-beta*(sqrt(1+Var(Y))-1)`，`1.02 U+0.005 logcosh(U)=F`。mean 臂 beta=0，NDU 臂 beta=0.1；下表全部按 beta=0.1 的共同 U 排版，越大越好。

| 臂 | Validation 共同 U | Test 共同 U | Validation 图像 MSE | Validation 语音 MSE | Test 图像 MSE | Test 语音 MSE |
|---|---:|---:|---:|---:|---:|---:|
| original_mean | -0.277587382239 | -0.277129476876 | 0.065308944208 | 0.000897343106 | 0.064447551738 | 0.000752210832 |
| original_ndu | -0.277589019552 | -0.277129919483 | 0.065312281392 | 0.000897347193 | 0.064448470267 | 0.000752214748 |
| context_mean | -0.278767648163 | -0.278047655408 | 0.067532832582 | 0.001250701458 | 0.066130376556 | 0.001119919936 |
| context_ndu | -0.278777082314 | -0.278050551179 | 0.067552019976 | 0.001250706465 | 0.066136271160 | 0.001119951318 |

Original 两臂初始 validation/test 共同 U 为 -0.277654618571 / -0.277438524848；context 两臂为 -0.298788453226 / -0.297046277873。每个结构的 mean/NDU 初始化逐字相同，训练数据、候选步长与同结构实际工作量相同。Original 每臂 25 次试探、19 次拒绝，3,249,897,472 前向 dense MAC；context 每臂 11 次试探、5 次拒绝，2,302,967,808 MAC；各 96 次反传。跨结构参数量、单例前向成本和总试探数不同，不能把 original/context 比较称为同成本对照。

| 简单基线 | Validation 共同 U | Test 共同 U | Validation 语音 MSE | Test 语音 MSE |
|---|---:|---:|---:|---:|
| train-mean image + silence | -0.289712989189 | -0.288694703985 | 0.000306504550 | 0.000162656508 |
| train-mean image + train-mean speech | -0.289734331663 | -0.288715921467 | 0.000393854248 | 0.000249486670 |

这些简单基线仅从相同训练 64 例拟合或直接输出零波形，神经调用为 0。四臂的图像 MSE 好于均值图像，全部终态语音却差于静音和均值语音。Original 语音 test MSE 从初始 0.000230342147 上升到约 0.00075221，约 3.27 倍；混合共同 U 仍改善，说明总分会掩盖一个模态的退化。直接 target-copy 是无瓶颈参照，不是已训练网络性能或独立生成成功。

实际总计 24 次更新、72 次付费试探、48 次拒绝、384 次模型反传、2,176 次 B8 预测和 11,105,730,560 前向 dense MAC；native 调用 0。MAC 未包含反向、非线性、scan、I/O 等全部物理工作，不能叫端到端同成本最优。原 V1 公开审计 208,966 项和后续三联结补审 3,593 项核对的是同一次实验原件，不能当新增独立训练样本数。

**可以由证据支持的原因与尚不能证明的原因必须分开。** 冻结实际 `training_updates.py` 第 60–74 行只按整体 F 增量接受，没有逐模态保留门；这是图像改善可以覆盖语音退化的明确机制。`training_models.py` 第 42–50 行为 context 新建固定随机 head；context 起点较差是真实记录，较大相对改善不能证明架构更优。源码对完整 law 求 cotangent 后重放同世代参数，并非错误地平均 minibatch NDU。

还可从原公开继续值作诊断：去掉共同正比例因子后，风险梯度相对 mean 的逐原子权重为 `1-0.1*(Y-mean)/sqrt(1+Var)`；四臂最终 train/val/test 的范围约 0.9965–1.0139，偏离均值权重很小。原 law 总方差约 70.8%–77.6% 来自两个模态均值的差异，不是已识别的跨模态联合随机风险。此处是标准库 binary64 对已存标量的诊断，不是严格向外误差证明，也不能单独证明 NDU 负收益的唯一因果原因。不能据此追调 beta、重选样本或删除不利结果。

### 2.6 encoder 初态、持久上下文及共同 capture 的最新实际状态

`content_ndu_gradient_v1` 已有 28 次真实 forward，内容 NDU 的梯度实际抵达输入投影、HCSN 主体和 decoder。但它仍用固定 0.5 快态；不能说已经训练了 encoder 初值。

`initial_state_content_qualification_v1` 的 Initial54 实际完成 54 次图像/语音 forward，图像两个初态模式通过，语音 8 项终端函数值差低于预声明信号门，科学状态为 COMPLETED_WITH_FAILED_GATES；初态局部连接存在不等于长序列终端可分辨。`persistent_context_qualification_v1` 随后改变为一次编码的持久 C，固定样本梯度门通过，未训练；不能用新架构通过回写 Initial54 失败。

当前还有已经在正式 Colab 执行的 `structured_context_qualification_v1`：保留有序 E_t 并加入 C，零 head 使 C=0；图像/语音前缀最大差分别 4.44e-16 / 3.33e-16，原参数梯度在冻结容差内保持，零 head 的可学习参数仍有非零梯度。24 个流实例、4 次反传、8 个有限差分配对全部通过，训练次数为 0。其恢复仅同一可信进程 no_grad 恢复，没有新增 durable owner/fencing。这个结果提供下一轮训练的具体可复用起点。

共同语义也不能笼统记为“从未做过”：`shared_capture_joint_v1` 已把同一 DAVIS capture 的图像和视频视图接同一个真实 owner并完成 fresh 进程恢复，30 次真实神经前向；text/speech 仍 unavailable。`shared_capture_conditional_selector_v1` 已在同源 image/video 的十个预声明计划上执行 162 次 neural calls、11 次 native 尝试、实际费用、恢复和评分；四个固定请求全选 image1_video4，但相对已列最强 known_image_copy_and_video 基线的事后净优势分别为 -0.014383260214、-0.026087569372、-0.020380212263、-0.016912825140。真实条件校准、动态全后续策略和正净收益仍未建立。

## 3. 仍真正开放的主目标接线

| 原目标环节 | 现有可复用物 | 剩余关键合同 |
|---|---|---|
| 原始文字、声音、图像、视频到初值 | 真实四模态 adapter；Q24 affine modality stem；共享 feature driver | 最新 32 维 leased Stem 的原始模态 encoder、缺失/回执布局、完整初始状态、统一语义上下文和校准 |
| 完整状态与过程 | hidden/boundary/ready/RNG/输出历史、共同 snapshot/outbox owner | 最新 theta memory、physical clock、belief、预算和各生成过程的统一状态；证明或验证压缩状态充分性 |
| 联合目标与后继律 | 有限 NDU 区间 primitive、联合行、P256 full graph、真实质量叶草案 | 同一任务的实际内容质量与全成本；真实条件联合后继生产者及校准；避免独立模态分数丢相关性 |
| 真实动态选择 | H36 FourModalNduJoint；MP1；有限 completion owner | 内容/观测变化真的进入下一选择；共同预算/时钟/身份；接原真实生成 owner，不能另建平行 writer |
| 连续资源分配 | 有限 CTMC/半 Markov 理论及真实事件核 | 资源控制如何改变事件率/成本/质量；真实 WAIT 与计算事件；随机延迟、失败和 pending 的受控生成元 |
| 训练 | 真实内容梯度、原四臂六步负结果、Initial54 失败、E_t+C 资格；本轮 v2 零接受保权重、v3 八次受约束更新 | NDU 相对配对 mean 的增量仍不利；语音仍输静音；联合预测器校准、同信息同物理成本优势与未暴露确认集未建立 |
| 产品入口 | Agentd runner、provider/trust 注入方法、研究 joint bridge | 标准 main 未安装 invocation provider / evaluation trust；研究 joint bridge 未装普通 dispatch；真实源和授权消费链 |

Agentd 的 `main.rs` 第 309–316 行安装 product runner，但构造器的 evaluation_trust 初始为 None（`intelligence_product_runner.rs` 第 24 行）；signed evaluation 分支第 246–252 行要求 trust。`config.rs` 提供 provider/trust 相关注入，不能说不存在可用 embedding；准确结论是标准入口没有做该注入。`research_joint_portfolio.rs` 第 1–4 行显式标明 opt-in research seam，普通 dispatch 未安装，目标仍为固定 entropic profile。

最新并发增量补读由主线程完成，固定版本为 f50f058de7c228da558f6fa2a7212535b79df624。该版本的 [CELL_FRAMEWORK_SOURCE_AUDIT_20270101_ZH.md](../../cell_system_review_20261231/CELL_FRAMEWORK_SOURCE_AUDIT_20270101_ZH.md) 和 [CURRENT_CELL_SYSTEM_STATUS_ZH.md](../../cell_system_review_20261231/CURRENT_CELL_SYSTEM_STATUS_ZH.md) 第 12 节已经记录 Cell-history→plasticity bootstrap、shared-terminal daemon owner 和 publication-history 恢复。不能泛称 owner 不存在；尚未闭合的是普通任务自动触发、采用、next-use 及全局多模态 NDU 的完整链。这个并发补读不改变本文固定树的清点数字，也不替代其余路径的逐项语义审阅。

## 4. 原目标可行性边界

将 encoder 输出及其他完整控制状态作为 forward process 初值、动态分配生成事件/计算资源以最大化统一递归 NDU，思想上有清楚的受控过程表述。项目已拥有实现其中多个部件的真实依据。当前证据支持继续接线和验证，不支持宣布已得到全模态 foundation model 的全局最优训练或推理。

这里的“初态”不能只按一个短向量理解。当前 E_t+C 源在 encode_once 后保留整个有序 embedding，并在后续按 cursor 读取；若把 E、mask、C、cursor 与快状态一并纳入初态，它就可写成一次编码后在扩充状态上推进的过程。只看快状态 h 时才仍显得有 E_t 驱动。这种表示没有证明小维充分压缩、内存效率、校准条件律或 NDU 最优调度；当前训练器仍执行固定推进日程。用于未来预测或条件生成时，初态还必须只包含当时可用的输入，不能借完整记忆把未来目标泄漏给控制器。

`CONTROL_ARCHITECTURE_V2_ZH.md` 当前内容已是 V10；其中已区分两种连续极限、半 Markov joint law、affine-clock 顶点最优条件及固定 finite head 的凹性条件。不能再把普通 Merton 的资产收益公式直接搬成“所有模态必须同时有内部最优比例”：调度概率、事件率、最终输出权重和真实物理时间是不同控制变量。对 affine 生成元/费用的固定模型，最优动作可在顶点；非线性生成、学习、不确定性、离散不可分成本又会改变该结论。

预测与偏好必须分开。严格 proper prediction loss 用来学习校准条件律；风险偏好/效用用于对已经声明的后继分布作决策。直接把风险目标当概率学习目标会改变概率校准，不能借 finite-head 凹性声称端到端神经网络参数全局凸。

最新 leased Stem 的 `step(elapsed=0)` 仍推进 core、cursor 和 readout；这不是 WAIT。elapsed 只进入 theta 衰减和 physical_time，内部 renewal dt 由 time 通道另算；并且现有 step 使用本事件更新后的 boundary 作 theta 的整段 elapsed 驱动。若要旧 boundary 在等待区间连续演化，必须另立“先等待、再事件”合同和资格，不只是改字段名字。

## 5. Blocker 登记的准确读法

`research/hcsn/BLOCKER_REGISTRY_20270101.json` 明确 `all_project_blockers_closed:false`、`all_proofs_semantically_audited:false`、`twenty_hours_completed_claimed:false`。12 项登记中，B10 固定 R19 v4 cloud 范围关闭；其他项为范围外开放、明确开放、失败或历史 unknown，不应统一称已闭合。

对本主目标优先级最高的是 B7（物理事件、WAIT、资源份额、联合风险和 owner 共同合同）、B3（实际终态到有效 observation/head/state 的持久接纳）、B11（真实任务 foundation 接受门）、B1/B2（超出固定观测律和状态近似域）。B6 是旧 57 源五库原门失败：797 执行、779 过、18 失败，54 必需项中 40 过、14 失败，capture 尚未开始；这是冻结候选的原结果，不能说当前整个 main 的完整 gate 已经失败，也不能用新子集测试把旧失败记录覆盖。

B9 的旧 cloud allocate UNKNOWN 是来源/资源归属恢复事项；新 cloud 任务成功不关闭旧 UNKNOWN。其他 B4/B5/B8/B12 保留各自有限已闭合子范围，同时仍有业务 owner、实际观察、任务接受或跨版本迁移等剩余范围。

## 6. 针对真实执行路径的预算/时钟检查结果

核对了 H36 的 80 operation 上限、清理 reserve、pre-admit quote、恢复费用不重置、TAIL 的 WAIT slot 与控制状态 replay。代码内成功路径的 operation 公式、cleanup/close 预留和实际逐 action 成本相互一致。本文没有发现足以直接认定的 off-by-one 或免费 WAIT 漏扣，不能为制造修复而把已声明的窄合同改称 bug。

有明确边界：retained payload cap 在 completion 事务中核验；物理 device 成本报价保守预扣，不表示执行已发生；失败批次可能只执行前缀，仍保留整次预扣；提交返回不确定不得自动重跑；恢复只接 committed active portfolio，pending 无法当作已观察或完整成功。进一步系统必须把实际 attempt/terminal/observation/head/state 与 pending 账共同持久化。此边界对应 B3，不能用“捕获到 Completed”单字段关闭。

最有价值的下一增量是对真实 FourModalNduJoint / JointOwner 建立一个新版本内容相关控制合同：保持原 state/outbox/epoch 机制，用真实 encoder/decoder 输出、共同质量/成本叶和可校准条件后继进入 NDU 决策；检验改变内容或新 observation 时动作确实改变；记录所有 valuation、真实生成、失败、恢复和存储成本。旧 H36 和冻结 source 继续作为依据保留，不能原地修改后继承旧实际运行资格。

## 7. 一项具体训练改进及实现边界

本轮最初选定的具体改进是**保持原函数的 E_t+C 残差上下文训练**，复用已经资格的 structured-context 流和真实全 law 训练器。以零 head 开始，使原内容函数和梯度保持；mean/NDU 两臂从相同原 checkpoint、相同 head 字节、相同数据与训练日程出发。保留逐参数 generation fence、完整 128 原子 cotangent、付费候选试探、失败恢复和原模型 hooks。不能把新接线的费用沿用旧 context 常数，需要对真实新路径测量或精确重算。

候选采用明确的逐模态保留合同：整体 NDU 增益之外，每个模态在冻结训练/保留集合上的质量不能越过其预声明 floor，最终单独报告静音、均值图像/语音和原 checkpoint。原任务若允许跨模态交换，这是一份新增受约束目标，不能称原无约束目标的无损修复。质量 floor 必须在新确认集打开前固定；若原 checkpoint 已输简单基线，应报告“尚未达到基线”，不把 floor 自动改成容易通过的数值。

本版本先实现保持原函数与逐模态接受门，保持原效用单位以隔离改动；任务归一化或改变 beta 属于后续独立目标版本。E_t 保留会增加状态/存储，不声称仅靠一个短向量压缩全部输入。以相同预算的 mean/NDU 比较检验风险目标增量，以原模型冻结对照检验保持；新自然运行需要准确的原输入/检查点、实际环境与调用费用，缺项必须明确阻断，不用随机 tensor 验证冒充自然模型训练。

### 7.1 本轮已落地的实现与 v2 真实负结果

[baseline_preserving_training_20270101](../baseline_preserving_training_20270101/README.md) 已实现上述候选：零残差 E_t+C、同初始化四臂、完整同代 train law 重放、固定 train 与 development-validation 逐模态门、模型/优化器回滚、全部试探计费。development-validation 用于接受，test 只在该臂优化结束后读出。新增保留约束是新目标的一部分。初态 validation 输出张量和 train/validation continuation 保留分别核对，不将标量相同混称完整输出等价。

v2 唯一执行源 freeze 为 `fcc783be96f56f9b77e52b22c1038ecabc3aac6c3004d03a9e30ccd514223af1`（34 源、217,834 字节）。实际单次执行 35.047920347 秒，四臂各六候选均被 train 语音保留门拒绝，0 接受，合法状态为 `COMPLETED_NO_ACCEPTABLE_UPDATE`。其中 10 个候选已满足整体目标增益，仍不能绕过逐模态门。最终参数与 buffer 保持初态；没有把拒绝改记为环境失败。

共发生 768 次 B8 预测、64 次模型反向、3,949,461,504 dense MAC、67 次标量根和 8 次标量反向。候选 validation 前向为 0，不能据此宣称该分支已实际验证。四臂共同 validation/test U 均保持 -0.2776546185708927 / -0.2774385248483704；语音仍输零输出基线，最终质量门为 false。原 RESULT（349,880 字节）的 SHA-256 为 `15c2e3ecd21d1c13442f440e083890e2a610fb7dc15158addef2abbcef8750f4`。59 项结果检查和 89 项事件检查覆盖 1,837 条事件、4 ARM、16 EVALUATION、24 次拒绝回滚及源/输入身份；这些检查不增加科学样本。

完整逐臂损失、试探与费用见 [v2 ACTUAL_READOUT_ZH.md](../baseline_preserving_training_20270101/ACTUAL_READOUT_ZH.md)。公开 ZIP 保留 30 个原字节科学成员及 1 个明确标识的环境投影；私有路径原件另留并以 hash 绑定。先解包到本地 actual/，不链接未发布的原始目录。

### 7.2 独立 v3：八次受约束更新，NDU 增量仍不利

实际 mean 方向在零步长的语音 train MSE 导数为负，但 v2 已试最小步长 2^-11 仍过冲；这支持冻结更小步窗的新实验，不能作为曲率上界或 validation 改善保证。v3 独立从原权重开始，每臂最多两次更新、每步九候选 eta=2^(-12-j), j=0..8；门、数据和资源帽保持，未接续 v2，未用 test 选窗。

v3 freeze 为 `1c21825d36cdb94c9f5705b5f00901d298a83433157fe91a962feeefe3807e4b`（34 源、217,833 字节）。实际单次执行 30.657512244 秒，四臂各接受两次更新：共 8 接受、12 试探、8 次候选 validation，后者全部通过。共 832 次 B8 预测、128 次模型反向、4,278,583,296 dense MAC、59 次标量根与 12 次标量反向。各臂第一步接受 2^-12，第二步先拒绝 2^-12 再接受 2^-13；initial floor 固定、current 参考仅随接受更新推进。validation 拒绝分支仍未实际发生。

共同初态 validation/test U 分别为 -0.2776546185708927 / -0.2774385248483704。以下共同 U 均按 beta=0.1 读出，mean 臂训练仍使用 beta=0。

| 臂 | 最终 validation U | 相对初态增益 | 最终 test U | 相对初态增益 |
|---|---:|---:|---:|---:|
| original_mean | -0.2776374239557292 | 1.719461516347387e-5 | -0.2774084075425781 | 3.011730579227656e-5 |
| original_ndu | -0.27763746852073146 | 1.7150050161229835e-5 | -0.2774084146573843 | 3.0110190986087915e-5 |
| structured_mean | -0.2776307032231671 | 2.3915347725611547e-5 | -0.2773992646337663 | 3.9260214604097676e-5 |
| structured_ndu | -0.27763075020813177 | 2.3868362760914863e-5 | -0.2773992724176646 | 3.9252430705793984e-5 |

同架构配对 NDU−mean 的共同 U 差仍为负：original 的 validation/test 为 -4.45650022440347e-8 / -7.114806188646128e-9，structured 为 -4.698496469668356e-8 / -7.783898303692638e-9。两模态 validation/test MSE 都较初态改善，但语音仍输零输出基线，四臂最终质量门和 production qualification 仍为 false。structured 的共同 U 较高伴随略差的语音指标及约 7.60645% 额外 dense MAC，不构成跨架构同成本优势。固定已暴露面板上的微小差值不支持统计显著或普遍性结论。

原 RESULT 为 351,453 字节，SHA-256 为 `8e834e6e296a20e58d1dc974d08e54062a23229f9e5eee55e41390d700f692af`；39 项结果检查、61 项事件检查覆盖 2,065 条事件，均是读回而非新增科学运行。逐臂 MSE、配对差、完整公共 ZIP 和运行来源见 [v3 ACTUAL_READOUT_ZH.md](../baseline_preserving_training_20270101/step_window_v3/ACTUAL_READOUT_ZH.md)。v2 零接受、v3 八次受约束更新、NDU 增量不利及最终基线失败全部保留，尚未得到全模态共享语义生成或全局 NDU 优势。

## 8. 明确已读的关键路径

目录缩写 R 表示 `research/ndu_portfolio_continuation_20261229/`；下列是本次具体阅读范围，不代表所有依赖语义已审。

| 路径或路径组 | 阅读范围 |
|---|---|
| R/CONTROL_ARCHITECTURE_V2_ZH.md；R/MAIN_IMPLEMENTATION_AUDIT_489409ae_ZH.md；R/hcsn_clock_ndu_interface_v2/ROOT_INTERFACE_V2_ZH.md | 原目标、当前框架、历史差异和时钟接口正文；未重做所有所引证明 |
| research/hcsn/BLOCKER_REGISTRY_20270101.json；docs/modules/MODULES.json | 全部 structured registry 字段 |
| codex-rs/hepta-neuron/src/cell.rs、cell_kernel.rs、cell_mixed.rs | 完整控制路径与 kernel dispatch |
| codex-rs/hepta-neuron/src/phase_belief_cell.rs | 配置/身份、frontier、posterior/forecast、step；未重证底层全数值界 |
| codex-rs/hepta-neuron/src/shared_encoder.rs、multimodal_stem.rs | 共享驱动及数值模态投影入口关键定义与校验 |
| codex-rs/hepta-ndu/src/modality_portfolio.rs、modality_portfolio_joint_protocol.rs、generation_control.rs、generation_execution.rs | 完整 owner/协议/有限控制/执行握手逻辑；completion/evidence 入口及公开能力 |
| codex-rs/hepta-agentd/src/main.rs、config.rs、intelligence_product_runner.rs、research_joint_portfolio.rs | 标准启动入口、注入点、评估 trust gate 和完整研究 bridge |
| R/ordinary_frozen_family_actual_v1/actual_originals/source/basis/source_readback/{four_registry,controller,controller_state,four_contract,portfolio,joint_bridge}.py | 完整真实四模态冻结控制和依赖接线 |
| R/natural_inputs/joint_state_v1/frozen_source/joint_state_v1/joint_owner.py；R/natural_inputs/durable_state_v1/durable_owner.py；R/natural_inputs/forward_process_interface_v1/real_adapters.py | 完整共同 owner、持久 outbox/预算、真实三模态 adapter |
| R/natural_inputs/{four_modal_joint_v1,four_modal_ndu_joint_v1}/README_ZH.md | 全部实际结果及范围；无科学重跑 |
| R/natural_inputs/{content_ndu_gradient_v1,global_law_gradient_v1,global_ndu_training_round_v1,initial_state_content_qualification_v1,persistent_context_qualification_v1,structured_context_qualification_v1}/README_ZH.md | 真实模型/训练/失败/上下文结果；global training 另直接读取原 RESULT 全部字段并抽取标量 |
| research/source-snapshots/INDEX.json；原全 law 训练快照的 training_updates.py、training_models.py、training_law.py、training_runner.py、training_evaluate.py、training_passes.py、training_meter.py、training_environment.py、training_data.py、training_evidence.py、training_update_utils.py、training_run_helpers.py、training_experiment.py、qualify_training.py | 固定 source_commit 82655405824dbd8bd56d55fd86ae0d11ae35d849，完整训练和计费调用链；完整 33 源身份恢复并逐文件核对，不将其余依赖一概称语义证明 |
| R/baseline_preserving_training_20270101 的实现、协议、v2/v3 freeze 与实际原件 | 本轮新增可复核实现、两次独立科学运行及各自只读回执；不将元数据检查计作新增科学样本 |
| R/natural_inputs/{shared_capture_joint_v1,shared_capture_conditional_selector_v1,shared_capture_three_setup_actual_v1,shared_capture_critic_contract_qualification_v1}/README_ZH.md | 同源请求、负净收益、费用/恢复与元数据资格边界 |
| R/active_owner_ndu_source_v1/ordinary6_v1/README_ZH.md；R/real_bank_attained_thin_caller_v1/README_ZH.md；R/bank_module_continuity_diagnostic_v1/production_cohort2_data_recovery_v3/README_RECOVERY_ZH.md | 普通测试、未派发阻断、失败科学与原数据恢复的边界 |

## 9. 复核边界

本文的历史存量实验数值来自固定仓库 README、structured result 和原件来源记录，未在本次重跑。本轮另外新增 v2、v3 各一次独立真实执行，分别保留零接受和八次受约束更新的结果；对这些结果的静态/标量/事件核对不增加科学运行次数，也不是私有 tensor 审计。全仓叶节点清点是完整的，语义阅读集中在主目标控制/模型/owner/入口链，未覆盖全部 codex/hia/tool 模块。关于一般条件律、全参数严格误差、全局端到端最优、自然同任务优势和 20 小时持续运行，没有新增完成声明。
