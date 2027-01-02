# 有限样本矩、真实费用区间与序列控制 gap

状态 SOURCE_AND_PAPER_ONLY。未执行模型、求解器、回归或 CI；冻结七例未改。本稿为完整理论快照，不是实际校准记录。

## 0. 已有结果与本稿增量

已全文读 Training_Weight_Editing_Inference_Contract_R399_V2_ZH.md，blob 1eaf7135159458f84330b7bfc300093f8534ea84，13387 B / 6b9c427d08231074dbb4ac3083cc1835f986951df0c5f3de4a6f750cff82496e；并复核已发布 sequence_cell_control.py、sequence_information.py 和 ADAPTIVE_COVER / 二次剩余项证明。

固定辅助参数的成对 Hoeffding 门、同类 B+2E、动作 TV 的 Kq_dist、二次表示和 sequence DP 均为既有结果，不计作新贡献。本稿补 E 的来源：终值两矩统计误差、真实费用测量区间、模型拟合残差、部署矩漂移，以及有限候选复用数据与自适应生成的边界。

当前源码的 physical_information_admitted、physical_law_admitted、action_completeness_admitted、paid_cost_admitted 仍为 false。本文不会用一份算术报告改变这些实际状态。

## 1. 两矩误差的显式 NDU 模量

固定同一目标/任务 law/版本、beta>=0、delta>0、同一策略类 Pi。真实 Y_pi 与参考 Ybar_pi 均位于同一 [L,U]，其中 L=support_low、U=support_high。令

    D=U-L, h=(L+U)/2, Vmax=D²/4,
    mu=EY, q_h=E[(Y-h)²], v=q_h-(mu-h)²,
    J=mu-R_delta(v),
    R_delta(t)=beta*delta*(sqrt(1+t/delta)-1).

h 是固定支持中点，不是当前样本均值。mu、费用和 solver gap 都是终值单位；q_h、v、delta 是其平方单位；beta 是倒数单位。

若 |mu-mubar|<=e_mu、|q_h-qbar_h|<=e_q，则因两个中心均值绝对值<=D/2，

    |v-vbar|<=e_q+D e_mu.
    e_v=min(Vmax,e_q+D e_mu).

可先将 e_mu、e_q 分别裁到 D、Vmax；依据是双方合法支持的矩范围，不是任意负方差裁零。

R_delta 单调、凹且从0开始。对 x>=y>=0，

    R_delta(x)-R_delta(y)
      = beta*(x-y)/(sqrt(1+x/delta)+sqrt(1+y/delta))
      <=R_delta(x-y)<=(beta/2)(x-y).

因此

    |J-Jbar| <= E(e_mu,e_q)
      := e_mu+R_delta(e_v)
      <=(1+beta D/2)e_mu+(beta/2)e_q.                 (1)

不需要 beta D<=1。第一式保留 delta 和方差范围；第二式无需根。已知更紧的方差区间可进一步收紧，但样本方差不能未经证明充当总体方差下界。

若只有原始二阶矩 s=EY² 的误差 e_s，则安全替代是

    |v-vbar|<=e_s+2 max(|L|,|U|)e_mu.

将两个独立原始矩误差盒转换为 q_h，仅给 e_q<=e_s+2|h|e_mu，代回与该式一致。中心化的统计优势需从同一原样本直接计算 (Y-h)² 或保留联合关系，不能只改名称缩小误差。

## 2. 固定有限候选与共享评价场景

条件于训练和候选冻结历史，Pi={pi_1,...,pi_K} 为固定非空有限类。每个样本行有完整向量 (Y_{1,i},...,Y_{K,i})；行间 iid 来自同一冻结任务 law，同一行跨策略允许任意相关/共同随机数。各列分别满足所需 iid 条件也足够。每列必须对应其完整策略，单一行为策略轨迹不能自动作为其它策略的无偏列。

取固定 n>=1、alpha∈(0,1)，全部 Y∈[L,U]。定义真实但可能未测全的经验矩 mu_emp、q_emp，并令

    t=sqrt(log(4K/alpha)/(2n)),
    r_mu=D t, r_q=Vmax t.

均值变量跨度 D，中心平方变量跨度 Vmax。每个双侧矩事件失败概率<=alpha/(2K)，对2K项联合得概率>=1-alpha的同一事件：

    对全部j：
    |mu_j-mu_emp,j|<=r_mu，
    |q_h,j-q_emp,j|<=r_q。                           (2)

