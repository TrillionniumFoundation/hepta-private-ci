# 真实内容 → 可微 NDU 一阶资格：源候选预登记 V1

状态：SOURCE ONLY，候选未导入或执行。标量 V3 已实际资格并经独立审阅；这里新增的是完整真实模型图。纯数据 prepare、模型资格及运输均须先按本源候选完成审阅与实际输入冻结，科学运行由唯一 executor 负责。

## 1. 问题与范围

使用已有 image/speech HCSN checkpoint 的独立 CPU float64 副本，分别验证四个真实训练样本构成的等概率 law 的内容损失梯度可以穿过原 encoder、真实两层 HCSN 状态和原 learned decoder，进入冻结的一阶 implicit NDU 核。0 optimizer steps，0 checkpoint 文件修改，0 新质量胜出或泛化声明。不得修改已发表 owner、adapter、state_codec 或模型源。

原 implicit_ndu.py SHA 74919dc251b441193f877a6b427ad8e4fbe705b445126327033c7d9b87f52535，以逐字副本 qualified_implicit_ndu.py 调用；Profile/Trace/ndu_backup 来自同一模块，未改名义类型内部判断。实际 V3 QUALIFICATION 为 191377 B / b580de4e265756a287c263e58bf8a8599ccf1e3bb7c4550acae0c0e8e5d1c3b4，SOURCE_FREEZE_V3 为 928 B / 05897b266551f644742b2bd8fa36ef3d8cc7d8363d1f8b6f117c04183f12b6da。原 RUN/GATES/ENVIRONMENT 和 2314 项独审一起共六角色，入口逐字核对 ACTUAL_DEPENDENCIES_V1.json 指向的原件，不重跑标量资格。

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
在同一个完整模型图上反传 Σαᵢ.detach() yᵢ，逐参数核与原 U 梯度一致。它是 frozen-profile 输入导数的链式核验，不增加模型 forward，不求二阶导数。比较须保留每组最大绝对差、L2 差和全部失败；固定 atol=2e-12、rtol=2e-10，不根据结果调整。

## 6. 三组预定方向的完整模型有限差分

三个组沿原 image_models.group：input_encoder、recurrent_or_mlp_body、output_decoder。每组按参数名排序，只对 active 参数，用独立 float64 标准正态方向，按该组整体 L2 归一化。图像三个 seed 固定 [3101,3102,3103]，语音 [3111,3112,3113]；不依据观察梯度选择方向。

每个方向固定 h∈{2^-10,2^-12}，完整重新运行 encoder→全部 HCSN events→实际 state bottleneck→decoder→损失→implicit scalar forward，计算 [U(θ+hd)-U(θ-hd)]/(2h)。不得只对局部 one_step_from_preact 或固定 latent 做有限差分。

每个 h 都保留误差，预声明门为 |AD-FD|≤2e-8+2e-4 max(|AD|,|FD|)，不得挑较好 h、隐藏失败或补跑第三个 h。小于绝对门数量级的方向应明确报告 weak-direction，不能据其相对误差宣称很高精度。组非零梯度与显式链式检查提供独立连接证据。

每次扰动仅修改内存副本，在 finally 恢复全部参数；结束后做一次原参数完整 forward，要求参数字节、原 U/reconstruction 与基础 forward 一致。原文件 SHA 前后不变，0 optimizer 步。不能以 finally 作为任意硬崩溃的事务恢复证明。

## 7. 固定工作量与费用口径

每种模态：基础 forward 1 次；3组×2h×2侧=12次有限差分 forward；恢复检查1次，共14个 batch4 完整模型 forward。两模态共28次完整模型 forward、28次 stem 和28次 decoder entry；神经 root entry 口径共56。两个基础图分别进行 U 梯度和显式链式梯度，另有有限差分只 forward；0 native、0模型训练更新。

