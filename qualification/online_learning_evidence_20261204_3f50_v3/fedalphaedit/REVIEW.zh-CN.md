# FedAlphaEdit 固定源码审查：合并等价的边界与完整成本

## 结论

FedAlphaEdit 提供了一个有价值、条件明确的组成规则：**对同一基座、同一表示坐标、同一投影和正则系数，若各客户端与集中式求解使用完全相同的固定 keys 和 residuals，则可以把局部闭式更新合成同一集中式线性系统的解。正则项在合并分母只加入一次。** 这适合研究 Hepta 中同一父模型、固定表示下的并行增量更新，但不能据此断言异构大模型权重可直接融合，也不能把多层本地编辑后的合并称为与集中式训练精确等价。[S1] [S2] [S3]

整个官方流程并非无反向传播：`compute_z` 对目标激活增量启用梯度，采用 Adam，并在普通及分块路径中调用 backward。闭式权重求解省去的是该步对权重的梯度迭代；目标生成、表示抽取、保持统计、分解、合并及评估仍有实际成本。[S4]

官方 Test A 把一次已算好的 GLOBAL 更新放入单客户端合并，再与该同一更新比较；在精确算术中，它对任意局部更新都满足单客户端回环恒等式。因此它有形状、转置和数值回环检查作用，却不能单独证明局部编辑器或多客户端 pooled 等价。Test B 才涉及两个不同局部编辑，官方明确将其排除在总 PASS 之外。下面给出源码、推导、精确有限维反例及成本边界；没有运行原论文模型实验。[S5]

## 1. 来源和实际完成范围

固定官方仓库为 `soutasuga/FedAlphaEdit`，commit `bc7eecab36c506cfad537cc31a1e083e48fe3cb4`，tree `0083a7dcef71cf821d5e8a38ca1e48cf32519aa4`。Git commit 接口读到的时间是 `2026-10-09T04:45:07Z`。本地保存 14 个实际文件，共 113,959 字节；每个文件均按实际内容复算 Git blob 和 SHA-256，与固定 tree 对上。完整清单见 `SOURCE_PIN_FINAL.json`。主要函数阅读全文，较大的 `g1_singleRound.py`、`memit_main.py`、`layer_stats.py` 只对本报告所述调用块逐段读取，未声称全仓安全审计。

任务指定论文为 `arXiv:2610.11033v1`、日期 2026-10-08。本次 arXiv abs/v1、HTML/v1、PDF/v1 均未成功读取；官方 README 可读。因此这里的确定性结论是**固定官方源码审查和独立代数推导**，不是全文核验论文所有定理、实验表或版本变更。论文日期未通过原论文页面二次核实。

最初按仓库根目录请求 `memit/...` 得到 404；实际源码位于 `CollabEdit/`。这几次失败保存在原检索回执，之后通过固定 tree 定位并取回实际 blob。没有把路径错误解释为代码缺失，也没有用别的仓库替代。

唯一执行的新计算是 Python 标准库 `Fraction` 的四个有限维精确算术说明，原脚本、stdout、stderr、退出回执均保留。没有加载 torch、模型、tokenizer 或数据集，没有执行官方 unittest、GPU、Cargo、训练或性能基准。

## 2. 合并等价究竟要求什么

### 2.1 从实际局部求解得到对称系统

设同一层输入宽度为 p、输出宽度为 d。客户端 i 的固定输入 keys 为 Kᵢ∈ℝ^(p×nᵢ)，固定目标 residual 为 Rᵢ∈ℝ^(d×nᵢ)。P 必须是共同的正交投影，即 P=Pᵀ=P²，β>0。以 Gᵢ≽0 表示可选历史 key 的未正则二阶矩。官方单轮示例使用 Gᵢ=0。

实际客户端使用的左算子是

\[
A_i=P(K_iK_i^T+G_i)+\beta I,
\qquad X_i=A_i^{-1}PK_i,
\qquad \Delta_i=R_iX_i^T.
\]

`A_i` 本身一般不对称，不能不加证明就把它改写为 `P(...)P+βI`。令 Q=I−P，左乘局部方程得到 βQXᵢ=0，故 Xᵢ=PXᵢ。于是实际解也满足

\[
N_iX_i=PK_i,
\qquad N_i=P(K_iK_i^T+G_i)P+\beta I\succ0.
\]

因为 Nᵢ 对称，

\[
\Delta_i=R_iK_i^TPN_i^{-1},
\qquad \Delta_iN_i=R_iK_i^TP,
\qquad \Delta_i=\Delta_iP.
\]

