# FW区间接口：来源、前件和有限规格

本包是SOURCE_ONLY函数库，不带执行owner、不运行任何新菜单，
也不读取当前尚未到齐的joint数据。没有sqrt/H/模型/provider调用。
它与R383完整64DAG包并列；不改其中任何19件原字节。

## 接口顺序

1. 用同一固定事件的p、X各项区间、随机cost区间、同一alpha和delta，
   调prepare_moments，得到完整radicand区间。
2. 从已审严格标量方法取得sqrt_interval，绑定同一radicand与输入身份。
3. 调enclose_stage。函数重新从原输入计算moments并核两端平方关系，
   因而不接受只声称“上一步已算过”的未核radicand。
4. 取得f/gradient区间与L上界，调用fw_metrics或propose_or_stop。
5. 如果真实运行需要将提议写成float/grid，重新用实际两个端点调用
   actual_difference_gain；所有额外可行约束仍由宿主严格核验。
6. 独立H逆包围给真实值带；统一m才能传全局阶段value-gap。

所有数值必须是stdlib Fraction，区间是有序tuple。
事件数1..32，资产数1..16，alpha和p精确归一化；
外部2048bit、存储算术结果8192bit，超过明确拒绝。
代码不接受float自动转换或epsilon补齐概率。
sqrt只消费外部闭带，检查正性及有理平方；不会新调用isqrt。

C(alpha)的值/梯度区间以及其全域L_C是显式输入。
函数没有从这些点数据“推证”全域凸性或光滑性。
同一个真实X/c、固定p、全域费用前件和共同H域均是必要来源合同。
如果已核的未来DAG值区间只针对某alpha，不能把它拿来充作
alpha变化时仍固定的X，除非真实控制语义已经保证这一点。

## 一般约束与状态

propose_or_stop只返回RATIONAL_SIMPLEX_PROPOSAL_ONLY，不执行写入。
实际K若比simplex小，simplex gap仍是保守上界，
但提议可能违反K；必须另做全部费用/质量/预算约束检查。
一般K可用论文F5a的线性oracle上界和梯度误差项接入，
不能把不合法vertex作为可执行动作。

STAGE_GAP_BOUND_REACHED是有条件的数学上界达到输入容差，
不是已实测整体模型最优。
REFINE_OR_KEEP_NOT_OPTIMALITY不声称已最优。
fixed_gamma_value_gap仅计算固定gamma_t=2/(t+2)且LMO误差统一受控
的理论值界，不能用于propose_or_stop的另一套步长或任意KEEP轨迹。
recursive_regret需要每层完整state/action的统一界，
并且区间接到F7指定的真continuation；任意critic须保留两端误差。

## 最小纸面规格，尚未执行

这些是有理接口规格，不是已观察joint样本或模型成绩。
beta=1/4,delta=1,p=(1/2,1/2),alpha=(1/2,1/2)；
X的两事件行是(0,0)、(-2,0)，随机费用是0、1/2。
所有X/c初始区间都是点，外部sqrt带精确为[5/4,5/4]。

A. C=0，gradC=(0,0)，L_C=0：
mu=-3/4，v=9/16，Cov(Y,X)=(3/4,0)，f=-13/16；
gradient=(-23/20,0)，L=1/4，FW gap上界23/40。
这核随机成本的covariance，不能只减其均值。
以合法m>0、value_tolerance=0调用无额外约束提议，vertex=1、step=1、alpha+=(0,1)，
其Taylor严格增益下界为41/80；没有执行该提议。

B. 同事件输入不变，C(alpha)=||alpha||^2，当前C=1/2，
gradC=(1,1)，L_C=2：
f=-21/16，gradient=(-43/20,-1)，L=9/4，
gap仍23/40；提议step=23/45，alpha+=(11/45,34/45)，
Taylor增益下界529/3600。该步不是固定gamma_t率定理的轨迹。

C. 只核gradient-box接口，alpha=(1/2,1/2)，两梯度区间均[0,2]：
Gamma=1；粗maxu-alpha·l为2；按固定tie选vertex0，
选中方向下界-1、LMO误差2；取L=1、m=1、value_tolerance=0，
必须REFINE_OR_KEEP而非假报正增益。

D. A中的sqrt上端故意改1：应由1<25/16的平方关系拒绝，
不得因为旧点gradient看起来合理而接受。

E. A中的p改为(1/2,1/4)：应明确拒绝非归一化，
不得自动重标成另一个概率模型。

本文只列5项最小规格，没有执行这些函数，没有新的PASS计数。
如后续资格，Root可按固定源独立冻结一次纯Fraction检查；
不需新模型、H、sqrt、provider或冗余训练包装。

## 来源关系与已有结果

本包沿用原F参数族，而非新的barF目标。
既有阶段凹性、同事件随机费用、R376静态六例与原profile转移
保持原证据；本次新增是严格输入带、梯度盒方向符号、FW gap与H/递归接合。
Root的连续Merton桥稿7e0470c861bdb5a8f23eb93e352435713ceab48c
及独审3e0c0479c037ebf4c6d863241bdc8f69d7312728是关联理论，
不是本模块对实际encoder/law的合格证明。
