# 固定静态八行的共享文本头：实数可达性与有界候选

状态：新纯证明与标准库Fraction候选源码。没有读取银行、joint RESULT、eval或真实特征数组，没有运行模型、Levenshtein表或线性求解器；不修改当前single-j、all-nine或训练checkpoint。

## 1. 真实接口和输入条件

natural400_heads.py以同一个16维完整状态readout f_i计算raw=f_i W_head^T+b_head。文本16448个raw重排为(64,257)，不经过tanh；natural400_media.compose在missing位置j只对head_rows[0][j,33:127]取argmax并加33。原W/b盒均为[-4,4]。

当前独立natural400_composed.forward从真实StateWords先调用readout.forward，随后使用同一raw=x@W^T+b文本算式，并将readout.output与head_tape.features逐字绑定；没有把旧generic heads.forward的较窄feature范围直接扩成新来源域。随附构造仍只接声明的保存词，不能代替这条来源认证。

所以固定一个合法missing字节位置j，需要编辑94个消费行，每行16权重+1偏置，共1598词。物理行索引为257*j+c，c∈{33,…,126}；理论矩阵列c−33对应该行。其余163个logit不参与该位置决策，其他位置及其他模态保持原字。此处不存在文本tanh或sigmoid反演。本片允许直接替换这1598个参数，只有原绝对盒约束；它不是旧单像素17词编辑，也不自动满足相对当前权重的步长或logit trust约束。若另外要求信赖域，应另证该域可达性，不能沿用定理1。

沿当前text_replace_cohort.admit_rows合同：恰好8个训练行；同一预先固定j在每行均missing；当前位置码属于ASCII33…126；当前/观测bytes长度相同；可见bytes原样。目标可为多字节UTF-8，长度可以不同。使用UTF-8原字节Levenshtein，text_q=1−distance/max(1,n,m)，不能把Unicode字符索引误作byte offset。当前有界文本长度≤63，所以0≤j<63。

正式reader仍须绑定同一个current owner、八行顺序、完整已付费static硬输出、post-generation目标读取、固定费用，以及实际消费的16个feature词。纯数据标签不提供这些认证。未来若搜索多个位置，必须另列全部提案与成本，本片只处理固定一个j。

## 2. 独立标签与共享可实现性

第i行当前文本为X_i，目标为Y_i，当前位置码a_i^0=X_i[j]。令X_i^(a)只替换这一ASCII字节，定义
 d_i(a)=Lev(X_i^(a),Y_i),  m_i=max(1,|X_i|,|Y_i|).
单字节替换使m_i不随a变化。a_i取94个d_i的最小者；固定tie可为“当前码已最优则保留，否则最小ASCII码”。包含当前码意味着
 q_i,new^text=1−d_i(a_i)/m_i ≥ q_i,old^text.                 (1)

目标用于离线训练/评分；推理头只接features。独立选择八个标签本身并不证明一个共享头可实现它们。

令phi_i=(f_i,1)，Phi∈R^(8×17)，Y∈R^(8×94)满足Y_(i,c)=1[c=a_i−33]。假设rank(Phi)=8。则G=Phi Phi^T严格正定，且
 W_star=Phi^T (Phi Phi^T)^(-1) Y,   Phi W_star=Y.             (2)
令T=max|W_star|。Y非零，因此T>0。选
 alpha=min(1,4/T)>0,  W=alpha W_star.                        (3)
全部1598个W词在[-4,4]；第i行winner为alpha，其余93项为0，唯一argmax为a_i，实数margin恰为alpha。

**定理1。** 固定八行、同一静态feature、纯实数线性头下，满行秩足以让原参数盒中的一个共享头实现任意94类标签向量，尤其式(1)的逐行最佳字符。

证明就是右逆恒等式与共同正缩放；偏置也参与缩放和盒约束。无需为每行另造参数。若还要求预定margin≥m>0，则必须另验alpha≥m，满行秩本身不够。这与此前“大固定margin被盒排除”不矛盾；分类可以缩小logit而不改argmax，指定像素码却通常不能任意缩小tanh前logit。

## 3. 身份与费用

