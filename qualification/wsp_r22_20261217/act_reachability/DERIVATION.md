# ACT/ESCALATE 的参数预算可达性：四个既有训练态

## 1. 基准、索引和结论类型

本分析的完整模型捕获基准是 configured parent `52adec…`，其 ACT B 为零。source `94a8…` 在捕获中只验证了身份，没有执行其训练后的 ACT 全图。输入固定为原32训练行的前四行，不是新 holdout，不读取标签，不计算正确率、NLL、回报或 NDU。

已捕获的是 encoder、qtype embedding 和 typed head 之后的 pooled `h[:,0]`；它不是七个 option marker 的平均，也不能从 marker hidden 反推。PRICE confidence 的四列依次为 top1、top1−top2、clipped normalized entropy、k/255。七个 marker 全有效、k=7，在本 head-only 编辑族中不变。因此 ACT 第一层768个 pooled坐标固定，confidence 的最后一列也固定；只有首三列可能改变。

明确区分三类结果：

1. **精确实数线性末层边界**：把保存的 F32 ACT hidden 和矩阵视为精确 dyadic 实数，用整数/Fraction 证明一个固定隐藏态编辑族的边界。
2. **有条件的标准 F32 算术外包**：进一步固定 A 并显式限制 B，对末层实际未合并运行图给舍入/flush 上界。它依赖下文列明的算术核条件；没有将 Torch 后端自动认证为该合同。
3. **三层实数算子外包的 F64 数值诊断**：经 GELU/softmax/entropy 传播联合预算；定理对实数成立，但本次 F64/erfc 实例求值不含向外舍入，因此正 slack 只是数值诊断。

三者都不把 raw ACT argmax 稳定扩大为概率值、业务动作或 NDU 不变。

## 2. 原 profile 的完整球心与精确附加预算

三层分别为 scorer.1、scorer.3、act_head.2，记其完整 configured-parent **merged F32** 矩阵为 \(P_1,P_3,P_a\)，作为实数球心。分母 \(q_\ell=\|P_\ell\|_F^2\) 来自原完整 profile capture 的精确 dyadic 整数，而非 LoRA factor 范数、四行范数或当前 source 增量。

实际可编辑索引：

| 层 | 完整矩阵 | 有效可编辑范围 |
|---|---|---|
| scorer.1 | 768×768 | 行0…3，全部768列 |
| scorer.3 | 1×768 | 行0，全部768列 |
| ACT final | 2×256 | 行0、1，列0…63 |

bias、LayerNorm、ACT 第一层、encoder、typed head 等均固定。原完整 per-layer/global norm 门存在浮点边界；此处证明额外要求精确有理准入：
\[
40000\|D_\ell\|_F^2\le q_\ell,\qquad
160000\sum_\ell\|D_\ell\|_F^2\le Q,\quad Q=q_1+q_3+q_a.
\]
它没有覆盖仅靠 trainer 的 F64 sum/div/sqrt 与 float(.005) 在极小边界上额外接受的集合。

若只改 ACT 且其余层固定于 configured parent：
\[
R_a^2=\min(q_a/40000,Q/160000).
\]
若固定于其他已声明矩阵，必须先检查这些层自身预算，再扣除其精确总平方消耗 \(N_{\rm fixed}\)：
\[
R_a^2=\min(q_a/40000,Q/160000-N_{\rm fixed}).
\]
负剩余表示该固定族不可行。本文的实际四态末层计算使用父模型，故 \(N_{\rm fixed}=0\)。

三层联合外包使用
\[
r_\ell=\min(\sqrt{q_\ell/40000},\sqrt{Q/160000}).
\]
独立使用三个边际半径会放松共同 global 能量限制，故是外包。ACT也可改变/回到parent时，不能强加 source ACT 的固定消耗。低秩因子约束也被放松；候选 BA 的秩与 delta 的秩不同，entrywise F32 merge还可能增加秩，不据此作秩断言。

