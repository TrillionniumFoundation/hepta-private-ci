# 自然图像 HCSN 计算进度两动作参考验证 v1

本包是**待根审阅的可执行源码**。作者没有导入 Torch、没有加载 checkpoint 对象、没有执行模型、训练或本包 reader。新的质量/时间/内存结果均为 null。当前实现提供 ROG 单次 producer 与独立保存关系 reader；CPU600 仅已完成输入分片与明确容量合同，尚无可直接派发的云 scientific entry。

## 1. 冻结来源和当前可取得的真实原件

固定主仓 d60ed0bd0a0cae7556f98dfc98e2663a807f1939；不将后来 main 纳入资格。原 ROG 目录是：
/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/image_state_actual_rog_v1

本轮只用 H file_info / binary_read，完整取回 public ZIP 48,668 B / 48d7c001e32521164f55c0419cbbd35919b8492d2254f712aa44b44814f91e6a（24 成员）及 private ZIP 4,935,850 B / 4013e3658c21cf8fe0aaffcfa248cee5e13375852ad555eaff37f3e803cf3e0b（7 成员）。private 的 76 块完整 offset / 独立 SHA / EOF 和同一 version 已核；前后 file_info token 完全相同。每个外 ZIP 成员及内层 Fashion subset 的 11 成员已全 CRC/SHA 读回。

原训练 HCSN checkpoint：282,357 B / d15731bcec16ef98f802b2a0f996966b5b7064917d1a5113c723ac5710c73185。
原训练 MLP checkpoint：269,989 B / 8f0fd3f2e5458680f808685449729fed74033f73a0e73e46aaafac16417a1dbc。
原 Fashion subset：1,148,663 B / db5c13d3e8b857dce0afca031f3d981497070391b4dc88077aabc9f363189a84。

训练源码、模型架构、原配置、资格报告、AGGREGATE 都保留原字。四件真正运行的旧模型依赖按原目录结构逐字复制：image_models、text_models、upstream/config、upstream/model；不是 authored/fake 权重。Torch checkpoint 只做 ZIP/字节结构检查，作者没有调用 torch.load。

## 2. 固定新实验

完整原始 image 从一开始就已可用。固定选原 test 顺序前 8 张，不按结果/标签挑选：official indices 为 8624, 9166, 697, 6474, 2266, 1689, 6726, 4414；标签 2,2,8,2,2,7,3,9 只用于结果分组，不输入模型。

1. 同一 HCSN 实例处理前 14 行，保留两层完整 (boundary, ready)。
2. HOLD：立即把这四个状态拼成 128 维 latent，经原 state-only decoder 得图。
3. CONTINUE：从该完整两层状态处理余下 14 行，再经同一原 decoder 得图。原 prefix 状态必须逐字不变。
4. CONTROL：另一独立模型对象从同一 checkpoint 精确重载，对同一完整 28 行执行原 HCSNImage.forward。
5. 同时执行原训练 MLP 全图基线，保留零图和常数 1/2 图。

这是计算进度比较，不是新随机观测，不是既有 MP1 refine，不改变训练权重。两层状态 carry 是原 HCSNStem ABI；禁止只传最后层/只传 boundary。原 config 的 sequential scan 保持。原 HCSNImage.forward 只接受 28×28，因此 prefix/suffix 调用原 stem，而非把 14 行冒充完整 HCSNImage.forward。

切分数学因果性不自动推出 IEEE 字节一致。reader 同时报告 CONTINUE/FULL 的逐字相等和所有输出/状态的最大绝对差；固定容差 1e-6，不在实际后调整。若容差失败，保存结果但本次 split qualification 失败。部分状态 decoder 从未因本源码获得训练分布资格；即使质量提升也不推出全图最优或泛化。

## 3. 质量、状态和资源分别报告

共同 target 是同一原图 float32(u8)/255；target 仅用于事后误差，不作为 decoder 的旁路输入。六类输出 HOLD/CONTINUE/FULL/MLP/ZERO/HALF 全部保存，不过滤负增益。报告每图、当前出现的类别和 8 图均值；包含原不利 class 8 的一个样本，但不把 8 图结果当作旧 256 图重验。

producer 保存 float64 MSE；独立 reader 用 F32 原词的精确 Fraction 重算 MSE。producer 浮点结果只在预注册 2^-36 绝对容差内核对，真正比较用 reader 精确值。此 reader 不导入 Torch、原模型或 producer，不反序列化 checkpoint；按已锁定 checkpoint ZIP 中各 storage 原字核所有实际保存参数的 before/after。

实际 nn.Linear hook 逐次保存输入/输出维数、模型对象、模块路径、顺序。注册 6 个顶层阶段 / 36 次 Linear 调用，8 图共 6,000,008 dense MAC：

