# Pocket scorer3 → ACT：保存数据的有限外包与固定 PRICE 振幅

## 0. 当前结论与用途

这是新源码，尚未执行边界计算。已存在的固定 PRICE capacity 证明只排除五个 argmax 类；whole-A 的 31/32 原始 PRICE 排除是附有 IEEE 模型前提的结果。它们均未证明整个允许 scorer3 域不能触发 ACT。本包不重复这些实验，也不把冻结 ACT 参数说成冻结 ACT 输入。

数学对象是原 r5 保存头图：scorer3 的 A 可变、B 和其余五因子固定，pooled 的 768 个保存 F32 值固定，K=7；原 core.act_forward 对每行构造 seven-one mask。原 parent 的 per-layer .005 / global .0025 gate 与 ACT40 retention 仍是原准入条件。本包没有准入新权重，也不重算 norm。

固定 PRICE 校准与 ACT 的路径不同：PRICE 报告用校准概率；ACT 摘要直接来自 raw PRICE logits 的 F32 softmax。缩小 PRICE model_weight 不自动缩小 ACT 摘要变化。

## 1. 固定 PRICE 参数的理想范围

把已保存 binary64 prior、mean、w 解释为精确有理数。令 a_j=prior_j−w mean_j，s=Σa_j+w，ell_j=a_j/s，b=w/s。程序逐项检查 a_j≥0、s>0、0<b≤1 及 Σell+b=1。这里 s 是理想实数公式的常数；不是把原 CPython 两次浮点 sum 冒认为精确和。

对任意 p∈Δ₇，q=ell+b p。对 onehot 目标 k：

Bmin,k=(1−ell_k−b)²+Σ(j≠k)ell_j²。

把任何错误类 p_j 质量移向 k 都不增加平方损失：q_k≤1，错误类概率非负。因此顶点 e_k 最优。凸函数的最大值在顶点取得；与最小值的差为

W_k=2b(1−ell_k+max(j≠k)ell_j)。

脚本只计算七个固定参数范围，不读取目标标签。有限 softmax 的顶点一般仅是极限，神经网络和原预算下可行输出可更小。该 W_k 是任何两个理想输出的最大差；它没有证明原 r5 微小改善已经达到上限，也不证明以后不能微调 Brier。

若另有整域机器坐标误差 |qhat−q|∞≤e，则
|B(qhat,y)−B(q,y)|≤4e+7e²，
由 ||q−y||₁≤2 和平方差展开直接得到。两个点的差加两份误差。本包没有把旧 capacity 的 argmax 差误差直接冒作这个 simplex 坐标误差，故 actual_Brier_range_qualified=false。

## 2. 全部 raw PRICE 摘要的外放盒

在理想七类 softmax 上，摘要 u 的前三坐标为 top1、top1−top2、归一化 entropy；第四坐标恒为 7/255。总有

u₀∈[1/7,1]，u₁∈[0,1]，u₂∈[0,1]。

原 log clamp 的理想版本也满足 entropy 非负且不超过真实 entropy：0≤−Σp log(max(p,ε))≤H(p)≤log7。这不证明实际 F32 softmax/log/reduction 精确位于盒内，实际摘要误差必须另行外包。

此盒包含任意允许 scorer3 A 的理想摘要，甚至包含更大的域。因此若盒本身被排除，就无需把 r5 的某个提案半径当整域 R_gate。盒相交只能返回 NOT_RULED_OUT。扩大分析外包不扩大合法编辑或线上权限。

## 3. 原 ACT 尾部的精确实数系数

保存的 ACT0 为 W0∈R^(256×772)、bias0∈R²⁵⁶。原 MaskedActionLinear 在前64列采用 nested base(h)+B(Ah)。定义两个输出之差的理想系数

c_j=W2[0,j]−W2[1,j]+1(j<64)(B₀−B₁)A_j，
c_bias=bias2₀−bias2₁。

这只是数学表达，脚本不执行 F.linear，也不以 merged BA 代替原 F32 路径。所有 F32 原字按 I·2^-149 精确解码，NaN/Inf 拒绝；±0 都对应整数0，原文件位身份单独保留。

对 exact-erf GELU g(x)=xΦ(x)，
max(0,x)−1/2≤g(x)≤max(0,x)，且 min(x,0)≤g(x)。
负半轴的误差来自 tΦ(−t)≤φ(t)≤1/√(2π)<1/2；正半轴同理。
因此在任意 [l,h] 上可用
[max(min(l,0),max(l,0)−1/2), max(h,0)]。
没有错误地假设 GELU 全域单调。

又有 |g'|≤1+1/√(2πe)<5/4。实际 Torch mode、libm、F32舍入仍属未闭合的后端前提。

## 4. 两种 ACT 计算，禁止混淆量词

