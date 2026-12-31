# Root allocation_control.py 独立窄审

状态：SOURCE_ONLY。只读原文件，0 AST/import/候选/risk/H/model/provider，未修改候选。
原文件 /workspace/scratch/282018167c22/ndu_r383_root_recovery_v2/allocation_control_v1/allocation_control.py
完整228行及末尾换行已读，11638 B / SHA256 5b03a567b32f35ab58712f06d7ed6dff0666fa46b09d8d258b5dc6535ed670d1。
不是 Rust/Torch/数学资格实际PASS；下列固定期待尚未运行。

## R1. 数学与源码核对

weights为两项精确非负归一，a_h,b_h∈[0,1]，A=E a，B=E b，C=E ab。
按原00,10,01,11顺序，代码第96–98行升幂系数：
(1-B,-A+B+C,-C)，(0,A-C,C)，(B,-B-C,C)，(0,C,-C)。
直接展开每个latent的Bernoulli(a_h x,b_h(1-x))乘积得到这四式，故全x∈[0,1]非负且总和1，不是只在测试点成立。
max(0,A+B-1)<=C<=min(A,B)来自每个ab的点态界。
预算1仅删11，Z=1-Cx(1-x)>=3/4；预算2Z=1。端点零质量保留明确只属声明实数延拓，没有冒充原机器结构支持。

state的整数/type/0..2、i+s+budget=2、max(i,s)<=2-ticks与原CompositeState一致。forced STOP在weights/rates验证前返回是可解释的：该分支没有继续law，也没给出STOP数值；调用者不能把它当已评估终值。
FixedMask、00继续tick与STOP没有被合并。

cover的每个闭叶锚点属于叶，rho=max(x-left,right-x)，upper_i=hi_i+L*rho。
在同一完整目标的外部严格带和统一L前提下，每叶sup<=upper_i；完整相接的[0,1]分区给全域upper。直接STOP独立并入upper/lower。
MACHINE_SUBSET只限制eligible lower，未裁掉任何upper叶；无eligible且无STOP时lower/gap=None正确。
同值lower由Python max的输入顺序打破：STOP先于CONTINUE，CONTINUE依eligible_ids原顺序；这是确定的有限接口规则。
resolved_at_tolerance只标记，原叶仍全部返回。没有发现更改目标、隐藏风险/H调用或把conditional upper冒充神经全局最优的代码。

## R2. 一个确切失败前缀缺口

原第146–159行把已校验anchors仅放局部dict。
直到第167–169行才把anchors挂入journal，而此前还要完成全部sample、eligible_ids与leaves容器校验。
因此第二个anchor的binding或band拒绝时，第一个已经完整验证的anchor不在失败journal；eligible_ids拒绝时所有已校验anchors也同样丢失。
first_error本身保留正确。这是保存前缀缺口，不是多项式或cover不等式错误。

最小修复建议：
1. samples容器通过后立即建立anchors={}，把同一个dict挂到journal，并保存已验证target/witness_scope/L/tolerance；leaves=[]可同时初始化。
2. 每个anchor开始前记当前index，完成后anchors_completed=len(anchors)。对未验证row不复制无限制内容，只记录有限索引及已验证ID。
3. 后续原第167行更新不要覆盖已保存anchors；保留所有原数学/类型门。
4. 原before字节保留，新版本单独freeze。相邻菜单N2/N5要求真实失败后仍保留已校验anchor前缀。
若调用者只承诺输入冻结、没有逐项前缀承诺，这不影响数学值；本次任务明确要求失败前缀，故建议资格前修复。

## R3. 资源与类型范围

所有外部数值要求type(value) is Fraction，拒绝float/bool隐式数值；外部2048bits，工作16384bits；最多129anchors/128leaves。
绑定为恰好8个非空有界字符串，涵盖continuation_generation/setup_reference；这里只检查一致性，不证明其名称背后的实物。
内存输入无文件/网络/子进程；候选不改变参数，只写调用者fresh journal。

有限有理工作有真实上界：
两归一weights的约分分母相同q；四rate分母各最多2048bits。A/B/C与所有系数共享的分母可整除q乘四rate分母，至多10240bits；系数绝对值至多2。
Horner代入x分母平方后共同分母至多14336bits，条件概率的共同分母相消，结果仍受16384bit门覆盖。
这说的是约分结果。Fraction内部加乘会暂时形成更大交叉积，因此不能把WORK_BITS文案升级成“解释器每个临时整数绝不超过16384bits”；最大有限项数仍给有界临时工作。
cover中radius差最多约4097bits，L*rho和加band/gap的结果粗界不超过10244bits；存在门失败仍保留失败，不补近似值。
原没有独立外部wall/CPU owner；菜单后若执行应由根侧同类有限标准库owner监督。

