# 共享隐变量联合 law 的完整二阶合同 v1

状态：SOURCE_ONLY，尚未执行本批候选。这里只定义受控联合模型并证明其导数，不推断实际拟合、native 联合头、通用多模态质量或全局最优已经完成。完整实现接合见 IMPLEMENTATION_CONTRACT_ZH.md，整段方向界见 CURVE_BRIDGE_ZH.md。

## 1. L1：模型不是由边缘 law 唯一恢复

固定共同支持 \(\mathcal Y=\prod_m\mathcal Y_m\)，有限 \(H\in\{1,\ldots,K\}\)，完整条件变量 \(\eta=(\theta,z,a)\)。定义
\[
c_h(y|\eta)=w_h(\eta)\prod_m p_{mh}(y_m|\eta),\qquad
q(y|\eta)=\sum_hc_h(y|\eta). \tag{L1}
\]
每个 gate/conditional factor 严格正、归一且 C²；给定 H、z、a，各输出条件独立。有限菜单的固定支持允许逐项微分。连续/无限支持须另给共同基测度、支撑条件和可积导数控制，本文未资格此推广。

L1 是新受控生成模型，不是从八个 marginal law 推出的唯一真实 joint law。单独边缘似然通常不能识别跨输出相关性；隐变量重标号本身也不可识别。模态内可自回归，但完整序列概率、长度/STOP规则、全部token导数必须进入对应因子。二元有限参考不等于真实文字、声音、图像或视频decoder。

## 2. L2–L6：完整 score、Hessian、posterior

令 \(\ell_h=\log w_h+\sum_m\log p_{mh}\)，\(u_h=D\ell_h\)，\(T_h=D^2\ell_h\)，\(\tau_h=c_h/q\)。D必须标明是局部η导数还是完整参数导数。
\[
s=D\log q=\sum_h\tau_hu_h,\qquad
L=D^2\log q=\sum_h\tau_hT_h+\operatorname{Cov}_{\tau}(u_h). \tag{L2}
\]
证明：\(Dc_h=c_hu_h\)，\(D^2c_h=c_h(T_h+u_hu_h^\top)\)，对h求和并减去\(ss^\top\)。特别地
\[
C:=D^2q/q=L+ss^\top=\sum_h\tau_h(T_h+u_hu_h^\top). \tag{L3}
\]
不能漏gate导数、component内部因子乘积交叉项或posterior covariance。

后验的完整导数为
\[
D\tau_h=\tau_h(u_h-s),\quad
D^2\tau_h=\tau_h[T_h-L+(u_h-s)(u_h-s)^\top]. \tag{L4}
\]
归一化给
\[
\sum_yq=1,\quad E_qs=0,\quad E_q(L+ss^\top)=0. \tag{L5}
\]
每个factor也要检查0/1/2阶归一化。只检查概率和值为1，不足以验证传入的gradient/Hessian。

任意完整参数化payoff \(f_\theta(y)\) 满足
\[
D E_qf=E_q[Df+fs],\quad
D^2 E_qf=E_q[D^2f+(Df)s^\top+s(Df)^\top+fC]. \tag{L6}
\]
这是真模型导数的代数，不是critic AD自动等于真实credit。

零概率使本严格log-score接口拒绝，但某些固定零支持仍可用直接概率导数，需另给合同。支持随参数改变不能靠给分母加epsilon偷换模型，也不能默认C²延拓。

## 3. L7：完整encoder、策略、anchor、费用

对完整路径 \(\chi(\theta)=(\theta,z_\theta,a_\theta)\)，
\[
D_\theta\ell_h=D\chi^\top D_\eta\ell_h,\quad
D_\theta^2\ell_h=D\chi^\top D_\eta^2\ell_hD\chi
+\sum_j(D_{\eta_j}\ell_h)D_\theta^2\chi_j. \tag{L7}
\]
encoder Hessian、参数/状态/动作间交叉项、policy直接参数与间接state项都在其中。若离散动作由\(\pi_\theta(a|z)\)抽样，完整事件law为\(\pi q\)，加入policy log-score和log-Hessian；再把动作边缘化会再出现posterior covariance。

物理native参数\(p=p(\vartheta)\)不自动等于训练参数。沿曲线
\(p'=Dp\,\vartheta'\)，\(p''=Dp\,\vartheta''+D^2p[\vartheta',\vartheta']\)。
所有anchor offset/folded gain导数必须覆盖，不能以native166单位方向冒充anchored training邻域。

