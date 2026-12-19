# EPIC16 自然媒体、实际 PTS 与 64 次冻结 encoder bank：恢复原目标合同的候选

## 1. 本阶段对象与真实前置条件

规范性目标文稿为原 `EPIC_CANDIDATE16_DATA_AND_TARGET_ZH.md`，Git `2e045f18b4221908e2aed324526cf4a88316e720`，§3–4；不能以新实现修改既定目标。原901行候选在ROOT静审中发现帧选择、RGB缩采样、音频插值、PCM比例四项冲突，未执行且保留为被修正草稿。本修订逐项恢复原规则，并拒绝非有限的混声/插值中间值。

固定原候选 `da04c042773e088f0e6a4d17b158d497e5c135c6`：16 个不同参与者／原视频，8 train、8 eval；不换样本，不使用 first12 合成行。冻结模型 revision `f9972ac22e696a105c482202646979e33e4b5a1e`，CPU worker 原来源 `addcc972aa8efa5e0e042fc5db1e13fa235c9ec8`，但 first12 尚未执行，不能引用其数值或成本作为成功证据。

截至本修订冻结时，完整视频 GET、完整模型权重、自然 PTS/audio 和任何本阶段 forward 都尚未由本作者观察。ROOT另通知原GET在840秒共享截止失败、仅3个完整文件；本作者尚未读该实际回执，不把通知替代原件准入。当前P会拒绝该失败/不完整目录。未来若另阶段合并16个原件，须ROOT另行冻结完整来源回执及必要的读取接口修订，不能自动把旧失败receipt改为成功。已知权重一次传输在 524178767/1488915288 字节处短读失败；该失败不能被一个非零 hash 或存在的文件代替成功。ROOT 单独执行原件传输、父监督和后续唯一实际任务。本包不下载、不使用 H、不形成可运行的空身份请求。

这里只训练前的确定性数据准备与 frozen feature extraction；没有 gradient、optimizer、自然质量评估或策略改进。所有 `accepted` 均保持 false。准备结果的 `complete` 仅表示该子程序检查完成，不替代 ROOT 所有的终态、资源、来源和收件审阅。

## 2. 两个分离阶段及来源

P：`prepare_epic16.py`，输入原 GET `get_01`、ROOT 固定的成功 receipt SHA、原候选 manifest 和实际 V6 runtime lock。它先对全部16视频核 source/URL/HTTP200/次数/完整长度/MD5，再流式核每个完整文件 SHA256＋publisher MD5。所有16通过后才解码任何媒体。解码后重新核全部16完整文件及输入／源码原字节；不承诺对恶意并发写者建立只读 lease。

E：`encode_epic64.py`，输入 P 的实际 `MEDIA_MANIFEST.json`＋`result.json` 两个 ROOT 固定 SHA、同一源码闭包、同一 V6 lock、15资产 metadata及完整model目录。它要求 P exit0/complete/source unchanged/originals unchanged，并复核所有派生输入、目标、provenance原字节。15个文件必须完整齐全且namespace恰好匹配冻结API；LFS按真实SHA256，普通小文件按Git blob复核。全部资产前后各核一次，不把metadata或者文件尺寸单独当完整权重。

每一阶段 source manifest 的全部5份Python原字节在使用前固定；实际载入辅助模块使用这同一份已核字节。原194行 `neural_media_codecs.py` 完全复用 `7f2c83f45169bc53bdc63029402d00bc070f9ceb`，不改已发布 neural worker。

固定API：`666e56891299a6b1e8bda3674c1d46bca97e3237`，6684 B；V6 lock：`2e57ba51cea8f9188b8099881d92517a9f99a4bc`，2971 B。lock 固定 Python3.12.3、39个实际发行包版本、TF commit `c4c4605f961877852b89b97478536bb3a26b6fd1` 和10个实际TF源文件。E额外重新核10个源的bytes/SHA/Git。环境版本锁不单独证明所有native library文件未被任意第三方篡改；原安装／wheel来源仍由ROOT环境原件支持。

## 3. 精确时间轴与有界解码域

原视频必须实际有且仅有一个video和一个audio流。视频stream `start_time` 必须恰为0；否则拒绝，不自动移动annotation时间原点。源分辨率必须逐帧等于对应官方metadata。PyAV19.1.0、NumPy2.4.6、Pillow13.0.0固定；decoder单线程。任何缺PTS、非正time_base、损坏frame、非严格递增video PTS、音频间隙/重叠均拒绝。

每个video/audio解码器最多8192 demux packets、2048 decoded frames；packet≤8MiB、单packet返回≤64 frames，audio每frame≤16384 samples、channels≤8；外层父内存和deadline仍必须真实生效，这些检查不是FFmpeg分配前的内存证明。一次向窗前0.1秒的keyframe seek；没有seek失败后的另一策略或换样本。

