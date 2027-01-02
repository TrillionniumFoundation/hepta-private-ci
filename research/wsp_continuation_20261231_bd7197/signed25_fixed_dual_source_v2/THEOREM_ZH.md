# 固定25行重建 dual，并独立验证399行弱上界

## 新身份与旧原件失存

原变量 x=(a[12],t[12],δ)，399 行均为 c_i+A_i x≥0，最大化 δ。
原 HiGHS 单次提案后的独立检查发现 primal 失败，状态
INCOMPLETE_SINGLE_BASIS_ATTEMPT 保留。其 external exit0 只表示有限程序完成。

容器重置后原 CHECK、EXACT_INTERSECTION、SAVED_LOWER_CHECK 全字不再可用。
仅保留完整25 basis索引、精确U、精确旧lower、两项ν片段、支持与来源投影。
新 DERIVED_FIXED_BASIS_AND_UPPER 是明确派生输入，不重构冒充旧运行时原件。
原 PROBLEM 与此前128轮 PROPOSAL 仍按完整SHA绑定。

本次不重跑LP、不求primal、不寻找或更换basis。仅取固定25行，解一次
A_W^T ν_W=−e_δ。采用精确Gauss–Jordan、固定首非零pivot顺序。
奇异、超时、位宽或一致性失败即失败；不尝试第二个basis。
稀疏ν补零到399维。新计算须与保留的U及两项ν片段精确一致。
原缺件事实、原primal失败和旧INCOMPLETE均不被抹去。

## 弱对偶不依赖该候选点可行

第二遍独立从原399行读取系数，检查全部ν_i≥0及

    e_δ + Σ_i ν_i A_i = 0,     U = Σ_i ν_i c_i.

对任意原域可行点x，0≤Σ_i ν_i(c_i+A_i x)=U−δ，故δ≤U。
不需要候选intersection可行、互补、最优或数值tolerance。
代码完全不读取新primal点，也不解A_W x=−c_W。
Gauss–Jordan返回状态不替代独立399行/25分量验证。

前369行δ系数0，最后30行truth的δ系数−1、t系数0；
因此Σ_truthν=1，且

    Σ_truth ν_i m_i(a) = U−Σ_nontruth ν_i slack_i ≤ U.

若U<0，则不可能让原30条IDEAL signed margins同时非负。
至少一个正truth支持margin为负；不能把每个truth支持单独判成不可修。
支持不是IIS、最少解除集合、每行必要条件或最大正确子集。

## 正预算乘子与必要预算

独立核定原row24为

    (4−C_old)−Σ_j w_j t_j ≥0,

C_old≥0，w_j>0，12个a系数和δ系数全0。
4是总父锚预算，4−C_old是posterior剩余预算，二者不能混用。

仅改变总预算为B_total、其他398行与C_old/w全不变，原ν仍dual可行。
如果ν24>0，则

    δ≤U(B_total)=U(4)+ν24(B_total−4).

全部30个IDEAL margin非负的必要条件为
B_total≥4−U(4)/ν24。
剩余预算等价为B_remaining≥(4−C_old)−U(4)/ν24。
若要求全部严格正则必要不等式严格。
这是必要条件，不保证改变预算后的可行性或可达到性；本次不改预算。

## 下界与范围

旧PROPOSAL末坐标是此前已独立验证可行点的δ。
新程序核其完整原字、旧状态/128轮与该坐标同保留lower，
再精确比较L_saved≤U。旧lower可行性继承此前完成的399 primal/
332 true-absolute检查；本次不冒称又完整重算了旧primal。

完整保存记录投影显示正支持25项，而非此前截断显示的17项：
13 epigraph、1 budget、7 protection、4 truth。
新程序仍重新生成全部支持及来源、类别和数量，不能以静读预期代替执行。

精确有理值是权威；80位Decimal的向下/向上显示只是有向外包。
输入分子/分母≤32768bit，派生≤131072bit，输入十进制串≤10000字符，
Python int_max_str_digits=40000。固定25维消元最多25pivot和一个系统。
有限失败不解释成原域无解。

本次结论不自动外推至F32可存储字段、实际binary64 readout、真实Pocket
ACT后端或完整轨迹金融NDU。后续若另证全域readout误差E_j，才可单独研究
U+Σ_truthν_j E_j的实际后端含义；该桥接不在本次科学范围内。
