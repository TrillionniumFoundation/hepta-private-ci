# robust96 端点误差分解：独立全文静态审阅

## 结论与实际范围

对原七件材料、其绑定的十六个实现文件及 revision_02 六件全文审阅后，未发现修订稿中的确定数学阻断。此结论是固定来源下的代数、区间包含与接口语义审阅；没有执行模型、AD、LP、exp/log、保存数组诊断、资格或 H 进程。没有读取本次端点的实际 TRACE/CE_TRACE/NPZ，也没有据此确认新候选的实际收益或全局最优。

本轮共读取 29 个独立路径、150449 字节；初次与末次完整文本、字节数及工具返回 SHA256 全部相同。原七件 39668 字节，十六个实现 88031 字节，修订六件 22750 字节。逐文件绝对路径、SHA、大小和两次版本见 READ_IDENTITIES.json。读取是逐文件快照，不能称整个目录的原子快照。

审阅对象原根为 /home/qian-qi/.cache/ndu-e96-robust-endpoint-error-decomposition-282018167c22-v1。原 SOURCE_MANIFEST.json 为 842 B / bf472196e244fc89e129b54c6d7cf164a59f8b115b35af5139dd1ecb8fa83e79；revision_02/SOURCE_MANIFEST.json 为 726 B / 04f9d70b1d93cd35cd3b35d5752d971eea2902227b1b366dad43a5fe22b370f2。

## 1. 已明确修正的表述

原稿两句把“取得有量级的最差 CE 界”说成必须新增 log，范围过强。revision_02 正确保留：若固定同权重顶点比值有正上界 \(r_U\)，则 \(G_{\rm worst}\ge-\log(r_U)/5\ge(1-r_U)/5\)。最后一个下界已有数值单位，只需有理运算；当 \(r_U<1\) 时严格为正。直接求原 log 比值或更紧的 log 包含，才需相应新增费用。

同修订把“正 moment 区间”明确为 \(0<L_0\le U_0,\ 0<L_1\le U_1\)。实际 moment 为正不足以保证保存区间除法合法，必须核保存下端。这个要求与 root_acceptance.actual_moment 的 result.lo > 0 门一致。

已对 REVISION.patch 作纯字符串逐 hunk 重建：两篇正文、三处 hunk、增加三行/删除三行，结果与完整新正文逐字相同；式 (1)–(20) 未改。原七件保留。本审阅接受的是包含这三处修正的 revision_02；没有把原过强表述记成已正确。

## 2. 实际字值与保存参考斜率

robust_word_slot 先把原、新 binary64 字解为精确有理数；实际 \(s=\operatorname{value}(b_{\rm new})-\operatorname{value}(b)\) 不是一次 F64 减法的返回值。零方向保持原字，包括负零；其余按精确 \(b+u\) 一次 RN-even，越盒时最多一次向原字内移，再核实际盒和全部 2048 行。文中 \(u=rt_kz,\ e=s-u,\ p=g\cdot s\) 与此一致。

式 (2) 的 \(p-g\cdot u=g\cdot e\) 及式 (3)、(4) 的参考系数/参考 Taylor 余项/两端 bridge 分解均为正确恒等式。它们不要求机器 q+ 映射可微；光滑性只属于另行指定的参考 \(f\)。两端数据只能识别总残差，不能把保存 AD 系数自动视为精确 \(Df(b)\)，也不能把所有剩余项叫作曲率。基线 bridge 已知不能控制其增量。

e96_staged_decision 与 e96_saved_reference 独立解析同一完整 \(p\) 和 \(p/4\)，检查正性和精确相等；实际 Armijo 使用保存字值预测，不把理想方向斜率或某个逐输入参考和代入。此审阅不重算 p，不重新核 2048 行实际产品或资格结果。

## 3. moment、CE 和区间相关性

式 (5)、(6) 正确：\(y=M_1/M_0-1>-1\)，\(\Delta J-p=-y/5-p+[y-\log(1+y)]/5\)。后一项非负，只隔离 moment 到 root CE 的最终变换；叶 reward 指数、参数到叶值以及参考错配均没有被这个非负项消除。

