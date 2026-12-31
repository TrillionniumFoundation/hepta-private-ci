# 固定 d60：自然模态编码器、HCSN 连续状态、真实 decoder 与 NDU owner 接线审计

## 结论与适用范围

**固定 main 已有四种自然模态的可执行神经路径，且存在经过真实训练的 checkpoint 身份和已保存的有限因果检查记录。** 文本、图像、语音、视频并非仅有 Q24 特征投影或作者手填输出表。已有 Python adapter/owner 也确实把受准入的动作送入模型，而不是只回传形状或预算摘要。完整链的一部分以 `four_modal_baseline_setup_v1/frozen_repo/` 存档形式存在；对应 canonical 路径有缺件，必须明确部署闭包。不能由此说“项目没有真实 pipeline”，也不能据此说当前 ordinary Agentd 已默认使用它。[P14–P28、P32、P50–P59]

**现有自然模型不能直接套入 Rust MP1 的固定资源合同。** 已读自然文本单次 64-byte prefill 就需要 1,048,576 dense MAC，高于 MP1 的整项 351,232 MAC 预算。图像、语音、视频的实际状态/动作、输出形状、推进次数和成本也各不相同；改模型 hash 不会解决资源或语义不兼容。接入应建立新 profile，或者直接复用已存在的四请求 owner 合同，而不能冒称原 MP1 已资格化真实自然四模态。[P01–P03、P06、P15、P17、P19、P27]

这也不推翻先前不利结果：旧 ACT/factslot 路径的连续状态系数为零属于那一条保存图；自然图像/语音的 state-only decoder 是另一条代码和训练权重路径。自然语音虽有非零状态导数与交换输出变化，质量仍不如静音；文本小 pilot 未胜 bigram；视频 MLP 总体误差和训练时间优于 HCSN。功能接通、内容效用、模型规模与真实全模态共同语义须分别判断。[P10–P12、P29–P56；前一冻结审计 REVIEW]

本包只读以下固定版本：

- main commit：`d60ed0bd0a0cae7556f98dfc98e2663a807f1939`。
- 完整根树：`0973d045ab36f09b226b89fd05b1506711fb065c`。
- 本轮新读集：59 个完整文件，392,409 bytes；58 个全文语义审阅，另 1 个重复 partial aggregate 只作完整字节保全。
- 31 个已保存树原文构成 59/59 路径的根树到叶身份证明；26 个 Python 文件只做 AST 解析。
- 独立保存关系 checker 实际检查 595 条关系、读取 59 个缓存文件；未 import 任何项目模块，未加载权重、训练、生成媒体、调用 native 或 H。
- GitHub 搜索仅用于发现；所有结论所用源码最终均回接固定 d60 树。搜索返回的新 HEAD 不参与本报告。

P01–P59 的完整路径、Git blob、SHA256、bytes 和逐件覆盖见 `SOURCE_INDEX.json`；全文原字在 `files/`，原工具返回在 `provenance/`。本轮没有重写或扩充之前冻结的 `belief28_hcsn_main_d60ed0_v1`：其 415 叶变更、352 字节读取、39 语义全文及 63 未读取的范围仍按原报告陈述，不把本轮旧路径追踪机械累加成“415 全部语义已审”。

## 1. 四条实际神经路径

