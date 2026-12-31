# 固定20项 FW 区间接口资格：独立源码与算术期待审查

状态：SOURCE_ONLY / READ_ONLY。完整读取冻结源码并纸面复核，0 import、0 AST、0候选调用、0sqrt/isqrt、0H、0模型、0provider、0参数写入。本文不是菜单执行结果。

## 1. 全文读取身份

Root qualifier：Git blob 91f5327581e3b165937f6f42be525d3e20e77fa0，14545 B / SHA256 670b0e78eafb72484c30bef8064bf632147fcb80b1c559ef053a63c29bdcf85b。
接口 fw_interval_stage.py：Git blob 426a47eaecd02879462cdeec532c78826aa0c94f，12875 B / SHA256 f3e0caeadec14433c0d3921c0a24eac4e9e9a4d782630f01c4e89b6ffc89e1b1。
两件均完整读取，MODULE_PIN相同。源码完整包 e9a12ffd20d633adc4559e1d2c63ea2295315ab2，33514 B / 6779311354d38aeb0b6c2095d79f710f926d17f33729f05c48fbe917da5f8e1b。

未发现固定20项的算术期待或拒绝次序存在确定阻断。以下都是纸面推导，不预填实际PASS或计数。

## 2. 同事件随机费用

p=(1/2,1/2)，alpha=(1/2,1/2)，X两行为(0,0)、(-2,0)，同事件c=(0,1/2)。完整Y=(0,-3/2)，mu=-3/4，v=9/16。
E X1=-1，E(Y X1)=3/2，所以Cov(Y,X1)=3/4；错误地漏费用会得到无成本的1/2。
X2恒0，Var(X1)=1。

原F=mu-beta delta(sqrt(1+v/delta)-1)。
beta=1/4、delta=1时psi=5/4，F=-13/16，
g=(-23/20,0)，全alpha域曲率上界L=beta tr Cov(X)=1/4。

## 3. 十项正常合同

A：方向(-1/2,1/2)，导数23/40，范数平方1/2，gamma=1。
增益下界23/40-(1/4)(1/2)/2=41/80。

B：C=||alpha||^2，在此C=1/2、grad C=(1,1)、L_C=2。
F-C=-21/16，g=(-43/20,-1)，L=9/4。
gamma=(23/40)/(9/8)=23/45，alpha+=(11/45,34/45)，增益下界529/3600。
这是二次下界最优步，不适用另一固定gamma算法的迭代率。

C：两个gradient box均[0,2]，两个方向带均[-1,1]；
Gamma_upper=1，chosen lower=-1，LMO误差upper=2。
正确返回REFINE_OR_KEEP_NOT_OPTIMALITY，不将未证正增益写成全局最优。

F：宽化后的两行Y盒分别[-3/20,3/20]、[-33/20,-27/20]，
mu带[-9/10,-3/5]，方差带[81/800,81/100]。
外供sqrt[1,2]的平方覆盖完整radicand带。原精确点的F、两个梯度与v都被标准区间运算包含。此项不是任意输入的程序验证。

G：beta=0、delta=5时F=-3/4，g=(-1,0)，L=0，gamma=1，增益下界1/2。
零曲率分支没有除0。外供sqrt[1,2]仍覆盖89/80的radicand。

H：delta=1/4时radicand=13/4，sqrt带[9/5,19/10]，其平方端点81/25<=13/4<=361/100。
beta delta=1/16，风险惩罚带[1/20,9/160]，故F带[-129/160,-4/5]。
beta Cov=3/16，1/psi带[10/19,5/9]，梯度扣项带[15/152,5/48]，
故g1带[-53/48,-167/152]，g2=0。delta没有被误写为另一参数族。

I：alpha=(0,1)时Y=(0,-1/2)，g1带[-17/16,-18/17]、g2=0。
顶点1方向严格负，当前顶点方向0，因此Gamma_upper=0，正确STAGE_GAP_BOUND_REACHED。并不要求F值带缩成一个点。

J：2 L D_simplex^2/(t+2)+eta=9/(t+2)+1/10。
t=1、10分别31/10、17/20。只验证固定gamma_t=2/(t+2)定理的算术接口；未执行该迭代。

K：terminal=1/7；反递推1/5+3/7=22/35，再1/10+2·22/35=19/14。
须保留同一个true/optimal continuation与全状态动作域合同，不能省略任意critic误差。

L：给定实际端点差(-1/4,1/4)，g·Delta=23/80、||Delta||^2=1/8，
减去(9/4)(1/8)/2=9/64，得47/320。
它不同于B提议的23/45步；parameter_write_performed=false准确。

正常菜单A/B/C/F/G/H/I/J/K/L共10项，没有隐含第11项。

## 4. 十项拒绝及首先触发处

D：sqrt=(1,1)不能上包围25/16，消息external sqrt interval covers full radicand interval。
E：p=(1/2,1/4)总和3/4，消息exact fixed nominal law。
M：written alpha=(1/4,1)总和5/4，消息exact feasible simplex。
N：p=(0,1)先触发positive fixed support; delete zero atoms explicitly。
O：beta float先触发explicit Fraction required。
P：Fraction(1<<2048)有2049位分子，先触发rational bit budget。
Q：33个事件在矩阵形状检查前触发event cap。
R：17个资产在逐坐标检查前触发asset cap。
S：sqrt=(2,1)先触发ordered interval。
T：负value_tolerance触发fixed nonnegative bounds。

与各require先后顺序一致。只有预期StageRefusal及完全相同消息计为拒绝通过，其他异常须保留FAILED。

## 5. gap及范围

Gamma_upper=max_j upper(g·(e_j-alpha))是当前simplex的全局F最优gap上界。
C项为1，利用同坐标系数避免将同一个gradient box重复放大。

eta_LMO=max_j u_j-l_chosen是近似线性最大化误差，C项为2；它用于固定gamma率，不是当前最优gap或正增益下界。
actual_difference_gain则是给定两端点的F改善下界，L项47/320也不是最优gap。

H逆值gap还需除同域斜率m，且所有阶段RHS/最优值具有共同已证逆域。
本菜单m=1，仅验证接口，不新增真实H/profile/逆资格。固定p、X、同事件c、共同凸成本与完整约束的外部前件仍必须满足。
概率law或decoder随alpha改变时不能继续引用这个固定law凹portfolio结论。

## 6. 失败前缀和输出的窄检查

每项先记STARTED，返回正常或精确拒绝后才加completed；其他失败保留已完成前缀。
两个源在调用前后核大小/SHA、single-link常规文件、完整读取前后stat。
stdout限制65536B，逐次核实际写进度并flush。
predicate_checks_before_output字段名准确反映其不含write_exact内部的输出预算断言。
最终stdout错误仍依赖外部owner保留非零退出与stderr；不将本脚本称为任意进程/磁盘故障下完整持久化系统。

CPU15/20、AS256MiB等是候选帽，外部owner仍需监督和保全日志。
本报告没有启动该菜单，也没有预报实际谓词数或自然多模态性能。