这说明实际局部代码与对称形式的关系来自“解落在 P 的值域内”，而不是两个算子在整个空间都相等。[S2]

### 2.2 合并分母只加入一次正则

源码的单层合并式为

\[
N_{\mathrm{all}}=\sum_i P(K_iK_i^T+G_i)P+\beta I,
\quad
\Delta_{\mathrm{merge}}=
\left[\sum_i\Delta_iN_i\right]N_{\mathrm{all}}^{-1}.
\]

代入上式即得

\[
\Delta_{\mathrm{merge}}=
\left[\sum_iR_iK_i^TP\right]
\left[P\sum_i(K_iK_i^T+G_i)P+\beta I\right]^{-1}.
\]

它等于把这些**相同的 Kᵢ、Rᵢ 块**拼接后求解一次的结果。若分母改为 `ΣPAP + mβI`，客户端数 m 会改变目标正则，通常不再相等。[S1]

需要同时固定的条件如下。

| 条件 | 不满足时的问题 |
|---|---|
| 同一父权重、层、维数、坐标和转置约定 | residual 不再是相对于同一个父模型的修正；异构维数甚至不能相加 |
| 相同的 tokenizer、上下文模板、输入及 key 抽取规则 | 同一文本 ID 不能证明 K 相同 |
| 相同的 P、β，以及精确数学中的投影性质 | 局部消去恒等式或保持空间不再共同成立 |
| pooled 与局部计算使用相同 K 和 R | 只能合并各自系统，不能冒称另一个 centralized 系统 |
| 历史统计、样本权重和去重一致 | 重叠历史或重复数据会改变真实目标和贡献权重 |
| 同一数值 profile | fp32 投影、fp64 solve、bf16 写回没有自动的逐 bit 等价 |

上面的 Gᵢ 推导是清楚标明的代数推广。当前已读单轮 driver 每个客户端初始化零 `cache_c`，关闭 `accumulate_kp`；server 的 `PAP` 来自本次 `kkts`。如果未来把非零历史 Gᵢ 接入，而上传端仍只给本批 `kkts`，上述推广不能直接套用。若各客户端复制同一份公共 G₀，集中式目标只需要一份 G₀，就不能在服务器重复加入 m 份。官方 README 也明确未包含多轮 driver；本次没有宣称完成多轮正确性审计。[S2] [S3] [S6]

## 3. 为什么实际多层客户端不会自动精确等于 GLOBAL

`execute_alphaedit_collab` 在每层先对**当前正在局部修改的 model**抽取 keys 和当前 z，再写入该层更新，然后进入下一层。恢复基座发生在整个客户端编辑结束之后。因此共享初始基座、共享最终目标 z 和共享 P，并不等于共享后续每层的 K 与 R。[S2]

这不是仅靠更高浮点精度就能消除的差别。下面的精确有理数说明使用两层标量模型 f(x)=b·a·x、初始 a=b=1、P=1、β=1，两个目标样本为 (1,1)、(2,1)。按源码的“剩余层数分摊 residual”方式，第一层更新分摊一半 residual，第二层使用完整剩余 residual。

集中式第一层 Δa=−1/6；两个局部第一层分别为 0 与 −1/5，通过正确加权合并也得到 −1/6。但是本地第二层 keys 是 1、8/5，集中式第二层 keys 是 5/6、5/3。随后得到

\[
\Delta b_{\mathrm{merge}}=-4/19,
\qquad
\Delta b_{\mathrm{GLOBAL}}=-5/23,
\qquad
\Delta b_{\mathrm{merge}}-\Delta b_{\mathrm{GLOBAL}}=3/437\ne0.
\]

此例目标 z 相同、基座相同、投影相同，差异来自真实的顺序表示变化。这是对适用条件的有限维反例，**没有冒充 GPT-2/Qwen 实测，也没有反驳固定 K/R 条件下的合并恒等式**。

另一精确标量例说明共同基座不可省：K₁=K₂=1，目标均为1，β=1，但父权重分别为0和1。相应 residual 是1和0，合并更新为1/3；相对于共同父权重0集中计算两个目标的更新则是2/3。同形状的不同父权重也不能直接当成同一个待编辑模型。

## 4. 官方测试实际证明到哪里

源码先调用一次 `client_edit(all_records)` 得到 g。Test A 随后调用单客户端 merge([g])，再与同一个 g 比较。在精确算术中，对任意 Δ 和可逆 N 都有

