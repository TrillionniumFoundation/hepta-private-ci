# 原始 R3 参数域核验

原始 R3 的 147 个 Q 参数保持原 F64 数值；49 个 B 字与原 checkpoint 完全一致。全部 147 坐标通过以真正 parent 为中心的原 Fraction 盒，完整 196 维参数通过 R4。

本次只计算原始参数字身份和参数距离，没有计算 head、旧活跃比较、旧常量、B 行为信任条件、新目标动作表或任何候选。因此这个结果只证明参数域通过，不能替代行为或质量准入。

| 项目 | 显示近似值 |
|---|---:|
| B49_distance_squared | 0.0002623417947052458 |
| Q147_distance_squared | 0.01094104539052531 |
| full196_distance_squared | 0.01120338718523055 |
| maximum_abs_delta | 0.03421415712670897 |
| minimum_box_slack | 0.2956975777008154 |

实际 CPU 0.045932091 秒、wall 0.047511312 秒，结果文件自身 fsync/汇报成本除外；0 F32 转换、0 solver、0 模型/head/DP、0 新候选。完整精确 Fraction 值在 execution_v1/RESULT.json，逐坐标界在 COORDINATE_BOX_CHECKS.private.json。

本目录使用独立 key `wsp4f65-q147-original-r3-parameter-domain-20261221-v1`，未重放对偶后处理 key。原参数、合同与 R3 文件执行前后全部 SHA 一致。
