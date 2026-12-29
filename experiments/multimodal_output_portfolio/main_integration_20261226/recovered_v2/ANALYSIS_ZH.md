# 固定 main 到 learned22／actor24 的实际集成差距（新 v2）

## 结论与证据边界

固定主仓 `26eb2d635916be55600fdd1c47cc4d07d24e2805` 提供了几个可用的类型和算子接口：共享编码所有者、Q24 多模态 stem、400 状态的 HCSN/QVI 前向、时钟与 checkpoint、有限预算反馈 session、NDU 候选评估和原生执行意图/回执。研究代码已经把完整 F64 输入、初值、learned readout、21 节点物理树与原生递归 C0 反向连在一起。**这些事实并不等于固定 main 已拥有同一条产品调用链。** 所审 Runtime 目前实际注册的是 read-only status 路由；研究的 22/23 块 owner、递归 native worker、typed 返回保全、校准成本和硬输出采纳尚须显式接入。

本包重新从固定 main 取回 25 个原始文件，并用完整库存中的 bytes/Git blob 重算逐一核同。研究副本逐项对已冻结 source manifest 核 SHA。`MAIN_SOURCE_IDENTITY_CHECKS.json`、`RESEARCH_SOURCE_IDENTITY_CHECKS.json` 与 `SOURCE_READ_SCOPE.json` 分别记录原字身份和人工审读范围；“完整保存”不被写成“全仓语义审查”。报告中的源文件定位均相对于本包 `sources/` 或 `research_sources/`，函数名是精确可定位接口。

旧 `runtime_hia_main_integration_v1` 的 70 成员未能逐字恢复，本包是明确的新 v2；旧 HANDOFF 的 69d3c2bd… 与清单 46c00689… 只作为失去原字的历史定位，不能证明新文件与其一致。Root 已确认当次 `root_repository_audit_444/HIA_LIVE_*` 也没有可恢复固定 locator；本包保留这一缺口，不用较早 manifest 替代当次 live 状态。

本轮没有候选 import、模型、编码器、原生数值、FD、VJP、target 内容读取、资格重跑、Git ref 修改或 current main CI 查询/执行。新增 Rust 是接口源提案，不是已经编译/运行的产品插件。

## 逐接口映射

