# 固定双 bias 像素主化的四分之一改进

## 1. 结论与范围

在原 PSD_MAJORANT_ZH.md 的指定理想实数图、同一模型/输入/目标与全段固定 κ 前提下，旧方向二阶导数上界 K_x(s) 可以替换为 K_x(s)/4，旧精确对角 T_x 可以替换为 T_x/4。Taylor 增量上界因此是 a_x·s+sᵀT_xs/8，仍含 Taylor 的 1/2。

本稿是独立的新证明，没有改写旧 T 源、17 件实际输出、ray_core_v1 或已发生的端点结果；没有重新读取或计算六个 T gzip，没有运行模型、AD、LP、exp/log、资格或 H。旧 T/当前 ray 的源身份保持原值。采用本改进必须由后继调用端显式声明新曲率 profile，保存原始 T pin 和变换计费；不能在原 ray 的输入后面静默替换数值。

δ（参考梯度与指定理想梯度之差）、B（实际机器有限差与指定理想增量之差）仍未知。本结论不证明真实像素门，更不证明其余八门；不保证八个固定槽中存在可接受点，也不识别旧 X 或 Rscore 为唯一 AD 错误。

## 2. 原始图及固定系数的实际源码依据

本次完整只读 11 个原文件，共 82,612 B，全部实际返回全文 SHA 与已有声明一致；准确路径、版本和 SHA 在 SOURCE_BINDINGS.json。以下 S 编号对应其中固定文件：

- S1 model.py：mlp(name,c)=linear(name+".2", tanh(linear(name+".0",c)))；图像分支是 sigmoid(il+mlp("image_refiner",context))。
- S2 row_ops.py：advance_row 的 I 分支把同一 image_logits 加上述 mlp，再 sigmoid；T 分支只改 text_logits/probability/token，不改 image 或 image_logits。used 标志禁止第二次 I。
- S3 endpoint_row.py：320 叶完整枚举，I 与 IT 使用同一 image_index，重复 image_index 必须逐字相等；100 个 TI 实际返回图像分别保存。
- S4 exact_law.py、S5 endpoint_law.py：每个 q+ 节点总计数 Q0=2^52，完整路径质量在公共分母 Q0^4 下精确相加。
- S6 endpoint_metrics.py、S7 pixel_row.py：paired 门核 h、draft、feature0/1、p0/pt、actor0/1、完整叶布局和初始图像；pixel_row 另逐输入核完整 320 q+ 重构、所有 110 个图像系数相同及 I/IT 合并恒等式。
- S8 e96_bias_edit.py：只改变 output bias64 与 hidden bias32；每次调用核其余十九角色、两个完整 copy 和全21角色，部分失败不准继续 candidate。
- S9 row_metrics.py：target∈[0,1]、权重 1+3target、相同目标的加权平方像素分数。
- S10 reference_graph.py：原参考导数使用浮点归一概率和 batched 图；它不是 integer q+ 导数，也不能由本稿等同为下文 a_x。
- S11 原 PSD_MAJORANT_ZH.md：指定理想扩展、旧 K/T、δ/B 接口与来源条件。

因此，所谓“混合 tanh/skip”在本图中没有另一个随这96坐标变化的输出激活：encoder 的 tanh、初始 image_head 与 il 都是固定上游；skip 是加在图像 logits 上的固定 il。I/TI 每条相关图像路径只调用一次 image_refiner。TI 使用 T 后的 context，但 T 未用这两个 image bias，故其 context 全段固定。I 后 actor2/pit 可变，却不改变 I/IT 共用图像；其分流在完整像素期望中消去。不能把这种像素消去套到 quality/MAC/root payoff。

更具体地，设初始 token、actor0、T-token、actor1 的整数计数分别为 p_i,A_i,T_ij,C_ij：
κ_I,i=p_i A_i,I/Q0²；
κ_TI,ij=p_i A_i,T T_ij C_ij,I/Q0⁴。
I-stop 与所有 IT 的总质量等于 κ_I,i，因为 actor2 的 STOP/T 计数和以及 pit 的 token 计数和都为 Q0。TI 质量由固定上游直接给出。全部 κ 非负且总和 M_x≤1。STOP/T 的图像和像素分数固定，其增量为零。

这些是依赖图与完整质量恒等式的条件结论，并辅以实际 paired 身份门。仅“两次端点字节相同”不证明全段不变；任何额外 hook、不同模型、上下文、target、角色、信息或执行 epoch 都要重新建立原条件。本证明也不把 Torch 的 tanh/sigmoid 字值声明为精确实函数。

## 3. 直接控制 sigmoid 后的平方损失

令 p=σ(v)∈(0,1)、t∈[0,1]，f_t(v)=(σ(v)−t)²。直接求导得

f_t'(v)=2(p−t)p(1−p)；
f_t''(v)=2p(1−p)[p(1−p)+(p−t)(1−2p)]。                 (Q1)

对固定 p，f_t'、f_t'' 都关于 t 仿射；绝对值的最大值在 t 的端点取得。t=0 时 |f'|=2p²(1−p)，其最大点 p=2/3；t=1 由 p↦1−p 对称。所以

|f_t'|≤8/27。                                           (Q2)

t=0 时，二阶导数成为 q(p)=4p²−10p³+6p⁴。t=1 为 q(1−p)。q(0)=q(1)=0，且

q'(p)=2p(12p²−15p+4)，p_±=(15±√33)/24；
q(p_±)=(39∓55√33)/2304。                               (Q3)

两个 p_± 都在(0,1)。两个内极值和端点已覆盖[0,1]；其绝对最大值是 (39+55√33)/2304。该值严格小于 5/32，因为
55√33<321 等价于 3025×33=99825<103041=321²。因此

