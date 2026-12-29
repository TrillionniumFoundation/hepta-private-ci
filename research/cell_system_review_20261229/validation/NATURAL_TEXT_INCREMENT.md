# 自然文本增量审计：固定 378b4f4b，训练、递推、重载与长记忆边界

## 1. 固定范围与结论

本审计只读比较 `3d15d49fd56e5d20957f05c3a8882fa4881605c2..378b4f4bffa81b7bda04efbe44267761633712ee`。差异为 **8 个提交、44 个新增文件、4,113 行**，全部位于 `research/ndu_portfolio_continuation_20261229/natural_inputs/`。下文的 `N/` 均指该目录；引用一律固定到 `378b4f4bffa81b7bda04efbe44267761633712ee`，不追随后续 main。

**结论：全局“尚无自然文本 encoder/decoder、没有真实文本训练或权重重载”的说法已过时。** 这一增量已有单本书的 byte-level embedding → HCSN recurrent body → vocabulary head 真实训练、逐 byte 自回归采样、实际 prefix-state 梯度检查，以及独立进程严格重载冻结 checkpoint 的保存证据。它还没有证明长记忆收益、自然语言语义质量、跨书泛化或生产 Cell PERC/PRED adapter 接线。长记忆配置、训练器与 probe 已实现并预注册，但固定树没有其执行结果。[S1–S6、E1–E7、M1–M4]

本次只执行 Git 对象读取、JSON/日志字段比较和 SHA-256/大小核对；**没有导入或运行模型，没有重新训练、解码、运行 probe 或 Rust 测试**。既有 Colab 运行的数字均归属于其原始 receipts，不计为本审计新运行。没有修改 HIA 冻结目录或根任务其他报告。

建议根报告采用以下限定表述：

> 固定主线研究增量已完成单书自然 UTF-8 byte 的训练编码、HCSN 递推与解码 pilot，并保存短 prefix 梯度和冻结权重独立重载证据。PERC/PRED 的研究实现进度应据此更新；生产角色接线、跨语料泛化、长记忆收益、自然语义能力与通用学习／采用闭环仍未由这组结果闭合。

历史报告中“该次 NDU 实验没有训练自然 encoder/decoder”仍是对其自身实验的正确限定，不应把新自然文本结果倒填进旧实验。应修正的是跨全仓、跨全部研究的缺失断言。

|方面|本固定源已建立的事实|不能据此提升的结论|
|---|---|---|
|PERC 研究|原始自然文本 byte 输入和实际可训练 embedding；梯度与选中 checkpoint 的参数变化均有记录|生产 PERC role adapter、多模态自然 encoder、任务语义理解|
|PRED 研究|真实 next-byte 训练、独立章节评估、stateful 自回归采样及重载|跨书／作者／语言泛化、长上下文保持、生成语义质量|
|LEARN 研究|AdamW 更新 embedding、recurrent body、decoder；有受控 mean/entropic 比较|生产参数采用、通用 Cell 更新或真实 free-generation policy gradient|
|NDU／风险目标|teacher-forced minibatch 的静态 entropic loss 已实际训练|全局有限总体 entropic root 的无偏梯度、动态 NDU/Bellman/BSDE 神经求解资格|
|长记忆|三配置、六 lag、冻结训练／probe 脚本及理论边界|三配置已经训练、256-lag 效果已实测、长记忆改善|

## 2. 语料、切分、泄漏与有效样本

`corpus.py` 只读取调用者提供的本地文件并核对 SHA，不下载语料。输入为原始 UTF-8 bytes，词表固定 `0..255`，没有从 test 拟合词表或归一化参数。归档 manifest 记录作品为 Alice’s Adventures in Wonderland，来源 URL 为 `https://www.gutenberg.org/cache/epub/11/pg11.txt`；文件 **174,311 bytes**，SHA-256 为 `01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e`。这些是归档来源声明，本审计没有重新下载该文件。[S1、E2]

程序定位 12 个独立章标题，排除目录、书前／书后文本；记录的章区间连续、互不交叠，合计 **153,860 bytes**。按章切分为 train I–VIII、validation IX–X、test XI–XII。读取代码和区间元数据未见跨 split 的训练字节区间重叠；但没有跨章短语去重，且三个 split 仍来自同一本书，不能声称语义独立或跨领域泛化。[S1、E1–E3]

