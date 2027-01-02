# 失败结果与复核入口

科学执行 e6475acb-cef9-4c54-8ea8-dd6218b12ff5 已完整结束，**acceptance=false**。36 点中 21 点满足原 split 门，15 点失败；12 案例均未通过。保存数据复核 9/9 通过且保留科学失败。

- [完整结果分析](../RESULTS_ZH.md)
- [原始科学 JSON](RESULTS.json)
- [36 点表](CHECKPOINTS.csv)
- [科学收据](EXECUTION_RECEIPT.json)
- [实际限制读回](RESOURCE_LIMITS.json)
- [外层收据](BARYCENTRIC_CLOUD_RECEIPT.json)
- [完整原包](BARYCENTRIC_CLOUD_RESULTS.zip)
- [保存数据独立复核](SAVED_DATA_REVIEW.json)
- [派发和资源归属](EXECUTION_PROVENANCE.json)

先提取外包中的 science/BARYCENTRIC_RESULTS.zip，再提取其完整数据。然后使用固定 commit 的源执行只读复核：

```bash
python ../review_saved.py \
  --science-directory /absolute/path/to/extracted/science-data \
  --source-directory /absolute/path/to/frozen-repository \
  --outer-receipt /absolute/path/to/BARYCENTRIC_CLOUD_RECEIPT.json \
  --outer-archive /absolute/path/to/BARYCENTRIC_CLOUD_RESULTS.zip \
  --output /absolute/path/to/new-saved-data-review.json
```

内包本身 BARYCENTRIC_RESULTS.zip 和原包外部保存的 EXECUTION_RECEIPT.json 也须放入 science-data 目录。该命令只重算保存数据，产生新的复核身份，不运行科学核。未来 main 的不同源字节不能冒称原固定执行。