|f_t''|≤(39+55√33)/2304<5/32。                          (Q4)

这里没有用浮点近似寻找极值。即使取 p=0 或1 的闭区间延拓，上式也有效。

## 4. hidden tanh 与沿双 bias 直线的链式法则

令 h= tanh z，h''=−2h(1−h²)。在 |h|∈[0,1] 上最大化 2|h|(1−h²)，极值为 |h|=1/√3，故

|tanh'|≤1，|tanh''|≤4/(3√3)，
(8/27)·4/(3√3)=32/(81√3)<1/4。                         (Q5)

最后一个严格不等式等价于 128<81√3；两边正，平方后是16384<19683。

在原图的固定上下文上，s=(d,u) 按 output64/hidden32 排序，定义

v_xbj(τ)=il_xj+d0_j+τd_j+Σ_k W_jk tanh(z_xbk+τu_k)，0≤τ≤1；
D_j(s)=|d_j|+Σ_k |W_jk||u_k|，E_j(s)=Σ_k |W_jk|u_k²。   (Q6)

则 |v'|≤D_j、|v''|≤[4/(3√3)]E_j。链式法则精确给出
(f_t∘v)''=f_t''(v)(v')²+f_t'(v)v''。
使用 Q2/Q4/Q5，得到

|(f_t∘v)''|≤(5/32)D_j(s)²+(1/4)E_j(s)。               (Q7)

所有 z、W、il、κ 和 target 都须固定；只有 d、u 随 τ 仿射变化。非负权重 b_xj=M_x(1+3t_xj)/Ω_x、Ω_x=Σ_j(1+3t_xj)>0 给出

|Φ_x''(τ)|≤K_x^sharp(s)
=Σ_j b_xj[(5/32)D_j²+(1/4)E_j]
=K_x^old(s)/4。                                        (Q8)

Q7 使用了统一有理宽界，因而不要求生成或保存 √33、√3。它不是把 output-space Q 当 parameter Hessian。Hessian 仍可能不定；这里控制的是其每个方向的二阶型绝对值。

## 5. 对角 PSD、Taylor 和160格保存值

旧证明的 S_j=1+Σ_k|W_jk| 与 Cauchy 不变：
D_j²≤S_j(d_j²+Σ_k|W_jk|u_k²)。
故旧精确对角 T_x^old 满足 K_x^old≤sᵀT_x^old s；Q8 随即给

Φ_x(s)−Φ_x(0)≤a_x·s+(1/8)sᵀT_x^old s
=a_x·s+(1/2)sᵀT_x^sharp s，T_x^sharp=T_x^old/4 PSD。     (Q9)

每个固定 ε 顶点都是同一非负权重和1的线性聚合，因此逐输入与512个顶点都可使用同一四分之一结论。不能将不同顶点的线性项和 T 混配。

设旧保存对角为 q/G，G=2^160，且 q 为原完整来源的非负整数，q/G≥T_x^old 对应坐标。则下列两种显式新表示均安全：

1. 精确 q/(4G)，使用162位分母，二次计费/输入格式需显式支持。
2. 保持160格，q^sharp=ceil(q/4)=(q+3)//4，使用 q^sharp/G。     (Q10)

第二种无需读模型或重新求 T，但必须完整核原 q 与其来源，逐坐标登记整数操作并保留旧 pin。若旧 q=0，则新 q=0；q>0 时新 q≥1。逐坐标有 0≤q^sharp/G−q/(4G)≤3/(4G)，且 q^sharp≤q。若沿用旧“点先ceil、顶点再ceil”的 <2/G 总上包，则 sharp 顶点相对原精确 T^old/4 的超额 <(1/2+3/4)/G=5/(4G)。按 s 加权的额外二次宽度在 s≠0 时严格小于[5/(4G)]Σs_j²；s=0 两边为0，可统一写≤。Taylor 前的1/2仍单独保留。

该证明可直接作用在已保存512个顶点；不得先把不同 Ω 的精确有理项累成无界公共分母。也不得对 dense Hessian 做逐元素上取整来冒充 Loewner 上包。

## 6. 对射线和实际验收的准确影响

对同一个 z0，l_i=â_i·z0≤0，q_i=z0ᵀT_i z0≥0，名义步 s=α r z0 的原约束为
α r l_i+(αr)² q_i/2≤0，r=1/16。把原保存 T 显式变为 Q10 的 sharp T 后，q_i/4≤q_i^sharp≤q_i。其未量化 αcap 不小于原 cap；正 q 对应的单行上限最多增加4倍，整体 cap 仍截在1。固定20位向下 α 网格后的结果不减，但不能写“恰好4倍”，也不能将量化前4倍界套到 αold=0 的已下取整值。

若 l_i=0 且 q_i>0，则 q_i^sharp>0，仍迫使 αcap=0；本改进不会解除这一结构性阻断。若 q_i=0，则 sharp q_i=0。若所有约束允许但 cap 低于固定 α 网格，依旧可能没有正的已保存 α。这些情况必须在新结果中完整记录，不能调网格或目标掩盖。

即使名义 α 为正，形成候选后仍应从最终 F64 proposed−original 重算96维实际 s、∞距离、原2048行、p>0/p4和512个 sharp 名义二次约束。RN-even/至多一次 inward 的原规则、八个 t_k、r/η/ε不变。后继物理九门仍独立执行，当前 ray_core_v1 和旧 T 实际结果不能被追认为已经使用 sharp profile。

最后，实际像素可行的充分式仍是
â^(i)·s+(1/2)sᵀT_i^sharp s+δ^(i)||s||∞+B^(i)(s)≤0。
本稿只改善该式的 PSD 项，不把 δ/B 改成0，不把条件界提升为新方向或实际端点已通过。
