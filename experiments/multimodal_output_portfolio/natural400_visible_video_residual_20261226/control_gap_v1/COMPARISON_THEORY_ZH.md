# 固定已保存收益表的比较边界

本稿只说明有限已保存收益表与指定 law 下的数学条件。它不改变 GenV3、其费用、目标或路径概率，不重新调用 exp/log、score、C0 或生成器。源级辅助函数 `retained_dominance.py` 只对调用者给定且已准入的精确 Fraction 计算包围，不替调用者证明数据来源。

## 1. 同 law 的逐点支配

固定风险系数 η>0、context质量 w_i≥0，且总质量有限正。固定 context i 下的终止路径概率 μ_ih≥0，严格满足 Σ_h μ_ih=1。令静态净收益为 S_i，动态净收益为 X_ih；所有质量定义、target law和计费单位相同，费用已各计一次。

若每个正 w_iμ_ih 的点有 `S_i−d_max ≤ X_ih ≤ S_i−d_min`，则

`exp(η d_min) Σ_i w_i exp(−η S_i) ≤ Σ_ih w_i μ_ih exp(−η X_ih) ≤ exp(η d_max) Σ_i w_i exp(−η S_i)`。

因此 `d_min ≤ CE_static−CE_dynamic ≤ d_max`。推导只用 exp 的单调性与对数单调性。共同 context质量不必归一：其共同的 `−log(Σw)/η` 偏移会相消。conditional路径质量的归一却不能省略，否则每个context被另一个行质量重新加权。

若 `X_ih=S_i−δ_i` 且路径 law 已归一，动态 CE等于对 `S_i−δ_i` 的context CE。若所有 δ_i=δ，则严格平移 `CE_dynamic=CE_static−δ`。若δ随context变化，只能使用其最小/最大值作常数包围，不能把平均费用无条件从CE中直接减掉。

GenV3的fixed/router是确定性输出对：逐行payload相同，setup/copy费也逐行相同，但不同context的copy费并非都相等。逐行相减后只有同一个额外router费1/2000，所以适用严格平移。这个论证不需要重新生成或重算超越函数。

## 2. 随机硬目标与真正同信息条件

若G还依赖随机硬目标，需要共同目标条件律与合法耦合，使比较不等式对每个有正质量的 `(i,h,target)` 成立，或直接给出相应条件指数moment不等式。不能只看期望gross增加就宣称风险CE增加。不能允许一个策略的在线动作依赖另一个策略看不到的target、path标签、未来state或免费预计算输出。

同输出Direct支配较贵实现需要：相同observed信息、相同合法随机draw law、相同硬payload目标关系、相同共同费用、且Direct的实际额外费用更低。如果Direct要先运行同样的QVI才能得到决定，它没有免费获得状态；必须计那次真实工作。仅把重计算结果抄进缓存并称静态实现不构成公平对照。

GenV3旧兼容16tick例的条件很强且可由源码直接看出：tick结果根本不进入输出或repair选择。因此同可见输入的直接实现不需要那16tick。这个支配结论不能扩展到新 `state_prefix`，因为后者的实际末state进入head，所产payload一般不再相同。

## 3. 可见条件下的有成本动作门

令 `M_stop(o)=E[exp(−ηG_stop)|o]`、`M_continue(o)=E[exp(−ηG_continue)|o]`。这些必须是冻结的、只用合法训练数据校准的条件模型，或明确标注的理论toy law。继续额外费用c(o)≥0时，其条件CE优于停止当且仅当

`exp(η c(o)) M_continue(o) < M_stop(o)`。

相等时停止。共同沉没的controller费用可从这次局部两动作比较消去，但与从未支付controller的静态旁路比较时仍须计入。已知的某个真实target上哪一个payload好，不是上线可用的conditional moment。

这解释了收费选择器必须在一些可见情形中节省无用修复，或选择更高收益的不同修复，才能赚回自己的费用。当前16行全修意味着它在这份数据上没有节省，故被固定修复严格支配。不能用新的事后阈值把这次负结果改写成已成功的条件计算分配。

## 4. F64 law 与实数解释

保存π字、保存logπ字后取实数exp、以及对F64π使用 `math.fsum` 再归一化，定义的是不同的有限实数质量。原fulltree的3e−14 mass检查不是精确归一证明。本候选的sampler明确使用F64 fsum-normalized CDF、边界向右、最后正桶封口；它不声称这些有限字draw实现理想连续uniform分布。

若要将N2离线hard cache用于本在线prefix的严格CE比较，必须先固定共同的实际law解释，并只由保存的actor/kernel字构造它；不能直接将旧logword CE数值套到另一CDF law上。或者明确报告两law的差异/保守误差范围。`retained_dominance.py`要求conditional质量已精确归一，拒绝暗中修正。

## 5. 为什么这不是一般recursive NDU定理

层层C0的 `F(u)=(1+ρ)u+κu³=ν−A tanh²Z`、node entropic CE、根费用和state-dependent系数需要独立分析。外部CE的逐点支配不能自动替代不同内部评价器的比较。对于旧同child且x≥0、ρ/κ非负的特殊情形，`H(x,x)=F⁻¹(x)≤x`可以再给上界；它不意味着任意新state/newowner/有差异child都被同一个式子覆盖。

如果训练改变driver_raw，它改变的是QVI执行输入，不是直接修改BASE/SCALE/WEIGHT偏好常数；但由物理state得到的ρ/κ/A仍可能变化。应同时报告固定实际映射的估值与原参考state/系数下的共同评价器估值，或使用已单独发表的有限深度系数误差包围。硬CE门并不让不同NDU评价尺度自动相同。

## 6. 构造性通路与收益缺口

旧可选路径满足 `Y=R(observed,root_head)`，故改变其末state而保持其他输入不变不会改变Y。新路径满足 `Y=compose(observed,head(readout(S_terminal)))`；若两末state的一个learned feature不同，且相关head斜率非零、硬量化边界被跨越，则硬payload可以不同。这个条件说明源代码消除了“物理结果完全没被读”的结构障碍。

它没有证明两种所需state都可从当前owner的16tick达到，也没有证明改变方向朝向目标。即使相关feature变化非零，有限量化单元内也可能保持相同payload。新的实证门必须保留这些负情况，不得挑掉未改码、质量下降或费用盖过收益的context。