两个可用接口不能混加：

1. 完整展开jet通过encoder、全部transition、policy、head传至q与payoff；此时不得再次附加encoder项。
2. 固定state的局部参数/空间jet接R360的G/K递推，最后接一次\(G_0+DE_\theta^\top K_0\)。空间score、transition VJP、参数score都不可遗漏。

portfolio \(U=b^\top r\) 有
\(U'=b'^\top r+b^\top r'\)，
\(U''=b''^\top r+2b'^\top r'+b^\top r''\)。
费用、terminal、联合交互项、decoder长度费用、H依赖必须完整加入。任意非线性continuation不能只用各模态均值/协方差代替。

真正最优控制的envelope一阶结论需既有最优性和可行域条件；二阶通常还含最优策略响应。固定retained policy可以接已有S23，但不删除其内部STOP、first-passage、reset与真实law条件。

## 4. L8–L10：完整协方差和低秩部分

每个scalar quality \(R_m=r_m(Y_m,\eta)\)只依赖自身输出，且给定H仍条件独立。记\(\mu_h=E[R|H=h]\)、\(v_{mh}=\operatorname{Var}(R_m|H=h)\)、\(\mu=\sum_hw_h\mu_h\)。则
\[
\Sigma=D+B,\quad
D=\operatorname{diag}(\sum_hw_hv_{mh}),\quad
B=\sum_hw_h(\mu_h-\mu)(\mu_h-\mu)^\top
=U(\operatorname{diag}w-ww^\top)U^\top. \tag{L8}
\]
\(b^\top\Sigma b=\sum_{h,m}w_hb_m^2v_{mh}+\operatorname{Var}_H(b^\top\mu_h)\ge0\)。
B的秩≤min(M,K−1)，完整Σ可满秩；无需矩阵逆或人为ridge。向量模态将D改为block diagonal条件协方差。若quality依赖多个输出或H，必须保留完整\(E_H\operatorname{Cov}(R|H)\)，不能沿用diagonal首项。

参数相关的全部量必须微分。设\(A_h=\mu_h\mu_h^\top\)，
\[
(A_h)_u=\mu_{h,u}\mu_h^\top+\mu_h\mu_{h,u}^\top,
\quad (A_h)_{uv}=\mu_{h,uv}\mu_h^\top+\mu_h\mu_{h,uv}^\top+
\mu_{h,u}\mu_{h,v}^\top+\mu_{h,v}\mu_{h,u}^\top. \tag{L9}
\]
\[
\Sigma_{uv}=D_{uv}+\sum_h[w_{h,uv}A_h+w_{h,u}(A_h)_v+
w_{h,v}(A_h)_u+w_h(A_h)_{uv}]-(\mu\mu^\top)_{uv}. \tag{L10}
\]
D每项同样包含\(w_{uv}v+w_uv_v+w_vv_u+w v_{uv}\)。候选以完整Jet传播，与全joint枚举逐元素、逐阶对照。

反例：K=2，w=(1/2,1/2)，两Bernoulli在H条件下独立。第一success=(1/4,3/4)，第二同向或反向。边缘都为Bernoulli(1/2)，跨协方差却为±1/16；平均portfolio方差分别5/32、3/32，错误边缘乘积给1/8。K=1、两个非退化独立输出时B=0，但Σ秩2，反驳“完整Σ秩≤K−1”。

## 5. L11：H的时间位置与充分状态

fresh H每步重新抽取，且transition、费用、终值与以后law对H的依赖完全经Y/完整下一状态传递，才可只用q(Y)作为完整事件law。若F或continuation直接依赖H，保留事件(H,Y)。积分H也可以，但必须保留posterior-dependent conditional continuation及全部导数，不能换q(Y)后再用冻结代表payoff。

persistent H跨步保留时，必须把已知H或belief \(\alpha_h=P(H=h|\text{history})\)纳入Markov state。Bayes更新及其L4导数进入下一步；若H有转移，预测\(\alpha^-=\alpha T_\theta\)的导数也进入。K个归一化概率有K−1独立自由度，工程可保存全K并检查和值/导数和。重新独立抽H与保持H是不同模型。

反例：Y对H完全无信息、U=H、gate可变。q(Y) score为0，但\(D E[U]=Dw_1\)可非零。冻结\(E[U|Y]\)丢去真实gate credit；显式计算并微分这个posterior-dependent conditional payoff则正确，不受反例禁止。

## 6. L12–L14：NDU与两种input目标

固定δ>0、β≥0，令μ=EU、ν=EU²、v=ν−μ²、r=√(1+v/δ)。则
\[
R=\mu-\delta\beta(r-1),\quad R_i=\mu_i-\beta v_i/(2r),\quad
R_{ij}=\mu_{ij}-\beta v_{ij}/(2r)+\beta v_iv_j/(4\delta r^3). \tag{L12}
\]
μ、ν用L6；\(v_i=\nu_i-2\mu\mu_i\)，
\(v_{ij}=\nu_{ij}-2\mu_i\mu_j-2\mu\mu_{ij}\)，费用另减完整c导数。
R360的\(\omega=1-\beta(U-\mu)/r\)、\(A(U)=U-\beta(U^2-2\mu U)/(2r)\)给同一\(DR=E[\omega DU+A\,s]\)，候选精确核对。

候选不调用sqrt。令D=1+v/δ，每个对象记为A+B√D：
\[
R-c=(\mu-c+\delta\beta)-\delta\beta\sqrt D,\quad
(R-c)_i=(\mu_i-c_i)-\frac{\beta v_i}{2D}\sqrt D,
\]
\[
(R-c)_{ij}=(\mu_{ij}-c_{ij})+
[-\frac{\beta v_{ij}}{2D}+\frac{\beta v_iv_j}{4\delta D^2}]\sqrt D. \tag{L13}
\]
D是基点精确有理数，式子已包含r的参数导数，不是冻结r。判断A+B√D是否真为0，B=0时看A；AB<0时仅在A²=B²D才为0。系数不同不一定代表值不同，尤其D为有理平方时；反例比较使用此精确规则。

若δ/β随参数或动作变化，固定常数版不可直接套用。令t=δβ、d=1+v/δ：
\(R_i=\mu_i-t_i(r-1)-tr_i\)，
\(R_{ij}=\mu_{ij}-t_{ij}(r-1)-t_ir_j-t_jr_i-tr_{ij}\)，
\(r_i=d_i/(2r)\)，\(r_{ij}=d_{ij}/(2r)-d_id_j/(4r^3)\)；
\(d_i=v_i/\delta-v\delta_i/\delta^2\)，
\(d_{ij}=v_{ij}/\delta-(v_i\delta_j+v_j\delta_i+v\delta_{ij})/\delta^2+
2v\delta_i\delta_j/\delta^3\)。本菜单固定δ=1、β=1/8，未资格动态δ/β实现。

固定input law下，\(E_xR(U|x)\)与一次R作用于mixed input/output law是两个目标。相同固定δ、β、有限二阶矩时
\[
R_{\rm mix}\le E_xR_x. \tag{L14}
\]
total variance及sqrt递增/凹性即得。β>0时等号当且仅当conditional means与conditional variances各自a.s.常数；β=0恒等。两输入等概率、确定U=−1/0给条件平均−1/2，mixed值为
\(−1/2−\delta\beta(\sqrt{1+1/(4\delta)}−1)\)。
此静态比较不自动扩展到任意递归决策、不同策略或状态相关δ/β。菜单C06/C07使用同一θ和固定input权重，保存两个目标的独立表达，不互换。

## 7. 可复用结论的范围

条件独立只是新模型假设；没有联合训练数据或外部结构不能证实真实相关性。L1归一、Σ PSD不保证全局portfolio凹凸结构；共享encoder、非线性link和受控law一般破坏R358的固定affine saddle条件。可以接既有固定策略S23，不能据此宣称全局最优或所有blocker关闭。

NDU训练使用同一真实law、完整费用/encoder/transition信用。R362固定critic的误差不能自动迁移到新head/new law/newθ邻域；需按当前合同重新资格，而非拿critic AD充当真实credit。联合似然−logq可用−s/−L训练，通常非凸；posterior职责不是oracle future-value label。有限批量、同批plugin、off-policy joint ratio与支持条件仍需R361/R360的原前提。本批只枚举authored finite distributions，无训练或经验拟合。
