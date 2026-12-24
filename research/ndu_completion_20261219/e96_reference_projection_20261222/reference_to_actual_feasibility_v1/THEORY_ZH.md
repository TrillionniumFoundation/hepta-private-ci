# 冻结参考约束到实际 F64／q+ 端点的条件性桥接

本文不回写既有方向、模型结果、验收门或失败记录。固定原512个训练ID、96列顺序、均匀root主目标、r=1/16、eta=5、epsilon=1/512及八个t_k=2^{-k}（k=0,...,7）。数学条件不依赖未来结果；本次已闭合保存诊断另列ACTUAL_EVIDENCE_ZH.md，未知全段余项不从端点填入。来源见SOURCES.md及SOURCE_BINDINGS.json。

## 1. 三类对象与保证的分布集合

实际q+概率为q_{x,l}(s)，原返回F64 reward作为精确实数记R_{x,l}(s)，l遍历共同320个终端历史。定义M_x(s)=sum_l q_{x,l}(s)exp(-5R_{x,l}(s))>0，J_w(s)=-log(sum_x w_xM_x(s))/5。quality、pixel、MAC按物理q+期望定义，signed harm为h_x=(-quality_x,pixel_x,MAC_x)；MAC不使用效用风险倾斜权重。[S1–S3]
令u为均匀分布，w^j=(511/512)u+(1/512)delta_j，W_epsilon=conv{w^j}。前后端点使用同一w，不能分别选择两个context分布。
**顶点定理。** 当前s在W_epsilon内满足全部hard非增，当且仅当1536个w^j·Delta h_c<=0；满足全部root严格增加，当且仅当512个w^j·Delta M<0。前者由线性函数极值，后者先用log单调性再用线性moment差。
对w=sum lambda_j w^j，moment ratio是各M_{1,j}/M_{0,j}的凸组合，重权为lambda_j M_{0,j}/sum_i lambda_i M_{0,i}，M_{0,j}>0。因此最差root gain=-log(max_j M_{1,j}/M_{0,j})/5。有限全部顶点严格给出正最小增益。
这里只覆盖固定训练context集合和当前有限entropic目标；不覆盖新输入、任意状态条件律、反复重新规划、一般recursive NDU或共享参数全局最优。一次候选评价期间参数固定。

vertex_rows.py保存正参考因子mhat_j、moment线性系数dhat_j及hard行H_j。实际源码构造R_j=-dhat_j/(5mhat_j)，g=-dhat_u/(5mhat_u)，各输入量按(511*mean+该输入)/512混合。[S4]
它们是冻结有理系数，不自动等于机器q+映射的导数，也不要求mhat_j=M_{0,j}。参考字值准入为H_j·s<=0、R_j·s>0、p=g·s>0和||s||inf<=rt。数值proposal的浮点容差不参与原有理行的独立160-bit外包判定。[S5,S6]

## 2. 不要求机器可微的充分条件

把有利实际量记为F_i（root为J_w，hard为-w·h），有利参考行为a_i（R或-H）。只要有同一实际存储步s的单侧依据
\[
F_i(s)-F_i(0)\ge a_i\cdot s-\rho_i(s), \tag{1}
\]
root满足a_i·s>rho_i便严格改善；hard满足a_i·s>=rho_i便非减。rho可为单侧界，不必非负。
若仅知道非负绝对余项界，hard线性裕量为0时，式(1)只有rho=0才足以判通过；若另证单侧余项<=0，零裕量仍可安全。零裕量本身既不证明可行有限步，也不证明不可行。
均匀root原Armijo使用p=g·s，不是g·(rtz)。真实gain>=p-rho_u且rho_u<=3p/4可保证真实Armijo；脚本接受保存区间下端G_lo，故预测性保证还须omega>=Delta J_u-G_lo，要求rho_u+omega<=3p/4、p>0。
已评价的gain区间宽度是一个事后omega；没有全域数值误差界时，不能提前置零。cheap三门以原F64叶值和q+精确有理均值定义；该定义之后不再虚构浮点求和误差。理想实数评分的误差属于参考桥接。