|口径|Train|Validation|Test|
|---|---:|---:|---:|
|章节数|8|2|2|
|可用 next-byte targets|104,061|26,149|23,638|
|本 pilot 评估 chunks，长度至多 64|—|410|370|

训练从章内合法起点抽样，按各章起点数加权、**有放回**抽取 64-byte 窗口，不跨章。训练章原始 bytes 为 104,069，合法起点共 **103,557**。每个神经 arm 实际为 `100 updates × 8 windows × 64 targets`，即 **800 次窗口抽样、51,200 token-target 更新**。重复或相互重叠的窗口是允许的；unique 覆盖没有记录，因此不能将 51,200 写成独立样本、独立自然文本片段或完整 epoch。[S1、S3、E1、E3]

评估顺序遍历章内 chunks，每个 heldout target 计一次，每个 chunk **重新初始化 recurrent state**。相邻 chunk 边界上一个 target byte 成为下一个输入 byte 属于正常 teacher forcing，不是重复计算 target；相应分数只衡量 64-byte 内的条件建模。370 个 test chunks 也不是 370 次独立训练或独立书籍实验。[S1、S3]

mean NLL 按 token 数加权；报告的 entropic risk 则对各 chunk 的 mean NLL 等权计算，包括较短尾块。两者的统计单位不同，不能把 risk 当成 token 级全局目标的同义词。[S3]

## 3. 实际 pilot 与对照结果

实际冻结配置为 seed **2911**、width **32**、layers **2**、batch **8**、window **64**、**100** updates、每 **50** 步验证、learning rate **0.003**、beta **2**、每 prompt 生成 **64 bytes**、CPU **2 threads**。优化器为 AdamW，weight decay 0.001，gradient norm clip 5 并拒绝非有限范数；代码启用 deterministic algorithms。归档环境为 Python 3.13.18、Torch 2.14.1+cpu、NumPy 2.4.6。[S3、E1、E3–E4]

早期 protocol 的 width 48、两个 seeds、400 updates、96-byte window、192-byte generation 不是这次实跑参数；实际配置由 `pilot_v2/FROZEN_SPEC.json` 确定，且与 RUN_RECEIPT、AGGREGATE 一致。

|Arm|参数／计数规模|Test NLL，nats/byte|Bits/byte|Test entropic chunk risk|保存的 arm wall seconds|
|---|---:|---:|---:|---:|---:|
|HCSN mean|25,088 参数|2.4387575063|3.5183833603|2.4735327320|8.508636906|
|HCSN entropic|25,088 参数|2.4770171687|3.5735803855|2.5070724221|9.953237877|
|GRU mean|29,312 参数|3.0449420084|4.3929227354|3.0743619910|6.316812729|
|Train-only bigram|256 × 256 平滑计数格|2.2894023731|3.3029094502|不作同训练目标比较|未单列|

数值来源为 AGGREGATE，而非本审计复跑。[E1]

**HCSN mean 在这个固定更新流上优于 GRU，但劣于 train-only bigram；entropic arm 的 mean NLL 和 entropic risk 均劣于 mean arm。** 不能宣称 entropic 优势、神经模型超过简单自然文本基线或普遍架构优势。

对照的具体条件与不足如下：

- 每个 arm 重置独立的 NumPy 窗口 RNG `seed + 100000`，因而训练窗口流一致。两个 HCSN arm 由同 seed、同构造器初始化，只有训练目标不同；GRU 同 width/layers，但参数数目与物理计算成本不同。
- Bigram 仅用 train、加性平滑 0.1，没有读取 heldout 计数；它使用全部 **104,061** 个训练 transitions，而神经 arm 使用 51,200 次抽样 target 更新。这个简单基线有价值，但不是等训练暴露量或等物理成本比较。
- 所有 arm 均按 steps 0、50、100 的 **validation mean NLL** 选 checkpoint，三者实际都选 step 100；选定后才算 test。entropic arm 也不是按最小 validation risk 选取。
- 只有一个 seed、一本书、两个 test 章节，没有 repeated-seed 置信区间。训练抽样、架构和目标对照不能替代自然任务的独立重复。
- entropic loss 是 `logmeanexp(beta × window_mean_CE) / beta`，仍在 teacher-forced minibatch 上计算；它不直接训练离散采样文本的语义效用。

