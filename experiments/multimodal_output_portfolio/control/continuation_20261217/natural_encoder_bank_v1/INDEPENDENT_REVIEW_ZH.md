# EPIC16 自然媒体与 64 次 encoder bank：恢复原目标后的独立静审

状态：PASS_STATIC_FOR_CORRECTED_SOURCE / EXECUTION_AND_INPUT_ADMISSION_PENDING。
本审阅只对下列固定候选的源码、公式、数据流与失败边界成立；未执行 AST、import、解码、模型、RNG、训练、H、测试或 refs 操作。
ROOT 报告原 EPIC GET 在共享 840 秒截止后 exit1，仅 3 个完整文件；本审阅未独立收取该实际回执，因此该状态明确来自 ROOT，不能替代未来 16 原件准入。

## 1. 实际阅读范围与固定身份

全文读旧四新源 901 行和复用 codec 194 行；再全文读修订后的 media 264 行、prepare 176 行、最终合同 85 行、closure 75 行、plan 103 行、差分记录 81 行及原规范 106 行。
最终四新源合 941 行 / 49,967 B，连 codec 共 1,135 行 / 57,760 B；这不是全仓语义审计。
原 cohort manifest da04、实际版本 lock、相关原目标设计全文已读；本次对旧 consumer、first12、GET 的补读范围分别为 1–231、146–341、1–100/149–200/219–307/348–382，未把局部重读冒称三件本轮全文。

| 最终对象 | Git blob | 行 / bytes |
|---|---|---:|
| epic_bank_support.py | 596b95927f701b6469535990a843d64197625f70 | 172 / 6452 |
| epic_media_windows.py | 474b546b1be1fb1d3b3b21bed0b961f948c4d9bc | 264 / 14644 |
| prepare_epic16.py | 564291c07037c35d0d3ec68b68c1d516a5631c64 | 176 / 9551 |
| encode_epic64.py | 22249997742a955bb436b7a5866dda7aed898759 | 329 / 19320 |
| neural_media_codecs.py | 7f2c83f45169bc53bdc63029402d00bc070f9ceb | 194 / 7793 |
| 原目标规范 | 2e045f18b4221908e2aed324526cf4a88316e720 | 106 / 13950 |
| 最终合同 | ecb47747849f694add3acc269f352b9b1740931d | 85 / 14649 |
| 最终 closure | f2458b87f26bd76ca66314166364bca6a91dbf3a | 75 / 2757 |
| 最终 plan | 366f5aa196daf1cfa86abfe3ba837be79bde5823 | 103 / 4257 |
| 作者差分记录 | 08e007adc0477cfe98f8bce44acfb765e8443996 | 81 / 3116 |

逐字从 Git 取回后，独立重算全部最终 blob 的 Git SHA1、SHA256、bytes、行数；5 源与 closure 全等。
closure SHA256 为 0f301a5cd2d19025ed941f2ebb338a4031e7d8803e95be7c2bc149f81c5669df；P/E 和计划三处绑定一致。
独立用 5 个明确文本块重构 media、两处删除/参数替换重构 prepare，均与最终全文逐字相等；作者各块 before/after SHA 亦匹配。support、encode、codec 未改。

## 2. 四项真实冲突已在实现中修正

原未执行草稿的 nearest frame、BILINEAR、nearest PCM、32768 比例由 ROOT 指出违反既定目标；不能作为通过版本，也不能通过改写目标合同消除冲突。
本审阅实际全文读取原规范 §3–4，并逐式核最终实现；以下结论只绑定表中修订源码。

帧查询使用精确 PTS×time_base。严格递增顺序中，仅在观察到右侧 frame 后处理 query；previous 是最大的不晚于 query 的已观察 PTS。query 恰等当前 PTS 时等待下一 frame，最终仍选该当前帧。
要求真实正 duration，effective_end=min(当前 PTS+duration×time_base, 下一 PTS)，并核 PTS≤query<effective_end；缺右侧帧、缺 duration、空洞均拒绝，不用平均 fps 推断或 nearest fallback。
选中 PTS 必须在固定一秒窗，右侧 PTS 必须在 action 内；这是比原仅 action 支持更窄的准入域，可能拒绝真实片段，不能事先保证 16 条通过。接受时所用时刻均在原 action 内，保完整覆盖区间和左右 PTS。
RGB24 转换后直接索引 min(W−1, floor((2j+1)W/64)) 和高方向同式；输出 32×32 原像素，索引全留存，未调用 Pillow 空间 resize。
PyAV RGB24 转换及颜色属性另记；此固定低分辨率变换不证明颜色/语义无误差或自动处理 display matrix。