保存正下端时 \(Y=[L_1/U_0-1,U_1/L_0-1]\) 包含真实 y，故 \(E_M\in-Y/5-p\) 和 \(K_{\log}\in G+Y/5\) 有效。G 与 Y 相关会使区间宽，不能因此删端点；相交非负半轴后若为空，应报告不一致。对 \(Y\subset[-a,a],0\le a<1\)，积分界 \(0\le K_{\log}\le a^2/[10(1-a)]\) 正确；不是模型 Hessian 界。

staged_root 保留每行 fresh pair cache、baseline 后 candidate、原 interval_score 与 actual_moment 的顺序，按 512 行原顺序累加 moment 后 over(512)，最后 root CE；mean conditional CE 是另一量。正文没有用平均 conditional CE 替代 root。重新求 ce() 会产生新的 log 工作；仅核已保存区间之间的有理一致性不等于重演 ce()。

cheap 拒绝时 moment、实际 CE gain 与两个昂贵门仍为 None/not_evaluated。不能由参考预测、cheap 通过或其他候选的 CE 填补这些未计算值。

## 4. law/payoff、TV 与评分舍入

式 (9) 的两种 law/payoff 分解和式 (10) 的 Pstar/q+ 分解正确；交互项不得重复归因，改变分解顺序会改变归因。Pstar 是返回 F64 权重的精确归一和乘积，不能称为理想实数网络分布。只在叶 payoff 固定时，跨度乘 TV 控制概率移动项。

已全文核 endpoint_metrics.output_mass：输出键是 token、完整 image F64 字节和注册路径费用。因此 output_bytes_qplus_TV 对极小图像字变化也可能很敏感，不能当作像素误差或接受阈值。式 (11) 的固定 reward CE-TV 界由两个 moment 的共同正下界得到，方向正确；同一固定 context 混合不再乘 512。文中未把这条界用于不同 reward 而省略 payoff 变化。

row_metrics 的实际 reward 是原 F64 quality 减 F64 fee 与整数叶费用的 F64 乘积。以 \(\tau=\operatorname{value}(\mathrm{float}(5e-6))\) 定义逐叶残差后，式 (16) 精确成立。它不吸收图像生成、pixel 评分或其他浮点图差异，也不能把 reward 均值差直接称作 CE 差。

## 5. pixel、注册路径 MAC 和整数阈值

已全文核 endpoint_row、row_ops、endpoint_metrics.paired、hard_mac_actual 以及 exact_law。公式使用的前提包括两端完整上游概率字/counts、h/初始图像与叶标签/费用/索引不变；I 后的文本精炼不改变图像，每个 I 与对应 IT 图像字一致。actor2 和 pit 的条件总 count 为 Q，因此 I/IT 的 pixel law 项抵消，得到式 (12)。quality/correctness 随 token 变，不具有相同消去。

hard_mac_actual 要求实际上游 count 相同、使用过动作掩码正确，并将完整 320 叶均值差与 \(3200\sum c_{p0}c_{a0,I}\Delta c_{a2,T}/Q^3\) 相等核对。式 (13) 适用于这里的固定路径成本合同，不仅依赖“权重冻结”。

positive_midpoint 用返回 F64 的整数比、公共二次幂和整数累积实现 reserve-one midpoint；exact_law 的 Pstar 则来自精确 Fraction 归一。因此式 (14)、(15) 比较的是同一保存权重的实际精确归一，不暗中把 F64 CDF 当成精确概率。合法 actor2 至多两个正支持，单端界 \(3/(2Q)\) 与两端界 \((9600/Q)\sum_iw_i\) 成立，单支持精确。该界不需要两端处于同一阈值格。

这项 MAC 是 q+ 路径律下的注册 Linear MAC 期望，不是评价器两端枚举的实际 forward MAC，也不是 GPU 延迟。normalized−raw、normalized−保存参考预测、实际整数分配−normalized 应分开；后两者之和不能未经 bridge 证明就称为纯曲率或纯量化误差。