可把半径分别裁到 D、Vmax。在该单一事件上，任意反复查看、排序、选择这 K 条固定策略都合法，无需为每次选择新扣 alpha。跨候选共享样本不妨碍 union bound。

无其它误差时，(1)给

    E<=(D+5 beta D²/8)t,
    或 E<=Dt+R_delta(min(Vmax,5D²t/4)).             (3)

此处的有界变量指数估计是既有工具；新接合是共同 Pi 的两种终值特征及下述测量/训练残差，不将 Hoeffding 本身称作新定理。

## 3. 实际费用只知区间时的样本矩

每条真实尝试 (j,i) 的净终值有正确区间 [l_i,u_i]。例如质量 Q 精确、费用 C∈[Clo,Chi]，则 Y∈[Q-Chi,Q-Clo]；质量也不确定时同时扩大。单位转换、费用阶段和执行身份必须已绑定。与共同支持相交为空是冲突，不能任意取点。

选择任意 anchor z_i∈[L,U]，可依赖全部数据，但它只是估计中心，不是实际付款记录。令

    c_mu,j=avg_i max(|l_i-z_i|,|u_i-z_i|),
    c_q,j=avg_i sup_{y∈[l_i,u_i]}
                      |(y-h)²-(z_i-h)²|.              (4)

第二项只需 l_i、u_i 和区间含 h 时的 h 三点；c_q,j<=D c_mu,j。逐路径有

    |mu_emp,j-avg z_i|<=c_mu,j,
    |q_emp,j-avg(z_i-h)²|<=c_q,j.

将其与(2)组合，得到

    |mu_j-muhat_j|<=r_mu+c_mu,j,
    |q_h,j-qhat_h,j|<=r_q+c_q,j.                      (5)

统计事件作用于真实未观测样本 Y，随后用区间代数转到 anchors；因此不要求数据依赖 anchors 本身 iid。anchors 构成合法经验 law，其方差自然非负。

本模式只需实际采样 law 下每条样本的正确测量区间；不另假未来 proxy 的逐路径费用误差等于样本宽度。总体联系来自真实样本的 iid/目标 law 条件和共同支持。评价与部署 law 不同则另加下一节的漂移项。

所有原尝试必须保留。失败、超时、UNKNOWN 和未决费用不能按结果删除；不存在的任务不能伪装成样本。异步完成顺序不能代替事前尝试索引。固定 n 的半径不自动适用于结果依赖的停止点。

成本 None 若有独立成立的真实成本上界或完整净支持，可保留宽区间并承担宽度；没有界则不能输出净目标数值保证。质量代理必须另标目标，不可填paid=0后借用净值名称。成本区间若仅以概率1-alpha_cost同时覆盖，与(2)联合失败概率<=alpha+alpha_cost，无需独立。样本最大值没超界不是未来有界分布的证明。

## 4. 当前训练到求解器还缺的统一拟合项

(5)只比较真实 law 与样本 anchor 的经验 law。sequence solver 使用拟合参考树，二者并不自动相同。对每条同类策略，必须有

    |mubar_j-muhat_j|<=f_mu,j,
    |qbar_h,j-qhat_h,j|<=f_q,j.

若评价 law 与部署 law 不同，另给统一矩漂移 b_mu,j、b_q,j；此时第2—3节的 mu、q 指评价 law，b 界部署矩与评价矩之差，双方仍须同一共同支持。同 law 时 b=0 来自身份接合而非缺省。真正进入(1)的是

    e_mu,j=r_mu+c_mu,j+f_mu,j+b_mu,j,
    e_q,j =r_q +c_q,j +f_q,j +b_q,j.                    (6)

r是统计，c是本批真实尝试测量区间，f是模型与经验矩的差，b是评价到部署的差。这些来源不能互换。

只有参考树严格表示同一批完整共同场景、同一信息权限下每条策略的 anchor 终值时，完整结构身份才能给 f=0。训练 loss 小、模型输出了矩，或仅选中策略通过验证，都不能对整个 Pi 设 f=0。

若只检查有限完整候选，保证只覆盖这些候选。若模型由同一评价集拟合，只要真实策略函数类已固定、事件(2)覆盖全类，模型的数据依赖本身不破坏代数；但仍要有 f，且不能改变策略的信息、动作、预算和执行含义。