## 3. 固定真实 ACT hidden 的精确末层定理

对某一保存的真实父模型隐藏向量 \(h\in\mathbb R^{256}\)，令 \(S=0{:}64\)，完整两行差 \(c=P_{a,0}-P_{a,1}\)，固定 bias 差 \(b=b_0-b_1\)。实数 margin
\[
m=c^\top h+b.
\]
对任意仅在两行64列上变化、\(\|D_a\|_F\le R_a\) 的有效矩阵，
\[
|\Delta m|
=|(D_{a,0}-D_{a,1})^\top h_S|
\le \sqrt2 R_a\|h_S\|_2.
\]

当 \(h_S\ne0\)，使**实数 margin 达到0**的最小 Frobenius 扰动为
\[
D_{a,0}=-\frac{m\,h_S^\top}{2\|h_S\|^2},\qquad
D_{a,1}=+\frac{m\,h_S^\top}{2\|h_S\|^2},
\]
其范数为 \(|m|/(\sqrt2\|h_S\|)\)，两行相反，秩至多1。它仅是单个状态的连续有效矩阵边界可达性；不是四态共享一个编辑的存在性，不保证固定 A 的族可达，不保证落盘F32/原factor预算可达，也不产生候选。strict flip需要越过边界；ACT=0为第一个通道，margin恰0时按argmax首项选择0。\(h_S=0\) 时所有这类实数编辑都不改变 margin。

F32 标量 \(v=I_v2^{-149}\) 可无损转成整数。记：
\[
m=M2^{-298},\quad \|h_S\|^2=H2^{-298},\quad
q_\ell=Q_\ell2^{-298},\quad T=\min(4Q_a,Q_1+Q_3+Q_a).
\]
严格不可跨零的判据为
\[
160000M^2>2HT.
\]
所有整数均从真实 F32 字节解码。区间端点采用80位二进制小数的**向上**平方根，明确计算
\[
U=\lceil2^{80}\sqrt{2R_a^2\|h_S\|^2}\rceil2^{-80},
\qquad [m-U,m+U].
\]
显示用浮点值不参与判据。

## 4. 最小可实施 factor guard 与末层 F32 条件证书

effective norm 门不能单独控制未合并 \(\mathrm{base}(h)+B(Ah)\) 的中间量。为了消除任意 gauge 放大，定义一个**新增、更窄、隔离的**编辑族：

- A 的 dtype、shape 与全部字节固定到指定的不可变上下文 SHA。
- B 只允许指定坐标变化，必须 F32 有限，且 \(|B_{ij}|\le\beta\)，用 F32 dyadic 整数比较。
- 仍执行完整原三层 + global 的精确 merged-operator预算门。
- 所有非授权参数/字节保持固定；上下文绑定 base/parent、模型图、输入和算术合同。
- 若只固定 A 而不给 B 范围，必须另外证明 A 的满行秩和严格最小奇异值下界，才可从有效范数推导 B 范围；本原型直接使用显式范围，不依赖该假设。

本次可计算子族只固定实际父模型 ACT A，允许其两项 B 变化、\(\beta=2\)，其他所有层/因素固定父模型。parent 的 B=0 使该族非空。它不是对 source94a 进行“只改B”的准入，也没有修改原训练 profile；若以后固定 source A，必须单独绑定该 A，并重新计算其输入/边界。

### 4.1 明示算术合同

以下才是 F32 子证书的条件，而不是本次已证明的 Torch 后端事实：

- 标准 F32 加、乘或 FMA；不采用 TF32/BF16 等降低有效精度的算术。
- 一个 n项 dense dot（含bias）至多 \(N=2n+8\) 个标准舍入操作。
- 标准 IEEE rounding 的正常数相对误差上界取 \(u=2^{-23}\)，比RN-even专用 \(2^{-24}\) 更保守。
- 通过精确不等式验证所有候选的输入和中间值绝对值不超过 \(M_*=2^{40}\)，远低于overflow范围。
- 取绝对每步误差 \(\eta=2^{-83}\)。对上述幅值，最小normal \(t=2^{-126}\) 下，操作数flush和结果flush的附加误差由 \((4M_*+5)t<\eta\) 包住；因此不需要把当前gradual-underflow探测外推到所有运行。

