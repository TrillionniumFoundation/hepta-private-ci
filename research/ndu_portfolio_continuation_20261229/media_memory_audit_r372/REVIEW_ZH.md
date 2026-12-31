# 固定85树：媒体与记忆接口新增全文审计

## 结论与准确范围

本批完成20个此前未计入语义覆盖的文件全文阅读，合计151,210原始字节、4,161行、20个不同Git blob。审阅固定在 commit `85f378d4738b655294ff3b31647a2817ba87232c`、tree `eee74624a5298d89daeb1000a3ded54535275ee8`；不冒充后续main。所有完整原文、原Git读取回执、路径/字节/SHA256/Git blob和逐文件语义记录均随包保留。

新增范围分为12个资格实验/示例文件、8个生产媒体接口/表示文件。这里“生产接口”表示源码所在实际接口及调用路径，不表示本轮运行或部署成功。未执行任何模型、编译、测试、原资格程序、H或provider动作；没有写普通Git ref，也没有修改任何被审源。

已读实现确实比空白port丰富：小型记忆实验可训练两头网络、以受限数据选择等容量拓扑、保存全部参数并独立重载推理；MEM-1示例直接调用真实FastMemory接口；图像与音频入口具有实际数据读取、准备、错误表示与上下文接线。但这20个文件没有闭合“真实媒体生成→固定外部质量→完整共同law的NDU credit→受限learner/adoption→下一生产请求”整个循环。它们也没有把原始媒体变成可自主推进的learned typed Z0。

本批确认一处有明确跨文件证据的接口文案问题：`view_image` 的 `original` 描述承诺保留精确分辨率，实际图像准备路径仍按6000维度/10000patch上限处理（MEDIA-01）。未据本范围确认新的阻断性生产实现错误。音频格式验证、前置图像解码资源帽等未闭合处单列为范围边界，不能写成已发生漏洞或已验证端到端安全。

## 覆盖来源和没有补造的历史

选择严格来自 `ROOT_JOINED_COVERAGE/CANONICAL_REMAINING.json` 的2626行。该文件445585 B，SHA256 `f637d67d6e16e2f9b41302fe960d167e6ec03ca0e4b3288714ad26dd8cb3f8d4`。已有汇合账本 `JOINED_COVERAGE.json` 为68168 B，SHA256 `59dcdae76033c7fb954fd78101304023a3a85e6303f5dc6822c2269fc5de8b77`，其声明的固定canonical范围为3898路径、已读1272、剩2626。

本批对完整继承 `FULL_TEXT_CUMULATIVE.json` 的1428行及新汇合58行作路径/blob元数据去重；那是核已读身份，不是重新阅读原1272源。新20个路径和Git blob都不重叠。若以这一固定输入账本合并，本批增量使canonical覆盖为1292/3898，剩2606；这只是本输入基点的可合并结果，未回写Root账本，不抢占其他同期审阅的统计。历史缺失checkpoint 231–297仍不补造；没有“全仓已审完”的主张。

选择表中没有尚未覆盖的hepta-neuron/encoder/cell生产实现，并不等于仓库没有这些实现。那些模块在已有账本范围内，故本批改选剩余的记忆/intuition可执行示例和真实媒体接口，不重复计数已有内容。AGENTS固定blob `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a` 另作为规则上下文原文保留，不算新增20。

## 真实可复用的架构

### 1. 小型记忆训练链是完整的实验程序

`hepta-intelligence-eval/examples/memory_cell_lab.rs` 把7个同目录模块连接起来：TSV输入→分区验证→7个实验臂→bundle精确重载→future-a query导出→独立推理→报告。这里实际导入的模块不含 `faults.rs`；旁支文件系统故障模型不能算作本main运行过的行为。

`data.rs` 把文本变为32维冻结特征：常数偏置、domain指示、30个词hash桶的归一化统计，最多512词。`model.rs` 是tanh隐层加两个4类softmax头，使用两头监督误差和固定学习率0.08；限制rank/cells/weights，并将每一个f64权重按hex bits序列化。不是单纯定义接口，确有参数更新与下一次推理实现；但其结构不是生产HCSN/QVI，也不是媒体decoder。

`controls.rs` 包含4个固定神经臂、1个动态臂、2个非参数检索臂。动态臂的split复制兼容切片、保持参数总数，明确不承诺函数等价；merge用合法训练例重新训练。拓扑候选须满足scope、generation递增、容量相等、训练root约束，且只在selection分区看每domain不退化与含固定存储/路由惩罚的loss。拒绝候选已经消耗的估计工作量仍在同一Meter中。这些是可复用的有限候选、父件不变、分区选择与版本化模式。