| 模态 | 已完整读的输入与状态路径 | 已完整读的输出路径 | 需要保留的限定 |
| --- | --- | --- | --- |
| 文本 | UTF-8 byte IDs → 学习 embedding → 两层 HCSN 的 b/ready 状态 | HCSNLM 的 state-conditioned residual 输出 → vocabulary head → softmax 采样；自己的已生成 byte 回灌 | 不是纯 b/ready-only decoder：当前 token 的 residual 仍参与；prefix/suffix 记录证实既有状态的因果路径。 |
| 图像 | Fashion-MNIST 28 行像素 → 28→32 projection → 两层真实 HCSN | 四个最终 32 维 b/ready 拼成 128 维 → 128→64→784 → sigmoid | decoder 没有原图或 encoder hidden 旁路。末层 gate/out 不被本 head 消费，其参数冻结，但执行 MAC 仍计费。 |
| 语音 | 原 PCM16、有效长度 → 64×64 frames → 64→32 projection → 两层 HCSN | 每条最后有效 frame 的四个状态 → 128→64→4096 → tanh | decoder 不接原 PCM/length/speaker/digit；padding 的处理在 encoder/cache 取值前完成。当前短波形质量不合格。 |
| 视频 V2 | 4 个真实 context frame → 64 个 4×4 RGB patch cell，每 cell 为 50 维像素/坐标输入 → width16、两层 HCSN | 两层实际状态 → residual head；clip(last + 0.1 tanh(delta),0,1)，自己的已生成 frame 推进状态 | 有 last-frame 残差旁路；head 初始为零时精确 copy，不能把未训练初态当学习能力。64 cell 没有额外跨 patch 状态通信。 |

上述路径分别来自 P14/P33/P51/P59、P32、P50、P57；视频实际 owner adapter 为 P27。没有用 Rust `multimodal_stem` 的特征投影来代替这些自然媒体模型。

### 1.1 HCSN 是哪一种连续状态模型

P59 原文把它定义为 input-conditioned、在单个输入事件内冻结速率的 phase-type renewal / stable affine 状态积分。其 b/ready 是真实随输入推进的连续张量，drive/time/gate/out 是学习参数。不能把它改称另一份 Brownian QVI / live RK4 方程，也不能将其 latent dt 直接解释为视频秒数或 CPU 墙钟。P58 还明确大尺寸 presets 是未训练架构 sizing，参数清单不是 0.1B/0.5B/1B 实际训练证明。[P09、P58–P59]

文本当前 byte 的 embedding/residual 与历史 state 共同决定 logits；所以“生成输出只由 state 决定”只在给定当前 token/采样状态的条件下才有正确含义。图像与语音 head 则在代码层确实只接 state。视频 residual 同时接已持久化 last frame 和神经 state；其因果资格应保留 last-frame 不变、只干预过去 context 或神经 state 的对照。[P14、P17、P27、P32、P50、P57]

### 1.2 真实训练权重的来源连接

| 模态 | 已保存选中权重 SHA256 | 已读训练/选择记录 | 本轮实际核到哪里 |
| --- | --- | --- | --- |
| 文本 HCSN mean | c0f2b1bf1a2df3a34e92b395d9aabd6517904c7351b61899fff92e1f7e88fd3b | seed2911、100 更新、validation 0/50/100 选 step100；106,905 bytes | 训练 aggregate → prefix graph → 新 prompt inference → ModelStore 固定 checkpoint 逐项一致。 |
| 图像 HCSN state | d15731bcec16ef98f802b2a0f996966b5b7064917d1a5113c723ac5710c73185 | seed2953、step100；282,357 bytes | config 完整原字 SHA → qualification → ModelStore；三活动组更新非零，未消费参数原样。 |
| 语音 HCSN state | 3ec3adad97fc8c462ba53115d631481f27079d483b7c2a8a9ef5589d4deee018 | seed2963、step100；1,148,085 bytes | config → qualification → ModelStore；valid-prefix 与 state-only 保存关系保持。 |
| 视频 HCSN 2993 | 8fb43c8d452c0bab3d494a5ac8151ddbaccea1230fc1a57f171f6bee43b910a6 | step400；33,313 bytes；state-dict a830a48f… | 完整 SEALED_SELECTION 原字 → VideoStore 固定 seal、checkpoint 与 state-dict → selected qualification。 |

