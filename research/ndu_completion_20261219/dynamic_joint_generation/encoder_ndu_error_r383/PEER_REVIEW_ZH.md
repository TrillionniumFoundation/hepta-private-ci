# Encoder 到全局 NDU 误差稿：独立数学审查与 V2→V3 修订记录

状态：SOURCE_ONLY。仅全文读取、纸面推导与文本身份检查；本次0模型、0训练、0风险评价、0平方根、0H求逆、0provider、0科学菜单执行，不修改普通Git引用。文中反例是解析构造，没有冒充保存实验或新数值结果。

## R0. 实际全文审阅原件

1. 原TV稿 Git blob a8cd91f2bfbb626cf6476a94d0ae37b5f72ad7c4，
8357 B / SHA256 cf52c975d155597125cd8c56362cebcca3b5f41eede030075dbcc94066ba5431。
2. 增加W1的V2稿 Git blob 95d921ae97cbda9543c0ad5f4f555ec9046b1a98，
9707 B / SHA256 e650c529a35865fa8c58dc3010c082134f88cad457d505d4635a7bba9ba65432。

两件均全文读取，不以摘要代替正文。V2的W1单节点常数正确，但第5节将最优payoff敏感度直接复用于任意部署策略，存在真实量词错误。Root已接受该发现并授权仅修数学稿，原件均保留。完整V3另件保存，具体pin由本批索引给出。

## R1. 确定阻断：最优值的 K* 不能替代部署策略的 Kpi

V2第3.1节对一个固定共同payoff
f=hat V_next-hat c
证明W1界；第4节使用最优hat V*。第5节却直接称“任意合法固定策略”重复同一e递推。仅对hat V*证明的Lipschitz常数，通常不能控制hat V^pi。模型初始点的策略最优性差距为0，也不能修复这个缺口。

### R1.1 完整两层有限反例

采用原delta=1的F、同一个H，取beta属于[0,1/2]（包括项目当前binary64 .1的精确实数提升），H(0)=0且在[-4,0]满足H'>1。费用与rate全部0。encoder为恒等，因此没有任何信息压缩误差。

t=0只有一个continue动作，其下一状态是两个实数标签z_-=-epsilon、z_+=epsilon，epsilon>0。真实law为delta_(z_-)，模型law为delta_(z_+)；共同度量是绝对距离，W1=2epsilon。

t=1在两个状态都具有完全相同的两动作：

- good：确定终端payoff0；
- bad：确定终端payoff-1。

t=1真实与模型transition、终端、费用、H全部相同。t=0、t=1的直接STOP固定为-2，不插入额外selector H。终端继续值及所有比较payoff处于[-2,0]，beta D<=1；H逆所需RHS均在声明域。

令b=H^{-1}(-1)。因H'>1且H(0)=0，-1<b<0。
最优t=1值在两个状态均为0，所以hat V_1^*恒为0。t=0最优payoff的Lipschitz常数K_0^*=0。t=1模型完全准确，因此所有最优比较误差均为0，e_0^*=0，真实与模型最优值都为0。

指定合法固定策略：
pi(z_+)=good，pi(z_-)=bad。
模型t=0必到z_+，所以hat V_0^pi=0，模型初态eta_opt=0。
真实t=0必到z_-，所以
V_0^pi=H^{-1}(b)=H^{-1}(H^{-1}(-1))<0。

因此V2声称的2e_0+eta_opt=0与真实严格正损失矛盾。
正确的策略payoff满足
hat V_1^pi(z_-)=b，hat V_1^pi(z_+)=0，
在这两个点上的最小K_0^pi=|b|/(2epsilon)，并不等于0。乘以W1后误差并未随epsilon自动趋于0。

这里没有利用非单调F、不同费用、STOP混合、无界值域或encoder失配；唯一问题是把两个不同payoff的敏感度混为一项。

### R1.2 不是仅由零概率引起

若要求t=0两个原子在两law中都严格为正，改成
P(z_-,z_+)=(3/4,1/4)，hat P=(1/4,3/4)，其余完全不变。
最优payoff仍恒0，故e_0^*=0。

