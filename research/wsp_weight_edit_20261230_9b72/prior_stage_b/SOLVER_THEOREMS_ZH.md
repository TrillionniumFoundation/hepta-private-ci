# 语音末层共同缩放：解析凹性、精确矩与全局误差界

## 1. 对象与全局凹性

本稿是执行前数学与算法设计，不包含新模型运行或候选效果。固定原四个最终 checkpoint；只允许同一 k∈[0,1] 同时缩放 speech decoder.2 的 W、b。上游参数、image 终值、原64条 TRAIN speech 目标/长度及128点等权经验律固定。选择 k 不读取 VAL/TEST。

阶段A捕获实际原 FP64 Linear 的 z、h，并把每个有限 binary64 z 视作精确实数。本文目标是该捕获 z 定义的实函数；写入 round(kW)、round(kb) 后的原 Linear 必须另做实际回放，不能预设为 k z 的位级实现。

目标 t 为原 int16/32768。逐有效 z 要求 |z|≤A64，其中 A64=Σ(n=0..63) 3^(-2n-1)/(2n+1)<atanh(1/3)，余项上界3^-129/[129(1−1/9)]。所以全部 k∈[0,1] 都满足 |tanh(kz)|≤1/3；资格用精确有理数检查，不能以舍入输出替代。

固定有效长度 L>0，定义

\[
Y_i(k)=-1/4-\frac1{2L_i}\sum_{j<L_i}(v_{ij}-t_{ij})^2,\qquad v_{ij}=\tanh(kz_{ij}).
\]

\[
Y_i'=-L_i^{-1}\sum(v-t)z(1-v^2),\quad
Y_i''=-L_i^{-1}\sum z^2(1-v^2)[1-3v^2+2tv].
\]

|v|≤1/3、|t|≤1 时括号至少1−3v²−2|v|≥0，故Yi凹。image的64个Yi为原checkpoint保存且重新绑定的精确binary64常数。

共同目标使用原存储 beta 的精确实值3602879701896397/36028797018963968，delta=1、rate=0、pi=1/128；不是名义1/10。令 mu=ΣpiYi、V=Σpi(Yi−mu)²、S=sqrt(1+V)，F=mu−beta(S−1)。F对Y凹。真实终值在[-9/4,-1/4]，故|Yi−mu|≤2、V≤1，wi=pi[1−beta(Yi−mu)/S]>0且Σwi=1。于是F(Y(k))凹，F'单调不增。固定系数的原隐式NDU h严格递增，最大化F等价于最大化U，搜索无需重复求U。范围仅为该固定经验律与参数族。

## 2. 有理多项式与 ODE 完整残差

固定m=12、degree25、a=7/20。定义P(x)=Σ(n=0..12)cn x^(2n+1)，c0=1，cn=−Σ(i+j=n−1)cicj/(2n+1)，全部系数精确有理。令完整残差R=P'−1+P²=Σrj x^j，不截掉高次项。执行前要求1−Σ(n≥1)|cn|a^(2n)>0，从而P在[0,a]非负。

\[
B_P=\sum_n|c_n|a^{2n+1},\quad
E=\sum_j|r_j|a^{j+1}/(j+1),\quad R_a=\sum_j|r_j|a^j,\quad
E'=(a+B_P)E+R_a.
\]

令T=tanh、e=T−P，由T'=1−T²得e'=−(T+P)e−R且e(0)=0。在非负半轴T+P≥0，积分因子给出|e(x)|≤∫0^x|R(s)|ds≤E；奇偶性扩至[-a,a]。误差微分式再给|T'−P'|≤E'。此界不依赖级数交错或浮点tanh精度。

## 3. Q48 量化、精确矩与逐样本误差

将每个z由binary64整数比按最近偶数规则量化为q=Q/2^48，核|q|≤a；epsilon=2^-49界定|q−z|。不能经二次浮点乘法取得Q。令

