# Input-only 128-bit categorical law：定义、证明与训练一致性

状态：独立新 source-only profile。作者仅写源码、手工推导和元数据/AST；未运行 Q192、采样、模型、codec 或资格。冻结 Full94 d4e3d6a、B、58b6、十 R 和三共享 W 臂不改。

## 1. 解决的缺口与当前边界

原 ascii94_terminal 定义每个实际 node 的94类 normalized CE，却明确没有部署 sampler。本包给出有限整数 law compiler、采样函数，以及在一张**已经实际生成全部九 node 的 GC row**上选 action/event/ASCII、调用一次原 compose 的接口。概率律因此有真正输出所抽字符的执行出口。

它尚不实现只计算被选 child 的 lazy generator，不把两个开发 context 当用户输入分布，不实现多次继续后的 Bayesian posterior，也不混同16 ticks、flow duration=1、C0 h=1。原全枚举计算照实保留，新增采样算术另记。

## 2. 三种概率分开

保存有限 binary64 字按精确实数解释为 log weights ell_i。本包参照律是 p_i=exp(ell_i)/sum exp(ell)。终端输入为实际 missing slot0 的94个 logits，不再乘 eta。action 输入是原 soft_policy 已保存的 log_policy 字，inverse_temperature 已在原函数计算，不能再乘。event 输入为原正 q,p 字精确归一；它与 H 所用的 exp(saved event_log)/sum 是分列参照。

此参照不是当前 libm 重算数组，也不是未舍入神经网络的 softmax。上游 IEEE/模型误差没有在这里外包。整数 Word 解码和 Q192 算术只覆盖给定原字之后的实数 exp/normalization。

另一层是有限机器律 p_hat_i=N_i/2^128。给定确实均匀的16字节随机字，采样精确服从它。一次 os.urandom API 调用不证明均匀、独立或真实熵；这些是外部条件。固定测试字只验证映射，不构成随机性实测。

CE 的风险 posterior r_i∝p_i exp(-4u_i) 是反向敏感度，不能用它替代生成 prior。本 API 不接 target、hard score、reward 或风险 posterior。

## 3. Q192 正权重与归一误差

固定 |ell_i|≤256，取精确 c=max ell。将 ell_i-c 向外投到 Q192，调用 f3148 原字 exp_nonpositive：先缩小64倍，复用正 Taylor/几何尾界核，再有向平方6次，只与已证明 [0,1] 相交。

令 S=2^192，e_i=exp(ell_i-c)∈[L_i/S,U_i/S]。每个完整 exp-point/interval/wide 返回和请求交耐久 sink。最大项严格为 L_i=U_i=S，故 L=sum L_i≥S。尾部下界可能为0，不代表真实指数为0。

取正整数 b_i=L_i+U_i、B=sum b_i。源码拒绝 U_i=0，不伪造正下界。正确向外上界与 exp>0 保证 b_i>0。令 r_i=b_i/B、w_i=b_i/(2S)，有

\[
\sum_i|w_i-e_i|\le\Delta=\frac{\sum_i(U_i-L_i)}{2S},\qquad
TV(r,p)\le\varepsilon_{exp}:=\frac{\sum_i(U_i-L_i)}{2\sum_iL_i}.\tag{1}
\]

证明：设 W=sum w、E=sum e，则 ||w/W-e/E||_1≤||w-e||_1/E+|W-E|/E≤2Delta/E。这个界覆盖全部有向截断累计，不能用 libm 点值替代。另保留 p_i∈[L_i/sum U,U_i/sum L] 和严格 log 总质量。全过程无目标输入。

## 4. 完整支持的整数分配

固定 M=2^128、1≤n≤94，按原顺序 B_i=sum_(j≤i)b_j，定义

\[
C_0=0,\quad C_i=i+\left\lfloor(M-n)B_i/B\right\rfloor,\quad N_i=C_i-C_{i-1}.\tag{2}
\]

于是 C_n=M、N_i≥1、sum N_i=M。它以至少一个机器字保留每个合法类别，并把代价计入误差；没有删除小尾部后重新归一化。

若 U 条件均匀于整数[0,M)，选择唯一 C_(i-1)≤U<C_i，恰有 N_i 个整数导致 i，概率严格为 N_i/M。采用大端16字节，无 modulo、rejection retry、目标选择或后验重抽。

令 e_i=floor((M-n)B_i/B)-(M-n)B_i/B，e_0=e_n=0且-1<e_i≤0，则

\[
\widehat p_i-r_i=(1-nr_i)/M+(e_i-e_{i-1})/M.
\]

第一项的 TV≤(n-1)/M，第二项 TV≤n/(2M)，故

\[
TV(\widehat p,r)\le(3n-2)/(2M).\tag{3}
\]

源码另算更紧的精确有理值 sum|N_i B-Mb_i|/(2MB)。与(1)相加、上截1，即为该实际 compiled law 的 TV 上界；不能预填很小。