音频 source frame 的 PTS、sample_rate 和 samples 决定连续 native 网格；缺音轨、间隙/重叠、rate 改变、支持不足均拒绝。
x=(query−origin)×rate 为 Fraction；left=floor(x)，alpha=x−left，alpha=0 时 right=left，否则 right=left+1。每个 query 的真实两端都逐一检查在一秒窗内，故也在原 action 内。
原生 rate≥32000 与输出 cell midpoint 保持该支持约束；代码仍实际检查，未仅用一个理论误差阈值代替。exact 坐标/权重由 origin、rate、query 公式及贡献帧累计 index 完整重建。
F64 算术均值、线性插值、clamp 后 ×32767 与 ties-even rint 均明确检查 finite；我提出的“源有限但平均/插值溢出后被 clip/astype 静默合法化”问题已闭合。
PCM 写 little-endian signed16，范围 [−32767,32767]，与既定 writer 同一比例。F64 插值并非严格舍入区间；线性插值也不是抗混叠滤波，二者在合同保留。
源 PCM、中间插值数值只留 hash；完整时间/权重可重建不等于由 hash 重建样本值，独立重评分仍需原视频及冻结 decoder。

## 3. 原件、目标和 actor 接口

P 必须先核全部 16 成功 GET 行、固定 source、原 URL/HTTP200/长度、完整 SHA256 与 publisher MD5，之后才进入任何解码；全部原件及 metadata/source 结束时再核。
当前代码明确要求旧固定 GET 的完整成功 receipt，故会拒绝已知 3 完整/exit1 状态。未来另阶段补齐或合并原件，需要独立审阅 transport→P 绑定，不能伪改旧 receipt 或自动沿用本 peer。
cohort、16 个不同 participant、8 eval/8 train、原 narration、固定窗口和四种破损规则未改。人工 annotation 未经内容核查不等于自然语义真值；更不意味着 IID。
E 复核 P 的两个 ROOT 固定结果 SHA、同一 source closure、全部派生文件及完整 15 模型资产；模型前后各按原 LFS SHA 或小文件 Git 身份核全字节，不将尺寸/metadata 当权重验证。
one_forward 仅收到损坏媒体 bytes、mode 和技术对象；没有 clean targets、ID、split、reward 或未观察 innovation 参数。目标存在同一可信进程的审计侧，这不是硬件隔离证明。
64 次顶层调用及 vision32/audio16/language64 hook 是必须取得的实际证据，目前均未执行。mean pooling、unit normalization、768 F32 words 和下游 4×768 bank 的形状/顺序与既有 consumer 接口一致。
每条原 forward JSON 与 pooled/unit 6144 B 留存，consumer unit 再合 12288 B；processor/hidden 全张量未保存。下游原 reader 仅核 forward-record SHA 的 hex 形状，完整 producer 原件仍须 ROOT 外部准入，未把它写成 reader 自带来源认证。

## 4. 生命周期、资源和未闭合项

P 两次原 MP4 全字节 hash 为 3,912,769,552 B；E 两次模型 hash 为 3,051,621,254 B，另有 load/decoder/forward 成本。
仅 F32 参数 words 已为 2,977,486,048 B，不能套训练 worker 的 1 GiB。host MemAvailable≥8 GiB 是观察值，不是 reservation 或强制内存上限。
两阶段各扣除 bootstrap 已用时，remaining≤576；alarm/checkpoint 不替代 ROOT absolute whole deadline，publication 和 native decoder 的真实终态仍须父监督。
每 packet/frame 的检查在实际 decode 返回后，不能作为分配前的物理内存证明。PyAV/native 版本 ABI 与模型实际运行可行性尚未通过首跑验证。
独立加总文件上界：P 150 完成文件、3,433,184 B<4 MiB；E 295 完成文件、6,513,376 B<8 MiB。trace/JSON 是否实际落在各单件 cap 内需真实运行；不由静态总和承诺必完成。
fresh/create-only 保留完成前缀、pending context/forward；正常异常可记已返回向量，OS 强杀或解释器崩溃不能保证最终 result。归档副本、父日志/清理尚需独立预算。
当前 plan 的 parent_resource_configuration、关键实际结果 SHA 保持 null，ready_for_launch=false。600 秒只是候选窗口，不是已批准新资源或可完成性能保证。
本 peer 未调用模型/decoder/RNG、未运行候选/AST/编译/测试，未接收真实 16 视频、完整模型或 64 forward。没有自然质量、策略收益、总体泛化、训练成功或全目标闭合结论。

## 5. API 核对的有限范围

只读官方 PyAV stable frame/audio/video 文档实际支持 duration、is_corrupt、to_ndarray kwargs→reformat 以及 threads 参数说明；网页当前为 19.1.1pre0，锁为 19.1.0，未把网页当后者已执行证据。
针对指定 19.1.0 Git 文件的三次正常读取返回 404，未计为源码阅读；未改路线取得候选运行证据。
官方 API 链接：https://pyav.basswood.io/docs/stable/api/frame.html；https://pyav.basswood.io/docs/stable/api/audio.html；https://pyav.basswood.io/docs/stable/api/video.html。
最终范围：四项目标偏差与 finite 中间值问题静态闭合；完整输入来源、实际支持/语义核查、独立父资源准入、P/E 唯一运行及原件验收仍开放。
