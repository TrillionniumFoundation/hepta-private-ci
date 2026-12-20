# Running-reward bridge 独立静态复核

## 结论

已完整审新模块293行、设计134行、全部固定15项图请求，以及原core全文；两输入桥仅审1–96行的GraphSpec及原入口。当前实际准入域中未发现新的阻塞性数学或接口问题。没有执行、import、AST解析、compile、H、科学或ref；测试/runner尚在准备，本报告不替其给出通过结论。

模块Git 49ec2125edba831eaa923f46b477a40ae8b0c887；全部依赖身份见SOURCES.json。

## 方程与三组导数

实现先取原child的mean和centered variance，再加一次h*r，解F(U)=h*r+mu-alpha*Var，F(U)=a*U+b*U^3。不是平移旧输出或平移child后套旧域检查。所有导数使用新U处的D=a+3*b*U^2：

- child: p_i*(1-2*alpha*(x_i-mu))/D；
- raw weight: ((x_i-mu)-alpha*((x_i-mu)^2-Var))/(Z*D)；
- rate: h/D。

raw-weight项保留归一化中心项，并复用原stable division helper。三Jacobian收缩使用同一列顺序，没有漏掉rate依赖theta的链，也没有转发旧zero-reward的profile_gradient。

反向DAG逐项累加重复child的adjoint，rate cotangent在所有父路径累加后使用lambda*h/D。所有提供的scalar及各branch正有限mass先验；只计算root可达节点的实际RHS。不可达rate/edge返回0。可达性按声明的边定义，包含零权重child，与返回raw-weight一侧导数一致。

RHS越域直接拒绝，不clip。h=0时rate导数0；边界导数是光滑延拓，只沿可行方向解释。全部已声明profile，包括不可达者，仍通过原validate。

## 原profile门与审阅纠正

原core Profile.validate将beta、cubic、dt逐项限制在[0,1e6]，GraphSpec.validate第42行实际调用它。因此a<=1+1e12、b<=1e12，单位域内3*b*U^2不发生大系数溢出。

对根u>0，未取min的解析上界满足(rhs/a)/u=1+(b/a)*u^2<=1+1e12<2^40。96次二分由此有足够尺度预算；源码在相邻浮点端点时停止。这是数值预算理由，不是独立IEEE或strict-real证书。

在读到core具体上界之前，我发过条件式检查：若cubic无限制，cubic=3*2^287、dt=1、alpha=beta=0、单child=1、rate=0，会让96次二分留下[0,2^-96]，上端polynomial=1.5，代码可选残差0.5的端点；另提示过3*b先乘溢出。正常全文读取core及GraphSpec后，已立即撤回这两项作为当前实现bug的判断：它们不在准入域。实现者确认保持冻结源码与菜单不变，并会把继承的1e6门写进文档。若未来扩大profile域，需要新版本重新审查，不能沿用本结论。

## 固定菜单的解析核对

8个接受例、5个拒绝例及2个共享theta probe，共15个请求；均未执行。手工等式核对包括：

- cubic例a=17/16、b=1/128、U=1/2，F(U)=545/1024、D=547/512；child梯度288/547与224/547，weight为-64/547与64/547，rate为256/547。
- alias DAG的child=5/8、root=49/96；child的lambda=1/3，所以rate cotangent分别1/6、1/4、0；三族共享theta收缩为1/192+1/288+1/96+1/64=5/144。
- h=0例值31/64，rate导数0；这只是接口边界，不是物理零时长随机核的证明。
- lower/upper边界只作可行方向解释，拒绝菜单的低/高RHS、非有限rate和行数错误与接口一致。

这些值是纸面解析预期，不是观察结果或差分运行。最终runner、测试、资源合同和真实正常终态仍由ROOT逐项验收。

## 保留界限

条件确定的节点rate可以依赖theta，但不等于随机edge/mark reward。后者C_alpha(X+hR)还含-2*alpha*h*Cov(X,R)-alpha*h^2*Var(R)，不能仅代入E[R]。本设计明确排除该模型。

结果是binary64参考及解析cotangent。边界附近数值拒绝不等于严格实数不可行；reported residual也不是区间证书。当前没有证明全局最优、质量约束、连续时间极限、真实多模态encoder/HIA/Torch接线。

同一theta列序、观察信息一致和阶段成本不重复收费依赖调用者的真实建图合同。shape与有限性检查无法独自证明这些语义。未发现阻塞问题不等于承认这些外部目标已闭合。