RUN_RECEIPT 中 scientific phases 的 wall time 为 training **37.265737921 s**、prefix_graph **3.445139945 s**、reload_inference **2.525493797 s**，合计 **43.257288664 s**。arm wall 含验证／测试／保存／生成，不是纯训练吞吐。README 的平台 execute 总时长应保留为该文档所述；公开 RUN_RECEIPT 没有独立可核的云 job ID，本审计不补造 job 身份或把不同计时口径混用。[E1、E4、D1]

## 4. 真实 prefix 递推与 gradient 到了哪里

`text_models.py` 固定读取 upstream model/config 并核验其 SHA。实际模型是 `Embedding(256,32)`、两层 HCSNBlock 和非共享的 `Linear(32,256)`。每层状态为 `(boundary, ready)`；drive/time/gate 取决于该层当前输入，从而每个 token 可表示为三角 affine state map，使用 portable associative scan。该 scan 是 O(T log T) work、O(log T) depth 的实现，不是已取得 native fused kernel 资格的声明。[S2、U1–U2]

训练记录证明三个参数组——input embedding、recurrent body、output decoder——在首步均有有限、非零的组梯度平方和，且选中 checkpoint 相对初始值三个组都发生变化。以 HCSN mean 为例，首步组梯度平方和分别为 **0.0039128941、0.0730462408、0.3330423422**；选中权重组变化平方和分别为 **32.39041519、77.05374287、78.58772445**。这不是每个参数在每一步都具有非零梯度的证明，也不是收敛或语义能力证明。[S3、E1]

`verify_prefix_graph.py` 的证据强于只检查共享 embedding weight 的梯度：它取选定 HCSN mean checkpoint，在**训练章 I 的开头 97 bytes** 构造 96 个输入／target，分成 prefix 48 与 suffix 48。先真实执行 prefix，取 `return_edit_cache=True` 返回的中间 embedding 和四个实际 state tensors，再以 `state_detached=False` 把这些 state 送入 suffix。suffix CE 对这些中间量求导，并与一次性 full forward 的参数梯度比较。[S6、E5]

|检查项|保存结果|
|---|---:|
|Prefix embedding 中间量 gradient squared L2|6.7188939314e-6|
|两层四个实际 state 的 gradient squared L2|4.4683706979e-4；7.6801558676e-6；4.5847801806e-4；4.6372607684e-6|
|Full/split 参数梯度 max abs error|5.9604644775e-8|
|Full/split 参数梯度 relative L2 error|1.5883501854e-7|
|Suffix logits max abs error|1.9073486328e-6|
|两路径 suffix CE|均为 2.3878195286|

四个 state tensor 形状均为 `[1,32]`，梯度均有限且非零。实际门限是参数梯度 max error ≤2e-4、relative error ≤1e-3、logit max error ≤2e-4，并要求 prefix/state gradient 大于零。保存 stdout 与 PREFIX_GRAPH JSON 内容一致。[E4–E5]

这建立的是**一个固定、短、teacher-forced、训练前缀上的真实图连通与拆分一致性证据**。它不是 heldout prefix 泛化、256-lag 保持、训练外语义记忆或自回归采样过程的 policy gradient。`decode.continuation` 使用 `torch.no_grad()` 和离散 multinomial；不能把上述 gradient 归到生成路径。[S4、S6]

## 5. 解码与冻结 weights 独立重载

`decode.py` 确实先 prefill prompt，随后从 logits 按温度采样 byte，并把生成 byte 与既有 recurrent state 送回同一模型继续生成；没有模板生成或简单返回 prompt 的实现。每个 arm 两个 prompts、每个 64 bytes，共 **6 条 continuation、384 generated bytes**。prompt 全量与分块递推的最大 logit 误差分别为 HCSN mean **2.8610e-6**、entropic **1.9073e-6**、GRU **1.4305e-6**，均在 2e-4 门限内。[S4、E1]

六条生成记录的 UTF-8 replacement counts 分别为 mean `[2,0]`、entropic `[1,0]`、GRU `[4,4]`。能采样 byte 不等于生成总是合法 UTF-8，更不等于连贯语义；公开 receipt 的长度／hash／词元统计不能替代文本质量评估。[E1]

