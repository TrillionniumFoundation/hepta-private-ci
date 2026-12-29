# FSDD 自然语音状态瓶颈重建：运行前协议 v1

## 阶段边界

目标是验证真实 PCM→可训练 encoder→固定上游 HCSN 实际状态→可训练 PCM decoder 的完整路径。数字类别、speaker ID、原始波形和 encoder hidden 均不能旁路到 decoder。该数据不是同一上下文的四模态配对，此实验不验证完整语音合成、说话人克隆或语义可懂度。正式训练须经根代理冻结协议、源码和实际数据 archive SHA；源码候选不代表已经执行。

## 原始来源与许可

官方仓库 https://github.com/Jakobovski/free-spoken-digit-dataset 固定提交 `26eb9aaf76e81b692f806f9140c2d2777410d7a1`。非截断 recording Git tree 含 3000 WAV、原文件总大小 21128848 bytes。[FSDD_RECORDING_PINS.json](FSDD_RECORDING_PINS.json) 保存全部 filename/size/Git blob SHA1，文件 SHA256 为 `37d95fa941611bea4c083304397551154c9323d16608c335cf23487bd17fbd8d`。Git blob SHA1 只用于上游对象身份校验，实际取得的 archive 另绑定 SHA256。

官方 [UPSTREAM_README.md](UPSTREAM_README.md) 声明 CC BY-SA 4.0、8 kHz 单声道口述数字。README 原 Git blob 为 `789c61b8f0a142c6522d0e791a9fd11e906856c4`，原字节 SHA256 为 `523de3cafa0f54707a0ab2760a2d32b640ccfe834a081d7d35c894f1fb6d79f5`。[ATTRIBUTION.md](ATTRIBUTION.md) 随私有子集与输出保留来源和改动说明。不读取 speaker 性别、口音等人口属性，不取音乐，不执行上游工具代码或安装 README 所列依赖。

准备器对实际 ZIP 设置 32 MiB 文件帽、40 MiB 展开大小帽，只读成员，不解包任意路径；检查成员唯一性、CRC、README、全部 3000 原始 blob 与 WAV header。要求实际格式为 8 kHz、mono、signed PCM16、非压缩；不符合则失败并保留结果，不换样本、不悄悄转换。必须实际读取格式和时长，不能把 README 声明写成已验证内容。首次完整 archive 获取前，本协议没有自然语音训练结果。

## 固定 speaker 隔离与样本规则

训练 speaker 为 `george/jackson/lucas/nicolas`，验证为 `theo`，测试为 `yweweler`。每个 speaker 的 500 个文件按 SHA256 ASCII 字符串 `hepta-fsdd-subset-v1:2961:{speaker}:{filename}` 升序，以 filename 破同值，取前 64。训练／验证／测试数量为 256／64／64。排名不读取波形、digit 类别或训练结果；filename 与 source pins 在读取波形前固定。它不同于上游 index 0–4 的标准测试划分，不能称为标准 FSDD benchmark 成绩。

每条保留原始前 4096 个 PCM samples，最多 0.512 秒；更长录音明确截断，较短录音补零并保存真实有效长度。记录每条原始／保留／丢弃 sample 数、原 WAV SHA256、Git blob SHA1、存储 PCM prefix SHA256；逐 split 报有效 sample 数、截断数、短录音数、digit 计数。不重采样、不拼接、不去噪、不做逐录音 peak normalization。训练 float32 值仅等于原 signed PCM16 / 32768。

私有 subset ZIP 固定文件时间与压缩等级，包含真实 PCM、有效长度、仅报告用的 digit、manifest、README、attribution。loader 检查实际 archive SHA、所有成员 SHA/尺寸、固定 filename 序列、speaker 隔离、每条 prefix SHA 和补零区域。正式 run 固定实际容器 SHA；不同 zlib 版本产生的不同字节不能冒称为原 archive。

## 两个可训练模型

HCSN 每 64 个连续 samples 为一个 event，最多 64 events。先将有效长度以外的值 mask 为零，经过 `HCSNStem` 的 64→32 input projection 与两层原始 blocks；取每层 cache 在 `ceil(valid_samples/64)-1` 处的实际 boundary/ready 状态，拼成 128 维 latent。实际有效前缀结束后的 padding events 不进入读出。上游 pins 仍为 model SHA256 `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`、config SHA256 `82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e`；dt 范围 0.05–1、初态 0.5，不改 body 核。

