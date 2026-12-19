# 从 actor 工程验证到自然任务学习：前瞻协议草案

状态：prospective_only；本文件没有启动训练、采集数据、下载权重、改动冻结 actor，也没有把工程回执当成科学结果。
源码与已有结果观察以研究提交 61c6aace119cd6445f52b48c1e4e962ef515f0af 和所列官方固定提交为基准。
该文是研究决策与实现建议；数据条目、所有资产身份、费用、超参数和最终样本量尚须写入新的不可变 RUN manifest 才构成可执行科学协议。

## 1. 当前应做的选择

下一次真实学习应检验“外部质量是否支持按状态分配生成计算”，而不是让现有 147 参数示例继续优化内部四个 sigmoid 分数。

已有 147 参数四 neuron actor 解决的是联合路径概率、初始 gap 梯度、随机动作/STOP、有限预算、费用和一阶反向传播的工程接线。它的 reset 噪声没有获取外部观测；TEXT/AUDIO/IMAGE/VIDEO 是命名的标量通道，不是自然语言、音频、像素或视频生成器。

默认 profile 的 STOP 退化已有独立解析证明，不需要一次训练来再次发现：

- 固定 decoder 下，任意一次 refinement 相对立即 learned STOP 的回报差不超过 −202336550470271/6400000000000000，约 −0.031615086。
- static STOP 还省去 0.01 的真实 policy 费用。
- 若全部 147 参数训练而仍用原内部 G，直接提高四个 decoder bias 就能把实数 sigmoid 质量推向 1；F64 还会提前饱和。这个目标不能检验外部任务能力。
- 因此默认 actor 只保留为工程与解析负对照。替换外部目标后的 toy actor 可以诊断优化器，但优先级低于已有真实 MUNI 组件上的自然缺失模态任务。

建议下一科学层为：caption → image feature，固定外部 CLIP 图像目标，先只学习有限预算的 FINISH/CONTINUE 策略。该层优先查明固定生成环境的质量—费用关系。联合 encoder/flow/decoder 研究的必要门槛是外部评分、成本、真实采样和对照已验证，以及新联合梯度接口获准入；不要求 L1 必须先获得正改进。第一层只有一种生成输出，不能直接回答四模态 portfolio 优越性。

解析依据：独立默认 STOP 证明 Git blob 5fc5b60a19a884110494b3131e5ad2059134fe68；冻结 actor blob 39a098712a83959c9484a92588299a60b7d1aa37。

## 2. 已有可复用证据与真实缺口

| 项目 | 已有真实证据 | 本草案不据此声称的内容 |
|---|---|---|
| MUNI released subset | 原 CPU component 实验加载 243,085,824 参数，真实调用 text/image/audio encoder、prior、image flow、audio feature decoder；权重未变 | summary 明确 synthetic_feature_inputs=true、natural_media_evaluated=false、training_steps=0；未证明自然 caption 路径 |
| MUNI cursor | 已有固定 Euler/Heun/CFG 轨迹和 NFE 一致性工程；普通 Torch fixture 与 released component 范围分开 | 不能自动覆盖新 FINISH adapter、学习策略、端到端梯度或真实质量 |
| 自然 image pilot | 8 张公共图片、CLIP ViT-L/14、MUNI image posterior → image feature 的固定协议和源已归档 | identity-copy 是描述性闭环；当前结果恢复由主任务负责，不能写成已获 heldout 优势 |
| 147 actor | 完整 source、8-stage gate、12 次完整 147 维 VJP、72 个 LR 有限差分对的候选与唯一 CI | 本文冻结时 CI 50015443036 仍排队；旧三步 gate 成功不能充当该新 gate 通过 |
| 原 T4 18 trajectories | 原 terminal/stdout 报告运行完成，19 个科学数据制品尚未收齐 | 未读取科学指标，不能据 stdout 选择最佳结果；原 attempt 不得重放 |
| 自然 caption | 官方输入结构已经源级确认 | EmbeddingGemma revision、tokenizer、模型文件、许可状态、text stats 实际字节、完整 split 尚未准入 |