`infer_text.py` 先核验 checkpoint SHA，按固定源码／kind／width／layers 重建模型，以 `torch.load(weights_only=True, map_location="cpu")` 读取并 `strict=True` 加载，再在独立进程执行新 prompt。实际重载的 HCSN mean checkpoint 为 **106,905 bytes**：

`c0f2b1bf1a2df3a34e92b395d9aabd6517904c7351b61899fff92e1f7e88fd3b`

该身份与 AGGREGATE、PREFIX_GRAPH、INFERENCE_PUBLIC 一致。重载运行 seed **2942**、temperature **0.8**、prompt **39 bytes**、生成 **64 bytes**、UTF-8 replacements **0**、21 种 output bytes，四个 prompt-state tensors 为 `[1,32]`；streaming logit max error **2.3841857910e-6**。生成 bytes 的 SHA 为 `c02079bd268cd18ed6abda74a0a7af6b1acfab211f9f20f6fb54aae6e27e8857`。[S5、E1、E3–E6]

其他选中 checkpoint 身份为 entropic `5c2ada6044de6cb115789fcb5d76ec0e7600c2aaf5c7d192138583e6ec8f4420`（107,005 bytes）、GRU `a15f7c2183605e799b43dff256003e3d3dfa8a2596e26071ee2f4644c8ec88a9`（121,640 bytes）。独立重载证据只覆盖预选 HCSN mean，不自动覆盖三个 arm 的独立 replay。[E1、E6]

**公开树不包含原始 book、`.pt` weights 或生成 payload。** 本审计核对了源码、加载步骤、结果收据和跨文件 hash 一致性，没有反序列化私有权重或目视评价生成文本。公开材料因此支持“归档有真实重载记录”，但不等于任何读者仅凭 Git 就能离线复现该 checkpoint。pilot 的 loader 使用固定默认 numerical config，适合这次默认 profile；后续非默认 memory profile 需要下节的完整配置身份。[S2、S5、M1]

## 6. 长记忆：实现与预注册，不是已执行收益

固定源的 `LONG_MEMORY_CONFIG.json` 明确为 `proposed_not_executed`；`MEMORY_RUN_FREEZE.json` 为 `preregistered_before_memory_training`，且 `scientific_execution_already_completed=false`；`PUBLICATION_GROUPS.json` 的 `memory_execution_results_included=false`。固定树没有 MEMORY_AGGREGATE/MEMORY_PROBE 结果文件。结论限于**此固定证据没有建立执行**，不推断其他未提供环境绝无私有运行。[M2–M4]

已实现的未来比较是 seed 2931、每 profile 400 updates、其余主要 width/layers/batch/window 同 pilot，三者均以 mean objective 训练：[M1–M4]

|Profile|实现差异|真实含义|
|---|---|---|
|default|dt ∈[0.05,1]，原始随机初始化|默认对照|
|range_only|dt ∈[0.0001,1]，同原始随机初始化|降低允许下界，不保证实际 duration 变小|
|duration_spectrum|dt ∈[0.0001,1]；time weight 初始化为零，bias 预置 duration spectrum|边界齐次动力学的初始 e-fold horizons 为 4..256，所有参数仍可训练|

每 profile `400×8×64=204,800` token-target 更新只是**计划量**。duration spectrum 用 `d=1/(0.75H)`，约为 0.3333..0.005208，按层作 channel roll；它不是全模型已经取得 256-token 语义记忆的证据。memory checkpoint 保存完整 HCSN dataclass、profile、seed、spectrum、upstream SHA 与 canonical config hash，loader 检查 config/checkpoint hash 后严格重载，补足非默认时间参数的身份要求。[M1]

已实现 probe 固定训练章 I、II 的 bytes 512:576 为两个不同 prefix，之后共享章 I 的未来 bytes；检查 lags **0、16、32、64、128、256**，每处 16 targets，记录 state/logit 差异及真实 prefix/state 梯度，包括零或不利结果。其执行通过条件主要是有限性，不含预先定义的质量或保留率收益门。因此即使未来出现 `execution_passed`，仍需比较具体指标才能判断长记忆改善；不能只据 flag 宣称成功。[M1–M4]

## 7. 理论与 affine 数值资格的精确范围

