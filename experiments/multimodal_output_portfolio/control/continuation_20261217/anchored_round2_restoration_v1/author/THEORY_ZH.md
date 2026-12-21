# 原 96 κ 的第二个 anchored 恢复轮：半步新锚，原点半径不变

本稿只静态写源/证明并封存不可变 Git；本作者没有运行模型、VJP、norm、Gram、LP、codec、接收器、AST/import/compile/H，也不写 ref。ROOT 已报告独立接收器 H 1a29752be77-d253-29ad 正常完成、30126092检查，PARTIAL_RESTORATION；完整 RESULT/PARAMETERS/质量详情尚待其准确针绑定。新锚是已接收本轮 index1、lambda_1_2，不是旧 index0；thetaF 仍为 null。下面不预填下一轮成功。

## 1. 结构性缺口与不变目标

已正常完整读取的生产者 half endpoint 为 Git 831e20c144c41dae2004297e4693b5beea9777b0，193352 B、SHA 3d24b5c5f21e4d21fd579054e4d4578c033dfdabd8e983d784b4c4d08b0ed231；指向 checkpoint d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b。最终运行准入还要把它与新的独立接收原件逐字相连。

ROOT 给出的17项未过门是：音频mode2在contexts0,1,2,4,5,6,7各continuous/fine64两项，共14；视频mode3在context2的continuous/fine64两项及context3的legacy一项，共3。最大缺口约3.73182635698e-8，唯一legacy缺口2683/204550963200。其余79行仍全部保留。不能以更多通过条数改掉既定H、S、原点范数、λ顺序的排序。

半步保存并待独立详情核对的cell状态为UNCHANGED。若每个对应节点的legacy计数不变且canonical73叶对应相同，叶分配概率完全相同，ΔQ分解的概率项恰为0。因此该对点剩余legacy视频不足不能一概归因Hamilton跳变。下一次方向仍可能跨cell，三个实际law必须继续重评。

## 2. 真实量化带来的局部结构

codec Git1e6ede5207f0a41ab642e5d551460e025e1b5f97中的音频有16000个PCM样本，z=round(32767v)，评分span为65535；feedback分母32768是另一件事。图像3072、视频12288个样本，z=round(127.5(v+1))，评分span255，合法v∈[-1,1]时裁剪不额外改变有效范围。固定目标整数y时：
Q_leaf=1-Σ(z-y)²/(n L²)。

固定全部量化整数时Q_leaf常数；固定完整首次codec bytes时实际离散feedback也不变。跨cell是有限跳变，不能由cell内的零导数表示。anchored smooth feedback保留完整共享链，但它是已声明代理的导数，不是序列化算子的精确导数。

若只将一个错误整数样本z向y移动一格、其余样本和后继媒体/权重不变，SSE减少2|z-y|-1，故质量增加(2|z-y|-1)/(n L²)。乘该叶权重得到固定分配下的贡献。该恒等式不保证同一共享head能单独实现某个样本变化；同θ会改变多个context/叶及反馈/policy。

令s为量化前样本，e=z-s，|e|≤1/2，则同一y/n/L下
Q_hard-Q_soft=[-2Σ(z-y)e+Σe²]/(nL²)。
绝对差≤Σ|z-y|/(nL²)+1/(4L²)≤sqrt(1-Q_hard)/L+1/(4L²)。重采样、有损变换或超出合法域的额外clipping不自动满足本界。概率变动还须单列。很小的实际κ缺口不推出更小参数步长一定有效：更新可能留在所有相关codec cell里，也可能越界而跳变。

## 3. 一轮新的共同代理，而非旧梯度重放

设theta_a为新的已接收half，theta0仍是最初677d…参数。每个原坐标i的signed缺口d_i=κ_i-Q_i(theta_a)，H_a=max(d_i)_+，S_a=Σ(d_i)_+。

从theta_a的8个实际档案重建公开分组/反馈，重新构造8个图、48个原生F32 VJP、48个投影后dyadic基和全部2304 GᵀB。捕获reference一次；不得在同一代理的perturbation中重捕。保留
Q_proxy,i(theta)=represented(Q_i(theta_a))+Q_soft,i(theta)-Q_soft,i(theta_a)。
前向锚只是F64表示，原κ门和d仍用实际有理数。旧梯度、旧Gram、旧概率计数不复用。

模型仍是min t，Ac+t1≥d，||c||1≤1，0≤t≤H_a。exact d与least-upper F64 dbar分开；对应t0也分开。c=0,t=H_a给exact elastic模型可行点，但t=0的保存矩阵可行性不证明实际κ；正模型下界也只涉及当前A/48列/L1，不证明整个神经类不可行。

原gamma/dyadic正行尺度、HiGHS-ds单次4秒/10000iter、1e-10合法容差和完整small_matrix_value清单继续保留。数值optimal不替代exact primal/weakdual，二者也不替代全部实际端点。

## 4. 误差与局部进步的严格边界

理想固定reference代理S的一阶残差恒等为
Q(theta_a+u)-Q(theta_a)-DS(theta_a)u
=[Q(theta_a+u)-S(theta_a+u)]-[Q(theta_a)-S(theta_a)]
 +[S(theta_a+u)-S(theta_a)-DS(theta_a)u]。