成本和目标边界同样明确：Meter是估计ops，惩罚为源码固定启发式；没有真实工作单价、完整联合outcome law、NDU风险/clock/费用一次性绑定。因此不能把选择loss叫作全局NDU学习。采用只更新本实验Arm中的Bundle；没有接生产learner/publication/模型注册和真实下一用户请求。

`transfer.rs` 的独立CLI有实际artifact-only消费路径：读取bundle与无标签query，再推理并create_new输出；撤销视图若提供，与权重分开验证训练roots。但它允许revocations参数为空，依赖外部提供真实当前视图，不授予生产采用权或数据事实权。本轮只读源码，没有重新运行转移实验。

### 2. 外部证据与报告没有被冒充

`build_observations.rs` 可以生成80个小程序、每个运行original+4个修复，用实际编译结果确定唯一成功修复；额外记录一次编译器版本。源码明确这400个case编译调用是生成微基准，不是生产CI历史；秒级时间分组不是新日历holdout。提供的generator commit只做40hex格式检查，单凭它不能认证源版本。本轮没有调用编译器。

`report.rs` 以source root等权均值作joint accuracy，并对7臂×3窗使用21项Hoeffding/Bonferroni区间；独立roots仍是外部假设。它保留NLL/Brier/ECE、latency、检索与工作估计。数值screen可能为true，但最终 `production_qualified=false` 与 `superiority_claim=false` 无条件保留，引用蕴含精度为null，并列出独立快照、真实future窗、来源认证、生产owner部署等缺失项。该边界应保留，不能由审计把实验字段“升级”为生产优势。

`retrieval.rs` 的BM25+冻结特征cosine RRF是有界小语料控制：只用same-scope train文档、ID排序截断、top4标签和引用。引用字符串不证明命题蕴含；它没有访问外部真值或学习NDU。

### 3. 状态与授权接线有真实实现，但示例仍是示例

`mem1_fast_memory.rs` 的有限stdin协议直接调FastMemoryV1的new/predict/update/checkpoint/restore/reset，带snapshot、当前state digest、外部support digest、anchor和sequence；有限长度逐条回复。这展示了实际可消费的状态API。固定fixture的owner/model/adapter字符串摘要不证明模型或样本真实来源，文件首部把训练支持和current cut的可信性留给Python owner。

`faults.rs` 展示独立control fence/revocations与snapshot，不从模型备份恢复权威状态；epoch、CAS、同ID语义、pending split、不可变artifact、atomic rename/fsync和中断恢复均有实现。它要求harness持OS flock，本模块不自行实现锁。不能据lab对象推出无锁并发安全、恶意文件抗替换或生产store已接入。它也不是neuron state/context cache/clock的typed Z0。

两个intuition示例分别调用 `decide_calibrated_v3` 和 `decide_authenticated_intuition_v2`。后者真的构造不同角色证据及canonical payload/scoring/assignment绑定，不是一个永远返回通过的stub；但所有utility、calibration、OOD、source身份是性能fixture。它测试决策门路径，没有运行真实learned scorer、环境质量校准或后续采用。签名相关阅读仅检查功能与调用合同，没有进行密码学攻击或数学弱点研究。

性能口径不能混用：普通fast_gate的request clone和fixture准备在计时/分配差值之外，allocation指标为整数均值；authenticated版本的request/profile clone在计时内，签名fixture准备在外。这些性能门若执行只能说明所选路径的成本，不能替代完整训练、媒体准备、生成、评估和持久化的paid work。

### 4. 生产媒体入口是输入准备，不是生成学习循环

`view_image.rs` 在实际tool handler中先核模型图像能力、detail、环境选择及路径解析；metadata与read均传turn选定环境的sandbox。确认普通文件并真实解码图像后输出data URL，发出ImageView start/completed事件，日志只记URL长度。history拥有集中图像准备，code-mode直接获得原data URL。这是实质的媒体输入工具接线；没有生成或学习行为。

`image_preparation.rs` 集中处理message和tool output里的data URL，按mode/detail使用高图预算或统一预算，记录原始/准备后尺寸，处理失败用明确placeholder；HTTP(S)图像URL直接拒绝。用户图片和tool图片在开关启用时获得独立resize notice。`image_resize_notice.rs` 把结构化尺寸信息渲染为单独developer片段；`unsupported_media.rs` 则以固定文本保留媒体缺失事实。这些元数据有助于避免把“模型见过原始高分辨率”写成事实。

