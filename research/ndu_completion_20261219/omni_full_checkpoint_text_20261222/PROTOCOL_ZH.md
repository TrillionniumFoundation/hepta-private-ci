# 单 T4 完整 Omni 权重 → 真实文本输出：候选合同

状态：SOURCE ONLY；没有安装、下载权重、模型 import 或新 GPU 执行。此稿与模块供根代理审核，启动器与完整冻结闭包尚待接线，不是已具备执行授权的作业。

## 1. 目标及与原 UNKNOWN 的分离

骨干固定 `lijiang/Omni-Diffusion@2233ee1ae2aa2b63e00466197afdeea0ca9e0901`。目标是同一受管进程装入全部原 checkpoint，196 个 decoder 矩阵采用固定 NF4，其余权重 F16，随后真实文本生成。完整 BF16 模型不与 NF4 声称数值等价。

旧 `de971804-ad8a-4ba9-b07a-44d59444ba3d` 仅收集失败 Q 原环境的 ctypes/pathfinder/ldconfig 元数据；固定代码 `4b8e0e906fe3c5e5faef46c6c042ff2278552ed32de904c5f4b43d533612a9ba`，0 Torch import、0 权重、0 forward。最新只读 status 仍 UNKNOWN/TransportError；本候选不重复其原环境收集、不重交旧 key、不改旧 journal。

新任务建议固定 `sunfo` 一个当前 ready 账号和新的完整权重科学目的。具体 provision/submit 稳定 key、实际 receipt 与代码 SHA 由根审核启动器时一次冻结；失败不轮换账号、不换 key 重试。

## 2. 来源和模态范围

官方模型卡/README声明 text、speech、image 理解与生成；未据此获得原生 video 支持。官网推理还要求 MAGVITv2 image tokenizer，以及 GLM-4-Voice tokenizer/decoder。引用：

- https://huggingface.co/lijiang/Omni-Diffusion/commit/2233ee1ae2aa2b63e00466197afdeea0ca9e0901
- https://huggingface.co/lijiang/Omni-Diffusion
- https://github.com/VITA-MLLM/Omni-Diffusion/blob/main/README.md

本轮只交付 text→text 的真实增量。全部 921 个 audio 权重仍随 checkpoint 正确装载，但不等于已执行语音 encoder/decoder。下一增量是固定真实语音→文字，需实际 frontend/encoder/索引协议；图像需完整 MAGVITv2；语音输出需真实 decoder；视频还需独立时序/帧编码合同。不能把首个 text-only 成功记作四模态完成。

## 3. 四个原 shard，不省键、不拆文件规避限额

| 原文件 | 原完整字节 | 预期 SHA256 |
|---|---:|---|
| model-00001-of-00004.safetensors | 4992396112 | 8b35dfdb5e496fd487d09b57b993bfd42726f8883d8b248c72a9c3e4aa623089 |
| model-00002-of-00004.safetensors | 4991481280 | 87ad192520ebda1eb404f566dea689c95d2e3aa52ea7d1bef508419f2a829e18 |
| model-00003-of-00004.safetensors | 4828352366 | cf26b729c709cfe7d4937b9f8361c079708e8a1bfe8ffa71e85e34e814382b49 |
| model-00004-of-00004.safetensors | 1263460480 | c1110575f31d68d39ddd890f3935971a2c76d8add5e112b2aad9098d34090d43 |

总量 16,075,690,238 B；其中原张量 payload 16,075,524,734 B。固定 index SHA `a04311ad0020b0fcd0f25de48abb2e992e8374ab995282c0be4cec28ea04e0cd`。必须 1,260 键双射，917 audio encoder + 4 projection，8,037,762,367 个元素；四个完整 SHA 全通过前禁止推理。

ROG 目前只在已知任务根保留 headers/index、真实 tokenizer/BPE/CMVN/音频样例；本轮只读检查没有发现这些根或该精确 HF snapshot 的完整 shard，不能扩大为全主机穷尽声明。

复用已审 `omni_streaming_loader_20261221/{stream_reader,meta_candidate,install_candidate}.py` 原字节。`checkpoint_http.py` 只按四个原 URL 整体顺序 HTTPS GET；TLS 验证、无 Range、无自动重试、无 HF/Xet 磁盘缓存。边读边整文件 SHA、逐张量同步安装，临时 RAM 释放后再读下一张量。网络中断不自动续传。

## 4. 官方资源合同和资源账本

当前正式 `research-3600s-128m-v1`：provider wall ≤3600 s，单文件/产物 ≤134217728 B，单协议输出上限 8388608 B。当前 public-ML 仅 600 s/1 GiB 工作文件，仍不足以落盘任一原 shard；CPU private 档不替代本 GPU 合同。不得修改 RLIMIT、拆成多个权重文件、借其他任务目录规避限制。

计划采用上述 research 档的普通网络流与内存消费，0 权重文件；必须由正式 plan/bind receipt 明确回读这个合同。readiness 不是分配或显存保证。若正式接口不允许该内存/网络消费，停止提案，不绕开控制。