完整自由信息类的两矩不能从少量行为策略轨迹自动获得。另有证明的统一核估计、有效反事实生成、带覆盖条件的离策略估计等可以提供该连接，但需要各自来源。union bound不创造不存在的反事实样本，也不把标签相同的物理动作自动变成同一 law。

## 5. 当前 solver gap 的正确消费

参考模型原件须给出同一个 Pi 上

    L_oracle<=Jbar(pi_selected),
    U_oracle>=sup_{pi∈Pi}Jbar(pi),
    B=U_oracle-L_oracle>=0.

在(6)与(1)同时成立时，逐策略比较得

    regret_phys,Pi
      <=B+sup_{pi∈Pi} E_pi+E_selected.                 (7)

统一 E 时为已有 B+2E。这一组合原则不计新贡献，新增的是可审计的 E 分解。

source字段：
    L_oracle=returned.global_lower；
    U_oracle=returned.global_upper；
    B=returned.gap_upper；
    selected=returned.selected_policy。

必须绑定相同输入树、信息分组、源码版本和 selected policy。正常 CELL_BUDGET_LIMIT 可以有有效粗 B，不能称请求容差通过。FAILED 中的未完成最大值、partial child 或单个局部 upper 不是全局上界；若消费失败前完整 snapshot，须另核完整 cut 和 incumbent身份。B已含该模型上的求解/覆盖误差，不重复添加同一个gap。

若所有有限候选已经有物理区间 [Lj,Uj]，另一界 max_j Uj-L_selected 本身已含选择不足，不再机械加同义 B。更大物理策略类仍需旧 A_class；后续蒸馏仍按旧合同处理。同一误差不能重复当作两个新增改进。

### 样本量和误差底

若统一 u_mu>=c_mu+f_mu+b_mu、u_q>=c_q+f_q+b_q，则

    regret <= B
       +2(D+5 beta D²/8)*sqrt(log(4K/alpha)/(2n))
       +2(1+beta D/2)u_mu+beta u_q.                    (8)

若事前有确定 Gamma>=B+2(1+beta D/2)u_mu+beta u_q、目标epsilon>Gamma，充分条件为

    n >= 2(D+5 beta D²/8)² log(4K/alpha)/(epsilon-Gamma)².

该式未启动采样。费用、拟合或部署误差底不会因 n 增大自动消失。数据后得到的 Gamma 可解释固定n结果，但不能据它任意停止并自动沿用 fixed-n 概率。

## 6. 自适应候选的三种合法模式

### A. 固定有限全集内选择

Pi在评价数据前固定，或只依赖独立训练历史。事件(2)已覆盖全类，最终选择可任意依赖评价数据。若只搜索子集且 B只对子集成立，(7)也只比较子集，不省略遗漏类缺口。

初始任务混合比例、目标/费用单位、信息权限必须一致。按输入路由是另一条完整策略，只有它也在Pi中才被覆盖；各候选边际score不等于任意新路由的score。

### B. 不断生成新候选

第k条候选可依过去记录，但须在自己的新评价批次前冻结。条件于历史，用同一目标law的新iid样本，分配可预测alpha_k且sum alpha_k<=alpha_total。条件失败界经条件期望和union bound，覆盖全部已产生候选。最后可按记录选择；比较对象是实际完整评价的候选集合，不是所有潜在NN权重。

这复用既有“新样本+预算”的原则。用同一批数据任意生成新候选，再只按最终记录的K套(2)，不成立。

若样本数/查看时刻也自适应，可事前分配alpha/[n(n+1)]，例如两矩半径使用log(4K n(n+1)/alpha)，得到全n事件；或使用已有证明的confidence sequence。fixed-n不能无代价变optional stopping。

### C. 同数据上的连续或大类搜索

一种明确但强的经验过程前件是预先固定的终值函数类具有N个固定代表组成的共同场景sup-norm rho-cover：

    每个pi存在j：
    sup_omega |Y_pi(omega)-Y_j(omega)|<=rho.

代表不依赖当前评价数据、全在共同支持内。对N个代表建立(2)。真均值与经验均值相对代表各差<=rho，中心二阶矩各差<=D rho，于是全类同时

    |mu_pi-mu_emp,pi|<=r_mu(N)+2rho,
    |q_h,pi-q_emp,h,pi|<=r_q(N)+2D rho.                 (9)

随后加入(4)—(7)的测量/拟合/部署项。该事件覆盖全类，因此选中策略可依赖数据。本稿没有证明当前NN具有该cover。

