# Scalar-c A/B 独立静态数学与接线审阅

## 结论与范围

全文读取六件候选源/协议及固定旧 model.py、state_flag_kernel.py、torch_objective.py；并核对单参数理论和本轮 DESIGN。四个新 Python 仅 AST，不 import 候选、不构造区间数值案例、不打开 NPZ、不前向、不评分、不执行31例、不修改原件。

在声明的固定 CPU-F64 模型、320叶和 P*-anchored 单次 post-T 编辑范围内，未发现确定的区间包围、尾界、概率/收益索引或提案下界数学错误。31例/71检查的计数手工吻合；不表示数值资格已通过或实际编辑已接受。定理条件与模型重放不能由有限案例数替代。

一项非数值边界需保留：qualify_intervals.run 的目录/stream 创建在主 try 前，close 与 RESULT 写出也可能抛 I/O 异常。因此“任何失败均有 CASES/RESULT”不能无条件保证；早期或末期 I/O 错误由真实外部退出和 stderr 记录。代码不会把此异常转成 passed=true。此处不要求扩充数值套件。

## 1. 四则与向外舍入

令 S=2^160。ratio 先规范分母符号，再用 floor(nS/d)、ceil(nS/d)；负有理数的方向正确。加法、取负是精确端点操作；乘法在四角取极值并向外除 S，相关变量只造成过估计，不破坏包含性。

除法仅允许整个分母区间严格正。分子可跨0，商的极值仍由四角覆盖；负整数 times 正确交换端点。over 对正整数用 floor/ceil；absolute 的三个符号分支正确。无法分离的正下界直接拒绝，不当作已证明接受。

## 2. exp 的48项与10次平方

x∈[-32,32]，y=x/1024 满足 |y|≤1/32，dyadic 外包也不越过这两个可精确表示的端点。递推包围0..48阶 Taylor 多项式。

Lagrange 余项≤exp(|y|)|y|^49/49!。由 exp(1/32)≤1/(1-1/32)=32/31<2，固定 2/(32^49·49!) 是合法统一界。代码向上转成整数单位后对称加入[-tail,tail]。

正下端门通过后十次区间平方覆盖 exp(1024y)。负输入没有被按绝对值替换；依赖过估计仍安全。本审阅没有实际计算宽度或声称模型数据上区间足够窄。

## 3. log 与负尺度

对正端点 n/S，power=n.bit_length()-1-160 给准确二进制尺度。真实 v=(n/S)2^-power∈[1,2)；dyadic 上端可等于2，代码允许该安全外包。

真实 z=(v-1)/(v+1)∈[0,1/3)。128项展开到 z^255，尾项
2 sum_{k≥128} z^(2k+1)/(2k+1) ≤ 2z^257/[257(1-z²)] ≤ 9/[4·257·3^257]。
尾界针对真实点；多项式已对整个 dyadic z 区间包围，其上端略超过1/3不使证明失效。

log2 使用同一正确公式；负 power 通过 times 交换端点。外层 log 利用单调性，取低端点计算的lo和高端点计算的hi。ce=(-log(moment))/5 的符号与尺度正确。

## 4. 独立参照与固定计数

exp_reference 直接在 |x| 上求0..256阶 Fraction Taylor。第一漏项为 a^257/257!，后续相邻比率≤a/258<1，next_term/(1-a/258) 是尾界；负 x 对正界取倒数并交换端点。参照没有候选的1024缩放、ceil或exp调用。

log_reference 用逐次×2/÷2缩放及192项 Fraction atanh；第一漏项 z^385/385，尾界2z^385/[385(1-z²)]正确。负 power 的参照端点交换正确。两条参照仍共享标准库 Fraction，协议没有声称独立于标准库。

手工计数：
- 四则4×2=8；
- exp 5×3=15；
- log 6×2=12；
- odds 4×3=12；
- 向零6×3=18；
- 拒绝6×1=6。
共31例、71检查。contains 要求候选包含独立参照的整个区间，未以浮点接近充当严格误差。

Fraction→binary64 使用标准正确舍入；若结果超过原有理上界，只退一个 nextafter(...,0)，[0,32]域无溢出。六例的1+1/4 ulp、1+3/4 ulp、2^-1075、3·2^-1075预期方向正确；下溢例分别返回0、最小正subnormal。maximal 核下一正F64已越过有理上界。