## R4. 必须留在合同内的前件

- bands和L属于同一个完整目标、同一个固定W/同事件费用/clock/profile；真实机器Word目标或未舍入目标需要各自桥。只有binding字符串相等不建立桥。
- 若MACHINE_SUBSET的bands仍是Q_real，它只给Q_real在eligible控制上的条件lower；没有误差桥就不是实际浮点部署值的lower。
- 完整数值合法域写D_num(s,W,setup,profile)。现代码保留全部[0,1]upper，未根据incumbent失败删域，正确避开此量词错误。
- stop_band一旦提供就被当作同目标合法直接STOP；合法性与严格性是外部前件，而非tuple形状证明。
- 点带相互矛盾、L无效等外部假设不能由本模块全数识别。lower>upper只检测其中一种矛盾；不把成功返回视为外部区间资格。
- 当前输入x与系数使用精确实数，不调用原Fraction->float/log/softmax管线；endpoint_zero_mass_retained=true与machine bridge=false已准确声明。

## R5. 建议的最小实际资格范围

相邻FIXED_MENU.json预声明20项：7个mask正常、5个cover正常、8个精确拒绝。
所有期待来自以下明写小有理式或已知仿射/常数目标；不生成新风险/H区间。
mask主例w=(1/3,2/3)，rates=((1/2,1/4),(3/4,1/2))：
A=2/3，B=5/12，C=7/24；x=1/3的raw=(61,17,23,7)/108。
预算1为Z=101/108，p=(61,17,23)/101；rates全1且x=1/2达到Z=3/4。
两个端点及两种forced STOP分别保留。
cover用已知Q(x)=x-2或常数-3/2，直接给严格点带；STOP是独立给定数值带，绝非新H资格。
N2检查第二anchor拒绝时已完成前缀；N5检查eligible拒绝前两anchors已保留；其余拒绝覆盖状态、权重、hole、最后端点、负L、外部bit预算。
这些是真实错误路径的预期，不是故意抛出与候选无关的异常；所有negative都必须保留。
候选原版尚未执行；修复R2后再用新的完整source pin绑定一次资格，不倒写本次原版审查。

同行纸面窄核仅复核四系数、Z>=3/4和cover不等式，明确0工具/执行；不扩大成其已审阅整份源码。

## R6. Root 最小后继已只读接合，原版保留

Root随后提交同路径12003 B / SHA256 a459bc2531565e78e766784dd411d394f81e1e879226e3dcb28439ced4c44373。
我完整读回并以原全文作两个精确文本替换，重构字节与新全文完全相等：
- anchors={}之后立即挂入journal，增加current_anchor_index/anchors_completed，循环仅改为enumerate并在每行前记index；
- anchors[ident]成功写入后记completed=index+1。
除此之外所有原数学、类型门、返回值、后段journal更新逐字未变。
现在第二anchor binding拒绝可保存首个anchor、current index=1、completed=1；eligible拒绝前可保存两个anchor、index=1、completed=2。这里只作调用链静态复核，尚未实际触发这些拒绝。
FIXED_MENU已绑定这个新pin，N2与N5完整保留上述前缀期待。before source也在完整包中。

## R7. 独立乘积参考和必要cover反例

新增82行INDEPENDENT_ORACLE.py只对五个继续正常例计算逐latent四个Bernoulli乘积，再按物理budget条件化；不用A/B/C、Horner、候选函数或风险/H。
固定手写分数期待与该独立路径应同时相等，才能把一次运行报告为有限代数资格。
C0–C3的外部函数是Q=x-2，C4是常数-3/2；这些是cover逻辑的已知测试函数，不能写成原NDU数值资格。

两个具体错误会被合同排除：
1. 若因right anchor未在eligible lower表就删右叶，C1会错误只剩upper=-3/2，而未被证明非法的x=1具有Q=-1。eligible只是已经建立的lower见证，不是全域非法分类。
2. 令Q=-2+min(x,1-x)，L=1，只覆盖[0,1/4]和[3/4,1]、端点bands都为-2。若忽略hole，错误upper=-7/4会漏Q(1/2)=-3/2。N3用这个真实hole拒绝，不能只验两个叶分别的局部式。
空eligible的C2必须继续返回lower/gap=None，不能拿未获资格的最大anchor lower补齐。STOP的C3/C4保留直接值与tie规则，不经过H。
全包仍0 AST/import/执行；只做源码身份、文本差分和预声明输入构造。
