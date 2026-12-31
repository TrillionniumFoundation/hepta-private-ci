# 饱和金融场的参数 Taylor 场

状态：以下给出固定理想金融场的解析命题和候选数值接口。尚无七系数表、新 ODE、多目标字段或训练收益结果。

## 1. 固定对象

保持 R11 的金融 BASE、真实 g、饱和延拓和 reset：
\[
b_c(x)=c+\epsilon[g(x)-g(L)],\quad D=8/25,\ a=17/20,\ h=1/5,\ \epsilon=1/10,\ L=16.
\]
已证 g 非降且 x>=L 时常值，所以 b_c<=c。这里只编辑附加神经漂移 c 与活动钟 s；金融参数和金融自由边界不同时改变。

固定
\[
c_0=-1944656781398585/4503599627370496,\quad \rho=1/200,\quad
\beta=-c_0-\rho>0.
\]
在 |c-c0|<=rho 上 b_c<=-beta。81bafa2625b6c22b1c9b244208f6ec66a258ef9e 已验证此域 J=m v_c-2v m_c>0；本文不重新挑半径。

令 m(c)=E_a tau_c、v(c)=Var_a tau_c 为活动首达矩，C=v/m²。恒定活动钟与固定物理不应期满足
\[
r=1/(h+sm),\qquad F_\infty=C(1-hr)^2.
\]

## 2. 全阶正导数

Green 表达式为
\[
R_c(x)=D^{-1}\int_x^\infty e^{D^{-1}\int_x^y b_c(u)du}\,dy,\quad
W_c(x)=2\int_x^\infty e^{D^{-1}\int_x^y b_c(u)du}R_c(y)^2\,dy,
\]
\[
m(c)=\int_0^aR_c(x)dx,\qquad v(c)=\int_0^aW_c(x)dx.
\]
第二式来自首达方差的 Poisson 方程，v 不是二阶原点矩。每次对 c 求导只增加非负距离因子。统一指数控制允许交换有限阶微分与积分，故对所有整数 k>=0，
\[
0\le m^{(k)}(c)\le k!a/\beta^{k+1},\qquad
0\le v^{(k)}(c)\le(k+2)!Da/\beta^{k+3}. \tag{1}
\]
方差常数来自展开 W 中三个正距离 u1,u2,u3；令 u=u1+u2+u3，其截面密度为 u²/2：
\[
v^{(k)}\le \frac{2a}{D^{k+2}}\int_{\mathbb R_+^3}
(u_1+u_2+u_3)^k e^{-\beta(u_1+u_2+u_3)/D}\,du_1du_2du_3.
\]
k=0,1,2恢复2Da/beta³、6Da/beta⁴、24Da/beta⁵。该符号性质不自动延伸到 C 的高阶导数。复参数 Re(c)<0 的紧子域也有同一指数控制，因而矩是解析的；后续资格只需有限阶余项。

## 3. 带符号的全域余项

取 d=c-c0、p>=0，P_m(d)=sum_{k=0}^p m^(k)(c0)d^k/k!，P_v 同理。积分余项及(1)给
\[
|m(c)-P_m(d)|\le B_m=\frac{a|d|^{p+1}}{\beta^{p+2}},\qquad
|v(c)-P_v(d)|\le B_v=\frac{(p+2)(p+3)Da|d|^{p+1}}{\beta^{p+4}}. \tag{2}
\]
余项符号等于 d^(p+1) 的符号。p=6时，d>=0加[0,B]、d<0加[-B,0]；不能把负步长的七阶余项仍写成非负。p=1则恢复R13对正负步长均成立的非负二阶余项。

可取保守 beta_min=21/50，因为
\[
-c_0-\rho>21/50\iff
40\cdot1944656781398585>17\cdot4503599627370496.
\]
对 p=6、整个 |d|<=rho，
\[
B_m\le\frac{85}{32768\,21^8}<7\cdot10^{-14},\qquad
B_v\le\frac{19125}{128\,21^{10}}<9\cdot10^{-12}. \tag{3}
\]
这只计解析截断；待求系数误差、金融场近似和实际编码仍须加入，不能据(3)直接宣称通过1e-9门。

