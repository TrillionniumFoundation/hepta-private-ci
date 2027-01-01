# 共同可观察策略：继承原全阈值上界的最小增益闭合

主报告：[COMMON_POLICY_FINDINGS.zh.md](COMMON_POLICY_FINDINGS.zh.md)。这项增量重用原两个开发世界与 12 月 22 日已保存的全阈值上界；没有新模型、训练、世界、优化器或价值 DP。目标明确是两 law 各自相对同一 E6 父基线的最小 J 增益，不是绝对 J 的 minimax，也不证明神经权重最优。

`inventory/` 保存归档、原图、可观察输入与旧策略别名盘点，实际完整子进程 CPU 0.685587 秒。`attainment/` 保存可观察字节函数、小型分数复核器、冻结协议、结果投影及完整进程成本，实际 CPU 0.696055 秒。两次执行均 exit 0。报告清楚区分本轮只读上界记录核对和未重复的原 DP 上界求值。

复核所需旧私有输入是 `SOURCE_EVIDENCE_INDEX.public.json` 精确绑定的原 Library 归档；新增私有记录另在 PRIVATE_EVIDENCE_INDEX.public.json 指向的包中保存。公目录不含逐状态数组、根规范输入字节或端点概率。所有源码只读取固定资产，不连接交易进程或写入 checkpoint。

按原归档 manifest 验证并解包之后，可运行：

```bash
python inventory/inventory.py --archive ORIGINAL_ARCHIVE --originals ORIGINAL_EXTRACTED_DIRECTORY --output NEW_INVENTORY_DIRECTORY
python attainment/readback.py --archive ORIGINAL_ARCHIVE --inventory SAVED_INVENTORY_RESULT --output NEW_READBACK_DIRECTORY
```

第二条默认核验的是本次已冻结 inventory 结果及其同目录私有输入；新盘点会产生不同计时与文件身份，不能静默代替它。若正式独立复验需要新绑定，应保留新协议与新成本，不改原文件来假装同一事件。已有输出目录不能覆盖。
