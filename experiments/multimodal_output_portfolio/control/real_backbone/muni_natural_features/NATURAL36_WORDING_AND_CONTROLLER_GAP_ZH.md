# Natural36 当前措辞核查与最小 controller 接口缺口

## 1. 结论与范围

固定发布快照：`15d39e7b470383182818b2dbe3120b9eef4e4343`，仓库 `TrillionniumFoundation/hepta-private-ci`。本轮在该快照的 natural-features 子树取回全部 31 个 Markdown，并检索 control/continuation 下 7 份当前说明，共 38 份。目录完整性、关键词检索、相关段落阅读与源码语义核查分别记账；不将 38 份取回/检索称为 38 份全文数学审阅。

没有发现必须修正的三类当前断言：把 1/7/25 步写成同一轨迹的前缀、把 posterior mean 写成输出均值、把标准化 MSE 写成 raw CLIP MSE。必要措辞 patch 为**空集**。原协议、原实验文件、失败记录和历史观察均不改。本结论仅覆盖本次列出的文档范围，不替 root 更新动态任务状态。

| 检查项 | 已发布原句的准确语义 | 可独立核验来源 |
|---|---|---|
| 1/7/25 步 | 同一保存初噪声上的三个完整终点计划，每个使用自己的网格；1 步不是 25 步的第一个前缀 | PROTOCOL.md 第 204–215 行，blob `40b109bdbaa504f0c4f576ef3f97778b4ef6ff8e` |
| mean / sampled | posterior context 分别取 μ 与 μ+exp(logvar/2)ε；两者仍保留 flow 初噪声 | 同协议第 191–195 行；原分析表头是 posterior，第 25–32 行 |
| MSE / cosine | MSE 比较标准化生成特征与标准化目标；cosine 使用反标准化 raw feature，F64 计算 | 同协议第 219–234 行；quality_metrics.py blob `36fc044ea3ea6d67d102711dc7765f2ae5571c6c` |
| 当前结果说明 | “7→25 的额外调用”比较两个完整计划的 NFE 与指标，没有明确声称可从 7 步状态继续到原 25 步轨迹 | NATURAL36_ORIGINAL_JSON_ANALYSIS_ZH.md 第 23–44 行，blob `4cd0997cde708183f5a30ded05128542afbdb6a1` |
| 当前交叉审阅 | 明确说明共享初噪声、各自 steps+1 网格、不同中间状态 | CROSS_MODEL_THEORY_REVIEW_ZH.md，blob `21035b58064f2eb94dcd18486922a9413253186d` |

“7→25”是跨计划差值的简写，不能据此反向推定作者声称共享数值前缀；无需为了制造修复而改写它。正文/协议关于 HTTP 下载字节前缀、整数 prefix selector、其他真实 FINISH cursor 的前缀，均不属于本项错误。

具体 raw CLIP、标准化、后验、CFG、权重映射已在 [接线语义审计](NATURAL36_WIRING_SEMANTICS_AUDIT_ZH.md)（`0295bc398f1d3851a774b9fe70e68bd577d07921`）绑定来源。本轮不重跑或重新判定原指标，也未将负结果归因于实现错误。

## 2. 已有接口不能被写成“完全没有 cursor”

以下代码已经存在。真正缺的是把它们接到同一已准入自然请求上的具体入口、特征/费用合同与任务，而不是从头另写 flow sampler。

| 现有部件 | 已有真实接口 | 尚需显式接线 |
|---|---|---|
| natural36 入口，`run_quality.py` / `cd8c8fd0e6c9705c3bda62476b7cb953a37ecd40` | 加载固定 image posterior/flow；每个 N 新建完整 FlowDecoderAdapter.sample | 当前循环没有调用在线 FieldSession/rollout；不能把三份终点数组当作同一已付费 cursor |
| `quality_components.py` / `1b61738753f7738f0b7c263694757be2267faa2f` | 已准入 image encoder/decoder 权重映射与冻结模型 | 外部请求要交付正确条件、统计量、模型身份和输入 pins；该加载入口不是已完成的 caption encoder 路线 |
| `muni_euler_field.py` / `88bef75c7ab8212c34de31d0f51cf3405f484c68` | FieldSession、当前 Observation、paid field 的 next/finish 复用、输出反标准化 | online 要 B=1，mean/std 要 (768,)；natural36 统计量为 (1,768)。显式切片/变形后重新绑定输入身份，不能继承不再匹配的 tensor hash |
| `muni_finish_execution.py` / `2e380e522a828b3a3d104eae350a8a2fe69c3ff2` | rollout、fixed_plan、build_bank；policy、field、output 账本；forced FINISH 不收不存在的 policy call | 接入冻结的当前状态特征函数与 callback；当前 report 明示特征操作未独立计量，已有整数费用也不是实际 MAC/时长测量 |
| `finish_hazard.py` / `f16ad9020b8febcf22c332ce8489efe265b051cd` | 显式终止概率、完整停止质量、外部 terminal_quality 的动作边缘化 | 现 profile 只有 neutral/eta3，按 world 平均 root utility；不能称任意 η、平均 conditional CE 或一般递归 NDU 已接通 |

