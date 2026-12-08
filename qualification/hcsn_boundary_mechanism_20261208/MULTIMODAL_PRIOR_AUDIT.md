# 既有语言与多模态工作补充审计

## 结论与覆盖口径

**仓库研究分支已有真实 WikiText-2 词级语言建模，也已有完整神经网络的无 BP 直接写入原型。不能把当前研究进度概括为“只有 PenDigits”“只会编辑最后一层”或“没有语言实验”。** 这些既有结果尚未显示在相同目标质量下，相对于匹配 BP/普通平滑网络具有训练时间优势；其模型与数据规模也不能提供全模态大模型的规模化结论。

本次固定审阅：

- `research/hcsn-wikitext2-controlled-20261128` 的提交 `76b1f4f2d8f3852bdffa66ee3d7bf864e11583fd`，路径 `qualification/hcsn_wikitext2_20261128/`；除主试验外，仅追其报告明确链接的 `direct/` 与 `curved/` 两条扩展。
- main 固定提交 `494689d10dde0883f9140b9ed6c42f1c97833fac` 的 `codex-rs/hepta-neuron/src/multimodal_stem.rs` 与 `shared_encoder.rs`，并与本轮已经审计的 PenDigits phase 路径区分。

28 份 WikiText-2 文本源码/报告/结果快照位于 `multimodal_prior_sources/wikitext2/`。加上两份 main 源码，共 30 项来源逐项核对了固定提交的 git blob SHA；`multimodal_prior_sources/SOURCE_MANIFEST.json` 保存原路径、URL、字节数与 SHA256。`AUDIT_CHECKS.json` 保存本轮重新计算的参数数量、目标覆盖计数、跨初始化权重摘要一致性及均值。

本轮是**源代码与既有证据复核**：没有重新训练语言模型，没有下载或重放其中约 4.6 MB 的三份模型 checkpoint，也没有重新取得整份语料验证其原始散列。原有实验的完成状态和指标来自固定提交内的运行记录；本轮亲自验证的是源代码、文本快照字节身份及记录之间的算术一致性。这里没有声称穷尽所有远程分支。

主来源：[固定 WikiText-2 报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76b1f4f2d8f3852bdffa66ee3d7bf864e11583fd/qualification/hcsn_wikitext2_20261128/README.zh.md)、[协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76b1f4f2d8f3852bdffa66ee3d7bf864e11583fd/qualification/hcsn_wikitext2_20261128/PROTOCOL.md)、[汇总记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76b1f4f2d8f3852bdffa66ee3d7bf864e11583fd/qualification/hcsn_wikitext2_20261128/summary.json)。下文路径若无 main 前缀，均相对该固定资格目录。

## 1. 已有真实语言模型，而非语言接口占位

### 数据和概率目标

`src/prepare.py` L23 起使用 PyTorch examples 提交 `acc295dc7b90714f1bf47f06004fc19a7fe235c4` 中 WikiText-2 的官方 train/valid/test 文件，源码固定三个原始文本 SHA256。词表只由训练词频排序形成，每个物理行附加 `<eos>`。`data.json` 记录：

| 项目 | 原记录 |
|---|---:|
| 训练词表大小 | 33,278 |
| 每遍训练相邻预测目标 | 2,088,627 |
| 全验证目标 | 217,645 |
| 全测试目标 | 245,568 |
| 主比较每模型每 seed 训练暴露 | 4,177,254 |
| 4 模型 × 3 seeds 的总训练暴露 | 50,127,048 |

`src/train.py:Windows` L16 将连续词流切为最多 128 个相邻预测位置，不重叠漏算，最后一个部分 block 用 `-1` target 屏蔽。`evaluate` 检查计数必须与整个官方 split 相等。每个 block 的上下文重新开始，不提供跨 block 的无限记忆。

`src/model.py:WordHead` L102 是完整归一的层次词概率：128 个高频词直接预测；其余词由根类别概率乘以类内 rank 概率，屏蔽尾组不存在的词。利用 target 的类别选择要计算的条件项，是计算该词概率的层次 softmax 方式；代码没有把未来词作为推理阶段的 encoder 输入。模型没有使用外部预训练 embedding。

