# 语音初态终端弱信号：固定 main 的独立审阅

## 结论与状态

本审阅固定 main `2b59076f64d65e5068fddbbae5590b07c517368f`。原 `initial_state_content_qualification_v1` 的八项语音终端检查仍是 `WEAK_SIGNAL_UNRESOLVED`，原任务仍为 `COMPLETED_WITH_FAILED_GATES`。没有修改原源码、输入、阈值或结果，没有启动 H、模型、Tensor 解码、autograd、隐式求解器或训练。

目前没有发现足以将这八项失败归为错误接线的确定源码缺陷。已经查明的直接失败条件是：两模式、两预定方向、两步长的全部原 `|U+−U−|` 均小于 `8e−12` 分辨率门。现有记录同时显示初态支路不是零梯度、NDU 伴随没有将它截断；显著损失发生在初态到终端的长递推，再叠加预定方向对完整参数梯度的很小投影。后一句是保存范数和静态结构支持的定位，不是已量化完毕的逐层因果分解。

136 件公开原件已按固定 Git 对象、长度和完整 SHA 恢复，合计 6,115,670 字节。私有原始 PCM、checkpoint 和 53 件语音 Tensor 正文没有随公开目录发布，本地也未取得；本包只有它们的原始身份。因此不能将公开汇总读回写成完整原始张量资格化。`PRIVATE_DATA_READBACK_REQUEST.json` 给出全部固定名称、历史位置、字节数和 SHA，未假称远端当前仍存在。

本轮实际执行的只有保存记录的普通有理算术和元数据核对：`analysis/review_saved_scalars.py` 的 299 项检查通过，另将 16 个原 complete 端点与八项终端门逐字连接。新有向标量界、其独立验证器、递推诊断及 runner 均仅 AST/静态审阅，未运行。[E1–E5]

## 一、原实验真正测了什么

四个语音样本来自训练集固定行 0、64、128、192，名称为 `4_george_13.wav`、`4_jackson_3.wav`、`2_lucas_14.wav`、`5_nicolas_27.wav`。四行是一个固定小批次；八个终端检查是同批次上的 2 模式 × 2 参数方向 × 2 步长，不是八个独立语料样本，也不是泛化或置信区间实验。

原输入为每行 4,096 个有符号 PCM16，转换为 float32 除以 32,768 后升为 float64；有效样本数为 3,942、3,249、3,629、3,028，最后有效帧索引为 61、50、56、47。64 帧、每帧 64 维，经 32 维输入投影后送入两层 HCSN。尾部 padding 被掩码，原 padding-only 干预对初态、latent、重建及 U 的差均为零。[S1–S4, E2]

独立初始化 head 从有序、掩码后的 4×64×32 嵌入产生四个 32 维初态块（两层的 b/ready），变换为 `1/16 + (7/8) sigmoid(logits)`。`initial_only` 将 generation 原始输入置零；`initial_and_stream` 同时保留完整 generation 输入。两者均从实际最后有效帧的两层状态组成 128 维 latent，再经原 decoder `Linear(128,64) → tanh → Linear(64,4096) → tanh` 得到波形。输出不是语音语义标签，终端质量是有效 PCM 上的均方重建误差。[S1–S5]

必须保留一个容易误读的边界：`initial_only` 的零流发生在 `nn.Linear` 之前，投影 bias 仍然非零。因此“initial_only 的 input_projection.bias 梯度较大”不证明输入内容支路较强；该 bias 还控制零原始流下的动态。与内容真正相关的输入和 projection.weight 路径必须单独检查。

每行 continuation 为 `y_i = −1/4 − (1/2) MSE_i`，固定概率为四个 1/4，rate 为零。原 NDU profile 为 δ=1、ρ=0.02、λ=0.005、β=0.1、负根括区间 [−4,0]；它是 moment/logcosh 隐式算子，不是本研究线另一套 paid-cubic J。[S6]

原原件记录 54 次完整前向、14 次 autograd 调用、54 次隐式 forward、4 次隐式 backward、4,320 次二分迭代、35 个负控制、零训练更新和零 native 调用。入口尝试数大于完整前向数，不能把失败入口的部分物理工作当作零。环境差异、原资源请求与实际监督边界均保留在原件；本审阅没有重新认证当前环境。[E1, E3]

## 二、八项失败的量级

原终端分辨率条件为

`|U+−U−| > max(64·2^−52·max(1,|U+|,|U−|), 8e−12)`。