GPU 必须实际是一张 T4，compute capability 7.5。先核总显存 ≥14 GiB、空闲 ≥12 GiB；CPU MemAvailable ≥6 GiB、工作盘 ≥512 MiB。参数 payload 下界 6,287,592,062 B（不含量化统计、CUDA context/workspace/激活）。最大原张量 1,263,460,352 B；读入 BF16 与 CPU F16 转换同时存活约 2.53 GB，另有运行库/临时工作区。观测门同时检查进程 VmRSS、VmHWM、ru_maxrss 均 ≤8 GiB，CUDA peak reserved ≤13 GiB，逐阶段/逐张量核验；这些是事后峰值/边界失败门，不冒称能阻止单次分配瞬时超额。

时间分区：依赖与 meta/ABI最多 480 s、完整流式装载截止总 elapsed 2880 s、4 次生成截止 3480 s，预留 120 s 封存与清理。启动器仍应在 provider 3600 s 内关闭；网络 read timeout≤30 s 且检查绝对截止。费用分别记录冷启动、下载实际 bytes、量化/安装、真实生成、序列化/归档和失败清理，不相加嵌套 wall 区间。

## 5. 依赖 ABI 与真实模型合同

预声明 Python3.13.18、Torch2.14.1+cu130、NumPy2.4.6、TF4.51.3、Accelerate1.6.0、BNB0.51.0；沿已有七个 wheel 的 URL/size/SHA 安装到新私有 target，绝不改全局环境。真实新 runtime 不匹配就保留失败，不能在执行后换版本。

已有 NF4 小核在该版本 T4 上实际通过，只是先验兼容证据，不代替完整模型。旧 Q 在 Torch 初始化所需 ldconfig 被其更窄 hook 拒绝，不能冒称旧 Q已过。本完整推理合同须显式允许正常依赖初始化，事前绑定只读 `/sbin/ldconfig -p` 的实际入口与调用约束，保留其它操作的权限边界；不能更改旧 Q hook 或假装沿用其资格。正常 TorchAudio 实际 import/compliance backend 与 FunASR必需子模块必须通过，不能只比版本/registry。

当前尚缺新 runtime 的这组动态依赖身份门与 bootstrap/Owner完整接线。它们须在完整权重 GET 前闭合；不把“将来审核”藏成自动白名单，也不把缺源码绑定的执行视为获准。

真实模型用已审 local-audio V2（仅本地真实 config/BPE/CMVN构造，原 921 audio键保持）；禁用训练，eval/no_grad，未读取数据集、验证目标或测试目标。保留全部meta键/形状、NF4 QuantState设备、RoPE dtype/alias、未绑embedding/head、CPU frontend normalizer等已有门。

## 6. 最小真实输入与对照

UTF-8固定输入：`<|im_start|>user\nWrite one short sentence about a quiet park.<|im_end|>\n<|im_start|>assistant\n`。真实固定tokenizer encode；输入≤128 tokens，新输出固定32 slots，batch1，单block32，temperature0、top_p/top_k=None、entropy、alg_temp0、cfg0、无BOA、step_ratio=None。

固定四请求顺序 `steps32, steps8, steps8, steps32`；每次seed=20261220，最多 80 次真实 full-canvas backbone forward。没有额外 warmup、预评估、选好结果或失败续跑。每步当前全canvas长度及全部实际 Linear 层/MAC留存；attention、softmax、norm、quantization、kernel/FFI/CPU控制不是这些 Linear MAC，却都进入请求 wall/CPU 范围。

固定 28×7 decoder Linear 加 lm_head 共 197 次/forward；每行名称/类型/shape/整数范围有界，compact JSON 上界 320 B。四请求的这些行至多 5,043,200 B，另给每请求 262,144 B 其它字段额度，生成前共预留 6,091,776 B。worker 每次写入前核实际编码长度和总量（8 MiB；还保留结束余量），发生超界明确失败而非静默丢行；不得到全部请求结束才核日志。该记录/检查开销包含在已声明的仪器化请求耗时内。

直接调用固定原 `DreamModel.generate`；该源强制history并每轮全canvas，不宣称减少解冻token就减少backbone。两个step配置共享同一份已装载 NF4权重，不是原BF16与量化质量比较。4次输出全部保留，重复的token差异保留而不强造确定性；32对8的耗时/文本差异仅最小描述性记录，不能推出NDU改进、质量不下降或显著速度优势。

生成返回tuple `(x,histories)`。输入前缀在原wrapper中用0占位并由真实embedding替换；只解码固定32个新增slot，不把0前缀当重建prompt。完整性要求无MASK、有限logits、至少一个可交付文本字符；保留EOS位置、所有raw token/特殊token、history。任何不完整输出照原样保存并使整作业失败，不删除/补写MASK。

## 7. 唯一进程及成功门

流程 `SOURCE/ENV VERIFIED → META/ABI → LOADING_UNCOMMITTED → FOUR_SHA_VERIFIED → READY → GENERATING → SEALED → actual wait/terminal`。进程不可在READY后退出再声称权重仍常驻。`text_loop.py` 在入口重核 installer.ready和完整commit；未安装模型对象不对其他调用者暴露。

模型所有句柄仅该受管子进程持有，finally恢复观察器/关闭HTTP response；异常时不再发下一GET/下一请求、不释放/修改原UNKNOWN绑定。provider失败、OOM、超时、日志I/O错误、缺产物都永久保留，内部passed须同时满足外层真实OS退出与完整artifact回读；科学进程关闭与云资源release各自记录，不混为一项。

源码/输入/依赖closure、provider plan/bind、精确submit request、读写字节范围、所有资源门、Owner收尾与资源release命令在根审核后另冻。现候选不能直接submit；本阶段只有源码和AST。
