# 条件CE与初始混合CE：预先固定的保存结果聚合

本方案在真实bias实验开始前定义，原三seed、512输入、唯一候选和三项接受门不变。只对已保存严格条件CE区间作确定性聚合；模型、拟合、q+编译、叶奖励评分调用均为0。

对每seed分别使用均匀512输入分布和eta=5。给定输入j的完整生成值C_j=-(1/5)log E[exp(-5R)|j]。条件均值J_cond=mean C_j；初始混合值J_root=-(1/5)log mean exp(-5C_j)。给定prompt后的联合生成风险是C_j；J_root另将输入本身计入初始随机性。这两个合法目标必须分别命名。

固定输入分布时grad J_root=sum_j omega_j grad C_j，omega_j=exp(-5C_j)/sum_k exp(-5C_k)。它与共享参数下的均匀条件梯度一般不同。C_j内部仍须保留完整路径/概率律/费用导数；若初始输入分布随参数改变还需相应score项。

平均改善不足以推出root改善。原两输入C=(0,0)，新C=(-1/20,3/50)，均值增益1/200>0，但exp(1/4)+exp(-3/10)>2，root增益严格负。三阶Taylor加正四阶余项给出两指数和>2-1/20+61/800-91/48000>2，不依赖浮点近似。

对原保存160-bit向外区间C_j∈[L_j,U_j]，先向外计算exp(-5[L_j,U_j])，再精确整数求和、一次向外除512，最后同一固定ce核给出root区间。严禁直接平均CE后当作root。

由单调性与常数平移性，有min_j(C'_j-C_j)≤J'_root-J_root≤max_j(C'_j-C_j)。同时保存直接root差区间及其与逐输入差极值包围的交集；冲突则失败。Jensen给出J_root≤J_cond，原始区间均保留。

执行绑定producer实际H/child退出0及完整输出，读取48条TRACE流、INPUT_ORDER、三份SUMMARY/MODEL_ROLES及RESULT/DRIVER_RESULT，共57件。所读字节身份首末一致，三seed每卷32行/共1536行，逐输入重新聚合的conditional增益应与原保存值完全相同。每seed保存完整候选/原模型身份及所有root符号，不选择成功seed。

新增科学量恰3072个exp区间、6个root CE；其他整数核计数、读取、时间和IO独立记录。这些是训练后有限评价费用，不构成推理提速。使用原interval_math.py SHA d676ccf409997dc7ffd40c9490a79b242c38de478416eba20105a611b1fa017d，先核完整源码再import。

原accepted_for_retained_training_domain仍表示原三门。新增root_strict_increase与original_gates_and_root_strict_increase单独报告；未定号视为未通过严格root门，不回填原结论，不提出第二候选，不自动生产采用。全部512是已曝光训练输入，不是总体/USPS保证，也不扩展到一般NDU driver。

真实结果分析前，固定四个数学边界的七项资格：零常数、共同平移、逐输入差范围、条件平均正但root负。无RNG、模型或旧科学重放。

来源：main 8ff72549f6972c29fa4466e1b77be918ad353b83 的 experiments/multimodal_output_portfolio/native_joint_20261223/THEORY_ZH.md 第8节和FINITE_HORIZON_SPLIT_ZH.md。
