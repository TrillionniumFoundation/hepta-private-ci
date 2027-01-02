# 由观测后联合状态恢复最后一步元数据：独立数学与源码复核 R0

## 1. 结论与审阅范围

严格正 emission 下，最后一次 Bayes 更新可以在联合状态上直接反演，用于恢复同一新 prior 对这一步的条件 normalizer 和观测前预测；不需要逆转隐藏状态转移，也不在数学上要求额外保存 t−1 联合状态。必须区分三层：规范化概率模型、把保存 binary64 字面量作为精确实数的 source lift，以及真实逐操作 RNE 执行。这一结论没有证明第三层的历史字段位模式可以被重建。

本次只读固定源码，推导恒等式；新增模型、轨迹、采样、拟合、HIA 编译、VM、native 和 owner 调用均为 0。未修改其他代理的 prefix-based reference、已有 frame 或已冻结实验。

固定源码：TrillionniumFoundation/hepta-private-ci，hia/gaussian_pairwise_frame.hepta，Git blob 4c21386b491a3f01dbed257f515b604cd71a163c，68,108 B，SHA256 522c41deeb3846e587ccc004b846cc3a1fcbfd97d794b6d45b45146002c564f4。独立完整读取 gp_model_valid、gp_predict_minus 与 gp_step 的相关控制、转移、emission、归约、归一化、history 及三个字段写出块。

## 2. 原字段与时点

令 t≥1 是已消费观察的个数，最后观察 x∈{0,1}。固定 Core 把 x 左移 old_t 位后 OR 入 history；因此有效、经认证 frame 的最后观察为 (history>>(t−1))&1。t=0 没有最后观察，本推导不适用，必须另走 seed 合同。

| frame 字段 | 原源码的具体含义 |
| --- | --- |
| offset128 | 本步 2,178 个 emission-weighted predicted masses 的 pairwise normalizer |
| offset136 | 消费本步 x 之前，1,089 个节点的 plus·p + minus·pneg 先逐节点相加再 pairwise 的预测 |
| offset144 | 继承旧 frame 的 prior_sum；本次公式不恢复或替代其初始化字面量 |
| offset64 | 有序观察位；其结构可读不等于 owner/history 真实性认证 |

x=1 时，minus 使用 pneg、plus 使用 p；x=0 时交换。原 t=0 的 gp_predict_minus 直接返回输入质量，所以第一个观察没有 hazard 转移。后续 minus=hn·old_minus+h·old_plus，plus=h·old_minus+hn·old_plus。

136 是对最后一个已消费观察的历史预测。它不是 t 之后下一观察的在线预测，也不能在 prior 编辑后被冒称为过去实际行动时已可得的数值。

## 3. 规范化概率模型中的反演

令 θ 为固定参数，z 为当前隐藏符号。给定前 t−1 个观察，ν′_t(θ,z) 是编辑 prior 后的规范化观测前预测联合律，L_x(θ,z)>0 是本步 emission。其 posterior 为

μ′_t = L_x ν′_t/c′_t，  c′_t=∫L_x dν′_t。

因此

H=∫(1/L_x)dμ′_t=1/c′_t，
J=∫(L_1/L_x)dμ′_t，
c′_t=1/H，  q′_t=J/H。

这里 q′_t=∫L_1dν′_t。全部是正项积分，不涉及隐藏转移矩阵的逆。

prior-only 编辑 r(θ)≥0 需有 0<∫r dμ_t<∞、相同参数与隐藏坐标、相同转移/emission，且新支持绝对连续于旧支持。取未归一化 τ=r μ_t：

M=∫dτ， D=∫dτ/L_x， Jτ=∫(L_1/L_x)dτ，
c′_t=M/D， q′_t=Jτ/D。

这消去一次显式 posterior 归一化，但不自动证明有限精度更准确。r 与转移可交换，是因为 θ 固定且 r 只依赖 θ；不能把修改动力学或任意隐藏状态相关编辑混入该 prior-only 结论。

严格正性须在新观测前预测律上几乎处处成立，不能只检查已经存活的 posterior。例如 ν=(a,1−a)、L_x=(1,0)，对任意 0<a≤1 均得到 μ=(1,0)，原 factor a 已不可由这个 posterior 唯一恢复。零似然抹掉的正预测质量不是除法可以还原的。连续端点零测集与有正质量的端点原子也必须区分。

## 4. 原保存字面量的精确实数 lift

gp_model_valid 检查 p>.5、p≤1−2^-11、pneg≥2^-11，并以原 add64 比较 pneg=RN(1−p)。在该 add64 的 RNE 合同下，由 Sterbenz 精确减法有 pneg=1−p，作为有理数也是严格补数。

原 h∈[2^-11,nextafter(.5,−∞)]，hn=RN(1−h)。hn 落在 [.5,1) binade，因而

S_h=h+hn， |S_h−1|≤δ， δ=2^-54。