## 6. context 风险与固定 epsilon

式 (17) 的方向为 \(D_{\rm KL}(u\|w)\)，其中 \(w_x=u_xM_x/\bar M\)；由 log(u/w) 直接展开即得 mean conditional CE−root CE。差分仍为 \(\Delta J=\overline{\Delta C}-\Delta\Pi\)。其他候选的风险抵消百分比或对偶预算百分比不能移用，更不能相乘形成新收益结论。

污染集合固定为 \((511/512)u+(1/512)\Delta_{512}\)，不是任意 TV 球。对完整 signed harm 向量，式 (18) 是线性支持函数的精确值；必须覆盖全部 512 输入及全部并列最大项，不能只检查旧最坏输入。

式 (19) 两端使用同一 context 权重。一般污染混合的 moment 比是按正 baseline moment 重新加权的顶点比凸组合，极值在 512 顶点。因此不能分别最大化候选和最小化基线后称为同权重配对值。

式 (20) 的严格符号门有效：各顶点 moment 差上端全负足以证明 worst gain 严格正；存在某顶点下端非负则排除“全部顶点严格改善”；其余是未决。比值下界仍须正 baseline 保存下端。revision_02 的 \((1-r_U)/5\) 保守数值下界可零新增 log，不能把它写成精确 worst gain。

## 7. 五门、失败与后处理边界

原五门保持 root gain 下端严格正、quality 均值非减、pixel/MAC 均值非增以及实际 p/4 Armijo。gain 上端不正排除严格改善，跨零只是未证明；Armijo 跨阈值也不能一律称真实失败。通过只给当前存储步的界，不给邻域或全策略类的统一误差界。

五门是内层科学谓词。实际接受还需要父子来源、全行证据、两角色恢复、runtime、owner、完整输出及实际 H 终态闭合。正文明确保留外层失败，不会用 inner accepted 覆盖 H1；本轮没有消费未来端点 H 或数值结果。

word 拒绝/未决、未启动、cheap 拒绝、CE 拒绝、首次接受后的 not_run 和 incomplete 保持不同。零启动或部分计算不能算全候选拒绝；八点全拒不证明不存在方向。固定 epsilon 是后处理分类，不偷偷增加或替换原五门，不用 USPS 调参或重新选择半径。

## 8. 后处理实现仍须单独核验的事项

SAVED_DIAGNOSTICS 声明的遍历尺寸不是算术或 I/O 已闭合预算。未来程序必须另行固定原件 manifest、完整 512 ID 顺序、两端 payload/role 绑定、gzip/NPY/行长/整数位帽、返回费用和中断保存；不能用本文的静态正确性代替其准入。

原 pair exp cache 未作为逐叶 exp 表持久化，两端 moment 不足以识别反事实 law/payoff CE。若以后新算这些反事实，必须登记 exp/log；不能称恢复旧 TRACE，也不能借新数组补原缺失证据。

来源表中的旧数组实现本轮只读其代码；未重算任何实际恒等式、数值比例、归一化 MAC、robust 顶点或新候选收益。未证明一般含 Z 的递归 NDU、共享参数全局最优、四模态训练闭合或未曝光泛化。

## 9. 交付身份

修订正文 ERROR_DECOMPOSITION_ZH.md：10507 B / 6d32ce4bec8199b39c84ae89b65d7a9fd002029f0fbb0e43dc6bf221ae283f7d。
修订接口 SAVED_DIAGNOSTICS_ZH.md：7332 B / b201917442106d4502f5fb43212f89c6eb958318ff25eeb8fa1017ec7fab5c74。
修订差分 REVISION.patch：2439 B / fbb062354203805ee2a0a217961208aeb0719e1ed955b2a25f9c6c527a251e31。
本报告只记录独立静态审阅；没有修改任何作者原件，也没有新增执行或发布。
