# EPIC16 固定完整原视频 GET 阶段

## 1. 状态、目的与来源

SOURCE_CANDIDATE_ONLY；未 AST、import、网络 GET、下载、媒体解码、模型、训练或 H 执行。
此阶段只取得固定16个完整 MP4 原件；不裁剪、不修改、不给坏输入换样本，也不改变已冻结 train/eval/participant 隔离。
候选清单 da04c042773e088f0e6a4d17b158d497e5c135c6，37741 B/SHA256 0314e1f1ddef85a20be36131f64d56b3260a69198ade64211c5bbb7a0161f4ed。
实际 HEAD 原 stdout f3424422d680a1f3ebd8c054366038ae1aeabc90，14206 B/SHA256 a5380590eee0b2b6cca1d8cb990f883288f36ea98b9554434951b20025cb602c。
其只读接收记录 7a45cf21fa5919420ea6b1d04a70689d65e67d90，5438 B/SHA256 09530ffd1852b3125dc737a814683a91c7b3cdc06735a584a02d12803ed24427。
原正常请求 2d919666cd84ff6520a3f4dccd3556bbb815984d 已实读：configured host=desktop，原 CPU venv Python3.12.3。不猜 SSH 地址，不更换 host/凭据。
HEAD 已观察16个原 URL 的200、无redirect、长度、ETag、Last-Modified与video/mp4；其旧 H 终态读取仍未权威确认，原 unknown 历史原样保留。

## 2. 固定输入及请求

INPUTS.json 63302 B/SHA256 78771fbdafde9d3c5ca98a141eb7a365d826d63df4e72b6524d312829842d5ce，Git ddcee2c3d83dcfbe03cb70c858ba2872de239b73，封装三份原 UTF8 字符串。
脚本从 stdin 最多131072 B取得该结构，对三原件分别核原字节数、Git blob和SHA256，再解析；不是浮点重序列化原件。
固定 cohort 顺序、URL、publisher MD5逐项来自原清单；实际长度逐项来自同顺序原HEAD，要求全部和1956384776 B、最大341606802 B。
单进程四网络线程，按冻结顺序提交任务。每 URL 至多一次 opener.open(GET)，没有代码重试、Range、替代URL或redirect跟随。
只请求固定公开 HTTPS URL、正常证书验证；沿 urllib 默认正常环境代理，不清空或改写既有路由。不主动读取/修改凭据，不添加账号、cookie、netrc、代理回退或外部下载器。
发送 Accept-Encoding: identity、Connection: close，以及原强ETag的If-Match和原Last-Modified的If-Unmodified-Since；不发送认证字段。
接受响应必须200、最终URL完全相同、单个Content-Length等于HEAD；无Content-Range/Transfer-Encoding，Content-Encoding仅空或identity。
GET 的 ETag、Last-Modified、Content-Type须逐字等于原HEAD；Date可变。服务器拒绝条件请求、修改表示或任何网络错误均记录失败，不放松后重发。
HTTP错误响应仅保留有界选定header/status，不读取错误body。正常网络协议内部的TCP重传不等于程序再次发起GET；open_attempts不冒称抓包次数。

## 3. 写盘、原件身份与失败保留

