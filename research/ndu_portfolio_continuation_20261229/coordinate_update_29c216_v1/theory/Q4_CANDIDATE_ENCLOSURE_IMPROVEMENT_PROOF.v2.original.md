# 固定 Q4 策略的有限坐标单调更新：严格区间方案

状态：PROOF_AND_PROPOSED_PROTOCOL_ONLY。未运行候选、优化器、数学 helper、H 或 Git。
本稿只处理冻结 fixed-Q4 own policy 的同目标参数更新。它不对全动作最优值作光滑假设，也不声称已执行一次更新。

## 1. 唯一目标与已有证据

共享参数 theta=(theta1,theta2,theta3) 属 [-1,1]^3。冻结物理图给出请求内 origin、生成 law、输出 exposure；
固定策略依次为 root A、A/e0 处 B、A/e3 处 Reset、该 reset child 处 B、其余 Stop。
外部任务权重 mu=(1/2,1/2) 不训练；h=1/4、beta=1/2、gamma=4/5、P=1/2000；
Stop/Flow/Reset 费用和预算路径保持原输入。

定义 J(theta)=(V_0^pi(theta)+V_1^pi(theta))/2。
V^pi 使用每个节点自己的 policy children；Flow=-P+gamma G+(V_child-post_fee)，Reset=V_child-P。
初始层是固定 mu 的外部期望，不额外套初始 G+。beta=0 对照、beta=2 截断对照和 OPTIMAL 表都不是此 J。

物理父 MF：
3d477e16ae8261a53f49a5b3281acbce60d112ad261742ab3c7a738ce25a0fc8。
固定 13 点输入 SHA：
5c141e42e468e8ddc73dde52c5b51bdeb3cdd79db1d8edcf52cfb3ad09df0901。
Q4 v1r1 MF：
b6ba37f08d554553628e75f5891822a171c7938b3ca1d504176773fd7af5676e。
独立 d09/Q128 oracle MF：
72cf520e49bdc6e67238fb0134ab892c9ed3d4070c4dce544ab8a013cb31851a。

root 已报告两条实际完成；本新方案仍须绑定其完整 root actual admission 和相关原件，不能把口头完成消息替代原件读取。
离线期间未读取具体数值/导数符号，因此本稿不指定哪一坐标实际改善。

## 2. 为什么固定 own 目标在整个参数盒内光滑

按冻结费用预算，剩余现金 b 的 own 值满足 -1-bP <= V <= 0。
Stop 由原质量范围成立。Reset 严格降 fuel 且扣 P、减少一个费用单位，归纳保持下界。
Flow 预付 P，原子 post_fee=rP，child 预算为 b-1-r；
于是净 child 至少 -1-(b-1-r)P-rP=-1-(b-1)P，至多 0。
单调现金可加 G+ 的值在净 child 最小最大值之间，gamma<=1 对非正量不会降低下界，
再扣 P 即得到 -1-bP。此归纳只用于固定原费用和合法动作，不漏掉 reset 或 post_fee。

b<=8，故每个 Flow 的净 child 振幅 D<=1+7P=2007/2000。
令 m=sum p_i v_i，S=sqrt(1+Var_p(v)/h)，则
q0_i/p_i=1-beta(v_i-m)/S >= 1-beta D >= 1993/4000 >0。
因此本整个 theta 盒内 G+=G0，且没有内层 active-support 切换。
冻结 primitive 在固定 history 下光滑；有限 DAG、严格正 S 与固定 policy 共同给出 J 的三次连续可微性，
并可扩展到参数盒的邻域。这里没有对 Bellman max、离散 policy 改选、hard codec 或真实 foundation 模型求导。

## 3. 共享 value 与 law 两条导数不可混合遗漏

在固定 h,beta 下，
dG=sum_i q_i dv_i + sum_i psi_i dp_i，sum_i dp_i=0，
q_i=p_i[1-beta(v_i-m)/S]，
psi_i=(v_i-m)-beta[(v_i-m)^2-Var]/(2S)。
psi 是 centered law cotangent；q 是 value cotangent，二者不可替代。

Flow 梯度为 gamma[sum q_i dV_child_i+sum psi_i dp_i]，本 profile 费用不随 theta 变；
Reset 梯度连接同 theta origin 的 child，系数为 1；Stop 使用真实冻结 primitive 的 dquality。
沿 scalar DAG 的 incoming cotangent 累加所有共享子节点：Flow 乘 gamma q，Reset 乘 1，初始种子为固定 mu。
原 primitive 保存的是固定 history 对共享 theta 的总 JVP。
若用这些总 dp、dquality 累积 theta 梯度，就不能再沿 physical-parent 路径重复累积同一部分。