| 阶段 | 每图 MAC | 8 图 MAC |
|---|---:|---:|
| 共用 prefix14 | 127232 | 1017856 |
| HOLD decode | 58368 | 466944 |
| suffix14 | 127232 | 1017856 |
| CONTINUE decode | 58368 | 466944 |
| whole28 对照 | 312832 | 2502656 |
| MLP 基线 | 65969 | 527752 |

两动作共享前缀后的两个分支实际共 371200 MAC/图；加 whole28 和 MLP 才是 750001 MAC/图。最终层未被 readout 使用的 gate/out 仍真实执行并计入。dense MAC 不包含 exp、scan、非线性、初始化/加载、序列化或校验；wall/process CPU/peak RSS 另外保存，不能把一列替代另一列。没有 backward/更新/native/NDU solver 调用。

## 4. reader 能独立核什么

完整 source ZIP/MF/当前源与 before-after；完整原资产 ZIP/子成员；原 u8/indices/labels 到 F32；三模型所有保存参数与原 checkpoint storage 同字且前后不变；prefix/suffix 来自同一完整 input；两层状态 carry；state→latent 排列；每阶段输入/输出 pin；全部 dense 操作维数和总账；完整六输出质量/对照差异；归档所有成员、CRC/SHA/EOF 和当前落盘原字；root review 和完整 H 原始 JSON 的字节保存及 normal/argv/资源连接。

reader **不**重新运行模型，不把日志当成独立模型执行证明。hook 声明的调用由执行源码及真实运行轨迹支持；其关系算术可独立核。H 的 start/status/logs 语义由 root 完整原件审阅准入，reader 明确 external_H_semantics_verified_here=false；只独立核这四件原字及 normal/argv 等已定义字段。

## 5. 运行和失败边界

参见 RESOURCE_CONTRACT.json 和 delivery 三份 NORMAL。唯一新的任务根 /home/qian-qi/HeptaRuntimeTasks/ndu-natural-image-two-action-29c21622-v1。create-only source installer 仅 AST，不导入项目。

producer 和 reader 各 120 s work、30 s close、150 s absolute，原单次 work signal/普通异常先 arm close 再格式化或保全。close 状态在屏蔽已登记信号的短临界区中发布并安装 hard handler；重复 close 不延长首次期限。每个 role 单 CPU、nice15、CPU90/120。producer AS3GiB；reader AS768MiB。provider normal 各 180 s，分别 MemoryMax4GiB/1GiB。

全部输出 O_EXCL / no-follow / 单链接校验；每次写前不可退款保留 names+bytes，文件 fsync+完整回读+父目录 fsync 后才登记完成。ZIP_STORED 有独立 extent/requested-byte cap，完整 CRC/SHA 回读。异常前缀不删、不改旧目录。SIGKILL、OS 崩溃或硬截止可能仅剩已耐久前缀，不能保证失败整档总能完成。unknown launch 仍由 root 按原key观察，源码不自动重试或另起任务。

## 6. 官方 Colab 边界

已经全文核 CPU600 protocol：600 s / CPU550,560 / AS16GiB / FSIZE4MiB / NOFILE64 / 单 CPU nice15；private input≤16件、每件4MiB、合8MiB；总 artifacts96MiB/32件。

delivery/cloud_inputs 中把完整 private 原 ZIP 只按字节拆为 3MiB 与 1790122 B 两片，完整 logical SHA 不变；public 原 ZIP 另件。加本 source ZIP 和 root plan 后可在 8MiB 输入内。不能把旧 4.94MiB ZIP 单件落到云 FSIZE4MiB。planned 36MiB 完整逻辑输出需 12×3MiB，不是压缩假设。

**本版本没有可直接派发的云 adapter。** ROG 的绝对路径、原 H review、whole ZIP 文件大于4MiB、RLIMIT_FSIZE 都需新的显式云机械绑定/分片外层。CPU600 ready 不证明 Torch/Numpy/Python 可用；旧 ROG 精确版本为 3.12.3 / 2.9.1+cpu / 2.3.5。新云 source 必须在任何模型构造前保留并核环境原件，未知则阻断，不下载模型或暗改 profile。本包给冻结 core/reader 和输入片，不能称云执行完成或把 ROG normal 当云 normal。

## 7. FourRegistry 关系

原 FourRegistry 固定 THREE_MANIFEST b6d2861c…、VIDEO_MANIFEST 622c9c87…，以及三模型 generation 30da62fb… 和 video generation cb70ff78…。它需要精确私有 input manifest、text/speech/image 三 checkpoint/config/raw、video.pt/context/selection/data manifest、9 个 frozen import 及完整 owner/serializer。新 image 原件当前全取回；其它模态只继承 d60 审计来源，当前任务没有逐个重新取得或核现场 token。不存在“image 两动作通过便等于 FourRegistry/JointForward 已接通”的结论。完整自然 text prefill 1,048,576 MAC 已超过旧 MP1 的整个 351232 MAC，因此仍必须新资源与 owner profile。