这里的和是保存字面量的精确有理和，不是再做一次 binary64 加法所得的字面量。后者可能舍入为 1，不能拿来冒充精确 S_h。

把每个保存字面量当作精确实数、每个算术节点改用实数运算，转移矩阵为

T_h = [[hn,h],[h,hn]]。

两列的和均为 S_h。对规范化旧 posterior μ′_(t−1)，令 v′_t=T_h μ′_(t−1)（在第一个观察使用恒等转移），则逐 θ 有

Σ_z v′_t(θ,z)/S_t(θ)=Σ_z μ′_(t−1)(θ,z)，

其中 t=1 时 S_t=1，t≥2 时 S_t=S_h。注意 v′_t 的总质量 U 可以不严格等于 1。

令该 source lift 的本步 raw normalizer c′=∫L_x v′，μ′=L_x v′/c′。对其规范化 posterior：

∫ dμ′/(L_x S_t)=1/c′。

因此对 τ∝μ′，完整公式为

M=∫dτ，
D=∫dτ/L_x，
D_S=∫dτ/(L_x S_t)，
Jτ=∫(L_1/L_x)dτ，

c′_raw=M/D_S，
q′_raw=Jτ/D_S，
U=D/D_S。

这正对齐原两个 raw 标量的精确实数表达式，不需要隐藏状态逆转。对 rμ_t 的 prior 编辑同样成立：按 θ 的正比例重权与 T_h 可交换，前一步新 posterior 的归一化给出上式。

另一个明确的对象是把 v′_t 除以 U 后的观测前概率律，其预测与观察 factor 分别为

q′_normalized=Jτ/D，
c′_normalized=M/D。

不能把 normalized 与 raw 两种对象混为同一个 source contract。由于 emission 的精确补数，x=1 时有 q′_raw=c′_raw；x=0 时有 q′_raw=U−c′_raw，而不是自动等于 1−c′_raw。

S_t 的界给出

D/(1+δ)≤D_S≤D/(1−δ)，
1−δ≤U≤1+δ。

所以忽略 S_t 所产生的 raw/normalized 共同倍率差不超过 δ；这是精确实数层的额外偏差界，不包括实现该读者或迁移算子的全部舍入误差。

## 5. 有限精度执行不能被上述恒等式改写

真实 Core 的转移乘加、emission 乘法、pairwise 树、gp_div_normal 都逐操作舍入。质量之和只通过范围检查，通常不是有理数意义的精确 1。由保存的 rounded posterior 计算正比重权得到的是该保存状态的变换，不自动等于从新 prior 重新执行旧 RNE 历史所得 frame。

即使 x=1，原128的2,178项树与136的1,089个逐节点二项和再归约，也不应仅凭实数等式断言逐位相等。浮点除法已经丢失的信息不能用实数反演定理恢复。

若把未经规范化的实际保存质量直接视为 τ，上述 M/D_S、Jτ/D_S 明确采用 M=Στ；用 1/D_S 会额外假设保存质量精确和为 1。计算 S_h 的实现也需明确选用精确有理数、多字运算、或带误差界的近似；普通 RN(h+hn) 不保留其全部有理差值。

源码的 emission 下界使 L_x≥2^-11，且 S_t≥1−2^-54。相应 1/(L_x S_t)<2^12，L_1/L_x 的系数在正有限范围内。这排除了模型字面量自身的除零和无界倒数，但仍不足以覆盖任意 r 引起的 underflow/overflow、过小总质量、或不满足 gp_div_normal 正正规数前提的中间值。必须另固定 r 的支持与数值范围、源状态下界、求和顺序、归一化误差及最终接受条件。不能继承旧 seed/step 的资格，或把此处的 δ 当作整个新算子的 F64 误差界。

## 6. 可以减少的见证与仍必须保留的内容

在 exact-law 或明确的 exact-stored-word lift 合同中，当前完整 joint、新旧完整 model、合法 prior ratio、有效 t 及最后 x 已足以恢复上述两个历史标量，无需额外 t−1 joint。它是数学见证缩减，不是 owner 权限或历史认证的缩减。

仍须绑定完整前 frame、新旧1712B model、节点顺序、generation、prior recipe/selection 证据及实际历史来源，拒绝支持扩张、动力学修改、坐标变化和未知前像。opaque model tag 不能替代完整 model 身份。不能据该公式重置 cursor、年龄、deadline，或把编辑后的历史预测当作过去的实际因果决策输入。

offset144 仍需按新 packed prior 权重、原乘法和 pairwise 初始化合同单独定义。若目标是完整新 frame 的精确 RNE replay 等价，仍需 prefix/replay 或另行证明足够的舍入见证；上述实数推导不取消该目标的要求。若目标改为有界误差迁移，应作为显式新版本，固定独立 oracle 与拒绝边界后再资格化。

本次没有生成数值面板，没有运行 reference/模型/native，没有修改既有实验或其他代理文件。
