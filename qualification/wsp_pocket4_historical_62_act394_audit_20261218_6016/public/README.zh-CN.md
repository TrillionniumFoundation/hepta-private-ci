# Pocket4：62 条历史观测、当前训练成员和真实模型输入审计

本次完成的是实际设备文件的只读核验。已找到并逐条重建 **62 条成熟 PRICE 观测**，来自两个已经结束且被拒绝的历史 job；它们与当前 32 条 PRICE 训练输入、当前 ACT 的 40 条训练输入及 ACT 来源池的全部 394 条输入均无交集。**这不是一份可重新用于晋升的未见集。** 当前 job 明确禁止复用已关闭 probe 作 promotion，历史结果已经曝光。所有观察限于保存的 EUR.USD、300 秒 MID 区间预测，不是交易收益。

## 实际核验范围

- 351 份完整小文件逐项通过原文件 size / SHA256 / 完整读取检查；另取回 ACT 来源原文件 969,972 B，SHA256 `450f0903302ff5d187d888e32a8aac69bfe8cb00eeaaa8c523cb8c11d1e41e19`。
- 两个固定历史 job 各有 101 份 outcome 文件，合计 62 OBSERVED、140 CENSORED。没有把目录个数、prediction 文件数或 censored 行数当作有效观测数。
- 对全部 62 条，检查 outcome → prediction → committed input 的原字节哈希链接、plan / slot / candidate 身份、sample_id、input_id 和因果时间；以原始 quotes 和 Decimal MID 重新构造模型状态。输入提交时标签为空。
- current PRICE 的 32 个真实成员与训练过程行计数、manifest、job 中的 row IDs 对齐。独立记录输入 ID、sample ID、时间锚点和 outcome receipt，不能只按文件名排重。
- current ACT 原源包含 394 条历史父模型正确性记录，来自 45 个已关闭计划。按原始确定性规则重建 20 对、40 条实际训练成员，并与当前训练记录吻合：80 次已应用 step、160 次呈现、每条 4 次；重复呈现没有增加独立样本数。
- 62 vs ACT40 和 62 vs ACT394 的 input ID、原始 row ID、时间锚点交集均为 0。ACT 的 116 个原始文件 pin 保留在来源文件中；本次未重新读取这 116 个原始文件，不能把已验证来源文件误称为再次验证了所有原始存储。
- 本阶段执行了 0 次模型前向、0 次优化器或求解器、0 次权重编辑、0 笔订单。

详见 `RESULT_V2.json`、`OBSERVED_SAMPLE_INDEX.json`、`CURRENT_PRICE_TRAINING_INDEX.json`、`ACT_SOURCE_AUDIT.json` 和 `ACT_SOURCE_394_INDEX.json`。旧 `RESULT.json` 保留：v2 将历史 qualification 的读取字段从不正确的 status/decision 修正为实际 state，两个状态均为 REJECTED；同时加入后续谱系和 ACT 核验。没有更改历史结果。

## 两组实际历史数据

| job 前缀 | 真实 observed / censored | 时间范围（UTC） | 保存结论 |
|---|---:|---|---|
| 570d2b91… | 43 / 58 | 2026-10-30 06:48:25.701 至 11:17:26.205 | REJECTED |
| 01d76999… | 19 / 82 | 2026-11-02 04:09:12.589 至 06:14:15.125 | REJECTED |

最后一个历史 outcome 比当前 PRICE 首个训练锚点早 144,104,558 ms。此时间关系和输入身份排除了当前这 32 条的直接重复，但不能消除历史模型选择曝光，也不能证明所有上游训练语料未包含相关信息。两个时间段、同一品种上的 62 条记录也不自动构成 62 个统计独立样本。

历史保存的较公平 comparator 是“同一组训练行拟合的 frozen parent calibration”。两个 job 对此 comparator 的平均 Brier 改善均为负（约 -6.686e-7、-1.951e-6）。与未校准 raw parent 的较大差值不能归因于神经权重本身。本次不新运行或选择模型。

## 已闭合的谱系身份

当前 candidate 使用 base_id `24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7`。底座完整 safetensors 的已有固定 SHA256 为 `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204`，643,835,514 B、321,908,998 个参数。当前 adapter SHA256 为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。

保存的 parent_probs 对应 **已训练父模型** `76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6`，父 adapter SHA256 为 `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73`。父 manifest 的实际记录是 17 条唯一梯度行、19 条 scored 行和 16 steps；max_rows=64 只是上限。