完整 hash 都是已读源码或已保存结果中的原值，不是本轮训练出来。ModelStore/VideoStore 明确 `torch.load(..., weights_only=True)`、严格 state_dict/config/source 身份和 selected trained step；这些源码措施不等于本轮已经打开了私有权重。**本轮没有取得、反序列化或再次运行四份 checkpoint。** 原训练运行时与现在机器环境是否相同也未观察：文本旧记录为 Python3.13.18/Torch2.14.1+cpu/NumPy2.4.6，图像/语音旧 ROG 为 Python3.12.3/Torch2.9.1+cpu/NumPy2.3.5，不能随意混成一个已验证当前环境。[P15、P28、P30–P40、P48–P56]

## 2. 连续状态的因果证据与质量边界

### 2.1 文本

完整读取 pilot_v2 的 13 个公共文件，保全所有日志和 partial 原件。完整文本 source receipt 里的 8 份科学源与本轮 d60 源字节一致；book、whole-chapter split、三个角色的完整 stdout/stderr SHA 和 checkpoint 互接。独立保存 checker 核对这些关系，不重跑原脚本。[P13–P14、P33–P46、P51–P53、P58–P59]

训练为单 seed、三臂、100 更新，各臂 51,200 token targets。mean/entropic/GRU 的 input、body、decoder 三组首步梯度及选中参数变化均正。prefix graph 使用 train chapter I 的 48-byte prefix 与 48-byte suffix，prefix embedding 梯度平方和为 6.718893931371426e−6；四份真实 state 导数均正。full/split 的参数梯度最大差 5.960464477539063e−8，说明保存记录支持原代码中的跨 prefix 状态路径；它不是 free-generation policy gradient。[P34、P38、P42、P53]

独立 prompt 39 bytes、seed2942、生成64 bytes 的原记录使用同一个选中 checkpoint；逐步复用 state 且没有 template/echo decoder。这里本轮只核其完整 JSON 及来源，不取得私有逐 byte 输出，更不把有生成 artifact 等同于语义文本质量。[P14、P33、P36–P39]

不利比较：test byte NLL bigram 2.2894023730715856 < HCSN mean 2.4387575062875144 < HCSN entropic 2.4770171687288105 < GRU 3.044942008429286。正文保留这一顺序。entropic beta2 是静态 minibatch 风险训练，不是递归概率约束 G+ 控制器，也不是统一 NDU 训练已闭合。[P34、P52]

### 2.2 图像与语音

图像资格中 donor/state-only/reload 误差为0，8个训练资格样本的 state-swap 输出最大变化为 0.606009840965271，输入垂直翻转同时改变状态与输出；四个实际 state 导数和输入/encoded 导数都非零。该组 8 张资格样本不同于 README 的 256 张测试集合；不能把两个数当同一实验统计。[P29–P32]

旧图像完整测试报告：HCSN MSE0.06473536，MLP0.07458503，train mean0.08733331；但 class8 HCSN 更差，HCSN 的单次训练/验证 wall 约 MLP25.4倍，dense MAC约4.74倍。原封装还因私有 ZIP 超4MiB失败，之后机械分片而没有科学重跑。这些是已归档报告中的结论；本轮没有把其完整24成员公共ZIP及全部逐图张量再次独立读取。[P29]

语音资格中 swap 输出变化 0.006078315433114767、time reversal 输出变化0.10725018382072449，四个 state 梯度非零；16,499 padding samples 被更改后 output/state 差为0，padding input gradient为0。它确认代码用最后有效 cache，但没有证明短 state 保留足够语音内容。[P48–P50]

更关键的不利结果仍成立：旧测试 HCSN normal MSE0.000222959502 高于静音0.000155624834及train mean0.000182085153；state-swap MSE0.000222957361略低于正常值。全零 state 产生很大误差是分布外干预，不能抵消 swap 不支持内容效用的事实。静音/平均波形应保留为未来同任务的可行输出，不得从动作集合中删掉来制造模型胜出。旧 V1 首次 forward 的 dict-index TypeError、0更新，与 V2 仅修 cache 索引后成功均需保留；本轮不重跑任何波形或上游代码。[P47–P50]