平均训练误差、参数距离或有限训练点近似不能替代sup_omega。离散路由、reset、固定激活费和预算阈值可使小参数变化产生非小终值变化。未经统一复杂度、cover或稳定性证明，任意同保留集权重搜索没有该保证。

## 7. 部署 proxy 的费用误差是另一模式

本节与样本测量区间是不同的连接方式，不能对同一成本重复扣两次。若求解/评价针对Ytilde，真实Y=Ytilde-e_C，须有同概率空间联系。

|e_C|<=c_inf逐路径时：共同支持及beta D<=1给已有1-Lipschitz界，|Delta J|<=c_inf。无该门时，去均值投影P与
sqrt(delta+VarY)=||(sqrt(delta),PY)||_2
给

    |Delta J|<=E|e_C|+beta sqrt(delta)||e_C||_2
              <=(1+beta sqrt(delta))c_inf.

若只有E|e_C|<=c_1，但双方同一支持，还可用|Delta q_h|<=D c_1，得到c_1+R_delta(min(Vmax,2D c_1))。|E e_C|小不等于E|e_C|小。

更精细地，若e_C∈[ell,u]逐路径，beta D<=1，沿Y_t=Ytilde-t e_C的导数权重

    1-beta(Y_t-EY_t)/sqrt(1+Var(Y_t)/delta)

非负且期望1，积分得 J(Y)-J(Ytilde)∈[-u,-ell]。不需把平移后的变量移出共同支持误用单调性。

若proxy的统一统计/模型误差为epsilon_j，则物理值在
[Jbar_j-epsilon_j-u_j, Jbar_j+epsilon_j-ell_j]，
所以

    regret <= B+max_j(epsilon_j-ell_j)
                +epsilon_selected+u_selected.           (10)

统一时为B+2epsilon+(u-ell)。共同确定费用误差ell=u=c精确抵消，不能误扣2|c|。共同随机费用通常不能从风险中删掉，因为与质量的协方差随策略改变。beta D>1时有符号单调式不适用，须回到幅度/矩界。

## 8. 有理 witness 的消费接口

统计语义不能由verified=true字段证明；给定明确前件，所有数值界可用有理见证核对，不调用浮点log或新候选sqrt。

固定K,n,alpha，给整数q>=0、有理t>=0，核：
    2^q*alpha>=4K；2n*t²>=q。
由e>2，两个矩的联合失败预算<=alpha。这比最紧log半径稍宽，但仅需整数/有理比较。alpha须固定或符合可预测预算合同，不能结果后改置信度。

算(1)时给u>=1且u²>=1+e_v/delta，得到
E_upper=e_mu+beta delta(u-1)。
也可不用根，直接使用线性界；两个数值界来自同一统计事件，已验证后取min不新增失败预算。它不同于无联合覆盖的统计区间任意取交集。

合法参考矩须满足：
    L<=mubar<=U；
    (mubar-h)²<=qbar_h<=Vmax。
它们应来自同一声明law/策略，而非分别优化的两个critic。负方差点输出不能裁零后冒充原solver的目标。

最小请求包含：
1. objective_family=global_terminal_NDU、目标/任务law/单位版本、beta、delta、support_low/high；
2. 完整policy_class身份、K、候选冻结时间/信息权限/可行性映射；
3. 样本模式、固定n或全时预算、alpha、q/t见证、原尝试ID；
4. 每条尝试的净值区间、anchor及质量/费用来源身份；不接受None隐式0；
5. 原始anchor矩、参考模型同策略矩、f和b的统一来源及范围；
6. 原oracle源码/输入/完整覆盖身份、L_oracle/U_oracle及selected；
7. 可选风险根上界有理witness。

处理顺序：
- 先把完整请求/当前阶段挂caller-owned journal；
- 核精确有理类型、分母正、支持/目标/计数/身份；浮点/Bool伪整数拒绝；
- 逐原尝试先保存身份和输入，再算(4)的完整当前前缀；
- 完成所有行后才形成经验矩与测量宽度；
- 核参考矩可行性与同模型身份，形成(6)，不让平均训练loss替代统一f；
- 核统计witness和风险witness，形成每策略E；
- 核同一Pi上的完整oracle gap，最后计算(7)；
- 返回所有误差分量、置信预算、所比类与未闭合物理前件。
中途失败保原请求、当前操作数、已返回结果与首错；不得把未完成类的最大值当全类上界。

