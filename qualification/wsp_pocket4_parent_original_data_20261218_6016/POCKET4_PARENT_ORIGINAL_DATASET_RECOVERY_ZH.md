# Pocket4 父模型原始训练数据恢复与成员核验

## 结论与范围

此前“父模型原 dataset bytes 尚未恢复”的缺口现已闭合。我们从父模型已经绑定的 bootstrap 冻结档案中，找到了完整的 **329,839 字节原 dataset**，并同时验证了原始文件 SHA256、解析后 canonical digest、bootstrap 清单 digest 和父 checkpoint 清单之间的关联。

这次恢复使训练成员不再仅靠时间窗口推断。对原文件调用一次已绑定的原 `rows_for_training` 纯元数据选择函数，重建出 **19 个 scored rows、17 个 optimizer unique rows、16 个原更新步骤所对应的 32 次梯度输入呈现**。这些数量与父清单中的实际记录一致。没有加载模型、tokenizer、PyTorch，也没有新增前向、训练、梯度、权重编辑、Actor 或 DP。

仍未恢复原 job config 文件。原数据声明的三段源文件前缀中，两段已在 Pocket4 原路径重新核验通过；第三段 `cost-observations.jsonl` 在其记录路径返回 `FileNotFoundError`。因此，完整源流再次验证尚未通过，不能把本次成员核验称为完整历史执行证明。

## 一、为什么这份文件确实对应父模型

目标父模型是已训练的 `76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6`。其 ZERO_DELTA 起点与该父模型是两层不同身份，本报告没有把父模型视为零适配器。

| 证据 | 身份与核验 |
| --- | --- |
| 原父 `candidate.json` | 原始 SHA256 `e95792264cb554d8d091d6d8e6ef65d68b293f8df2a9c29cb418e2251273f904`；去除 `candidate_id` 后按原 canonical 函数重算，得到原候选 ID |
| bootstrap `freeze-manifest.json` | 20,375 B；原始 SHA256 `60a7d4db242addeaf16abe5fc7e8b13c72b603153d960785faa45610ba5b7ce1` |
| bootstrap 的 parsed-canonical digest | `7b9d10064d30ea3fee356ea32e16d34d901d93bce9833af774ef626b0e2934c2`，精确等于父清单 `frozen_bootstrap_id` |
| 原 dataset 文件 | 329,839 B；原始 SHA256 `de7b1621262bf818e01402f51808fd8a7f54811ccbf1d9cdb6336325224b8fa9`，精确等于 bootstrap inventory 中对应文件的 SHA |
| 原 dataset 的 parsed-canonical digest | `6be938c77498bc7f35a2f42d8f0d312d7b4b9eb19a65302de8ff854b9aaff854`，精确等于父清单 `dataset_id` |

恢复路径是 bootstrap 目录下的 `datasets/6be938c77498bc7f35a2f42d8f0d312d7b4b9eb19a65302de8ff854b9aaff854.json`。文件 metadata 显示 mode 0400、单链接。读取按原 version 固定为 6 个块，各块 SHA 与本地回读均匹配，再核完整原始 SHA；这六次读取全部成功。没有用文件名或目录数量代替数据身份验证。

这里的 `dataset_id` 与 `job_config_sha256` 都由原代码的 `digest(parsed_object)` 产生，不能当成原文件字节 SHA。我们保留了这两种不同身份。bootstrap 文件只是提供了原 dataset 的保存位置；我们没有因为它属于旧 MLP 冻结目录，就把它当成新的 Laya 实验或新的样本来源。

## 二、原源码如何确定实际成员

实际用于重建的原 `dataset.py` SHA256 为 `c5e303be8d4aae6aa62f06fc8c571d6f497e2d46a3cf3a8f9687fea73b2a90b3`，原 `integrity.py` 为 `071720ababa752545772ac5f5faf8a48cf38fc6136444eebc32a4dfeb32443c1`。两份源码与父清单完全一致。原 `train.py` 的 SHA256 为 `67fa9638278ec899afc7df6547539ffbae1f42df6619d6763362e2c7d5c4a7df`；它只作静态 AST/常量核验，没有导入或执行训练入口。

原选择函数首先检查数据 schema、真实 PAPER 来源、固定训练截止与未来窗口顺序。随后逐 sample、逐 300/900 秒 horizon 检查 outcome 的成熟性、输入和 outcome 的可用时间、路径缺口及单位一致性；可用行需要重建因果 quote 状态，且原 `sample_id` 必须匹配 input snapshot digest。最后按 `(anchor_ms, horizon_sec, digest(state))` 去重、按时间与 horizon 排序。原训练入口再取最多 64 行，并运行最多 16 个相邻两行窗口。

本次使用未改动的选择函数执行了一次。未调用 `encode_rows` 或 `verify_source_prefixes`；后者另有独立只读核验回执，见下节。所有 21 个原 sample 的 input snapshot digest 也单独核对一致。

| 层次 | 数量与含义 |
| --- | --- |
| 原始 samples | 21 |
| 两个 horizon 的原始检查机会 | 42 |
| 原选择函数明确排除 | 21，均为 `MISSING_OR_GAPPED_OUTCOME` |
| 通过这些检查、去重前的行 | 21，由 42−21 得到 |
| 去重后的 scored rows | 19；因此原去重规则折叠了 2 个额外行，不是额外排除理由 |
| optimizer unique rows | 17；来自原 16 个相邻两行窗口 |
| 输入梯度步骤的呈现次数 | 32；由原窗口规则派生，不是这次重新反向计算 |
| 原父步骤回执 | 16，原记录中 16 个 `applied=true` |
| teacher 概率有效行 | 0 |
| 19 个 scored rows 的真类分布 | class 3：9；class 4：10 |