\[
\operatorname{merge}([\Delta],[N])=\Delta NN^{-1}=\Delta.
\]

即使传入与真实局部编辑方程毫无关系的 Δ，仍有这个恒等式。本次 Fraction 说明特意用任意 Δ=37/5，回环也成立。Test A 能发现实现中的形状、转置或严重数值问题，但不能单独验证 `ΔN=RKᵀP`，也不验证多客户端的共同输入前提。[S5]

Test B 实际分别跑两个客户端，输出更新偏差、局部消去误差与 pooled 分母偏差。源码最终 verdict 只取 Test A 和错误正则负控，不要求 Test B 通过；这与 README 的限制一致。`cancel_err` 的实际右端用的是两个本地 R/K 的和，局部消去误差很小也不等于证明它们与集中式 R/K 相同。[S5] [S6]

错误正则负控具有合理的代数意图：β=10，两个客户端 K=R=1 时，正确合并为1/6，重复加入 β 得到1/11。但实际 LLM 测试只检查错误 merge 与 GLOBAL 的误差超阈值，且不要求正确双客户端 merge 同时通过同阈值；顺序 drift 本身就可能造成超阈值。因此这个 verdict 不能单独证明测到了“只因 β 重复而坏”的因果区别。合适的最小增强是固定相同 K/R/P 的多客户端代数正控及独立 pooled solve，并与只改变 β 次数的负控成对比较；这不需要重新训练大模型。此处只是建议，没有改官方仓库或执行新增 tensor 测试。

## 5. “保持”保护的是哪一类量

若保持集合的冻结 keys 为 K₀，P 是 K₀K₀ᵀ 的**精确零空间**投影，则 Δ=ΔP 可以推出 ΔK₀=0。这约束的是该线性层在这些冻结表示上的变化，不是对所有文本、所有未来状态或全部知识的行为保证。

当前实现使用经验二阶矩 C₀ 和阈值0.02选择小奇异值方向，得到近似零空间。在精确代数、C₀≽0 和相同冻结表示下，如果该投影子空间上的特征值不超过 τ，则

\[
\operatorname{tr}(\Delta C_0\Delta^T)
\le \tau\,\|\Delta\|_F^2.
\]

这给出经验分布上的平均平方扰动界，既不等于零，也不覆盖没有落在这些统计约束中的输入。前层被更新后，保持样本的 key 本身也可能变化，不能继续把旧 K₀ 当成新网络全部行为。[S2]

官方 `kl_leak` 返回的量是二阶矩加权的更新范数及其归一化版本；名称中的 `kl` 不是输出概率分布的 KL 散度。`oons` 衡量更新矩阵落在投影外的比例；S2 最后右乘 P 可以把该值构造为零，仍不能推出生成质量或所有旧能力保持。与之不同，`compute_z` 目标中确实另有概率 KL 项，二者不能混写。[S1] [S2] [S4]

## 6. 无 BP 与完整时间成本的界限

### 6.1 目标激活优化仍用梯度

`compute_z` 固定模型参数，只优化被注入到层激活的 delta。这不是全参数 BP，但为了使目标 token 的损失和保持项下降，仍需经冻结后续网络求梯度。普通路径在每轮前向后计算损失，条件未结束时执行 backward 和 Adam step；分块路径也累计 backward。GPT-2 配置的迭代上限是20，Qwen为25，实际步数可能提前停止。缓存命中可复用此前目标计算，不能把首次构建成本记成不存在。[S4] [S7] [S8]

### 6.2 已读代码中的成本构成

| 阶段 | 实际源码行为 | 公平比较应保留的量 |
|---|---|---|
| 保持统计及 P | 每层经验二阶矩；冷路径需要样本前向、p×p SVD 和投影构造 | 冷/热缓存、样本来源、全层统计成本及 CPU 内存 |
| 目标 z | 上述激活梯度优化，或命中已有缓存 | 首次构建、命中率、目标 recipe、批次拆分和累计时长 |
| 每层局部更新 | K 和当前 z 的前向；Gram；dense fp64 solve；写回 bf16 | 所有层、所有客户端的前向和 CPU 求解 |
| 服务器合并 | 实际构造 dense PAP、dense 分子乘积和最终 solve | 合并时间/峰值内存及上传实际字节 |
| 能力评估 | 对编辑目标及保留项进行额外前向/生成 | 同质量阈值、完整评估与失败成本 |