本例由 `8e−12` 主导。对应中央差分斜率门在 h=2^−10 时是 `4.096e−9`，在 h=2^−12 时是 `1.6384e−8`。原 numerical agreement 还要求绝对门和相对误差≤0.002；仅绝对误差小不构成通过。所有原门保持。

| 模式、方向 | 原 AD 方向导数 | h=2^−10 的原 pair 差 | h=2^−12 的原 pair 差 | 原终态 |
|---|---:|---:|---:|---|
| initial_only，head.weight | −3.293009049e−11 | 6.444844658e−14 | 1.604272271e−14 | 两项 weak |
| initial_only，head.bias | −9.116121932e−11 | 1.780242620e−13 | 4.451994329e−14 | 两项 weak |
| initial_and_stream，head.weight | −6.940549259e−12 | 1.360023205e−14 | 3.441691376e−15 | 两项 weak |
| initial_and_stream，head.bias | +5.289266704e−11 | 1.033062524e−13 | 2.581268532e−14 | 两项 weak |

表中 pair 差是绝对值；完整符号、binary64 原词、有理差及原门原文保存在 E4/E5。最高的一项也只有原分辨率门约 2.2253%；最低约 0.0430%。八项中四项 bias 的原 numerical-agreement 布尔值为真，但全部未达到分辨率门；四项 weight 还未达到原相对门。不能改写成“八项梯度都数值一致”。

## 三、已定位到哪一层

| 保存的 L2 范数 | initial_only | initial_and_stream |
|---|---:|---:|
| dU/d reconstruction | 6.402958916e−4 | 6.401077459e−4 |
| dU/d latent | 4.345111654e−4 | 4.297374876e−4 |
| dU/d initial_flat_state | 2.335346210e−8 | 6.285961041e−9 |
| dU/d initial logits | 5.108084761e−9 | 1.374772187e−9 |
| dU/d head.weight | 1.758264334e−8 | 4.176353495e−9 |
| dU/d head.bias | 5.769387047e−9 | 1.461844086e−9 |
| dU/d input | 1.400108870e−9 | 2.040375501e−4 |

1. **NDU 不是观测到的主要压制点。** 四个 continuation 偏导均约 0.245，且原完整显式链与 AD 的保存比较为零差。该比较验证原隐式节点的链式连接；它们共用下游 Torch 图，不是独立实现的整个 HCSN VJP。
2. **初始 sigmoid 没有呈现整体严重饱和。** 原局部 readout 是 512 个初态分量的均值，dI/dstate 每项为 1/512；其保存范数比推出 sigmoid 导数相对于最大 7/32 的 RMS 比约 0.99968165。不能据此断言每个分量都不饱和，逐坐标结论仍需私有张量。
3. **初态到终端的伴随范数显著变小。** `||dU/d initial|| / ||dU/d latent||` 分别约 `5.37465e−5`、`1.46274e−5`。这是同一个保存反向向量的范数比，不是 Jacobian 算子范数、最小奇异值或统一浮点误差界。
4. **方向又筛掉大部分参数梯度。** weight 的 `|g·d|/(||g||·||d||)` 约 0.00187287、0.00166187；bias 约 0.01580085、0.03618215。前者与 262,144 维预定随机单位方向可能近正交相符，但这里只报告真实保存比，不把随机各向同性作为已证假设。
5. **stream 模式的大输入梯度不能替代初态资格。** 它包含直接 generation-stream 路径。有效 PCM sign-flip 在 initial_only 下导致初态 L2 差约 0.17390，却只有 latent 约 1.0e−5、U 约 4.02e−11；stream 模式的 latent/U 变化更大，但包含直接流。原干预不是初态单一路径的因果估计。

完整单层固定输入递推的理想收缩证明在 THEORY 第 2 节。它解释为何长序列初态记忆可能弱，却尚不能由最粗 `dt≥0.05` 界推出本次的 1e−5 量级。两层之间有实际输入依赖与残差，不能简单把两个收缩因子相乘。当原始逐帧 rate/cache 和正确的外部 stack seed 未保存或未读回时，确定归因必须止步于上述范围。[S4, S5, E4]

## 四、什么没有证明

- 没有证明 private checkpoint、53 个语音 Tensor 的当前正文或每坐标数值；只核了公开身份。53 件合计 65,648,546 字节，建议先取 14 件最小核心 18,313,412 字节，保留后续完整集合的准确清单。
- 没有证明原每帧 `dt/hit/q` 或各层局部 Jacobian 范数；原公开摘要及 base artifact 的源码构造不包含完整这些缓存。
- 没有证明全网络机器梯度正确、模型已学到语音语义、训练改进或统计显著性。
- 没有从四个固定训练样本外推测试集；没有把 image 的八项通过用来补语音失败。
- 没有把旧根残差 `2e−12` 当作机器误差定理。它是原诊断门；新标量边界也不能自动覆盖生成 y 的矩阵运算/mean 舍入误差。

