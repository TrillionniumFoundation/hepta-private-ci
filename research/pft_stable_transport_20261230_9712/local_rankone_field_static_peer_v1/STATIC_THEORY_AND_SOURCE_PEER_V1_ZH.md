# 可分离局部秩一场：独立静态审阅

## 结论及准确阅读范围

完整阅读理论10节（9797 B，blob `874c9319c981b7ab5c08338d9e0dbc880de88a7a`，SHA256 `3cb80631f49314fd56711004e45711aee2fcc1329910e699dd6ab5b9e74b1421`）、JS源188行（9211 B，blob `1b33aa4eced30a18b221ed9c5c714bf91178a7f3`，SHA256 `ca166b348e160d9bd35cc1d028d7322fae83afdeba92264fcea916327252922f`）、协议、几何记录与实际中文报告。固定42159 B输入只作JSON/schema/来源/形状观察，没有F32数值解码或重新计算距离/秩一解。

未发现局部最小范数、凸投影、分离支持或固定构造数学错误。两处文字应补正：§5显式T>0、U绝对连续且V∈L²；最大位长904/上限32768只描述bound()检查点，不能扩称所有BigInt临时数。Root已接受，会保留原source/input/actual JSON，不重跑。

本审阅没有执行JS构造、11个controls、4608次RNE、gate、模型或求解器；没有读取候选binary或将原报告当新独立实测。完整actual816762 B JSON的读取调用在dispatch前中止，故未把其全文数值记作本次已核。报告中的实际数字只归于已读原作者报告。

## 1. 支持分离与唯一性

令D_ij=||c_i-c_j||²>0，R_i≤D_ij/16和R_j≤D_ij/16，因此√R_i+√R_j≤√D_ij/2<√D_ij。闭球严格不交，其任意确定Q映射的原像也不交。整数条件D>R_i+R_j且(D-R_i-R_j)²>4R_iR_j与严格球分离等价；Ri=0仍成立，正半径是原记录的额外观察。

Ri≤floor(di/4)给新球包含于旧球。任何原并集外的合法固定hidden仍取父路由；非法hidden按同一fallback处理。不能由集合包含推出新patch的域内logits、语义或总体保持。constructor本身不执行几何验证：几何记录和旧门身份由外部冻结绑定，不能把其4608词构造叫作新的gate资格或完整typed field body。

对h≠0，U*=δhᵀ/(hᵀh)。任意可行U=U*+N且Nh=0，内积< U*,N >=δᵀNh/(hᵀh)=0，故E(U)=||δ||²/(2||h||²)+||N||²/2，唯一性成立。一般δ=0时rank为0，因此“秩一”应读为秩至多1；不影响公式。SPD列metric的G逆公式也正确。

互不相交常值patch类中，正权目标分离为独立严格凸问题。若某ai=0或允许任意可测场，不能沿用同一唯一性。积分解释还需已知μ(Ai)>0；几何非空并不证明正概率。共享精确可行U作为比较点给归一化权重下Jlocal≤||U||²/2，前提和扩大函数类的成本范围已经说明，不是相同模型大小的胜负结论。

## 2. 水位投影的完整论证

编辑target必须在三行内，outside非空且其完整父分数最大M已知。固定z=b_t后，其他行约束b_j≤z-γ，各自欧氏投影唯一为min(a_j,z-γ)。剩下
f(z)=(z-a_t)²/2+Σ(β_j-z)_+²/2，β_j=a_j+γ。
f'连续严格递增，f'(z)=z-a_t-Σ(β_j-z)_+，故唯一根z0。根至少a_t。

按β降序加入仍高于当前均值的阈值：加入β后新均值位于旧均值与β之间，所以已加入阈值仍不低于新均值；下一阈值不再大于均值时，剩余阈值都不活跃，均值恰满足f'=0。相等项加入或不加入不改变均值或最终b。凸函数在z≥M+γ上的唯一最优是max(z0,M+γ)。该构造不需要扫选目标/调margin，也没有在本次实际源码中运行。

若M来自不同版本/近似机器图，则这个理想投影不自动保证真实机器margin。h=0需另列：只能实现δ=0，而一般所需分数投影不可达；正文沿用命题2的h≠0前提。

## 3. 编辑路径与支持内条件界

T>0且U绝对连续、V=dot U∈L²时，Cauchy–Schwarz给积分能量≥||U_T||²/(2T)，等号仅常V（a.e.）。再对终点用上述唯一投影，得到原线性路径/能量。采用拉格朗日目标减λᵀ(U_T h-δ)的约定，V=λhᵀ和λ=δ/(T||h||²)符号正确。它是固定已知线性边界问题，不证明一般随机FBSDE可辨识性。