这里只改文本头行。原静态features的encoder、初态/完整state、readout计算不依赖此head block，故数学features仍为f_i。但是head/core owner的seal必须重建，不能复用旧HeadTape或旧owner identity。

后续实际必须核新消费feature词与声明输入相符；batch划分或环境重算差异不能用实数等式抹掉。既有static/dynamic forward都记录root actor，不能因提案使用旧features就将其工作改为0。离线求解、转换、验证及失败都是新增费用；完整static硬生成仍用原15单位加setup/copy合同。

## 4. 联合质量、CE和受限最优性

固定其他三模态quality。令u为text quality，m=min(q_image,q_audio,q_video)，S为其他三项之和。原joint评分为
 gross_i(u)=(u+S)/8+min(u,m)/2.                              (4)
它对u严格单调；对于Delta_q≥0，
 Delta_gross=Delta_q/8+
   [min(u+Delta_q,m)−min(u,m)]/2,
 Delta_q/8≤Delta_gross≤5Delta_q/8.                          (5)
只有text在整个变化区间始终为最小模态，增量才恒为5Delta_q/8；跨min切换用完整式(5)。

原费用c_i不变，r_i=gross_i−c_i，eta>0，context先验kappa_i>0且和1。每行改进非负时
 M_new=Σ kappa_i exp(−eta(r_i+Delta_i))≤M_old,
 CE_new≥CE_old.                                            (6)
只要至少一行Delta_i>0就严格。这里是固定经验cohort和完整联合target的结论，不是把四模态假设独立，也不是CE算术平均。

令pi_i=kappa_i exp(−eta r_i)/M_old，则
 CE_new−CE_old=−eta^(-1)log(1−Σpi_i[1−exp(−eta Delta_i)]).
若L≤r_i≤U且某行改进至少d>0，有正下界
 −eta^(-1)log(1−kappa_i exp(−eta(U−L))[1−exp(−eta d)]).
这里只给公式，没有新银行代入；严格改进不等于达到任意预设margin。

**定理2。** 在定理1假设下，构造的共享头在“只编辑该位置94个head行、盒[-4,4]、实数argmax、其他feature/输出/fee不变、原八行经验law”的子类中同时使所有行joint quality最优，故使此子类pooled CE最优。

证明：任一该子类头只能为每行选择ASCII94中的一个码，不可能比d_i的最小值更小；式(4)严格单调。本构造同时实现八行最小值，因此同时达到逐行和整体最优。它不是全网络、多位置、不同生成器或总体输入分布上的最优性。

对原static语义，不能额外插入C0节点改变时间/偏好合同。更不能将结论直接推广到dynamic全局NDU：八个静态features不覆盖全部21个动态节点，新头可能改变那些节点的质量。用于dynamic须重新核完整C0、路径费用和外部门。

## 5. Rank不足与条件数

满行秩只是充分条件。标签全相同时，常数bias即使rank=1也可实现。更一般可研究
 phi_i^T(w_(a_i)−w_c)>0 (全部c≠a_i), |W|≤4
的多类严格分离；rank不足不自动排除它。相同feature而要求不同唯一标签则确实不可同时实现。

本候选若发现Gram奇异、bit/operation域耗尽或转换margin消失，只能报告此构造不适用/未完成；不能宣称整个共享头或CE/NDU可行域为空。精确满秩必须从保存F64词的有理值或有效区间证明得到，近似SVD阈值、正近似det不够。Gram会平方条件数，不能将普通浮点normal-equation求逆当稳健实现证明。

实数有||W_star||_F≤sqrt(8)/sigma_min(Phi)，故alpha≥min(1,4sigma_min/sqrt(8))。这是解释性的界，本片未算当前sigma_min，也不把近似SVD当其严格下界。极小sigma_min可使alpha很小。

## 6. 从有理计划到实际F64

令W_hat为还原后的F64词。仍核全部词有限且在盒内，使用保存feature词的精确有理值计算ell_hat=Phi W_hat，并核每行winner margin。margin≤0时不采用；不能继续使用未还原W的alpha。

即使ell_hat间隔正，也不自动证明NumPy/BLAS输出一致。若有独立有效的实际计算误差|Lmachine−ell_hat|≤epsilon_(i,c)，足够条件是
 ell_hat_(i,a_i)−ell_hat_(i,c)>epsilon_(i,a_i)+epsilon_(i,c)