此节说明待用导数确实属于同一 J。实际需要完整 q/psi、moment、reverse 和独立 oracle 原件准入；
仅数值相交不是从零证明某个错误导数正确的充分条件。

## 4. 十二个候选与可行域

首轮唯一基点 theta0=(0,0,0)。候选集合固定为
theta0+sigma*a*e_i，i=1,2,3，sigma in {-1,+1}，a in {1/128,1/64}。
加基点正好是已登记 13 点；不新增图、不删候选、不因结果好坏改步长。

一般基点的可行条件是 0<a<=1-sigma*theta_i；本首轮所有候选严格可行。
参数合法性必须从原 Fraction 输入核，不用浮点近似判断。
这里只允许单坐标一步。把三个轴向改动同时相加需要混合偏导或整条联合路径证据，当前六个轴向 segment 不自动覆盖。

## 5. 证书 V：点值差区间

假设原件已分别严格证明 J(theta0) 属 [L0,U0]，J(theta_c) 属 [Lc,Uc]。
则精确增益 Delta_c 属
I_V(c)=[Lc-U0,Uc-L0]。

若 Lc-U0>0，候选严格改善同一 J。此结论不依赖梯度、不需要把候选内的区间最大下界标签当精确最优动作。
若区间重叠，只能说这一证书未分开，不能认定没有改善。

## 6. 证书 D：整条有向 segment 的一阶导数

定义 f(t)=J(theta0+sigma*t*e_i)，0<=t<=a。
若已验证整个 segment 上 f'(t) 属 [l,u]，则由积分恒等式
a*l <= Delta_c <= a*u。

若 l>0，这是直接单调路径证据。不能用仅基点的 f'(0)>0 替代整个 segment 结论。
反例 f(t)=t-Mt^2：f'(0)=1，但 Ma>1 时 f(a)-f(0)<0。

可用已有 oracle 整段 interval jet 的导数分量建立此证书；必须先核其区间覆盖的是同一 theta segment，
而非仅两个端点。若原件没有这一整段分量，不得补填。

## 7. 证书 T：二阶项和三阶严格余项

采用明确的 normalized-jet 约定：
j1=f'(0)，j2=f''(0)/2，j3(t)=f'''(t)/6。
假设 j1 属 [dL,dU]、j2 属 [cL,cU]，且整段 |j3(t)|<=B3。
Taylor 积分余项给出
Delta_c in a[dL,dU]+a^2[cL,cU]+[-a^3 B3,a^3 B3]。

若使用未定向坐标导数 J_i，则 [dL,dU] 在 sigma=-1 时应取 [-U_i,-L_i]；
二阶项不随 sigma 反号，三阶余项取绝对上界。
若原件保存的是 M3>=|f'''| 而不是 normalized j3，则必须用 B3=M3/6。
不能漏因子 6，也不能把 epsilon^2 B3 的 FD 余项直接当函数值余项；后者是 a^3 B3。

可检验的充分条件：
dL>0，且 a*max(0,-cL)+a^2*B3 <= dL/2，
则 Delta_c >= a*dL/2>0。
更常见地，若整个段 |f''|<=B2，则
Delta_c >= a*dL-a^2*B2/2；
B2>0 且 a<=dL/B2 时，仍有 Delta_c>=a*dL/2。
B2=0 单列为线性下界，不作零除。

上述条件都是充分条件；未通过不能升级为“该参数不可改善”。
现有固定步长均未通过时保留 HOLD，不能在同一冻结实验中偷偷改成更小步长。

## 8. 中心差分证书只能按其已证明余项使用

对未定向坐标函数 g(t)=J(theta0+t e_i)，在 [-a,a] 有 |g'''|/6<=B3，
则
|(g(a)-g(-a))/(2a)-g'(0)| <= a^2 B3。

若点值只有区间，先用严格端点除法得到中心差分区间 I_FD，
再扩张成 I_FD+[-a^2 B3,a^2 B3]；此扩张才是基点导数包围。
它可与经过独立证明的 moment/reverse/oracle 梯度区间相交。
相交是证据一致性门，不替代任何一路的来源、平方根见证或余项证明。

六个原 segment 对应三个坐标与两个半宽；用于较小候选时可使用覆盖它的较大段界，但必须显式记录包含关系。
不能把这六段外推到新基点或联合方向。

## 9. 合并、选择与 HOLD

对每个候选，把所有已经独立成立的增益区间取交：
I_c = I_V intersect I_D intersect I_T，
缺少的证书不参与，不作假设。
若交集为空，证据互相矛盾，必须 SOURCE_EVIDENCE_REJECT，不能挑有利一路继续。
若 lower(I_c)>0，候选 eligible；否则保留 HOLD_UNSEPARATED。