资格仅核固定边界，不直接执行 cached/propose/local_curvature_upper、模型重放、q+或接受门，也不代替全部实数输入上的手工证明。

## 5. 完整树、指数矩与梯度

逐项对照原模型后，块序是 S10/T100/TI100/I10/IT100。k=10i+j；reward[10+k]和reward[110+k]正是同一 post-T 历史的停止/继续净回报。IT的pit[i,j]对应先按旧token i生成image、再产生j，没有轴交换。

每个保存F64条件向量用 Fraction 独立精确归一；at[:,1]与ai[:,2]非法槽强制0。320叶精确和1的条件与新P*声明一致，但不等同于原未归一F64 law或旧q52。

令 w=p0_i·a0_i,T·pt_ij，rho=at_ij,I，A=exp(-5R_T)，D=exp(-5R_TI)-A。other涵盖S/I/IT，折叠 other+sum w(A+rho D) 与完整叶指数矩一致。导数 sum w rho(1-rho)D 及 CE 导数 -M'/(5M) 符号正确；512输入先各求CE导数后平均，未先混合矩。

32个正确token叶为1+10+10+1+10，另至多5个错误token路由费，因此37个精确reward键上界合理。缓存不依赖重复图像计算逐位相同，不近似合并不同回报。

## 6. 一侧曲率和唯一一步

rho(c)单调；两端区间给 low≤rho(c)≤high。以精确回报次序 R_TI≤R_T 判断 D≥0，因为exp单调反向；没有猜跨0的差区间符号。D≥0取low、D<0取high，minimum是M的合法下包围。

|rho''|=rho(1-rho)|1-2rho|≤min(1/4,high,1-low)。numerator外包sum w|D|u，minimum.lo>0后得到 L_local≥sum w|D|u/(5M_min)。由 C''=((M'/M)^2-M''/M)/5，有 C''≥-L_local。

全局1/5来自每路径至多一次可编辑二元节点：score S=V(a-rho)∈[-1,1]，C''=(E_tilt[V rho(1-rho)]-Var_tilt S)/5≥-1/5。rho=0/1的固定支持分支导数0。因此每输入 min(1/5,L_local) 和其512平均仍合法。

梯度区间不跨0时，k为同向导数严格正下界。t_F64≤min(32,k/L)给LB=kt-Lt²/2≥0；t_F64>0时更有LB≥kt/2>0。L=0分支按已证非负曲率取32；不能把未分离分母当L=0。当前Unresolved返回0、其他结构/算术异常失败的区分正确。

结论只适用于冻结reward、physical/actor基点和固定树的连续P*-anchored tilt，不证明实际F64两元素编辑等于解析tilt，不对q+ counts求导。

## 7. 真实模型桥

load_model 直接取 standard_weight/standard_bias、mean/scale构建原JointLowCost，未作alpha/scale往返重构。参数逐项与STEP600的parameter::model.*字节核对，模型buffers对照checkpoint metadata。尚未观察这些门实际通过。

edit先复制调用者基准alpha/beta，仅改alpha[90,2]与beta[2]；要求no_grad及所有参数requires_grad=False，检查其余actor元素原字节。原features的90维确为used_T；实数新增c·used_T，但F64乘加/抵消可能漂移。drift记录三个阶段的位差和post-T residual是必要范围，不可删去。

body只包装原linear计费并调用原tree，finally恢复方法。actors额外计算同式logits后调用原action_probabilities，逐位核两条softmax路径；actor_actual与actor_audit分开登记，没有缓存logits+c替代实际权重。

按原形状手计body每input611872 MAC；三族actor为(10+100+10)×96×3=34560 MAC/endpoint。这仍是源码工作合同，非实际测量。attempt保留未返回工作；returned MAC不能被称为失败路径全部实际计算的精确总量。

后继caller必须提供未被编辑污染的alpha/beta独立快照，完成每批baseline/quality/reward/physical逐位重放、finally全模型恢复、来源/运行时冻结及独立P*/q+接受门。当前六件把完整runner门留给后继；本审阅不为未读/未运行的后继背书。

## 8. 证据与限制

原候选字节未改；本审阅目录保留六源快照、首末身份、AST观察与固定上下文身份。第一次撰写落盘前 functions runtime 被替换，先前工具内容已见于对话，未把丢失的内存store冒称为落盘原件；随后重新做只读身份/AST保存，不执行数值。
没有扩toy、重跑旧门禁、读取模型数组或发布Git。

