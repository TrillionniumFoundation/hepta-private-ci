# 新 KL 参数取得 adapter：独立静态审阅

## 结论和实际范围

完整阅读三个模块、DESIGN、资源说明、pending输入及来源清单；另全文阅读冻结 `kl_io.py`，对读 `run_kl_comparison.py` 100–155行的父模型绑定和patch/manifest生成。未发现阻断所述参数取得逻辑的数学、位转换或布局错误。此结论是源码静态接受，不是合成资格通过，也不是实际checkpoint或新KL参数已取得。

本轮0模块import、0测试、0真实checkpoint/数组/NPZ读取、0fetch、0模型或纯核调用；没有修改原源或已冻结science/auditor。源码文本及JSON身份元数据的读取、hash和报告保存仍有实际工作，不能称总计算为零。

| 原源 | 字节 | SHA256 |
|---|---:|---|
| checkpoint_layernorm.py | 11548 | 6ff2da3011c24d0023a1429c607081313a2ae12e84ee85f173872c4f3955164e |
| new_kl_parameter_patch.py | 10250 | ada49c9fd0b7fbf9bdb56c36708f9fd0749bddfbba19e73aa0220f5e5755bd99 |
| acquire_parameters.py | 4101 | 5711f6d2f67ea0d0749edf9e4c04dfb0407239c7105ced024c381fe62cc67662 |

原source-review freeze：1703 B，SHA `bafcc572f5c65c6e32a9a1c99f4c40f041e0b781a5a44f0c3da12a1f0d74a9e2`。完整输入身份与前后比较另列。

## 1. Checkpoint 布局与同流绑定

只接受明确绝对路径；末级O_NOFOLLOW、普通文件、固定28143920B及fd/path身份门相符。8B长度前缀和≤65536B header纳入同一完整SHA流。JSON递归重复key、浮点/非有限、超长整数、错误字段/shape/dtype均拒绝；每tensor范围与元素字节数核对，排序后无重叠、无空洞、完整覆盖payload。

76项是**数量门**，不是另列76个固定名字逐一比对；两个目标名字和shape明确核验。其余74项的真实身份由最终固定整文件SHA绑定，不能把count门本身称为完整roster枚举证明。真实文件是否符合这个窄格式仍需未来被允许的读取，当前没有观察其header。

捕获区间从同一已读raw chunk切片，所有文件字节进入一个完整SHA；两个目标最多保留1024B。完整SHA、EOF及前后fd/path元数据成功后才提升参数。没有“hash原件后另开文件取参数”的来源窗口，也没有把其他74项物化成数值数组。其数值有限性没有重新验证，文档已明确限定。

完整SHA在这里是固定文件身份依据；前后metadata相等不是第二次完整hash，也不是对任意恶意宿主程序的隔离保证。只读提取还需要root提供真正存在且授权的原件路径，源码中的云cache路径不证明release后仍可用。

## 2. F16 精确提升

normal half的F32指数E+112、尾数m<<13与原值逐位精确对应。subnormal令k=floor(log2 m)，F32指数k+103、尾数(m−2^k)<<(23−k)，重建值为m·2^-24，不经过浮点舍入。m=0保留符号零，E=31全部拒绝。F32路径拒绝exponent255并保持全部原位。

因此0x0001→0x33800000、0x03ff→0x387fc000、0x0400→0x38800000、0x7bff→0x477fe000的文中例子均可直接由位式推出；本次没有运行这些例子。最终各512B还必须匹配已记录promoted-F32哈希。来源dtype从header核验，不从config的torch_dtype猜测；也没有从tensor SHA反造参数值。

## 3. 新 KL patch 与冻结 writer

