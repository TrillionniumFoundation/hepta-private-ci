# 真实内容 → 可微 NDU 一阶资格：预登记草案 V1

状态：SOURCE ONLY。本文冻结可供实现审阅的设计，不授权执行 Torch、数据准备、native 或训练；当前仅有源码与训练元数据审计。实际源码/运输/输入 freeze 仍须独立审阅，运行由唯一 executor 负责。

## 1. 问题与范围

使用已有 image/speech HCSN checkpoint 的独立 CPU float64 副本，分别验证四个真实训练样本构成的等概率 law 的内容损失梯度可以穿过原 encoder、真实两层 HCSN 状态和原 learned decoder，进入冻结的一阶 implicit NDU 核。0 optimizer steps，0 checkpoint 文件修改，0 新质量胜出或泛化声明。不得修改已发表 owner、adapter、state_codec 或模型源。

原 implicit_ndu.py SHA 74919dc251b441193f877a6b427ad8e4fbe705b445126327033c7d9b87f52535。执行前绑定该核 V3 实际资格原件；不能仅以本源码审计替代实际资格。

## 2. 数据与原权重

图像：封存 Fashion subset db5c13d3…，训练行 [0,1,2,3]，官方 train 索引 [31757,9225,47149,11167]。语音：封存 FSDD subset a3b4cd02…，训练行 [0,64,128,192]，对应四名训练 speaker 第一条封存记录，有效长度 [3942,3249,3629,3028]。不因模型输出、能量、类别或梯度改变这些行。

纯 stdlib 准备器先核完整原 archive/container identity，再只打开 train payload 并对整个训练成员核原 manifest SHA，抽出上述行。不得调用原 tensors()，因为它会读取所有 split。原包为完整身份计算 SHA 会读压缩字节，这不等于读取解码后的验证/测试内容；报告必须保持这个区分。

新私有输入只含 image.batch.u8 (3136 B)、speech.batch.s16le (32768 B)、speech.valid.u32le (16 B)、训练选择/来源 manifest，以及原两个 checkpoint/config。像素、PCM、weights 不进 Git。来源许可与原 README/attribution identities 保留。必须在准备后给每一实际新文件 bytes/SHA，不提前填未知身份。

image.pt：282357 B / d15731bcec16ef98f802b2a0f996966b5b7064917d1a5113c723ac5710c73185。
speech.pt：1148085 B / 3ec3adad97fc8c462ba53115d631481f27079d483b7c2a8a9ef5589d4deee018。
两个均为各自原 validation 选中的 step100；不重新选模型。

## 3. 精度、可训练对象和初始化

在 fork_rng 内按冻结原类构造模型，载入 checkpoint，转为 double 后 eval。eval 不等于 no_grad；不得走原 ModelStore 或 execute_admitted。保留原 requires_grad flags：图像 active 66480/allocated 68592，语音 active 282912/allocated 285024；各有末层 gate/out 2112 inactive。不得增加可学习初态或改变 dt/宽度/层数。

图像的归一化按原 float32(u8)/255 后转 float64；语音按原 float32(s16)/32768 后转 float64。这样保留旧输入归一化的数值，再以新的 FP64 模型计算。目标是这份 FP64 诊断函数，不是声称旧 FP32 推理逐位相同。输入叶子可 requires_grad=True，但 target 用独立 detach 副本。

原 config 的 dtype=float32 元数据保持不变，另写本次 execution_dtype=float64 与 checkpoint_cast_only=true。模型初始 boundary/ready 仍固定 .5。全局 RNG 在模型加载与全部资格后应保持；方向使用独立 CPU Generator。

## 4. 继续值与明确单位

对图像 i：Lᵢ=mean over 784 pixels (reconstruction-target)²，yᵢ=-.25-Lᵢ。
对语音 i：Lᵢ=sum over valid samples (reconstruction-target)² / valid_lengthᵢ，yᵢ=-.25-.5Lᵢ。

每种模态分别调用四原子的原核：logits=zeros(4,float64)、rate=0(float64)、Profile(1.,.02,.005,.1,4.,.02)。不把两模态原始 MSE 拼为共同偏好 law，不改变 native/completion 目标，亦不以随机样本冒充同语义四输出。

必须实际检查 image y∈[-1.25,-.25]、speech y∈[-2.25,-.25]、所有张量有限。只检查不 clip。语音按 utterance 等权，与原整批 valid-sample-weighted 训练损失有区别；本次仅用于第一阶诊断。