## 3. moment形式保留两个基线的差别

定义残差E_j^M(s)=Delta M_j(s)+5mhat_j R_j·s。它是恒等定义，不预设可微性。已证E_j^M<=B_j^M时，
\[
B_j^M(s)<5mhat_jR_j\cdot s \tag{2}
\]
足以使该实际顶点root严格改善。mhat_j>0；实际M_{0,j},M_{1,j}>0；不能把mhat_j替换成实际M_{0,j}。
若M_{0,j}<=U_{0,j}、U_{0,j}>0，令d_j=5mhat_jR_j·s-B_j^M>0，则由log(1+y)<=y，
\[
\Delta J_j\ge-\Delta M_j/(5M_{0,j})\ge d_j/(5U_{0,j})>0. \tag{3}
\]
若使用独立moment比值包含，则须旧区间下端L_0>0，可用(1-U_1/L_0)/5；不能把这条比值式与式(3)的上分母U_0混配。Delta M尚未确定负号时必须完整有符号区间除法。
均匀Armijo的一个零新log充分条件为
\[
5mhat_u p-B_u^M\ge5U_{0,u}(p/4+\omega),\quad p>0. \tag{4}
\]
它可能保守，但明确保留参考／实际基线和保存区间损失。原K_log=(y-log(1+y))/5>=0仅隔离最后moment→CE变换，不界参数→moment或机器评分的误差。[S1]

## 4. 合法余项拆分

选定明确光滑参考f_i，实际F_i=f_i+b_i，b只需在比较点定义。对实际s恒有
\[
\Delta F_i-a_i\cdot s=(Df_i(0)-a_i)\cdot s+
[f_i(s)-f_i(0)-Df_i(0)\cdot s]+[b_i(s)-b_i(0)]. \tag{5}
\]
若整个线段上Taylor界为L_i||s||inf²/2、||Df_i(0)-a_i||_1<=delta_i，且paired桥增量绝对值<=B_i^{pair}(s)，可取
\[
\rho_i(s)=delta_i||s||inf+\tfrac12L_i||s||inf^2+B_i^{pair}(s). \tag{6}
\]
单点Hessian、两个端点差或单个基线桥都不能替代这些全段／paired条件。moment同理，只将a换为dhat=-5mhat R，不要求所选f(0)=mhat。
若逐输入有有效同向界rho_x，顶点可取(511 mean(rho_x)+rho_j)/512。非负权重传播不再乘512；输入特有的界必须逐项混合或用声明统一上界，不能以未经证明的“平均Hessian”替代。

## 5. q+跳变、固定上游与可分离项

返回F64概率字先作精确有理归一化得到Pstar；positive_midpoint在这些比值上作整数midpoint分配，不是浮点CDF误差。同cell只消除某些count变化，不消除叶图像／reward变化；跨cell也不自动不可行。[S1,S2]
同一端点payoff v满足|E_q v-E_Pstar v|<=span(v) TV(q,Pstar)，TV为半L1。两端paired law增量可用两端界相加，但一般不随||s||消失。moment须用exp(-5R)的span，CE还需正moment分母，不能拿pixel的[0,1]直接代替。
在原frozen_upstream、完整叶集与I_i／IT_ij相同image及pixel字条件下，
\[
\Delta pixel_x=\sum_iw_i\Delta e_{I_i}+\sum_{ij}v_{ij}\Delta e_{TI_{ij}}. \tag{7}
\]
actor2 STOP/T与pit token分流精确抵消。剩下图像／评分变化和参考桥，不能把pixel升高直接归因I→IT增多。quality/correctness随token分流变化，不享有此抵消。[S1,S3]
原物理MAC满足Delta MAC_x=3200 sum_i w_i Delta(c_{actor2,T}/Q)，Q=2^52。相对两端返回权重精确归一π，至多两正支持给
\[
|\Delta MAC_x-3200\sum_iw_i\Delta\pi_i|\le(9600/Q)\sum_iw_i. \tag{8}
\]
它不要求同cell，只关闭整数分配相对normalized返回概率的部分；不能关闭normalized返回值相对锚定光滑参考的部分，也不能把raw p_T投影当normalized π。[S1]

