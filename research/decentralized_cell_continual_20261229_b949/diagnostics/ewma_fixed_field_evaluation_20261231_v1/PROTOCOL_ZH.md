# 单一已冻结 EWMA 字段：历史校准 / 留出评价预案 V1

## 状态与问题

本源只准备一次固定字段评价，尚未运行。执行须由 root 全文审阅后单独授权；本目录不自动启动，不改当前 CI、旧 R2/R3 面板或原实验结果。

候选是 source `687d94368dc7e49eee058c616ee7b5d22574699c` 唯一鲁棒 LP 产生、result `576f0fc6709891914a7a4b2e26c306393c1fe70d` 留存的实际 F32 矩阵。root 已以 Fraction 独立核验其原 332 训练约束、量化界和实际读出包络。数值 robust LP 点的 34 个精确正残差仍保留，不称精确 σ 最优解。

只回答：该固定矩阵相对同一表示的原 EWMA prior，在已经保存的历史校准和留出行上，分别修复多少错误、损失多少原正确预测，是否满足原有限场景预算？不生成新 episode，不重跑连续状态 / Bayes / HIA，不优化参数或选择候选。

## 1. 不可变输入

| 原件 | 字节 | SHA256 |
| --- | ---: | --- |
| R2 TASK_EDIT_RESULTS.zip | 1369222 | `7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9` |
| 此次实际 ewma_CANDIDATE.npy | 320 | `13e9ebaa410d06a0bc81bf9d9558cafdc5f7780218312eef895832d1c2bafe30` |
| R2 内 results/FIELDS.npz | 5691 | `4c0ebc1168033f79994a5dafa733b144a79ce05af2444027c3cdfbc3073f0c06` |
| NPZ 内 ewma_prior.npy | 320 | `70756244ceb55965415eee4bc9a27584b0f4c256f68e25edd34669f9c6c06645` |
| results/CALIBRATION_EPISODES.jsonl.gz | 183522 | `ace9203f064abdf20521bfd06da642047a157dbaf1ef445aedfa33cd994c5dfb` |
| results/HELDOUT_EPISODES.jsonl.gz | 955493 | `7ffee9fb8b6c34433463f349540976c58af7e8ed6c09539ea59fcdfd41ea0cf4` |

原 prior 数值体 SHA256 为 `e0534984d9b49450af09f2ad12686cd43b2683b0cf7336886c02e9eebb24f096`。两字段必须都是 C 顺序 little-endian 2×24 F32、有限、负/正类行精确互为相反数；不重新量化候选，也不从 decision 向量重建它。

R2 source `cd00163976b05174ff207b935dad3917942df479` 的 tasks.py、model.py、qualify.py、PROTOCOL_ZH.md 已全文读取。原 metadata 的 feature contract、输出次序 [-1,+1]、原 fast/slow model/core/runtime、初态策略和 feature 源摘要完整逐值核对。这是旧数据来源身份，不将旧 core runtime 当成本次 NumPy 执行器资格。

reader 校验完整 ZIP 身份、固定 16 成员名称、两个 gzip 成员、字段原字节和 metadata。只解码这两个 episode 成员，不载入旧 p0/p1/p16/p256 候选，不解码训练集或据历史候选作选择。每个 gzip 解压上限 32 MiB。CLI 候选路径可以不同，但字节必须严格相同。

## 2. 来源、顺序与配对

| split | seed base | 场景 | 每场景镜像对 | 行数 |
| --- | ---: | ---: | ---: | ---: |
| calibration | 13010000 | 3 | 64 | 384 |
| heldout | 14010000 | 6 | 128 | 1536 |

原场景依次为 static_iid、markov_iid、forced_iid、static_long_shift、markov_high_hazard、double_switch；末三个只在 heldout。因此 **split×scenario 有 3+6=9 个来源分层**，不是两个 split 各三个场景；另做的 **split×kind 有 2×3=6 个汇总**。没有第三个 training split 或额外训练读出。

seed=base+100000×scenario_index+pair，mirror 顺序 (+1,−1)，row_id=2×seed+负镜像指示符。记录的 split/scenario/kind/索引/pair/seed/mirror/row_id、完整公共观测/评价潜在真值符号串长度、末端标签、原输入摘要须符合该合同。

只从 `features.ewma` 取完整固定次序 24 个保存 F64 数值；标签、场景、seed、旧 score、latent path 不参与特征构造或读出。观察串仅用于原身份一致性核对，不重演生成器。正负镜像须保留同 seed/干扰身份、相反标签/符号串/原 EWMA 特征、不同原观察输入摘要。两个 split 的 row ID 不交叠。失败拒绝整个固定评价，不挑合法子集。

## 3. 实际消费者与误差

字段顺序 [prior,candidate]，每个原行调用一次每个字段。消费者是原 model.score 的逐行 F64 表达式：

`values = asarray(h,F64) @ asarray(field,F64).T`，`score = values[1] - values[0]`。

score>0 预测 +1，其余有限 score（含 +0/−0）预测 −1。不加温度、sigmoid、概率校准、Brier 或 NLL；旧 score 不是已校准概率。

每次实际读出另计算保存 dyadic 行/字段的 Fraction 内积 q、幅度 M：