原 raw samples 和最终 selected rows 的 anchor 范围均为纽约时间 **2026-10-06 15:47:42.239 至 15:55:53.893（EDT）**。重建的 19 行含每行 sample ID、state/question/quotes digest、horizon、真实 target class、outcome receipt digest、原 outcome 时间及梯度呈现次数，保存在完整结果 JSON 中。

这些是历史训练成员和既有回执的核验。它们不是新的训练质量指标，也没有证明 16 步的因果收益。

## 三、与 62 个历史 observed 样本及后续训练输入的交集

比较使用已经保存并 SHA 绑定的 62 行 observed index、当前 32 行 PRICE training index、394 行 ACT source index。没有新增市场观测、模型输出或标签。

| 比较 | 实际键与结果 |
| --- | --- |
| 父 selected rows 对 62 历史 observed 行 | `(anchor_ms, horizon_sec)` 精确集合交集为 0 |
| 父 selected rows 对当前 32 PRICE 行 | `anchor_ms` 集合交集为 0 |
| 父 selected rows 对 394 ACT 来源行 | `anchor_ms` 集合交集为 0 |
| 父 selected rows 对上述 ACT 实际训练子集 | `anchor_ms` 集合交集为 0 |

不同版本的 input ID 包装和 canonical schema 没有被擅自等同，所以我们没有把跨 schema 的哈希不相等当作统一输入去重证明。这里的时间键来自原因果输入合同；它们支持这些具体历史行没有进入这次父适配器训练。父清单仍明确 `action_head_trained=false`。

以上交集不能说明上游预训练未曝光、不同输入在网络内可分、样本统计独立，或后续模型选择从未使用这些历史结果。两个历史 job 已经被分析且均被拒绝；62 行继续只属于历史诊断材料，不能重命名为 fresh holdout 或 promotion 集。原先 `previous_probes_may_not_be_reused_for_promotion` 边界保持。

## 四、三段原 source prefix 的实际现状

在 Pocket4 发起的是一次有界只读哈希程序：只读 dataset 声明的三个固定路径及固定字节前缀，总请求 2,575,964 B；CPU hard 2 s、alarm 10 s、地址空间 96 MiB、单核。没有目录扫描、SQLite 查询或模型调用。每个文件检查所有路径分量无软链、regular/single-link，并比较读取前后 metadata。

| 原前缀 | 结果 |
| --- | --- |
| `5152eac2d0fd46a0b1a5ef0bc506f05f-0000.jsonl` 的 32,700 B | SHA `aa4667f008bd8e751308d874852a0d2ec624a25e7915cb1a2ee6b5b6fbc90733` 相符，换行结尾，前后 metadata 稳定 |
| `c4dea75f6a7649f9a4df7d76339db083-0000.jsonl` 的 1,466,163 B | SHA `0c6a4ed6476d82655f77e62ade4a7615f85650e73670b287e4e687c13bedbf3a` 相符，换行结尾，前后 metadata 稳定 |
| `paper-driver/cost-observations.jsonl` 的 1,077,101 B | 记录路径返回 `FileNotFoundError`；声明 SHA `ff598bbe29c15fe3d45bcce0922fd8db5aa45d6542277c57c85611faed863164` 尚未由该原件重验 |

该核验程序正常 exit 0，完整结果 `passed=false`，因为第三段缺失。实际 CPU 为 0.0015104 s、wall 为 0.005783169 s。我们保留完整失败结果，未改变门槛，未用另一个路径的数据替换，也没有重启原程序。当前路径缺失不证明该文件在历史训练时不存在，也不证明其备份在设备上无处可寻。

## 五、还未闭合的来源合同

原 job config 的 canonical digest 已知为 `ac5956cf6c36eeb787d751afd5f490b425ecb2d1e1ea03a7557d02fd84415d11`，但原 config bytes 仍未恢复。针对已经观察到的 resident 配置目录，本次有界搜索完整检查了 139 个选中 JSON、2,174,104 B、156 个目录项，未发现 output_directory 指向该父候选的文件；按 digest 推测的单一文件名也返回不存在。此前较宽的搜索有截断，另有一项搜索启动状态未知，均保留，不能据此宣称全设备不存在原配置。

因此现在可以说：**原 dataset 内容及父清单绑定已经恢复，历史训练成员能够按绑定源码逐行重建；原 config 文件、第三段 source prefix 当前原件和历史执行 attestation 仍没有被这次核验补齐。**

## 六、证据与执行成本

完整结果 `PARENT_DATASET_MEMBERSHIP_RESULT.json` 为 26,663 B，SHA256 `a557d5f6ea690fc8f2f54c626cebc4b25dc0ccf8afb65df74960e8515bd38471`。成员核验 CPU 0.066691392 s、wall 0.069728553 s，使用当前 CPython 3.12.16；原 Pocket4 历史环境不同，因此本报告没有声称重放原模型的数值执行。

源前缀核验原输出为 2,221 B，SHA256 `c8df70c2952c689467da29e4780cecb65f30fd3bdd32302784e36643fd1bce72`。原 byte 读回、每次请求与响应、原 helper、唯一 PTY 身份、所有已观察失败、绑定源码、原 dataset 及成员结果均在私有完整包中保存。私仓发布载荷采用源码、来源绑定、聚合与行身份核验结果；原 quote/forecast 数据和完整私有档案由 Library 保全。