`MEMORY_JACOBIAN_BOUND.md` 对单 block、**相同外生未来输入**给出理想 affine 动力学的收缩上界 `exp(-sum(dt)/2)`。默认 dt_min=0.05 时，128、256、1024 步的上界约为 0.0408、0.00166、7.62e-12。这是条件性上界，不是测得的记忆长度或预测质量。[M5]

有限层叠加分析使用下三角 block Jacobian：对角界 rho、跨层界 M 有限时，界包含至多 L−1 阶的 n 多项式乘 rho 的指数项。有限 L、有限 M 可支持渐近衰减，但 M 未由本 pilot 实测为紧常数，不能据此排除较大 transient 或给出任务有效记忆长度。共享参数梯度含直接未来贡献，单独非零不证明旧 prefix 仍有影响；自由采样造成不同未来输入，也不满足相同驱动条件。[M5、S6]

`NEAR_BRANCH_PERTURBATION_BOUND.md` 正确区分理想 semigroup 与实际 `|gap|<1e-4` 的 cubic 分支：实数截断余项可界定，但分支边界存在非零跳差，不能把几乎处处 Jacobian 界直接升级为跨分支的全局 Lipschitz 证明。更新的扰动界含 `2 sum(B^j E)`，长期 envelope 为 `2(I-B)^(-1)E`；单 cell 实数截断项界约 7.67e-20。浮点还需独立 `R_fl` 和可达域，有限网格最大误差不是全域浮点证明。[M6]

已有实际 affine 数值资格为 **208,980 条网格记录**：4 个常规 dtype/dt_min 网格，加 2 个 dt=10,000 长时长网格；每个网格为 `270 drive values ×129 time-pre values=34,830`。长时长网格的 duration 固定，129 个 time-pre 点不提供 129 个不同 duration；这些都不是自然文本训练样本或 long-memory probe cases。[A1–A3]

常规网格保存的最大 composition error 为 float64 **2.220446049250313e-16**、float32 **1.1920928955078125e-7**；float32 最大正 row-sum excess 为 **2.9490755948380354e-8**，位于该资格容差内。记录明确 `exact_real_semigroup_claim=false`、`universal_floating_point_proof=false`。另外 9 个 Decimal remainder 检查是独立实数余项检查，记录 `torch_kernel_executed=false`，不能与 Torch 网格或文本训练混算。[A1–A4]

本次没有重审同一 transport 内无关的 dynamic_torch/NDU 执行项，也没有把那些结果转记为自然文本或长记忆资格。

## 8. 源／结果匹配、缺陷与尚未闭合的证据

以下均为本次静态身份核对，而非科学实验重跑：

- 独立 review 列出的 **13 份 pilot 结果／日志**及 **8 份科学源码**的 byte size、SHA 全部与固定 Git 对象一致；RUN_RECEIPT 的 8 份科学源码身份也匹配。
- pilot 六份 stdout/stderr 的 hash 与 transport receipt 一致；training stdout 的 6 条 validation 事件及完成记录与 AGGREGATE 一致。PREFIX_GRAPH stdout 与其 JSON 相同；partial aggregate 的已有字段与 final 相同，final 只另加 `completed=true`。
- FROZEN_SPEC、RUN_RECEIPT、AGGREGATE 的实际运行配置一致；SOURCE_MANIFEST 与 aggregate 的语料身份一致；重载 checkpoint 身份在三份结果中一致。
- MEMORY_RUN_FREEZE 的 **9 份科学源码**身份全部匹配固定树；这验证预注册源身份，不证明其运行。
- PUBLICATION_GROUPS 列出的 **43 个文件**的 SHA、大小和行数均匹配；44 文件中唯一未由该 manifest 自列的是 PUBLICATION_GROUPS 本身。
- 历史 v1 loader 的 hash 可核；将其唯一 old upstream model hash 替换为新 hash 后，字节恰等于 v2 loader。v2 使用修复后 model，未见结果挂到旧 model 的身份错配。
- 两个 affine 结果 JSON 与对应 stdout 一致，日志 hash 与其 RUN_RECEIPT 一致；其中直接相关的 4 份 natural/upstream 源身份匹配。

需要明确保留的限制／缺口：