| 现有 API / 所在源 | 已实现且可复用的部分 | 研究接入需要做的实际工作 | 成功条件 |
|---|---|---|---|
| `SharedEncoderOwnerV1::encode_for_cells` / `shared_encoder.rs` | 一次 driver 调用后核 request、generation、输入/encoder/feature 身份；共享 Arc，避免各 cell 重复编码 | 研究四模态 foundation F32 返回及精确 F32→F64 来源不等于这里的 Q24Vec；新增 F64 profile/adapter，明确同样 visible packets 与 masks、processor/pooling、模型和环境 | 每个原输入都有可追溯完整返回；编码费计一次；格式不能隐式截断、换编码或因路由而多读输入 |
| `multimodal_stem.rs` 的 affine projector / fusion | 固定 Q24、±8 域、checked i128 累加、toward-zero 除法、缺失模态零块和 mask 拼接 | 研究 `natural400_input` 是 F64 tanh/affine，四个 768 embedding，4×4 stem 与 5维 fusion；不是同一运算序列 | 单独数值 profile、转换误差与原字比较；不能拿形状相似作逐字同一 |
| `hcsn_qvi::Model::{decode,from_parameters,initial_state,step,forward}` | 166 词 `HCSNQ001` model codec；boundary8+active320+age64+escape8 完整状态；单步实际推进 | 研究 owner 参数分块、Walsh792 初值、held-input16 tick 与 F64 反向需要新编解码/worker；原 166 词容器不是829263词模型 | 明确状态顺序、入口域、初值 mode、时刻及每边 trace；原模块无同一完整树 VJP 接口，须独立加入并验收 |
| `continuous_time.rs` 的 interval/batch planning 与 clock commit | integer 微秒时钟、left-held input/right-output、epoch/scope/model/full-state 绑定；完成后提交候选 checkpoint | 研究 actor 的 `[depth/2, remaining(depth)/52]` 是旧共同 reference，不是实际 CPU/预算余额；给新 worker 绑定真实 delta 与剩余资源 | unknown/partial 保留旧 anchor；不得先更新时间再补未完成运算；actual time 与数学步长分别记 |
| 研究 `learned_mass_readout` / `natural400_learned_composed` | 后8 feature 从 8×49 masses 和3136 potentials构造；mix8；保留前8 boundary；原 affine/tanh heads；mix0原字 endpoint | main 没有本22块 owner/learned readout codec；需要 exact类型、owner/tape/seal 与 full400 state 绑定 | 原字/finite/box/精确mass-L1门，不 clip 或归一；state bar、readout两块 bar一次回传 |
| 研究 learned22 actor/kernel | actor和kernel使用 boundary8+encoded5+clock2；三 action Emit/A/B；kernel内部两点创新 | learned22 的后8读出只入heads，不入 routing；不应宣称该profile已学习质量自适应路由 | fixed-M下不能借 readout/head 的联合FD宣称新CE风险学习；保留外部M与真实硬评分区别 |
| 研究 `adaptive_actor` 六模块 | 额外actor_mass(8,3)=24词，23块829287词；质量特征 residual入logits；zero residual保留旧logits算术 | 此独立overlay不是learned22自动升级；kernel15维仍不变 | zero residual时actor_mass梯度仍非零；质量feature bar在原readout PB前加一次；新单独数值/硬数据/费用资格 |
| `FeedbackGenerationSessionV1` | Emit/Refine两action，预留emit费，session/version/depth/portfolio绑定，charged-before-pending，ack后推进 | 研究Emit/A/B不能直接压成一个Refine而丢kernel分支；需明确三action扩展或动作映射与真费用 | action law、状态转移、reserve与实际收费一致；旧351232菜单不是natural fee |
| `modality_portfolio.rs` | 五action Emit+四模态refine，定向修改单latent和费用约束 | 是 crate-private/演示binary路径，未在ndu lib公开；且五action与自然三action不同 | 显式新public接口/动作合同，不凭文件存在推断产品caller；四模态排列必须转换 |
| `solve_backward_regression` / `covariance.rs` | admitted covariance profile、centered ZΣ=B、scaled Cholesky、Rate B/dt、条件数与residual拒绝 | 研究weighted finite-law、同factor JVP/VJP、C0三次根与tanh² driver以及递归树的live handle不是该旧单求解入口 | 将新源作为明确native扩展，逐返回绑定fresh primal/handle；不替换为任意posterior或复用旧handle |
| `recursive.rs` | bounded Q32、零噪声线性后向序列，显式折扣、ties-even | 不能承接研究 F64 随机 finite-law recursive C0；名字“recursive”不证明同一算子 | 各自保留profile；新增C0接口完整primal/adjoint/covariance/fee/leaf合同 |
| `generation_rollout.rs` | bounded严格ASCII TSV、Q32候选、全模态mask、零abstain、一次完整rollout成本、expected身份pin、DENY_ALL | 只消费已经存在的候选结果；不生成四模态、不核full typed trees、不授权选择 | 对真实hard codec输出给完整source/fee/quality来源；新adapter输出与目标顺序、不可逆effects分开 |
| `RuntimeToolIntentV1` / `NativeExecutionAdapter` | 真实公开的cell/operation/generation/tool/host/idempotency/deadline及回执边界 | 没有模型worker注册/数据解析的现成完成证明；本包两个Rust只构造/核元数据 | 注册精确worker和artifact store，实际输出保全与source后验，终态双流及close检查，仍advisory |
| `hepta-runtime::HeptaRuntime` / `organs.rs` | 已有read-only status ingress/adapter与拓扑final-use边界 | 所审注册路由不执行research fullgraph；不能冒充产品已经调用这些数值模块 | 新route/organ的显式准入与失败恢复；原状态服务不因“接口存在”自动取得计算/selection权限 |

机器可读的逐项字段、准确文件名、缺失项及验收列表见 `API_INTEGRATION_MAP.json`。

## 不能省略的五个转换边界

### 1. 同样维度不代表同样的数值格式

主仓 shared encoder/stem 是 Q24；研究输入是完整模型/processor/pooling产生的 F32 原返回，再精确转 F64。研究 learned-state/heads/actor/native回路主要用 F64。这三种格式必须各自给原字身份与显式转换合同。将 F64 小数乘2²⁴后取整数会改变输入、输出argmax/quantization和梯度；没有已核转换门时不可当作原实验。

主仓 HCSN State 的400布局与研究一致，是可复用的布局基础；166参数codec、forward读出与研究全模型参数数量不同。新提案保留 `8-320-64-8` 状态标签，参数22块按原名和shape逐项编码，固定kernel32词单列，避免“约82万参数”掩盖初值/readout/actor新增块。

### 2. learned22 和 actor24 的因果路径不同

learned22 的后三千余词改变 mass读出并传给四heads；原actor和kernel只消费前8 boundary加encoded/clock。固定retained M下，它们不会改变路径概率。因此它的完整NDU链通过是指定叶扩展/固定M诊断，不能单独识别新mass特征改善硬质量、external CE风险或实际路由。

actor overlay增加24词，将mass features×actor_mass加入logits。零残差保持旧logits，但actor_mass parameter bar一般非零；这与 `bar_mass = bar_logits × actor_massᵀ` 在零残差为0并不矛盾。参数梯度和输入梯度都必须保留。静态与forcedEmit不计算真实actor，不能移植动态actor的梯度期待。新核须先保持learned22旧词，再单独资格；本报告没有为其补造实际通过。