固定pi的payoff向量为(b,0)，b<0。两law方差均为3b^2/16，真实均值3b/4、模型均值b/4。因此
F_P(b,0)=F_hatP(b,0)+b/2 < F_hatP(b,0)。
H递增给V_0^pi<hat V_0^pi。真实和模型最优值仍0，故
真实regret=-V_0^pi > -hat V_0^pi=eta_opt。
旧2e_0^*+eta_opt仍不成立。此变体只用严格正两原子概率及代数排序，无需计算任何根。

## R2. 最小正确替换

分别定义同一个抽象模型中的两个完整payoff：
f_t^*=hat V_{t+1}^*-hat c_t，
f_t^pi=hat V_{t+1}^pi-hat c_t。

对于j属于{*,pi}，若采用W1，须各自有适用域上的K_t^j；
若采用TV，则同一C(D_t)epsilon_P,t对任意共同盒内有界可测f_t^j成立，无需增加Lipschitz假设。TV和W1可分别为两个比较选择不同路线；取min时两套前件必须对同一个f_t^j成立。

写
epsilon_law,t^j=C(D_t)epsilon_P,t，
或(1+beta D_t)K_t^j epsilon_W,t，
d_t^j=epsilon_c,t+epsilon_law,t^j+epsilon_r,t+epsilon_H,t，
e_T^j=epsilon_stop,T，
e_t^j=max(epsilon_stop,t,(e_{t+1}^j+d_t^j)/m_t)。

则
|V_t^*-hat V_t^* o E_t|<=e_t^*，
|V_t^pi-hat V_t^pi o E_t|<=e_t^pi，
以及真实部署regret<=e_0^*+e_0^pi+eta_opt。

只有同一个误差递推同时上包围两比较时，才恢复2e_0+eta_opt。
共同TV上界已经满足这一点；W1则需共同K同时覆盖最优与部署payoff。
不要求对所有任意策略提供一个有限K；仅为实际指定部署策略单独证明K^pi也是充分的。若它不具所需Lipschitz性，可改用成立的TV界，或者精确说明此路线未闭合。

## R3. TV系数：证明与尖锐性核查

V2的TV定义是sup_A差，即离散half-L1；未遗漏因子2。
对固定Y范围[l,u]、D=u-l，
|E_PY-E_QY|<=D TV。
Var_P(Y)=min_b E_P(Y-b)^2，最优b可限于[l,u]；对每个这样的b，被积函数振幅<=D^2。因此两个最小值之差<=D^2 TV。
v>=0上sqrt(1+v)斜率<=1/2，得到
C(D)=D+beta D^2/2。

尖锐例P=delta_u、Q=(1-epsilon)delta_u+epsilon delta_l中，将风险增量有理化后
(F_P-F_Q)/epsilon
=D+beta D^2(1-epsilon)/(sqrt(1+D^2epsilon(1-epsilon))+1)
趋于C(D)。
这对固定delta=1、beta>=0成立。beta=0退化到均值的精确D系数；D=0真实误差恒0。
单节点law比较本身不需要beta D<=1；该单调盒条件用于child误差的1-Lipschitz传播和最优策略动态规划，不能反过来称原F全域单调。

## R4. W1系数：同payoff、度量与尖锐性

固定同一个K-Lipschitz有界payoff f，在共同可测度量空间耦合两个law。
沿Y_s=(1-s)f(X)+s f(Xhat)，有
dF/ds=E[(1-beta(Y_s-EY_s)/sqrt(1+Var(Y_s)))(f(Xhat)-f(X))]。
范围始终在同一宽度D盒内，密度绝对值<=1+beta D。
积分与耦合取inf得到(1+beta D)K W1，无需概率下界。

共同事件度量须与使用的Borel/可测结构相容，并明确有限一阶矩；采用Polish Borel空间是足够实现合同。若两系统readout不同，先做逐事件readout误差分离，不能直接把不同readout差删除后套“同f”。