### 2.3 视频

视频四个 context frame 的保存绝对输入梯度均正；对 HCSN2993，保持最后帧不变时 reverse/swap 过去 context 的输出最大变化分别约0.01207376/0.08223185；移除 neural state 变化0.03585419。选中 step400 后的 head 并非初始零 head，因此本条路径有实际 learned residual，不是只复制末帧。[P54–P57]

必须同时保留：selected qualification 的 `restored_in_fresh_model_object=true`、`restored_in_fresh_os_process=false`、`raw_context_passed_to_resume=false`。本轮 checker 严格保留这个区别，不把同 OS 新对象恢复称为独立 OS 重载。[P56]

旧测试两 seed 的 HCSN 均优于 copy-last-frame，但 MLP 的总体 MSE 更低，梯度更新时间约快9–10倍；6个测试 capture 与重叠窗口不能冒充大样本独立泛化。后续 VideoAdapter 的真实 owner 事务是另一层资格，不能由这份训练报告自动推出。[P54、P27–P28]

## 3. 从模型到实际 owner，再到 NDU 计划

### 3.1 已实现的物理执行顺序

P16 单模态 OwnerProcess 和 P26 JointForward 均将事务准入放在真实模型调用之前。JointForward 的关键顺序为：

1. 读取当前 controller/member frontier；核绑定与当前 payload digest。
2. 对合法 action 报价；仅 initialize 接 raw input，后续 generation 禁止再次输入外部 raw。
3. `owner.admit_batch` 固定票据和资源。
4. `adapter.execute_admitted` 真正调用模型；核 observed_cost、状态、emission dtype/bytes/history。
5. 计算下一 controller；将 member state、controller state 和 outbox emission 一起 `complete_batch`。
6. 只有确认 commit 后才更新本地 frontier、返回输出。执行/序列化失败显式 fail；commit ambiguous 则失败并且不自动重算。

上述是已读源码的控制顺序，不是本轮新一次 owner 事务的实际证明。保存 outbox 与本地 commit 也不等于外部交付 ACK；源码本身保留 `external_delivery_acknowledged=false`。不能把 native 返回数值表当成物理模型执行授权。[P16、P26]

P20 FourRegistry 组合三模型 store 与单独 VideoStore，锁 exact input/generation/source。它明确 `independent_requests=true`、`shared_semantic_context=false`。同一 owner 同时持有四种请求，不代表四个输入描述同一场景，也不是联合 encoder 学到共同上下文。

### 3.2 两个已存在但不同的控制层

- P21 `functional_joint.py` 是固定32轮、44个模型动作的功能组合，明确不导入 NDU 数值 kernel。它证明接口可按既定表推进，不能称为价值优化。
- P22/P25 的 `FourModalNduJoint` 会构造固定36-slot、2478 progress-state、7844 service-edge 加2415 wait-tail 的 quotient 图，调用一次独立 qualified native solver，并将完整 plan TSV 持久化。后续每一 slot 从同一保存表取 action，进真实 JointForward 执行；deadline后 stop未完成成员、cleanup、close。这里结构数是源码固定门，本轮没有再次执行图构造或 solver。[P19、P21–P25]

P24 原 native 调用持有 binary/source-freeze/qualification/seal 四类绑定，要求独立39valid/24malformed/85exact/87decimal资格以及完整图数值 gate，再核完整输出，失败不免费重试。该机制体现有真实外部 planner 接口，但本轮没有取得那份 ELF 的完整字节或复核所有原 qualification 成员，故不新增 native 实际准入。

这个 NDU graph 的 payoff 是已声明的 completion loss、holding/resource/dispatch/setup/cleanup fee，动作后继是确定 progress；其代码明确 `deterministic_quotient_variance=0`、`no_output_quality_training=true`、`generation_graph_only=true`。它不会因为碰到真实媒体 adapter，就自动成为根据真实内容质量优化的共同四模态 law。原完整 setup 的价值还可能比简单固定优先顺序差：P18 保存 NDU full约−0.295009，而最优已登记固定优先约−0.294823，劣势约1.86242e−4；不能只比忽略setup费的局部目标。

