# 二次payoff格点选择器：独立定理与源码窄审

全文已读323c9247726115b1117520ec962ce46769a6b987，11821B/f9a42b93d2f42acc3085ff9b26d18fa5ea8b1b0a44a8d63e7f682d88f8c6a70f，272行。0 AST/import/候选/risk/H/sqrt/model/provider。

## 1. 固定目标与完整盒

P固定、p_i>=0且和1；Y_i(t)=c_i+b_i t-a_i t²，a_i>=0，t∈[0,1]；beta>=0、delta>0。全部事件/控制段落在共同盒[l,u]且beta(u-l)<=1。费用与时点固定并正确进入Y；额外非二次费用不能仍声称此模型。

原F=mu-beta delta(sqrt(1+v/delta)-1)。逐事件凹性加F在共同盒的保序和对Y的凹性，给f(t)=F(Y(t))凹且光滑。mu二次、v四次、C=1+v/delta>=1。H只需在全部相关RHS根域共同递增，保argmax；不需H^-1凹。

源码完整盒检查正确：凹二次minimum在两个端点；maximum在端点，或a>0且0<b<2a时为c+b²/(4a)。a=0、b=0/2a边界正确。要求零概率事件也入盒是保守准入。

## 2. 有理导数符号

A=mu'、B=beta v'/2、C=1+v/delta，f'=A-B/sqrt(C)，B没有额外delta。A=0取-sign B；B=0取sign A；非零异号取sign A；同号取sign(A)*sign(A²C-B²)。同号绝对值比较后平方有正因子保障，无伪根。源码149–168行与此一致，保留A/B/C、variance、discriminant、branch，0开方。

## 3. Voronoi二分和plateau

N=2^bits，0<=bits<=16。格点j/N的相邻边界m_k=(2k+1)/(2N)。g(m)>0时maximizer都在m右侧，只保index>=k+1；g(m)<0时只保index<=k；g(m)=0时m即全域maximizer，可返回k。若未命中0，二分至单一index。

N+1个index最多ceil(log2(N+1))=bits+1次中点查询；N65536为17。返回j距某全域maximizer<=1/(2N)，允许flat/plateau。原口头“边界最优返回端点”只对唯一边界最优或显式端点分支成立；常函数首次中点0就返回内点，虽边界也最优。源码只说local tie，没有错误的全局leftmost承诺。

如果||f''||<=L，内部maximizer导数0给f*-f(j/N)<=L/(8N²)。唯一约束端点被精确返回；含端点的plateau可用附近内部或接触maximizer。源码L=2max a+beta(max_i max(|b_i|,|b_i-2a_i|))²有效：非负归一密度d加权Y''，再用PSD风险Hessian界。nearest本身不一定是grid最优，须做下一步。

## 4. 全格点最优

再问g(j/N)。0则j已最优；正只比较j与min(j+1,N)；负只比较max(j-1,0)与j。凹性使j左侧不优于j（正导数情形）；半格距离保证j+1已到最优区间或其右，其他更右格点不优于j+1。负号对称，plateau与端点截取不破坏论证。

所以最多bits+2导数、一次F差，bits0也成立。源码214–264行正确；相等只在被比邻点中取较小index，不声称flat上全局最左。最终grid最优至少不差于nearest，连续gap仍<=L/(8N²)=L/2^35（bits16）。

## 5. 无sqrt的精确相邻F差

beta=0直接比mu。beta>0令m=(mu_u-mu_v)/(beta delta)，Cu,Cv>=1，则F(u)-F(v)的符号是m+sqrt(Cv)-sqrt(Cu)。

m=0取sign(Cv-Cu)。m<0交换u/v再取负。m>0且Cu<=Cv必正；否则D=Cu-Cv-m²。D<=0仍严格正；D>0时符号等于sign(4m²Cv-D²)。理由：先比较正数m+sqrt(Cv)与sqrt(Cu)，平方后得2m sqrt(Cv)-D；仅D>0时再次比较正量并平方。源码170–211行及sign_symmetry负号正确；原row保存未交换的Cu/Cv、m，复核器须按sign_symmetry再解释D。

整个符号法适用于非单位delta，不是把原F改成mu-beta(sqrt(delta²+v)-delta)。规范Fraction确保有理比较精确；资源拒绝不变成数值结论。

## 6. 资源、类型与失败解释

source拒绝bool grid_bits，范围0..16；events必须tuple、1..64个精确QuadraticEvent，概率/所有系数/参数均type Fraction。完整归一、a>=0、盒/单调性都先核。方差按二阶矩减mu²构造且精确求值，负方差异常不被clamp。

32768是每次keep检查的Fraction分子/分母位数上限，不是所有CPython临时整数的上限。op先计算再keep，乘加/比较/gcd可能有更宽临时整数；100000仅受控二元算术attempt计数，不包括全部解释器工作/比较/构造。keep对超限值先raise，故maximum_integer_bits是已成功检查值的max，不应称失败结果的完整最大位数。正常owner仍需独立CPU/AS/wall/output门；不用放宽该数学拒绝。

journal仅保存完成的derivative/compare行，失败操作可能只留work attempt与first_error；不等同完整每步算术trace。candidate_returned=True在候选内部result准备后设置；真实API返回应由外层资格器另记，而非据此断言finally之后确已返回。普通成功路径未见阻断，硬杀/OOM边界如实保留。

## 7. 部署及目标量词

源结果global_declared_grid_optimum准确地限于给定精确real-lift P/二次coefficients/费用；不等于Torch machine格点最优。与H后目标比较还需完整共同inverse域和H'>=m，届时连续gap再除m。

若完整word-output实现与理想目标的统一Q误差<=epsilon，所选精确grid最优对实际word-grid最优的regret<=2epsilon。理想连续最优与一个实际实现点比较则用L/(8mN²)+epsilon；不得混为同一比较或重复加已涵盖的格点误差。machine MSE、tariff转换和H误差仍分别接合。

b_i通常含target与output差内积。选择器无target loader不自动使调用链target-free；在当前合同下它是有监督/回顾teacher或已获合法完整目标coefficients的有限优化器。原任务target是source clone，也不能据此绕过已冻结actor输入与计费合同。共享NN能否输出此t、未知输入泛化、bank取得代价及law随t变化均不由该定理解决。

固定生成bank和停止时点非常关键。若控制改变门概率、decoder输出生成路径、选择哪两个assets、fees或停止clock，需要另建真实目标及误差界；本算法不是对此更大域的全局NN优化。

## 审结

无确定数学/普通源码逻辑阻断；18+1与精确grid最优可在上述前件下接合。边界plateau措辞、Fraction位宽/attempt计数及外部真实返回必须按本文限定。后继有限资格仍需Root冻结输入/期望、独立保存源与实际前后身份；本审阅不执行也不新增菜单。
