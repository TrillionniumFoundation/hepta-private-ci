# 从原生head的完整路径界到joint law/NDU的方向界

状态：SOURCE_ONLY。此接口未进入v1的8-case有限运行菜单，没有实际whole-curve bound输出。主证明L1–L14见THEORY_ZH.md。本文件是独立的整段接合定理，不以单点second-jet或有限采样最大值代替supremum。

## C1：严格正的有理link

每对raw scalar \((l_0,l_1)\)定义\(a_i=1+l_i^2,\ p_i=a_i/S,\ S=a_0+a_1\)。这是新的平方正权归一化模型，与softmax不同；没有训练质量比较，也没有softmax/libm资格主张。

假设对同一个固定完整参数曲线、同一区间，已严格证明
\(|l_i|\le V_i,\ |l_i'|\le G_i,\ |l_i''|\le H_i\)，三个上界非负。设
\[
A_{i0}=1+V_i^2,\quad A_{i1}=2V_iG_i,\quad
A_{i2}=2G_i^2+2V_iH_i,\quad S_k=\sum_iA_{ik}.
\]
S≥2，且
\(p_i'=(a_i'-p_iS')/S\)，
\(p_i''=(a_i''-p_iS''-2p_i'S')/S\)。
所以
\[
p_i\ge 1/S_0,\quad |p_i'|\le P_{i1}=(A_{i1}+S_1)/2,\quad
|p_i''|\le P_{i2}=(A_{i2}+S_2+2P_{i1}S_1)/2. \tag{C1}
\]
log-score上界为\(P_{i1}S_0\)，log-second上界为
\(P_{i2}S_0+(P_{i1}S_0)^2\)。即使H_i=0，平方和归一化仍可产生非零曲率。已有native readout方向原logit二阶界0不能直接用作joint law/NDU的L=0。

bounds.py:pair_curve_bounds逐字实现这些递推。它要求完整sup输入；本函数不验证外部证书的真实性，也不通过采样生成sup。

## C2：混合后的方向界

每个component的factor log-score/log-second绝对界相加为S_h/T_h。THEORY的L2/L3给
\[
|s|\le S=\max_hS_h,\quad
|(\log q)''|\le \max_hT_h+S^2,\quad
|q''/q|\le C=\max_h(T_h+S_h^2). \tag{C2}
\]
后一界使用density-second，不可误填仅log-second。已知全段factor floors时，q的正floor可取
\[
\max\{\min_h\prod_m\underline p_{mh},\
\sum_h\underline w_h\prod_m\underline p_{mh}\}.
\]
有限categorical q≤1，所以|q′|≤S、|q″|≤C；连续密度不能套q≤1。

joint_curve_bounds给固定outcome的界；ten_head_curve_bounds对四个outcome全部计算并取最大，返回score_abs_uniform_in_y与density_second_abs_uniform_in_y。下一节需要对所有y、整个同一区间统一的S/C，不能拿一个outcome的界代替其他outcome。

输入curve_ref只是外部证书身份，不是本函数验证过该证书。十个raw triple必须是同一参数方向、同一区间、同一真实状态/费用合同和同一anchor映射。不可把不同方向/不同native模型的界拼合。全参数operator-Hessian界需要额外统一全方向论证。

## C3：完整payoff/费用的静态conditional NDU界

同一曲线、所有y上，完整U的0/1/2阶界为U0/U1/U2，费用的二阶界为c2。有限law归一且C²。L6给
\[
M_1=U_1+U_0S,\quad M_2=U_2+2U_1S+U_0C,
\]
\[
N_1=2U_0U_1+U_0^2S,\quad
N_2=2U_1^2+2U_0U_2+4U_0U_1S+U_0^2C,
\]
\[
V_1=N_1+2U_0M_1,\qquad
V_2=N_2+2M_1^2+2U_0M_2. \tag{C3}
\]
它们分别控制μ′/μ″、ν′/ν″、v′/v″。固定δ>0、β≥0，真实方差v≥0，因此
\[
|(R-c)''|\le M_2+\beta V_2/2+\beta V_1^2/(4\delta)+c_2. \tag{C4}
\]
conditional_ndu_curve_bound实现C3/C4。δ、β动态时必须另接THEORY的完整导数，不能用此固定版本。

## C4：S23实际接合前仍必须给出的量

1. 原生head全段sup及其物理/训练参数映射。单点jet、有限网格、未界定输入的外部normalized feature都不够。
2. 完整U的U0/U1/U2和费用c2，包含encoder、policy、transition、joint terminal及未来值。critic在冻结基点的e0/e1不能凭空产生true U2整段界。
3. 完整递归NDU还要接implicit driver、STOP/action合同和未来信用稳定性；C4仅静态conditional NDU-minus-cost，不能直接命名成全局J的Hessian。
4. 固定retained policy内部的first-passage/reset若非C²，必须使用真正可证的分支/事件导数或其他余项界。最优sup切换的retention定理不修复内部非光滑。
5. intended-real lift、实际frozen-field real lift、浮点/libm执行与真实数据模型分别保留误差。该有理link新增部分精确不等于原生数值gap自动为0。

若得到固定单位方向u上的真实整段L和旧点真实梯度误差e，可直接复用既有retained-policy规则
\(B(r)=r(\widehat g\cdot u-e)-Lr^2/2-\varepsilon_{\rm eff}\)；
εeff含旧策略gap/部署误差等原合同。完整正区间、L=0边界及截断最大步已在既有retention证明，不在此重复发布另一份规范。

## C5：源接口成本和测试范围

当前reference graph的norm/link是精确Fraction；每个pair常数工作量，每个outcome O(KM)，四outcome有限可枚举。该接口不存在概率采样、矩阵求逆、求根、训练或native F/B。C1–C4的证明是成立的条件定理，未运行接口则不报告任何数值bound PASS。

本批8-case菜单只验证局部完整三维0/1/2代数和反例，不调用bounds.py。其静态源码审查和本文推导应与后续实际参数曲线资格分别记账。Root拟保留每方向10 logits的0/1/2界，可按同一curve_ref接本接口；在原件交付前不预填任何实际sup数。