原 event 门检查 p∈[1/16,15/16]、q字=整数RN64(1-p)。其精确归一有理权重不用 exp，epsilon_exp=0。机器计数不作为旧 Rust worker 的输入，不放松旧 wire 域。

## 5. Law 误差到递归值误差

同一 payoff 表 u_i∈[L,U]、R=U-L、eta=4，两 normalized laws 的 TV≤epsilon，则

\[
|CE_p(u)-CE_q(u)|\le\tfrac14\log\{1+(e^{4R}-1)\varepsilon\}
\le\min\{R,(e^{4R}-1)\varepsilon/4\}.\tag{4}
\]

证明：平移 L 后 exp(-4(u-L))∈[exp(-4R),1]，期望差≤(1-exp(-4R))epsilon，各期望至少 exp(-4R)，再用 log 单调与 log(1+x)≤x。源码全有理取 k=ceil(4R)，e^(4R)≤3^k；由阶乘级数可直接证明 e<3。R=1 得20epsilon。

当前两原子 C0：a*y+kappa*y^3=w_-u_-+w_+u_+-A*tanh²((u_+-u_-)/d)。固定 a>0、kappa≥0、A≥0、span d>0、共同费用和 child 盒宽 R。两原子斜率与正归一质量无关，因此固定 child 时换 law 的值误差≤R*epsilon/a。child 同时误差≤delta 时，

\[
|C_w(u)-C_{\widehat w}(\widehat u)|\le L_C\delta+R\varepsilon/a,
\quad L_C=\{1+2\max(0,q_{safe}-w_{min})\}/a,
\]
\[
q_{safe}=\min\{2AR/d^2,4A/(5d)\}.\tag{5}
\]

w_min须下界两 law 全部正质量；连接 child 的线段留在共同盒，a/kappa/A/d/费用固定。4A/(5d)上界全局4A/(3sqrt(3)d)。若q_safe<w_min，则L_C=1/a并严格单调。一般“质量正”不足以替代共同域条件；也不据一般反例指控当前已准入父 profile 有负 child bars。

CE 对 child 值的 sup 误差为1-Lipschitz。按实际有限图逆序应用(4)(5)、max与费用误差相加即可得到 root 界。冻结同费时这项误差为0，采样不重复扣费。error_bounds.py 实现该有理递推；真实共同域/输入来源仍是调用方义务。

## 6. Raw J、四 H 与部署 law

原 J action/context 为 raw-log CE：

\[
CE_{raw}(\ell,u)=CE_{norm}(\ell,u)-\tfrac14\log\sum_i e^{\ell_i}.\tag{6}
\]

采样概率只能归一为1。保持原 raw 值参照须把同一个确定性总质量偏移留在**值定义**，不能删掉，也不应另加成硬件现金费。本包给严格总质量/偏移区间，不声称原 F64 raw CE 获得全 IEEE 外包。

H 的 event CE 用保存 log 字；C0 用 q,p 字。exp(RNlog(q))未必等于q。可选 event_log_reference 和 machine_to_enclosed_reference_TV 明确包围这层差额，不把参照偷换。四 H floor 是可选规范，本包不增加强制下限。

## 7. 训练一致性与导数边界

Full94结构证明：仅改 T_bias 首行时，指定字符的 payload/payoff、physical state、policy/event/psi/费用在整个族恒定。因此理想 softmax 可训练的是概率路径；梯度为风险倾斜的链式权重，不对 argmax/codec 求导。

有限计数是离散、分段常数函数。本包不把理想 softmax 反向当其导数，不对整数分配使用 straight-through。理想梯度可以提出有限 bias 更新。若同一 exact-word-real 定义的独立 root 区间满足

\[
J_{trial}^{lo}-J_{base}^{hi}>E_{trial}+E_{base},\tag{7}
\]

则两个有限 law 的递归参照值确实改善。只有旧 F64 J 严格上升，没有自动给出(7)的区间。本包不追认冻结 Full94 或三臂为严格 sampler 改善。

一条输出样本不是递归 NDU 的无偏估计。action/event/terminal prior与CE posterior不同，C0另有非线性风险和逆；评估仍需全条件表、充分的critic或另证估计过程。不能把单样本reward均值等同递归目标。

## 8. 有限预算与充分状态

给定可见状态，实际transition、event law、output mapping须与估值图一致。合法动作/预算先于随机字确定，Stop可行；重试和预算拒绝不能隐式改变已声明 law。新观察后的继续必须携带真实post-state、remaining budget、time与观测来源。

本 adapter 只走一次：Stop→terminal，或paid action→原二原子event→已生成的16tick/active-flow child→terminal。kernel内部随机符号不冒充关于未知目标的新观察，不私自Bayesian更新，也不再次调用root-reset函数形成伪多步。

未来若满足充分状态、正确条件law、共同单调域、严格预算下降，原有限预算Bellman归纳才能套用。94共享bias与共享神经actor不是逐状态任意策略类；两开发点、正局部方向或本采样器都不证明全局NDU最优。