## 5. 基础计算图与梯度链检查

每种模态执行一次 trace=True 的真实完整 forward。记录 reconstruction、latent、四个实际状态与 encoded 的 dtype/shape/梯度存在性；不得重新造一个替代 latent 或断开状态重连 decoder。计量只记录数值摘要，实际输入/输出/权重/方向保留私有。

对原 U 求一次模型参数及输入/encoded/latent/状态的真实导数。要求活跃参数的梯度均存在且有限，三个组的平方范数分别正；inactive 参数不产生梯度。这里不要求每个标量梯度非零。输入/encoder/latent 与状态路径必须无缺失或非有限梯度，整体路径范数正。

随后以独立显式系数
αᵢ=.25[1-.1(yᵢ-μ)/sqrt(1+v)]/[1.02+.005 tanh(U)]
在同一个完整模型图上反传 Σαᵢ.detach() yᵢ，逐参数核与原 U 梯度一致。它是 frozen-profile 输入导数的链式核验，不增加模型 forward，不求二阶导数。比较须保留每组最大绝对差、L2 差和全部失败；建议固定 atol=2e-12、rtol=2e-10 作为实现候选，不根据结果调整。

## 6. 三组预定方向的完整模型有限差分

三个组沿原 image_models.group：input_encoder、recurrent_or_mlp_body、output_decoder。每组按参数名排序，只对 active 参数，用独立 float64 标准正态方向，按该组整体 L2 归一化。图像三个 seed 固定 [3101,3102,3103]，语音 [3111,3112,3113]；不依据观察梯度选择方向。

每个方向固定 h∈{2^-10,2^-12}，完整重新运行 encoder→全部 HCSN events→实际 state bottleneck→decoder→损失→implicit scalar forward，计算 [U(θ+hd)-U(θ-hd)]/(2h)。不得只对局部 one_step_from_preact 或固定 latent 做有限差分。

每个 h 都保留误差，预声明候选门为 |AD-FD|≤2e-8+2e-4 max(|AD|,|FD|)，不得挑较好 h、隐藏失败或补跑第三个 h。小于绝对门数量级的方向应明确报告 weak-direction，不能据其相对误差宣称很高精度。组非零梯度与显式链式检查提供独立连接证据。

每次扰动仅修改内存副本，在 finally 恢复全部参数；结束后做一次原参数完整 forward，要求参数字节、原 U/reconstruction 与基础 forward 一致。原文件 SHA 前后不变，0 optimizer 步。不能以 finally 作为任意硬崩溃的事务恢复证明。

## 7. 固定工作量与费用口径

每种模态：基础 forward 1 次；3组×2h×2侧=12次有限差分 forward；恢复检查1次，共14个 batch4 完整模型 forward。两模态共28次完整模型 forward、28次 stem 和28次 decoder entry；神经 root entry 口径共56。两个基础图分别进行 U 梯度和显式链式梯度，另有有限差分只 forward；0 native、0模型训练更新。

按原 dense 公式，预期 forward MAC=14×4×(312832+925696)=69,357,568。事件口径若逐层逐样本 token 计数，则14×4×2×(28+64)=10,304。inactive 与 padded-suffix forward 仍计入。上述仅是 dense-forward/事件计量，不把 backward、非线性、80步标量二分、I/O或墙钟成本抹去，也不伪装成旧 owner 的 inference charge。

本 source-only 草案建议内部90s、整科学树120s、Torch threads2/interop1、1或2CPU、逐进程AS2GiB；实际 aggregate cgroup 只有读回证据才能声明。最终固定资源需在实现与 transport 源审时明确，不能由运行后耗时反推。优先正式 Colab/Kaggle 已支持的私有小输入入口；是否准入以真实本次合同为准。

## 8. 失败、取证和发布

每种模态/方向开始前写阶段身份，结束后 fsync 有界 partial；普通异常保留已执行 forward/backward/root iterations、参数恢复状态、原始 traceback 和部分结果，错误取证不得覆盖原异常。外层整树静止后才归档。硬 kill 后不能声称 finally 已恢复或未知物理工作为0。

公开：冻结源码、协议、source/input/checkpoint identities、各门和数值摘要、完整方向误差、成本与日志/失败。私有：实际输入、reconstruction、state、checkpoint、逐参数梯度和方向。不得把一次图资格称为训练、质量泛化、可懂度改善或四模态全局 NDU 最优训练已完成。
