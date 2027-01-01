# 两矩校准的分段指数边界：从逐N并集到log log N

状态：ROOT新的推导补充，待独立审阅；不修改两矩主稿 a57f5b8c9d481da26867a266d7a5a83cd9e99900 的矩域极值与未来漂移条件。没有候选、参考、模型或数据执行。

## 1. 固定参数和有理半径

沿主稿的可预测行访问、R个行、J个数据前冻结函数、Z和Z²两个可观察量，以及访问平均条件矩目标。R、J、0<alpha<=1在epoch数据前固定。主稿逐N并集的时间项是log N；本稿以标准指数超鞅分段法降到log log N，属于既有confidence-sequence技术的有限算术实例，不声称发明一般技术。

对N>=1，置j=floor(log2 N)、n_j=2^j、D0=2^24、D_j=D0*2^floor(j/2)。ell_j是满足下式的最小非负整数：
2^ell_j*alpha_num>=4*R*J*(j+1)*(j+2)*alpha_den。
自然对数log(4RJ(j+1)(j+2)/alpha)<=ell_j。定义
q_j=ceil_sqrt(ceil(8*ell_j*D0²/2^(j mod 2)))，
lambda_j=q_j/D_j，
b_N=lambda_j/8+ell_j/(lambda_j*N)，
e_N=min(1,b_N)。
这些量皆为整数或有理数，不调用浮点log/sqrt；j由正整数N的位长得到。

## 2. 全访问次数覆盖

固定一行/函数/可观察量，原时间轴上
S_t=sum_{s<=t} I_s*(a(Z_s)-E[a(Z_s)|F_{s-}])，
N_t=sum_{s<=t} I_s。
条件Hoeffding引理使
M_t(lambda)=exp(lambda*S_t-lambda²*N_t/8)
成为始于1的非负超鞅。每个确定j的lambda_j在数据前确定。某次N处于[2^j,2^(j+1))且S/N>b_N时，
lambda_j*S-lambda_j²*N/8>ell_j。
Ville不等式使该j的上尾交叉概率<=exp(-ell_j)；下尾用-lambda_j。停止访问或永不达到某N均包含于原时间轴事件，无须条件于访问必然发生。

两个可观察量、R行、J函数、两个符号共4RJ项。并集给出
4RJ*sum_{j>=0}exp(-ell_j)
 <=alpha*sum_{j>=0}1/[(j+1)(j+2)]=alpha。
所以概率至少1-alpha时，全行、函数和全部实际N>=1的两个误差同时<=e_N。截到1时误差本来就<=1；N=0仍未知。不要求事件独立，不覆盖数据后新增函数或未观察反事实策略。

## 3. 速率和量化误差

令lambda_star=sqrt(8*ell_j/n_j)。构造保证
lambda_star<=lambda_j<lambda_star+1/D_j。
第二项ell_j/(lambda*N)随lambda递减，故
b_N<=lambda_star/8+ell_j/(lambda_star*N)+1/(8D_j)。
写t=N/n_j∈[1,2)，前两项为
sqrt(ell_j/N)*(sqrt(t)+1/sqrt(t))/sqrt(8)
 <=(3/4)*sqrt(ell_j/N)。
又sqrt(N)<2^(floor(j/2)+1)，得到
e_N<=min(1,[(3/4)*sqrt(ell_j)+1/(4D0)]/sqrt(N))。
ell_j=O(log(RJ/alpha)+log(j+1))，于是时间项为log log N。D_j随j增长，避免固定lambda量化网在无限N时留下正常数半径。有限实现仍须遵守自身N上限。

本稿不声称所有N都比旧半径更小。直接选用本方案可使用完整alpha；若取两个各用alpha的方案的最小半径，必须分摊失败预算使总和<=alpha，或另证共同事件，不能免费相交。

## 4. 有限整数预算

在1<=R,J<=4096、1<=N<=2^40、0<alpha_num<=alpha_den且二者至多64位时，j<=40，ell_j<=101，因为
4*R*J*(j+1)*(j+2)*alpha_den<2^101。
从alpha_num逐次翻倍至首次达界时，最后左侧<2^102。q_j平方根分子8*ell_j*D0²<2^58，q_j<2^29；应先消去2^(2*floor(j/2))，无需先形成庞大D_j²/n_j。D_j<=2^44，合法最大端点需45位。

半径合并为
b_N=(q_j²*N+8*ell_j*D_j²)/(8*D_j*q_j*N)。
分子<2^99、分母<2^116是保守中间量界。约分与min(1,·)用精确比较。该界不表示32位旧Fraction消费者已支持，也不覆盖任意漂移与h逆。主稿矩累加仍需65/89位，S1²<=N*S2端点需129位。

## 5. 接续语义与已发表来源

新e_N代入主稿的矩区间、同支持子值误差与费用传播，保留其未来漂移、闭盒、固定算子与有限目录条件。平均历史条件矩置信界不是未来条件矩或自然输入净收益证据。有限资格须检查j切换、首次位移达界、最小整数平方根、最大位宽、预算中断和原始记录身份。统计覆盖证明与实测覆盖频率分开记录。

已核对的相关已发表来源：
1. Howard, Ramdas, McAuliffe, Sekhon (2021), Time-uniform, nonparametric, nonasymptotic confidence sequences. The Annals of Statistics 49(2), 1055–1080. DOI https://doi.org/10.1214/20-AOS1991 。作者发表列表 https://www.stevehoward.org/ 。一般指数超鞅与分段思想为理论背景；上述常数、整数接口和两矩NDU组合在本稿逐步推导。
2. Mineiro, Howard (2023), Time-uniform confidence bands for the CDF under nonstationarity. NeurIPS 36. 正式页 https://proceedings.neurips.cc/paper_files/paper/2023/hash/148bbc25b934211d80435b5cad5a7198-Abstract-Conference.html 。该文以平均历史条件CDF为目标；这里仅校准两个冻结有界函数，不复述完整CDF算法，也不承诺任意非平稳实例都产生非平凡界。

当前全文是待交叉审阅的推导；候选、参考、模型、数据执行均为0。