- q = Σ h_j (W[1,j]−W[0,j])；
- M = Σ_j Σ_k |h_j W[k,j]|；
- u=2^-53，γ=51u/(1−51u)，τ=100×2^-1074；
- 实际 |score−q|≤γM+τ；
- 真值有符号 margin 下界 = label×q−γM−τ。

M<maxfiniteF64/4 在实际调用前检查。实际值须有限。开始保留 F32/F64 布局、两个 nearest-even 边界和渐进下溢实际小控制；仍逐行精确核验实际误差，不用环境小控制替代行级验收。参考运算也消耗时间，在 exact-reference 和总 wall clock 中单列。

评价不要求全部未知行 margin≥1e−4，而完整报告通过数、实际/认证最小 margin 和分类。不得删 margin 失败行来提高准确率。

## 4. 报告与固定有限预算

报告全部 1920 行原 source identity、两个实际 class values / score / prediction、真值正确性及 Fraction 包络；校准 192 对、留出 768 对共 960 个 seed 镜像对各自的 prior/candidate 正确数、旧对变错、旧错修复、净正确数与配对准确率差。

每个 9 个原来源场景分别显示；另列 6 个 split×kind 汇总和两个 split 总计。各分层保存原正确损失、修复、双方对/错、预测改变数、zero score 数和 margin。`net_correct=repairs−losses` 及逐 seed 汇总须精确相符。

两镜像相关，名称使用 mirror_pairs，不把行数当独立样本数。整体加权准确率只描述这批固定行。本版不计算 bootstrap、置信区间、p 值或人口泛化界，不附加未证实独立性假设；未来若需要须另行声明生成/独立性、多重比较条件。

旧 R2 描述性有限预算固定为 static_iid（和 heldout 的 static_long_shift）准确率差≥1/20；相应动态场景差≥−1/50。用整数计数构造 Fraction 比较，边界不依赖浮点显示。这只生成报告布尔值，不选择字段、不授权采用；calibration 失败仍对**同一个事前固定候选**完成全部 heldout，不切回 prior 或改用其他候选。

## 5. 历史暴露与范围

原 R2 四个候选已使用 calibration 选择，全部 heldout 分数也已记录、审阅。后续 reachability/conditioning 明确旧 test 是已观察的研究背景。当前候选此前没有在这些行上运行不等于研究过程从未接触数据。因此名称是**固定候选在历史校准 / 留出上的复核**，不是新的盲测。

仅比较当前候选与原 prior，不把旧字段加进“新盲评”排名。训练门通过不推出本次通过；本次通过也不证明自然任务、跨用户部署或新分布泛化。原失败、强/弱保护差异和数值 LP 残差持续保留。

## 6. 一次执行、完整费用与原件

固定一次 source commit、新的独立输出目录，不自动重试。wrapper 从 main 入口计时，准备、child、原件回读与验收共享 60 秒截止。超时对本次自有未回收 child session 发终止，保留部分输出。同步 I/O、终止清理和最后回执不能承诺硬抢占；60 秒是结果验收界，不是所有系统操作的硬实时承诺。

预定工作：

- 0 LP / optimizer、0 recurrent core / feature replay / HIA、新 seed 0；
- 384+1536 个原行只解析一次；
- 3840 个真实 field-row score 读出，7680 个 24 维 dot 输出、3840 个末端相减；
- 同样 3840 个 Fraction 参考行及误差核验；
- 4 个不含原 episode/候选的有限手工控制。

before_actual_readout 事件在调用前写入日志；实际完成数与包络通过数分开。中途缺完整 RESULT 不代表零计算。elapsed 分别记录 actual readout、exact reference 和全流程；该成本不冒充 PoUW 收益或生产费用认证。

四项手控名称：

1. paired_repairs_losses_and_source_gains
2. zero_tie_and_nonfinite_score_refusal
3. incomplete_duplicate_or_mixed_source_pair_refusal
4. exact_descriptive_threshold_boundary

手控检查有损/有益镜像对汇总、zero tie/非有限拒绝、来源完整性、原阈值边界，不替换评分、不 mock 科学算法，0原数据 head 调用。

RUNTIME_PIN.json 记录实际 Python 3.12.16 / NumPy 2.3.5、361 个文件/77,250,307 字节：解释器、完整安装 NumPy .py/.so 与 numpy.libs、已加载 runtime/stdlib 文件。不依赖或导入 SciPy。清单不是整个操作系统证明；执行前后严格核声明的全部文件。OPENBLAS/OMP/MKL=1。输入、来源、runtime、manifest 前后须不变。

wrapper 最终回执前原输出≤16 MiB 是验收门，不是硬文件 quota，不丢弃超额失败文件。保存 stdout/stderr、事件、全部行、seed/场景汇总、NPY 实际值、RESULT、WRAPPER_RESULT 和完整 pins。

待单独批准后，唯一命令形状：

~~~sh
/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3 -B \
  /home/agent/hepta-ewma-evaluation-b949/run_once.py \
  --source-commit <本次发布后完整40位SHA> \
  --r2-archive /home/agent/hepta-ewma-robust-b949/inputs/TASK_EDIT_RESULTS.zip \
  --candidate /home/agent/hepta-ewma-robust-b949/run1/diagnostic/ewma_CANDIDATE.npy \
  --output-directory /home/agent/hepta-ewma-evaluation-b949/run1
~~~

准备时只做 AST、依赖身份、历史原件 hash、契约静态审查；没有执行此命令、四项手控或任何候选校准/留出读出。