若只持有部分候选实际矩，输出范围必须缩到这些候选，且不能继续消费针对另一完整类的B。若不能证明测量/采样/拟合/部署前件，最多返回明确条件算术界；不升级paid_cost_admitted或physical_law_admitted。实例caps需随未来源/输入固定，不继承旧256bit/8192或其它无关执行合同。本稿没有创建新consumer实际或新资格菜单。

## 9. 完整反例与必要边界

### 9.1 同数据造两个候选不能按K=2收费

X均匀于[0,1]，样本集合S有限。评价后创建策略Y_S(x)=0若x∈S，否则-1；另固定基线-1/2。经验Y_S恒0，真实Y_S几乎处处-1，双方方差均0。经验选择它而真实遗憾1/2；n任意大都如此。最后只记录2条候选不能使用固定有限类的logK半径。整个预先函数类及其复杂度必须覆盖这一选择。

### 9.2 只验证赢家不足以给优化遗憾

两确定策略：参考值为(-1/2,-1)，真实值为(-1/2,0)。参考oracle精确选第一条，B=0，选中策略误差也0，但真实遗憾1/2。缺的是另一条策略的统一误差，不能只扣E_selected。

### 9.3 成本均值不能决定风险

质量Q=0，实际成本C为0或1各半，proxy成本恒1/2。均值成本完全相同，但真实净值Y∈{0,-1}有方差1/4，proxy净值恒-1/2。NDU相差R_delta(1/4)>0（beta>0）。|E(C-Cproxy)|=0不能当作费用误差为0。

更强地，质量Q和成本C边际均为公平Bernoulli。联合law一为C=Q，净值恒0；联合law二为C=1-Q，净值为±1。所有单独一二阶矩相同，净值风险不同。必须保质量/成本同场景配对或交叉矩。

### 9.4 共同随机费用不能从所有策略中删除

令C为0或1各半，beta=delta=1；两质量策略Q0=2/5、Q1=C。忽略费用时J(Q0)=2/5>(3-sqrt5)/2=J(Q1)。扣同一个实际随机费用后，Q1-C恒0，而J(Q0-C)=9/10-sqrt5/2<0，选择反转。两比较的各自共同支持跨度均1、beta D=1，仍不能以“共同费用”删除协方差。

### 9.5 删除UNKNOWN会改目标law

Y为0或-1各半，-1的结果全部未决。只留完成的0会给经验值0；真实J=-1/2-R_delta(1/4)。正确做法保原分母和未决区间，不能把完成样本当原law的iid样本。

### 9.6 非单调域不能用费用的有符号平移界

若beta D>1，降低高收益场景的payoff可以压低风险并提高J。例如beta=4、delta=1，原Y∈{-1,0}各半，向高值场景追加1/2费用得到{-1,-1/2}。旧J=7/2-2sqrt5，新J=13/4-sqrt17，后者更高。故“增加费用必降J”依赖单调门；幅度/矩误差界仍可用。

### 9.7 当前teacher没有获得物理校准信用

模型树的共同支持、完整信息类和精确gap是声明模型内事实。当前尚未交付全Pi物理两矩样本、费用区间owner、真实law/单位、uniform拟合残差或部署漂移界。本文完成条件证明和消费合同，不声明这些缺口已经被实际数据填平。共享NN、期望预算或信息类改变均须另证；未知类缺口不能填0。

## 10. 源码接点与不重复范围

sequence_cell_control的_cell只从完整optimize_sequence返回值形成H，_snapshot核完整cut，_result保存global_lower/global_upper/gap_upper及selected_policy；这是(7)的模型gap入口。其物理admission字段均false，消费器不能仅因B有值而翻转。

sequence_information用同一Arithmetic、完整chance-only系数和共享信息action标签恢复合法策略。它避免隐藏信息泄漏，但不证明真实encoder、费用或真实转移与声明树一致。

已发表训练合同式(4)—(6)针对固定pair的编辑验收；本稿两矩区间可提供其中总体值/旧gap的独立误差来源，但没有变更已冻MM/HIA门或把全局优化遗憾界冒作某次编辑一定接受。原动作TV蒸馏B+2E+Kq_dist也不重新计为新结果。

完整快照保留本稿、来源V2全文、sequence两源、既有证明与来源scope。全程0新科学/回归/CI/远端执行。
