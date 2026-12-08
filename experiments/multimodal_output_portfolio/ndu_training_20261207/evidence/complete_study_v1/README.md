# 完整 sampled NDU 研究：真实结果与独立复算

原冻结 c1/b950 研究已完成。32 个正式训练 run（1,024 次更新、5,120 请求），28,224 个 SELECTION 请求、46,080 个 DEV 请求、2,880 个冻结梯度诊断请求全部保留，总计 82,304 个正式请求，零失败。160 + 248 个资格请求单列，不混入正式统计。科学源、祖先、策略选择规则、训练 seed、32 次更新端点、风险目标和 failure denominator 均未改动。

**主要结果不支持当前动态控制器胜过强固定策略。** 32 个训练端点的 dynamic 服务 CE 全部低于仅 SELECTION 选择的各自 fixed；28 个名义 source 95% CI 完全为负。Joint 风险训练对 anchor-only 的结果在训练 seed 间会反向，不能通过选择一个 seed 获得稳定优势。实际 execute → codec → replay → update 与 checkpoint 闭环已通过；性能与最优性仍是另外的问题。

阅读 [完整 DEV 独立报告](development_review/DEVELOPMENT_REVIEW.zh-CN.md)、[32 个端点的四策略服务 CE](development_review/DEV_TRAINED_POLICY_SERVICE_CE.csv)、[两指标全部预声明 contrasts](development_review/DEV_ALL_PREDECLARED_CONTRASTS.csv) 与原始 [DEVELOPMENT.json](DEVELOPMENT.json)。原 2,000 组配对 source bootstrap 已由独立实现完整复算；实际 46,080 rows 也由该实现独立重建 seed/order/frozen selection/model/return，并重算全部源矩、均值和 CE。

## 归档内容

`complete-study-metadata.tar.xz` 按原工作区相对路径保留 111 个完整文件，包括原 SELECTION、DEVELOPMENT、GRADIENT JSON，全部 32 个逐 run RESULTS，源/registry/collection/dispatch pins，数值审阅脚本与回执，以及完整后置机制归档。`METADATA_ARCHIVE_MANIFEST.json` 列出每个文件的精确 SHA256 和字节数；所有成员已解压读回逐一核验。没有用摘要替代这 111 个文件。

归档 SHA256：`75ad701a0eab7e607b8b7daba7bcb311bb3bbbbfaf87652cb9e8d4c7604c5024`；体积 4,764,824 字节。解压目标应是一个新的目录，归档内不包含绝对路径、软链接或目录穿越成员。

57 份完整 evaluation 原始产物 tar 已在 ROG 持久任务目录保存并独立读回全部 640,501 个成员 SHA，共 1,849,990,846 字节。这里只提交每份 archive/inventory/result 的完整 pin 与原位置回执，**没有声称这 1.85 GB 已下载至 scratch 或上传到 Git**。完整训练权重/Adam/历史的八份 archive 仍由上一证据目录绑定。原 scientific output、failure provenance 和 qualified manifests 保持不变。

## 不混淆三个结论

- 训练闭环：全部 32 run、1,024 次真实优化更新、模型端点与被冻结 critic 的不变性有真实回执。
- 梯度机制：完整 36×16×5 冻结诊断没有裁剪或 optimizer update。text-RB 在 32 个训练快照上降低了本次风险梯度样本离散度，不能由此直接推出 DEV 优势。完整 Gram 和独立算术审阅均保留。
- 回报比较：使用原共同 16-source bootstrap 条件于每个训练端点；不涵盖 training-seed 不确定性、不作多重比较校正、不宣称自然语义、基础模型或全局最优资格。

[后置机制报告](posthoc_mechanism/MECHANISM_REPORT.zh-CN.md) 只读取既有 5,120 条训练轨迹及初末权重，解释实际 0/1/2/3 次 core advance 与时间参数移动。它没有新增推理或更新，也没有改主分析。新媒体控制变量研究不属于此目录或原 c1/b950 人口。

## 独立复算（无需模型运行）

解压 metadata archive 到新的 `review-root`，然后把 bundle 的两个封存源目录原样复制到以下位置：

```text
review-root/experiments/sampled_ndu_training/source_v2/
review-root/experiments/sampled_ndu_training/evaluation_source_v1/
```

分别对应 bundle 的 `training/source/` 和 `evaluation/source/`。安装 NumPy 后运行：

```bash
python tools/review_sampled_ndu_development.py metadata \
  --workspace /absolute/review-root \
  --output /absolute/new-independent-review-output
```

脚本只从已固定的原 JSON 计算，不导入原 analyzer 或 Torch。NumPy 仅生成预先冻结的 bootstrap 索引，索引本身的 SHA 也须匹配；CE、配对差及分位数由另一套 Python `math.fsum`、排序和线性插值实现计算。raw 模式的精确路径命令在 `development_review/COMMAND.json`，需要已保留的实际 `COLLECTED_ROWS.json`；该文件的 SHA 为 `96b589c13d2f9f38c86d865e9ca2d38dae0606c93c795b6161da71ca13a47417`。媒体/core/ledger 的直接校验属于原严格 collector 的另行回执，此独立复算明确不重复冒称。