### 4.1 已具备原件的 captured-change 阶段

令 r=(6/7,1,1)。固定 pooled、固定 ACT 参数，对任意两个理想摘要，

|D(u')−D(u)|≤M=(5/4)Σ_j |c_j| Σ(k<3)|W0[j,768+k]| r_k。

该式不依赖 pooled 数值，因此完整 ACT0、ACT 尾因子和保存的72个 ACT logits 已足够计算 M 与每行误差空间，不需要重建 encoder 或读取 scorer3 hidden。

保存 F32 输出给出精确 dyadic 差 Dhat₀。它不是已知的理想 D₀。若日后证明整域 |Dhat−D|≤e_new、基线 |Dhat₀−D₀|≤e_base，并有消费者阈值误差 e_threshold，则：
- T·log5−Dhat₀−M 为低侧剩余空间；
- Dhat₀−M−10T 为高侧剩余空间。
只有相应空间严格大于 e_new+e_base+e_threshold≥0，才可排除实际 ACT。

输出正空间不是排除证明：baseline_ideal_D_known=false、actual_ACT_excluded=null、actual_domain_admitted=false 始终保留。没有把未知误差设成零。

### 4.2 需要完整72行 pooled 的 absolute-box 阶段

每行先精确累加 W0 的768个 pooled 项和 bias，再对三个可变摘要作有理线性区间加法，第四项为 W0[:,771]·7/255。逐神经元用上述 GELU 外包，再按 c_j 的正负合并，得到理想 D 的闭区间 [L,U]。

理想推荐 ACT 的域是 [T log5,10T]。用固定64项 atanh 展开向外夹住 log5：x=2/3，
log5=2Σ(j≥0)x^(2j+1)/(2j+1)；
截断下界为64项和，上界加 2x^129/[129(1−x²)]。
若 U<T·log5_lower 或 L>10T，排除理想外放盒。等号不作严格排除。

保存 Dhat₀ 是否落入理想盒只作诊断，绝不以一个点的吻合替代统一后端误差。

## 5. 精确数值范围与计账

输入只允许冻结的完整 finite F32 词。|I|<2²⁷⁷，768项乘积和的整数位数小于565；ACT差系数的嵌套因子乘积、线性盒和最终差均保持有限有理数。二进制分母和固定7/255、固定64项 log 系列使本协议所有结果及中间量远低于4096位；函数对输出和每神经元端点再执行4096位门。异常不截断、不中途降精度。

成功控制流的明确计数：
- PROFILE_ONLY：7类 Brier 范围，0 F32词解码；
- ACT_CAPTURED_CHANGE_BOUND72：198612个 F32词、256个尾系数、256个变化界项、64个 log 系列项、72行误差空间；
- ACT_ALL72_REAL_BOX：254196个 F32词、18432神经元盒、14155776个 pooled 整数乘积，其他公共计算同前。

这些不是每一次 Fraction 加乘/GCD 的全部物理计数。CPU和墙钟记录含构造、解析、全部精确算术与持久化。失败时已有 attempted/completed 计数和逐行原件保留；未运行的阶段不记成完成或质量失败。

## 6. 实际资格还缺什么

1. 与原 r5 图一致的实际 backend、dtype、matmul/reduction/GELU/softmax/log 路径和舍入/FTZ条件；
2. 覆盖整个允许域的 F32 摘要、ACT0、GELU、原 nested ACT2 误差，而非只测原点32eps；
3. 原 F64 softmax、实际 binary64 的5/6比较和 OOD gate 的向外误差；
4. 若要收紧到原 parent norm 域，则另需旧 whole-A 的 R_gate 和整域 nested-scorer3 误差，不能代用某次 r5 radius；
5. 真正部署版本与当前 serving 绑定。本包固定的是历史研究图和保存行。

本包不计算 NDU、交易收益或下单条件；ACT/ESCALATE 是历史 parent-answer-correctness 研究语义。原32 TRAIN 与40 retention角色不重标；新 bound 不读取标签作选择。脚本会词法解析含旧标签的 capture/authority/candidate JSON，标签字段不参与任何界或反馈，因此只声明 semantic label use=0。

## 7. 已有结果复用与资料边界

原五类 consumer argmax 排除、原 whole-A 条件 raw-margin 排除和 r5实际 DIRECT/BP 结果保持原样。没有以本包补写旧运行，也没有预报新的排除数量。

54个原文件经 H 文件接口只读回收并全SHA匹配，其中8个核心文件已支持 captured-change 阶段；46个 pooled 文件不足以运行 full72-box。两次 SSH拒绝和后续未返回只读输出保持失败/UNKNOWN。临时目录重置后仅从已返回chunks恢复字节，旧扫描报告没有重构。完整原件私存Library，公开源码只带身份/范围。
