# Matched recovery v2

这是环境 reconnect 后重建的、尚未执行真实模型的匹配对照。之前未发布的32文件准备包丢失，其manifest/protocol SHA保留在RECOVERY_PROVENANCE；不声称本目录重现旧文件字节或旧资格回执。原真实Diagnosis源码/数据身份来自已逐SHA核验的Git提交67da91a0，旧真实结果没有重跑。

## 相同科学条件

三个固定US1 seed1001源；每源200行共同F32 hidden/logits无损提升F64。full320与row32两个参数域分别比较同一个J(D)=||HD^T-T||²/(2n)。T只从原repair logits与标签构造margin3目标；row保留其他列常数。bias/encoder固定。直接解无模型BP；Adam仅对共同二次式的D做autograd，共1024步、lr=.01R、固定默认动量参数，过程轨迹不可选。

所有四候选共享R，源物理cap²=||W0||²/40000。R由source cap的F32舍入内缩和repair-only active bound取min。R<=min(||N_all||,||N_row||)/(2||G||F)排除球内驻点，因此直接凸球最优解在共同球面。DG=N要求||D||>=||N||/||G||F>=2R。乘子区间是[||N||/R-||G||F,||N||/R]，mu>0；直接解至多96次二分，最终连续范数严格在[R(1-2^-34),R]内。N=0/零cap独立退化处理。

F32写入实际误差逐坐标Fraction计算：q_i=2^-23(|w_i|+Rb_lower)+2^-149仅用于本域|D_i|<=R<=Rb_lower。原有效更新必须<=精确cap²；两方法存储范数差界eD+eA+2R2^-34必须<=R/4096。报告实际范数区间及exact_equal，绝不称字节精确同norm。失败保留并取消比较资格，不再扫R或阻尼。v2用精确有理乘积实现原书面容差，避免多一次F64乘法圆整；不放宽域。

对任何mu>0、Q，精确G半正定，LB=J(Q)+mu(||Q||²-R²)/2-||QG-N+muQ||²/(2mu)是球内全局下界。它不要求数值迭代收敛。直接gap必须<=2^-32 max(1,C)。F32模型如略超连续R，只能使用精确物理cap²下界；不能使用连续球的可行性偷换。

## 公平验证与暴露范围

每family只有source/final两个逻辑槽，总24槽；相同序列化状态缓存仅减少实际调用数，不增加候选。共同门用精确confusion计数：BA严格增加、每类召回损失<=2pp、数值资格通过，平局选source。所有12个选择封存后，才固定重放source+4final的官方测试。测试早已暴露，这只是重复审计，不是新独立泛化证据；官方training pool也无法证明作者全未用的平衡holdout。封存后无新拟合。

## 执行、成本与失败

runtime先固定1CPU/1Torch/1BLAS线程及实际版本、源码/输入SHA，再执行32次小型Torch参考资格。失败时0真实更新。科学CPU500/550秒、alarm540秒、wrapper565秒、正式profile600秒；外层H1800秒只容纳原云管理链，不放宽science。每次Adam更新intent/complete持久记录；逐候选保存参数/范数/目标/下界，部分失败不可冒充完成。

共同成本包括输入、原模型capture、充分统计、资格和source验证；方法自己的拟合、序列化、精确审计和candidate验证分列。Adam callback fsync时间包括在实际总成本且另记。报告joint、standalone(common+own)、明确标注common/4摊销三种口径。旧丢失资格只作为历史报告640小NumPy更新/0.258312559 CPU秒；本重建资格另有ANALYTIC_QUALIFICATION的真实新回执（320更新）。不把过去24000真实更新算作本轮。

本目录独立于生产服务和私有Hepta样本。新鲜Pocket数据仍受服务/终态证据阻碍，不能用本公开MLP实验替代Hepta状态/Reset/Belief/NDU收益验证。
