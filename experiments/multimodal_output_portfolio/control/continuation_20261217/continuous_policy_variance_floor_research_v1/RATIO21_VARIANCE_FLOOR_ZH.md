# 原 ratio21 的 variance 下界：固定 K16 的下一步

状态：纯推导，没有计算新 variance、R、模型或 LP。当前已证主上界约 0.6442542103922975、gap 上限约 0.017323062597822386；不声称闭合。

## 原假设已核对

原 ZIP 的 neural_media_model.original.py policy 使用 softmax(1.5*tanh(...))，两 logit 差小于3，故 latent p 比值小于 exp(3)<21。原 coupled matrix 行336u_j−16u_i>=20reach，除以reach并用p=(16q−1)/11，恰为p_i<=21p_j。约束的是p，不能误写为q ratio21，更不能以P15缩小上界类。

## 30个顶点

P_R={p>=0,sum p=1,p_i<=R p_j}，R=21，5动作。任何零坐标迫使全p=0，故全p>0。其全部顶点恰为非空真子集H对应的30个两级点：
H内p=R/(R|H|+5−|H|)，其他p=1/(R|H|+5−|H|)。

证明：max<R min时所有ratio严格，不是顶点；max=R min时活跃等式只连接最大/最小两组。若有中间坐标，仍有切向自由度，不是顶点。无中间坐标时这些等式与归一化唯一确定上述点，故为顶点。

## 物理 child 的准确统一下界

child n有9叶：STOP一叶、4refine动作各两叶且chance=1/2。设A_na=E[phi|n,a]、B_na=E[phi²|n,a]，来自原Q32有理payoff。则

\[
V_n(q)=\sum_a q_aB_{na}-(\sum_a q_aA_{na})^2
\]

对q、因而对p凹。凹函数在紧多面体上的最小值可在顶点取得，故

\[
\nu_n=\min_{30\ H}V_n((1+11p^H)/16)
\]

是原minmass/ratio21信息下准确的统一variance下界，只需30个有限有理值。每个顶点的9叶概率全正；只要9个phi并非全部相同，nu_n>0。

## public mixture 与线性惩罚

public group可能合并多个物理child。r_n为节点reach，W_G=sum r_n。总方差恒等式给

\[
W_G\operatorname{Var}_G(\phi)\ge
L_G(u):=\sum_{n\in G}r_n\nu_n.
\]

没有要求各节点q独立或相同。r_n是原root动作occupancy的1/2，故L_G为有理线性式，建议字段名variance_mass_floor。

这对整个原occupancy松弛成立：flow/minmass/ratio21保证每个物理node归一后是合法q及原固定chance的law，并非只对共享可表示子集成立。

## 直接加强952条inner cut

保持原alpha=1/4、a=9/8、b=1/64、K=16、32kappa及原public groups。真实inner值满足

\[
W_Gh(y_G)\le S_G-\alpha L_G(u).
\]

因此新独立版本只需把952条inner切线加强为

\[
D_tz_G\le S_G-\alpha L_G(u)+C_tW_G.
\]

136条root切线保持原样；424变量、232E、原2112F、424unit-upper不变，不覆盖现有已运行原件。由L_G<=W Var_G<=S_G及alpha<=1，0<=S-alpha L_G<=S<=W，因此新inverse输入仍在[0,1]，原K16误差17/221184仍成立。它仍只是新外松弛的网格误差。

## 理想外松弛的严格差

记旧精确variance-free目标为V^0，新保留L_G目标为V^nu。g'(m)>=1/(a+3b)，两层传播及每个r_n>=1/32给

\[
V^\nu_*\le V^0_*-
\frac{\alpha}{256(a+3b)^2}\sum_{64\ n}\nu_n
=V^0_*-\frac4{5625}\sum_n\nu_n.
\]

若D=(4/5625)sum nu_n，固定网格理想LP值满足P_K^nu<=P_K^0-D+17/221184。但实际dual还可能有次优/修复余量，不能未执行就承诺一次有时限solver的实际证书必降。本件没有计算sum nu_n。

## 明确的后继实现和未闭合部分

完整枚举64*30=1920个有理variance案例，保存全部值、最小值与全部并列argmin；不能用float选择。独立按原public group生成L_G，核reach的1/2映射，再冻结一个新源码/输入/预算。可保留一次HiGHS-ds4秒/maxiter10000、原25CPU/40wall与424列exact dual修复；这1920案例是新科学工作，不能混进当前只做旧证据核验的checker。

mean的alpha=0无变化；MV虽alpha=1/4，也不能借implicit dual作为自身证书。主implicit继续单独求解，三profile继续分别报告。

本件仍遗漏节点variance高于nu_n的部分、public mixture的between-node variance、root variance和共享表示松弛。不能用任意aux z或单一候选值冒充全类真实continuation值来扣root variance。

同伴promise_finalize_v3已独立只读确认30顶点、凹性min30、mixture惩罚、1.5tanh与latent p前提，以及全occupancy的修正输入非负域；没有计算或执行候选。