## 五、最小可执行后继：先利用已保存值

`source/RUN_SAVED_DIAGNOSTIC.py`、`saved_difference_bounds.py`、`verify_difference_bounds.py` 是独立新源码。它们仅需两份已经公开、完整带 pin 的 `PARTIAL.jsonl` 与 `QUALIFICATION.json`，保留原失败并精确选择八对 complete endpoint。原 PARTIAL 的四类 `fd_pair_retained` 名称各重复四次；runner 保留完整序列，只要求每个具体 complete endpoint 唯一，没有错误地要求全部 stage 名唯一。

每对在原保存的四个 y+、四个 y− binary64 词上，构造新实数 moment/NDU 差分包围：两次 Q192 外向平方根界，用有理化公式处理很小的 risk 差，固定八次根区间不等式收紧，再用均值定理的导数区间包围 U+−U−。独立 verifier 不调用 isqrt、exp/log、原构造器或原项目；只检查平方不等式、四项矩、所有界递推及原词。全八对固定 16 次新 sqrt enclosure、128 次界收紧；CPU 20/25 秒、AS 256 MiB、工作 30 秒、关闭绝对 45 秒、formal 外部 60 秒，单 CPU。触帽保留已完成的完整 pair 前缀，不自动重试。

**此任务是尚未执行的新标量诊断，不是 299 项已经执行的保存算术审阅。** 它比较的是“实数算子作用于以前舍入过的 continuation 词”；即使区间很窄，若网络 y 的舍入误差未界定，也不能资格化原网络梯度或改旧 gate。它的价值是区分：原根最后几位造成的消减、四原子 mean 的正负相消、risk 校正与 AD 之间的剩余差异。全部结果槽仍 null，root-review 的四个布尔值仍 false。

## 六、若需要真实模型资格，建议固定而不择优的第二阶段

`QUALIFICATION_DESIGN_ZH.md` 给出独立新 profile 的完整有限合同：先原字取回私有输入/方向/基线，保留原两个方向和两步长；另用原保存 AD 构造每组一个梯度对齐方向，固定两步长 2^−8、2^−7。这是明确的事后诊断方向，不冒充原预注册方向。所有旧/新组合都保存，不因首个通过而省略其余；旧 `8e−12`、相对 0.002 及绝对门完全保留。

上界是 36 次完整语音前向、8 次 AD、2,880 次原 scalar bisection，零更新/零 native。新增实际逐帧系数和外部 stack seed，使 `renewal_partial.py` 能在独立保存词上检查固定系数回传；该纯有理模块亦未执行。第二阶段尚不是已实现的完整模型 producer；其 exporter、Tensor reader 和实际环境准入要另行审阅、冻结后才能派发。

只有在新证据进一步表明“当前一次性初始化在固定长序列上结构性遗忘”而非错误图/测量消减后，才值得注册持续上下文或不同初态记忆时钟的新模型 profile。那会改变模型契约，须新训练/资格/质量评估，不能作为本次失败的同字修复。当前最小合理推进是保留旧失败、先完成保存值诊断和张量读回，不通过放宽门槛制造成功。

## 证据导航

`READSET.json` 为完整路径、长度、SHA 和读取范围；`PUBLIC_ORIGINALS_FULL_READBACK.json` 是全 136 文件字节覆盖，二者不能互相替代。

- S1 `initial_state_conditioner.py`；S2 `initial_state_modal_adapter.py`；S3 `initial_common.py`。
- S4 `upstream/model.py`；S5 `speech_reconstruction/speech_models.py`。
- S6 `content_ndu_gradient_v1/qualified_implicit_ndu.py`；S7 `initial_gradients.py`；S8 `qualify_initial_state.py`。
- E1 原 `RUN_RECEIPT.json`；E2 原 `QUALIFICATION.json` 与两个 speech mode 结果；E3 原 `PARTIAL.jsonl`/meter/trace；E4 新 `analysis/SAVED_SCALAR_REVIEW.json`；E5 新 `analysis/SAVED_ENDPOINT_BINDINGS.json`。

所有原件均在本包 `originals/` 的固定 main 路径下。未来科学、Tensor 解码、环境当前身份和远端 private 文件可用性均未提前准入。
