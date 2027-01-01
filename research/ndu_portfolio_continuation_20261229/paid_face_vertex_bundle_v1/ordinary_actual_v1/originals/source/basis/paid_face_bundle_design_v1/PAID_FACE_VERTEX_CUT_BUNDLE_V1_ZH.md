# 同一已付费面上的多点顶点上界束：推导与有限算法 V1

状态：SOURCE_ONLY 设计，尚无新求解器、候选、fixture、AST 或实际运行。
只在已接受两遍点入口的固定目标上增加证据合并；不改原42/75/94/123包、原测试或 inverse 计费。
这里的“全局”只指同一个固定 paid face 上的共享权重；不是反馈策略、decoder参数或神经网络的全局最优。

## 1. 查重与真实增量

已完整读取旧 optimizer c2d3fe981f2159e1b3f7ea4fd287536b3f2cb560。
其 _point_bound 已按带符号梯度端点计算各 simplex 顶点方向；optimize 已保存全部点，逐face取历史标量upper的最小值和lower的最大值。
该实现没有求多个 affine cuts 的交集上界；其 optimize/evaluate_at 内部新建 Work，不能直接作为本次共享Work入口。
已完整读取近似内层稿 ad849889d6ccf4b30141063b6334831131387f3e。
其§2–3已有完整P0切线与区间顶点gap，§5已有 epsilon-supergradient/近似投影累计误差；这些均沿用，不重新提出。
原Gap22 kernel2abd3c32ebdb1ca14c7e042d776d9ee5d71bbff9保存了每个VertexRecord的vertex、direction、selected_gradient、products和cumulative。
新部分仅为复用这些逐顶点方向界，构造多点上界的交集，并用极小精确LP合并它们。

## 2. 固定对象与点证据

完整模型/动作轴K_full<=4；固定非空paid mask，其按原顺序保留k<=4个坐标，已付费零权重也保留。
同一epsilon满足0<=epsilon<=1/k。局部面 W={w_j>=epsilon, sum w_j=1}；未付费坐标严格为0且只通过原indices映回。
固定graph/policy、所有零质量边、报告表/paired outcomes、gamma/eta、费用/时钟、objective/law/report/epoch与矩形TV行集合C，全部与w无关。
各固定完整P∈C的函数J_P在W上凹且可微，使用原固定面共同ambient扩展的梯度，取值[-9,0]；定义R(w)=inf_{P∈C}J_P(w)。
这种凹性不延伸到max_policy，不允许改变paid集合、对w重校准行集合、耦合行约束或免费优化效用系数。

已有m个成功点，1<=m<=8。点i的完整P_i可以不同，但每个都在同一个C内，并保留全部实际prepared_law。
给定 L_i<=R(w_i)<=J_i(w_i)<=U_i<=0，以及包含同一J_i在同一w_i真实梯度的盒G_i=[glo_i,ghi_i]。
本首版只消费两遍Result及其原GapResult，不从任意caller手写的L/U/梯度标签制造这些前提。
即使P_i是在w_i按lower选行得到，形成切线后也固定这个完整P_i；不能随被比较的w重选行或拼别的模型梯度。

设r=1-k*epsilon，顶点v_j=epsilon*1+r*e_j。
从原Gap22读 c_ij=sup_{g∈G_i} g·(v_j-w_i)，即vertices[j].cumulative[-1]。
原单点上界为 Ubar_i=min(0,U_i+max_j c_ij)，原单点gap为Ubar_i-L_i。
这里没有删除原U_i-L_i的内层松弛。

## 3. 合法affine cut及区间信息

若r>0，任意w∈W有唯一z_j=(w_j-epsilon)/r，z∈闭simplex，w=sum_j z_j v_j。
对点i的同一个真实梯度g_i，
R(w)<=J_i(w)<=U_i+g_i·(w-w_i)
=U_i+sum_j z_j g_i·(v_j-w_i)<=U_i+sum_j z_j c_ij=:A_i(z)。
所以A_i是合法affine上界。无需假设同一g同时取得所有顶点的区间最大值；逐顶点不等式对同一g均成立即可。
该构造保留了原带符号顶点方向信息，但并未识别梯度坐标盒以外的额外相关约束。

epsilon=0时，
c_ij=(1-w_ij)*ghi_ij-sum_{l!=j}w_il*glo_il，且z=w。
因此可写A_i(w)=U_i-sum_l w_il*glo_il+
sum_j w_j*[ghi_ij-w_ij*(ghi_ij-glo_ij)]。
ROOT先前提出的粗cut U_i-sum_l w_il*glo_il+sum_j w_j*ghi_ij仍合法，
但它比本cut多sum_j w_j*w_ij*(ghi_ij-glo_ij)>=0，不能保证不劣于原Gap22。
例如纯代数输入w_i=(1/2,1/2)、U_i=L_i=-3、梯度盒[-1,1]^2：
原顶点上界=-2，粗cut标量上界=-1；两者都可覆盖常函数J=-3。此例不是新实际fixture。
epsilon>0必须使用真实截断顶点和z坐标；不能把epsilon=0公式直接套入而仍宣称原顶点等值。

若k=1或r=0，W是单点，所有方向为0。直接返回min_i U_i作上界，不除以r、不删除paid坐标；无需枚举LP。

## 4. 多点上界、所选点与不劣性

令H_raw=max_{z>=0,sum z=1} min_i [U_i+sum_j c_ij z_j]，H=min(0,H_raw)，L_best=max_i L_i。
有限cuts连续，simplex紧，所以H_raw取得；R*:=sup_W R满足R*<=H。
选择达到L_best的实际已完成点w_best，则
0<=R*-R(w_best)<=H-L_best。
有效输入必须满足L_best<=H；发现反序即报证据不一致，不把负gap剪成0。

