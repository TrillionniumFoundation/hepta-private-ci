# 固定金融场的单调性、扩大逆域与编码 Newton 界

## 1. 固定价格表下的单调性

采用 93bbb130433dc0a2579e82bfa99a7682cee342ec 中 financial_feedback_field_20261230_r4/THEOREM_ZH.md 的精确 BASE、期限1、唯一固定边界b和价格表。该证明给出b>0，运行现金流w连续严格增加，以及 killed resolvent E(x)≥0。比较初态时不重解b或合同。

令金融对数资产 X^x_t=x+mu_f t+sqrt(2D_f)W_t，tau_x为首次到0。对x2=x1+d，用同一Brownian路径有tau_x2≥tau_x1。强Markov分解给
\[
 E(x_2)-E(x_1)=\mathbb E\left[
 \int_0^{\tau_{x_1}}e^{-rt}
 (w(X^{x_1}_t+d)-w(X^{x_1}_t))dt
 +e^{-r\tau_{x_1}}E(d)1_{\{\tau_{x_1}<\infty\}}\right]\ge0.
\]
交换积分与期望可用绝对可积性：w的增长由常数加K e^x控制，
\(r-\mu_f-D_f=\delta>0\)。tau=∞的末项取0。x1=0亦由E(d)≥0成立。

因此 A(x)=E(x)/(E(x)+b)非降。有限期贴现首达量
\(G(x)=\mathbb E[e^{-R\tau_x}1_{\{\tau_x\le1\}}]\)非增，因为其路径支付随tau非增且R>0。故g=A−G非降。在[0,16]定义后向右常值延拓，仍有g(x)≤g(16)对全部x≥0成立。

固定理想神经漂移
\[
 b_c(x)=c+\epsilon(g(x)-g(16)),\qquad \epsilon=1/10
\]
满足b_c≤c。对c∈[c0−rho,c0+rho]，可统一取beta=−c0−rho>0。这个结论使用固定的g，不能随c重算金融边界或重新归一化。

若P仅满足一致值误差delta_g，则只能得到
\[
 P(x)-P(16)\le2\delta_g,\qquad
 c+\epsilon(P(x)-P(16))\le c+2\epsilon\delta_g.
\]
这里没有声称P单调，也没有把值误差当作导数误差。

## 2. Green 导数界

对吸收到0、重置距离a、扩散系数D>0的固定理想模型，记
\[
 K_c(x,y)=\exp\left(D^{-1}\int_x^y b_c(z)dz\right),\quad
 R_c(x)=D^{-1}\int_x^\infty K_c(x,y)dy.
\]
本节R的下标c表示参数，不表示求导。均值
\(m(c)=\int_0^a R_c(x)dx\)。因为b对参数的导数恒为1，核的一阶、二阶参数导数分别乘(y−x)/D和((y−x)/D)^2。由 \(K_c\le e^{-\beta(y-x)/D}\) 可直接微分积分，得到
\[
0\le m_c\le a/\beta^2,\qquad 0\le m_{cc}\le2a/\beta^3.
\]
负漂移还保证首达矩有限。方差密度可写为
\[
 W_c(x)=2\int_x^\infty K_c(x,y)R_c(y)^2dy,\quad
 v(c)=\int_0^a W_c(x)dx.
\]
核、R及其参数导数均非负，微分乘积并积分指数矩给
\[
0\le v\le2Da/\beta^3,\quad
0\le v_c\le6Da/\beta^4,\quad
0\le v_{cc}\le24Da/\beta^5.
\]
所有微分由同一局部紧参数盒上的指数支配保证，不依赖离散采样。

设 \(J=mv_c-2vm_c\)、\(C=v/m^2\)。则
\[
 J'=mv_{cc}-m_cv_c-2vm_{cc},\qquad C'=J/m^3.
\]
逐项绝对值给原统一界 \( |J'|\le38Da^2/\beta^6\)（系数24+6+8）。因此原小域证明可在新beta及预先固定rho=1/200上直接复用；实际精确算术仍必须检查J分离、均值正性、目标覆盖和时钟范围。

## 3. 原小域内更紧的有号曲率界

本节使用原已通过的小域半径rho_old，目标也保持R12原目标。记原点区间上端为m0u, mc0u, v0u, vc0u，均值下端为m0l。取beta_old=−c0−rho_old，
\[
 M_1=a/\beta^2,\quad M_2=2a/\beta^3,\quad
 V_1=6Da/\beta^4,\quad V_2=24Da/\beta^5.
\]
整个小域的包含量为
\[
 m_l=m_{0,l}-M_1\rho,\ m_u=m_{0,u}+M_1\rho,\
 m_{c,u}=m_{c,0,u}+M_2\rho,
\]
\[
 v_u=v_{0,u}+V_1\rho,\qquad v_{c,u}=v_{c,0,u}+V_2\rho.
\]
非负导数使
\[
 -B\le J'\le A,\qquad
 A=m_uV_2,\quad B=m_{c,u}v_{c,u}+2v_uM_2.
\]
令L=max(A,B)，则全域J位于
\([J_{0,l}-L\rho,J_{0,u}+L\rho]\)。先验证下端严格正，再用
\[
 C''=J'/m^3-3Jm_c/m^4
\]
得到
\[
 -\left(B/m_l^3+3J_u m_{c,u}/m_l^4\right)
 \le C''\le A/m_l^3.
\]
记两端绝对值的最大值为M_C。保留正负结构避免将本来相减的非负项一律相加。

## 4. 实际编码的 Newton 误差

原点 C∈[Cl,Cu]、C'∈[Dl,Du]，后者由J/m³区间给出。取中点barC,barD及半宽epsC,epsD，构造唯一实数提案
\(c_{\rm prop}=c_0+(C^*-\bar C)/\bar D\)。
以实际F64编码c_plus定义d=c_plus−c0；必须验证整段在原小域内。Taylor积分余项给
\[
 |C(c_{\rm plus})-C^*|
 \le\epsilon_C+\epsilon_D|d|
 +|\bar C-C^*+\bar Dd|+\tfrac12M_Cd^2.
\]
编码线性残差明确保留。F32从实际F64值再次编码，用相同公式独立给界。上式不需要新ODE，但只保证归一化变异性；完成实际率和Fano编辑仍要查询各实际编码点的均值、方差，再构造并验证时钟。

本稿提出冻结的充分判据，不宣称实际算术门已通过。没有外推为任意大模型权重反演或学习优势。