### 3.3 canonical 路径与冻结闭包

固定 d60 的以下两条直接 file 请求返回404，原响应已保存：

- `research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_joint_v1/functional_joint.py`。
- `research/ndu_portfolio_continuation_20261229/natural_inputs/video_forward_owner_v1/video_adapter.py`。

同字内容却在 `natural_inputs/four_modal_baseline_setup_v1/frozen_repo/<原完整仓路径>` 存在，且本轮已从根树证明 P20–P28 的确切位置。因此是 **canonical 安装闭包/路径恢复问题**，不是“原实现不存在”。P20 的五个已读关键依赖正文 hash 已逐件核对；其余 SQLite owner、codec、资产验证闭包不在本轮全文范围，须沿之前已冻结227闭包报告或在新安装中精确补齐，不能只靠这五项 claim全227已重新审阅。

前次227映射“53同字、174缺 canonical path”继续是前次完整映射的结论；本轮没有逐项重查227，所以不将两条新404冒称新的227完整清点。研究分支的 canonical restoration 也不会因为被发布就自动出现在固定 main d60。

## 4. Rust MP1 与自然模型之间尚未闭合的接口

P01 是 `hepta-agentd/src/research_joint_portfolio.rs`：显式研究 opt-in、DENY_ALL native权限、固定模型/目标/资源绑定。P02 二进制只把 stdin/stdout 接 P03 的 MP1 TSV。P03 接 INIT/CHOOSE/REFINED/EMITTED；完整动作表和数值由 caller提供，refine latent和emitted hashes也由外部提交。它没有在这些入口里实例化 PyTorch 模型，ACK 也不能独立证明物理模型发生过。[P01–P03]

现有实际 Python FourModalNduJoint 是另一套 `HEPTA_PROGRESS_TAIL_NDU_V1` 数值接口；不能把两种 TSV 或事件顺序互换。源文件存在的事实解决了“能否追到外部 driver”的疑问，但不解决 ordinary默认接入、跨进程tensor传递或共同风险profile统一。[P22–P25]

| 项目 | MP1 固定 seam | 真实四请求 owner |
| --- | --- | --- |
| dense MAC | 总351,232，最多2refine；decoder固定向量[6656,69632,53248,200704] | 最大完整四请求4,726,272，单文本initialize1,048,576 |
| state/推进 | 固定研究latent与protocol | text自身byte回灌、image一次state readout、speech最后有效frame、video自生成frame推进 |
| 数值来源 | caller supplied完整动作值/外部ACK | 单独 qualified progress-tail native，完整计划保存在controller |
| 价值对象 | 原固定profile，不由本轮重命名 | 独立请求的完成偏好及明确费用；确定quotient方差为0 |
| 默认应用接入 | 明确opt-in | Python研究owner，需要精确依赖/输入/权重/环境 |

单图像总 MAC312,832虽然小于351,232，也不能据此满足 MP1 四模态 action、模型、latent、预算绑定；语义资格不由一个数字相容推出。

## 5. 最短真实接入建议

### 5.1 首个可复核通路：单 checkpoint 文本 owner

最短 source path 是 P33 `infer_text.py` → P14 `decode.py` → P51 `text_models.py` → P58/P59。它只需一份已经有身份的106,905B trained checkpoint和一个明确UTF-8 prompt；无需加载四个模型来证明“当前输出来自真实连续状态网络”。若要保留事务边界，则使用 P16/P17 的已有 text adapter，而不是新增一个模拟回执。[P14–P17、P33、P51、P58–P59]