由于物理行 EOS 和发布版 `<unk>` 处理属于此协议，不能直接把这里的 PPL 与其他 tokenizer、词表或上下文设置的公开语言模型数字横比。

### 架构、训练和 Transformer 对照

四个模型共有 **1,144,579 个训练参数**、两块、宽度 32、四个 heads/groups、128 长度上下文和同一词头。`LanguageModel` L128 及 `Block.forward` L65 可直接核对：

| 臂 | 实际时序/非线性 |
|---|---|
| HX | 四组固定 decay `.8,.9,.97,.99` 的因果指数历史；原 equity/monetary credit loss 组合；块输出为归一化 log default boundary |
| SDPA | 四头 PyTorch causal scaled-dot-product attention；相同宽度、残差和 FF 规格 |
| Smooth | 与 HX 相同因果指数历史；普通 tanh/sigmoid 反馈 |
| Hard LIF | 二元阈值和清零 reset 的实际前向；三角 surrogate derivative 的反向 |

`src/train.py` L36–L99 使用 AdamW `lr=.003`、`weight_decay=.01`、gradient norm clip 1、每批 32 blocks；每模型 seeds `137,311,557` 各跑两个完整 epoch。按整个 validation NLL 在两个 epoch 选择 endpoint；代码在选择后保存 best state，再计算该 endpoint 的 test。预设训练时间点的 checkpoints 也记录完整 validation/test，主匹配时间按所有运行共同达到的最长时间点选定，规则不以 PPL 优劣选时点。本轮没有独立审阅协议文件是否在这些实验前提交的完整时间线。

`results/hx-137.json` 与 `results/sdpa-137.json` 的设备均为 CPU、单线程、float32，参数/训练目标与源码一致。长训练 `results/hx-887.json` 也明确为 CPU。不能把这些既有吞吐数字表述为 Colab/Kaggle GPU 大模型训练速度。

### 已有结果支持什么

以下主比较均值从 `summary.json` 的逐 seed PPL 再计算，和原汇总一致：

| 主比较：2 epoch，3 seeds | 测试 PPL 均值 ± seed 标准差 | 共同 15 秒时平均测试 PPL |
|---|---:|---:|
| HX | 397.34 ± 4.53 | 547.57 |
| SDPA | 400.07 ± 3.84 | 641.55 |
| Smooth | 379.61 ± 3.90 | 495.03 |
| Hard LIF | 393.20 ± 4.60 | 559.06 |

HX 相对 SDPA 的逐 seed NLL 差为 `−.021319, −.005390, +.006150`，方向并非一致；Smooth 和 Hard LIF 在三个等语料 seed 中均优于 HX。按固定已训练模型重采样连续测试文本得到的 macroblock 区间，不能替代对随机初始化总体或大模型规模的置信结论。

`LONG.md` 单列 seed 887、12 epoch、每模型 25,063,524 个训练目标的控制。validation 选中的测试 PPL 为 HX **327.28**、SDPA **317.31**、Smooth **312.02**、Hard LIF **316.89**。这个单独 CPU/单 seed 的延长训练说明早期两轮的顺序不稳定，不能将短预算下 HX 对 SDPA 的小幅平均领先视为长期优势。

`src/benchmark.py` 另用固定训练 batch、四次预热、八轮平衡交错顺序计 optimizer updates；记录为 HX 91,283、SDPA 61,327、Smooth 128,045、LIF 93,002 词/秒。这是特定小宽度 CPU 内核的 update throughput。报告把设备标为单个 pinned CPU core，但源码只设置 torch 线程数，不自行设置 OS affinity；本次没有取回外层 pinning 的运行回执。需要保留该证据边界，不能把字面设备标签当作本轮独立硬件认证。

## 2. 金融结构确实使用了，但不是半轴 reset PDE 语言网络

`src/closed_form.py:Prices` 从有限期限 He–Xiong killed-diffusion resolvent 构造 endogenous boundary、bond、equity、monetary credit loss；`src/model.py:finance` L13 在三个本金值求值，并在安全裕量 `.04,.24` 两点预计算 affine 系数。每个 channel/token 的 `u=tanh(q+history)` 调整本金，`w=sigmoid(v)` 混合两点价格。

