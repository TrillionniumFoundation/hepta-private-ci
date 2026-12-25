# 真实 Omni 零权重资格：固定依赖与受管执行候选

## 1. 当前状态和授权边界

本目录为 SOURCE ONLY 候选。只进行了源码/官方元数据阅读、JSON生成与AST语法检查；没有导入候选/第三方模型、安装wheel、构造meta模型、读取检查点张量或提交云作业。SOURCE_FREEZE 尚须审阅后生成并预发布，运行须另获明确授权。

本阶段只有一个 Q 作业：在新的任务专用target安装七个固定wheel，随后只执行一次真实依赖、文本资产、音频frontend与完整meta结构资格。外层实际等待安装及资格进程；不自动重试、切backend或串接全权重加载。Q的成功不能代替后继加载及ASR/生成资格。

## 2. 固定输入和依赖闭包

INPUT_BINDINGS.json 的26个文件共11,236,926 B。包括固定HF revision 2233ee1ae2aa2b63e00466197afdeea0ca9e0901的小源/文本资产、已审v2真实AudioEncoder/Dream补丁、SenseVoice revision b89267fa807589e4cdafce084da4ed022326d062的三个资产、原index与1260键头部、六份streaming候选v2以及原Owner。model_code/__init__.py精确为空，其余均绑定已有字节。没有任何safetensors payload或SenseVoice model.pt。源码和所有输入必须先逐SHA核对且目录中没有未列出的文件，之后才导入。

WHEELS.json只增加到新的private target：Transformers 4.51.3、bitsandbytes 0.51.0、Accelerate 1.6.0、huggingface-hub 0.30.2、tokenizers 0.21.4、FunASR 1.4.30、kaldiio 2.18.1。前五个沿用已通过的小NF4探针；FunASR/kaldiio是本次新资格输入，不称原checkpoint环境。全部只接受官方files.pythonhosted.org的固定wheel与完整SHA，六个有精确长度；kaldiio发布页给出了完整SHA，当前长度未精确绑定，读取上限明确1 MiB并在实际获取时记录长度。下载、ZIP完整CRC和所有单member≤128 MiB均须通过才安装；无sdist/编译/依赖解析下载/额外索引。

BASE_RUNTIME.json固定已经观测到的CPython 3.13.18、Torch 2.14.1+cu130、NumPy 2.4.6与17个基座包版本。显式required imports包括真实torchaudio/compliance.kaldi、所有HF音频源直接需要的FunASR模块及其真实frontend/tokenizer。每个required import异常均失败；模块路径及wheel RECORD的SHA须匹配。八个关键HF/Accelerate/bnb API文件另比固定上游Git blob。目标目录的七个distribution集合必须精确一致；非FunASR新增wheel的有效Requires-Dist也逐项核满足性。

这里的“闭包”是指定Dream/AudioEncoder/frontend/meta路径：完整FunASR eager扫描仍可能报告与此路径无关的训练/其他模型依赖错误，必须完整保存get_import_errors及未满足的全包requirements，不称整个FunASR分发健康或全局pip check通过。此范围不能用于跳过任一required import、代换类或使用空音频模块。构造、BPE/CMVN及真实frontend调用会进一步检查懒加载依赖。未来音频文件解码、AudioEncoder/Transformer forward和生成仍需独立资格。

当前官方TorchAudio安装页说明2.11采用稳定ABI、支持Torch 2.11及以后版本；固定v2.11.0标签内安装文档仍保留较旧的逐版本说明，两份原文均保留。因此不凭版本号宣称不兼容，也不把metadata视为实际导入证明。本候选明确使用基座2.11.0+cu130的torchaudio fbank，异常即失败，不安装猜测的2.14版本或切到KNF；早期考察的KNF元数据只作静态背景，不进入最终七wheel列表。

## 3. 正常导入副作用与作用域

固定FunASR load_utils在导入时执行真实subprocess.check_output(['ffmpeg','-version'], stderr=STDOUT)，自身没有timeout。候选允许这一次精确参数、原PATH解析且未变化的版本查询；不伪造返回、不修改FunASR。正常缺少ffmpeg时其原FileNotFoundError处理保留，因为本Q使用内存波形而非文件解码。存在的ffmpeg二进制先后记录SHA；其进程位于资格leader的同一受管进程组，受300秒资格界和最终清理约束。

FunASR eager扫描可能有其他副作用，本稿不据一个已读模块推断整个包只有一次子进程。Python审计hook拒绝网络连接、其他Popen/exec/system请求或重复ffmpeg请求，并锁存尝试；即使上游捕获异常，最终也不能通过。该hook是本固定依赖流程的范围检查，不是通用对抗性沙箱；真正进程收尾由固定Owner负责。未知的正常导入行为也将成为一次保留的资格失败，不能静默拓宽白名单后补跑。

## 4. 资源合同和失败出口

仅接受Linux x86_64/glibc、断言启用及research-3600s-128m-v1原合同；不修改rlimit、驱动、认证或运行时发布代码。逐项记录实际RLIMIT_FSIZE/AS/DATA/RSS/CPU/NOFILE、MemAvailable、可见cgroup v2各层memory.max/current/peak以及解释器文件SHA。FSIZE须保持134,217,728 B；观察不到的provider/命名空间限制明确为未知。开始前至少4 GiB可观察可用CPU内存及768 MiB磁盘；这不是全权重加载容量结论。

