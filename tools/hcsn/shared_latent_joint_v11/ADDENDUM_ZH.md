# v1.1补充：直接log-ratio曲率、90维固定readout块与C04严格改善

状态SOURCE_ONLY。原v1完整包cf2aa35661e9d0a2b18346f3850dfe3f52f69f57、原菜单、理论和所有失败保持不改。本文新增更紧但仍可检验的界；新菜单在代码前封为1a5a6be5e902564ed1c371f4f9cf80e98aef08b2（3478 B，dc4f4bb931732101075b2a3e7d28f6b87a1a9ce5efe3dd28d9fa3f06a9dea6dd）。未执行本批候选。

## A1：不除以probability floor

设\(\phi(l)=\log(1+l^2)\)，则
\[
\phi'(l)=\frac{2l}{1+l^2},\quad
\phi''(l)=\frac{2(1-l^2)}{(1+l^2)^2},\quad
|\phi'|\le1,\ |\phi''|\le2. \tag{A1}
\]
第一界来自\((|l|-1)^2\ge0\)；第二界用\(|1-l^2|\le1+l^2\le(1+l^2)^2\)。这些是全实轴真界，没有对log/exp做数值求值。

对同一完整曲线，\(|l_i|\le V_i,|l_i'|\le G_i,|l_i''|\le H_i\)，
\[
|(\phi(l_i))'|\le G_i,\quad
|(\phi(l_i))''|\le T_i=2G_i^2+H_i.
\]
二元正平方link可恒等写为
\(p_i=\sigma(r_i)\)，\(r_i=\phi(l_i)-\phi(l_j)\)，所以
\[
|r_i'|\le S=G_0+G_1,\qquad |r_i''|\le T=T_0+T_1. \tag{A2}
\]

log-p的导数为\((\log p_i)'=(1-p_i)r_i'\)、
\((\log p_i)''=(1-p_i)r_i''-p_i(1-p_i)(r_i')^2\)，故
\[
|(\log p_i)'|\le S,\qquad |(\log p_i)''|\le T+S^2/4. \tag{A3}
\]
这里没有\(1/\underline p\)，即使概率很小也不因为该粗分母而放大。raw值V不进入A3，只有真实完整路径G/H进入。

同时
\[
|p_i'|\le S/4,\qquad |p_i''|\le T/4+S^2/10. \tag{A4}
\]
第二式用\(\sup|\sigma''|=1/(6\sqrt3)<1/10\)；平方比较100<108即证最后严格不等式，不需要计算sqrt。候选只用有理常数1/10。

## A2：区间与旧界可安全取交

更好的floor/upper为
\[
\underline p_i=\frac1{2+V_j^2},\qquad
\overline p_i=\frac{1+V_i^2}{2+V_i^2}. \tag{A5}
\]
因为\(a_i/(a_i+a_j)\)对a_i递增、对a_j递减，且1≤a_i≤1+V_i²。floor只作为支持与乘性收紧：A3可改为
\[
|(\log p_i)'|\le(1-\underline p_i)S,\quad
|(\log p_i)''|\le(1-\underline p_i)T+S^2/4.
\tag{A6}
\]
它仍不除floor。

link_bounds_v11.py分别将lower取max、upper/四个导数界取min，与原v1的合法界相交。新界逐项不劣于v1；严格改善不是对每条曲线都预设成立。零G/H保留全部结构零。ten_head接口对同一t的4个outcome完整取max，再接原v1的mixture posterior covariance公式，不能改成一个outcome或漏混合项。

明确的解析放大量：V0=V1=V、G0=G1=1、H=0时，v1的P1=3V、score上界=6V(1+V²)，log-second界含该score的平方；新score≤2、log-second≤5。比值随V至少按V³增长。这是界的解析比较，不是经验任务质量。固定V=100菜单检验旧score=6000600、新score≤2及比值至少3000300，不依据运行结果选V。

## A3：固定payoff时的centered NDU界

设q归一、固定共同支持、C²，整个同一参数曲线上对所有y有\(|s|\le S\)、\(|q''/q|\le C\)。payoff U与这些更新参数无关，值域宽度Δ；费用的二阶另有c2。令μ=EU、v=Var(U)。用E s=0、E(q″/q)=0将U围绕固定值域中点中心化：
\[
|\mu'|\le\Delta S/2,\quad |\mu''|\le\Delta C/2,\quad v\le\Delta^2/4.
\]
完整恒等式为
\[
v'=E[(U-\mu)^2s],\qquad
v''=E[(U-\mu)^2(q''/q)]-2(\mu')^2. \tag{A7}
\]
因此\(|v'|\le S\Delta^2/4\)，
\(|v''|\le C\Delta^2/4+S^2\Delta^2/2\)。
固定δ>0、β≥0，r≥1给
\[
|(R-c)''|\le
\Delta C/2+\beta\Delta^2C/8+\beta\Delta^2S^2/4+
\beta\Delta^4S^2/(64\delta)+c_2. \tag{A8}
\]
A8比原v1适用域窄：U若含参数相关portfolio/policy/terminal，须回到原完整U1/U2公式，不能把这些导数删除来获得小数值。

## A4：真实native的90维固定readout块

原native 400-state与8个最终features f在此被冻结；更新只含W(8×10)和bias(10)，共90个参数。10个logits为\(\ell=W^\top f+b\)。其Jacobian A的各row占不相交的参数坐标，因此
\[
AA^\top=cI_{10},\qquad c=1+\|f\|_2^2\le9. \tag{A9}
\]
最后不等式来自各feature∈[−1,1]：native边界归一化及其平均/最终值在该区间。若用实际冻结浮点feature，应另逐字检查该值域，或用其真实\(1+\sum f_i^2\)上界；不能假定异常值也满足c≤9。

对任何head方向u，logit导数g=A u，二阶0。每个h的component只用gate一对加两个decoder对，共6个raw scalar；令I_h为其6坐标。Cauchy及A3给
\[
|u_h|^2\le6\sum_{j\in I_h}g_j^2\le6c\|u\|^2,
\quad |T_h|\le\frac52\sum_{j\in I_h}g_j^2\le\frac52c\|u\|^2.
\tag{A10}
\]
不同h重用gate不会增加常数，因为mixture按posterior取平均，不把两h的上界相加。由v1 L3，
\[
|s\cdot u|^2\le6c\|u\|^2,\quad
|D^2q[u,u]/q|\le\frac{17}{2}c\|u\|^2. \tag{A11}
\]
此界对所有有限head参数成立，不需要全head域统一概率floor。函数严格正且C²；把对所有u的二次型绝对界转成对称Hessian算子范数合法。这是90维head子空间的全空间界，不是整个body/encoder模型空间的界。

若固定U(y)值域宽1，δ/β固定、费用不依赖head，代入S²=6c、C=17c/2得
\[
\|\nabla_{\theta_H}^2R\|_{\mathrm{op}}
\le c\left[\frac{17}{4}+\frac{41\beta}{16}+\frac{3\beta}{32\delta}\right].
\tag{A12}
\]
δ=1、β=1/8、c≤9时为10557/256。冻结body可以有对body参数非光滑的reset；只要它不受本次head更新反馈，f对head是常数，A9–A12不需要body在其他方向可微。若head影响下一步状态或encoder/body也更新，则失去这个前件。

固定input law的mean-conditional目标，可逐x给同样界后积分；f_x可测有界足够，统一导数界允许换序，不需要对input作encoder导数。它没有资格encoder训练。single mixed-input NDU是另一个目标；如果要用A8，须对整个mixed payoff有全局值域宽Δ，不能把各input不同偏移的小宽度直接代入。两目标仍不可互换。

上述数值是解析常数，没有执行native head更新，也不自动给当前真实gradient误差、libm/feature误差或部署误差。真实S23接合仍要其各自证书。

## A5：C04固定controlled-law一步

新菜单保留原C04 law：t0=1/4，t1=33/128，step=1/128；
\(w_0(t)=1/2+t/(t^2+2)\)，H0/H1下两输出独立Bernoulli success=1/4或3/4，U=−(Y0+Y1)/2，c=0。
\[
\mu=-3/4+w_0/2,\quad v=3/32+w_0(1-w_0)/4. \tag{A13}
\]
整个区间0<t<1，w′=(2−t²)/(t²+2)²>0，w0>1/2。因此μ严格升、v严格降。对任何固定δ>0、β≥0，
\[
R(t_1)-R(t_0)\ge\mu(t_1)-\mu(t_0)
=\frac{1982}{1117281}>0. \tag{A14}
\]
无数值sqrt。两gate精确值41/66、42305/67714。

对固定law及simplex portfolio(b,1−b)，两模态均值相同，均值不依赖b，而
\[
\operatorname{Var}(U_b)=v+\frac38(b-1/2)^2.
\]
故(1/2,1/2)在整个更新段上均最优；β>0时唯一，β=0时所有b同值。这里只证明该具体模型，不重发R358的一般portfolio定理。

同段gate raw scalars为1±t，所以G0=G1=1、H=0，其他decoder固定。可取S²=4、component log-second≤5、C=9。A8给L=611/128。令
\(e=\beta(-v'(t_0))/4>0\)、\(\widehat g=\mu'(t_0)+e\)。
真实\(g=\mu'-\beta v'/(2r)\)，r≥1，所以\(|g-\widehat g|\le e\)；另外两个参数梯度为0。这是radical区间导致的可计算误差球，不是训练critic residual或抽样误差。
\[
R(t_1)-R(t_0)\ge(\widehat g-e)\,step-L\,step^2/2>0. \tag{A15}
\]
其中\(\widehat g-e=\mu'(t_0)=248/1089\)。严格正性可纯有理数交叉相乘核对。候选同时保留A14的直接单调性见证和A15的S23见证，并用精确radical符号比较核实gradient区间，不调用root。

该C04是authored单阶段controlled latent law，没有native body/完整decoder训练，没有STOP/implicit driver递推。β≥0的最优portfolio结论不意味着其他stop/action或真实任务全局最优。optimizer steps=0；规定参数更新=1；不得把它报告为完整大模型训练步骤。

## A6：固定资格、源码与提交

新的6个bound输入、2个C04端点、8 joint atoms/16 components、1 prescribed update均在独立菜单预冻结；原v1菜单不动。静态计划419 scalar checks：pair refinement102、large-V见证6、两个端点完整四个jet与full covariance208、gate值2、portfolio多项式3个jet×2=78、step/head常数13、其他参数gradient2、radical区间2、计数6。

入口run_v11.py先核原v1 SOURCE_PINS的完整SHA256，再核本批V11_SOURCE_PINS/MENU，导入已固定的v1数学模块。输出5文件、create-only、每文件4MiB/总12MiB。异常与失败保留，不调点/改菜单补救。当前只有源码/AST身份检查，实际419项通过尚未发生。

源码三模块均小于500行；本证明与菜单可分自然完整提交，原v1生产/研究文件均不改。未来对Root真实v2十logit triples可调用tight_ten_head_curve_bounds，保留同一t及曲线来源；本菜单未读取或计算v2的784行。
