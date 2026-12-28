# S1：原聚合上的增量成本语义回放 V2

## 实际结论

**8,052 条原记录全部按原顺序提交；94 个预定检查边界与原 full auditor 逐字段一致；12 组异常条件检查通过。** 唯一实际回放以完整持久 exit 0 结束。最终资格为 `AGGREGATE_METADATA_EQUIVALENT_ONLY`。

原 `COST_RECORDS` 7,575,598 字节保持完整摘要；程序实际读取原聚合两次，不打开逐 phase 原文件。九个原失败 phase 和原 `SCIENTIFIC_RESULT=INCOMPLETE` 保持原义。首次 V1 因首个逐 phase 文件当前不可得而 exit 1，仍作为失败保留。

本次无模型、Reader 或 native 调用。12 组异常条件使用单独人工成本元数据，不能登记为恢复的原科学材料。原摘要证明字节身份，不能单独认证数组声称的历史物理工作。

## 实现

十三份源码原字节公开于本目录，完整长度与 SHA 见 [PUBLIC_SOURCE_MAP.json](PUBLIC_SOURCE_MAP.json)。新 `AggregateRows` 持有整份已绑定原件及不可变行；每次提交绑定同一对象、原索引和行字节。聚合见证仅供 replay，live 提交仍要求新文件 fsync 后实际读回。失败保留 pending/broken，不能继续查询并把未知成本当零。

五份 wiring 源为静态接线候选，本次回放没有执行它们。原完整 schema、预算、56 单元分母和 unknown 规则保持。每次导出完整报告及冷入口全量检查仍有随前缀增长的成本；本次没有建立实际 wall-time speedup。

## 原结果与成本

[DERIVED_RESULTS.json](DERIVED_RESULTS.json) 是公开派生摘要，不是原执行记录。原结果 SHA 为 `8a0162502cca3a1a15cc0cd8e4cff8a3463555756a8da310af2f9119690a1680`；最终参考报告 SHA 为 `10aab48c1b49e103afc47c1c314c6df7d0f078eb6778165567dd53f8679ef7f6`。

stdlib 导入后的程序观测为 16.633583939 秒；外层从 supervisor started 到 terminal 为 16.974 秒。这些是同一次执行的嵌套区间，不相加。末端采样未包括最终结果写出与退出，外层持久终态另行核准。结果写出前清单记录 101 文件、23,542,885 字节；这不是物理写入量或峰值RSS测量。

逐 phase 原件当前可用性、cold owner 恢复、live fsync 接线及完整正式两代研究仍各自验收。原输入、GO、私有路径和运行原件留在受控宿主，不重公开已撤回原件。重新部署必须绑定自己的完整依赖和输入；本公开源集合不授予旧 GO，也不是可以直接复现原私有环境的完整包。
