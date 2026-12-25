# 15 个手算有限案例（尚未执行）
全部只调用已冻结小核与薄 header 分类，无原模型、实际 NPZ/gzip、AD、LP、exp 或 log。
所有矩数用 GRID=2^160 的已声明区间；oracle 来自有理式或基本积分界，不调用新的非线性数值算法。
| 名称 | 固定结论 |
|---|---|
| identity | M1=M0、G=0 时 K=0，E_M=-1/16 |
| half_moment | M1=M0/2，保存 G 取由 1/2<=log 2<=1 导出的区间；K 在 [0,1/20]、E_M=3/80 |
| hard_uniform_pass_vertex_fail | h=[1,-1/256×511]；均值负但 support=767/67108864>0 |
| zero_hard_missing_CE | 三硬 support 精确为零通过；根 not_evaluated，四条件 null |
| uniform_root_pass_vertex_fail | M0=1，M1=[2,255/256×511]；uniform 减小但最大 ratio=67109631/67108864>1 |
| root_interval_unresolved | M1=[GRID-1,GRID+1]，根跨零而非严格通过 |
| paired_quantization | upstream w0=1，真实差1600-3200/Q、归一化差1600、余项-3200/Q |
| paired_nonunit_weight_mass | count 不变、精确归一化不同；真实差0、归一化差2400/(Q+1)，160位外包宽度1/GRID |
| finite_word_boundaries | -0、最小正 subnormal、最大有限数精确整数比；不做 F64 运算 |
| CE_join | 物理 CE=null 仍可正确 join 独立 CE payload |
| CE_payload_mismatch | 对应 reward SHA 不同，指定 ValueError 拒绝 |
| missing_CE | 已声明 evaluated 但 CE 行缺失，指定 ValueError 拒绝 |
| returned_fraction_bit_boundary | 两个合法 8193位数相乘，16385位结果拒绝；3 attempted/2 returned |
| closed_original_failure | 显式 synthetic 原外层失败只分类、不升级、不执行数学 |
| dedicated_callback | 真实 deadline 先检查，只有 PlannedStop 可被认作指定回调拒绝 |
15 个结果必须全部保存；非预期错误停止并保留其余 not_run，实际 entry 不自动继续。save/checkpoint 的后错不得覆盖原不匹配首错。
本有限集不重新测试全 21-role 原模型、原数组或实际端点；这些仍须真实 original_H 与保存 parent 的完整来源关系。
原完整 Step/cheap/word 行的测试来自已执行原五门链；新资格仅说明这15个合成边界，不扩大为所有数据或鲁棒改善已证明。