对于单层 p 宽、d 输出、n 个 key，普通 dense 算术包含 Gram 的 O(p²n)、P 乘积和分解的 O(p³)、多右端求解的 O(p²n) 以及形成更新的 O(dpn)。当前 server 对每客户端的 PAP 使用 dense矩阵乘法，另有 Δ·N 的 O(dp²) 和最终 dense solve；不能把此实现总成本写成仅 O(p²)。这里是标准 dense 运算的规模分析，非本次测得时延；理论上可利用秩或分解改善，但已读函数没有实施这种替代。[S1] [S2] [S3]

实际 G2 driver 用一个 model 在 Python `for` 中顺序执行客户端，恢复后处理下一个，最终在同进程合并；它没有测量多台机器的通信或真实并行 wall time。若按此逻辑的 dense fp64 Δ 与二阶矩直接上传，每客户端每层逻辑载荷为 `8(dp+p²)` 字节。以代码标注的 GPT-2 XL p=6400、d=1600、5层配置计算为2,048,000,000字节/客户端；这是未压缩数学表示的字节计算，**不是实测网络流量、RSS或最优必要带宽**。可用低秩因子替代，但必须重新给出实际接口和成本。[S2] [S3] [S7]

仓库已有 `G0MemTracker`：阶段边界会同步 CUDA，并写阶段累计时长、显存峰值和 total wall。这个既有能力应保留。问题是本次没有取得对应完整运行结果，而 G2 每例结果里的 `time` 字段直接写0，G1 协作分支的该字段取最近一次局部编辑时长。不能拿这些 per-case 字段冒充从冷准备到评估的总成本。[S3] [S9] [S10]

官方 README 明说发布包没有一般能力的 GLUE harness、若干比较脚本以及多轮驱动。故不能据本次固定源码和四个精确说明，宣称“相同通用能力下比 BP 快多少”或“能长期在线无损合并”。这类结论还需要同质量标准、实际完整时账、真实评估和长期更新记录。[S6]

## 7. 两个具体复现/来源边界

**统计语料快照不一致。** README写 Wikipedia `20220301.en`，实际 `layer_stats.get_ds` 的 Wikipedia分支指定 `20200501.en`。这是可定位的文档/冷路径差异；缓存命中时并不能仅凭这行断言已发布实验到底用了哪一份数据。本次没有下载或重建统计，实际缓存内容来源仍需原件证明。[S6] [S11]

**研究缓存名称不是可信来源证明。** P 缓存读回检查形状；z缓存路径编码模型名称、数据集、层、clamp和case ID，但没有在已读入口校验完整父权重、样本内容、目标 recipe、上下文模板与统计文件的内容身份。`get_context_templates` 还有进程内缓存和可选固定模板文件；默认生成通过随机采样，固定 shard seed 不等于固定所有模板。这在受信单机研究里可作为复用约定，但移植到不可信多用户 Hepta 时，不能凭文件名或签名就认证该 Δ 来自声称的父模型和数据。[S2] [S3] [S12] [S13]

## 8. 对 Hepta 原目标的具体含义

可以借鉴的是**固定表示、同一实际父模型下的统计组成方式和正则只计一次的协议条件**。Hepta 的数值 head 若已有固定表示与累计未正则 moments，可以把合并目标准确写成一个共享线性系统；继承的保持统计、样本去重、撤回和当前父 artifact 必须在真正 owner/read-set 中对应，而不能另附任意 dataset digest 就宣布成立。

这篇方法没有补齐普通 agent 轨迹到可信目标 R 的语义映射，没有证明客户声称的 keys 来自实际输入，也没有给出异构基座的公共坐标认证。若要跨代复用，必须区别表示版本与 head 参数版本，证明相应 driver 不受被排除状态影响，并保留 actual-input、recipe 和成员/current-read-set 绑定。同模型名称或相同向量宽度不够。

若所有客户端使用不同教师，输出文本可以通过任务定义变成同一个学生模型的监督数据；这与把不同教师权重直接套入本合并公式是不同的数据路径。前者仍要处理可验证用途、当前授权、目标质量、冲突、保持及未来效用。编辑数、签名、源哈希和矩阵相加次数均不等于 useful-work 奖励。

最小下一项有价值的验证是：在真正已接通的 fixed-parent head 路径上，固定同一 actual feature/target集合及原保持目标，把局部充分统计的合并与独立集中式解比较；负例只改变一次正则、父模型、表示版本、一个样本重复或真实撤回。之后再测试真实跨层 key drift，并单独报告近似误差。没有必要为验证这些条件启动长时间大模型实验。