MUNI component 原 summary：control/real_backbone/muni_pretrained/results/actual_v1/summary.json，blob 9e13e11a3c74548715cd719db9bad8f286c2e176。
自然 image pilot：control/real_backbone/muni_natural_features/PROTOCOL.md，blob 8285a538b289cc3635f14221ce6ebef0cd971083。
所有这些路径均位于 experiments/multimodal_output_portfolio/ 下。

## 3. 自然文本条件必须保持真实特征基底

官方 MUNI 固定源码：
https://github.com/KAIST-Visual-AI-Group/MUNI/tree/581bcab7921f2046342c294dc4559c806d5e301c

| 边界 | 固定源码实际含义 | 新实验的准入要求 |
|---|---|---|
| caption → text feature | scripts/data_prep/image_text_audio/features.py 使用 SentenceTransformer 的 EmbeddingGemma-300m；model_kwargs dtype=bfloat16；normalize_embeddings=False | 固定完整模型 revision、tokenizer/config/pooling/prompt/truncation 行为、权重与依赖字节；不得用 CLIP text 替换 |
| text standardization | 转 F32 后按原 text mean/std 标准化，输出 N×768 finite 数组 | 原 gemmae_text_mean.pt / gemmae_text_std.pt 字节固定、shape/正 std/finite 检查；不能重算为本任务测试集统计 |
| text posterior | released text ResidualMLP：768 → 1536；后半加 −2 并 clamp[−15,5] 为 log variance | 严格 state_dict 权重映射；mean 与 sampled posterior 是不同声明 |
| PoE | muni_poe.yaml 的 prior_expert=false；单一 text expert 的精度归一化数学上给回该 expert | 保留实际运算/数值范围；不能额外加 N(0,I) expert 或静默换 Hellinger |
| image flow | 条件是共享 latent posterior；初始 image flow state 是独立噪声；两者不是同一个张量 | 分别记录 posterior noise 与 image flow noise；本层冻结所有 pretrained 参数 |
| image target | OpenAI CLIP ViT-L/14 raw image feature，按 image 专用统计量形成 MUNI basis | target 仅进入训练 loss 与评估；生成器、policy 特征不得读 target |
| joint update | 官方 FlowDecoderAdapter.sample 受 torch.no_grad 装饰；compute_loss 使用 scale_grad | 新 NDU joint objective 需要另做真实 differentiable wrapper；不能把原 sample/训练 surrogate 的梯度当新目标梯度 |

CLIP 固定源码提交 d05afc436d78f1c48dc0dbf8e5980a9d471f35f6，ViT-L/14 checkpoint 932,768,134 B，
SHA256 b8cca3fd41ae0c99ba7e8951adf17d267cdb84cd88be6f7c2e0eca1737a03836。
当前 image quality 源：quality_contract.py blob 3483f8f79bc9b66949f51962c85ebb1925ed2df7；quality_components.py blob 1b61738753f7738f0b7c263694757be2267faa2f。

官方 source MIT license 不替代 foundation model 或原数据许可。
官方 README 明确 EmbeddingGemma/Gemma 模型需按提供方条款获取；本草案没有验证账户同意状态，也没有接受新条款。
官方自然特征依赖包含 sentence-transformers==5.4.1、transformers==5.4.0；不能把原仅 Torch/NumPy gate 的锁文件宣称为完整自然 pipeline 环境。
官方 BF16 文本路径在拟选 Colab/Kaggle 实际设备上的可用性尚待验证；不能默认 T4 能按同一数值合同运行，也不能静默换 FP32/量化。

## 4. 两层目标必须分别报告

### L1：固定环境，只训练计算控制器