1. **数据与统计能力有限。** 单书、单 seed、少量更新、同书两章 heldout；无跨章文本去重与 unique sampled coverage 记录。不能把大量 token losses 当成大量独立实验。没有发现代码使用 test 训练计数，但元数据核查不替代公开原始语料后的内容级复查。
2. **重要负对照不能省略。** Mean HCSN 未超过 bigram；entropic 未超过 mean；GRU 比较按更新流匹配而非等参数／等物理成本。样本预算不对齐影响基线解释，但不应删除其不利结果。
3. **短图检查不闭合长记忆。** 真实非零 prefix-state gradient 是进步，其 probe 仍只在一个训练前缀上；另行预注册的 256-lag probe 没有此固定树的执行证据。
4. **公开复现 payload 不完整。** 私有 book、weights、生成 bytes 未随 Git 发布，保存的 hash/metadata 不等于本审计独立 replay 或自然语言质量验收。独立 review 也是结果／源审核，不是第二次独立训练。
5. **部分旧状态文字属历史记录。** `NATURAL_SOURCE_REVISION_V2.json` 的 `source_candidate_awaiting_review_and_execution` 以及早期 CLOCK 文档的待训练表述，不能覆盖后来 pilot_v2 已执行 receipts；相反，memory 的未执行状态尚无后续结果覆盖。v1 的 NO_READY_ACCOUNT 等失败不能转记成 v2 没跑。[D2、M7]
6. **Affine 长时长 driver 的逐文件执行身份有一处较弱。** 已发布 `affine_precision/transport/long_duration_driver.py` 被 PUBLICATION_GROUPS 固定，但没有单独列入 affine RUN_RECEIPT 的 `source_identities`。该 receipt 记录 argv 与 bundle hash；未提供／未读取实际 bundle 时，不能仅凭 source_identities 独立闭合此 driver 的逐文件运行绑定。该限制不影响上面 8 源的 pilot 身份核对，也不是发现其结果造假。[A3、D3]

未发现需要本审计改动训练代码的具体源／结果矛盾。应提升的是实际自然文本训练与解码的研究状态，同时保留上述数据、目标、重载公开性、长记忆和生产接线边界。

## 9. 固定源索引与关键 SHA-256

以下路径统一在固定提交 `378b4f4bffa81b7bda04efbe44267761633712ee`，`N/` 按第 1 节展开。可用 `git show <固定提交>:<展开后的路径>` 读取，无需 checkout 或执行模型。

