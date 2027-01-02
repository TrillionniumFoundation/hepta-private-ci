# 视频 validation-only 一维 NDU 组合

状态：SOURCE_ONLY。只定义并准备一次保存数据算术，不运行候选、Torch、模型、forward、训练、H/HIA 或原实验，不读取 test，也不改变 Machine32 已冻结权重。本次目标不是部署收益或总体分布保证。

## 1. 输入与目标必须精确同一

audit 完整源包为 Git 403dbdfbf28af0bae350d7fff22a3b2b2f895860；VALIDATION_EXACT_QUADRATIC.v2.py 为15958 B / SHA256 350f9514ec533a7032c0a3f5ce843eb2f6e77db0105b905b08ada156b0034bd4。定义 r=COPY-target、z=STEP100-COPY：

A_i=mean(z²)，B_i=2mean(r*z)，c_i=mean(r²)，
q_i(w)=MSE_i(w)=A_i w²+B_i w+c_i。

B 已包含2，后继不得再乘2。每个 window 平均12288个 RGB 值，34个 window 保持 producer 顺序：第一 capture 的 start0..16，随后第二 capture 的 start0..16。source 从 manifest 取 capture 名；最终绑定须核原 index/capture/window_start，不从文件名猜测。

每条 window 合并4个 horizon 的3072像素；本目标不是136个 horizon 等权 law，也不把 overlapping window 当34个独立样本。这里只把34条保存曲线作为固定均匀经验 law。

binary32 RGB 被精确提升为整数乘2^-149，因此 A/B/c 的约分分母均整除 D_c=12288*2^298=3*2^310。只使用 numerator/denominator 十进制整数字符串；approximate_binary64 不参与选择或符号判断。实际 ABC RESULT 尚未绑定；原训练 RESULT 不能替代它。

固定本次质量目标：
Y_i(w)=-1/4-q_i(w)，w∈[0,1]；
mu(w)=Σ_iY_i(w)/34；
v(w)=Σ_iY_i(w)²/34-mu(w)²；
F(w)=mu(w)-(sqrt(1+v(w))-1)/4。

即 beta=1/4,d=1，仅为本次冻结的经验质量目标。不能隐式带入旧任务的其他 beta、H、费用或 population NDU 语义。d=1 下两种 sqrt 风险归一化相同，不说明一般 d 相同。

## 2. RGB 支持与共同 law

真实 COPY、STEP100 和 target RGB 均在[0,1]，同一输出作凸组合，故 q_i(w)∈[0,1]。共同 Y 盒为[-5/4,-1/4]，跨度1；平移-1/4不改变方差或导数。

核逐 atom 检查 0<=A<=1、-2<=B<=2、0<=c<=1、0<=A+B+c<=1、B²<=4Ac，以及 exact Fraction、512位输入门和原 binary32 分母格。这些代数条件足以证明整个区间 q∈[0,1]：A>=0使最大值在端点；A>0时 Gram 不等式保证全实数非负，A=0时强制B=0。它们不单独证明来自本次RGB；仍需原RESULT/source字节绑定。

w 改变同一 atom 的像素组合，law固定1/34。随机选 COPY/STEP100 或让 law 随w变化，不是本算子。

## 3. 强凹性与唯一最优

设 N=34，C=diag(1/N)-(11ᵀ)/N²，v=yᵀCy，psi=sqrt(d+v)。有
grad_i Phi=(1/N)*(1-beta*(y_i-mu)/psi)，
Hess Phi=-beta*C/psi+beta*(Cy)(Cy)ᵀ/psi³。

Cauchy 给 (zᵀCy)²<=(zᵀCz)*v，因此
zᵀHessPhi z<=-beta*d*(zᵀCz)/psi³<=0。
共同跨度1又给 grad_i Phi>=(1-beta/sqrt(d))/N=3/(4N)。

y_i''=-2A_i，故
F''=y'ᵀHessPhi y'+Σ_i grad_iPhi*y_i''
<=-2*(1-beta/sqrt(d))*mean(A)
=-(3/2)*mean(A)。

mean(A)>0则唯一全局最优；mean(A)=0则各A=0、Gram迫使各B=0，F为常数，COPY最优但不唯一。optimizer_interval只保证含至少一个所选最优；常值时按tie选COPY，不声称[0,0]是整个argmax集合。单调门使用跨度1，不能误用更大盒后漏改系数。

## 4. 精确导数符号与停止方向

mu为二次、v为四次。令 h=mu'(w)、k=beta*v'(w)/2、s=1+v(w)>=1，则 F'=h-k/sqrt(s)。符号由精确有理比较确定：