下载工作界180秒，每次网络I/O最长30秒；pip leader最多180秒，Q leader最多300秒，外层工作deadline840秒。deadline检查可能等待当前有界网络I/O返回；owned收尾另保留最多5秒观察、5秒实际wait及5秒adopted drain，最终provider的原3600秒合同不变。每流日志上限8 MiB，七wheel累计ZIP解压长度上限512 MiB，任何单文件/产物仍受128 MiB限制。没有无限等待或自动补跑。

原Owner a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372逐字复用：检查SIGCHLD真实flags/单线程/namespace和初始ECHILD；独占新session leader；持有未reap的leader后只一次group signal；WNOWAIT终态与真实Popen.wait码一致；最后adopted ECHILD才算收尾完整。脱组活后代不受无证据的kill，记cleanup incomplete而不伪通过。日志错误在内存锁存，不能打断Owner清理或生成成功收据。

外层只安装一次，再启动一次Q；安装失败时Q明确not_started，不伪造其结果或执行记录。所有已启动的实际stdout/stderr、wait、超时/cleanup错误、pip report（存在时）、完整目标文件首末清单、源码/输入首末身份和内部RESULT均保存。bootstrap/文件系统错误可能令部分文件无法生成，外部真实非零退出和已有部分原件必须保留。

Q的elapsed_main_seconds不含Python启动与顶层stdlib导入；owned stage计时另包含进程启动、等待和收尾，外部provider还另有排队/调度范围。这些均是资格工作量，不是模型推理latency或部署性能结论。

## 5. Q的数值范围

显式本地DreamTokenizer与DreamGenerationConfig：176264词项、特殊ID回环和固定短文本编码；原文件mask=null与model/default mask=151666分开记录。真实SenseVoiceSmall、SenseVoiceEncoderSmall、WavFrontend、SentencepiecesTokenizer对象及注册表身份必须一致，不能只看注册表就跳过导入。

在no_init_weights/init_empty_weights(include_buffers=False)中构造完整模型：全1260键/shape及8,037,762,367元素、917音频encoder键和4个projector键、无意外共享、所有参数meta；嵌入与head保持分离。仅196个decoder矩阵替换成meta Params4bit。检查29个RoPE F32 buffer及ordinary alias和全部实际buffer清单。

真实BPE 25055项与CPU F32 CMVN[2,560]，真实frontend只调用一次16kHz一秒440Hz、幅度0.02合成波形，保留原dither。要求finite的[1,T,560]及有效长度，不把随机前端数值当质量oracle。全局nn.Module hook只允许这一次真实WavFrontend调用，禁止神经forward；不调用stream_reader/installer，不读checkpoint tensor bytes、优化器或训练。实际调用计数/失败尝试均保存。

## 6. 接口、退出与交付

未来由已审受管入口提供以下argv；路径必须create-only、位于源码/输入根之外：

    python -I -B <source>/run_once.py --inputs <26-file-input-root> --work <new-owned-work-root> --archive <new-evidence.tar.xz> --summary <new-summary.json> --freeze-sha256 <reviewed-freeze-sha> --publication <fixed-Git-commit>

SOURCE_FREEZE schema为hepta.omni.zero-weight-source-freeze.v1，sources精确覆盖本目录九个科学/合同文件及其bytes/SHA，freeze本身SHA由argv绑定。私有target不能复用旧目录，安装使用--no-index --no-deps --no-compile和七个已核本地wheel；不修改系统包。只有Q完整manifest、内部passed、源/输入身份、目标安装文件未变化、两stage真实wait0与ECHILD、日志闭合全部满足时outer拟退出0。最终仍必须取得provider/H真实OS退出收据，内部summary不是外部退出证明。

证据直接流式写小tar.xz，再逐成员读回比SHA并保持源证据字节不变；archive不含大安装目录或wheel副本，包含其完整清单及可复取的固定wheel来源。父级保留原输入包及Git源，当前稿不执行云submit/release，也不读取账户配置或凭据。

Q先独立退出。后继L与固定首调用必须在同一受管进程按LOADING→READY→GENERATING→FINISHED推进：完整四shard SHA/1260键/最终ready日志先闭合，合并阶段结束再取得真实退出；不能在loader退出后虚构仍存活的GPU对象。全权重网络callback、后继完整加载与生成协议没有由本Q获得执行授权，图像/语音输出codec也不在本输入集合。

## 7. 一手来源

- 固定HF源：https://huggingface.co/lijiang/Omni-Diffusion/tree/2233ee1ae2aa2b63e00466197afdeea0ca9e0901
- 固定FunASR wheel与所有新增wheel：WHEELS.json列出的官方PyPI文件及完整SHA。
- TorchAudio现行安装说明：https://pytorch.org/audio/main/installation.html ；固定旧文档：https://github.com/pytorch/audio/blob/v2.11.0/docs/source/installation.rst
- TF量化器：https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/quantizers/quantizer_bnb_4bit.py
- Accelerate meta：https://github.com/huggingface/accelerate/blob/v1.6.0/src/accelerate/big_modeling.py
- bnb统计张量设备：https://github.com/bitsandbytes-foundation/bitsandbytes/blob/0.51.0/bitsandbytes/functional.py