块间输出确实是唯一的归一化 log boundary 张量。原记录中切断这个接口，平均测试 PPL 从 397.34 变为 3079.25，说明它承载信息。然而这个结果本身不证明网络在每个 token 之间解了金融资产路径、吸收 flux、refractory distribution 或 moving-boundary transport。实际时序状态是上述固定指数滤波。

原作者自己的 `equivalence.json` 已指出更精确的表达边界：在两点共同混合权重与 affine principal 参数化下，价格反馈恰为

\[
 F(u,w)=a+b u+c w+d u w,
\]

四系数为 `−.9604733986, .8217564876, 1.6737679282, .3410699713`；边界输出仍为 `log1p(.2935240822*tanh(z))/.2935240822`。原记录的 20,000 点值/梯度等价误差小于 `7e−16`。因此该特定支持域的金融通道可以精确换成双线性多项式。它验证了一种可训练的金融结构参数化，不建立独有金融表达能力或全动态自由边界求解的优势。

### 追加来源一：连续裕量曲线控制

同一提交 `curved/` 把裕量改为 `x=.02+.78 sigmoid(v)`，采用 22 次 Chebyshev 价格近似以及实际多项式偏导，保持上述模型大小、语料暴露及 log-boundary 接口。`curved/curvemodel.py` 中仍是固定指数历史，没有在正的 continuation domain 内模拟单路径首次 default/reset。

| 3 seeds，2 epoch | 平均测试 PPL | 共同 15 秒时平均测试 PPL |
|---|---:|---:|
| 连续裕量真实价格曲线近似 | 398.30 | 515.39 |
| 训练前固定的最优均匀双线性投影 | 400.35 | 492.61 |
| 同 log-boundary 的普通平滑反馈 | 399.05 | 482.50 |

原记录包含价格曲率与双线性函数空间的分离证书及训练分布投影替换。它提供了比两点支持更强的曲率消融，但真实曲线在共同训练时间下仍落后于两个控制；也不能据严格函数分离推出任务质量或计算优势。具体来源是 `curved/README.zh.md`、`curved/summary.json`、`curved/curvemodel.py`；本轮没有重算该区间分离证明。

## 3. 追加来源二：已有全网无 BP 写入，质量代价已实测

`direct/write.py` 不是仅拟合 readout：

- `Writer.__init__` L65–L73 先取得全部 `named_parameters`，逐张量填入 NaN。
- `set` L107 起检查有限值、重复写入并记录逐张量 shape/SHA。
- `blocks`/`head` 写入 embedding、position、QKV、输出矩阵、FF 两层、LayerNorm affine 和词头。使用训练词统计、监督 fingerprint、局部 ridge 与共同协方差判别拟合；不是全网 NLL 的精确解析极小值。
- `finish` L190 检查写入键与全部参数名完全相等，第二遍分配的目标数和第一遍一致。
- 主入口 L202 起整个 writer 在 `torch.no_grad()` 下执行，源内没有 optimizer/backward 调用。

本轮从 `direct/direct-137-init71.json` 的 shape 独立求和得到 **34 个张量、1,144,579 参数**，与报告一致；第一遍和第二遍各 2,088,627 targets，总计 4,177,254。`init71` 与 `init11939` 的每张量写入记录及最终合并摘要完全一致：

`021b64c9e043820beeb2662fbd804ded60f37e63239de59091ae2ec2fa593d9c`。

这支持原型确实完成了整个匹配架构的参数写入，而非保留随机隐藏层。局部拟合使用训练期的未来标签/辅助目标，推理网络仍只接受因果输入；训练监督与推理时泄露必须区分。

| seed | 全网直接写入 test PPL | 等语料 BP test PPL | 匹配时间 BP test PPL | matched-clock direct / BP 秒 |
|---|---:|---:|---:|---:|
| 137 | 733.64 | 392.40 | 664.42 | 4.1855 / 4.1907 |
| 311 | 719.51 | 401.28 | 658.27 | 3.8151 / 3.8185 |
| 557 | 716.25 | 398.33 | 693.41 | 3.8208 / 3.8213 |

