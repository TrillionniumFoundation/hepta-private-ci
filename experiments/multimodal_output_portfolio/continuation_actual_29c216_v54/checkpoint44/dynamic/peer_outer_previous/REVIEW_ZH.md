# DS outer 独立源码审阅：固定 W 的动态份额有限图

## 1. 结论与准确切点

本次完整阅读作者声明的 **19 个新 outer 模块，合计 158,609 字节**，以及它们调用的 15 个 root 数值/接线模块、5 份父实现正文和原 modal_recording。本报告绑定作者的 **68 成员审阅快照**，不是尚未生成的 DS 最终 SOURCE_MANIFEST。

- 作者审阅 ZIP：786,313 B，SHA256 `538d9e0bdb87fd2ff216e4738784e0ff3a37f5444ba087dfa7248563228ac5aa`。
- 作者 HANDOFF：4,371 B，SHA256 `33dea10972caae0a30cc96c35ce28197fdb730568ae5a9a3324f23672652da17`。
- 同时独立保存的 DS 全目录：721 文件、7,706,168 B 正文；完整 ZIP 7,867,628 B，SHA256 `c5454e5c23c05b1d47df9524a2a5ee5376f29c949e9a0c8239d07f71db46429e`。该目录含正在编写的 saved 模块；保存它们不表示语义审阅完成。

**结论为 CONDITIONAL_SOURCE_REVIEW_WITH_DISPATCH_BLOCKERS。当前 outer normal 不可用于派发。** 两项确定必修是四片运输上限和未修订的 180 秒安装合同。最终完整 MF 与 DS 专用物理 saved consumer 尚未冻结，属于未完成的交付条件。在这 19 个已读 outer 的固定来源、输入和资源前提下，没有另发现一个能由当前代码确定为必然失败的 API 错配。

没有修改作者文件、15 个 root 核、root 的 dsr 数学模块或任何父包。没有导入、执行项目/helper/reader/model/native 函数，没有 H 或 Git 调用。唯一执行是独立元数据脚本：完整字节、SHA/CRC/EOF、AST、受限 AST 字面量比较和普通 gzip 大小计算。源审不替代新实验、完整 saved-reader 或根准入的实际成功。

## 2. 必修与未完成条件

### DSO-B01：4 × 512 KiB 无法运输当前完整读本

`controls/ds_install_source.py:152` 同时要求 len(parts)==4 和 transport≤2 MiB；177 行只收 stage0–stage3；180、183、187、221 行将每片写、读、拼接、终末复核固定为 512 KiB。

作者保存的目录预览 gzip 为 **2,237,829 B**，超过 2,097,152 B **140,677 B**。本次独立 721 文件 ZIP 以 gzip level9/mtime0 压缩为 **2,272,765 B**，超过 **175,613 B**，SHA256 `2885ccca6b0111626c0f626ea7cccd4f6750e0ce6681e04cd3af7ee663e4f650`。两者是不同切点，也不是未来最终 source ZIP；作者预览明确包括工作文稿，不能猜测未形成的最终 gzip 身份。

修正应在最终 DS 安装载体内完成：先固定完整合法源列表，再固定片数、有序覆盖、长度/SHA、整个 gzip/source ZIP/MF、每份正式 stdin。不可截断或省略运行依赖，不能放宽全源验证。本报告保留旧 19 模块及旧 normal 原字；新分片方案必须另审全部参数、stdin 帽和 EOF 链。

### DSO-B02：旧 180 秒安装合同未取得新派发资格

同一安装器 95、142 行 work=180 秒；144 行 CPU=150/180；close≤60、绝对≤240，normal=300。完整安装仍逐文件 O_EXCL 写入、file fsync、全部目录同步、完整二读、源 ZIP 发布。这些工作不会因新 namespace 消失。

已有 **432bec segmented 父源的真实安装失败**：job `1a2c671c941-49c7-208f4` 在 180.05568268796196 秒触发 work 截止；完整 stdout 留下 564 条 durable-written 路径，其中 563 源成员，另一条为安装失败结果。它不是 DS 实际失败，也不证明 DS 必定在同一时刻失败；它证明不能未经新评估原样沿用此安装合同派发。request/start/status/6 页 logs/stdout/stderr 和根观察在本包原样保存。