decoder 是 128→64 tanh→4096 tanh，只接收 `2*latent-1`，不接收 lengths、waveform 或 hidden。有效长度只用于 encoder mask/状态索引和 loss/metric mask。末个 HCSN block 的 gate/out 没有状态读出消费者，冻结其 2112 参数并排除 optimizer，原 forward 仍执行其 dense products。分配参数 285024、活动参数 282912；完整 64-event dense forward MAC 925696，其中 inactive gate/out 131072 MAC 仍计入；不含 scan、非线性、反传和运行开销。

对照是 masked 4096→34 tanh→34 tanh→4096 tanh MLP autoencoder，283848 可训练参数、279684 dense forward MAC；decoder 只接收 34 维 latent。参数接近但计算和 latent 维度不同，不声称同 wall-time。复用已审 `image_models.py` 的梯度／变化统计和 pinned loader，不改这份依赖源码。

## 候选固定训练预算和指标

候选小 pilot：两臂顺序 `hcsn_state, mlp`，seed 2963，各 100 steps、batch 16、Adam lr 0.001、clip norm 1、CPU 2 threads；step 0/50/100 计算验证 valid-sample-weighted PCM MSE，严格较小才替换 best，平手保留更早权重。两臂共享独立窗口 generator seed 12963，报告完全相同的 batch index SHA 与有效 PCM target 更新数；padding 不算自然目标。每臂 1600 条录音 presentation，最多 6553600 个含 padding 数组位置，实际有效 target 数实算。训练与两次独立资格科学上限 240 秒，云合同 600 秒；超时保留原失败并另立版本，不缩固定数据或隐藏失败。

train-only 平均波形按每个位置的训练有效 sample 计数求均值，另有静音 baseline。验证／测试报告 global PCM MSE、MAE、global signal/error SNR、每录音 p90 MSE、每 digit 数量和误差，均只计接收录音的真实有效 sample。MSE/SNR 不证明音节可懂度、语义、说话人特征或生成质量。负值 SNR、劣于静音／均值／MLP 等结果全部保留。

checkpoint 选定后报告持出 speaker 的 normal、全零 state、全 64 test latent 固定循环 shift 1 的结果。交换输出与 donor decode 的逐值误差保留；接收录音长度 mask 只用于度量，不能进入 decoder。保存前 8 个 test 原始 prefix 与 normal/zero/swap 的真实私有 WAV，输出 PCM 为 round(32768*x) 后 clamp 至 int16；逐文件保存身份，不以 hash 或格式包装替代解码波形。

## 独立进程资格

每臂单独启动 `qualify_speech.py`，按完整模型配置、subset SHA、config 文件 SHA、checkpoint size/SHA 和 reload-reference SHA 严格加载，`weights_only=True`。同 seed 重建初始化参数，验证活动三组实际更新与 inactive 不变。资格输入为固定前 8 个训练录音，不再选样本。

PCM target 先 detach 再求 MSE，输入梯度不能通过 target 直通。报告实际 input、encoder cache embedding、每层被消费 state 的非零有限梯度，保留 input→state→decoder 全图。独立重载与保存 reference、手动 decode(latent) 与完整输出误差均 ≤1e-6。零 state 使不同输入输出相同且与正常不同；swap 匹配 donor 且改变输出；有效 prefix 内 time reversal 实际改变 state 与 reconstruction。

padding 资格另用同一批自然输入的前 min(valid_length,2048) samples，把长度外数组值改成 0.75，与原数组在同有效长度下比较。该规则保证非空被忽略区域，state/output 差须 ≤1e-6；正常输入原补零位置的 input gradient 必须为零。它仅验证忽略无效输入的合同，不是新训练数据或生成质量测量。

## 资源、产物和开放阻塞

优先使用正式 Colab private-input 合同传入 ≤4 MiB 固定 subset，不把 PCM 内嵌 public source；Kaggle 正常可用时可运行同冻结任务。无空闲 owned 云资源时只用已授权、隔离、有界 ROG CPU 后备，不接管其他 runtime。公开仅源码、来源／配置／aggregate、资格与日志；真实数据、weights、reload tensor 和全部 WAV 私有。私有数据、权重、WAV 分开 artifact，避免单 ZIP 超过 provider 4 MiB 上限。

完整成功仅解除真实短语音 source/encoder/实际 state/learned waveform decoder/独立重载的接线阻塞。长录音生成、文本语音配对、四模态同 context、共享生成主干、动态 output allocation、跨模态 NDU 效用校准与训练／推理统一闭环仍需独立证据。