`protocol/local_media.rs` 对本地图片/声音做快照，同一fd上先metadata长度核对、再读取max+1以拒绝增长；图片走图像准备，音频按扩展名选MIME。音频50MiB上限是输入字节门，不是语义质量度量。

`utils/audio/src/lib.rs` 对音频data URL、MIME别名、base64及字节上限规范化，失败保留placeholder；容器duration可解析时按10tokens/s估算，失败回退文本估算，并用32entry缓存。这不是语音内容decoder、语言理解、音频生成或任务质量评价。MIME/base64有效不意味着payload是可播放的音频；本层没有逐样本解码，容器探测只用于token估算。

`ext/items/src/image_generation.rs` 仅定义image extension的输出item/usage-limit failure/可选saved_path和跨TS/serde字段。名称里有generation不能证明实际生成器、质量反馈或learner已接通；status/result本身是String，真实执行仍属于未在本批重审的扩展caller。

## MEDIA-01：original的精确分辨率文案与实际路径不一致

- 固定源：`view_image_spec.rs` blob `f28d9f8b1ab5a2f62be97e04c044699198039e95`，27行称“preserve exact resolution”，69行称“original resolution is preserved”。
- 接线：`view_image.rs` 186–196行把允许的original请求变为ImageDetail::Original并将raw字节交给集中history preparation。
- 实际实现：`image_preparation.rs` 34–41行定义2048/2500与6000/10000两组limits；290–300行对DetailBased+Original以及UnifiedBudget都调用 `ResizeWithLimits`，310–316行明确生成source/prepared不同的resize记录。
- 因此允许original也不承诺任意尺寸原样保留。超过预算的图像可能缩放，这是实现有意资源保护；应修说明而不放宽limit。建议表述为“较高尺寸预算，超出支持范围仍可能缩放；以实际prepared尺寸/resize notice为准”。
- 这是SOURCE_ONLY的中等优先级接口准确性问题，没有复现执行，也不影响“图片bytes先正确进入handler”的源结论。可用已有helper的超限图片fixture检查说明与metadata一致；本批不新增或执行该test。

## 需要保持未知的边界

1. view_image在集中resize之前调用全图解码，本函数没有显式read字节帽；真实filesystem默认上限和image decoder资源规则需由其已审合同或另一次精确caller审阅接合。不能仅从这里宣布安全，也不能直接声称已发生内存攻击。
2. audio token estimator不自行复用prepare_audio的data-prefix/长度门；只有确认实际调用顺序和输入类型，才能判断资源合同是否完整。本批把这标成后续caller检查，未作为已证生产缺陷。
3. 语料commit/evidence/root、MEM-1 support和intuition fixture签名都不能自动变成外部事实真实性或独立质量认证。
4. typed数据结构不等于用户要求的完整初始状态；本批没有“一次编码可变长cache+clock/pointer+neuron state→自主forward不读raw”的实现证据。
5. 本批没有新的实际结果，不将任何静态存在的test/assert/门值写成PASS，也不替换已有强基线与负结果。

## 故障与持久化记录

初次把四个源一次输出时工具显示上下文截断，四件未因此取得credit，之后逐件完整重读。一次本地image_preparation读取在executor重连时失败（transport disconnected/recovery timeout），没有得到source，因此改读此前已完整取回、已校Git blob的缓存原文，没有重造内容。后续root报告/tmp和/dev/shm重置，实际本地检查确认本审计目录不存在；未封存的早期本地“文件容器”丢失这一事实保留。

在继续前先封了14/20真实全文checkpoint与全部20原文/20Git回执：blob `2efe55aa5fbcb7c1426a66ab0c76766ff505882e`，388169 B，SHA256 `b2b72a4c1a9b96952d2d40167ebf5861a4f3922a0d74c3a11ba76f0186efbe85`。整包及43成员回读一致，余6明确unread。随后6件从同一原缓存完整阅读，最终20件的credit来自实际全文，非摘要/扫描。新/dev/shm交付将从完整不可变文本create-only重物化，新的文件身份只记实际，不伪造旧inode/mtime。

逐件详细合同、观察、边界与Git身份见 `SEMANTIC_LEDGER.json`；可供Root增量合并的行见 `COVERAGE_DELTA.json`。保存数据身份复核脚本只做有界文件/JSON/sha/去重核对，不导入/执行被审Rust源码，不赋予自动语义credit。