下一次独立任务应冻结：同一模型与config、checkpoint完整SHA/bytes、prompt完整字节、seed、生成长度；新资源profile完整计入prefill+每次advance+sampling/state/serialization/owner操作及wall/内存。保存 initialize→readout/advance→terminal 的真实owner/outbox原件；不允许把新任务当作旧MP1资格，也不借用已失败/unknown作业的结果。这里仅给实施建议，本包没有生成可派发 normal 或执行该任务。

### 5.2 最短严格 state-only 检查：图像

若首要问题是“decoder是否确实消费连续状态”，图像模型更直接：无raw旁路的128维state-only decoder、固定一次initialize和一次readout。可复用既有 trainedcheckpoint、固定像素输入和原预登记state干预。未来若重复，必须完整保留正常、swap、zero的各自输出和同一目标误差；不能只保留“输出发生变化”。原公开记录已提供有限正例，本轮不把它算作新干预。

### 5.3 四请求 NDU 的实质下一步

应先恢复已锁的 frozen_repo/canonical 源闭包，精确绑定四份真实训练权重和四份输入，沿已有 FourRegistry/JointForward 而不是重写模型数值核。新profile须明确：四请求是否仍独立、哪些state属于controller可见信息、completion loss是否仍固定、内容质量如何进入同一个效用和同一资源/时钟合同。若只是复用旧确定进度图，就应保持这个有限声明；要变成内容依赖的控制，需要独立登记新的观察/生成law/可用动作和质量目标，不能事后用test挑参数或直接把NLL/MSE混作同尺度NDU。[P09、P18–P28]

已有24次更新/384反传、content NDU梯度、belief28与HCSN连续控制的其他实验并未被本轮“没有重新读取”否定。P12报告的28 forward/0optimizer与四自然模型训练也不同；本轮不替这些独立任务新增实际批准。下一步应在明确profile下接已有真实路径，保留弱语音等不利结果，避免再用 feature-only例子充当所有自然媒体的代替品。

## 6. 本轮验证、未覆盖内容与原件维护

`VERIFY_SAVED_RELATIONS.py` 是独立stdlib脚本，不导入任何生产者/模型/reader。它完整读取59个已取回的文件，核Git blob及SHA、8份text科学源、6条完整logs、checkpoint/source/config/选择关系、有限state/gradient字段、视频fresh-object范围，以及自然资源literal。结果为595条保存关系通过，71,846B结果的SHA256为 `6f84262d133f239467056747f4b978a7f1cdbee2e17b698755b5817a3bba596a`。这份“通过”仅属于保存关系核验。

初版独立脚本在最后一项读取 `PROFILE=dict(...)` 时，因为只支持AST字面literal而发生KeyError；旧脚本与失败exec完整保留，修订只增加限定的 `dict(key=literal)` AST解析，未执行任何被审函数。第二次完整保存核验成功。另有只读metadata汇总中的set JSON与旧readset字段名显示问题，属于审计准备的表示错误，未修改原件、模型或数学结果，亦不算被审项目失败。

以下范围明确未完成，避免把有限读取扩成整体资格：

- 四份私有权重、原像素/PCM/JPEG/全部生成tensor的下载、反序列化、CRC或新的模型重载。
- 图像24成员/语音27成员/视频59成员完整旧公共ZIP，以及全部测试逐项误差的再次独立全读；本轮读其完整README和选中关键原始JSON，准确区分来源报告与本轮595条关系。
- 原provider H normal/start/status的全生命周期重建、当前远端资产是否仍存在、当前环境与新owner运行。
- SQLite owner与所有动态依赖的本轮全量语义审计；只读本报告明列的bridge/control/model关键路径。
- main d60之后的变更；默认Agentd新接入；HIA native新的adopt/evaluate；训练/泛化/完整PDE或BSDE收敛。
- 为提高审计百分比读取前415叶差分中的无关binary。旧整树覆盖与本轮语义覆盖始终分别记账。

本包不修改main、研究ref、旧冻结审计或任何actual，不调用H、不执行项目或科学函数；仅新增只读审阅原件、两份metadata/saved关系脚本、报告和独立交付清单。