目标新目录 /home/qian-qi/HeptaRuntimeTasks/ndu-epic16-original-get-20261218-v1/get_01，必须不存在；已存在直接拒绝，不恢复旧partial。
ROOT先仅创建同任务目录及fetch_epic16.py原字节；脚本核canonical路径、源SHA参数及前后原字一致。
CREATE_SOURCE_TEXT_REQUEST.json 使用正常H.text_editor create；其已读接口明确自动创建父目录且文件存在即拒绝。只用ROOT已核的desktop SSH alias，不猜IP、port或新user；不增加纯IO process阶段。
ROOT须随后以binary_read(host=desktop)核真实源字与SHA相同，并确认get_01未存在；此时才考虑唯一GET请求。未从binary_write接口臆测父目录行为，也不使用仅限controller-local的directory_create。
任务目录是当前受信任owner独占路径，不承诺抵御同Unix用户恶意并发改名；没有只读挂载/lease或防篡改存储主张。
每文件先独占创建 media/ID.MP4.partial，64KiB流式读写；仅对实际os.write确认的前缀同时累计SHA256与MD5。写入从不超过该文件HEAD长度。
要求完整body长度和publisher MD5匹配，再fsync；随后独立完整落盘读回，重新算SHA256/MD5及长度/同inode元数据，均相同才rename为ID.MP4。
最终SHA256是此次真实取得原字节后观察的身份，不是预先已知的publisher SHA。publisher MD5只作其冻结原件匹配，不单独充当现代密码学认证。
read1的EOF和长度属于标准HTTP响应body framing；没有宣称检查原始TCP连接上所有后续字节。
错误保留当时partial、写入前缀hash/实际长度与原因；失败partial没有经完整读回时disk_hash_verified保持false，不能拿流hash冒充完整落盘证明。
普通成功/异常每项保留 records/00.json…15.json；总receipt保全部16项及真实open次数，不从分母删失败或未开始的项。
完整成功文件与失败partial都不自动删除。OS强杀、阻塞系统调用、磁盘失败或最终写失败可能无最终JSON；ROOT必须保原H日志、partial及unknown状态，不能据缺失回执重发同科学工作。
没有打包复制约2GB媒体；原件在新目录留一份。该数据阶段无目标评分、样本抽取或模型科学过程。

## 4. 单独明确的资源域

正常 H 请求：desktop、one CPU quota100%、memory_max_bytes1073741824、nice15、timeout_seconds900。
源共享checkpoint截止是模块START+840秒，所有16下载、完整读回和普通检查共用，不按文件重置。各socket timeout≤15秒；ROOT的900秒group监督才是外部终止依据。
初始化import计入H全程但在脚本START之前；DNS、fsync或内核阻塞不被Python合作式检查硬抢占。未声称840秒所有失败回执必发布。
源实际设一核affinity、nice≥15、RLIMIT_AS=(1GiB,1GiB)、RLIMIT_CPU=(840,841)、RLIMIT_FSIZE=(341606802,341606802)；若祖先soft/hard更小，下载前拒绝，绝不提高旧限额。
这是新数据传输阶段的显式大文件预算，不借旧模型/科学门的FSIZE或wall自动扩展；没有模型依赖安装与子进程。
媒体写入总上限1956384776 B；文件metadata总上限1MiB；原输入、源、launch plan、逐项records及receipt均计其中。源/请求在任务根的准备副本另列。
GET body至少约1.956GB网络，加独立约1.956GB本地读回；840秒要求总有效网络约2.33MB/s且还需预留其他工作。本阶段未测速，不承诺能在此预算内完成。
预检free空间须容纳正文+1MiB metadata+512文件系统块余量；这只是当时观察，不是磁盘reservation。16文件块舍入、文件系统元数据和其他任务占用仍可导致真实失败。
receipt和stdout各≤128KiB，单项record≤16KiB，选定header≤2KiB、错误文本有界；stdout只一个最终结构，原失败stderr由H保留。
实际进程CPU user/sys、wall、Linux reported process maxRSS与有效rlimits记入回执；它们不证明独占物理内存，也不替代H终态/group清理原件。

## 5. 验收与下一阶段

exit0且download_verified_all=true只表示16文件的此数据传输门均完成，源未变；accepted/media_admitted/readonly_lease_established/science_executed/encoder_executed始终false。
ROOT另核正常H终态、原stdout/receipt/每文件磁盘身份和完整输出namespace后，才可把这些原件交后续解码观察。
视频实际可解码、音轨存在、PTS覆盖原1秒窗口、4帧/PCM/narration语义、64次自然encoder bank、训练与总体价值均未由下载成功建立。
原清单的publisher路径、两deposit README许可与annotation许可原样保留；本次非商业科研原件读取不换成商业许可结论。
失败后的任何新取件阶段必须另有明确scope/身份与原件保留，不由此脚本自动安排。当前源与RUN仅待ROOT静审/准入后的唯一正常执行。
