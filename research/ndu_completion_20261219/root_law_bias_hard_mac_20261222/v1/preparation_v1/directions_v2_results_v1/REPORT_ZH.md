# 硬 MAC 约束 S2：完整方向原件交付

## 已实际完成的范围

本包保存唯一 S2 作业 H1a2a5c0a399-d253-17475 的全部 44 件输出原件。外层 MANIFEST 列 43 件、4,301,855 字节；加上该 MANIFEST 的 5,198 字节，共 4,307,053 字节。全部归档成员均作完整字节回读，三个 seed 的全部 24 个候选、包括 18 个代数未合格槽位，原文保留。

实际 H 已 exit 0，output_complete、output_durable、terminal_publication_confirmed 均为 true；stdout 为 88 字节、stderr 为 0，两流完整 EOF。父结果、子驱动与 worker 结果均通过，first_error/failure 为 null，父回收终态为 ECHILD。准确请求、digest、状态和输出见 [ACTUAL_H_PUBLIC.json](ACTUAL_H_PUBLIC.json)；这是字段白名单投影，完整私有 H envelope 未放入公开包。

S2 源发布身份为 51a910c11756cf1b14591741f038e12f1576f3ac，输入成本发布身份为 41a2a42a3351d0867abbfed56ddb4aefd7c68d09。原件中的 source/runtime 首末身份完全相同。原始完整父结果见 [PARENT_RESULT.json](originals/PARENT_RESULT.json)。

## 保存结果与负行

| Seed | 保存的 LP 分类 | 代数合格 k | 未合格 k | 端点评价 |
|---|---|---|---|---|
| 7103 | positive_reference_direction | 6 | 0, 1, 2, 3, 4, 5, 7 | 尚未执行 |
| 8207 | positive_reference_direction | 0, 3, 5, 7 | 1, 2, 4, 6 | 尚未执行 |
| 9301 | positive_reference_direction | 0 | 1, 2, 3, 4, 5, 6, 7 | 尚未执行 |

每个 seed 保留固定 k=0…7、t=2^-k 的八槽表，全部从同一个保存的 original_bias 出发。资格数为 1/4/1，总 6；每槽实际保存字值改变 64 个坐标。量化端点成功保证字段仍为 false。完整精确 primal/dual、参考梯度、成本方向、F64 字值、真实保存偏移、逐门结果和内向修正坐标均在原始 CERTIFICATE/CANDIDATE 中，汇总未重算这些代数。

18 个未合格槽位的失败门如下；“成本/像素”均指已保存的参考方向代数门，并非新端点测量。

| Seed | k | 保存的 false 门 |
|---|---|---|
| 7103 | 0, 3 | cost_nonincrease |
| 7103 | 1, 2, 5, 7 | cost_nonincrease, minus_pixel_nondecrease |
| 7103 | 4 | minus_pixel_nondecrease |
| 8207 | 1, 2 | minus_pixel_nondecrease |
| 8207 | 4, 6 | cost_nonincrease, minus_pixel_nondecrease |
| 9301 | 1, 2, 3, 4, 5, 7 | cost_nonincrease |
| 9301 | 6 | minus_pixel_nondecrease |

完整 24 行保存标记与各自原件身份见 [CANDIDATE_SUMMARY.json](CANDIDATE_SUMMARY.json)。上述聚合仅提取原 bool 字段，未重新计算梯度、LP、方向积或任何概率律。所有槽位 root_positive、quality_nondecrease 保存为 true；每个 seed 的完整精确 LP 值保留在原始 SEED 文件，未用显示舍入取代证书。

本次实际科学执行是三次 weak_quality_pixel_cost LP；strict_margin_LP_executed=false。三份最优值为正只说明已保存连续参考 LP 存在严格正根方向，不意味着 q+ 阶梯端点必改善。F64 保存字值必须另外满足四个线性门，因此不能把理想 LP 的可行性移植给全部 24 槽。后续 S3 仍须实际核验严格 root CE、质量非减、像素非增、参考 Armijo 和整数 q+ 期望路径 MAC 不增五门，并完整保存拒绝、未决和费用。此包没有 S3 端点结果，也不是 direction-publication receipt。

## 实际费用及包含关系

以下数值逐字段取自原始 DRIVER_RESULT、RESULT、PARENT_RESULT 或 CERTIFICATE，不是新计时复测。单位 ns；墙钟与 CPU 分列。