固定 EmbeddingGemma、text MLP、posterior 规则、MUNI flow、image normalization 和外部 CLIP scorer。
只更新新小控制器参数。它可观察 caption 条件、已经计算的 flow state、时间格点与剩余预算。
环境随机性来自预声明的 posterior/flow base noise；不能使用 target、未来 field、future terminal candidate 或任何由 target 计算的质量信号作为 policy 输入。

这检验的是固定生成模型上的计算调度。固定环境的 policy-improvement/Bellman 结论只在各自证明前提内适用。

### L2：联合学习生成机制与控制器

新候选可更新 text latent encoder、flow 或其他明确列出的可训练模块；基础文本 encoder 是否解冻必须另列。
固定外部 scorer、reference targets、费用和风险目标，不能让 reward network 随生成器一同自我抬分。
先做低秩/小模块或有限参数块的候选比盲目全量 243M 更新更易定位收益来源；具体容量/步数须预声明，不能在测试集上选择。

L2 不受“固定环境，只改 policy”的局部改进定理自动保护。
需要新的采样图、source pins、完整 trajectory 梯度验收、训练/选择协议、独立真实-law 候选评估与回滚。
固定环境 cache 不能在模型变化后继续作为新真实环境数据使用；若复用，只能明确成为旧模型上的离线 surrogate。

## 5. 最小有限预算生成任务

只在 u<1 的合法 prefix state 上做决策。固定线性 Euler grid、noise_scale=1、v prediction、CFG=4、rescale=0，先复用已验证的基础定义。

- CONTINUE：支付一次真实 field query，再沿下一个固定小格点做 Euler 更新。
- FINISH：支付一次真实 field query，直接从当前 u 用 Euler 一步到 u=1，得到合法的 terminal image feature。
- 所谓一次 field query 在 CFG=4 下包含 conditional 与 unconditional 两次 backbone forward，即 2 NFE；batch NFE 与 per-example NFE分别记。
- 预算/H guard 触发时做强制 FINISH：仍支付 terminal field 费用，但没有虚构的 action probability 或 policy 调用。
- 当下一格点已是 u=1 时，CONTINUE 与 FINISH 是同一计算：直接 forced completion，不评估 policy、不增加虚构 action factor 或 policy 费用；仍支付该次真实 field。
- 已到 u=1 则直接终止，没有多一次 FINISH、field 或 policy。
- 初始预算先扣 encoder/init，并预留 terminal field 和输出变换成本。只有付得起 policy + CONTINUE 且仍保留 terminal reserve 时才评估 policy。
- 实际 FINISH 后 reserve 转入 spent 一次，不重复扣剩余额度。
- fixed-plan baselines 跳过 policy NN，不虚构 policy 费用。

这是新的 terminalization 语义。已有固定 cursor 的中间 latent 不能直接当完成输出；也不能修改旧 snapshot 的 grid 再称旧 conformance 自动覆盖新语义。

可定义全部候选 terminal feature y_k = z_k + (1−u_k)v(z_k,u_k,c)，k 为已完成的小步数。
Euler v 不依赖 u_next，因此新实现有可能把 CONTINUE 与 FINISH 的 field 结果共用；只有显式实现且实际 counter 证明只调用一次时才可记这项节省。
原始 naive 两次调用必须如实记两次。离线枚举全部候选的训练成本与真实部署只走一条路径的成本必须分别保存。

## 6. 固定外部质量、费用与风险目标

建议 primary quality 使用反标准化后的生成 CLIP image feature与该 caption 对应图像的固定 CLIP feature 之间的有界 cosine proxy：
Q = (1 + cosine)/2 ∈ [0,1]。
零范数/非 finite 输出必须有预声明、所有方法相同的失败处理；若 L2 需要梯度，normalization floor 与其梯度定义也须先冻结。
Cosine只检验方向，不能说明生成feature norm或图片真实性。可在quality结果打开前预声明有界norm项或独立固定guard，例如 r=||y_raw||/||target_raw||、Q_norm=min(r,1/r)，并明确零/nonfinite范数规则；Q_dir*Q_norm也是候选复合目标。这里保留其为候选/guard，没有把它静默替换为已冻结primary。MSE、固定 gallery retrieval、worst-quantile quality 可以补充，但不能在看到测试结果后替换 primary endpoint。
Caption 对应多种合理图像；该 proxy 衡量 paired feature fidelity，不等于人类语义质量，也不证明生成像素质量。