每坐标两次量化误差之差至多1，故合法h∈Ai有65536||h-hi||≤√Ri+√128。对完整固定head任意target-competitor行差用Cauchy–Schwarz，得到m_i-L_i(√Ri+√128)/65536。L_i须包括全部50303竞争词；原型等式和正半径本身没有整域单位margin保证。递归EOS结论仍须每个实际前缀的真实hidden及分数满足前提。

## 4. 原源码的逐式接线

F32 decoder先拒绝E=255，按单位2^-149提升normal/subnormal，再恢复符号；F32精确零提升后无符号。δ十六进制字符串被直接解释为有理数，没有先转F64。固定input schema、12×3×128形状、1536个hidden词、384个父行词及12×3的δ维数均在入口检查。具体真实来源SHA、teacher标签、旧几何等由Root外层固定input pin负责；这不是通用不可信消息API，也不自证父checkpoint来源。

每Cell先算h²和δ²；每坐标构造u=δ_r h_k/s，然后对P_rk+u这一绝对有理数执行一次RNE。正常/次正规分支、ties-to-even进位、精确零+0、非零负下溢-0、overflow阈值2^128-2^103（等号到无穷）正确。candidate overflow由独立midpoint入口拒绝；控制用inf的原u32值，不把它解码成有限candidate。

midpoint检查独立比较2|x|与相邻F32值之和，等号按输出尾位偶数归属；0只需上界，最大有限数采用单独overflow中点。它与RNE的商余算法不同，但共享已明示F32值解码，并不是另一套完整模型验证。

代码先累计精确u·h并核36个δ等式，再核各Cell Σu²=||δ||²/s，最终能量除2。存储残差是Σ(stored-(P+u))h，正好等于stored增量对δ的残差；triangle是逐项绝对和。stored energy以stored-P计算。不可行stored energy小于精确最优并不形成可行负gap，原报告的限制正确。

完整输出保存u的精确分数、绝对F32词、行残差/triangle、每Cell能量和计数；没有把新12patch伪装成原W1。失败trace含已尝试操作及已完成cells，不承诺保留当前未完成Cell的全部局部数组；诸checks计数在入口增加，失败时不能单凭计数当作已通过，正常return则所有相关need已完成。

## 5. 位宽和工作量口径

F()在检查点对其待化简分子/分母调用bound，cmp()对形成后的差调用bound；这些检查点上限32768并记录maximum_integer_bits。它们不是所有内部临时值：

- 两个已准入32768-bit有理操作数的交叉乘积可到65536 bits，和/差可到65537 bits，形成后才被F/bound拒绝或接受。
- cmp的两项可先很大再抵消；只记录差不能记录两项峰值。
- RNE有移位、threshold乘法、商余、2r等未调用bound的临时量；合法有限正常分支的指数已被前面分支限制，但不能直接沿用检查点峰值作为这些量的实测峰值。

因此904只应称已执行bound检查点的最大观测值；32768是相应准入门。约65537 bits可作为这些有理交叉乘积的保守符号临时界，不能称本次实际达到该大小。arithmetic/comparisons/fraction_reductions合计的300000 cap是明确的高层账本；未逐一计入所有原始BigInt、F32 decode和RNE primitive。gcd divisions另外计数；有限位长与有限调用使其有有限理论界，但该cap不是CPU或单步成本证明。

Date.now425ms及202130高层操作、4372875 gcd divisions等由原中文实际报告给出，本审阅不重测。CPU/RSS/V8版本仍未知；序列化、SHA、Git和输入取得不在该观察区间内。

## 6. 已有结果和剩余验证边界

完整输入元数据与协议给定身份相同：42159 B / SHA256729a295967f9f455f9bcaa18bf362b9e8e9ae8aac905f7bcdc0a90c65ad3a82a；来源指向原AFFINE/capsule/teacher segment/parent selected rows。没有复读旧NPZ、checkpoint或重构缺失模型数据。

原报告记录36等式、12能量、4608中点和11controls通过；candidate18432B / SHA25665e92cc316ce7fc280913d4c924b98d0ccf939f6f017b5f7185d8d4a6640f10d。这里保留作者结果的归属，不将本次静态审阅写作重新执行或独立逐词验收。

新基础payload为18432+6144+96=24672B；还不是包含来源、typed owner、lease和kernel的完整部署物。原门为所有球选择同一W1，新的12patch必须返回或绑定命中Cell索引；不能只保留布尔hit而随意选一份局部patch。尽管支持互斥，真实消费端仍需正确恢复父行、保持outside及主体、逐版本/完整head机器图验证，再检验递归EOS。物理多owner和真实Outcome也未由独立数值求解自动获得。

本审阅只创建未引用Git对象，不改任何原文件或ref、不调阈值、不发科学任务。来源均为PUBLIC仓库TrillionniumFoundation/hepta-private-ci固定树8d9bdea1313362f3df330047e6e72c08caba2a01及本包列明的blob。
