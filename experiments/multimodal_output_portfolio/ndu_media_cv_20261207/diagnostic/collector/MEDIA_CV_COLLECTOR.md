# 新 raw-media 控制变量：独立完整回放验收器

`collect_media_cv_replay.py`只读已保存文件和CPU张量，进行哈希、张量相等性和矩阵算术；它不导入实验模型实现，不执行forward、autograd、生成请求或optimizer。它是新的后置审计工具，不属于也不修改已冻结的`fffcae7b...`科学源码、`c1f5ef...`训练或`b950...`原始评估。

## 输入与运行

同一目录放置三个Python文件：`collect_media_cv_replay.py`、`review_sampled_ndu_frozen_gradients.py`、`review_sampled_ndu_qualification.py`。后两个模块只提供已独立核验的stdlib统计与常量；它们的完整review入口不会被调用。

必须先完成新源码在**正式回放所使用运行时**的30请求资格，随后取得9个各4模型的完整回放分片。原36个snapshot、每个16批、每批5条已存在请求的全集固定，不能删除失败模型或补抽替代。资格可在另一环境另跑，但那份资格不能代替正式回放所在环境的资格。

输入索引的schema为`hepta.independent-media-cv-collection-input.v1`：

```json
{
  "schema": "hepta.independent-media-cv-collection-input.v1",
  "source_sha256": "fffcae7b6ed47631e2c434e3da9b55069cc522b5592cc15d6706a8951b49f78d",
  "protocol_sha256": "e8e1667e49d6646a48e93af04723f7eee3cb6f42c75903a8ffca0c7327261979",
  "registry_sha256": "44c95abc1533f09d4edf01b315823af08116c5195531078887b0e9c8ff024799",
  "qualification": {"path": "/absolute/path/QUALIFIED.json", "sha256": "actual qualification byte SHA"},
  "original_snapshots": {"path": "/absolute/path/ORIGINAL_SNAPSHOTS.json", "sha256": "37421030cec1d2eba4fd0084e2c6f45c699fe62a9e630e572441142fa00d5080"},
  "shards": [
    {"index": 0, "root": "/absolute/path/shard-00", "results_sha256": "actual result SHA", "plan_sha256": "actual plan SHA", "all_files_sha256": "actual inventory SHA"}
  ]
}
```

`shards`必须列出实际全部9项、index严格0—8。上例只展示字段，不是可接受的完整人口文件。索引落盘后取其字节SHA，并执行：

```bash
python collect_media_cv_replay.py \
  --collection /absolute/path/CV_COLLECTION.json \
  --collection-sha256 ACTUAL_COLLECTION_SHA \
  --registry /absolute/path/MODEL_REGISTRY.json \
  --source-manifest /absolute/path/fffcae-source/SOURCE_MANIFEST.json \
  --original-analysis /absolute/path/GRADIENT_ANALYSIS.json \
  --output /absolute/path/new-independent-analysis-directory
```

原`GRADIENT_ANALYSIS.json`必须保持SHA `41dffc6c8e65403b5eb879f333f94c876a0e5fd2c816a4a996b5bf6db1f8680a`。输出目录必须尚未存在。需要能只读访问映射中的原始目录、模型packets以及全部新分片；不能仅给顶层摘要。读取张量使用`torch.load(weights_only=True,map_location="cpu")`。

## 验收内容

先核对科学源码101个文件、30请求资格及其完整文件清单、9分片PLAN/RESULT/ALL_FILES，所有分片文件逐一校验字节数与SHA。新增或丢失的未封存文件同样使验收失败。整个36模型人口必须齐备且不重复，才进入数值收集。

每个模型核对registry中的完整entry、历史baseline、原snapshot PLAN/RESULT pin和独立重建的16×5 source/noise case。每批核对原ROWS、GRADIENTS与新GRADIENTS的字节SHA，原实际TRAJECTORY和AUDIT_CLOSE JSON、canonical service return、预固定baseline、emission sample/final RNG标识、lambda=1、1e-12 scalar transport限制及零optimizer更新。原text-RB统计必须与旧回执完全相同，canonical风险均值与proxy残差分别重算。原媒体和core-trace文件字节不在本工具重复读取；原b950严格collector已经逐一验过，输出明确保留这条边界。

随后读取576对新旧raw-core文件。旧text-RB与anchor的每个参数tensor及None模式与新回放逐项相等；新media-CV也必须保持正确参数名、shape、float64和finite域。None与unused清单双向核对，之后才作为零向量参与Gram统计。所有36个新的48×48 core Gram从这些实际保存的tensor重新构建。其他组的完整向量没有保存，不能声称从raw向量重建它们；它们的源绑定完整Gram仍逐一验收，新reference/anchor的32×32子块也与原b950 Gram比较。

288组原始两目标摘要由独立stdlib算术重算；三个不交的generator参数块相加得到589,968维完整generator的Gram。两侧共同anchor之后的配对差必须不变。所有组逐批raw norm与Gram对角线比较；按固定阈值5报告risk-only和risk+.05anchor的norm超过比例，不实际clip。

## 输出与科学边界

完整通过才生成`CV_ANALYSIS.json`与`CV_DESCRIPTIVES.csv`，包含360行模型×参数组×目标的完整描述、576批引用pin与proxy值、36个raw-core重建和所有reference块对比回执。`PROGRESS.jsonl`仅记录已验收人口数量；任何缺失或错误生成`FAILED.json`并抛出异常，不发布成功子集的离散度结论。

这些是同一冻结snapshot上的有限配对样本统计。它们不主张iid、无偏总体方差、已知真梯度、估计器普适优越性、独立确认性显著性或训练/DEV改善。norm>5只是“若此诊断梯度按原阈值处理会越过阈值”的描述，不是历史训练重新执行；不同arm原来的generator风险权重仍不同。Adam参数更新不等于将raw梯度乘`5/norm`，不能从该比例推出参数学习幅度或性能失败。

已有两项工具级验证通过：文件清单拒绝缺失/额外/篡改文件；text-RB/media-CV角色映射、共同anchor、norm阈值与直接二维向量算术一致。它们不是实际CV资格或正式回放结果。

## v3审计器字段语义修正

第一次实际完整收集在v2审计器处失败：旧risk-only text-RB回执的`mean_actual_anchor_objective`在`anchor_weight=0`时是未计算的0占位，而新CV实现总会计算该诊断值。实际首批旧值为0，新值为0.36468690235726997。旧原回执的statistics只有score/text-RB，没有独立anchor标量可用；从已保存梯度不能反推出该标量。作者和root最初代码审都漏过了这项字段语义差异。

v3只修正此错误相等断言：旧risk-only的weight必须为0且该占位精确为0；新诊断必须finite、nonnegative，并明确记录它未与旧独立标量比较。真实anchor的raw-core逐tensor/None相等和全部参数组reference/anchor Gram子块比较完全保留；canonical风险目标也未放宽。失败、两份实际梯度回执和执行回执SHA在`MEDIA_CV_COLLECTOR_V3_SEMANTICS_FIX.json`中，原文件随工具包保留。修正后只重跑只读审计器，既有fffcae科学源与全部9分片回放结果不改变。
