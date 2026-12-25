# 零权重资格与后继读取的阶段合同（候选）

当前阶段只审阅源码和AST；本文件不授权安装、模型构造、下载张量或任何云作业。下一阶段须把缺失的调用层、依赖锁和真实执行收据一并审阅发布，不能把三个函数直接作为通过资格的 loader。

## Q0：前置身份与有限环境记录

在第三方 import 前核 CPython 及实际模块路径/源码hash，核3份候选、v2模型两源、原configuration/resampler/generation/tokenization源、模型config、全部文本和三音频资产、index与1260-key头部。输入只来自固定HF/SenseVoice revisions；不接受动态main。

保留实际基础包metadata和必要包import错误。仅记录这个作业的RLIMIT_FSIZE/AS/DATA/RSS/CPU/NOFILE、cgroup memory.max/current、CPU与可用主存/显存，不枚举环境变量或凭据，不改变任何资源设置。RLIMIT_FSIZE必须保持原档合同限制；读到更严格上限时遵从实际值。

冻结需要增加的FunASR/kaldiio/前端backend wheel与实际闭包；现有torchaudio metadata不是可导入证明。无安装后catch重试、无自动更换backend、无下载SenseVoice model.pt。若选择kaldi-native-fbank，先明确其版本/hash，实际资格仍记录torchaudio失败和所用backend。

## Q1：真实资产与模型结构

由固定本地包显式导入Dream类；不使用动态远端AutoModel代码。记录FunASR全部get_import_errors，以及本路径SenseVoiceSmall/SenseVoiceEncoderSmall/WavFrontend/SentencepiecesTokenizer实际对象身份。后两者必须是固定wheel真实类。

显式DreamTokenizer只从固定本地资产构造；核176264词项、特殊ID回环、短文本编码有效域。原文件mask=null和model mask=151666分开保留，后继显式generation配置必须自己绑定有效mask语义。

在no_init_weights/init_empty_weights(include_buffers=False)中构造完整模型，独立核全部1260键、每个shape、元素数、917+4音频键、所有参数meta、无意外共享。28个decoder层的七种矩阵共196个；只允许这196个被替换为meta Params4bit。

调用真实音频frontend一次：固定16kHz一秒440Hz、振幅0.02的合成波形；保留原dither参数，不将其随机前端数值当作复现quality oracle。核真实BPE/CMVN、输出[1,T,560]和长度，全部finite。没有AudioEncoder/transformer forward，没有checkpoint tensor bytes，没有模型质量结论。

保留29个RoPE非持久F32 buffer及原alias关系、所有其他实际buffer清单和前端CPU CMVN。构造不能用假参数、空类或跳过有音频键的模块达到通过。首失败留完整诊断，不改case/门槛后补跑。

Q结果必须把源码/资产/runtime前后身份、各计数、实际日志与独立工具OS退出一起封存。仅有内部passed不满足后继门；本候选尚未实现这个owned调用/收据层，也未执行Q。

## L：后继完整加载

只有Q真实通过并重新固定各输入身份、实际容量符合预先定义的预算后才能申请此阶段。四原shard必须各一次完整HTTP200顺序读取，identity编码、正常TLS、有限connect/read timeout、无自动retry；不缓存权重文件，不放宽128MiB FSIZE。

先在内存按固定头部解析，再逐张量检查原BF16与转换F16 finite、按196矩阵菜单量化安装。每个shard完成EOF/精确长度/原SHA之前，它的安装事件均uncommitted；第四个原SHA通过前不允许任何neural forward。失败保留实际已读取字节、已安装键、内存峰值及真实退出，不自动恢复/推理。

最终逐registered buffer迁移，保持原dtype并修复29个original_inv_freq别名；不对整体模型调用to/half。核全部1260参数、完整原四SHA、三资产和文本对象后，最终小日志成功才设置ready。完整报告明确是自定义stream loading报告，不伪造HF loading_info。

Q资格独立作业先完成真实wait/工具终态。后继加载与预先固定的首次推理在同一受管进程内按LOADING→READY→GENERATING→FINISHED推进；READY要求完整四SHA、1260键和最终日志闭合，合并阶段完成后才取得其真实OS退出。内存/GPU对象不会跨进程退出保留。本候选不提供持久worker/RPC。应用层分别记录加载commit、ready日志、生成结果和最终实际wait，不能以内部ready替代实际退出。

NF4安装另逐项核五个QuantState张量的device与packed parameter同为cuda:0，并记录dtype/shape。root-forward hook只是误调用防护，不是任意子模块方法的沙箱；源码固定调用顺序保证禁止提前推理。

## 后续最小真实调用接口

文本接口使用固定tokenizer的IDs和明确有效mask来源；音频接口使用真实frontend生成560维features，再按v2 AudioEncoder真实embed的dtype/device输入。固定短输入、固定步数/长度和保存输出的协议另行预发布；本阶段不决定其生成质量或运行样例。

没有加载图像/语音输出codec，不宣称四模态生成已贯通。此实现只能作为全模态研究的模型加载基础；少量mask更新不自动减少whole-canvas backbone费用。