尖锐例使用P_epsilon在u质量1-epsilon、l质量epsilon；
Q只将低原子移到l+eta。运输上界epsilon eta由显式耦合实现，下界由均值差得到，所以W1恰等于epsilon eta。先令eta趋0，有
(F_Q-F_P)/W1
→1+beta(1-epsilon)D/sqrt(1+epsilon(1-epsilon)D^2)，
再令epsilon趋0得1+beta D。
需D>0；D=0仅有零误差，不称一个非零系数仍有可达到的尖锐例。

同一个共同事件必须含next state与同事件随机费用信息。只在latent坐标估计W1而遗漏成本坐标、STOP触发或不连续readout时，K及事件law前件可能不成立；本稿没有把这类误差凭空归零。

## R5. 历史最优、动作域与单调盒

原V2已把动态规划、正则条件分布、可测近最优选择列为前件，所以不应声称它已无条件证明所有连续历史策略的DPP。V3进一步明确：

1. 真实“全部可达”覆盖声明策略类的所有历史和合法动作，不是仅当前轨迹/有限访问集合。抽象payoff必须在真实推前与模型law的共同支持域上有定义。
2. 真实动作、抽象动作、预算/clock、同事件费用和STOP语义一致；若encoder合并了具有不同合法动作的历史，须另给精确动作对应，当前界不能直接套用。
3. 若要从历史策略sup推到Bellman递推，策略类须允许按后继历史/状态拼接，且原F在全部合法可拼接continuation的共同盒内单调。只核最优点或已选动作不足。
4. 有限历史节点、每节点有限动作的DAG可直接取得最大值并拼接。有限状态加连续动作不自动取得max，也不自动解决可测选择。
5. 共享神经参数限制所有状态动作共同变化时，逐节点自由max可能不属于该参数化策略类；本界不把它自动等同全NN参数最优。
6. 部署策略就是同一hat pi_t(E_t(h))。若控制器另有私人记忆/初始标签，则须显式放入可用状态；不能一面在aliasing下界称“只看z”，一面允许用丢弃的历史选动作。

这些是量词和模型范围，不是为TV路线新加不必要的光滑约束。

## R6. STOP、H及混叠下界

STOP直接取G，因此误差递推为max(epsilon_stop,continue_bound)，没有给STOP多除一个m。无合法continue的节点只取STOP；不调用空law或H逆。有限终端同理。

H比较推导正确：若u,v均在同一个声明逆域I，
|H(u)-H(v)|<=|x-y|+sup_I|H-hat H|，
再除同域斜率下界m。H的A/B误差界4|Delta A|+4|Delta B|利用logcosh(u)<=|u|、|u|<=4，不是机器函数误差资格。

混叠例的均值至少一侧<=mid、F<=均值、H递增及H'<=M，给D/(2M)最坏历史损失，方向正确。
若直接STOP<=H^{-1}(l)，共同单调盒使任何[l,u]内随机continue的F>=l，STOP不能额外抬高受限策略。不能另加一个STOP/continue混合selector H；那是另一评价合同。
同动作两历史点质量TV=1，任一共同模型至少一侧TV>=1/2由三角不等式成立。下界是条件构造，不是当前真实encoder已有观测失败率。

## R7. 数值优化、初态与实际范围

模型内eta_opt必须控制同一个递归目标与部署策略，例如全DAG拼接值带，或在已证明同情景固定law/仿射payoff的阶段内FW界。不能以训练loss下降、固定点critic误差或checkpoint存在替代。

共享mandatory setup可将两系统同一层的价值差除以其m；若setup参数/费用/输入不同，应作为独立误差层保留。初始context分布也必须相同；重新加权容易任务不能由逐点encoder界自动解释。

固定64保存joint DAG、严格H实提升、旧g002机器值和未舍入波形MSE属于不同对象。本次稿件不填任何真实encoder/law/decoder误差数值，也不把旧128 task mixture称为同事件联合law。V3仅修正可用于未来真实输入误差接合的条件定理。

## R8. 交付与未执行项

本批提供V2原件身份、此独立审查、完整V3修订稿及精确文本diff。
根节点仍需审阅V3，随后自行管理普通ref与任何实际资格。
没有新增科学运行或测试计数；没有依赖不可读本地文件来宣称持久化。