终端回报为固定外部 Q 减去明确声明的费用。
本层优先采用 gamma=1，避免把初步 compute allocation 与额外的时间偏好混在一起；若使用 gamma<1，须给出完整 timing/费用定义与独立 profile。
固定 encoder 成本在各方法相同时仍记录，不能从端到端成本报告中消失。
NFE、declared integer work units、MAC 估算、实际 wall/CPU/GPU 时间是四种不同量，不互相冒充。

对固定根中心 c、eta≥0：
J_eta = E[u_eta(R−c)]，
u_eta(x)=−expm1(−eta*x)/eta；eta=0 用 x。
同一 eta 下最大化 J 与最大化该根分布的 CE 相同。
不得把平均 prompt 条件 CE 与把 prompt 一起抽样的根 CE 混为一个 estimand。
风险 primary eta 与 neutral 对照，以及费用价格 lambda/cost、质量门槛必须在任何用于决定这些常量的 quality 结果打开前冻结；或者预声明完整价格网格/Pareto，严格只用独立 validation 选择，再冻结后打开 test。不能事后调价制造非退化收益。建议比较 eta=0 与 eta=3，但当前仍是草案建议，不是已执行科学常量。

根 reward 的硬界来自 Q∈[0,1]、预声明总费用上限和终止规则。
所有梯度/统计误差预算引用这同一组界，不从观察到的最小/最大值反推“必然有界”。

## 7. 用条件精确枚举检验学习，而不把固定历史工程当总体验证

对于固定 caption 与固定独立 base-noise 世界，L1 的 prefix states/terminal candidates 不随控制器参数改变。
在第 k 个合法状态，令 h_k 为 FINISH 概率，s_k=Π_{l<k}(1−h_l)。
条件期望为合法 stop positions 的 Σ s_k h_k u_eta(R_k)，再加最后强制 terminal 项 s_K u_eta(R_K)。
强制终止没有额外 h_K 或 action score。

对这个有限 action expectation 求导是该 fixed-world 条件目标的精确 action 梯度。
它仍只消除了 action 抽样方差；对 caption/noise 的总体积分、训练 bank 之外的泛化以及数值误差都没有因此变成精确。
固定 bank 重复训练是明确的 finite empirical objective，可以采用，但不能把每一步称为新鲜总体无偏估计。

独立验收分三层：

1. 工程：冻结数值世界上，条件 hazard enumeration 的 autograd 与独立解析概率乘积/有限差分相符；保留强制终止、最小预算和 mask 边界。
2. 估计器：同一组真实生成的固定世界上，用预声明独立 action stream 做完整 trajectory LR 梯度，报告其均值/协方差/与条件精确梯度的差。不要只挑一个相近 seed。
3. 科学：新鲜且独立的 train/validation/test worlds，以真实部署路径采样或预声明条件枚举评价固定候选，报告质量与实际计算。固定-history VJP不能替代此层。

L1 score 必须包括所有实际 stochastic policy decisions 的 selected log probability，包含 voluntary FINISH；forced terminal没有 score。
固定环境下，原始 R 对 policy-only 参数的 fixed-history path partial 为零，这是结构零，不是梯度错误。
合法 critic/control-variate baseline 必须在选 action 前可测并对该动作条件均值为零；其训练数据和输出须 stop-gradient。直接减去依赖已选动作或 target 泄露的基线会改变估计器。
全局非线性 u_eta(R) 的 score 系数不能无证明换成普通未变换 reward-to-go。

