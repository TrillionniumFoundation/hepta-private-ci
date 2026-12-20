# Native fit attempt 去重：已执行证据

此目录是独立只读复核与发布摘要，不属于112文件的已冻结科学执行闭包。科学实现和固定协议位于相邻的 `native_fit_attempts/` 目录。

- `REVIEW_ZH.md`：已闭合行为、真实成本与范围。
- `RESULT_SUMMARY.json`：实际 warm/cold 结果与四个外部固定 SHA。
- `verify_fit_jobs.py`、`verify_retained.py`：实际只读复核所用的独立源码；不导入科学实现、不载入原生库、不生成标签。
- `REVIEW_RESULT.json`、`REVIEW_LAUNCH.json`：该复核唯一一次执行的结果与原始启动记录。
- `CHECKER_SOURCE_REVIEW.json`：运行前独立源码审阅；其 PASS 不替代实际结果。
- `LIBRARY_ARCHIVE.json`：完整原始证据包及 Library 保存回执元数据。

实际科学执行为一次 warm 和一次 cold；共226次 BE 前向、4次 LS、258条完整验证输入、194条 wide fold、210次目标计算。相同完成任务的8次 warm 与4次 cold 全回执重放没有新增拟合，cold 没有新增任何原生调用或目标。未知调用保留原 pending，所有案例 generation/epoch 保持0、观察消费为0。

缓存的拟合输出不授予评价或采纳资格。本切片限于固定 Python owner/LEARN 端口；不代表七类学习能力、Rust Agentd 集成或 RSI。

完整档案：[Hepta_Native_Fit_Dedup_20261220_Evidence_v1.tar.gz](https://chatgpt.com/library?file_id=libfile_fde3_f-3da44b0cb17c8191aadbff2e1de3b3b2_8da960a3c0b48191a74898256d846263&account_id=personal)。

独立报告：[Hepta_Native_Fit_Dedup_20261220_Review_ZH.md](https://chatgpt.com/library?file_id=libfile_fde3_f-4f187003617481919aa333d972919346_8da960a3c0b48191a74898256d846263&account_id=personal)。