## 4. 一次离线积分生成全部系数

令 r_k(x)=R_c^(k)(x)|c0/k!、w_k(x)=W_c^(k)(x)|c0/k!，并取缩放系数
\[
\widehat R_k=\rho^k r_k,\qquad \widehat W_k=\rho^k w_k,\quad k=0,\ldots,6.
\]
以 u=L-x 为逆空间坐标，b0=b_(c0)(L-u)，约定负下标为0，则十四个三角耦合状态满足
\[
\frac{d\widehat R_k}{du}
=\frac{b_0\widehat R_k+\rho\widehat R_{k-1}+{\bf1}_{k=0}}D,
\]
\[
\frac{d\widehat W_k}{du}
=\frac{b_0\widehat W_k+\rho\widehat W_{k-1}}D
+2\sum_{j=0}^k\widehat R_j\widehat R_{k-j}. \tag{4}
\]
饱和尾 b=c0 给出精确初值
\[
\widehat R_k|_{u=0}=\frac{\rho^k}{(-c_0)^{k+1}},\qquad
\widehat W_k|_{u=0}=\frac{(k+1)(k+2)D\rho^k}{(-c_0)^{k+3}}. \tag{5}
\]
初值位于空间x=L，即逆坐标u=0。通过对[0,a]的十四个线性积分读出得到
\[
\widehat m_k=\int_0^a\widehat R_k(x)dx,\quad
\widehat v_k=\int_0^a\widehat W_k(x)dx.
\]
在逆坐标中，这些读出的积分区间是 u∈[L-a,L]，不是 u∈[0,a]。十四动态状态之外还须记录这些积分读出的数值成本，不把它们隐藏成零工作。取 z=d/rho∈[-1,1]后，P_m=sum mhat_k z^k，P_v=sum vhat_k z^k。缩放避免在高阶导数很大时要求无意义的统一绝对精度；rho 的小因子显式出现在三角耦合中。此处仅给接口，尚未实现或资格审查新的积分器。

## 5. 场近似与系数误差

设保存多项式 P 满足全域 |P-g|<=delta_g，二者都以自身 L 端值常值延拓。神经漂移误差至多 eta=2 epsilon delta_g；即使 P 不单调，也有 b_P<=-beta+eta。令 beta_s=beta-eta>0，真实场、P场及二者凸插值均受同一负漂移控制。

对 Green 表达式沿此凸插值求导，指数因子增加至多 eta 乘总路径长度再除 D，故
\[
|\widehat m_k(g)-\widehat m_k(P)|
 \le\rho^k\eta(k+1)a/\beta_s^{k+2},
\]
\[
|\widehat v_k(g)-\widehat v_k(P)|
 \le\rho^k\eta(k+1)(k+2)(k+3)Da/\beta_s^{k+4}. \tag{6}
\]
这是固定同一理想 g 的近似误差，不把 P 重新定义成神经模型。积分器还须给每个系数独立外包并记录全部积分、残差、叶格和失败步骤成本。

若系数区间半径为 e_k，其在 |z|<=1 的不确定性至多 sum e_k |z|^k。实际应以定向 Horner 保留系数误差、舍入及有符号余项；不能只用名义系数或忽略负 z 的方向。

## 6. 实际参数反演

对正的 m、v 区间以区间除法得到 C=v/m²。已有 C'=J/m³>0 给唯一性。新目标可在这个严格包围的多项式场上作区间二分或 Newton；代数反演仍须计数，不能称没有优化或不使用导数。

每个实际 F64/F32 c 需独立解码并检查仍在保证域，再按其 m 区间构造和编码 s，以真实 [c,s] 包围 r/Fano。oracle 宽度不能达到门时应拒绝；不得在冻结请求里临时加 ODE。解析开域的唯一性不自动保证任意逼近端点都有合格的低位编码。