L2 在独立 base noise 坐标上可用 reparameterized posterior/flow path derivative，加上 stochastic policy score。
不能同时把同一 Gaussian reparameterization 又重复计一份 Gaussian LR；也不能把 Hepta reset law score贴到没有该 reset law 的 MUNI ODE 上。
若引入新的真正 Hepta core，必须重新给出转移 law、数值 sampler、score与共同历史坐标证明。

## 8. 数据、随机性与选择隔离

数据 manifest 以图像/场景组为最小单位。所有 captions、同图裁剪、近重复和同源衍生样本进入同一个 split。
输入只含caption；配对 target 图像只供训练损失/外部评价，不通过索引、文件名、缓存特征或人为设计的 prompt 泄露给 controller。

建议的资源规划起点是 1,024 train groups、256 validation groups、512 IID test groups、512预声明 OOD groups；这是待审的规模建议，不是精度保证，也不是已存在数据。
若资产或计算只允许更小 pilot，应称描述性 pilot，并在运行前改清 scope，不能减少样本后保留强统计结论。
OOD 应按预声明场景/组合/来源划分；阈值与分组规则只用训练元数据决定。
公共图像可能进入 foundation pretraining；“对本次 controller/adaptation heldout”不能被写成“预训练未见”。

每个 split 使用独立随机流；键至少含 split、training seed、group id、posterior replicate、flow replicate、policy replicate。
跨算法可用保持各自正确 marginal law 的配对 common random numbers。两臂差值方差包含 −2Cov 项，精度可能提高也可能下降；必须报告实际配对结构与变异，不能预先保证降方差。
训练、选择、最终报告不能重用同一 noise stream。训练 seed 建议至少 3 个配对独立实例，精度仍由完整结果而非 seed 数保证。
不把一张图的几十次噪声重复当作几十张独立自然图像。

Validation 独立选择一次预声明 checkpoint/超参数方案，记录所有候选及淘汰理由并冻结模型 hash 后才打开 IID/OOD。
主结果遵守这次预声明 selection；另报 final update 敏感性，不用事后“最后一步”替换原 selection。
同一 test 不反复拿来挑候选；若做顺序新候选接受/回滚，采用新鲜配对样本与明确 alpha spending/全候选同时界，另留一次最终 untouched report split。

## 9. 最小有信息量对照

| 对照 | 回答什么 | 成本与边界 |
|---|---|---|
| 固定 1/7/25 完整 Euler plans | pretrained generator 的基础 quality/compute 曲线 | 每个 plan 真正到 u=1；1/7/25 的 grid 不等同于同一个25步轨迹的 prefix |
| 最便宜合法 complete plan | adaptive policy 是否胜过可部署强 STOP 基线 | 仍付 encoder、terminal field 与输出变换；不付不存在的 policy NN |
| 预声明 cheap state heuristic | 收益是否只是简单剩余预算/状态范数规则 | 不读 target；规则在 test 前固定；真实控制成本另计 |
| L1 eta=0 与 eta=3 | risk 选择是否改变 tail/均值/费用 | 同一固定生成环境、paired seeds、同一 root reward |
| L1 条件枚举梯度与 sampled LR | 接线与估计方差如何影响优化 | 同一 empirical bank 与更新预算；条件枚举训练成本如实另记 |
| FastFlow 风格 finite-difference velocity + bandit skip | 检验停止控制是否优于已有动态跳步思想 | 官方代码仓库在本次只读观察中为空；须先完成可复现适配，不声称已实现；外推/调度仍有实际费用 |
| train-only caption-feature → image-feature 低容量回归 | 复杂生成控制是否胜过直接 feature预测 | 外部targets仅train；正规化/容量由validation；声明不同生成分布与模型容量 |
| image identity-copy | 测 feature basis/encoder-decoder 闭环的描述性参考 | 缺失模态任务中看到答案，不是可部署竞争方法 |