对每个i，max_z min_l A_l(z)<=max_z A_i(z)=U_i+max_j c_ij，
所以H<=min_i Ubar_i，且H-L_best<=min_i(Ubar_i-L_i)。
增加完整点时cut集合增加、L_best不减，精确证据gap不增。
这不是旧optimizer已完成的逐点scalar-min本身；严格改进只可能来自共同上界交集。

输入cut来自不同完整P_i是合法的，因为每个都全域上界同一个R；
同一cut内部的U_i、梯度和point必须成对来自它的同一个完整P_i。
不允许把某模型最小U与另一模型梯度拼成新cut。

## 5. 至多494个精确基

将a_ij=U_i+c_ij，LP为max t，约束sum_j z_j=1、z>=0、t<=sum_j a_ij z_j。
值域上端0在LP完成后外部截取，不作为第9个cut加入；这样点数仍是m<=8。
该polyhedron向t负方向无界，但最优值有限且可取得。最优面t=H_raw是simplex内的非空紧多面体，存在顶点。
该最优面顶点也是全polyhedron顶点：若它是两可行点的非平凡中点，线性目标的最优性迫使两点同在最优面，矛盾。
若该顶点的正支撑为S、|S|=s，则其余k-s个z约束活跃。
在归一约束之外，必须能从活跃cut取s个独立行I；故s<=min(k,m)。

枚举非空S⊆{1..k}及I⊆{1..m}、|I|=|S|，解其s+1方程并核所有原m个cut。
奇异基精确跳过，非奇异解须核z>=0、sum z=1和所有cut；允许边界零值造成重复代表。
总基数sum_{s=1}^{min(k,m)} C(k,s)C(m,s)<=32+168+224+70=494。
退化/重复cut不会漏掉最优顶点，因为仍存在独立活跃子集；按字典序稳定取并列代表。
完整枚举无可行基是内部不一致，不返回一个伪造上界。

可用整数cofactor求解而不引入通用LP库：
每行先写a_ij=B_ij/T_i，T_i>0；活动方程为sum_{j∈S}B_ij z_j-T_i*t=0。
首行是(sum z=1)。计算删去首行及各列的s×s带符号cofactor N_j、N_t；
D=sum_{j∈S}N_j，D=0为奇异，否则统一正D后z_j=N_j/D、t=N_t/D。
只需s+1个s×s行列式，s<=4，每个至多24个有符号乘积；无需浮点高斯消元或容差判秩。

## 6. 真实源域给出的整数上界

这不是任意512-bit GapInput的通用LP。两遍源的weights来自原leaf.Input/COMMON_BITS门：
每个权重为规范Fraction，所有权重分母LCM D_i<2^128。
epsilon仍复用原桥允许的规范Fraction A/B，B<2^512；不错误声称其只有32/64bit。
原point value/gradient由P256转换，S=2^256，|U_units|<=9S、|gradient_units|<=S。
令T_i=S*D_i*B，则T_i<2^896。真实vertex方向的分母整除D_iB，其l1范数<=2。
因此每个a_ij的整数分子可直接在共同T_i上形成，|B_ij|<=11T_i<2^900。
这同时提供对原Gap记录的整除/范围交叉检查；不用八个T_i的全局公分母。

四阶cofactor的每个乘积<2^3600，24项和的绝对值<2^3605；
D为最多4个cofactor之和，|D|<2^3607。
完整cut代入交叉整数保守<4512bit；两个候选t的精确比较<7216bit。
最终H-L_best分子/分母可保守取3872bit，映回w=epsilon+r*z可保守取4120bit。
因此可采用独立新LP中间8192bit硬门而不放宽原任何门；先查输入/操作数宽度，再乘加或gcd。
若仅知4个权重各128bit而未证明共同LCM128bit，上述7216界不能直接成立；该共同分母门必须重核。
LP最优w可能超过原权重128bit/common128门：它只能作上界证人，不能直接交下一oracle并冒称已准入。

## 7. 精确输出与向上显示

主要结果保持exact Fraction H_raw、H、L_best、gap及完整LP基证人。
如需P256显示，H_up=ceil(S*H)/S，保留exact H另列舍入；H<=H_up<H+1/S且H_up<=0。
gap_up=H_up-L_best有效，已付费face映射和所选已评估点不变。
“不劣于旧scalar-min”首先比较exact界；对统一ceil规则也保持不劣。
不能拿新向上舍入值和旧未舍入值直接宣称数值不增。
bundle的H是R*的全局上界，不是某个P_i在某点的J_i上界；不能把H配任意点梯度再送入Gap22。

## 8. 预算截断与失败边界

不完整枚举中已找到的最大可行t只是LP最大值的下界，不能冒充R*上界。
若预算/时钟中断，保留此前已完成点的fallback=min_i Ubar_i及L_best；
未闭合LP只报告已检查基数、当前partial和未知的枚举结论。若完整枚举完成才采用H。
可以另行研究精确dual证人改善部分上界，但本首版不增加该算法或调用。
新状态不清空caller Work，完整点仍按原两遍成本收费；八个最大图不保证能在100M内完成。
原full inverse200000、point inverse100000、所有历史真实结果与旧测试均不改。
具体API、拟定费用和失败原件义务见同包INTERFACE_AND_FINITE_BUDGET_V1_ZH.md；它们尚待实现及源码独审。

## 9. 未提升的声明

physical cost、自然coverage、表示误差与新objective的真实decoder接线仍按原Result保持None/DENY_ALL。
C必须固定且各P_i真正完整可行；ID相同本身不认证模型、费用或历史事实。
没有新增model训练、source evaluator调用、投影数值试验、fixture或参考运行。
