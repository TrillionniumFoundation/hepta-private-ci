# Fresh128 结果独立审阅

本包只复核已完成实验的原始文件、保存的输出和精确分数表，没有再次调用 Actor、DAG 评价器、生成器、优化器或随机源。七个冻结模型仍为原字节。独立脚本不导入生产统计函数；它以 Fraction 重算统计量与有限样本判据。

## 结论

128 份完整世界档案（IID 64、OOD 64）及 640 个内部文件的哈希均通过。归档内全部 1,792 个 arm×law 价值向量可读；共有 56,097 个状态、392,679 行已保存模型输出、785,358 个精确价值条目。独立解码结果与 WORLD_AGGREGATES、RESULT 逐项一致。

| 域 | 固定 law | root paired mean | 负/零/正 root 世界 | 预冻结 Hoeffding 判据 |
|---|---|---:|---:|---|
| IID | independent | 0.0018968956870177558 | 6 / 47 / 11 | 未通过 |
| IID | learned | 0.0031985973887025416 | 6 / 47 / 11 | 未通过 |
| OOD | independent | 0.033837616204868776 | 3 / 49 / 12 | 未通过 |
| OOD | learned | 0.03328031411167133 | 3 / 49 / 12 | 未通过 |

所有四项均值为正，但四项主要终点均不能通过原先冻结的保守有限样本门。统计单位是完整世界，每个主要终点 n=64；56,097 个状态不得充当 IID 样本量。

独立检查的正式条件为 mean>0 且 n·mean² > 2R²·7·ln2_upper；ln2_upper 用 64 项正有理级数及严格尾界重建。每项 α=1/128，四项合计 union bound 为 1/32。显示的下界另核验向外的 60-bit dyadic 平方根和浮点舍入；决定不依赖显示精度。

full candidate 在任一 law、任一状态出现回退的世界为 IID 45/64、OOD 32/64。这个事件与 root 回退和平均收益检验不同。本审阅复算了事件计数，未重新计算次要 CP 置信区间，也未把它纳入主要覆盖率家族。

## 证据范围

完整性检查还包括七个冻结模型 gzip 的 SHA、十个固定源文件 SHA、保存 q 的有限性/合法 first-maximum 动作一致性、所有 arm/law 的精确 root 差、全状态正负计数、B×Q 描述性均值、原 entropy tape 的长度与哈希。检查没有重建 world，也没有把哈希解释为随机独立性证明。

实验是固定合成世界分布下、固定两条 law 的模型诊断，不是 Pocket4 在线交易收益或其 PRICE Brier 原生 NDU 目标的准入。旧 exact/gradient 参考臂与 repair 的设计目标、范数预算不同，相关均值仅作描述，不构成匹配预算的编辑对训练因果比较。

## 可复核文件

- verify_retained_results.py：仅标准库与 NumPy 的只读重算器。
- INDEPENDENT_RESULT_REVIEW.json：输入身份、计数、四个精确均值、判据及参考统计。
- EXECUTION_REVIEW.json：实际独立审阅执行回执，exit 0，约 3.90 秒。
- REVIEW_ATTEMPT_V1_SCHEMA_ERROR.json 与 verify_retained_results_v1_schema_error.py：保留首次审阅脚本的计数键名错误。它在读取归档后因 state_updates/passes 并非实际 JSON 字段而停止；修为 fresh_value_updates/fresh_value_passes 后再做只读审阅。原科学实验没有重跑，没有修改任何科学输出。

用完整原 Fresh128 保全包恢复对应目录后，可执行：

```sh
python -B verify_retained_results.py --root /path/to/wsp77_fresh128 --output /new/path/review.json
```

输出路径必须不存在。该命令只做已有数据审阅；不许可重新抽样、看结果改模型、改阈值或生产部署。
