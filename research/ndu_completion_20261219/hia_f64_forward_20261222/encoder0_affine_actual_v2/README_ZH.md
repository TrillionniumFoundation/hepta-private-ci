# Encoder.0 affine v2实际资格

实际H 1a2a87c6867-d253-1d547，整数0、完整持久已确认终态、stdout190 B/ stderr0 B及双EOF。原v1因历史MODEL_INPUTS来源字段误用而exit1的记录完整保留；v2只更正来源接线，全部算术和28项案例不变。

完整RESULT109970 B与OUTPUT_MANIFEST38251 B已Root全文核SHA。实际28项全部返回并通过，0未运行、0首错/清理错；源、输入、compiler首末相同。完整245件11586455 B仍保留ROG原结果根，本次核心摘要不声称已读取或上传全部原件，完整归档另行推进。

seed7103原序首行ID1059：21角色119864 B真实模型加1024 B输入，HIA32×128仿射输出256 B与独立Fraction参照逐字相同。实际image 01f1c51157ff814e95eca3cc13c80cd35fe8a9fdba7bb1e162924cb36b701742；完整输出SHA 644f460357fa47b02ed94695e559f008b0b010b13aec2383d958e6b3196af7f5。正常成功登记4096乘、4096累加、32 bias、完成标志1。

| case | 实际状态 | passed | 全部检查 |
|---|---|---|---|
| S01_add_opposite_zeros | returned | true | true |
| S02_add_negative_zeros | returned | true | true |
| S03_add_even_half | returned | true | true |
| S04_add_odd_half | returned | true | true |
| S05_add_min_subnormals | returned | true | true |
| S06_add_normal_boundary | returned | true | true |
| S07_add_cancellation | returned | true | true |
| S08_add_overflow | returned | true | true |
| S09_mul_negative_zero | returned | true | true |
| S10_mul_to_subnormal | returned | true | true |
| S11_mul_even_underflow | returned | true | true |
| S12_mul_odd_underflow | returned | true | true |
| S13_mul_overflow | returned | true | true |
| S14_mul_negative_underflow | returned | true | true |
| S15_refuse_nan | returned | true | true |
| S16_refuse_infinity | returned | true | true |
| M01_first_coordinate | returned | true | true |
| M02_first_mask_coordinate | returned | true | true |
| M03_last_coordinate | returned | true | true |
| M04_first_bias_plus_first_product | returned | true | true |
| A00_real_encoder0_row0 | returned | true | true |
| A01_short_input | returned | true | true |
| A02_short_output | returned | true | true |
| A03_short_workspace | returned | true | true |
| A04_nan_first_input | returned | true | true |
| A05_nan_last_weight | returned | true | true |
| A06_infinite_last_bias | returned | true | true |
| A07_finite_product_overflow | returned | true | true |

独立参照实际4105乘+4137加=8242操作，32968返回Fraction，最大1076 bit，原9000操作/40000Fraction/8192 bit预算保持。总数包括标量边界/真实坐标/负例参照，不能当作单次模型工作量。

7.475458564秒是程序至metadata后的stdout报告窗口，原28 case Native计时合计9637776 ns；真实仿射case自身记录3010444 ns。它们含义不同，不宣称总体训练或推理速度优势。原B1/B2/B3输出一致只说明本次固定链重复性，不能代替lowering_refinement。

lowering_refinement仍unsupported_not_executed；没有继承旧165810资格。本轮没有tanh、后层、Torch/BLAS位等价、完整四模态模型或生产adopt。条件循环证明见../encoder0_conditional_proof_v1/PROOF_ZH.md，其helper/ABI/内存前提明确保留。