### 3. 剩余预算和数学收费需要新合同

研究core保留`QUALITY_TARIFF_ADMITTED=False`，`work()`明确抛错；`reference_path_units`静态15、动态16+18d只是旧费用分量。`qualification_initial_fee`是本次数值入口，不是测量的初始化费。main feedback session的MAC预算/emit reserve可以作为控制模式，但不能直接给新编码、Walsh/readout、controller、native、repair和保全成本背书。

最小产品步需要独立resource ledger：前置编码/initial先付，controller每次决策付，实际动作与失败尝试付，保留emit reserve；耗时/CPU/内存/记录量与utility fee分字段。改变部署floor还要另profile，不退回已用controller费。若actual balance参与actor，它必须来自本次真实ledger，不能把旧depth reference解释为事实。未校准阶段仍可运行明确标注的数值研究，不能用旧tariff回填产品收益。

### 4. fullgraph derivatives 和产品选择分别验收

已通过learned22实际（commit03253e0c、normal1a2b52a5da8）是6dynamic+1static、一个完整reverse及一个联合方向的两个步长。独立只读审计19179检查、4680typed/6602frames和280native保存词均通过；它没有执行产品Rust worker。两个新增readout块在原联合方向贡献小，不能被总FD容差独立识别。这一限制已促成root另冻结两个单块方向资格；不能把其未来结果倒填进旧成功。

硬输出需要在完整所有相应生成返回持久化后读目标、actual UTF8/PNG/WAV/AVI与visible preservation、原精确quality/fee以及独立历史B/同θstatic/dynamic菜单。原8train和已暴露eval不是新的泛化集。Runtime进程exit0、科学链FD通过、hard质量通过、产品采纳是四种不同结论。

### 5. 模态次序和退出状态不能靠位置猜

研究heads与TSV mask是Text/Image/Audio/Video；feedback emission/portfolio枚举使用Text/Audio/Image/Video。两个排列都在固定源码中存在。必须用带名称的映射，不能裸转四元组。新Rust契约选择TIAV并写入profile；接feedback时必须显式换位。

原`RuntimeReceiptV1::validate_against`允许Completed+terminal且exit_code=None；本提案的进程worker消费层进一步要求Some(0)、两条完整流、None recovery以及同operation/generation/request identity。它依然只得到advisory引用。GROUP_CLOSE存在不等于finalization成功；normal/PROCESS/两ZIP/source-after/typed读取与实际durable frontier须同时成立。未知返回只能沿原operation恢复，不自动换key重试。

## HIA：已知数据合同和当前不能证明的部分

研究已有独立dyadic exp费用上界producer→fresh risk-budget native程序的成功历史；其域是明确整数缩放/有向ceil或floor、实际可见successor law和有界packed字段。它不是400state、F64矩阵、learned VJP或PyAV的执行器，不能以“用了HIA”代替浮点模块的数值合同。

本轮当次 HIA_LIVE 原manifest/ELF/object/entry/status原件未恢复，因此无法在这份v2报告中建立当前live程序的逐字段hash绑定。报告只提出待恢复项：当次程序source/object/ELF/entry、整数ABI/位宽/符号/scale、freshproof来源、费用上界input与可见law来源、溢出拒绝及返回语义。没有把128位值无证明截成64位，没有新probe/加载/证明/原生比较，没有套旧manifest假装当前live。

## 最小可交付产品接口方向

两个Rust模块放在独立proposal目录：`research_contract.rs`提供bounded N≤2、有序22/23块与全部来源/资源/叶诊断描述符；`runtime_envelope.rs`实际使用固定main公开类型构造准备好的RuntimeToolIntent，并严格核终态和两流。tool/host/key亦入payload，满足同操作恢复的可追溯性。输入只有hash/长度/shape与已保存科学输入描述符，未新增target入口或可执行shell。

这一步把“研究worker以什么原字调用、返回什么可复核证据”变成可审阅接口，而没有假造已实现的worker。后续顺序是：固定main编译检查这两模块；只用descriptor/receipt fixture做接口边界资格；注册已有冻结worker与content-addressed artifact resolver；同原N2输入跨接口一次完整对照；再另冻结实际remaining-budget/hard生成/目标释放及强static/dynamic比较。各步都继承旧原件，成功范围分别写清楚。

没有必要先把所有F64科学代码改写为Q24或HIA才能取得一个真实的advisory产品调用点；也不能因此跳过F64worker/typed记录/实际费用接线。当前最小提案只做可实现的请求和回执边界，缺失实现、构建未运行和HIA证据缺口均显式保留。
