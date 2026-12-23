# 确认产物独立核验器

核验器读取已完成的固定实验产物，不下载、训练、拟合或重新选择任何样本、政策、路线与 fallback。冻结实验源和协议保持不变。

## 输入与执行

```bash
python analyze_confirmation.py \
  --archive /mnt/data/run/confirmation_results.zip \
  --receipt /mnt/data/run/public_execution_receipt.json \
  --receipt-sha256-path archive_sha256 \
  --v2-archive /mnt/data/prior/continuation_results.zip \
  --extract-dir /mnt/data/run/verified_payload \
  --output-dir /mnt/data/run/public_analysis
```

目录为示例，可换为本机可写位置。解压及报告目录必须不存在、互不包含，且不得覆盖输入文件。ZIP 成员必须处于新建解压目录内。receipt 的 SHA 字段支持点路径，默认 `sha256`。

V2 ZIP 固定 SHA256：`3db4507fb59dd7a48503292bdcaac281e757a93df0773073defab259a190acef`。确认协议 SHA256：`d2cde87cfedbc1f6449d4c45fb995cd669f5077b3595a6fe4793c54644f6f611`。

## 核验层次

| 层次 | 内容 | 边界 |
| --- | --- | --- |
| 文件身份 | 外层哈希、完整 manifest、NPZ 数组身份、冻结源码与 V2 seal 原字节 | 文件完整性不等于统计结论 |
| 数据来源 | 官方 tes 与旧全部 1,797 行精确对齐；tra 全 3,823 行及 corruption 重建 | 同一 benchmark 的未用官方分区 |
| 独立算术 | 全 22,938 条动作、margin/tie、整数费用、预算、token 保持及图片评分 | 不调用原评分函数 |
| 独立有限积分 | 重新计算 bank 决策、全部叶概率、质量及费用 | 生成状态仍来自冻结 NumPy 核心 |
| 同源重放 | 固定随机流，逐路径比较路线、token、像素及所有 score | 可重现性，不是第二套神经内核 |
| 统计复核 | 全部均值、差值、旧 fallback、5,000 次 paired-row bootstrap | 不是 writer-cluster CI |

三个实现模块各少于 500 行：`check_confirmation_data.py` 处理来源与数据；`check_confirmation_paths.py` 处理有限期望及路径；`analyze_confirmation.py` 生成统计和报告。

分数、图片、有限期望与概率容忍均为 `2e-6`。整数动作、token 和实际账本必须完全一致。概率加权 expected MAC 使用 `0.01 MAC` 上限容纳原 float32 舍入；费用恒等式、均值和 bootstrap 比较为 `1e-12`。这些是执行一致性容忍，不是全模型统一误差界。

首次 checker 的 score 容忍是 `2e-7`，该次执行确实失败，记录保存在 `CHECKER_FIRST_FAILURE.json`。全量诊断显示 NumPy 2.4.6 生成端与 NumPy 2.3.5 核验端的 18,660 次 score 调用中有 10 次超过旧阈值；最大差 `8.124998585046228e-7`。全部 22,938 条路径的动作、token、路线和整数费用完全相同，图片最大差 `1.1920928955078125e-7`。后续明确采用此前 `hia_gate/native_rollout.py` 已使用的 `2e-6` 跨版本 profile；该先前协议在旧数据上的最大 score 差也曾超过 `2e-7`。没有修改冻结实验、样本、政策或原始结果。profile 变更记录见 `CHECKER_NUMERIC_PROFILE_REVISION.json`，原始较紧阈值失败仍保留。

## 输出与测试

成功输出 `summary.json`、`metrics.csv`、`metrics_comparison.png`、`metrics_comparison.svg` 和 `REPORT_ZH.md`。CSV 与图包含 exact/sample、三 seed/均值、动态/静态，以及五个质量和费用指标。只有主 exact 均值显示注册 bootstrap 区间。

公开产物不写入机器私有目录。失败时保存 `AUDIT_FAILURE.json` 并抛出异常，不把未完成核验称为通过。

合成测试不读取新分区：

```bash
OPENBLAS_NUM_THREADS=1 python -m unittest test_analyze_confirmation -v
```

若在暂存目录运行测试，可用 `HEPTA_CONFIRMATION_PARENT` 指向包含冻结 `numpy_model.py` 的父目录。这个变量仅定位测试源码，不是模型选择参数。