核对的writer为 `kl_io.py` 6976B/SHA `9ae8514dd2ccdbc0a9995d9bab302b7a26267689b66df9d0ace1c73955818db2`。其固定顺序、NPY字典repr/16字节对齐、little-endian dtype、1980-01-01日期、ZIP_STORED及无extra/comment，与reader逐字段合同相符。manifest生成段的键/数组身份/父head/checkpoint/capsule/source freeze也一致；科学freeze当前原字节SHA为 `641a4ae2712e0d3ee15cebd33ea4c63a2ee7dfa8c9a97a741444b8ae5203cbf1`。

读前需要独立外部manifest、patch、candidate rows三个pin。manifest至多16384B、patch至多3802B；全文件pin先核，随后校中央/本地记录、文件顺序、各偏移/大小/CRC和严格NPY头。local从0开始连续到central，central连续到唯一无comment EOF，排除前后缀/缝隙/重复member/descriptor/压缩/zip64扩展。三个payload的SHA、固定row IDs以及父行SHA再次绑定。两份head共768个F32 word逐个有限性检查，不canonicalize signed zero。

creator version、central internal/external attributes未被强制为某个唯一值。它们不用于取值或文件提取；文档对external属性已经解释。这里应称参数布局与内容规范，不应扩称所有ZIP元数据字节只有一种合法编码。实际归档仍由外部完整SHA精确固定。此项不造成参数误读，也不要求为现有writer补S_IFREG而拒绝合法源。

## 4. 组合与数学核边界

组合器先验证新KL patch，再读取checkpoint，正确避免缺少新候选时先做28MB读取。无V3回退、隐藏fetch、输出文件写入、模型实例化或纯核调用。四个输出buffer的名称、长度及顺序与整数核一致，总4096B；但这一数量不是来源文件I/O成本。

返回的`core_binding_created=false`与`invariance_independently_verified=false`符合实际能力。真实执行前仍需逐字段核同一sealed新KL实际记录和独立audit、76项父身份、只改指定三行、全部50301 outside/body/bias不变、LayerNorm轴/方差除数/正epsilon/温度1。四个buffer或非空evidence SHA本身不能证明这些条件。

即使实际提取成功，也只取得理想LayerNorm包络所需参数，不自动产生全前缀native eta，不把样本残差或metadata pin当成native总体KL保证。

## 5. 失败记录和资源账本

单次read≤65536B；文件正常返回/hash字节上界28164106B=28143920+16384+3802。每文件EOF最多另请求1B、成功必须返回0B。checkpoint header已经包含在该完整文件流内。两LN最多256次值提升/保留，head768次有限性检查；完整参数输出1024个F32 word。

`input_file_bytes_hashed`统计三份完整文件流。header摘要、所选原始tensor摘要、promoted tensor摘要、三个NPY payload摘要和CRC属于额外内存计算，不包含在该数里；不能将此字段解释为所有hash/CRC处理量或物理磁盘I/O。未来operator的完整CPU/wall/RSS应覆盖这些工作以及解析、来源文件、日志和纯核；目前没有任何实测时间。

子trace在调用前挂到父trace；读尝试/返回/返回字节、hash返回/验证、数值尝试/返回分开，失败不会伪造aggregate完成数。read_piece在os.read返回后立即登记字节；正常close失败令操作失败，异常路径close的OSError单独保留且不覆盖原主异常。进程强杀或无法再写trace的故障仍依赖外层回执，源码没有保证这类故障的完整Python记录。

当前没有执行operator或实际请求。拟议1CPU/256MiB/30s wall与5s cleanup只是设计，需要将CPU硬门、进程/输出门、source/request/输入pin及create-only输出冻结后，由根单独准入。拟议新增合成资格还未编写或执行，本peer不将手算位式替代它。

## 最终意见

无本轮需直接修改源码的实质错误。可作为后续新增有界合成资格和参数来源adapter集成的静态依据；**不能据此启动actual**。现存checkpoint路径、三个新KL pin、已核不变性证据、资格及有界operator仍未闭合。原源码/文档保留不变，审阅来源与原件快照已另行封存。