## 9. 本次结果及保留的 OPEN

`EXACT_COUNTEREXAMPLES_RESULT.json` 中四项实际标准库算术检查通过：正则只加一次、单客户端任意更新回环、不同父基座反例、两层顺序 key drift 反例。脚本 SHA为 `74bf77562c366000bdba5cbb34d12a02365a20caaeb6a84491f4c2e5b27b329a`，stdout SHA为 `e6e2af3b023ed9493127ab1a9efffd13e46aac9775d9803f5d9ade021c1ea779`。没有重跑该检查来凑计数。

仍 OPEN：原论文全文与实际表格核验；官方模型测试和冷/热完整运行记录；同质量 BP 比较；真正分布式通信成本；长期多轮撤回/重基座正确性；跨模型坐标映射；不可信客户端的实际计算认证；普通轨迹目标质量及链上 useful-work结算。这些不能被本报告的代数恒等式或已有源码审查覆盖。

## 固定官方源码引用

以下引用全部指向上述固定 commit。完整 SHA、Git blob、读取失败及成功回执另存 JSON；URL 可供根报告独立打开。

| 引用 | 实际源码 |
|---|---|
| [S1] | 单层 NS 合并 |
| [S2] | 局部 AlphaEdit、P、保持指标 |
| [S3] | 实际单轮客户端和合并 driver |
| [S4] | 目标激活梯度求解 |
| [S5] | 官方 one-shot 测试与 verdict |
| [S6] | 官方 README 与发布范围 |
| [S7] / [S8] | 两个实际模型配置 |
| [S9] / [S10] | 基线 driver 与完整阶段计时入口 |
| [S11] | 二阶矩实际数据快照 |
| [S12] / [S13] | 上下文缓存及随机生成路径 |

[S1]: https://github.com/soutasuga/FedAlphaEdit/blob/bc7eecab36c506cfad537cc31a1e083e48fe3cb4/CollabEdit/memit/nsmerge.py
[S2]: https://github.com/soutasuga/FedAlphaEdit/blob/bc7eecab36c506cfad537cc31a1e083e48fe3cb4/CollabEdit/memit/alphaedit_collab.py
[S3]: https://github.com/soutasuga/FedAlphaEdit/blob/bc7eecab36c506cfad537cc31a1e083e48fe3cb4/CollabEdit/experiments/g2_singleRound.py
[S4]: https://github.com/soutasuga/FedAlphaEdit/blob/bc7eecab36c506cfad537cc31a1e083e48fe3cb4/CollabEdit/memit/compute_z.py
[S5]: https://github.com/soutasuga/FedAlphaEdit/blob/bc7eecab36c506cfad537cc31a1e083e48fe3cb4/CollabEdit/experiments/g2_unittest_oneshot.py
[S6]: https://github.com/soutasuga/FedAlphaEdit/blob/bc7eecab36c506cfad537cc31a1e083e48fe3cb4/README.md
[S7]: https://github.com/soutasuga/FedAlphaEdit/blob/bc7eecab36c506cfad537cc31a1e083e48fe3cb4/CollabEdit/hparams/AlphaEdit/gpt2-xl.json
[S8]: https://github.com/soutasuga/FedAlphaEdit/blob/bc7eecab36c506cfad537cc31a1e083e48fe3cb4/CollabEdit/hparams/AlphaEdit/qwen2.5-1.5b.json
[S9]: https://github.com/soutasuga/FedAlphaEdit/blob/bc7eecab36c506cfad537cc31a1e083e48fe3cb4/CollabEdit/experiments/g1_singleRound.py
[S10]: https://github.com/soutasuga/FedAlphaEdit/blob/bc7eecab36c506cfad537cc31a1e083e48fe3cb4/CollabEdit/util/g0_mem.py
[S11]: https://github.com/soutasuga/FedAlphaEdit/blob/bc7eecab36c506cfad537cc31a1e083e48fe3cb4/CollabEdit/rome/layer_stats.py
[S12]: https://github.com/soutasuga/FedAlphaEdit/blob/bc7eecab36c506cfad537cc31a1e083e48fe3cb4/CollabEdit/memit/memit_main.py
[S13]: https://github.com/soutasuga/FedAlphaEdit/blob/bc7eecab36c506cfad537cc31a1e083e48fe3cb4/CollabEdit/util/generate.py