\[
e_0=\epsilon+E,\quad E_Y=e_0(a+B_P+2)/2,\quad
E_D=ae_0+(1+B_P)[(1+2a^2)\epsilon+aE'].
\]

用P(kq)替代tanh(kz)得到tilde Yi、tilde Yi'，分别满足误差≤EY、≤ED。第一式由平方差分解；第二式使用g_k(z)=z sech²(kz)在[-a,a]的|g_k'|≤1+2a²，以及|P'|≤1+E'。量化与多项式误差都计入。

逐样本预计算精确矩Mi,p=mean_valid(q^p)，0≤p≤50；Ti,p=mean_valid(t q^p)，p=1,3,…,25；以及mean_valid(t²)。目标t=int16/2^15、q=Q/2^48，所以均可由整数求和及明确分母得到。展开P²后tilde Yi(k)为degree≤50的有理多项式，其导数直接对系数求导。每个搜索点只评价64个短多项式，不重复网络前向或所有坐标的tanh。padding从全部矩与损失中排除。

## 4. 全局 F' 外向包围

tilde S=sqrt(1+tilde V)由精确整数平方根构造Q128端点Slo≤tilde S≤Shi，复核两端平方；完全平方允许区间退化。对

\[
\widetilde F'=\sum_i p_i\widetilde Y_i'
-\beta\frac{\sum_i p_i(\widetilde Y_i-\widetilde\mu)\widetilde Y_i'}{\widetilde S}
\]

根据分子符号选择1/S端点，得到精确有理区间。中心化在加权L2下为正交投影，真实V≤1且逐坐标误差≤EY，所以

\[
|V-\widetilde V|\le E_Y(2+E_Y),\quad
\left|\frac{Y_i-\mu}{S}-\frac{\widetilde Y_i-\widetilde\mu}{\widetilde S}\right|
\le L_E=2E_Y+(2+2E_Y)E_Y(2+E_Y)/2.
\]

第一界由中心化向量范数差≤EY得到；第二界用|Yi−mu−tilde Yi+tilde mu|≤2EY、|tilde Yi−tilde mu|≤2+2EY及S、tilde S≥1得到。

令DP=(1+BP)a(1+E')。真实wi正且总和1，speech在经验律中质量1/2，因而 |F'−tilde F'|≤EF=ED+beta·LE·DP/2。把精确区间两端各扩展EF即可包含真实代理F'。这是所有k∈[0,1]共用的事前界，未假定普通浮点解析导数无误差。

## 5. 选择与全局差距门

导数完整区间为[glo,ghi]。若F'(0)上界≤0，取0为全局最大点；若F'(1)下界≥0，取1为全局最大点。凹性给出任意k∈[0,1]的可检验界

\[
0\le F^*-F(k)\le\max\{0,\ g_{hi}(1-k),\ -g_{lo}k\}.
\]

预设差距目标10^-12。先评1（平坦时优先保留原参数），再按需要评0；端点未决且未达差距门时，用正导数下界与负导数上界维护区间，最多48个二分点。每点检查差距门，达门即停。若mid区间跨0却未达门，停止为不确定，不能用浮点中点符号继续；48点后仍未达门也保留未解决状态。

最终k为精确dyadic，可准确表示为FP64；记录真实代理值区间与原k=1的差距界。实际缩放W/b后的原Torch回放和独立精确恢复另做，不能由数学结果替代。实际编辑若不满足事前TRAIN不退化门就拒绝并恢复，不按开发集另选k。

## 6. 待冻结的执行合同

已固定degree25、Q48、Q128、beta精确比、k范围、10^-12差距门和最多48二分点。源码尚待冻结与审查；公共控制包括完整ODE残差恒等式、最近偶数量化边界、平方根包围、小型合成数据上精确矩与直接有理多项式恒等、错误符号/padding拒绝、端点与内部凹函数选择。

三阶段独立计数：A原checkpoint捕获；B纯整数/有理数求解；C实际参数编辑、原末层/完整网络回放与精确恢复。各阶段create-only，失败原件保留；不修改degree/阈值/seed/族或重跑覆盖旧结果。新开发集报告保留已曝光development身份；本设计不能写成已取得的模型改进。
