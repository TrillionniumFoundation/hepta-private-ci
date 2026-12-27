# 无预算半径的 ACT4 共同分类：冻结数学设计

本设计是预算排除后的新问题，不回写旧协议，不把无限半径解称为旧预算成功。输入固定为原72行NOOP私有ZIP与ACT64几何证书；0新head、encoder、decoder、BP、标签、世界或实际参数写回。科学源/协议须另行冻结审读后唯一执行。

## 一、问题与四维变量

固定原非零反对称B，只编辑前64维A的理想实数族；PRICE32两通道理想branch保持原值，取消范数半径。同一个A能否实现40个已曝光ACT目标？raw动作与固定温度/coverage下的理想v2推荐分别回答。失败仅指不能同时实现全部40目标，不意味着任何部分改善都不存在。

记H为PRICE32特征，P为其精确行空间投影。上一轮rank(H)=32，rank([H;H_ACT])=36。对ACT行令q_i=(I-P)h_i，其span维数为4。按固定Bareiss规则选4个独立q行组成Q，逐坐标精确核q_i=sum_j alpha_ij Q_j，并核Q各行与全部PRICE正交。

定义u_j=Q_j dot Delta_v。任意u∈R^4可由Delta_v=Q^T(QQ^T)^(-1)u实现。因此g_i=g_old_ideal_i+alpha_i u，PRICE理想响应保持。g_old_ideal使用原base logits和原A/B的精确实数branch，不用已舍入child logits偷换。取覆盖1、max|g_i|、theta_upper、10T的最小正2幂S，令z=u/S；此变换不加参数盒。

## 二、raw严格关系与有界margin目标

ACT0要求alpha_i z>=-g_i/S；ESCALATE1要求-alpha_i z>g_i/S。原tie归ACT0。记约束A_j z>=b_j，strict标记s_j∈{0,1}。

先检查弱松弛，然后maximize delta，条件A_j z-s_j delta>=b_j、delta<=1；z四坐标全自由。delta上限只使目标有界，不限制A或u。混合严格系统有解等价于存在delta>0：有限strict行的正余量取最小值即可。不能给弱ACT行强塞正margin后声称原问题无解。

## 三、理想v2阈值与覆盖

固定原T。theta_low取既存T ln5有理下界；theta_high取既存binary64 literal5/6对应log-odds阈值的有理上界，包含两个原理想门槛。

inner要求ACT行g>=theta_high、ESC行g<theta_low。outer要求ACT行g>=theta_low、ESC行g<theta_high。两套都对40行加-10T<=g<=10T，禁止以OOD/丢弃输出满足分类。inner精确可行保证两个理想阈值均可行；outer严格不可行排除两个理想阈值。inner不可行或outer可行单独不足，保留unresolved。实际torch.softmax全输入误差仍未知，不将ln5替成浮点数后叫原decoder证书。

## 四、数值提议与精确双证书

raw/inner/outer各最多两次highs-ds，总<=6。phase-I最小化t>=0，A_j z+t>=b_j，恒可行。非负有理y若满足A^T y=0、sum y=1、b^T y>0，则弱系统无解。只有精确Farkas条件可给无解结论；solver status、t或浮点残差不足。

strict-margin将cap也写成A=0,s=1,b=-1。非负有理dual须A^T y=0、s^T y=1，上界-b^T y。若上界<=0，则delta>0不可能，是混合严格系统的Motzkin型证书。自由z的stationarity必须精确零，不能用未声明盒半径修复残差。

提议点视为精确F64有理数，按冻结规则允许一次active-row仿射重建；均逐行检查原严格/弱条件。dual仅从一次solver输出的固定最多8个正权重行选支持，枚举大小<=5的子集，精确求解并核符号与证书值。找不到证书就保留unresolved。行缩放只用输入确定的正2幂，保存原/缩放系数。若出现精确可行点与反证同时成立，内部矛盾立即失败。

这只是理想实数存在性/反证，不是有限F32参数采纳。无预算解也不证明旧预算、实际PRICE字节、实际v2或泛化。后续有限预算或量化候选必须另冻协议。原20错误的条件预算排除、根节点任意B外包围均保持独立。