设
\[
E_{\rm dot}(n,S)=\gamma_N S+\frac{N\eta}{1-Nu},
\quad \gamma_N=\frac{Nu}{1-Nu}.
\]
N个标准乘加的相对误差与绝对误差逐步传播给出该上界；实际代码以Fraction计算，且检查 \(Nu<1\)。

令 \(T_h=A^\top h_S\)，\(S_A=\sum|A_jh_j|\)，\(E_{\rm in}=E_{\rm dot}(64,S_A)\)。两项 B 的任意允许值满足：
\[
E_{\rm out}\le\beta E_{\rm in}
+E_{\rm dot}(1,\beta(|T_h|+E_{\rm in})).
\]
base第i行：
\[
q_i=P_{a,i}^\top h+b_i,\quad
E_{{\rm base},i}=E_{\rm dot}(256,\sum|P_{a,ij}h_j|+|b_i|).
\]
最后一次base+LoRA相加的误差不超过
\[
u(|q_i|+\beta|T_h|+E_{{\rm base},i}+E_{\rm out})+\eta.
\]

norm_report的矩阵merge与未合并前向也要桥接，不能漏掉。对列j：
\[
E_{{\rm prod},j}=E_{\rm dot}(1,\beta|A_j|),
\]
\[
E_{{\rm merge},ij}\le
u|P_{a,ij}|+u\beta|A_j|+(1+u)E_{{\rm prod},j}+\eta.
\]
乘以 \(|h_j|\) 并对64列求和，得到两种计算图的行差上界。合并上述误差为 \(E_i\)，则物理 margin 的条件外包为
\[
[m-U-(E_0+E_1),\ m+U+(E_0+E_1)].
\]
它不调用softmax或GELU：真实已存的 h固定，编辑位于最后线性层。若范围检查失败，不发证书。保存的父模型单点残差落入所给区间只能是合同一致性检查，不能代替对整个后端的合同证明。

## 5. 三层实数联合外包

输入 \(x_j\) 是保存的post-LN向量。前四个 scorer 隐藏坐标按精确实数 \(g(x)=x\Phi(x)\) 计算，其余764坐标作为缓存常量。球心是经过旧profile实际捕获并逐SHA恢复的 parent四行，绝不把source中心半径或未合并实数BA误当parent merged32。