|引用|固定路径／主要职责|SHA-256|
|---|---|---|
|S1|N/corpus.py；章切分、窗口、bigram 数据边界|`62eddb7af667ad14783b1a55980739dfb5e336128d7ecf241d21435043fa2285`|
|S2|N/text_models.py；固定源码 loader、模型构造|`a2f3f7593ef6db19eb5e5da38350c163e1d6111eb28fdd8ff3ddebe044b5d699`|
|S3|N/train_text.py；更新、评估、checkpoint、组梯度|`c40cee950e96934f8047af32e301127612c3c7739dd0940e0a48e7a458257d42`|
|S4|N/decode.py；实际 stateful sampling|`3bbd4ad0d1f1bfebf12332c39c9423319754577b6d81074634cd8dd8dc0f4dec`|
|S5|N/infer_text.py；严格 checkpoint 重载|`bc17767c1f86b2de22cdf1324c14dd9864ff1e8f36f4918f334ec4e1a70b7067`|
|S6|N/verify_prefix_graph.py；中间 prefix/state 图检查|`3645ac9070ab3e343e57d3ec45e6d6b5d309fd382570114b3e17647b9bf0461e`|
|U1|tools/hcsn/direct_stem_20261227/upstream/model.py|`3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`|
|U2|tools/hcsn/direct_stem_20261227/upstream/config.py|`82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e`|
|E1|N/pilot_v2/AGGREGATE.json|`19201b03d099fa048559de8ea75c15db2dfc73346a8bf465fd33fa40df521d23`|
|E2|N/pilot_v2/SOURCE_MANIFEST.json|`8b22dd2d5c4b500bfc51ceb408fa66dd03b4b0e346b837af223cb41cd8f27926`|
|E3|N/pilot_v2/FROZEN_SPEC.json|`7c583d66a5f2b1e5e1df1bdb14237c8f06b308f8b735e1e4e4abbbe4548f0be4`|
|E4|N/pilot_v2/RUN_RECEIPT.json|`0d3cc7aa58181436ef4590c0fed7824d204c0b14b8c4c6bf20cd154a68c4b284`|
|E5|N/pilot_v2/PREFIX_GRAPH.json|`1e7158c2cae1fde836c9eaf1e8528ebc67e6c70a57ce399b8c831da07b2d68b6`|
|E6|N/pilot_v2/INFERENCE_PUBLIC.json|`38013f15e67556272a71abfbdf01ecca09838119f896790f980e2062100aed03`|
|E7|N/PILOT_V2_INDEPENDENT_REVIEW.json|`4a3b528c166629ebf1f57375d9be39e3185367db1e8b5d4c943e63b1af6ea15f`|
|M1a|N/memory_profiles.py|`2a9fd587426427bd8eff24afcd2ad13f975570080e9161b1e9f60174d391b969`|
|M1b|N/train_memory.py|`7708660d6b358a51d9fb104f1ffb62e105678f02fd70dae838e16040aded7d99`|
|M1c|N/probe_memory.py|`112b252b797ad58e26eab8ededecbf76b8ba39b6dd4777404fd8598015e4b44f`|
|M2|N/LONG_MEMORY_CONFIG.json|`501fde6809157cc1255346a6e266562fd2b70c17c8063e27fe0bae897e68eb77`|
|M3|N/MEMORY_RUN_FREEZE.json|`070567ab3f1739a04f658d4eba1ab80cb564b727749f1296cfd5d0a7539dae85`|
|M4|N/LONG_MEMORY_STAGE.md|`4534f2445f375a69804b5cbb5fdd66a47a506e467b9aa91b86bb84ecde784f4c`|
|M5|N/MEMORY_JACOBIAN_BOUND.md|`f6af9a65ba3b1418dd690e43d5c5aa44915044bab197e21df3a9e1a46ed9d572`|
|M6|N/NEAR_BRANCH_PERTURBATION_BOUND.md|`b59030c4edf9e63a2898bbaea29b04ebb234d2757c097cf6d62f1a9305a179dd`|
|M7|N/CLOCK_AND_DECODER_CONTRACT.md|`f44588fc94eee9fc93402235d1761bd1fc931011b0119ea07a69e83b0fc91dbc`|
|A1|N/qualify_affine_precision.py|`00f83c1fef9932d1070b0f482f2227a9ee8c44306d0475356d6058857d5ee47f`|
|A2a|N/affine_precision/results/AFFINE_PRECISION.json|`f99740ceef87d85934adf1d53a8426fb35f213e17698eaf54bbaf76e64b0afd0`|
|A2b|N/affine_precision/results/AFFINE_LONG_DURATION.json|`91383633f52c643106441da4361ad5df3c33547df6cfea3632b0007f1a4a9898`|
|A3|N/affine_precision/RUN_RECEIPT.json|`1b63936b9e53c481b4b72dd8bc12acbd434c3c68d65cad3839a05e8fc6a26e09`|
|A4|N/BLEND_DECIMAL_QUALIFICATION.json|`d0196a7cab9ac121037b867a3f4a68f3ca9b3364c3452801bbb5bbe82519160f`|
|D1|N/README_ZH.md|`37a292ab7cecec8affa223d370eee7e8834d5e95e7104cea96885c735599e53e`|
|D2|N/NATURAL_SOURCE_REVISION_V2.json|`5701ff876f2fd0eca23026228b7c81d3da128a763293565334d245af38afb1a4`|
|D3|N/PUBLICATION_GROUPS.json|`34afe5e138649ecbc465900b7d49897061c2c8ab76acfc6ef9cfcd168828c9bc`|

文中 M1 合称 M1a–M1c，A2 合称 A2a–A2b。D3 是固定树 43 文件的发布清单，不自列自身。pilot scientific bundle identity 为 `556411e27315d0ccd69d1821606aa74c3f1aa9882e38da6a618fc01f317411af`；独立 review 记录的 public archive identity 为 `69649a838ba40fa8e6ff7b8676e0ff87641ad6104624fc05830b096dabd7ab4c`。本审计没有把仅存于记录中的 bundle/archive hash 当成已读取原始压缩包的证明。