## 7. 下一执行合同与边界

下一数值合同须单独冻结：十四状态区间积分及十四读出、常漂移控制、真实金融场系数误差、完整离线预算、事前固定的多目标及两格式、实际字段/保持门、全部原件和失败前缀。当前没有这些新实际结果。

该系数表可成为 HIA 的小型原生对象：固定次数 Horner、实际编码读回和误差验收。原生定向算术、运行时集成及同质量成本仍须验证；语言名称不能推出速度优势。金融建场、系数求解和最终验证成本必须计入摊销。

本文只用于固定场、固定 c/s 和长期 renewal 观察，不给快速在线变边界或非平稳上下文的闭合方程。没有证明任意网络权重唯一可辨识、通用语义知识写入、全模态大模型训练或相对 Transformer 的整体优势。

## 8. 缩放后的残差传播

本节提供后续积分器的误差接口，不是已经执行的误差结果。对P场，取 beta0=-c0-eta、beta_s=beta0-rho>0、lambda=beta_s/D。以下明确使用中央参数 c0 的漂移 b_{P,c0}(x)=c0+epsilon[P(x)-P(L)]，不是整个参数盒的最弱漂移界。按k=0,...,6排序，式(4)的线性部分
\[
A(u)=b_{P,c_0}(L-u)I/D+\rho S/D
\]
中S为向下移位矩阵。中央漂移满足 b_{P,c0}<=c0+eta=-beta0。A是Metzler矩阵，其最大列和不超过 (c0+eta+rho)/D=-lambda，最后一列少一个非负移位项。因此
\[
\|\Phi(u,t)\|_1\le e^{-\lambda(u-t)},\quad u\ge t. \tag{7}
\]
这是诱导矩阵1范数；各分量的最大误差不能直接充当向量1范数。

设数值轨迹的连续段残差范数为r_R、r_W，初始误差为e_R0、e_W0。拼接误差另作为对应时刻的误差脉冲。截断卷积满足Young不等式，故
\[
E_R(u)\le e^{-\lambda u}e_{R0}+
 \int_0^u e^{-\lambda(u-t)}r_R(t)dt,
\]
\[
E_W(u)\le e^{-\lambda u}e_{W0}+
 \int_0^u e^{-\lambda(u-t)}
 \{r_W(t)+2[B_R(t)+\widetilde B_R(t)]E_R(t)\}dt. \tag{8}
\]
B_R、Btilde_R分别包围真实和数值R向量的1范数，平方项的交叉误差被完整计入。

先在中央场使用 beta0=beta_s+rho 的全阶界，再对非负系数求和：sum_{k>=0}rho^k/beta0^(k+1)=1/beta_s，sum_{k>=0}(k+1)(k+2)D rho^k/beta0^(k+3)=2D/beta_s^3。因此P场七维截断向量可取
\[
B_R\le1/\beta_s,\qquad B_W\le2D/\beta_s^3.
\]
数值R范数由B_R+E_R或独立多项式范围控制。若初始误差为0、残差常数上界为e_R、e_W，则
\[
\sup E_R\le e_R/\lambda,\qquad
\sup E_W\le\{e_W+2(B_R+\widetilde B_R)e_R/\lambda\}/\lambda.
\]
moment读出还需计入[0,a]轨迹误差积分及自身积分舍入。衰减传播不替代真实残差上界、拼接误差或运行原件。

## 9. 独立审阅后的记号澄清

fba9f1351850302b7e3d0739ddd02254c0acad30 的独立全文审阅和八项 Fraction 常数检查通过；本版按审阅意见明确了逆坐标读出区间、中央漂移和 beta0 的几何求和。未改变模型、rho、p6常数或门，未新增数值积分。独立检查脚本仍绑定原 d5088f8 理论字节，复现时应向其提供该冻结版，不能把历史检查身份套到新的文件字节。
