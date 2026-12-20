# 最终F32参数的实数共享头：固定有理包围验收

状态：纯推导与静态实施规范。未计算新tanh/exp/R、quality、solver或模型，未生成任何新候选分数。shared90 proposal v1/v2 均保持冻结；等待ROOT的actual_one完整身份后才能绑定可执行认证。当前最强已证lower 0.6269311477944751 保留。

## 1. 认证对象与最小充分菜单

必须分别处理：最终115个F32参数、这些参数作为准确实数系数的tanh/softmax law、原模型实际Torch F32输出词。前者可作为后两者共同输入，不意味着两种输出逐字节相等。

连续共享类的新lower至少需要认证一个新head；公平对照还需要mean训练的head。建议固定三个角色，以避免仅按mean自身分数选择而漏掉mean训练族里更强的主NDU候选：

- A：原proposal保存的mean目标建议head；
- B：同一mean训练族的既有13端点加共同seed中，原数值32κ和24guard通过者里，implicit分数最高的head；
- C：原proposal保存的implicit目标建议head。

三者只选择已经完整导出的最终参数，不增加训练、restart、端点或新的λ。所有具体index/SHA必须在实际proposal完整接收后，由ROOT冻结到新INPUT；本件不预填。若A=B，保留三个角色并重复相同认证，固定计数不因结果改变。若任一角色无法绑定，不自动另找未列候选，不伪造完成。

此菜单严格认证三个声明的head，不声称原27个head都已认证。原27head数值菜单及三个profile仍完整保留；未认证head不得计入严格lower。三个head分别报告全部32κ、24δ/γ及原三profile。该选择能覆盖标准mean对照与已有数值主目标较强的mean候选，但不宣称B是所有mean-head实数law中的已证最大值。

## 2. 固定目录给出的精确域

每head115词和原72个h都直接按F32位模式解码为准确有理数，逐项核原box4及原mask/budget。由于16个h分量绝对值≤1，budget两项非负且和1，四个mask全1，

|t| ≤16·4+4+4·4+4=88。

同一head的所有72节点共同使用这115词，保持原共享语义。令 ell=(3/2)tanh(t)，真实 p_i=exp(ell_i)/Σ exp(ell_j)，q_i=(1+11p_i)/16。这个确定的实数法则在已证global upper覆盖的原fixed-catalog box4连续类内；不是独立的72套q。

F32→90投影可逐动作准确写为 w原16系数，S=四mask系数+bias，a=S+u，b=S+(u+v)/2。再核|a|≤24、|2b−a|≤24、|a−b|≤4。若还复核proposal的舍入前lift，只证明它与其舍入前90系数相同；真正law始终从最终115词重建，不沿用未舍入theta。

## 3. 不依赖libm的指数包围

设S=2^128，所有非线性包围向外舍入到该格点。tanh所需exp(2|t|)的输入在[0,176]，固定除256；softmax指数端点的绝对值≤3/2，固定除2。两种缩放后y都≤1。

先把准确y包为L_y=floor(Sy)、U_y=ceil(Sy)。从term0=S开始，固定k=1..32：

L_k=floor(L_(k−1)L_y/(Sk))，
U_k=ceil(U_(k−1)U_y/(Sk))。

正项和给Taylor partial下/上端。由0≤y≤1及exp(1)<3，余项≤3/33!；给上端加ceil(3S/33!)。tanh指数随后固定8次平方，softmax端点指数固定1次平方，每次均向外舍入。由正性及平方单调性，结果严格包围目标exp。

负softmax端点先包围exp(|x|)，再用floor(S²/U)、ceil(S²/L)给倒数。这里|x|≤3/2保证分母与结果都严格正。tanh不使用exp(−176)，避免很小的指数下端落成0。

误差也有显式保守界。每个Taylor项的单侧舍入误差≤2/S；partial对y的导数≤3，故初始指数区间宽度≤ε0=132/S+3/33!，下端≥1。若r为相对宽度，平方加向外舍入后

