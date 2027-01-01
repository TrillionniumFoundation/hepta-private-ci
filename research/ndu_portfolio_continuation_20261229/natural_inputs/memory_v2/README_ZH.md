# 自然文本长期记忆 v2：保留 256 步前缀影响，尚未改善预测

## 结论与范围

三个预登记时标配置已在真实文本上各训练 400 次更新，并在独立进程中按完整配置和选中 checkpoint 重新加载、生成和测量。`duration_spectrum` 在固定共同未来推进 256 个 token 后仍保留前缀造成的状态与 logit 差异；它的持出测试 NLL 却高于默认配置。这支持“时标初始化可以改变状态衰减”，不支持“长记忆已经提高预测质量”。完整原件见 [MEMORY_AGGREGATE.json](results/MEMORY_AGGREGATE.json)、[RUN_RECEIPT.json](RUN_RECEIPT.json) 和各配置独立 probe。

## 预登记与数据隔离

本阶段遵循此前冻结的 [MEMORY_RUN_FREEZE.json](../MEMORY_RUN_FREEZE.json)，SHA256 `070567ab3f1739a04f658d4eba1ab80cb564b727749f1296cfd5d0a7539dae85`。400 次更新依据已完成 pilot 的实测成本确定，不依据测试效果挑选。三臂共享 seed 2931、训练窗口随机流、width 32、两层、batch 8、64 个 byte target、Adam 学习率 0.003；每臂累计 204800 次 byte target 更新、25088 个可训练参数。验证只在 step 0/100/200/300/400 进行，按验证 mean NLL 选 checkpoint，三臂均选到 step 400。

数据仍为固定 SHA 的自然文本 PG11：整章 I–VIII 训练，IX–X 验证，XI–XII 测试；目标计数分别为 104061、26149、23638。每个评估 chunk 独立重置状态，至多 64 个 target。这是同一本书的持出章节评估，不能证明跨作品泛化。原文、weights 和生成正文继续保留在私有 artifact 中。

三个训练目标都是 teacher-forced mean next-byte NLL。报告中的 β=2 chunk entropic risk 是评估统计，尾 chunk 与完整 chunk 权重相同；它不是无偏全局 NDU root 梯度，也不是自由生成质量指标。

## 所有配置的预测结果

| 配置 | 测试 NLL / byte | bits / byte | chunk entropic risk | 训练臂耗时 / s | 独立 probe / s |
|---|---:|---:|---:|---:|---:|
| default | 2.079007069 | 2.999373189 | 2.143994325 | 23.883434 | 8.204788 |
| range_only | 2.077867515 | 2.997729159 | 2.141768845 | 22.172922 | 9.090674 |
| duration_spectrum | 2.150345635 | 3.102292983 | 2.201625924 | 20.916049 | 8.831730 |

train-only bigram 的测试 NLL 为 2.289402373；本阶段三个配置均低于这个数值。`range_only` 相对默认只降低 0.001139555 nats/byte，单 seed 不足以建立稳健优势。`duration_spectrum` 相对默认增加 0.071338565 nats/byte，约 3.43%；这一不利结果完整保留。

这里没有 400-step GRU 对照。此前 pilot 的 GRU 只有 100 次更新，且 pilot seed 是 2911；不能将本阶段与那个数字作同预算优势比较，也不能把两阶段的全部差异只归因于训练步数。

[RUN_RECEIPT.json](RUN_RECEIPT.json) 的完整科学阶段耗时为 103.157545 秒，低于预登记 240 秒上限；训练器 aggregate 内部计时为 93.210641 秒。每臂耗时包含该臂自己的验证、测试与输出，独立 probe 单列。此前相同冻结包的一次资源准入因 `NO_READY_ACCOUNT` 被拒绝，未开始科学计算；该失败保留在运行代理的资源准入记录中，不计作模型训练失败。本目录这份公共科学 ZIP 对应成功执行的 v2，不含那份先前资源 plan 回执。

## 全部预登记记忆 lag

probe 使用训练章 I 与 II 在 offset 512 开始的两个 64-byte 前缀，以及训练章 I 在 offset 576 开始的 273-byte 共同未来。两条轨迹读取完全相同的后续真实 token，测量的是替换前缀造成的有限差异；没有采样反馈，没有通过共享参数梯度替代实际前缀中间张量梯度。每个 lag 的损失使用其后 16 个 target，因此不同 lag 的 suffix NLL 不是同一批目标，不能横向视为质量改进曲线。

下表状态差为两个 HCSN 层的 boundary/ready 状态差的最大值；原始每层差、四个初态导数、suffix NLL 以及生成身份都保留在独立 probe 原件中。梯度列为实际前缀 embedding 的导数平方 L2 范数，不是共享 embedding 参数的梯度。