最终需新的有限安装方案及正式 normal，明确全源/目录/二读上界、独立 work/close/normal 和失败前缀。只调 normal timeout 而保留内部 180 秒 alarm 不会修复。剩余安装恢复如果需要，须独立合同，稳定核全部已有字节、不覆盖异字节、不声称继续旧失败时钟。这不要求改变科学数学或科学进程资源。

作者在报告封存时通知：未冻结 DS 后继已单列 6×512 KiB、600+120/720 秒安装与 780 秒 normal。**该通知不是本报告对新正文或未来最终 MF 的批准。** 旧 4 片/180 秒读本保留，最终只需对这一确定差分与完整新包再次核对。

### DSO-C03：完整物理 reader 与最终 MF 尚未审完

本切点无 DS 顶层 MF，安装 stdin/source SHA/binding/root-review descriptor 仍为 null。作者明示 full_DS_freeze:null，新科学/云准入 null。正在写的 dsr physical/codec/retained/origin/pipeline 不包含在 68 成员读本的完整语义审阅中。

本次只全文审了通用 `saved/dsr_segmented_reader.py`，它与 432bec 原模块全字相同；**它不是 DS 全图资格器**。最终须补全 consumer、所有数据依赖/CLASS_REGISTRY、真实来源和终末 source-after，再给相对本读本的精确差分。不能把本报告填成 full_independent_saved_reader_actual:true，或提前把 whole_new_source_and_independent_saved_scope_reviewed 填 true。

## 3. 语义阅读与全字节覆盖分别列示

READSET.json 逐项给路径、字节、SHA、阅读类别；SOURCE_READSET.zip 保留正文。这不是“全仓语义审计”。

| 范围 | 本次覆盖 | 边界 |
|---|---|---|
| 新 outer | 19 文件全文；三份 source/controls 重复件逐字核同 | 主审对象 |
| root DS 核 | 15 文件全文，全部保持作者保存的旧 pin | 核标签、返回 ABI、关闭和有限计数；没有模型执行或数值重算 |
| 支持正文 | jw_generate、ow_endpoint、ow_contract、原 gc_capture、原 gh_io、原 modal_recording | Row/Recorder/ACK/native 的真实 ABI |
| 13 模板 | 全部 JSON 字段；5 份 install -c 正文等于已读 installer | 不属于实际请求，null/false 未填 |
| joint3e 父闭包 | 619 文件、6,330,639 B，逐项匹配父 manifest | 全字节覆盖，不宣称本轮逐份语义重读 |
| 当前 DS 目录 | 721 文件保存、263 个 Python AST-only | 包含未冻结 saved 草稿，AST 不是资格 |
| 存储继承 | 7 组完整原字或仅 import/身份替换 | 不继承父实际容量、模型或 consumer 成功 |

独立 VERIFY_METADATA_ONLY.py 完成 **718 项元数据断言**。它只用有限 AST 字面量语法，不调用作者 resources()；全部 binding resources、RESOURCE_CONTRACT、MODEL_CONTRACT、布局和 normal header 与活跃 literal 一致。NORMALS_DEDUPLICATED_REVIEW.json 只是可读索引，13 份原模板全文仍保留。

## 4. 来源、导入与 private505

新 key 为 ndu-fixed-w-dynamic-exposure-29c21622-v1；home/data/source/private legacy/science output/未来 reader 输出固定。科学父为 **3e1b9d6a…**，存储父为 **432bec4d…**；父 W/B、integration、derivation、law340 的 manifest literal 独立锁定，不接受任意兼容来源。

ds_sources 在数值 provider 前完整核自己的 manifest 和五父。expose/same_loaded 核已占用模块真实路径，不删除/重载模块或改父 global；明确组合原 hq_live_sources、原 replay bootstrap，最后暴露 DS。CPU/AS/环境、两盘 fresh gate 和 MemAvailable 门在这些数值导入之前。ds_* namespace 避免把 parent jw_* 数学/资源对象替换掉。