r_next ≤6r+4/S （r≤1）。

所以固定j次平方后可用
R_j=6^j ε0+4(6^j−1)/(5S)
界定相对宽度。33!>2^120、6^8<2^21给R_8<2^−96；运行时可用整数交叉乘法验证这些固定常数，不以浮点估计作前提。softmax所需一次平方更小，R_1<2^−115。倒数未舍入下端大于1/8；舍入后的相对宽度可取(R_1+16/S)/(1−8/S)≤2R_1+32/S<2^−113。因此对正负softmax端点统一取2^−112为相对包围宽度上界。

这是固定32项递推与固定1/8次平方；任何区间太宽或计数不满足都报告未解决，不私自追加精度或算法菜单。

## 4. tanh和softmax归一化区间

对t≥0，E=exp(2t)，tanh(t)=(E−1)/(E+1)随E递增。代入E的两端并向外舍入，再对t<0取反号并交换端点。真实值与[-1,1]相交合法。tanh区间宽度≤R_8/2+2/S<2^−96。

ell区间宽度因而<2^−95。对其每个端点给exp包围，得到真实e_i∈[E_i^−,E_i^+]且E_i^−>0。严格归一化界是

p_i^- = E_i^-/(E_i^-+Σ_(j≠i)E_j^+)，
p_i^+ = E_i^+/(E_i^++Σ_(j≠i)E_j^-)。

利用分子也出现在分母的同一个e_i，以上方向可直接由单调性证明。经q=(1+11p)/16并向外舍入得到每个节点的五个q区间。不能将这些下端或上端向量再单独归一化后冒充真实law。

结合exp在[-3/2,3/2]上的正下端、exp(d)≤1+2d（0≤d≤1）及上述R界，可取保守的E_i^+/E_i^-≤1+2^−90。归一化区间宽度≤2·2^−90，最终q宽度可保守界为2^−88；实际证书仍逐项记录并核自己的完整端点，不仅依赖该数量级。

每个节点为5次tanh内部指数与10次softmax端点指数。三个head共216节点，固定3240次指数菜单、103680个Taylor递推项、10800次平方（每node为5·8+10·1）。不使用任何原Torch输出作为这些实数包围的证据。

## 5. 完整物理leaf law与全部quality门

对每context，root STOP叶概率为q_root,STOP，其余leaf为root×child/2或root×child/4。各factor正，所以端点相乘给有理包围，再向外舍入到128位。全部73叶和原public partition必须完整保留；不能拼接不同head或context的node law。

真实law准确归一。quality采用中心化表达
margin=Σ_i μ_i(quality_i−κ)。
中心化coeff为负时，下端用μ上端、上端用μ下端；为正时方向相反。原8个text support行因此准确得到[0,0]。24guard仍是margin/span−δ/span−γ，δ为原binary64 1e−10的准确有理值、γ为原tau/16，不能以误差估计修改它们。

每个row给pass（下端≥0）、fail（上端<0）、unresolved三种状态。original κ和额外guard分别报告。没有仅因某head数值flag通过就预填精确pass，也不能把未分离区间报为数学不可行。

三个head共96原κ行、72guard行，总168个有理区间。无论可行与否，固定菜单中的三个profile仍完整评价并分别报告；不删除失败head以宣布菜单成功。

## 6. 不确定权重下的原递归R

group总质量W>0，leaf payoff φ准确且在[0,1]。先分别包围

m=Σμ_iφ_i/W，
s=Σμ_iφ_i²/W。

所有项非负；分子下端除W上端给下界，分子上端除W下端给上界，并与确定的support min/max相交。m、s可再向外舍入到128位，控制分母长度。区间只包围真实归一法则，不对q或μ区间端点各自强行再归一。

以V=s−m²得到

V^- = max(0,s^-−(m^+)²)，
V^+ = min((φmax−φmin)²/4,s^+−(m^−)²)。

