# 四维 bare-simplex scalar allocator：源码合同与有限误差验收

状态：SOURCE_ONLY，尚未运行 producer 或 saved verifier。本文补实现与有限预算，不将 root 的标量风险乘子定理称为新发现。唯一父正文完整保存在 provenance/SCALAR_RISK_MULTIPLIER.original.md；不修改该正文、Q4物理图或已冻结包。

## 1. 唯一目标与可行域

F(a)=r·a−(1/2)Σ_i R_i a_i²−β(√(1+||z0+La||²)−1)，a∈Δ4。
仅R严格正对角，eta=min_i R_i>0；完整保留L（允许相关列）及非零z0，不删L^T L交叉项。额外线性预算、份额上下界和整数动作不属于本接口；固定字段与完整输入SHA拒绝静默添加约束。

这是固定外层状态/系数的连续内层，不是Q4离散A/B图，不继承其h、γ、μ或真实媒体资格。R正二次项本来就是登记目标，不临时加正则。

## 2. 全部支持集的精确QP

每个τ≥0形成M=L^T L、m=L^T z0、B=diag(R)+τM、rτ=r−τm。
按mask=1,...,15枚举全部非空S，求
[B_SS,1;1^T,0](a_S,λ)=(rτ,S,1)，S外a=0。
矩阵阶≤5。B正定保证该增广矩阵非奇异：若Bx+λ1=0、1^Tx=0，乘x得x^TBx=0，故x=0，再λ=0。

producer用精确Fraction消元；saved不消元，直接检查保存解对完整原矩阵/右端的所有残差。每个支持完整保留矩阵、rhs、解、四权重、λ、残差、slack=B a−rτ+λ1、互补乘积、z、variance、τ²(1+variance)−β²原值及符号。负权重/负slack按原坐标给拒绝码。不得删失败支持或clip-renormalize。

零权重边界可能有多个支持描述。所有有效描述必须对应同一个完整四向量，再以最小mask确定序列，不把它们误称多个不同最优点。

## 3. β0与有限二分

β=0独立求τ=0的QP，不除β、不添加epsilon。其余用
Vmax=max_i||z0+L e_i||²；
lo=β/(1+Vmax)，hi=β。
父定理保证唯一根的括区间。τ、β非负，所以f=τ√(1+v(aτ))−β的符号等于τ²(1+v(aτ))−β²。搜索中完全不调用sqrt。

保存全部τ及前后bracket。精确端点/中点零可结束；否则最多64次中点更新，再求最终bracket中点QP。Vmax0时lo=hi=β，同样保留精确零关系。二分完成本身不等于原F精确最优，最终另验gap。

## 4. 原目标、Q96根与严格gap

仅在最终候选及均分a=(1/4,...,1/4)各求一次根。对精确x=n/d=1+v≥1、S=2^96，k=isqrt(floor(nS²/d))。保留n,d,k,nS²,k²d,(k+1)²d、exact标志，核
k²d≤nS²<(k+1)²d。
向外根为[k/S,k/S]（恰平方）或[k/S,(k+1)/S]。saved只核整数平方，不isqrt。

由s∈[sL,sU]得到原F区间
[base−β(sU−1),base−β(sL−1)]，
base=r·a−a^TRa/2。
对y=L^T(z0+La)，g_i=r_i−R_i a_i−β y_i/s，按y_i符号计算梯度区间[l_i,u_i]。
保存E=max(0,max_i u_i−Σ_i a_i l_i)及distance²_upper=2E/eta。原目标的凹性/强凹性给F(a*)−F(a)≤E和||a−a*||²≤2E/eta。没有用surrogate目标或普通梯度范数替代原gap。

仅E≤1/10^12记GAP_TARGET_MET，否则BUDGET_HOLD并保留全轨迹。均分同原F单独验根；候选减均分的完整区间无论有利与否均保存。

## 5. 五个固定案例

