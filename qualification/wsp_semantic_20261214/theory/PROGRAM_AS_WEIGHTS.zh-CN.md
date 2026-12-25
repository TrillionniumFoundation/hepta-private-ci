# Program-as-Weights、Tracr 与 Hepta HIA 的可编译边界

核对日期：2026-12-14。此补充保留既有真实 checkpoint、ALTER、完整部署校准和 NDU 实验；不使用新的持出标签选型。

## 1　题目、会议信息与固定来源

|工作|本次核实的一手记录|可支持的出版口径|
|---|---|---|
|Program-as-Weights: A Programming Paradigm for Fuzzy Functions|[作者 arXiv v2](https://arxiv.org/abs/2607.02512v2)，2026-11-07；[NeurIPS 官方 2026 下载目录](https://neurips.cc/Downloads/2026)有同名条目；[作者代码](https://github.com/programasweights/compiler/tree/13f144537fde0a58e6d9161ec876dc6470280960)|作者标明 NeurIPS 2026 camera-ready，官方当年目录交叉支持会议归属。本次未取得可回读的最终 proceedings 文章或 OpenReview decision，不追加口头报告、奖项或具体 track 断言。|
|Tracr: Compiled Transformers as a Laboratory for Interpretability|[NeurIPS 官方 proceedings](https://proceedings.neurips.cc/paper_files/paper/2023/hash/771155abaae744e08576f1f3b4b7ac0d-Abstract-Conference.html)|NeurIPS 2023 Main Conference Track，Advances in Neural Information Processing Systems 36；不是 ICML 2023。|
|Compile by Training: Turning Natural-Language Specifications into Local Neural Functions|[ACL 官方论文记录](https://aclanthology.org/2026.emnlp-demos.78/)|EMNLP 2026 System Demonstrations，830–839 页。它是另一个针对新任务训练适配器的流程，不能与 PAW 的前向编译混称。|

`weightspaceprogramming` 组织是发现线索，论文题目、方法和代码以论文作者来源为准。不能因组织页面提到 NeurIPS，便把所有相关新预印本都标为已发表。既有 WeightCode、NeuralOS、ALTER 的版本与发表范围仍按各自原始记录处理。

本次固定的源对象如下；代码 SHA 是实际下载内容的 SHA，Git blob SHA 同时校验，不依赖随时变化的 `main`。

|源|commit|核对文件与 Git blob|
|---|---|---|
|`programasweights/compiler`|`13f144537fde0a58e6d9161ec876dc6470280960`|`compile.py`：`bb4c1189311acb59833395a98da7ed45c6e475cf`|
|`google-deepmind/tracr`|`9ce2b8c82b6ba10e62e86cf6f390e7536d4fd2cd`|`tracr/compiler/compiling.py`：`ae8a5720cc1e1d7b22da957db848d2055cf92f40`|

## 2　PAW 的免训练范围

[PAW 正文 §3–4 与 Appendix N](https://arxiv.org/html/2607.02512v2)给出的流程是：先生成自然语言伪程序，再由已训练的编译器和 mapper 产生适配器，供冻结的小解释器执行。训练时梯度穿过冻结解释器回到 mapper 和编译器；冻结解释器不等于没有反向传播。作者同时说明解释器族改变需要重新训练，连续权重仍不透明，长时域组合尚未验证。

因此，“新规格只需前向编译”是训练完成后的推理性质；它没有证明 GPT 能直接理解任意现成模型的内部电路，或不依赖训练地为任意目标求全局最优参数。

[固定作者代码](https://github.com/programasweights/compiler/blob/13f144537fde0a58e6d9161ec876dc6470280960/compile.py)进一步把执行依赖落实为具体 ABI：Standard 针对 Qwen3-0.6B 的注意力与 MLP 模块，Compact 针对 GPT-2 模块；mapper 使用训练好的 A/B bases 和固定模块排序。文件携带适配器、伪程序、提示模板和对应运行时信息。编译时会核对解释器、前缀 token 与维度，并将结果导出为相应数值格式。

对 Hepta 的直接含义是：这个已发布编译器的输出不能原样安装到 `scorer.1` 前四行 rank2 与 `scorer.3` 单行 rank1。基座、模块坐标、输入语言、输出语义和数值格式都不同。一个未来的专用 mapper 可以研究，但那属于新训练或新解析映射任务；重命名模块不足以提供语义等价。

作者相关的 [Compile by Training](https://aclanthology.org/2026.emnlp-demos.78/)明确让 teacher 为新规格生成例子，然后训练小适配器。它可作为“直接生成权重与任务训练”的另一路基线；本轮没有将它记为无梯度编译或新增 checkpoint 实验。

## 3　Tracr 提供的是已知程序结构

Tracr 从有形式语义的 RASP 程序生成 transformer，适合构造有已知内部结构的解释性参照。[官方论文](https://proceedings.neurips.cc/paper_files/paper/2023/hash/771155abaae744e08576f1f3b4b7ac0d-Abstract-Conference.html)与[作者编译入口](https://github.com/google-deepmind/tracr/blob/9ce2b8c82b6ba10e62e86cf6f390e7536d4fd2cd/tracr/compiler/compiling.py)支持这一定位。

入口要求程序、词表和最大序列长度；还明确声明部分不支持特性可能产生静默错误，数值 MLP 使用 `mlp_exactness` 控制近似，过大参数可能造成数值问题。因而“由程序生成权重”与“目标机器上任意输入逐位精确”仍是不同命题。Tracr 也没有自动读出现成 Hepta checkpoint 的真实交易电路。

本轮 HIA 的形式语义更窄：已给定有限联合支付律、目标和剩余权利规则，先解控制方程，再生成有理仿射与 ReLU 图。它避免了学习语言编译器这一环，却仍依赖正确的条件律和充分状态。HIA 图在指定整数格点的精确执行来自逐节点整数尺度与中间值证明，不能从“像 Tracr”这一类比取得。

## 4　三个不同的优化承诺

|阶段|可以检查的命题|不能由该阶段单独推出的命题|
|---|---|---|
|自然语言规格转为形式请求|单位、目标、可用状态、权利和 reset 约定已明确|规格已经识别市场条件律，或没有遗漏结算前缀|
|形式有限模型转为权重/算子|对声明模型的 Bellman 方程、rank 约束或二次代理求解正确|真实市场最优、现金必为正、现有表示足以表达策略|
|模型权重转为 HIA 机器图|依赖顺序、定点尺度、每次乘加、输入域与对象身份一致|域外误差、长期转移稳定性、未来持出质量|

已有直接权重研究分别处理这些层次：`ALTER_MERGE.zh-CN.md` 给固定协方差的总 rank 二次解；`GLOBAL_RESET.zh-CN.md` 给保持全局 NDU 前缀的有限模型编译；`THRESHOLD_QUANTIZATION.zh-CN.md` 给精确前缀与仅查询量化前提下的后悔界。它们都没有从有限模型证明真实市场优越。

当前原生统计结果仍然需要完整 artifact，包括后置校准。`CALIBRATION_PARTITION.zh-CN.md` 的特定分箱不变性可以免去一些重复求解，但不能把 profile 身份检查省略；重新拟合得到零权重时，该定理不适用。非末尾权重删除也要重新计算依赖于前缀权重的后续提案，而不是减去旧 delta，见 `REPLAY_CONTRACT.zh-CN.md`。

## 5　可执行的 HIA 约束探针

`program_weight_contract.py` 不安装模型，不创建交易或部署权限。它完成两组范围明确的检查。

第一组从固定 PAW 源码只提取七个无神经前向函数，实际运行 12 个作者格式探针：前缀词表与提示拼接、规格 token 预算、保留 marker 拒绝、两类运行时绑定和合成归档。合成归档装入的是明确标为非模型的字节。没有下载编译器 checkpoint，没有运行 LoRA mapper、标准 tokenizer、作者完整测试套件或 FuzzyBench；这些格式检查不能被记为 PAW 模型质量复现。

第二组对本轮已发布的三个真实 HIA 编译来源图做独立整数结构与算术检查。输入 oracle 固定为 `global_reset_native.json`，SHA256 `6305cc6fece7ac2cf7e5197cb97b21e3031c4249979471a406853426b3cc15b8`。它重新检查：

- 只有按顺序出现的 `alpha`、`beta` 两个输入，声明格点与 `alpha_int <= beta_int` 的输入约定一致。
- 所有节点尺度均为正整数；仿射依赖必须指向更早节点；ReLU 沿用输入尺度；浮点或布尔系数不冒充精确整数。
- 对矩形外包域逐次求有符号区间，分别验证每个乘法与每次左到右部分和处于 i64 范围；三角形输入约束只会缩小该域。
- 输出索引有效，许可动作使用等待优先的确定顺序；原报告的节点幅值界不能小于重新计算的界。

三个图的 341、66、344 个节点均通过。12 个定向错误提案被拒绝，覆盖输入顺序、负尺度、未来依赖、非整数系数、乘法溢出、ReLU 尺度、低报幅值、无契约 GELU、非法输出与动作。这里是**新离线探针**，没有把它误写成已接入 HeptaRuntime 的生产门禁。

算术通过仍只是必要条件。把常量改成另一个安全整数可得到同样可执行、但目标不同的图。因此安装候选还必须绑定有限律、语义 oracle、目标契约、原件、编译器和验证产物的哈希，并核对已验证的连续域或格点范围。当前原生 `global_fixture/reproduce.py` 已为三个固定合成图提供这一身份链与机器复核；不能拿它证明任意 Agent 新生成图。

## 6　面向 Hepta 的最小接入方式

AI Agent 可以生成带类型的优化请求和候选程序，并交给已经具备证明范围的求解器。请求至少要明确：状态输入与其原件，NDU 瞬时支付契约，现金是否已识别，跨 reset 的联合律，控制时域和权利，允许修改的张量及 rank，后置校准依赖，数值输入域，以及验收数据的角色。没有这些信息，“让收益更高”不能唯一确定要写入的权重。

对能解析定义的有限控制核，优先保留 `law → Bellman/CPWL → rational DAG → checked integer HIA`。对市场状态压缩或未知支付预测，继续独立诊断信息缺失与统计误差；不让语言编译器生成的确定权重掩盖未知量。若未来专门训练一个 Hepta mapper，可用现有解析核作训练与反例来源，但必须把训练成本、目标分布泛化及直接编辑基线同时计入。

这次核对关闭了“PAW 是否能被直接当作无训练 Hepta 权重编译器”和“Tracr 的形式编译是否自动保证机器精确”两个方法归类问题。它没有关闭实际跨小时联合律不足、端到端现金收益、通用内部电路识别或任意历史权重回滚的剩余科学与工程问题。

## 7　复现

取得上表固定版本文件后运行：

```bash
python program_weight_contract.py \
  --paw-source /path/to/programasweights-compiler/compile.py \
  --tracr-source /path/to/tracr/tracr/compiler/compiling.py \
  --oracle global_reset_native.json
```

程序用 Git blob SHA 拒绝源文件差异，再输出源码 SHA、具体执行的函数、12 个格式探针、三个 HIA 算术结果和 12 个拒绝案例。结果见 `program_weight_contract.json`。作者源码没有重复发布到本目录，公开文件只有本次独立探针与其证据。
