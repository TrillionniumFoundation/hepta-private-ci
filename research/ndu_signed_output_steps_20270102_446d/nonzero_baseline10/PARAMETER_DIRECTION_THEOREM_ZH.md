# 非零末层的解析共同方向与有理曲率界

2027-01-02。仅数学推导；未读取权重/音频/隐藏数组、未运行模型、未改变现有FW候选。

固定特征x_i（bias以末尾1扩充）、有效位置和分组。输出p_ij=tanh(Theta_j x_i)，目标t∈[-1,1]，质量S_i=-1/4-mean(t-p)^2/2。beta∈[0,1/4]，K=1+4beta，F=EY-beta(sqrt(1+VarY)-1)。语音质量m，其他模态不变且支持[-4,0]。本节tanh与S均为精确实数；实际浮点值须另扣误差。

## 解析共同方向

在固定非零参考Theta0处，记p0=tanh(Theta0 x)，S0为原质量。方向D、u_ij=D_j x_i满足
S'_i=mean_j[(t_ij-p0_ij)(1-p0_ij^2)u_ij]。

角点c=(theta,mu)取theta∈{4beta/9,beta}、mu∈{-4,0}，矩阵第j行定义为
(G_gc)_j=mean_{i∈g,j有效}[(1+theta mu-theta S0_i)(t_ij-p0_ij)(1-p0_ij^2)x_i^T/n_i]，
其中mean仍以整个组大小|g|为分母，缺失位置贡献0。

于是对所有混合，F'(0)≥m gamma(D)，gamma(D)=min_gc<G_gc,D>_F。这是固定末层的解析导数，不反传到编码器或运行训练优化器。

存在对这里全部角点矩阵同时严格为正的方向（即gamma(D)>0），当且仅当0不在有限凸包conv{G_gc}。其最小范数点G*若非零，投影性质给出<G_gc,G*>≥||G*||²，故D=G*/||G*||的gamma≥||G*||。有限FW候选只需实际核gamma>0，无需声称最优。矩形包含可能无法由真实混合实现的角点；0在凸包只排除这组角点的严格共同判据，不排除可实现混合族仍有共同上升方向，也不能否定有限非线性跃迁。

## 统一参数曲率

沿Theta(s)=Theta0+sD，单位置q=-(t-p)^2/2：
q'=(t-p)(1-p²)u，
q''=(1-p²)(3p²-2pt-1)u²。

设v=|p|。最负系数至少为-(1-v²)(1+2v-3v²)。对0≤v≤1/3，
该乘积=1+2v-4v²-2v³+3v⁴≤1+2v-4v²≤5/4。
对1/3≤v≤1，该乘积≤(8/9)(4/3)=32/27<5/4。
故q''≥-(5/4)u²。

又|(t-p)(1-p²)|≤(1-v)(1+v)²≤32/27，最大值在v=1/3。
记Q_i(D)=mean u²，得S_i''≥-5Q_i/4、|S_i'|²≤1024Q_i/729。

代入已证明的F二阶恒等式，利用0≤a_s≤K和非负协方差平方项：
F''(s)≥-kappa(beta)m sum_g pi_g Q_g(D)，

**kappa=5K/4+(1024/729)beta=5/4+(4669/729)beta。**

无需数值寻优该常数。结论覆盖整个参数直线路径，但仅针对固定末层和该质量目标。

## 几何上界与一次步长

M_gj=(1/|g|)sum_{i∈g,j有效} x_i x_i^T/n_i为正半定，
Q_g(D)=sum_j D_j M_gj D_j^T。
若L_upper≥max_gj lambda_max(M_gj)，则Q_g(D)≤L_upper||D||²。

可取可核trace上界L_upper=max_g mean_i(||x_i||²/n_i)；若d=65且各坐标绝对值≤1，可取65 max_g mean_i(1/n_i)。这些是上界选择，不是测得的最大特征值。

设gamma_lower≤gamma(D)、R_D≥||D||²。对alpha≥0，
Delta F_ideal≥m[alpha gamma_lower-kappa L_upper R_D alpha²/2]。
当gamma_lower>0且分母正，固定alpha=gamma_lower/(kappa L_upper R_D)，理想下界为m gamma_lower²/(2kappa L_upper R_D)。零方向或零一阶下界不能进入此除法。

## 存储与实际算术

若||G_gc-tildeG_gc||≤epsilon_gc，可取
gamma_lower=min_gc[<tildeG_gc,D>-epsilon_gc||D||]；
浮点内积与FW迭代次数不能替代误差下界。

令最终存储头hatTheta1相对Theta0+alphaD的Frobenius误差≤delta。实数tanh为1-Lipschitz，两端输出有界，故每组质量平均绝对差≤2sqrt(L_upper)delta，F变化损失≤2K m sqrt(L_upper)delta。

若原/新实际质量相对实数存储头的组平均L1误差统一≤eta0/eta1，则
Delta F_actual≥m[
 alpha gamma_lower-kappa L_upper R_D alpha²/2
 -2K sqrt(L_upper)delta-K(eta0+eta1)]。

根号、范数与内积在机器上须向外求界。gamma_lower、L_upper、R_D、delta、eta0、eta1当前全部null。不能由math.tanh、库名称、存储dtype推定误差为0。无法取得参数误差界时，可另用实际两端输出字精确比较；不能声称本参数曲率论证已数值闭合。

## 当前工作边界

本推导不更换FW头/alpha或外部80样本。首次完整验证仍是original/zero/FW三固定端点、54批/432条前向，保留全部正负结果。任何后续非零参考共同方向构造须另立协议，说明已用数据和新验收数据，不能将参与构造的样本当独立总体验收。真实成本、其他模态变化、在线漂移和生产基线仍需证据。