## 6. 可构造的pixel／MAC光滑子界与剩余机器桥

以下是数学条件式，没有本轮新数值。对同一两bias物理方向(d64,u32)，固定真实W=image_refiner.2.weight和上游context，沿θ(τ)=θ0+τ(d,u)定义
\[
D_j=|d_j|+\sum_l|W_{jl}||u_l|,\qquad H_j=2\sum_l|W_{jl}|u_l^2.
\]
理想tanh/sigmoid图像满足|Y'_j|<=D_j/4、|Y''_j|<=(D_j²+H_j)/4，覆盖整条线段。[S2]
pixel参考须保留原权重beta_j=(1+3 target_j)/sum_l(1+3 target_l)，beta>=0、sum beta=1；不是无权MSE。Y、target∈[0,1]时，
\[
e=\sum_j beta_j(Y_j-target_j)^2,\quad
|e''|\le\sum_j beta_j\{(5/8)D_j^2+(1/2)H_j\}. \tag{9}
\]
这是2[(Y')²+|Y-target||Y''|]的上界。式(7)以固定w/v混合，再乘τ²/2得到Taylor余项。若改用此理想reference，原AD行与它的系数差及实际scoring机器差仍按式(5)保留。
actor2固定上游logit差对image仿射，系数a_j=(alpha_{j,T}-alpha_{j,STOP})/scale_j，其余特征冻结。S1=sum|a_j|D_j，S2=sum|a_j|(D_j²+H_j)，则理想sigmoid π满足
\[
|\pi''|\le S1^2/64+S2/16,\qquad
|C_{MAC}(\tau)|\le1600\tau^2\sum_iw_i(S1_i^2/64+S2_i/16). \tag{10}
\]
输入／prefix的界不同就逐项加权，不能拿未声明的平均替代统一界。CostExpansion使用1-h²、Y(1-Y)、π(1-π)锚定因子；本节对h=±1、Y=0/1、π=0/1明确采用相应常值延拓，导数为0，不使用无定义的atanh/logit。[S7]
quality与moment可在同一固定320叶实数图上用有限区间导数链界：乘积保留全部乘积法则，归一分母需正下界；reward的叶MAC是常数，exp(-5r)二阶界是其值上界乘(25|r'|²+5|r''|)。原reward是F64的5e-6乘减，不是MAC/18000。[S2,S3]
这给出可实现的生成路线，尚没有每一Torch／NumPy primitive的全域机器误差、AD系数误差或整域数值界。两个forward不能把它们补为0。

## 7. F64与有限八步窗口

定义u_k=rt_kz，从相同原96字形成候选，s_k是两个返回字的精确有理差，e_k=s_k-u_k。一次RN-even、最多一次inward nextafter后，原实现重新核实际s的盒、2048参考行和p=g·s。[S6]
若只对名义u作预测，须扣sum_j|a_j||e_j|。若已经用实际s算a·s，不再重复扣同一线性舍入项。非线性／paired余项始终须覆盖实际s。
对覆盖b_j+[-rt,rt]及其RN邻点的有限浮点格，设最大相邻间隔Delta_j。RN在盒内时误差<=Delta_j/2；越盒后一次inward选另一侧相邻有限数，误差<=Delta_j。需相邻数有限、原字可行；实际形成器仍显式检查。不能无条件按相对u的机器epsilon界；极小u可全部回到原字。
已证名义裕量>=At、余项<=Bt²+E且线性舍入／系数误差已入账时，充分窗口为At-Bt²-E>0（hard为>=）。E>0可产生正的下界步长，曲率可产生上界步长；缩步没有一般保证。只核原八个t，不扩大网格或重放请求。
某个实际字值满足参考门及有效式(1)/(2)/(4)，才有相应条件保证；这不证明first-feasible更早接受的点也满足额外robust分类。本轮first-feasible仍只依原五门。后继若想将实际robust加入选择，必须独立新协议，不能追认本轮。

## 8. 可证伪边界例，不冒充本项目新数值

| 例 | 相同或正的一阶信息 | 有限步结论 |
|---|---|---|
| 零hard裕量 | h(s)=s²、-s²、0均有h'(0)=0 | 分别违反、满足、恒等；无通用非零保证 |
| 点Hessian也零 | h(s)=s⁴ | 旧一／二阶均零，所有非零步仍违反 |
| 浮点格 | 原字b=2^53、|u|<=1/16 | 八步均可回原字；actual-word严格门正确拒绝 |
| 固定八步漏窗 | root=s，harm=-s+4096s²，s=t/16 | 最小s=1/2048，八步hard均失败；更小实数步可行 |
| q+向上跳变 | 两Bernoulli成本概率导数+1、-2，总参考导数负 | 第一项在向上midpoint边界，第二项在cell内部时，小正步总count反而增一 |
| q+平台 | reward固定，概率斜率足够小，八点在同cell | 参考root斜率可正，实际root增益全零 |
| 端点不识别曲率 | f_c(s)=f_0(s)+c s²(s-s_*)² | 两端值与旧点导数相同，二阶量可任意增大 |

q+两例选择合法内部正概率和同一量化规则，反驳“正参考裕量自动实际可行”；不是声称已保存三seed触发这些构造。浮点例也不是实际模型bias值。

## 9. 不改变物理网格的后继修正

保留数值primary与interior的两个固定端点zP、zI，沿z(alpha)=(1-alpha)zI+alpha zP，alpha=m/2^20、0<=m<=2^20。该alpha是primary权重，与原checker一致。[S5]
原infinity盒保留，不改r或八步，不把auxiliary margin最优当uniform root最优。后继先预声明一个原网格中的k及整个线段的有效residual／rounding界，不根据USPS或未来失败调它们。
给每条有利行的端点下界P_i、C_i及所需下界b_i，要求P_i+alpha(C_i-P_i)>=b_i，root用严格>。hard的b覆盖实际余项及必要舍入；root可用式(2)；uniform Armijo另用式(1)或式(4)导出的保守仿射条件。正权重使端点下界的同一混合仍是下界。
grid_repair.py只解这些已给定条件的固定20-bit网格交集，再按exact uniform g仿射目标选端点；若只有其单侧下界，则明确只优化certified lower objective。alpha形成前的线性目标不等于RN之后actual p的最优，更不是全96维LP或实际NDU最优。
该核不生成余项、不认证其来源、不更改实际门。任何b依据缺失，上游必须unresolved；不能填0。线段无合格网格点只否定此线段／这些充分界，不证明原问题不可行。
后继仍从原checkpoint形成全部八槽，复核实际s的2048行、p和p/4，执行原五门及first-feasible，保留not_run与单独fixed-epsilon实际诊断。若想依据新界跳过物理试验，需独立预声明“仅充分性过滤”，未试验不能标成实际失败。

## 10. 当前原件的可观测范围

消费original/candidate words与z后可识别u、s、e；仅有p只能识别g在s上的线性泛函。缺完整g不能算g·e；若只有同一g的若干p_k，可识别的其他线性泛函限于span{s_k}。两个端点不能恢复96维梯度。
完整CE_TRACE可给moment／gain包含、Delta J-p、最后log项包含及全部epsilon moment顶点符号。完整physical TRACE可给signed hard差、MAC normalized与count差及窄界。cheap拒绝的CE未评，root/log保持not_evaluated；physical TRACE里的CE恒None，不等于后来独立CE_TRACE不存在。[S1,S8]
这些是固定点残差或包含，不识别一般方向Df、曲率、全线段paired桥或新方向可行性。其他声明原件保存了完整向量时可另设有界只读分析；本包没有读取或重算这些向量。
本轮模型H0与三seed均值五门通过的历史事实保持；本次已闭合epsilon诊断仍有pixel／MAC失败，精确范围见ACTUAL_EVIDENCE_ZH.md。八点全拒、界未证实、预算未完分别留存，均不能升级为全局不可行或全模态NDU已闭合。