FIXED_INPUTS.json只登记root给定五例：
- beta_zero_known：β0，检查a=(3/4,1/4,0,0)且F=9/16；
- symmetric：r全1、R=L=I、z0=0、β1，检查a全1/4；
- correlated_shift：两行相关L、非零z0，全部交叉项保存，不预填最优份额；
- vertex_boundary：登记非均匀L和r=(4,0,0,0)，检查a=(1,0,0,0)；
- zero_risk_map：L=0,z0=0,β3，括区间合拢但仍完整求QP、原F及根见证。

β0或零风险也保留最终根，故成功固定10个Q96调用。解析门来自原登记条件，不是本次已经通过的实际结果。

## 6. 有限调用/操作

β0与零L/零z0例各1个τ，其余三例各≤2端点+64中点+1最终中点=67。因此≤203τ、3045支持系统、每系统≤5阶、最终10次isqrt。每τ完整枚举15支持。

Ops只计显式Fraction加减乘除，不把内部gcd/比较/序列化/Python调用冒称零成本。5阶消元≤270次Ops；原方程残差≤55；slack40、互补4、simplex和8、z/variance44、符号表达式5，合≤426/支持。每τ另组装40，故≤6430，低于硬帽8192。203×8192加全部setup/二分/最终目标额外<5000，总低于2,000,000硬帽。额度在对应运算前检查。

saved可从全部原件独立核qp/system/root数量；Fraction operation动态计数仅按完整字段和上下界核，不重放消元来伪称独立重算。报告显式reported_fraction_operation_count_recomputed=false。

## 7. 字长与字节上界

固定五例任意搜索τ分母≤33×2^65、分子<2^72。公共D=16 denominator(τ)<2^76，增广系统及rhs乘D后每整数绝对值<2^79。5阶行列式<120·2^395<2^402，故各解的约分分子/分母以403bits包围。消元中间项为有限子式比；临时乘加另计。

拒绝支持也完整计算z/variance/符号式，保守约分字<1024bits。最终可行权重共享≤403bits分母；Q96根引入相邻整数k,k+1，原F/gradient/gap约分字仍<1024bits。源码每次Ops实际核1024bit，超界失败，不转浮点。未约分二元运算以4096bits保守包围。reader对结构门及1024bit解析门后的有限原式计算另有32768bit保守纸面包络；它不是OS全局整数配额。

每支持完整canonical记录≤24KiB；每τ文件≤512KiB；case/root RESULT≤256KiB。成功≤210数学文件：INPUT+≤203τ+5case+root。raw非退款帽128MiB；最坏成功203×512KiB+6×256KiB+输入约103MiB，再预留1MiB数学失败prefix及512KiB完整pending仍有余量。partial不能覆盖，须由外层逐件登记；完整ZIP/source/lifecycle另计，不能把128MiB冒作全流程峰值。

这些硬门不裁矩阵、不丢支持、不删不利结果。耗时与AS没有actual；有限操作/位长不意味着某个旧host profile已足够。

## 8. API和独立范围

producer：scalar_allocator.produce_registered(input_bytes, put)。
saved：verify_allocator.verify_registered(input_bytes, read, file_names)。

put接固定名字与完整bytes，外层负责O_EXCL、fsync、完整读回和绝对关闭。producer返回及AllocationFailure.prefix显式可逆Fraction wire化，不用default=str；pending_bytes保持原字。prefix保存完成case、所有attempted文件、当前支持/消元矩阵与最终根操作数/见证。未承诺不可捕获中断时最后CPU指令已落盘。

saved不导入producer、不消元/求逆、不isqrt、不执行模型。逐原件全SHA/长度，核15矩阵/解/残差/KKT/负支持、精确二分历史及原F区间。variance另以z0²+2m·a+a^TM a核对||z0+La||²，因此完整相关L与非零z0都在门内。

源/输入/真实normal-start-status-logs、解释器与生命周期归属未来owner；本包不预填实际。正常请求模板null，root flags全false。0 H、0 Git写入、0数学/项目函数执行。