runtime_binding 只改变原 B binding 的 legacy_root 物理定位，其他字段逐项相等，历史 B 字节不改。COPY_LEGACY 要求新目标不存在，先完整核 58b6 的 505 文件/7,941,431 B 与有限目录，再写目的地。donor 全部正文先验；新文件 O_EXCL、fsync、显式只读及全读回；最后 donor/dest 全505二读、名称集合、目录稳定验证后才把新目录置只读。有限新目录只关闭一次，不再每文件重复同步全祖先。失败留前缀，不凭 completed-count 收编旧 partial。

ds_sources.after 再核 own/五父/private legacy/旧 A/B/F/replay 与已加载路径。预备成功不替代终末 source 门。

**COPY 来源边界：** ds_make_metadata.draft 第71–77行消费完整 COPY RESULT，核 passed/error/destination/505/7,941,431，但该函数没有读 COPY 的完整 normal/start/status/logs/receipt/archive。它自己注明仅为 source/private-copy 条件，科学 bootstrap 还会重核全源码。因此本报告既不把这一函数夸为完整 COPY 生命周期证明，也不据此制造当前必然失败。根正式准入仍需保全并核实际 COPY 终态/完整关闭；若未来声称 draft 自身完成该全链证明，需增加相应 join。

## 5. 动态 labels、Recorder 与保存 ABI

已追读 ds_experiment→ds_endpoint→ds_generate→ds_transition/ds_mix→ds_codec→ds_value/ds_witness。

- row_phase 显式校验原 `[a-z0-9_]{1,64}`；每行 root/common stencil 前已经设置真实 packet identity。旧大写 phase 和“未设行时产生 stencil”错误没有在这条接线中重现。
- 新 Recorder subclass 先用原合法 4096 构造，再只改该实例为 5376/12288；原 call/snapshot/record、不退款、请求/返回先保存顺序不变。不改旧全局 class。
- codec_hooks 复用原函数对象及同一个排他 global；普通/动态不会各持独立 guard。finally 恢复原函数。
- ActiveStep 在 forward 前登记 owned handle；ParentRow.close 逐项 release，保存剩余 context 和错误，失败不记通过。这是 host 对象，不宣称 public runtime lease。
- ledger 保存完整原 JSON 及64行 typed pages；允许 cap+1 的失败行，不删最后失败请求。
- retention 仅把资源 import 换成 DS；完整 CAS、typed graph、stencil、dense tuple 和 ACK 不减。stencil 固定原768/8000/6144支持并绑定 packet。完整归档另核路径字节帽。

动态节点身份包含真实当前四数组/cache/persistent raw/output/history/cash/entry-paid/flow-reset 时钟。每 flow 四个 drive 全执行；T/A/I/V 顺序四次 RN64 乘与三次左折加，包括零份额；同 held buffer 驱动完整16 q.step，再执行 mask15 四头 ActiveStep。这不是单 kernel 抽样，也不复用末端 sampler 伪装当前状态。

target fence 的时序具体成立：全部动态 bundle/完整 typed prefix/dynamic seal；继而原普通 N2/ordinary seal；再比 source/run/packet/head、durable ACK 与序号，最后一次原 target release。动态 score 复用原返回，不增 target body 解码。普通18 bundle 的全头/全输出/payload 与五个 J/H 词重新回归原 B-after；没有借失败 f4 的 selection。

## 6. 有限计数与结果字段

这些计数来自控制结构，是有限上界，不是耗时或容量充分性定理。

| 项目 | 上界 | 来源 |
|---|---:|---|
| 每行节点 | 1+16+2×3×16+2+2×3×16=211 | root只U；首层0/15可继续或reset |
| 每行 signal/flow context | 5/13 | root+2首层+2reset；1+4×3 |
| 两行 branches/q.step/active | 416/6656/1664 | 每 branch16步与四模态 |
| 并普通 N2 | 440 nodes/6912 q.step/1680 active/1760 payload | 原18 nodes/256步/16 active/72 payload |
| dynamic codec完成行 | 22×422=9284，帽12288 | emit13+reward9；失败最多12289行 |
| 区间工作 | 160点/320次sqrt构造 | 每行≤58，两行116；11聚合×2measure×2种值=44 |
| native | HELLO+8 LIN+8 VJP+QUIT=18，8ctx | 仅原回归 reverse；动态反向/共享WVJP/更新0 |