所有时间比较用整数PTS乘精确有理time_base，不用 `frame.time` 浮点秒。以原1秒窗 `[s,s+1)` 查询4个video时点 `s+(1,3,5,7)/8` 和image时点 `s+1/2`。严格增PTS下，选择不晚于查询的最后一帧；必须另观察下一帧，且当前实际正duration形成的覆盖区间与下一PTS截出的半开区间确实包含查询。缺duration、缺右侧frame或查询落入空洞均拒绝，不用nearest、平均fps或另一查询替代。记录选中及下一帧PTS/time_base、duration、完整declared/effective覆盖区间、原尺寸/format/side-data和RGB SHA；所用时刻在原action内，选中PTS还须在原1秒窗内。

RGB24转换由实际PyAV执行且threads=1；记录实际frame的colorspace/color_range和明确的默认转换参数、runtime/FFmpeg版本，不自动应用display matrix。随后直接取源像素 `min(W-1, floor((2j+1)W/64))`、高方向同式，不经过Pillow BILINEAR/任何空间滤波。每帧保存全部32个横/纵源索引。显式rotate metadata非0拒绝；不从此证明自然视觉朝向或caption语义。写出的4fps AVI时点是0,1/4,1/2,3/4，原查询是每slot中点；二者分别保留。

音频取同一原PTS时间轴，native rate限定整数32000…192000，所有贡献frame同rate且连续，实际解码PCM覆盖完整 `[s,s+1)`。planar/packed shape分别核验；支持u8、s16、s32、F32、F64，先按明示dtype尺度转F64，再作channel算术平均。逐源值、平均结果和后续插值/量化中间值都必须有限；溢出、NaN/Inf拒绝，不能经clip/astype变成合法PCM。无音轨不补零，不把audio起点单独归零。

第j个16kHz查询 `t_j=s+(2j+1)/32000`：令精确有理 `x_j=(t_j-origin)*native_rate`，左索引floor(x_j)，alpha=x_j-floor(x_j)；alpha>0时右索引为左+1，alpha=0时退化为同一个原样本。以(1-alpha,alpha)线性插值，坐标/权重用Fraction确定，实际值采用所声明F64运算。每对实际左右样本时间均须在原1秒窗内，因此也在action内。保留每个贡献frame的实际PTS/time_base/count及累计sample_start、完整16000坐标的无损公式、首末左右点和左右索引hash；这些字段能逐项恢复全部左右时间/权重与frame所属关系，不只是一个误差阈值。

数值源样本与插值后F64向量只保留hash，不完整另存；其值不能由hash还原，重新核值仍需原视频及冻结decoder。这与完整保存所有时间坐标不同。最终先clamp到[-1,1]，乘32767，再ties-to-even `rint`，写little-endian signed16；与原生成writer同一比例，值域[-32767,32767]。记录clip数量，不改为32768比例。**线性插值不是带限抗混叠滤波，不保证无aliasing。**窗内支持指实际插值样本时间；压缩codec为正确解码所需的周边packet依赖不被冒称全在窗内。

## 4. 原目标、固定破损与 actor 边界

text是原publisher narration完全不变的UTF8，长度1…63 B，保留EOS空间；不截断、不生成class标签句。image为上述中点RGB；video为上述四帧；audio为上述固定PCM。原目标bytes全部保存。caption为publisher annotation，时间覆盖和真实音轨存在不自动证明caption内容正确。

损坏逐字沿已发布manifest：text保留空白和偶数Unicode-codepoint位，其他变 `_`；image rows8…23/cols8…23置RGB128；audio samples4000…11999置0；video中间两整帧置RGB128。没有RNG或事后按encoder表现选择damage。输入和目标都经过原canonical codec严格解析。

E的 `one_forward` 只收到modality、**损坏媒体bytes**、冻结processor/model等技术对象。它不接收packet/video/participant ID、train/eval标记、完整目标、reward、annotation或未观察innovation。IDs及split只由外层审计拼接；部分caption作为明确的corrupted输入可见是原任务定义，不称无条件caption生成。

派生媒体和模型运行同进程可信代码边界不等于硬件信息隔离。下游actor仍必须沿已审 public history 接线，不能让bank元数据或clean targets进入策略函数。

## 5. 64次真实forward及可接收证据

顺序固定原16 packet顺序，每个text/image/audio/video各一次，合64顶层model调用；实际hook必须 vision32、audio16、language64。每条保留原输入file identity、实际processor tensor shape/dtype/hash、input_ids和attention_mask全部整数、实际tower计数、hidden shape、完整raw pooled与unit 768个F32LE字、单次耗时。

沿原addcc真实ABI：CPU float32、eager attention、`.eval()`、inference_mode、mask加权mean pooling及L2 normalize；每次1×seq×768且seq≤1024、processor tensors≤16MiB、finite/非零/point norm阈值通过。图像/音频/video特殊keys与token IDs必须实际匹配。derived AVI经固定canonical codec解析后给4帧数组及4fps/1秒VideoMetadata；其backend如实标canonical-DIB，不假称此处再执行PyAV。

每个forward返回后立即保存6144 B向量和独立JSON；packet四个unit向量再写12288 B下游embedding。完整forward JSON原字节SHA进入bank，额外保留完整原record路径和vectors身份。processor/hidden张量本体没有全部保存，只有tensor hashes、shape/IDs/mask及完整末端向量；不声称可只靠这些hash独立恢复所有中间张量。