`direct/clock.py` L11 起对两臂先预热共同框架。direct timer 包含 `Writer` 构造和 `finish`；BP timer 包含 `Windows`、model、optimizer 构造及更新循环。双方评分在 timer 后，BP 到第一个超过 freshly measured direct budget 的更新停止。writer 重跑的状态 hash 必须等于既有记录。这个已实现的控制显示：**在该方法、规模及报告的 CPU 安排下，免去 backward 并未带来匹配时间的语言质量优势。** 不应将它概括成无 BP 训练不可能；它是一个完整、可分析且目前落后的构造方案。

`direct/target_time.json` 还记录 BP 首次观测达到 direct validation NLL 的训练时间为 2.799、2.789、3.743 秒，每 16 steps 验证一次。应保留两项限定：其首次过线只定位在相邻观测之间；`target_time.py` L10–L26 的 BP timer 把 Windows 加载、训练 permutation 与部分索引准备放在累计训练时钟之外，而引用的 direct 时间来自整个 Writer 构造/拟合。因此不能把这组数字另称为严格完全同口径的端到端首次达标速度证明。最清楚的匹配时间反例仍是上表 `matched_clock`。

原报告另有二元计数语言模型 PPL 266.38 的参照，本轮未扩展审阅该计数器源码，所以不把它用作新增独立结论。

## 4. Main 的多模态工程能力与训练证据必须分别表述

main `multimodal_stem.rs` L1–L7 明确定义：每个 modality 使用有界 Q24 affine projector；present modalities 按 manifest 顺序投影，missing modalities 填零并附 mask，再绑定 source/manifest/stem digest。`ModalityInputV1` 的输入已经是 `features_q24`，`project` L124 是线性投影。它确实提供了可执行的多模态拼接、缺失处理与 provenance 接口，不能当成空文档。

main `shared_encoder.rs:SharedEncoderDriver` L150 附近允许具体后端实现 `encode`；`SharedEncoderOwnerV1::encode_for_cells` 对每次请求调用一次 backend，并把同一 immutable feature slice 分享给各 Cells。这个实现验证 encoder 调用与数据绑定，不给出一个已训练的通用 raw-audio/image/text encoder。

已被本轮其他审计明确验证的 main 模型消费者，是 PenDigits 原始 16 个坐标到 phase/readout 的分类路径；见 `runtime/PHASE_ALGEBRA_AND_INTEGRATION.md` 及 `SOURCE_MODEL_MAPPING.md`。本次对上述 main 模块的读取得不到 raw audio/image/text 联合训练损失、对应训练数据、模型权重或跨模态质量测量。**这是具体已读路径的覆盖结论，不是“整个仓库所有分支从未有其他模态实验”的否定断言。** 远程分支清单还存在 raw AV/audio 等研究名称，本任务按范围没有继续追它们，名称本身也不能当成功结果。

## 5. 对当前 blocker 与新工作的准确修正

| 目标 | 已有证据 | 仍需成立的下一层结论 |
|---|---|---|
| HCSN 可用于真实语言目标 | 有官方 WikiText-2、完整概率词头、匹配 SDPA/SNN/smooth 控制和原始指标 | 更大模型/语料、长上下文、更多任务上的稳定质量与资源优势 |
| 全部参数可不经 BP 写入 | 有 34 张量、114 万参数、清空初值后的完整 writer | 在相同目标质量下的速度优势；局部目标与全局 NLL 的可控关系 |
| 金融曲率有独立作用 | 有两点支持的精确双线性等价，以及连续裕量的真实曲线消融 | 曲率贡献转化为同计算预算优势；不依赖特定受限比较臂 |
| 自由边界承载中间信息 | 有唯一 log-boundary 接口与 cut ablation | 完整 active/age law、moving-boundary transport、reset generator 的网络一致性 |
| 多模态工程接入 | main 有 Q24 projectors、mask、共享 encoder driver 与 digest 绑定 | raw modality representation 的训练、联合对齐、跨模态泛化与实际模型消费者 |

本轮新 generator/known-source compiler 应定位为**受条件约束的动力学生成器识别与成员性检查**，而不是仓库首次全网无 BP 训练。已有 `direct/` 的监督 fingerprint 训练器则是一条不同路线：它已具体构造所有权重，但没有解出金融 diffusion 的全局任务 Bellman 方程。后续研究应利用已有负结果缩小机制假设，而非重新证明仓库已经完成的“能否写入整个网络”。