父的 parent_id `8e3ba4f7899367d9dd392d2fb61643d72d31d4d3ee0d019635d538025ea1b3d6` 已按原 recipe SHA256({base, profile, adapter: ZERO_DELTA}) 精确重算。父 train.py 的实际 Git 原文 SHA256 `67fa9638278ec899afc7df6547539ffbae1f42df6619d6763362e2c7d5c4a7df` 与父 manifest pin 相同，源码从完整底座和零增量起步；initial-real-v1 是同一根的 sibling，而非隐藏的上一级父。**已训练父与 ZERO_DELTA 起点不是同一个模型。**

尚未取得父原始 dataset_id `6be938c77498bc7f35a2f42d8f0d312d7b4b9eb19a65302de8ff854b9aaff854` 对应的 dataset 完整字节和成员表。父目录的实际有界列表仅包含 candidate.json / adapter.safetensors。父训练截止与创建记录均早于这 62 条观测，但不把这点代替父数据的行级成员验证。上游底座预训练语料也没有被本次审计证明未曝光。详见 `LINEAGE_AUDIT.json`。

## 真实输入和可编辑位置

实装 Laya common.py / revisions.py / __init__.py 的 Git blob 与部署 CODE_BLOBS 三项精确匹配；8 份实际部署 Python 源码的 SHA 与当前 job 的 runtime_sha256 匹配。文件和身份列于 `SOURCE_BINDINGS.json`。

完整编码合同是原始 quotes 因果状态、原 typed question、原 tokenizer.json（SHA256 `609d8f4c067cd3950f88594c5a802616cea245823836ef5848ee4fc40aab5b6f`）、max_len=1024、head_max_len=256、7 个独立 options / markers，禁止截断。编码函数重建状态字段的原始插入顺序，不能把 canonical JSON 字段顺序直接当作原 prompt 顺序。

实际结构为：

1. ModernBERT + 两层决策 Transformer 输出 768 维表示；PRICE 在七个 option marker 上取各自 768 维向量。
2. PRICE scorer 为 LayerNorm(768) → Linear(768,768) → GELU → Linear(768,1)。可研究的最后一层输入是每个 option 的 **768 维 scorer hidden**，不是 ACT 的 256 维。
3. ACT 的 772 维输入由 h[:,0] 的 768 维和 PRICE raw softmax 导出的四项 confidence 特征拼接；其头为 Linear(772,256) → GELU → Linear(256,2)。
4. ACT 可编辑 adapter 位于最后 2×256 线性层，只允许前 64 列的 rank-one 增量。ACT target 是 frozen-parent answer correctness，标签含义为 ACT / ESCALATE，既不是 BUY / SELL，也不是执行收益。

因此，只改 ACT 最后一层且固定 PRICE 时，可以用固定的真实 256-hidden 建立线性约束；修改 PRICE 后，confidence 特征和 ACT256 可能随之改变，必须重新捕获。这是前向依赖关系，即使源码中的 detach 阻断了相应反向梯度，前向依赖仍存在。

62 条原始记录没有保存这些实际 hidden。native_episode 的 23×16 特征不是 Transformer hidden，父 ACT 的 2-logit cache 也不能替代 256-hidden。现有资料中来自当前训练样本的少量 hidden 不能充当独立验证激活。

## 可执行的下一步边界

下一阶段正在独立冻结真实 checkpoint 的小规模前向探针，尚未启动。固定取每个历史 job 的首个 observed 输入；每条只运行已训练父、该条保存预测对应的历史 child 和当前 child，共最多 6 次完整模型前向。保存真实 PRICE768 与 ACT256，并验证原输出变换以及捕获 hidden 重建最后线性层的一致性。

旧 child 与当前 child 的 checkpoint SHA 不同：历史保存的 child 预测不能拿来充当当前 child 的输出真值。ZERO_DELTA 仅用于谱系说明，不会被伪装成保存 parent_probs 的端点。前向探针的硬件、源码、数据、数值容差及预算在其独立协议中审阅；本报告不声称已测得 hidden、当前 checkpoint 的质量改善或可晋升结论。

真正比较“直接权重编辑 vs 传统训练”仍须在同一固定 checkpoint、真实激活、同一可编辑坐标与目标、相同基线校准和明确计算预算下冻结对照。当前 62 条最多用作历史诊断；若要未见质量证据，须另行取得未用于训练、选择或调参且预先固定的真实成熟输入/outcome，并保留无论成功或失败的全结果。