FastFlow 官方 ICLR 2026 页面：https://proceedings.iclr.cc/paper_files/paper/2026/hash/d58e4a96eebe794c6ab8a96893013dee-Abstract-Conference.html 。它通过已有 velocity 的有限差分外推跳过部分 full NN 查询，并用 bandit 决定跳步；所谓零计算不能解释为实际外推、调度或内存操作免费。本次官方 https://github.com/Div290/FastFlow 的 README 返回 empty-repository 404、HEAD tree 返回 empty-repository 409、metadata size=0；原始只读观察 Git blob 9c95cf118995ff00bc00430fcb1f5bdf12042e86。因此这是需要后续 source/论文算法适配的强对照方向，当前不能给其运行成绩或冒称 official reproduction。

固定策略主对照须由 validation 中最强的预声明完整 plan 冻结后再开 test；只报一个有利的弱固定步数不足以支持自适应收益。

不要求一次大 factorial 覆盖所有项。最小主科学比较可以先固定 plans/cheap heuristic 与一个 L1 conditional-expectation controller，再做 eta-neutral配对。
Sampled LR 是独立估计器检查，只有确有研究问题时才另训练完整一组；不为凑实验重复耗算力。
L1 优先提供固定环境诊断；发现该环境没有自适应收益也是有效结果，不阻止针对生成机制瓶颈预声明 L2。L2 的真正前置条件是固定外部评分、完整成本、真实采样和强对照得到验证，并通过新的 joint 梯度准入；不得把取得正改进当作人为的研究许可门槛。L2对照至少包含固定环境policy-only、同容量但固定policy的生成更新以及联合更新；预算/训练数据均须说明是否相等。

## 10. 统计、失败与真实结果格式

每个候选保存全部 group×replicate×training-seed 行，不只 best checkpoint/best seed。
至少包含：Q、raw R、u_eta、root CE估计、NFE分支/总数、policy调用、init/terminal调用、budget residual、terminal reason、异常、峰值内存、实际 wall/CPU/GPU 时间及硬件/软件版本。
CE按原样本总体一次形成；先算每张图CE再平均属于另一报告项。

Primary paired difference按自然group聚类，并另展示training-seed变异。小样本bootstrap只作为近似，不冒称分布无关保证。
有界 utility 的 simultaneous concentration gate可用于接受/回滚，但需要预声明容差、delta、候选次数、预算与实际新鲜样本数。
达到固定计算上限仍区间过宽时结论是未决，不能换成只报p值或选择有利指标。
NaN、OOM、超时、模型/资产不匹配、失败样本处理都必须保留；质量失败不能从平均值分母中静默删除。

现有工程回执与新科学回执分开：CI证明代码按固定fixtures工作，不能证明训练改进；真实训练日志证明执行，不能单靠loss下降证明heldout提升。

## 11. 计算计划与当前可用性

优先使用 HeptaRuntime 正常 Colab/Kaggle入口；资源选择基于实际模型/数据/设备契约，而不是为获得GPU名义而绕过制品上限。
原 Colab step-projection attempt 仍由主任务负责认证、19文件回收与资源释放；本任务不得重放原科学 request、借新 ID绕过去重或占用原未知资源。

新任务首先只做正常资产/环境准入：
完整文本模型/tokenizer及统计量、固定MUNI/CLIP字节、依赖锁、license/access、dtype/设备、磁盘临时写入与产物上限、外部split manifest。
CPU工程 gate只需小fixtures；自然feature采集和flow world bank优先Colab/Kaggle。当前CPUvenv存在不能推出新EmbeddingGemma依赖或GPU就绪。