- h=0：sign(F')=-sign(k)。
- k=0或h、k异号：sign(F')=sign(h)。
- 同号且非零：sign(F')=sign(h)*sign(h²s-k²)。

没有浮点导数判断。exact moment 出现负方差时拒绝，不clip。

若精确 sign(F'(0))<=0，凹切线给 F(w)<=F(0)+F'(0)w<=F(0)。返回 COPY_PROVEN_OPTIMAL、权重0，停止这个固定方向；mean(A)>0时所有w>0严格更差。

若 F'(0)>0，可微性和可行集[0,1]保证存在严格改善的正w。若F'(1)>=0，最优在1；否则二分保持最优在[l,r]。精确导数为0时立即缩成单点。默认40步使非退化 bracket 宽<=2^-40；接口允许1..48，但实际绑定固定参数，不看结果后偷偷改原请求。

有限值包围未分离选点与COPY时保留 POSITIVE_DIRECTION_INTERVAL_INCONCLUSIVE。它不是COPY最优结论，也不是严格改善通过；不自动追加精度、模型或候选。

## 5. 三次根外包与凹切线全局界

仅在COPY=0、STEP100=1、bracket中点三点评价。对s=n/d、S=2^precision，令
k=isqrt(floor(n*S²/d))。
保存 k²*d<=n*S²<=(k+1)²*d；非平方时右侧严格，恰平方时上下根相同。于是sqrt(s)外包于[k/S,(k+1)/S]，恰平方取单点。下根至少1。precision默认64、允许8..80。

根带[rlo,rhi]给
F∈[mu-beta*(rhi-1),mu-beta*(rlo-1)]。
令p0=k_derivative/rlo、p1=k_derivative/rhi，导数带为
[h-max(p0,p1),h-min(p0,p1)]。
无论v'符号如何，方向均正确。

对任意评价点x，若F(x)∈[Lx,Ux]、F'(x)∈[dl,du]，最优已知在[l,r]，则

max F <= Ux+max{dl(l-x),dl(r-x),du(l-x),du(r-x)}。

这是凹切线加区间乘积的四角上界；负位移和负导数都保留。对三条上界取min仍是全局上界。三已评价点选lower最大者，tie取最小权重。因此
optimization_gap_upper_bound=global_upper-selected_lower
>=max_w F(w)-F(w_selected)。

COPY的精确端点证明成立时选0并可记优化误差0，虽然F(0)数值带仍有宽度。这来自次序证明，不是把根宽度抹成0。

正权重严格接受另要求 selected_lower-COPY_upper>0。否则accepted_weight=None，仅保留候选点与INCONCLUSIVE；负结果、未分离结果及原字均保存。

## 6. MSE仅作诊断，不能替代NDU

均值MSE minimizer为clip(-mean(B)/(2mean(A)))；mean(A)=0时取0。只保存于MSE_diagnostic_NOT_selection，不用其选NDU权重。

反例一，各17份：
q0=(1/4+w/2)²，q1=(1/2-w/4)²。
mean(B)=0、mean(A)=5/32，故MSE在COPY最小，任意正w使均值MSE增加。但0处v'=-3/64、s=1033/1024、h=0，
F'(0)=3/(512*sqrt(s))>0。
NDU因减少分散风险而有严格正方向。像素端点可取合法binary32常数，分母格也合法。

反方向，各17份：
(A0,B0,c0)=(4225/16384,-65/256,1/16)，
(A1,B1,c1)=(1/16,1/4,1/4)。
mean(B)=-1/512，MSE有正向下降；但0处h=1/512、k=387/65536、s=1033/1024，
h²s-k²=-133241/2^32<0。
因此F'(0)<0、COPY为唯一NDU最优。不能直接使用audit的MSE DESCENT字段作为NDU方向门。

## 7. Journal、失败和实际绑定

每个atom在校验前挂caller-owned行；A/B/c通过类型/位数门即保存，后续support/Gram失败保前缀。均值/二阶矩数组事先挂载；当前atom、乘积、归一化前缀均可在后续异常后取得。

导数、搜索步、value/root witness、tangent、选点atom都先进入journal再算。复用原Arithmetic的8192位/20000 checked-operation门，不调用原128-atom maximize_output_mixture。位数是算后检查，不声称零临时分配；当前操作数及最后完成操作保留，首错不覆盖。

首次实际尚未运行。owner须先绑定完整ABC RESULT字节pin、source pin、34行identity及原十进制有理数，核读取前后与实际使用pin。完整生产RESULT由owner保留，不只留三列。beta/d、1/34 law、目标和参数不得静默改变。

validation监督target用于开发选择，不能称部署actor可观测信息或独立测试成绩。本模块不读test、不执行NN/forward，不修改任何旧冻结权重。

## 8. 费用、舍入与总体范围

这里只优化保存binary32字的精确实数凸组合。真正机器old+w*(new-old)有舍入，本包没有执行或证明误差为0。

w>0可能启用STEP100分支而发生离散费用跳变。quality的凹函数不能直接当含跳变费用的连续目标。COPY/NN/读取/验证/混合费用应进入另一个真实净值合同，当前fees_included=False。

34条经验law不代表未来视频population，重叠window也不自动具IID性质。没有新训练、STEP100更新、Machine32重选或全局多模态控制完成声明。