输出 `BANK_MANIFEST.json` 严格兼容已发布 `neural_media_worker.py::load_bank`：四输入/目标、mask、ordered IDs/split、unit words、逐row input/word/forward-record SHA。额外完整record由ROOT外部bank准入审核；原worker本身只检查forward_record SHA的hex形状，此权限边界没有被悄悄升级。

## 6. 有限工作量、真实成本与父监督

P完整原件前后两次hash共3,912,769,552 B读取，另实际decoder seek/packet IO。E模型15文件前后两次完整hash共3,051,621,254 B读取，另完整load＋64forward。744,371,512个参数若全F32，仅参数words即2,977,486,048 B；模型输入、转换临时buffer、runtime/activation另计，不能套neural训练worker的1GiB上限。

两个阶段各接受ROOT在独立进程启动时计算的remaining seconds，范围≤576，bootstrap已经消耗的本进程时间先扣除。子alarm与每个合作式checkpoint只收紧期限；ROOT absolute whole deadline仍唯一权威，尾部发布不能扩父期限。`--remaining-seconds`不是让调用者自行取得新增资源的授权。

拟各自whole600秒、单CPU、parent受控CPU与内存；具体CPU hard/soft、内存上限、日志、cleanup和启动args必须等ROOT读取first12真实成本及可用资源后冻结。**当前没有已批准父启动请求，不保证64forward或P能在600秒完成。**E同原first12观察host MemAvailable≥8GiB，但这不是reserved memory或H/cgroup上限证明。不能因超时续跑遗漏context、减样本、调shape或把首12代入64。

当前神经训练worker是另一阶段：224完整评价树、2016 policy calls、17024实际head+codec输出、16352 leaf scores、28严格8-context interval batches和4个fixed-generator oracle；surrogate前向重建/反向传播、optimizer、参数写盘另计。17份全部proposal/checkpoint至少56,248,716 B，不能只算accepted轮。以上是静态结构计数，既无FLOP→秒换算，也没有其600秒实际通过证据。基础encoder不在该训练循环里重跑；若改成全foundation微调是新目标和新资源合同。

## 7. 文件范围、失败与验收

P输出150个完成文件上界：128媒体、16provenance、4输入原件、MEDIA manifest和result。canonical每context每套至多47,895 B，媒体两套共1,532,640 B；按每trace64KiB、固定evidence caps、两manifest/result262KiB，合≤3,433,184 B<4MiB。

E输出295个完成文件上界：144复制媒体/provenance、5输入原件、64×(6144 B向量+≤32KiB JSON)、16unit bank、BANK manifest和result。按各明确文件cap合≤6,513,376 B<8MiB。实际JSON是否满足每记录cap仍由唯一实际运行检验；cap不扩。没有child自动ZIP，ROOT如需归档应另计归档副本及目录成本，不能从raw cap推磁盘全占用只有一次。

新output root必须fresh，create-only，不覆盖旧结果。正常Python异常保留完成前缀、当前context/forward及已返回向量pending记录；每次写flush/fsync。OS强杀/解释器崩溃不保证最终result存在，父仍须保存真实目录、stdout/stderr/终态。一个成功BANK manifest不能单独提升失败或未知H终态。

ROOT实际验收须同时核：固定source/输入身份、P/E各自authoritative exit0、完整日志与所有原件、P16/context及原视频前后hash/PTS/audio支持、E64/32/16/64真实计数和所有forward/word链、输出字节/文件cap、实际CPU/RSS/wall及group cleanup。不接受自报布尔替代这些原件。自然质量、总体泛化、portfolio改进、decoder训练和部署均仍未由bank阶段建立。

## 8. 本次静态来源范围

实际重新读取原目标文稿2e045f全文106行及§3–4；实际全文读原addcc341行、已发布canonical codec194行、neural worker450行的bank接口及相关调用；完整取读冻结候选manifest、GET402行、API6684 B、V6 lock2971 B。TF固定commit的 `video_utils.py` 60…170行实际确认VideoMetadata为可带任意字符串backend的dataclass、timestamps为frame_indices/fps；未重审全部TF或PyAVnative实现。

官方文档只解释所用API，不替代冻结版本实际验收：[PyAV seek](https://pyav.basswood.io/docs/stable/api/container.html)、[PTS/timebase](https://pyav.basswood.io/docs/stable/api/time.html)、[audio frames](https://pyav.basswood.io/docs/stable/api/audio.html)、[Frame duration](https://pyav.basswood.io/docs/stable/api/frame.html)、[RGB转换](https://pyav.basswood.io/docs/stable/api/video.html)。当前PyAV官方stable网页标19.1.1pre0，实际lock固定19.1.0；候选明确检查timebase正值和属性，不从较新网页冒称19.1.0已实跑。

本作者仅源码写入、纯文本/身份核对和静审；未AST、import候选、解码、forward、RNG、训练、H、tree/commit/ref。媒体或模型不齐时本包保持候选。