费用预估按真实调用公式，不报未经测量的训练小时数。
若每个 world用25步Euler、CFG4，完整prefix需要50 sample-NFE；naive每位置另做FINISH的额外调用还须相加。
只有新velocity-cache验收证明可共用同一field时，全部FINISH候选的代数构造才不增加field-NFE。
完整7步固定grid对照通常还需14 sample-NFE，不能从25步prefix中伪取。
以上不包含自然encoder、policy、训练反向、质量target提取、数据搬运和离线全部world采集。

先冻结一个小吞吐准入profile，记录batch size、实际NFE/s、模型常驻/峰值内存和序列长度，再估算完整cohort的成本并冻结资源上限。
不能因T4/CPU实际超限而在同一结果身份内暗改dtype、batching语义、样本量、费用或期限；失败回执保留，修订另立前瞻版本。

## 12. 建议实现顺序与退出条件

1. text_basis_contract.json：精确自然文本依赖/模型/tokenizer/stats/weight-map/许可来源与外部source hashes。
2. caption_split_manifest.json：组级去重、split、输入target隔离、公开数据条款与预训练重合范围。
3. finish_continue_reference.py：固定field/query与terminalization、reserve账本、cached field显式计数；新小工程oracle。
4. build_world_bank.py：仅train/validation规定数据；保存base-noise、完整source/asset/split身份及真实调用；test bank独立封存。
5. train_policy.py：有限条件hazard目标与独立sampled-LR检查；固定更新数、seed、validation选择。
6. evaluate_candidates.py：原law真实部署采样、配对行、fresh candidate gate、完整失败/费用/环境回执。
7. joint_generation_reference.py：仅在需要L2时新增；先新梯度gate，再真实训练，不复用no_grad sampler作训练。

每一项都先做具体可核验的输入契约。资产未准入时继续源/数学工作，不能声称自然任务已具备；数据未分割时不能进行有结论的学习；无完整回收时不能宣称科学成功。

## 13. 与原始全模态 Hepta/NDU 目标的距离

此路线能补“真实预训练生成器 + 外部缺失模态目标 + 有成本计算控制”的一环。
它尚不具备四种自然输出的共同可校准utility、video生成/同步、跨模态冲突与互补、真正共享预算多输出调度、Hepta reset native kernel/GPU梯度、海量encoder训练或全分布最优性证明。
MUNI此官方配置覆盖image/text/audio，不能把video槽位命名当视频能力。
有限H、有限动作、固定资源价格与有界外部proxy上的最优性也不能改写为一般大模型的全局最优输出质量。

HIA可承载typed动作/预算/费用、source和资源身份、调用guard与可复查运行语义；已有native guard证据不能自动说明它能运行MUNI tensors、生成梯度或使自然质量提高。
真正的Hepta整合应在新转移与接口定义后接入；MUNI ODE/control层不应冒用瞬时reset law的概率解释。

## 固定来源索引

- MUNI features：0671928b5a13723f982926d2ea6bbde3e8ce2ca3。
- MUNI data config：377b6b78870ac1043c01b237bc406924af45d24c。
- MUNI aggregation：849930f6a35975dc139bae721f6aa53d1a9dafd2。
- MUNI posterior/core：b673cb78e8c74f16de1de37cadb8ce0de7a5b045。
- MUNI flow：hepta归档blob 1a159225ca2c8322f024a24d00e5d55afc52e662。
- MUNI evaluation model/stat loader：d50885848d2dd5986380ebc6a0ab6b2a67058ade。
- MUNI requirements：d5dd44292e780ca8b0622a54efc2abf40e96a106。
- text mean目录元数据：0e9a15c03aace637b1da65da61d4287e893d6dae / 4297B；text std：6c569d444a2fd413c8ee2f395e17609f27970683 / 4292B。这里只读目录元数据，未反序列化或准入其内容。
- EmbeddingGemma本体/tokenizer的确切revision与文件hash尚缺；不能拿以上源码blob代替模型身份。

本草案没有训练结果，没有数据或模型下载，也没有更改任何原科学协议。