support方差界来自V≤(φmax−m)(m−φmin)≤(φmax−φmin)²/4。必须验证所得区间顺序，不能把错误端点重新排序后继续。rhs=m−αV包围后与[0,1]相交有效：原α=0或1/4，且[0,1]支持上V≤m(1−m)≤m。

mean与MV的h为identity。implicit为h(y)=(9/8)y+(1/64)y³，严格递增。对rhs两个端点分别以原80位格点做固定80轮整数二分，并核最后低/高端点的cubic符号；得到向外逆包围。不用binary64 residual代替这一步。

根的child为准确STOP payoff及七个已包围group NDU；权重为真实STOP mass与原group masses，真实总和1。均值和二阶矩由正的weight/value区间乘积包围；方差采用同样方法，支持范围用所有child区间的min lower与max upper。由区间乘法对真实点的包含性，丢弃weight与value间相关性只会使区间变宽。根继续使用原profile的R，跨context的最后目标只作1/8加权平均，不新加一层NDU。

三个head×三个profile×每profile的64个local R，共9个cohort、576个local aggregate。只有implicit需要cubic逆，固定384个端点逆、30720次80位比较。mean/MV仍完整按原递归意义验收，未把三profile取平均。

## 7. 明确固定费用与未知门

拟固定的最小充分认证菜单如下；这些是准备计数，不是已运行结果。

| 工作 | 固定数量 |
|---|---:|
| 最终head角色 | 3，允许相同SHA仍重复记录 |
| 最终F32参数词解码/box4 | 345 |
| 同head共享node | 216 |
| 指数区间菜单 | 3240 |
| Taylor k=1..32递推 | 103680 |
| 向外平方 | 10800 |
| 原32κ行 | 96 |
| 原24δ/γ行 | 72 |
| 全三profile cohort | 9 |
| 原local aggregate | 576 |
| implicit端点逆 | 384 |
| 80位midpoint cubic比较 | 30720 |

另有固定目录完整解析、参数投影、全部最终端点符号、原件SHA与输出完整性检查。代码必须分别计数这些明确菜单；计数不冒充全部底层整数运算次数。指数和R均为整数/Fraction，不依赖numpy/scipy/Torch，无新训练/LP/research solver。

目标沿用共享25CPU/40wall、512MiB、单件1MiB的原预算，拟4MiB总输出；这是上限而不是保证运行能完成。区间太宽、数据不匹配、限额、未完成任何固定角色、输出不全均报告失败或未知。不能因为资源限制自动只认证看起来较好的一个head，或缩小三个profile/32κ/guard集合宣称完成。

SOURCE/INPUT/PROCESS依赖必须等ROOT正常接收proposal实际HEADS、CANDIDATES、LIFT_CHECK及终态原件后一次冻结。v1资源前缀没有最终F32 head，不能作为此认证的candidate输入。若v2也未完整结束，同样不能用不完整中间参数冒充完整proposal。

## 8. 怎样更新lower，哪些门仍不随之关闭

只有所需32κ及24guard全部严格通过，才把对应real-law NDU下端作为新可证lower。与旧candidate严格比较应使用new_lower>old_upper；仅new_lower>old_lower只说明可证lower数值更强，不单独证明两个真实candidate的严格排序。三个profile分别做区间比较，mean训练若给更强implicit lower要保留并标明其训练目标。

原已证upper U不改，新gap只可写[0,U−max(old_lower,eligible_new_lower)]。不能将U−某candidate值当作最优gap的正下界。旧v3原件及0.6269311477944751的已有结论保留，任何不成功的新认证都不降低它。

该步骤可以闭合“最终F32参数在原实数共享类内给出怎样的严格NDU/quality”这一问题。它不证明SLSQP global optimal，不证明whole parameter path可行，不证明原Torch72节点已经输出，也不把Hamilton16/fine64 law自动放进real-class global上界。实际Torch输出与执行law须按原要求独立绑定、重新运行、完整回收并分别验收。
