# 固定四输入 CPU encoder：科学源码独立静审

结论：PASS_STATIC_WITH_ACTUAL_EXECUTION_REQUIRED。没有本范围源码/数学阻断；未加载模型或执行12次前向。

## 精确对象与实际阅读

CPU源 addcc972aa8efa5e0e042fc5db1e13fa235c9ec8，341行/21234B，SHA256
46569018a9ccdcddcc55a42dfec2b4060d452852fddf550470738f67d47af500。
CPU差分 f419adcde78786b663a894830982f508e5732331；旧GPU准备源 e4f4766a380c80c39fdd317f40d4b58c1d5171d2。
新341行和完整差分已全文读取。纯文件/hash/文本读取器独立核新源Git/SHA，并重生差分逐字吻合。
旧GPU源只是准备稿，本次不将其当作已执行基线。

另实际读取固定 Transformers c4c4605f961877852b89b97478536bb3a26b6fd1 的下列接口：

- processor bb8e30a10de574acd6f34f4fdd7b95f9d4f84866：完整410行。
- model 0a3a1b0ddfd79b8945a803484f438647774e7c9a：611–934的类、构造、图像/音频/视频特征与forward，不冒领整个模型文件。
- processing_utils 56bc8bb06fbc3b9f8bdd5508bae9e09e647e5268：610–716的调用/metadata保留、1524–1668的参数合并。
- video_utils c35a534eb47f4f9eb68a656b98900f8a609b6e30：75–126的真实VideoMetadata字段/时间定义。

原worker协议及SOURCE_CLOSURE已读；它们的T4/CUDA准备描述不替代此次CPU入口和将来的独立父资源合同。
没有完整审计全部Transformers/PyTorch/PyAV内部或依赖供应链，也没有AST、import候选、生成媒体或模型前向。

## 真实媒体与模型接线

两份UTF-8文本分别为左右运动描述；两张32×32 RGB PNG经真实Pillow解码后核像素。
WAV是真正1秒/16kHz/mono PCM16，500/1000Hz方波；wave读取真实PCM，转float32波形再交audio入口。
AVI含RIFF/hdrl/strl/strf/movi/idx1与4个无压缩BGR帧；PyAV真实解码，核2fps、4帧、PTS及全RGB字节顺序。
VideoMetadata字段与固定实现一致；do_sample_frames=false和num_frames_per_video=[4]防止静默丢帧。
这些是预先确定的小型合成内容，不是真实自然语义测试集，也不将不同模态的bit约定当语义等价事实。

processor.prepare_inputs_layout对非文本单模态产生对应placeholder；其validate_inputs允许四种独立入口。
processor顶层return_metadata=true保留视频metadata，随后worker只移除该非tensor字段，模型接收实际视频tensor。
模型forward确实将对应tower特征替入modality token位置，再调用language_model；video将4帧作为同次vision调用。
worker分别检查vision/audio/language的增量调用次数，text为0/0/1，image及video为1/0/1，audio为0/1/1。
这是实际执行分支的验收计划；源码中的hook存在本身不等于已经发生这些调用。

## 数值和固定工作量

顺序固定4 base、4 control、逆序4 repeat，共12次，不搜索变体、不重试。
固定完整资产前后逐字身份、环境lock及10个关键源针；local_files_only=true且trust_remote_code=false。
CPU版本严格torch2.14.1+cpu、torchvision0.29.2+cpu，全部参数float32且在CPU，eval/inference_mode。
单intra/inter-op线程、PyAV单线程、deterministic_algorithms；未声明这些设置可先验保证所有内核都可运行。
实际输入形状/有限性、≤1024 token、≤16MiB tensor、隐藏层(1,L,768)逐次检查。
attention_mask加权mean pooling，再L2 normalize；空mask/零范数/非有限值均拒绝。
要求归一化范数误差≤1e−5；同输入原件/预处理tensor身份相同且逆序重复最大差≤1e−6。
控制输入必须改变原件与tensor，但未要求嵌入分离为正，因此不能从此门宣称有语义辨识力。
跨模态cosine与control距离只有描述性输出；无训练、生成、质量或portfolio接受。

## 原件、失败与资源范围

原件保存8媒体、12×2×768 little-endian float32共73728B，以及逐forward的身份、offset、input IDs/mask、shape/hash/tower调用。
每次先flush向量与记录再更新完成计数；失败保实际已写前缀，不能把prefix当完成12次。
原始输入tensor只有hash/shape而非全部tensor字节，内部全部hidden states也未保存；不声称可从报告恢复它们。
文件级身份读取核读前后stat；没有将它描述成对抗并发文件系统的隔离或provider不可变证明。
CPU host available≥8GiB只是加载前观察，memory_reserved=false正确；不自动满足实际memory配额。
科学540秒、发布30秒及源内计时检查是合作式门，原生扩展可能阻塞signal；真实父监督另需审阅/执行。
单项≤256KiB、raw累计≤1MiB、bundle≤1.5MiB，外部日志/envelope总≤2MiB仍由父接收器另计。
publication错误会使最终exit非零，即使已写result中的数值字段先为true；验收必须同时要求外层终态、exit、receipt/result及完整原件。
OS强杀、磁盘失败或发布中断可能没有完整最终JSON；源码没有保证所有失败都产生成功形状的bundle。

本peer不覆盖尚未冻结的CPU父准备器/预算，不声称模型已经下载、12forward已经完成或当前自然encoder已决策充分。
后续若复用8个唯一输入向量训练/测试decoder，须独立冻结标签、输出任务、样本分工和费用；本数值门不提供泛化界。
