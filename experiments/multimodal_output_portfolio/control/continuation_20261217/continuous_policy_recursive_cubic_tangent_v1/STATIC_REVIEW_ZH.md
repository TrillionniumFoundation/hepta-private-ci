# 静态审阅记录

本件只审文本、原数据身份和数学式，未执行候选、AST、compile、import、solver、模型或 H 工作；ROOT 是唯一 science launcher 和 ref writer。

1. 已核新 LP 的 424 列顺序、原 232E/2112F 保留、56 组与 8 根乘 17 切点的 1088 行及 424 条 unit-upper。每个 root cut 的 RHS 是 -2bt^3；group cut RHS 为 0；t=0 保持递推输入 [0,1]。
2. 全部原 32 quality 行从真实叶的质量、chance 和 occupancy 映射重建，未加入 delta/gamma/A/tau 训练限制。flow 和叶概率总质量逐系数一致；quality 预条件对应原尺度回转对全部 424 列和目标值分别有理核验。
3. 每列 epsilon=max(-d,0) 只加到相应 -x_j>=-1 的非负 dual 乘子；修复后每列严格检查 d_new=d_old+epsilon>=0，完整 bound 增量等于 sum(epsilon)。旧 360 列 root-flow 修复未照搬。
4. 下界来自已正常完成 gap_link 的实际完整 8 件产物，先核 ROOT_NORMAL、manifest、源码/INPUT 及各 profile 的原区间。保留三个 profile 与三个实数候选；Hamilton16 reference 不纳入此类下界。所有 gap 取 [0,B-lower_endpoint]。
5. 一次固定 HiGHS-ds 最长4秒/maxiter10000/单线程。正常新 certificate 与 solver 状态分别记录；失败不把上一 bound 标为新 LP 成功。即便新对偶有效，只有较小才采用，旧 Jensen bound 始终保存。
6. 17/221184 是理想切线 LP 相对 variance-free occupancy 外包的网格误差，不是原 NDU gap，也不控制实际 dual 的次优误差。未证精确 primal/dual 相等，更未证原共享头全局最优。
7. 首次未冻结新源在执行端重建中丢失，未曾执行；重建源已明确使用新 SHA，旧 c19bad... 身份不再作为当前源。旧15输入仍按原SHA恢复；没有合成旧正常终态或重跑旧实验。源码先写入不可变Git并正常全文回读，随后冻结合同。
8. 当前只作静态准备。源码语法和 SciPy 实际运行行为未经作者执行验证；不把静态审阅当作 execution evidence。

数学同伴已独立只读验证切线恒等式、[0,1]域、两层误差传播和 unit-upper 修复。更完整的源码同伴检查如后续收到，另存记录，不追改冻结原件。