| 配置 | lag / token | 状态差 L∞ 最大值 | logit 差 L∞ | 前缀 embedding 梯度平方 L2 |
|---|---:|---:|---:|---:|
| default | 0 | 0.400506675 | 2.13924932 | 6.21985667e-4 |
| default | 16 | 4.06622887e-4 | 9.00268555e-4 | 1.09324452e-10 |
| default | 32 | 6.55651093e-7 | 1.90734863e-6 | 1.63400568e-14 |
| default | 64 | 0 | 0 | 2.31956547e-24 |
| default | 128 | 0 | 0 | 2.48482699e-46 |
| default | 256 | 0 | 0 | 1.71529617e-85 |
| range_only | 0 | 0.388489515 | 2.34537315 | 4.21696196e-4 |
| range_only | 16 | 0.00119787455 | 0.00159096718 | 1.48646968e-10 |
| range_only | 32 | 3.69548798e-6 | 5.24520874e-6 | 3.62502163e-14 |
| range_only | 64 | 0 | 0 | 6.89700830e-24 |
| range_only | 128 | 0 | 0 | 9.45512270e-46 |
| range_only | 256 | 0 | 0 | 7.60140919e-84 |
| duration_spectrum | 0 | 0.454459697 | 2.57121086 | 0.00380285593 |
| duration_spectrum | 16 | 0.0743030906 | 0.386216164 | 1.04028523e-5 |
| duration_spectrum | 32 | 0.0410955250 | 0.205290318 | 8.44796914e-6 |
| duration_spectrum | 64 | 0.0178557038 | 0.0713014603 | 1.02015775e-6 |
| duration_spectrum | 128 | 0.00763294101 | 0.0259284973 | 7.78242298e-7 |
| duration_spectrum | 256 | 0.00180697441 | 0.00406122208 | 1.32917744e-7 |

默认和 `range_only` 的实际 F32 前向轨迹，在 lag 64/128/256 的状态差和 logit 差均为精确零；自动微分仍返回很小的非零数。自动微分按运算的实数近似传播导数，不能把两个有限前缀在舍入后已经合并的事实逆转。因此“autograd 非零”不能单独被当成实际可用记忆。`duration_spectrum` 在 lag 256 的有限状态差约 0.001807、logit 差约 0.004061，说明该固定前缀替换仍影响输出分布。

这个 probe 只有一个训练来源前缀对；不是多样本、持出来源的长程理解评测。保留差异也未说明保留的内容与目标相关。下一阶段若据此设计 fast/slow 混合或条件预测效用，应另立预登记和未用于调参的确认集，不能把已经观察过的本阶段 test 再称为未见确认集。

三个原始 probe：

- [default 的 MEMORY_PROBE.json](results/default_mean_2931_probe/MEMORY_PROBE.json)
- [range_only 的 MEMORY_PROBE.json](results/range_only_mean_2931_probe/MEMORY_PROBE.json)
- [duration_spectrum 的 MEMORY_PROBE.json](results/duration_spectrum_mean_2931_probe/MEMORY_PROBE.json)

## 图、独立重载与证据复核

三种配置的 input embedding、recurrent body、output decoder 都在首次更新收到有限非零梯度，选中权重三个组均实际变化。独立子进程核对 config 文件 SHA、内部配置身份、checkpoint SHA 和源文件 pins 后，严格加载同一选中权重；每种配置均以新 prompt 和 seed 2943 自回归生成 64 bytes。生成成功是执行能力证据，不是语义质量证据。

三个 probe stderr 都保留了同一条 Torch scalar conversion 警告，发生在 `initial_delta` 的差异报告取标量处。实际前缀／初态导数另由 `autograd.grad` 计算并保留；进程退出码均为 0。没有为消除警告而事后改写已运行源码或原始日志。

独立保存证据审计见 [INDEPENDENT_REVIEW.json](INDEPENDENT_REVIEW.json)。[review_saved_results.py](review_saved_results.py) 用标准库检查公共 ZIP 的精确 SHA 与 CRC、27 个唯一成员、九份源码与冻结协议身份、配置／checkpoint／probe 三方绑定、章隔离计数、验证选择规则、全部六个 lag、实际日志和负结果。它没有重新训练，也没有读取或反序列化私有模型权重；没有将保存回执审计称为第二次科学复现。

公共 ZIP：58946 bytes，SHA256 `038b56f09643de62ae7e90bfd5cb413e6e9d9e0d5e17d6d7d73bf90672a23f2f`。本目录保存 17 份原始公共结果／日志字节，以及复核工具、复核报告和本文；九份科学源与预登记已在上级目录或固定 upstream 保存，不再复制一套科学工作流。完整文件白名单和身份见 [PUBLICATION_GROUPS.json](PUBLICATION_GROUPS.json)。旧 pilot 和旧证明原件不修改。

## 对原目标的意义

已解除的是自然文本上“时标配置能否完成训练、实际 prefix→HCSN state→同一 decoder 是否保留图、是否可以按准确配置独立重载并测量长 lag”的执行阻塞。尚未解除的是具有预测用途的稳健长期记忆、自由生成语义质量、四模态共同上下文、共享生成主干、校准 NDU 效用与真正动态输出组合闭环。旧 E64 bank 身份也没有由这份新自然文本数据替代或恢复。