Store 与 ordinary Capture 分开统计动态/原回归标签，再明确并账。ds_outer_contract.completed 核 schema/completed、六个零字段、单 worker 完整关闭、上述 counts 与 target 一次释放。ds_run 最后取用 accepted_updates 和 finite_qualification.status/strict_dynamic_gain，均确实由已读 experiment/witness 返回。

最优 envelope 与 own-policy 分开递推；选择虽可用 envelope lower，部署值随后必须用自己的所选孩子计算。动态增益是自己 lower 对全部九组 static optimal upper，并要求同 request/同预算/正可达概率的不同份额 witness。过程通过不要求增益为真；重叠、无 witness、static 优势都完整保留。没有连续 simplex 或在线 target-free 资格声称。

## 7. 归档、资源与关闭

DS 保留普通 single-disk ZIP_STORED 逻辑流：35GiB data+16GiB home，总51GiB；总是两个物理文件，第二片即使零长仍存在。不是 ZIP 多卷，也没有第三份全档。

segmented_archive 与独立 segmented_reader 全同父字节；segmented_close 仅 import适配。fd 取得后立即登记、O_EXCL/0600、dev 与 before 观察相接；失败保留已写前缀与不退款高水位。manifest 固定 parts/path/offset/cap/bytes/SHA/token，source/binding 必须由最终 consumer 外层接回。通用 reader 不凭 digest 格式自动证明来源。

归档读取完整 run tree，UTF8名字≤512、成员≤900256、正文≤50GiB。所有 header rewrite/异常 close 先受 high-water 帽；整 logical hash、两片 hash、EOCD/ZIP64、全成员 SHA/CRC/EOF 与终末 token 均保留。尾部覆盖“已有ZIP64 offset但普通32位字段未饱和”及“恰65535成员但无ZIP64”边界。

ds_io.Writer、Store、metadata Store 均在写前预留不退款 bytes/files。run/metadata 路径限UTF8字节和八层。完整 INDEX 余量与失败 INCOMPLETE_INDEX 分开；文件系统错误或 hard deadline 使保全失败时，不会据此报告完整 archive。

科学 work14400、close≤1800、绝对≤16200、normal16500；CPU15300/16200，AS8GiB/normal10GiB/MemAvailable≥10GiB。close 第一次进入后不能延长；hard handler杀已登记worker后exit124。成功必须同时 source_after、typed全读回、Store非failed、native完整、storage身份稳定、archive成功且无secondary error。

home96GiB/data36GiB+256MiB 的 fresh gate、独立dev、inode/FS条件明确；不相加容量，不声称独占。原432bec全链表是条件包络。DS布局明确未来 parent/两frontier消费者必须各有匹配新身份及输出/安装/staging上界；当前physical reader未完成，不能借父 reader 成功宣称 DS 全链完成。帽用于有界失败，不保证所有真实图形一定完成。

## 8. 正式准入所需最小增量

10份normal key彼此不同，均在新DS namespace。producer固定desktop/原interpreter/单CPU/nice15/全offline单线程环境/实际entry和output。5份安装normal的 -c 均为已审15,215B全文，stdin:null；另3份来源/输入/root-review模板未填未来成功。

后续只需明确完成以下条件，不应重复本轮已读无变部分：

1. 修 B01/B02，按最终全MF/ZIP/gzip生成所有有界分片normal/stdin；保留旧读本与父失败。
2. 冻结完整DS物理consumer与数据依赖，连接 source/parent/logical ZIP/真实normal-process-receipt/typed ACK/物理-law-codec-value-witness/source-after；原数学三核或segmented_reader不能代替。
3. 最终冻结后提交相对本报告的精确字节差分，完成新MF和新增consumer的独立审阅。
4. 根按实际原件核source install、private505 COPY完整关闭、原B及reader/F/preparation/current env/native、容量、11 flags及固定key attempts。模板不代填actual。
5. 根唯一派发科学；新DS saved-reader actual另列。过程通过、严格动态增益、科学范围和独立读回是四个不同事实。

本报告为独立 outer 源审；未来科学、physical reader、云、external adoption 与root实际flags都未据此取得资格。