令 \(a_j=P_{1,S}x_j+b_{1,S}\)，\(h_j=(g(a_j),\bar h_{j,\bar S})\)。精确GELU有全局 \(|g'|\le5/4=L\)、\(|g''|\le1=M_g\)。复用既有四行联合界的共同 D1 控制：
\[
\|\delta h_j-\delta h_k\|\le r_1\min\{
L(\|x_j\|+\|x_k\|),
L\|x_j-x_k\|+M_g\|a_j-a_k\|_\infty\min(\|x_j\|,\|x_k\|)
\}=B_{jk}.
\]
PRICE pair扰动（保留D1×D3项）：
\[
|\delta\ell_j-\delta\ell_k|
\le r_3\|h_j-h_k\|+(\|P_{3,S}\|+r_3)B_{jk}.
\]
同一状态的最大pair界为 \(\omega\)。它约束的是扰动的oscillation；不能把单一logit误差直接当作 \(\omega\)。

### 5.1 PRICE softmax到真实confidence通道

对基准精确softmax \(p\)，有每类 odds 区间：
\[
\frac{p_i}{p_i+(1-p_i)e^\omega}
\le p_i'\le
\frac{p_i e^\omega}{1-p_i+p_i e^\omega}.
\]
且
\[
{\rm TV}(p,p')\le\tanh(\omega/4).
\]
证明：似然比缩放 \(e^{\delta_i}\) 的max/min不超过 \(e^\omega\)；最坏二点端点分布的TV为 \((e^{\omega/2}-1)/(e^{\omega/2}+1)\)。据此及逐类区间分别取更小的 \(d_\infty,d_1\) 上界。

order statistics的∞范数Lipschitz给出：
\[
|\Delta {\rm top1}|\le d_\infty,\qquad
|\Delta {\rm gap}|\le2d_\infty.
\]
使用实际源码中的clip形式：
\[
H_c(p)=-\sum_i p_i\log\max(p_i,c),\quad c=10^{-9}.
\]
每项函数连续且Lipschitz常数至多 \(C=\max(1,-\log c)\)，故
\[
|\Delta(H_c/\log7)|\le \min(1,Cd_1/\log7).
\]
这里min(1,…)用于两端精确概率向量的实数模型；不能不加误差就沿用到总和不精确为1的浮点近似概率。k/255固定，故confidence变化只在前三列。

### 5.2 ACT首层、GELU和可编辑末层

令 \(V\) 为 ACT 第一层 weight 的列768…770，分别对应top1/gap/entropy。令 \(e=(d_\infty,2d_\infty,d_H)\)。ACT第一层/隐藏扰动可用
\[
D=L\min(\|V\|_F\|e\|_2,\sum_{r=0}^2\|V_{:,r}\|_2 e_r)
\]
包住。对其前64隐藏坐标用 \(V_{0:64,:}\) 同样得到 \(D_S\)。
完整父模型行差 \(c=P_{a,0}-P_{a,1}\) 给出：
\[
|\Delta m|
\le \|c\|_2D+\sqrt2\,r_a(\|h^a_{0,S}\|_2+D_S).
\]
第一项还可与 \(L\sum_r e_r\sum_i|c_iV_{ir}|\) 取min。
最后的 \(r_aD_S\) 是ACT权重变化×ACT隐藏变化交叉项，不能省略。

每状态的实数父中心必须从这些定义重算。缓存的F32 parent hidden/logits/ACT prefixes与实数中心可能不相同，本程序报告其差值，不能把未计中心残差的缓存margin直接用于定理。对这一非线性分支，普通F64 norm/sqrt/erfc/exp/log没有向外舍入，故实际输出不称认证不可变数量。

## 6. 三层 physical FP32 仍缺什么

固定A+显式B范围使逐操作范围和误差预算有限，但不自动给三层全域证书。若 PRICE candidate/parent logits 相对实数轨迹的∞误差分别为 \(e_\ell^c,e_\ell^p\)，应先把pair扰动扩为
\[
\omega_{\rm fp}\le\omega+2(e_\ell^c+e_\ell^p).
\]
然后还须加入两个执行的softmax绝对误差（∞和1范数），clipped-log/归约/除法误差，以及 ACT第一层与最终未合并线性的误差。GELU需给覆盖整个允许preactivation区间的实现误差，而非只测四点的最大误差。

未闭合项包括：实际CPU dense reduction/FMA路径是否满足操作合同；GELU `approximate=none` 的erf实现全区间误差；softmax exp、max/sum/normalize与log/entropy实现的全区间误差；固定数据/算术配置的执行绑定。没有这些项的有据上界，就不发布完整physical FP32证书，也不靠F64诊断或经验残差补出一个漂亮结论。

## 7. 独立审查与复用范围

文献代理对上述实数末层、TV/odds、order-stat、clipped entropy和ACT交叉项做了纯数学复核，确认方向正确，并要求明确：达到零不是strict flip，单态rank1可达不是四态共同编辑可达；Pa须为完整父矩阵，R须包含global剩余；只用三列V必须有k固定的源码证据。本文均显式保留这些条件。

共同D1的四行界来自既有profile-reachability研究，不把它称为本轮新定理。本轮新工作是用刚完成的真实ACT图捕获补足输入与参数，建立与它一致的exact末层/联合confidence分析接口。