上述后三个模块位于 `control/global_ndu_20261216/finish_hazard_reference/`。预算拓扑源为 `finish_budget.py` / `a98a8f811ffd4295b7ae9dc4b674e40a09a74356`；接口限制见 `EULER_ADAPTER_CONTRACT_ZH.md` / `025b6cd7bb2e605f5ed72121348aa5fdf863bcec`。有源代码和工程接口，不等于本轮已经执行了自然在线控制。

## 3. 最小有意义的下一条垂直接口

最小接线是：**已准入自然条件 → 一个固定网格上的 FieldSession → 当前 Observation 的冻结、因果特征构造 → 已付费 FINISH/CONTINUE callback → 实际 terminal feature 与独立外部评分/费用**。复用已有 fixed_plan 作为相同目标下的基线。现有 build_bank 可服务离线动作期望，但其全 bank 实际成本必须与部署策略的 counterfactual 费用分开。

必须具体绑定的接口只有以下几项；这里是源事实确定的缺口，不是已经获准的新实验：

1. **状态/输入适配。** 在线逐请求 B=1、同一固定网格和版本、正确 context 以及统计量维度。不能重用不同 1/7/25 网格的完成状态充当可恢复前缀。
2. **因果特征和费用。** 冻结 observation→features 的实现、输入域及成本；policy 在当前 field 前调用，不能免费使用尚未查询的速度或 future/target。callback 参数未传 target 不构成 Python closure 的完整信息流证明。
3. **外部终端质量。** target 仅进入监督/评分，冻结零范数、非有限值、失败及有界 Q 的处理。原 raw cosine/MSE 报告不是可直接替换的通用递归 driver/terminal 合同；不能静默裁剪或重写旧指标来满足新 Q∈[0,1] 的接口。
4. **实际同模型账本。** 区分 encoder 初始化、policy 特征/推理、CFG 两次 backbone dispatch、finish/output、外部评分、离线 bank 和训练成本；不得用反标准化输出费冒充所有 raw-media decoder/评分费用。

当前 Natural36 是同图像输入重构：target feature 已经可用，identity-copy 又是合法且已报告的基线。只把上述接口接到该任务，可检验接线；不能据此承诺有判别力的 unrestricted controller 收益。在非负额外费用和同一单调重构目标下，复制可用目标的支配条件见 `ACCESSIBLE_TARGET_DOMINANCE.md` / `41c34480d93e1355dfd040416e0386f1850d9643`。若限制策略不可访问它，必须显式承认比较类已经改变。

已有最接近的非平凡下一任务是 **caption→image-feature**，输入只给 caption，目标 image feature 留在外部评分。它的正确自然文字入口是 EmbeddingGemma/SentenceTransformer 与 released text statistics，不是随意换 CLIP text。现发布 `natural_caption_admission/ASSET_ADMISSION_DRAFT.json` / `6141f6690dc8cf0735f463937d7b33e314f62143` 仍明确 `prospective_metadata_only_not_runnable`；对应合同 `ada52db968ee92240e7500bf27e17eec05250461` 列出了文本资产/tokenizer/pooling、依赖、统计量、split 和评价准入未闭项。

这只是“既有公开合同尚未形成可执行闭包”的证据，不是当前所有远端缓存/账户缺资产的全局证明，也不构成下载、分配、训练或增加外部实验的指令。首先补这个小的请求适配与因果特征接口；只有已有准入事实支持真实 missing-modality 请求，才能进行相应受限、预先冻结的实验。即使该图像特征垂直切片闭合，也仍不是文字/音频/视频终端解码或四模态 controller 的完成证明。

## 4. 本次操作边界

只取回 Git 文本、检索并静读；没有 import 模型、RNG、训练、forward、重新执行采样/评分、H 调用或 ref 写入。交付的措辞核查 JSON 保留 38 份路径/原 blob、实际阅读范围与空 patch；源码接口说明不修改任何已有执行合同。
