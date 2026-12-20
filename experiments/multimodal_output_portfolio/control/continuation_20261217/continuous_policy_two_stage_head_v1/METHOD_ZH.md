# 两阶段 remaining 共享头：真实子类的有界构造

本说明补封已冻结的SOURCE/INPUT/PROCESS；ROOT已唯一实际运行，原件与终态另行保存。作者未运行、导入、AST或优化。原常数头六候选均未过32原门的历史不动；不将其写成不可行证明，不修改原κ或数值margin。

## 1. 原115参数中的显式构造

固定已保存特征 f=(h16,r,1-r,mask4)，root r=1、child r=1/2。源事前逐词核72条feature的remaining两词及四个mask=1，五动作合法。

每动作选择预激活 R_i,C_i，设 W16_i=R_i−C_i、W17_i=−(R_i−C_i)、b_i=C_i，其余h/mask权重全0。原仿射头在root恰为R，在child恰为C；不新增架构、隐藏context输入或逐节点自由参数。

两个阶段各取 p∈P15={p≥0,Σp=1,p_i≤15p_j}，令q=(1+11p)/16、ell=centered(log p)、阶段预激活=atanh(ell/1.5)。所有p_i>0且|ell_i|≤log15/2。

box4充分界用有理Taylor证明：e^4>Σ(k=0..4)4^k/k!=103/3，故tanh2>50/53；e^(14/5)>Σ(k=0..5)(14/5)^k/k!=720653/46875>15。因此log15<14/5<150/53<3tanh2。各阶段|R_i|,|C_i|<2，遂|R_i−C_i|<4、|b_i|<2，115词全在box4。

这是完整shared115的实数子类。程序只保存精确q,p及参数表达式，不执行log/atanh、不产生F32权重；实数构造不授予Torch实际law、Hamilton、细票或部署。

## 2. 八变量双线性质量问题

qR,qC各前四坐标自由，第五由和1补齐。对每请求，u_root,b=qR_b，u_(a,±),b=qR_a*qC_b/2。八请求共用同一root表及同一child表，完整360占用量保留原physical chance/flow/公共与feature alias。

直接从原MATRICES展开原32普通质量F_quality u−κ与24 normalized A。单项式为1常数+8一次+16 root×child交叉，共25项。先Fraction精确居中合并，再转float提案。目标仅找可行点：max τ，A_i u−d_i≥τ；d_i仍为原δ64/s_i。八text支持行须恒0，不另施正margin；没有把每请求约束平均成1/8。

各阶段20个P15行是240q_j−16q_i−14≥0，给9/122≤q_i≤23/38。搜索为8个概率坐标加τ，不是P21外松弛。

## 3. 固定提案与精确后验

三起点依次为两阶段uniform；两阶段保存共同票[3,2,2,3,6]/16；保存根耦合LP的八root均值加其全部child按reach加权的单一child均值。第二项不冒充完整incumbent（另核唯一例外根）；第三项只选起点，不导入旧solver，不假称质量被平均保留。child均值=Σu_child,b/Σchild reach，分母须正。

各阶段必要时沿uniform作精确P15修补：取所有违反线性行允许的最小线段比例，再乘(1−2^-40)；已在域内则不变。修补只保证概率域，原质量必须重新全算。

每起点一次SLSQP≤80迭代、ftol1e−12、完整解析Jacobian；24质量约束含双线性链项，40ratio按各自阶段，τ导数分别−1与0。没有模型forward/backward、有限差分或autograd。数值success不是验收依据。

最多六个候选均用准确有理概率重核232E、1800非质量F、32原κ和24个δ64余量；直接360占用量与25项多项式必须完全相等，scale乘回raw margin及δ64也逐项核。分别报告original_floor_feasible与exact_binary64_margin_feasible，保存全部余量，最佳仅按精确τ排序。有限未获点只UNKNOWN，不证明子类或shared115空，也不证明全局最优或NDU改进。

## 4. 差分与资源

基准b9f3c4f8b6a69d6c152b065bcfc36cdfd6beb948，新源e850355bd5fd934de04ade4cad41d7e9adb2a806。19组有序替换/27位置完整正反同；19个顶层helper正文不变，含算术/读件/出版/限额。schema和字段显式两阶段，不覆盖旧件。

资源不增加：CPython3.12.16/numpy2.3.5/scipy1.17.0，-I -B -u；3×80SLSQP、1200目标调用、1600约束fun/jac、240callback；显式add/mul≤750000，输入及导出q,p512位、合成4096位、临时8192位。不是所有SciPy/Fraction指令计数。

CPU工作25/封存28秒，RLIMIT_CPU30/31；墙工作40/封存43秒，45秒alarm；AS512MiB、FSIZE1MiB、NOFILE64、单CPU affinity、nice≥15、六线程环境变量1。无cgroup/外部watchdog，不宣称实测线程数。

四输入619808B；七输出单件1MiB、合计4MiB。完整normal0、七件manifest、输入后像才算完整运行。primary错误与出版错误分开保留；旧训练和constant负结果完整保留。ROOT报告的本次正见证仍需独立保存数据复核及后续F32实现，不在本说明中冒称已部署。