在全部 12 个候选中按 lower(I_c) 最大选择，严格同值按固定输入注册序。
选择前仍保留每个候选、每个分量界和所有 HOLD。
若无 eligible，输出 HOLD_NO_CERTIFIED_STEP，不输出 stationary、global-optimal 或未改善的结论。

若选到 c*，定理为
J(theta_c*)-J(theta0)>=lower(I_c*)>0。
这只是固定 pi 的精确同目标一步改善；不是对 theta 的全局优化，也不推出最优控制值 J*(theta) 的同样排序。

## 10. 费用、时间与质量解释

本更新维持同一 gamma、同一 policy 和费用规则，故比较没有改变目标定义。
但是 p_theta 变化可以改变不同深度、不同费用路径的权重；NDU 的改善仍不能自动叫作原始质量提高。

在全支持 signed 公式合法的本盒内，固定策略还允许 nominal discounted occupancy 的精确展开：
J = 折扣终端质量
    - 折扣 Stop/Reset/pre/post 费用
    - sum_flow occupancy_s*gamma*h*beta*(S_s-1)。
Flow 的 nominal 占用沿 gamma*p 传播，Reset 沿 1 传播；它不同于梯度的 gamma*q 占用。
若输出归因，须按此完整同目标恒等式或原始逐节点关系核，不能把风险项、费用项或等待效应删除。
当前方案无需生成新归因 actual 才能证明严格 J 增益，但最终表述应保留这个范围。

## 11. 一个可执行的最小保存检查器合同（尚未实现）

输入：
1. Q4 v1r1 完整实际 producer/reader 身份及 root admission；
2. Q128 独立 producer/reader 完整实际身份及 root admission；
3. 同字 FIXED_INPUTS、policy、h/beta/gamma/P/mu 和所有相关 source pins；
4. 13 点 own-value 原件、3 个基点方向原件、6 个完整 segment jet/FD 余项原件。

只消费已保存算术；0 build_graph、0 forward、0 solver、0 sqrt、0 FD 重算模型、0 actor 更新。
读取后严格核值表属于 own，不借 OPTIMAL upper 作为候选 own value；
13 点完整且唯一，12 候选完整，六段的实际 theta 范围和 jet 约定逐字段核。

输出：
全部源与原件 pins；baseline；每候选 theta/可行域关系；
点值差界、方向界、Taylor 界、FD 基点导数界及其来源；
非空交集；eligible/HOLD；确定性 selected 或 null；
严格正增益 Fraction 下界；scope；完整错误与失败前缀。

数学范围固定为 13 个点、3 个基点方向、6 个 segment、12 份候选证书和一次有限选择。
字节/CPU/AS 资源帽须在恢复后按真实原件尺寸另封，不能用尚未读取的数据预填完成。
候选选择是新保存算术步骤，尚未执行。未来若实际运行，此结果应单独立项，不回改旧 Q4/Q128 结果。

## 12. 后续迭代的界限

首轮证书不自动支持第二轮。若 theta 已移动，必须对新的基点及候选重新形成同目标有效原件和覆盖其路径的导数/余项界。
固定图可能仍可用，但不能重用旧轴向 segment 冒充新基点邻域。
若要做多步更新，可以每步只接受严格增益证书，从而有限步序列单调；没有额外紧性/误差/步长条件，不声称收敛到驻点。
即便有驻点结论，也不是神经参数全局最优或 hard codec 训练闭合。

所有实际字段仍为 null。本稿没有运行任何候选或实现更新。


## 13. 完整性与有限选择的精确边界

启用哪些证书（V/D/T/FD）必须在下一源码冻结前根据实际原件 schema 确定，不能在看见候选结果后逐例挑选。
所谓“缺少的证书不参与”仅指整份冻结协议明确没有要求的证书类型；
任何已经登记的原件、候选、方向或 segment 缺失，都应拒绝整个输入，不能跳过。
任一已启用的证书相交为空，也应拒绝整次选择，而非只丢弃这一个候选后继续。

对 12 个候选，每个有效增益区间记为 [l_c,u_c]；另加入 current 的精确增益区间 [0,0]。
max-lower 选中的候选只保证其已认证改善，不保证它就是这 13 点的真实最大值。
若需要有限集合的额外误差报告，可直接给
max_c Delta_c - Delta_selected <= max_c u_c - l_selected。
右端由完整登记集合计算，始终是有限集合内的界，不是全参数盒的最优性误差。
只有当 l_selected >= max_{c!=selected} u_c 时，才能另声称该候选在登记集合内最优（允许并列）。
以上附加界不要求新的模型值，也不改变严格正增益接受门。
