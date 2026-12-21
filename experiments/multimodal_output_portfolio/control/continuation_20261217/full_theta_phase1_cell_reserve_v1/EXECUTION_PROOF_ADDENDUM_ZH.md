# 执行绑定与证明限定

## 1. 真正整数单元

严格正有限F32 raw词给正整数U_i=2^149 w_i，T=sum U_i，剩余quota N=11；五合法动作先各给1。

固定floor k及winner集合W的完整条件为：
11U_i-k_iT>=0；
(k_i+1)T-11U_i>=1；
11(U_i-U_j)-(k_i-k_j)T>=delta_ij，对每个winner i/loser j；
其中delta_ij=1当i>j，否则0。
同时要求U_i>=1、W基数=11-sum k、全部原合法动作和min1要求。完整整数kernel保留每一行、正/负结果及tie规则。

形式K是声明的F32-primal/F64-adjoint lift的切向量，包含反馈及状态依赖。fullstep保留原严格gap至少一半、弱行非负，则同一合法仿射线段上的三个lambda保留相应符号。这不是预测整数>=1，也不是非线性实际F32端点保证。原gap=0且方向增量<0时，任何正lambda仍违背弱行，不能用通用缩小修复。实际三端点逐个整数核验，公开partition与Hamilton单元分开。

## 2. 正确的legacy媒体导数

在固定叶mass单元内，质量导数是sum p_anchor d q。detach的仅为mass，媒体q仍包含完整head、连续feedback、flow和后续head路径。legacy quality图中的policy_w/b真为structurally_unused，需要物化完整零块并记录来源；不因未用而漏保存块。

连续/fine提议行保留路由项；global joint NDU目标源码不改。所有48个新原生F64梯度先完整保存，再按四保护块掩码形成方向；新K和2304收缩均对应同一basis。数学转置关系不代表不同F64执行顺序逐字相等，本包没有新增未计费的独立K/VJP功能测试。

## 3. signed reserve的充分条件与本次限度

b_i=kappa_i-Q_i(anchor)不截断。如果对某一个共同允许lambda，全部96行都有真余项R_i(lambda)>=-E_i(lambda)以及lambda(Ac)_i-b_i>=E_i(lambda)，则该点Q_i>=kappa_i。

量词是存在同一个lambda使所有96行成立；不是每行另选lambda，也不要求三个候选全可行。E随lambda改变时必须逐点核，不能用单一阈值替代。

本次只把lambda*=1/2作为提议目标：.5Ac+t>=b+E。E仅由既有数据及3个预定新媒体斜率构造，未证明上述未来一侧界。legacy context2用M0（旧概率下媒体项），不把routing/cross误记为纯媒体余项。其余21个非文字legacy行的E=0明确表示未估计。后验好残差不能反推邻域统一保证。因此真正原96门必须保留。

## 4. 有限LP与原单位核验

96质量行加全部guard，split变量97；旧fullstep/unbuffered zero-mask只留审计，新half/buffer冗余判断独立产生。c=0是elastic模型参考，因为guard RHS非正，t0取最大buffered缺口的上界；这不是共同质量可行点。

solver的small_matrix_value或optimal标签不能认证原矩阵。cleanup后的48个represented系数独立核exact L1、全部未舍入原单位guard及signed b、b+E。guard失败明确保留，不做radial repair。只有合法coefficients才进入固定三点真实菜单；proxy flag本身不短路它。

任意w>=0,sum w<=1,z>=0给弱下界
w·(b+E)+z·d-||.5A^T w+C^T z||_infty。
本child取z=0，合法但可能很弱。质量marginal的单位变换与归一化分开；不能把数值最优dual冒充未舍入原问题最优证书。
candidate upper仅在全部exact guard与t帽通过时使用，否则保留zero-anchor upper。原fullstep问题另报，不混为本次半步buffered问题。

## 5. 总半径与真实选择

每列仍服从已固定rho=(127-ceil(1024 sqrt(received exact anchor norm²)))/1024规则及headroom；L1保证名义组合界。F64形成误差和最终F32写入仍需实际逐字总距离验收，不能把新anchor当球心重置预算。

唯一方向、原三lambda、原96κ、文字等号、四保护块、domain/动作、H/S filter与tie排序保持。cell并非新增科学硬门，也不能凭代理通过忽略坏codec输出。只有完整三点cold与ROOT原件受理后才可能给共同θF。本包没有未来成功数、收益或可行性结论。