对所有对手成立。亦可由参数转换r_(i,c)=Σ|phi_(i,k)| |W_hat−W|_(k,c)将alpha减去两项r，再比较machine误差。

一般gamma_n估计只有在实际运算次数/结合顺序、舍入、underflow/overflow、输入词误差合同全部成立时才能使用；本片不替原BLAS杜撰这一合同。小residual、float转换成功、软头FD都不是整图IEEE证明。最终仍以真实head/argmax/序列化原件核计划码，不能把soft提案改善当hard改善。

## 7. 有界实现与失败含义

随附text_interpolation_candidate.py只有两个source-only纯函数，不提供银行读取器或执行器。

exact_plan接8×16 canonical有限F64 hex词、8个ASCII标签和固定j；转精确Fraction并补1，构造8×8 Gram，行交换Gauss–Jordan求逆，独立乘回核逆，再构造右逆、label列聚合、共同缩放，直接核全部8×94等式。公开dataclass或dict不视作不可伪造owner；原feature/标签/计划来源必须由调用者独立认证。

固定named arithmetic cap65536、结果bit cap65536；input16维feature的额外提案准入是有限且绝对值≤2。这个上界只是本构造的输入域，不替代natural400的来源/质量准入。完整实数成功的named算术上界34599：Gram2176、逆128除法+1792乘减、逆验证1024、右逆2176、label聚合136、alpha除法1、缩放1598、全等式检查25568。跳过零消元系数会减少实际次数。这不是全部bigint/比较/转换/存储或硬件费用计数，未来需另冻实际CPU、内存和完整保全预算。

缺失pivot时明确返回此构造未满足满行秩，不报告共享分类无解；算术cap在操作前拒绝，位长cap在运算完成后检查并保留真实超界返回。两者都不构成CE不可行证明。

rounded_plan先从原feature/标签重新核exact witness，转换1598词，逐字检查有限与盒，再以还原词的精确有理值核8×94输出和744个winner差。其named算术至多51880，也受65536门。舍入后margin不正则返回不采用状态，无隐式调参/缩放重试。即使margin为正也不认证实际BLAS误差，返回candidate_adopted=False。

接口要求每个完整阶段返回经retainer保全，事件名允许重复但必须附单调序号、绝不覆盖；失败前已完成阶段和触发的算术域/预算返回必须保留。当前代码没有逐个保存全部内部Fraction算术返回，不能将stage日志叫完整primitive trace。结果可能含大有理数，不能直接套已有小型JSON门或省略字段。外部retainer的短写、fsync、完整读回、CPU/AS/实际归档与故障退出尚需独立冻结；本片没有运行这些函数，也未证明任意retainer诚实或持久。source-only候选不是现成执行资格，下一协议应先固定小型正确/奇异/舍入坍塌/预算/保存失败案例及全部成本，再允许真实修改。

## 8. 实际接受与包含关系

未来必须先封存current static owner、原C/B、完整8行原输出与固定j。求解和转换只产生一个未采用候选；新owner只改1598词，其余参数和source law不动。保留全部失败与离线工作，不将理论构造计为免费部署。

随后至少执行一整批新的paid static8硬生成，保持target-free compose和post-generation评分时序；核实际码等于计划码、其他bytes/模态及visible部分不变、source/feature/未编辑词/fees正确。再执行预冻结的F64全8CE/NDU和margin门，以及如该profile要求的26个严格有向enclosure，对current exact law、历史C exact law和B_word分别判断。区间相交或硬门失败时保留原owner。

理论(1)—(6)只转移到正确实现的实数子类；不把F64 B_word等同历史真实CE，也不把完整硬验收替换成soft margin检查。旧B、同generator静态比较器、原all-nine合格完整模式是各自独立入口；只有显式保留它们的并集选择才有旧菜单弱不降。训练checkpoint、原失败和旧selection不改写。

本片的“一个位置、固定features、八行”精确实数最优，不代表整网/全局递归NDU最优或样本外保证。若以后在dynamic部署新head，必须另行验证全部动态后继的真实质量、C0、费用及外部门，不能借八个静态标签自动过关。

