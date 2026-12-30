# 零斜率连续切向：保存结果独立复核

原资格 151 项、0 项失败；标准库保存值审计 818 项断言、0 项未通过。
本审只读取已保存数值，以 Decimal、math 和标准库重新计算有限和、差值、观测阶及计数；没有新求积、特殊函数、模型、旧网格、BP、有限差分或拟合。原科学失败和本审发现分别保留。

## 1. 身份与数值范围

原结果 SHA256 `48862b0c94cb29260e2612238852009bbe9243316bbd34f657db5a8292ff4dbb`，112116 B。
冻结协议 SHA256 `3dd4c7adcc9d89c11554a2344fbfbcafbecc62897fde327114e9cae78c60631e`；本审脚本 `5a5c173891105b414ffe94803e6930a352549ffb95291ec65e5840ecf8bb2bc2`；本审 JSON `363de4e4df87cdfa76ceea01ebbb3fd71b0d42170adb2c68d8a88efd564a3b35`。
冻结源、证明文档及旧结果 gzip/原始 JSON 身份分别核对。151 项结构、唯一性和实际保存计数重新核对。本审没有将保存结果审计称为第二次数值资格。
新数值交叉门只比较同一连续解析式的 SciPy 与 mpmath 实现，以及原 Volterra 表达的固定点。它不是第二份数学证明、严格浮点包络或旧网格连续误差门。

## 2. 连续 b 导数的保存值

| 族 | M_b | JT_b | F1_b |
| --- | ---: | ---: | ---: |
| neutral | -0.556790904546318 | -0.5859408897971616 | -0.18495351473114835 |
| constant_negative | -0.6758129983183834 | -0.7412994609678903 | -0.16663385764449326 |

数值交叉的最大保存 scaled error 为 7.021229190743216e-17，位置 `/families/1/term_comparisons/1/M`；绝对差 7.021229190743216e-17，分母 1.0。

高精度对照从保存的 85 位十进制表示重读，在 Decimal 100 位工作精度下重算；没有重新计算 erfc 或积分。浮点字段一致性使用最多 4 ulp，80 位有限和的保存一致性允许量为 1e−76×max(1,项的绝对值和)，仅覆盖已显示高精度数的归约与显示差，不改变原科学门。

## 3. 原八网格的连续 b 误差

| 族 | 读出 | N32 | N64 | N128 | N256 |
| --- | --- | ---: | ---: | ---: | ---: |
| neutral | M | 0.00890103231899628 | 0.006297194645798452 | 0.0030167693710654066 | 0.0015076501053230308 |
| neutral | JT | 0.009273146716913658 | 0.002198149273060787 | 0.0012572082023055238 | 0.0006269710048061955 |
| neutral | F1 | 0.0009040614151701198 | 0.00014839587030822556 | 8.871996042085662e-05 | 4.303222017714048e-05 |
| constant_negative | M | 0.009314679943933852 | 0.007851151230967341 | 0.003700743177305938 | 0.0018497265588372897 |
| constant_negative | JT | 0.0150347245597819 | 0.003015627047160144 | 0.0017992075951362575 | 0.000896583969536472 |
| constant_negative | F1 | 0.0002722923880591144 | 0.0004895438939962416 | 0.00022746462153668828 | 0.00011519497066977417 |

上述量是原 Torch b 梯度对新连续数值参考的绝对差；原解析离散梯度的比较也逐条核对。所有观测阶仅为诊断，不以单次网格变化建立误差包络或均匀阶。新的连续 b 参照没有追写成原 779 项的执行内容。

## 4. 工作量与限制

实际保存计数：`{"oracle": {"evaluate_attempts": 7, "evaluate_completed": 2, "volterra_point_attempts": 11, "volterra_point_completed": 8, "scipy_quad_attempts": 24, "scipy_quad_completed": 24, "scipy_integrand_calls": 5544}, "qualification": {"mp_evaluate_attempts": 2, "mp_evaluate_completed": 2, "mp_quad_attempts": 16, "mp_quad_completed": 16, "mp_point_attempts": 8, "mp_point_completed": 8, "mp_integrand_calls": 28476, "old_grid_forward_calls": 0, "backward_calls": 0, "finite_difference_calls": 0, "fit_calls": 0}}`。
核对每个 SciPy neval 与 callback 实际记录、全部求积 trace 与总计数、拒绝前零科学工作以及逐段增量总和。调用和运行时间只核对其保存证据，未重新观察或重测历史执行。
保存费用：`{"wall_seconds_before_result_write": 3.257571468988317, "cpu_seconds_before_result_write": 3.22946639, "process_peak_RSS_bytes": 91385856, "phase_family_point_and_process_times_are_nested": true}`；阶段、族、点和进程时间相互嵌套，不能相加。
保存环境：`{"python": "3.14.4", "platform": "Linux-7.0.0-48-generic-x86_64-with-glibc2.43", "numpy": "2.3.5", "scipy": "1.16.3", "mpmath": "1.3.0", "device": "cpu", "scipy_dtype": "float64", "mpmath_working_dps_observed": 80, "torch_imported": false, "thread_environment": {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}}`。
本审没有求积节点原始值，因此不能从 callback 计数重建积分。数学来源、数值交叉、旧网格诊断和保存值审计的证据范围保持分开；不推出非零 b 全域 oracle、训练优势或相关随机网络的精确闭合。