按原 dense 公式，预期 forward MAC=14×4×(312832+925696)=69,357,568。事件口径若逐层逐样本 token 计数，则14×4×2×(28+64)=10,304。inactive 与 padded-suffix forward 仍计入。上述仅是 dense-forward/事件计量，不把 backward、非线性、80步标量二分、I/O或墙钟成本抹去，也不伪装成旧 owner 的 inference charge。

按 root 源审修订，固定内部180s、整科学树240s、外层H超时600s；1 CPU affinity、Torch threads1/interop1、逐进程 AS16GiB。Torch 固定为原已资格的2.9.1+cpu；不得使用2GiB AS。H请求内存2GiB另列，源码不把请求或AS冒认aggregate cgroup已经验证；实际执行资源归外部原件与读回。优先正式 Colab/Kaggle 已支持的私有小输入入口，准入必须满足本次真实合同；fallback须保存具体原因。数据准备单独为纯stdlib、1CPU/256MiB/30s，不导入候选模型。

## 8. 失败、取证和发布

每种模态/方向开始前写阶段身份，结束后 fsync 有界 partial；普通异常保留已执行 forward/backward/root iterations、参数恢复状态、原始 traceback 和部分结果，错误取证不得覆盖原异常。外层整树静止后才归档。硬 kill 后不能声称 finally 已恢复或未知物理工作为0。

公开：冻结源码、协议、source/input/checkpoint identities、各门和数值摘要、完整方向误差、成本与日志/失败。私有：实际输入、reconstruction、state、checkpoint、逐参数梯度和方向。不得把一次图资格称为训练、质量泛化、可懂度改善或四模态全局 NDU 最优训练已完成。


## 9. 实现名义契约与取证

原 image/speech 训练源均直接 torch.save(model.state_dict())；config 是包含 schema/model/checkpoint/subset_sha256/seed/selected_step 的 JSON 包装。新 loader 不把 config 当作 state_dict，不假设 checkpoint 带额外 state_dict 键。实际反序列化使用 weights_only=True、CPU，核恰22个参数 Tensor 的名称、shape、原float32和有限性，严格 load_state_dict 后转为double。两个原config分别绑定种子2953/2963、step100及原subset，model.configuration必须逐字段相同。

autograd.grad 返回值是本实验梯度证据；parameter.grad 缓冲不作为活跃梯度来源。保存三组参数梯度、真实 input/reconstruction/encoded/latent/四个state/y 路径梯度。speech padding 的输入及 reconstruction 梯度必须为0；实际有效样本梯度与全三个参数组范数须有信号。状态路径梯度指当前实际 bottleneck Tensor 的导数，不能代替全序列参数导数。

每个方向在基础 forward 前依固定seed生成，不看梯度选方向；完整三组共6个h检查/模态，12个检查/两模态，24个±侧的U全部保存。每个返回的真实forward输出先落私有Tensor，再检查dtype/范围并调用NDU；基础、AD梯度、显式链式梯度与最终恢复状态分别保存。finally恢复全部22个state_dict Tensor并检查flags；恢复/取证若失败不能盖原异常。普通失败记录含活计量、已完成方向和可取得状态；硬kill不冒称 finally 执行或未知物理成本为0。

成功路径独立hook应测到28个model enter/complete、28 stem enter、28 decoder enter、69,357,568个完成dense MAC、10,304个完成block事件、2,186,240字节FP64输出Tensor。失效路径只报告已经进入的root及已完成hook，未返回kernel中的工作未知。另实际应有28次implicit forward、2次implicit backward、2次显式链式backward、2240个标量二分迭代。private Tensor保留38件，所有源/输入/六实际依赖前后相同，全局CPU RNG前后同一。

公开白名单由最终transport显式给出：源码、完整数值/方向误差、shape/参数计数、hooks、partial、trace、环境、原件身份、失败与资源回执；private目录和数据/checkpoint原件不公开。旧单独image archive路径失效和同SHA归档入口恢复仍属于已有只读取证，不是重采样或新科学试验。
