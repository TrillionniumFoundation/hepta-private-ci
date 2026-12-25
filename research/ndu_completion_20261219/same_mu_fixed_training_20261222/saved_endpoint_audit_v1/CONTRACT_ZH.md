# sameμ 初末保存值：精确验收小核

## 范围与输入

本包只消费已保存、已由外层认证并解码为连续 little-endian bytes 的数组；不读文件，不创建 Owner，不解码 NPZ，不执行模型、AD、exp、log、LP 或候选选择。尚未运行任何本包案例或实际保存表。原训练 caller、sameμ16 实际结果及所有历史门保持不变。

正式 API 为 audit_saved_endpoints(payload, work=new_work(), synthetic=False, checkpoint=...)。默认固定 P1078、C512、η5、ε1/512。字段共九个：
- train_ids_before / train_ids_after：初末评分的 id，分别 1078×i64；
- constraint_ids：外层从原固定 cohort 认证的 512×i64；baseline_ids：context_baseline.npz 的 id；
- metrics_before / metrics_after：初末 1078×4 f64，列为 M、−Q、pixel、MAC/18000；
- baseline_metrics：context_baseline.npz 的 512×4 f64；
- macs_before / macs_after：初末原始 macs，分别 1078×f64。

外层必须绑定本次 H、完整 RESULT/MANIFEST、原源码和 runtime、初末 NPZ pins、原 C512 cohort、数据类型和原始数组形状；不能仅给任意九串 bytes 后宣称训练来源已认证。此小核对 ID 唯一性/范围、初末次序、C512 子集和 baseline 按真实 ID 从初表逐字复制进行独立校验。字节比较也保留 signed zero 的原身份。baseline NPZ 的 train_ids 应由外层一并核等初始 id。小核正常只解码 10780 个数值词和 3180 个 ID。

明确保留连续 F64 与理想/物理之间的界线：结果是对保存数值作精确有理数运算。它没有证明 Torch.exp 正确舍入，没有重建 q+，没有认证外部数据或真实 NDU。CE_of_saved_moments 是从保存正 M 定义的数学量；不能简称成另一次已认证 physical CE。

## 同 μ 顶点与 CE 比值

设 C512 按保存顺序为 i=1,…,512，d_i=f_i(new)−f_i(base)，
v_i(d)=(511/512)mean_C(d)+d_i/512。
固定 Wε 是这些顶点的凸包，因此 hε(d)=max_i v_i(d)。四列均用同一完整 512 行计算，每个顶点均保存；负质量列不增加等价于保存质量不下降。主目标另对全部1078行算均值，不能用它覆盖 C512 约束。

对于任意 μ，M0(μ)>0，令 r(μ)=M1(μ)/M0(μ)。若 μ=Σ_i a_i v_i，则 r(μ) 是 r(v_i) 的凸组合，权重为 a_i M0(v_i)/Σ_j a_j M0(v_j)。故 R=max_i r(v_i) 正好是整个 Wε 的最大比值；最坏 CE 差为 −log(R)/5，而不一定出现在最大 ΔM 的索引。由 log r≤r−1 和 log r≥1−1/r，
(1−R)/5 ≤ inf_μ [CE1(μ)−CE0(μ)] ≤ (1/R−1)/5。
此处用零新 log 的严格有理数包围。输出分别保存最大 ΔM 和最大比值的首个达到 ID，索引不可互换。

全部顶点 ΔM<0 等价于 Wε 每点的 CE 严格改善。非严格约束用≤0，零解或零增益不算严格改善。计算的是同 μ 差分，绝不是 inf CE1−inf CE0；两个端点分别取最坏再相减不能替代本算法。

## 原 MAC 与规范化列

四列训练合同中的 normalized MAC 是保存的普通 F64 除法结果。小核另外精确计算 raw macs 的同 μ 支持和
E_i=Δ(normalized MAC)_i−Δ(raw MAC)_i/18000，
并在每个顶点验证两者加残差的精确恒等式。不能用 normalized 恰零直接断言 raw MAC 非增。

固定反例采用两个相邻 F64 raw 值 9000+5·2^−39 与9000+6·2^−39。除18000后相对1/2的 ulp 偏移分别5120/1125和6144/1125，两者都在(4.5,5.5)，所以一次理想 RNE 均得到1/2+5·2^−53；raw 差仍严格正2^−39。这只是归一化边界的精确反例，不声称实际训练产生了它，也不把非线性库函数当正确舍入。

## 有限算术与费用

输入总128064 B；固定数组长度检查在遍历前完成。F64 word 用 exponent/mantissa 直接构造成 Fraction，拒绝非有限值；moment 必须严格正，原 MAC 在[0,18000]，其余各列按符号且绝对值≤2。正式域的每个数值都是分母整除2^1074的 dyadic。相加、固定512顶点权重、除1078/18000和正 moment 比值不会形成任意互素分母链。保守返回值分子/分母少于2300位，比较乘积少于4600位；实现仍独立守4096位 Fraction和8192位比较整数帽。

一次正式成功调用的注册计数精确为：
input_bytes128064；id_decodes3180；word_decodes10780；
fraction_attempted=returned37534；
comparisons4601；integer_attempted=returned9202；
encoded_values5647。
分别低于65536 /8192 /16384 /6000帽。对于synthetic的n,c，计数为96n+48c、2n+2c、10n、12n+48c+22、9c−7、2(9c−7)、11c+15。调用者必须将实际 Work 保存，拒绝与 callback 异常都保留首错、attempted/returned和位长，不回写成完成。

每个 F64 解码作为一个 word 事件计费，Fraction内部 gcd/临时整数不是该注册标量计数；不把以上数字称为完整 CPU 指令数。每次注册事件调用 checkpoint，由原有外层提供总截止。该纯小核不宣称有独立 H/内存/写盘所有者。返回最多6000个有理数对；若序列化，应由原有外层再设16 MiB结果帽并保存完整实际字节/失败，不把此建议冒充本核已执行的输出门。

## 十个事前有限案例

test_same_mu_saved_endpoints.py 的10个精确名称固定，6正常返回、4指定拒绝；OBSERVATIONS保留每次Work。前三个检验不同真实ID顺序、同μ与两最坏之差、P1078/C512不同目标；第4个核−Q符号，第5个核上述RNE碰撞，第6个用最小正subnormal得到精确比值2^1074；最后四个拒绝初末ID重排、改baseline、非有限word及指定callback异常。

六个正常案例的全部原判据和计数均写入测试，不依赖候选函数生成期望。合计候选工作（含四个指定失败）为10调用、6完成、4拒绝、2256输入B、60ID、112word、697 Fraction尝试/696返回、39比较、78整数尝试/返回、189编码值。测试中的辅助 Fraction断言另属于有限oracle工作；无完整1078表或模型运行。这里仅冻结源码，十例均尚未执行。

## 与当前 caller 的接合

只按固定 same_mu_support.py / same_mu_train.py 实际定义消费 initial_training.npz、final_training.npz、context_baseline.npz。未来来源绑定应同时核训练H闭合和完整inner manifest；不从已曝光外域选点、不补评任何历史未运行槽。此包不修改当前一次600步协议，也不以有限λcap或更新完成替代保存表的最终硬约束判定。实际数据pins及运行结果在本包中仍为null。