| 保存计时范围 | CPU ns | wall ns |
|---|---:|---:|
| S2 父入口至复核完成 | 400666984 | 10392053676 |
| 父端保存代数复核，已包含在上一行 | 221569973 | 221596309 |
| 子驱动入口至收尾检查完成 | 6947729791 | 9863381440 |
| 子 worker 方法入口至返回结果前，已包含在子驱动中 | 6866814404 | 9771645631 |
| 7103 LP，已包含在 worker 中 | 2580485312 | 3613431023 |
| 8207 LP，已包含在 worker 中 | 2419879460 | 3398153130 |
| 9301 LP，已包含在 worker 中 | 1830407628 | 2685523947 |

三个 LP 保存 pivot 数分别为 355、350、313。完整已登记工作计数为：

```json
{"LP_calls_attempted":3,"LP_calls_returned":3,"LP_pivots_completed":1018,"LP_pivots_reserved":1018,"NPY_member_read_attempts":0,"NPY_member_read_returned":0,"NPY_uncompressed_bytes_read":0,"NPZ_open_attempts":0,"NPZ_open_returned":0,"anchor_records_returned":0,"baseline_volumes_completed":0,"candidate_slots_formed":24,"gradient_calls_attempted":0,"gradient_calls_returned":0,"gradient_coordinate_terms_attempted":0,"gradient_coordinate_terms_returned":0,"input_bytes_read":328486,"input_file_read_attempts":6,"input_file_read_returned":6,"probability_anchor_roundings_attempted":0,"probability_anchor_roundings_returned":0,"saved_rows_yielded":0}
```

父端独立复核保存 3 份精确 primal/dual 证书、检查 24 槽，其 new_LP_solves、新模型和反向 API 均为 0。S2 worker 新成本梯度提取、新模型、新反向 API、新端点均为 0；这不改变上游参考梯度来自反向 API 的事实，不能据此宣称整个训练流程 BP-free。

[COST_SUMMARY.json](COST_SUMMARY.json) 保留父、子驱动、worker、各 LP 的原字段、计数、输出预留和费用边界。完整 IO attempt/reservation 明细仍在归档的 DRIVER_RESULT/RESULT/WORK_EVENTS 中。父 CPU 排除子进程；子驱动包含 worker；worker 包含三个 LP。上述嵌套计时不可相加。各字段明确排除终态 JSON 写入及 OS/H 清理的范围，不能补造完整端到端 CPU；此处也没有任何单次推理延迟或物理 MAC 优势测量。

## 完整归档、分片与发布

FULL_ORIGINALS.tar.xz 为 1441560 字节，SHA256 为 1b495c1ee6e602224f5c24fd252d769c0e2c152eea9e1a7c59181030993ddd52。它包含 S2 全部 44 件原件，包括三份完整 LP_PIVOTS 压缩流、WORK_EVENTS、父子结果、原始清单和全部候选；不包含上游 S1 的训练数组。归档成员清单及完整比较结果见 [ARCHIVE_MEMBERS.json](ARCHIVE_MEMBERS.json)。

公开传输使用 8 片，标准片长固定为 196,608 字节，最后一片按实际剩余长度；顺序从 0 开始。按 PARTS_MANIFEST.json 的 sequence 升序直接拼接，无分隔符，须核每片长度/SHA256/Git blob，以及重组总长和全档 SHA。完整重组字节已经与本地全档比较相等。Git 发布只需 parts 和公开文本，完整 tar.xz 本地留存，无需重复发布同一档案。

[READBACK.json](READBACK.json) 记录 44 成员、公开核心逐字节复制、全部分片重组以及原输入首末不变。公开 MANIFEST 列出文件 SHA256/Git blob；MANIFEST 自身与 PATCH_GROUPS 的身份由本次实际包装 H 输出另行给出，避免自引用。PATCH_GROUPS 每组新增文本行小于 500，二进制分片单独列组，二进制字节并未被当作免费工作。

本包装仅执行文件读取、JSON 已保存字段提取、完整性散列、归档压缩和字节比较，未导入研究模块、重求 LP/成本或调用模型/端点。包装本身实测费用另见 PACKAGING_COST.json，与原 S2 费用分开；其 scope 同样明确排除最终元数据写入与 H 收尾。全部私有 envelope 原件保持在私有位置，公开仅含上述白名单投影。