第一部分含codec、actualfeedback、law与代理的差，第二部分是代理曲率。只有共同固定拓扑邻域内S二阶可微且Hessian有界时，后一部分才有O(||u||²)条件界。实施中的原生F32 VJP/F64收缩/F32最终写入误差仍另列。既有R=ΔQ-λAc仅量到总差，未把这些原因独立分辨。

实际filter维持H≤H_a且(H≤15H_a/16或S≤S_a-H_a/16)。H_a>0时，任何通过点严格降低(H,S)字典序；没有证明有限轮到H=0、也没有证明总会存在满足filter的有限λ。三点全不通过就保留theta_a，不进入目标臂。

## 5. legacy cell与原共享限制

原legacy16有五个base quota1，残余分配N=11，不是16。令k_j=floor(11p_j)，m=11-Σk_j，W为按remainder和原最小索引tie规则选出的m个赢家。同cell要求k_j≤11p_j<k_j+1，且对i∈W,j∉W有11(p_i-p_j)≥k_i-k_j；i>j时必须严格，i<j时允许等号。须核全部72个实际共享节点，不能将它们当独立自由控制。

冻结115个policy参数也不足以固定p，可变flow仍改变policy输入。线性化cell条件不是actual保证。本次最小下一轮不把cell不变偷偷加成新科学门；完整endpoint计数/三law/κ照旧，真实可通过的跨cell候选仍允许保留。

## 6. 总半径与剩余预算

新参数receipt须给theta_a到theta0的全827123词exact平方距离q_a。令n为满足n²≥2^20q_a的最小非负整数，ρ=(127-n)/1024。n≥127时本规则无正名义余量，给明确无提案结果，不宣称原集合不可行。

每列从投影后g重新取dyadic σ≥||Pg||∞，σ²≥||hPg||²/ρ²，B=hPg/σ。零列显式保留，finite/下溢门、298指数扫描与原L1 cleanup保持。||c||1≤1推出||Bc||2≤ρ及坐标headroom。

名义总范数≤127/1024。若顺序F64组合每坐标误差≤2^-40，box投影非扩张，最终F32每坐标误差≤2^-23，P<2^20给额外L2误差<2^-30+2^-13<1/1024。该预留足够，但三点仍逐词精确核||theta_new-theta0||2≤1/8，不以三角式代替实际门。

当前half保存距离为10046697302001500299162229111168579/1361129467683753853853498429727072845824；最终只从新的独立PARAMETERS的index1同checkpoint读取，不从生产者布尔值直接填n/ρ成功。

## 7. 必须改的精确接口

旧coordinator c9fc25b…、norm bc98f810…和proxy db4d5a2…硬编码了index0/lambda_1、旧signed参数schema、23279212检查数，以及旧decision相对theta0的baseline_residual。新prior来自anchored receiver的index1/lambda_1_2；只改一个SHA会错误。

最小源码变更为三份：
- proxy只更新固定anchor身份；feedback核、质量公式、forward/VJP正文不变。
- norm.remaining_radius改读index1、phase-I-anchored-kappa-endpoint-bytes.v1、generation_anchor旧0f54…与actual_radius_reference=original_theta0，原点仍677d…；原整数最小n/保护字节/基底/Gram正文不变。
- coordinator以真实新receiver schema读取normal RESULT/detail/source/input，明确selected half/checkpoint/index。对原θ0的Q0逐96行核；上一轮anchored decision的anchor_residual属于旧filter锚，源码将其与新receipt.anchor_quality的max_deficit/sum_deficit逐字段相等核对，不能冒称原θ0残差。radius entry、同point的8树/assessment与全部96行一起核。历史来源标签区分previous anchored half与new round；不混淆两轮相同lambda标签。

新源/新INPUT/新task独立身份；不能伪造旧schema wrapper来通过旧门。原child LP、norm内核、codecs/实际assessor保持原字。14功能原结果仅覆盖未改反馈核及固定合成菜单，不说新真实梯度已被独立数学认证。新全部head/state/policy commitments必须逐图吻合实际锚。

## 8. 固定有限工作

下一单轮仍为8train图、48新原生F32 VJP/158807616B、8normfixture/13词、48basis、2304收缩、1LP、3λ(1,1/2,1/4)、24真实树、1824head/codec、288κ行和全部3profile。0eval、0目标双臂、0自动续轮，且不因17active坐标减少菜单。

父子共同cgroup工作180CPU/240wall；publication189CPU/250wall、service255；CPU5单核nice15/1GiB/swap0；原LP4秒/10000iter及12CPU/20wall子预算保留；单文件8MiB/总256MiB。来源receipt与source身份绑定后再核输入字节闭包。此预算是上限不是完成保证。LP末尾stdout/stderr各1MiB门保留。

这一次科学方法变化是把当前真实已验partial点作为新的共同代理锚，重建全部导数和约束；不把等价norm提速冒称方法改进，不把partial restoration或下一次模型t≈0称为全96κ/全模态目标闭合。
