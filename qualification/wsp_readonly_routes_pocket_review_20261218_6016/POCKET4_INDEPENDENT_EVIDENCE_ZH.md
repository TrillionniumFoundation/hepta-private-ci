# Pocket4 独立实际评估输入与保存激活核对

日期：2026-12-18。范围是已固定证据、已发布训练/评估源码及两个有界只读设备元数据请求。没有新模型 forward、梯度、参数编辑、交易或服务重启。

## 可以确认的结论

**在本次成功读取并核验的保存证据中，尚未建立一个独立于既有训练/校准与研究选择过程、可用于实际 Laya/ModernBERT 直接编辑质量对照的数据集或保存激活集。**

这不是“Pocket4 全盘不存在独立数据”的证明。一个目录元数据作业已 exit 0，但其输出未成功取回；另一个小型 SQLite 元数据请求的启动结果未知。两者的身份、原请求和所有已知控制错误都保留。不能把读取超时填成文件数为零，也不能宣称已经完成全盘检索。

## 已绑定的实际模型和质量证据

| 项目 | 已核对内容 | 对质量比较的含义 |
|---|---|---|
| 完整 base | 643,835,514 B，170 tensors，321,908,998 scalars；SHA256 `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` | 是实际 Laya/ModernBERT 身份，不能用 Fit53 代替 |
| 最新 adapter | 9,988 B，6 个 F32 tensors，2,379 scalars；SHA256 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` | PRICE 两层及 ACT 末层可编辑因子 |
| parent adapter | 9,572 B，4 个 F32 tensors，2,313 scalars；SHA256 `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73` | 必须使用相同实际起点和校准预算作比较 |
| 最新 candidate record | SHA256 `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9` | 当前证据明确要求独立 future evaluation |
| PRICE 校准/统计 | 同一 32 条训练行；class counts [0,5,8,9,5,4,1]；held_out=false，additional_independent_rows=0 | 不是独立质量样本 |
| 保存实际激活 | source snapshot 4 个旧 PRICE 训练状态，757,949 B，SHA256 `1b1e62af65cbc5f050278ecd9a624b3e676d89c1314ffd8009e1697b9185b73c` | 可用于机制/可达性分析，不能作为未见评估 |
| parent 激活 | 747,600 B，SHA256 `5e33dafd52c752865bfbee8c49cf90da2f6d3f9a9e907a959dfe8f1d03e53ce3` | 同样受已有训练状态范围限制 |

这 32 行的 row-ID digest 为 `398b2d713ea821356bdf58948a8cb40eac9e3a698241c1e604b5e4c4d749c844`，cutoff_ms 为 1793830500959。最新 child 相对同预算 parent 校准的平均 Brier 改善仅为 2.0218030005363913e-7，全部是训练行上的保存统计。该数值不能证明未来收益。上述 metadata 最近保存回读时间为 2026-12-18 06:30:34.837564 UTC，不是本次新增设备前向。

证据路径：
- `qualification/wsp_pocket4_weight_diagnosis_20261218_6016/SOURCE_INPUTS.json`，SHA256 `17f4c21436c3c95de92e302345bdec72536cec0ef4999be490e74a9199e4b731`。
- 同目录 `RESULT.json`，SHA256 `4329539ab68f4ff40bb25f925ef31e95039ccb53238503b0e518bcbb9e3bb0e0`。
- 同目录 `OBJECTIVE_SOURCE_BINDING.json`，SHA256 `f1ac806090c8cd87a7082eef9a63bacb17f4159d1b9da8bd0c0bd28e3cf359dc`。
- 已发布 `qualification/wsp_checkpoint_graph_audit_20261217_77ebb/neuron_act_audit/ACT_AUDIT_INPUT_PINS.json` 与 live checkpoint audit；本批归档保留原 GitHub connector 回执。

## 缓存源码实际保存了什么

读取固定 heptatrader commit `ffec655e69c610e0c4af41c00e3565e84edeb940` 下的原始源码。成功读取的 `resident_train.py` 全字节 SHA256 为 `cfea96538a918048fa76e6e117f08e932968aca9cf0ef93f4139031bd2bb745d`，与既有 installed-source binding 相同。其余源码的绑定为此固定 commit / Git blob，不能声称本次逐字核验了所有已安装副本。

| 源文件 | 读取结论 | 不能推出的结论 |
|---|---|---|
| [resident_train.py](https://github.com/TrillionniumFoundation/heptatrader/blob/ffec655e69c610e0c4af41c00e3565e84edeb940/research/neuron_learning/laya_cell/resident_train.py) | `_frozen_price_logits` 缓存冻结 scorer 上游输入于进程内字典，同训练行并绑定 profile/row IDs/版本；每次重新计算 scorer | 此函数没有把独立 hidden 数据集持久化到磁盘 |
| [resident_parent_action_cache.py](https://github.com/TrillionniumFoundation/heptatrader/blob/ffec655e69c610e0c4af41c00e3565e84edeb940/research/neuron_learning/laya_cell/resident_parent_action_cache.py) | v1 cache 保存 16–40 个 closed-ACT 训练 row ID 的各两个 parent F32 logits，源/parent/profile 绑定 | 两个 logits 不是 ACT 输入 hidden；PRICE ID 不同也不能自动变成独立样本 |
| [resident.py](https://github.com/TrillionniumFoundation/heptatrader/blob/ffec655e69c610e0c4af41c00e3565e84edeb940/research/neuron_learning/laya_cell/resident.py) | scheduler.sqlite 保存 job payload；eval 目录按 job ID；NO_FORWARD_TRIAL 使用 no-forward-trial.json | 最新未试验注册不能被改写成通过/失败的独立试验 |
| [resident_evaluate.py](https://github.com/TrillionniumFoundation/heptatrader/blob/ffec655e69c610e0c4af41c00e3565e84edeb940/research/neuron_learning/laya_cell/resident_evaluate.py) | 支持 plan/prediction/outcome/qualification 与输入收据，核对时间、成熟目标及源身份 | 有实现不等于已经有可用结果；旧 candidate 的历史 outcome 也不能直接绑定到当前 94a8 adapter |

在成功读取的相关代码中，没有发现可直接接入新严格对照的、已保存独立 hidden 数据集。源码支持存在某类路径，与该路径上当前文件实际存在、成熟、独立、完整，是不同证据。

## ACT 与 NDU 目标必须分开

当前 ACT 的语义是 ACT/ESCALATE，输入 256 通道，其中可编辑前 64 通道、rank 1、bias 不可编辑。它不是 BUY/SELL。实际权重诊断显示 ACT common-mode 改变量为零，contrast-row L2 约 0.00194670405。训练温度 2688.9150390625 不是部署时已验证的自然人群概率校准；base temperature buffers 均为 1。

已核对的当前 native utility 依赖 PRICE Brier。因此，若只改 ACT 而 PRICE 输出及固定评估行保持不变，不能由此提高这项 utility。这是功能依赖限制。要研究 ACT 质量，需要其实际任务的 correctness、错误 ACT、ESCALATE 及对应代价/收益目标，不能以 PRICE-only NDU 当作 ACT 编辑的成功指标。

## 本次设备只读请求的真实状态

两个请求均只用 Python stdlib，CPU 10 秒、地址空间 256 MiB；无 torch/model 导入。原始请求含完整限额、路径与程序，随私有归档保存。

1. **目录元数据 inventory 已完成，但内容未取回。** 固定 key `wsp601614-pocket4-independent-input-inventory-v1`，PTY `dpty-1c980c854e4823742963e2f896802e7bdaca9ddb7aa9e14b59cc6abb32108da5`。原启动回执明确 exit 0、output_complete=true、bytes_seen=bytes_stored=572600。随后的小页读取返回 SSH original deadline，整段读取返回 MCP timeout。因此没有解析目录清单，也没有依据它断言文件不存在。程序只做受限目录 stat：指定 resident state 的深度 3，以及 neuron-learning 上层的深度 1，并设 2,500 entries / 8 秒上限；不能称全盘扫描。
2. **小型 SQLite/job metadata 请求状态未知。** 固定 key `wsp601614-pocket4-independent-metadata-v1`，PTY `dpty-9fed65d7a502006a7febed38c224cc096741b16c532549e7e393b0d2b5b5a462`。启动回执 `outcome=unknown, effect_confirmed=false`，两次读取均 SSH deadline。请求使用 mode=ro、query_only 和读取事务，仅导出具体最新 job 的允许字段及训练 ID 数量/digest，不读训练样本文本或标签。不得记为已完成、exit 非零或 zero rows。没有更换 key 重启。

最新 job 为 `c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286`；实际 state root 为 `/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533`。本项将未收集的设备元数据列为控制通道未闭合项，保留会话供原身份对账。

## 要把实验推进到实际设备模型，最少缺什么

缺的是可验证的独立输入合同，而不是另一个无标签随机 activation batch。

1. **行级身份与暴露台账。** 提供完整原 32 PRICE 训练/校准行、closed-ACT 训练行及派生 counterfactual 的成员集合与 prior research exposure，及一个未参与编辑/超参/选点的新 row 集。仅有训练集合 digest 无法独立做逐行交集排除。
2. **时间与真实目标。** 每条输入的 as-of 时刻、完整源 prefix SHA、目标成熟时刻/窗口/路径覆盖、标签定义/单位/合法动作。相关重叠窗口应按时间簇划分并 purge，避免把同一事件的近副本当独立样本。只有事后未训练过的历史集应称 retrospective holdout；不能直接称 prospective future qualification。
3. **冻结切分。** 在候选之前固定 edit-fit、retention、sealed final evaluation，写明选择历史及零自适应测试集调参。样本量应由所需误差/检验功效设计决定，不拿 4 或 32 行自动证明泛化。
4. **真实表示合同。** 每份缓存绑定 base/adapter/tokenizer/code/input profile、row IDs、tensor role、dtype、shape、backend 和 SHA。最后 ACT 层需要其 256 维真实输入（只编辑前 64），已有每行两 logits 的 cache 不足以求末层修复。若同时改 scorer 的多层，应缓存最早被编辑层之前的表示，之后重新计算；不能复用会被此次编辑改变的中间激活。
5. **原推理验收与目标。** 最终 F32 端点要走原实际前向及独立样本门。PRICE 以 Brier/NLL、相同校准预算 parent 和 train-prior 为对照；ACT 另核验自然分布下错误 ACT、正确 ACT、ESCALATE 及约定目标。没有执行成本与实际 outcome 合同就不报告交易收益。

## 最小可执行对照设计（尚未执行）

先完成上述输入合同，单次真实冻结 prefix 提取可复用表示；其成本计入两种方法总账。预先固定一个小 head 参数族的 mask/rank/有效范数限制，同一个实际起点、同一训练目标/样本和校准预算。比较原点、一次无 target-gradient 的解析/约束编辑、一次预先固定步数的 Adam 端点；不根据 final holdout 选择步骤、端点或超参。保存求解/梯度、forward、上游 cache 成本和最终 F32 原推理开销，进行 no-op/restore 身份检查，然后只开启一次封存 final evaluation。

这能回答有限参数族中直接编辑与训练的差异；不能自动回答完整 3.22 亿参数模型能否由 GPT 任意“读懂并改好”。完整 base 643 MB 本身超过当前 Kaggle 独立输入 64 MiB 上限；合法的头部实验可以使用实际冻结小表示和必要权重，但必须明确只验证该固定 prefix / head 合同。当前 Colab 不支持单独输入，也不能通过隐藏预载或外部 URL 绕过上限。

