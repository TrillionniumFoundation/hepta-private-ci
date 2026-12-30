# 由真实 Gram/RHS 推导全盒受限的一坐标 Q24 action-head 编辑

## 1. 来源、目标与不包含的结论

本文仅做源码驱动证明和纸面反例，没有重新运行既有实验，没有训练、执行新测试或授予任何采用权限。

固定提交 **76985a647e30fd2144ee9ae471a1fa606c22fe4c**：

- [head_learning_contract.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76985a647e30fd2144ee9ae471a1fa606c22fe4c/codex-rs/hepta-neuron/src/head_learning_contract.rs)，Git blob 591b360f9a251b9a7965cecd6afcc26879241e76：HeadStatisticsV1 存储精确未正则化 Gram/RHS，附加 bias 特征为 Q24(1)，样本均为单位权重。feature 宽度最多 64，样本数最多 65,536，行动数最多 16。
- [weight_edit.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76985a647e30fd2144ee9ae471a1fa606c22fe4c/codex-rs/hepta-neuron/src/weight_edit.rs)，Git blob 3deb8df3bb722d27858d9dd0929b35af0ba8ed06：既有 compiler 使用 binary64、显式目标/decoder 声明与 QR 残差条件。它没有自动提供本文的整数域、一次 trunc0 损失或教师真实性。
- [cell_head.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/76985a647e30fd2144ee9ae471a1fa606c22fe4c/codex-rs/hepta-neuron/src/cell_head.rs)：实际 head 先累加完整分子，再一次向零除尺度，随后执行输出域检查。全盒端点与差界见 [先行整数定理](../cell_head_uniform_bounds_v1/THEOREM_ZH.md)。

本方案明确选择**一个 action 行的未正则化平方误差**作为坐标提案目标。objective_digest/prior_digest 是调用方语义声明的身份，不是“目标确为此损失”或“数值 prior 为零”的自动证明。若实际目标含非零 prior/正则项，必须另给其数值合同并只加入一次；不得凭 digest 编造正则系数。

## 2. 精确目标及 Gram/RHS 的尺度

设 \(S=2^{24}, C=8S\)，样本数 \(m\in[1,2^{16}]\)，feature 宽度 \(n\in[1,64]\)。对固定行动 a，提供的 raw 特征和目标满足 \(|x_{ri}|,|t_r|\le C\)。附加特征与参数为

\[
u_r=(x_{r1},\ldots,x_{rn},S),\qquad
\theta=(w_1,\ldots,w_n,b).
\]

这与源码的 bias-one 统计完全一致：

\[
G_{ij}=\sum_{r=1}^m u_{ri}u_{rj},\qquad
v_i=\sum_{r=1}^m u_{ri}t_r.
\tag{1}
\]

G 是 augmented-width 的 row-major Gram；v 从 action-major RHS 中按**已声明的行动 ID 对应**选择。原始目标 t 也是 Q24 raw。

实际分子 \(N_r=u_r^\top\theta\)。未截断 raw 预测为 \(N_r/S\)，真实一次截断 raw 预测为 \(T_S(N_r)\)。定义整数分子目标

\[
Q(\theta)=\sum_r(N_r-St_r)^2
=\theta^\top G\theta-2S v^\top\theta+S^2\sum_rt_r^2.
\tag{2}
\]

未截断 raw 平方损失是 \(Q/S^2\)；未截断物理单位平均平方损失是 \(Q/(mS^4)\)。**RHS 前的 S 不可遗漏。** HeadStatisticsV1 没有存储 \(\sum t_r^2\)，因此仅凭现有统计不能报告绝对 Q，但坐标损失差中的这个常数会消掉。

## 3. 固定一个坐标的精确可行区间

只修改一个 action 行中的坐标 k，旧值为 \(q_0=\theta_k\)，新值 \(q=q_0+h\)，h 为 raw Q24 整数。其余所有参数、threshold 与所有非该 action 行保持不变。

本次最小学习合同要求父代已满足**整个 feature 盒**的实际输出条件；这样未修改行继续合法，并使 h=0 成为正常候选。若父代全域条件不成立，可以另做修复问题，但不能混用下面的全域/损失界假设。

该 action 行的精确全盒条件为

\[
|b|+8\sum_i|w_i|\le C.
\tag{3}
\]

- 若 k 是一个 weight 坐标，令
  \(R=|b|+8\sum_{i\ne k}|w_i|\)。当 \(R>C\) 时无可行值；否则
  \[
  q\in[-A_k,A_k]\cap\mathbb Z,\qquad
  A_k=\left\lfloor(C-R)/8\right\rfloor .
  \tag{4}
  \]
- 若 k 是 bias 坐标，令 \(R=8\sum_i|w_i|\)。当 \(R>C\) 时无可行值；否则
  \[
  q\in[-(C-R),C-R]\cap\mathbb Z .
  \tag{5}
  \]

它们也满足既有 constructor 参数范围。把区间减去 \(q_0\)，得到 step 区间 \([\ell,u]\)。未改行仍须具备先前的全域条件，特别是 uncertainty 非负；仅检查本 action 行不能替代整个 head 的条件。

若另给 raw 输出差预算 \(D\ge0\)，一坐标更新的精确全盒差为

\[
B^{\rm raw}=
\begin{cases}
8|h|,&k\text{ 为 weight};\\
|h|,&k\text{ 为 bias}.
\end{cases}
\tag{6}
\]

因此分别与 \(|h|\le\lfloor D/8\rfloor\) 或 \(|h|\le D\) 相交。实际 readout 实数差为 \(B^{\rm raw}/S\)。

若调用方还约束 ParameterDeltaV2 的 Q32 raw 增量在 \([d_-,d_+]\)，则精确转换关系是

\[
d_{\rm Q32}=256h,\qquad
h\in[\lceil d_-/256\rceil,\lfloor d_+/256\rfloor].
\tag{7}
\]

这里 lower/upper 约束的是增量本身，不是更新后的参数。负数端点必须用数学 floor/ceil，不能误用默认向零除法。所有区间交完若为空，返回无可行编辑。先允许 h=0 参加优化；若最终不动，则不构造要求非零 delta 的材料化请求。

## 4. 最优整数坐标、零列与同损失

定义

\[
A=G_{kk}\ge0,\qquad
B=S v_k-(G\theta)_k.
\]

直接展开 (2)，有

\[
\Delta Q(h)=Q(\theta+h e_k)-Q(\theta)=Ah^2-2Bh.
\tag{8}
\]

### A 大于 0

连续最小点为 \(h_*=B/A\)。在整数区间 \([\ell,u]\) 上，精确最优解一定在

\[
\left\{
\operatorname{clamp}(\lfloor B/A\rfloor,\ell,u),\
\operatorname{clamp}(\lfloor B/A\rfloor+1,\ell,u)
\right\}
\tag{9}
\]

中。因为二次式 \(A(h-B/A)^2-B^2/A\) 随离最小点的距离增加，最接近的整数只可能是这两个邻点；区间约束用端点投影处理。这个等式用于证明，**实现不应计算 \(B^2\)**。

实现用正 A 的 Euclidean floor division 得到 q 与余数，先把 q、q+1 clamp 到可行区间，再计算 (8)。绝不能先对可能极大的未受限 q 计算平方。可行集合包含 0 时，也可显式将 0 放进比较集合，便于核查。

确定性 tie 规则可取依次最小 \((\Delta Q,|h|,h)\)。若 0 可行，则最优 \(\Delta Q\le0\)；最优损失相同且包含不动时选择 0。若严格改善的最优值仍为 0，就返回 NoChange，不制造无收益的非零更新。若某外部强制区间排除了 0，则不能自动声称不增损；只有明确 \(\Delta Q<0\) 才得到理想严格下降结论。

### A 等于 0

由 \(G_{kk}=\sum_ru_{rk}^2=0\) 可知全部 \(u_{rk}=0\)。于是该 Gram 行/列和 \(v_k\) 全为 0，B 也必为 0，目标对 h 恒定；实际这些样本上的 N 也完全不变。因此没有该坐标的数据学习信号，选择不动。若一个声称来自合法统计的对象给出 A=0、B非0，那是统计或接线不一致，不能把它当作线性无界优化。

bias 列恒为 S，而 m>0，故其 A=mS² 必大于0。上述零列情况只可能发生于真实 feature 坐标。非零 prior 若能改变这个结论，必须按其额外数值合同另行处理。

## 5. 在当前真实类型上保证 i128 中间安全

仅知道 Gram 项不超过 \(2^{70}\)，不足以允许任意平方或任意参数乘积。这里还使用父代与候选 action 行均满足 (3) 的前提。

令坐标特征界 \(U_k=C\)（weight）或 \(U_k=S\)（bias）。由
\(\sum_jU_j|\theta_j|=S(|b|+8\sum|w|)\le SC\)，

\[
|(G\theta)_k|\le mU_kSC,\qquad
|Sv_k|\le mU_kSC,\qquad |B|\le2mU_kSC.
\tag{10}
\]

这个界约束 dot 的各项绝对值之和，因而也约束其每个累加前缀，不依赖抵消。于是：

| 项 | weight 坐标 | bias 坐标 |
|---|---:|---:|
| A 上界 | \(2^{70}\) | \(2^{64}\) |
| \(|B|\) 上界 | \(2^{95}\) | \(2^{92}\) |
| 可行 \(|h|\) 上界 | \(2S=2^{25}\) | \(2C=2^{28}\) |
| \(Ah^2\) 上界 | \(2^{120}\) | \(2^{120}\) |
| \(2|Bh|\) 上界 | \(2^{121}\) | \(2^{121}\) |

因此 (8) 的直接计算及其逐项中间量可在 signed i128 内完成，粗界 \(3\cdot2^{120}<2^{122}\) 已足够。Q 本身也不超过 \(m(2SC)^2\le2^{120}\)，但绝对 Q 仍缺少现有统计没有存的目标平方和。

实现应先检验全域前提、合同与坐标，再 clamp 候选 h，最后用 checked 乘加求损失差。不要计算 \(B^2\)，不要平方未 clamp 的 \(B/A\)，不要把这个安全性结论套到任意 constructor 合法但不满足全盒输出约束的 head。现有 statistics 的字段界与新增求解中间界是两层不同的保证。

一坐标 Q24 到 Q32 的精确增量 \(256h\) 也在 i64 内；但转换仍应 checked，且材料化请求必须保留既有 bounds/evidence 要求。证明数值可表示不等于生成了授权或有效证据。

## 6. 理想下降不等于真实一次 trunc0 损失下降

真实 raw 平方损失为

\[
E_T(\theta)=\sum_r(T_S(N_r)-t_r)^2.
\tag{11}
\]

它不是 (2) 的二次多项式；现有 G/RHS 没有保留所有 \(N_r\bmod S\) 以及这些离散跳变与目标的对应。即使选到了理想整数最优坐标，真实损失也可能上升。

### 一个样本的直接反例

取一维 feature \(x=3S/4\)、target_raw=1、bias=0、父代 weight_raw=2。理想最优整数 weight 是 1：

| | 父代 weight_raw=2 | 候选 weight_raw=1 |
|---|---:|---:|
| 未截断 raw 预测 | \(3/2\) | \(3/4\) |
| 未截断 raw 平方损失 | \(1/4\) | \(1/16\) |
| 实际 trunc0 raw 预测 | 1 | 0 |
| 实际 raw 平方损失 | 0 | 1 |

两参数都远在全盒合法范围内，其余 value/uncertainty 行可全零。因此该现象不是越界或非法数据造成的。

### 相同 Gram/RHS，却得到相反的真实损失变化

固定三条 feature \(x=(0,S/2,S)\)，比较两组合法 targets：

\[
t^{(A)}=(0,1,2),\qquad t^{(B)}=(2,-3,4).
\]

两者都有相同的数值统计

\[
G=S^2
\begin{pmatrix}5/4&3/2\\3/2&3\end{pmatrix},
\qquad
v=S(5/2,3)^\top.
\tag{12}
\]

父代 \(\theta=(1,0)\)，只改 weight，则 \(A=B=5S^2/4\)，唯一理想最优 step 为 h=1，候选 weight_raw=2。两个数据集都具有相同的理想差
\(\Delta Q=-5S^2/4\)。但实际预测从 \((0,0,1)\) 变为 \((0,1,2)\)，所以：

| 数据集 | 实际父代 raw 损失 | 实际候选 raw 损失 | 实际差 |
|---|---:|---:|---:|
| A | 2 | 0 | −2 |
| B | 22 | 24 | +2 |

因此，**只靠相同 G/RHS 和相同 head，不能一般地判定这次真实损失变化的符号**。此例只主张数值 moments 相同，不主张两个数据集的真实内容身份相同。所有例子均是纸面精确计算，尚未登记为执行结果。

对 bias 更新也不能偷用平移律：
\(T_S(-S/2+S)=0\)，但 \(T_S(-S/2)+1=1\)。
向零截断跨越零时不具有任意整数平移等变性。

## 7. 什么时候必须用原行复核，何时可用保守充分界

对双方全域合法的 action 行，\(\widetilde z=N/S\) 与实际 z 都在 \([-C,C]\)，且

\[
|z-\widetilde z|\le\rho:=1-1/S.
\]

每个平方损失的差满足
\(|(z-t)^2-(\widetilde z-t)^2|\le4C\rho\)。
故

\[
\left|
\bigl(E_T(\theta+h e_k)-E_T(\theta)\bigr)
-\frac{\Delta Q(h)}{S^2}
\right|
\le8mC\rho.
\tag{13}
\]

一个无需知道每个余数的**保守充分条件**是

\[
\Delta Q(h)+8mCS(S-1)<0.
\tag{14}
\]

此时真实提供数据上的平方损失确实严格下降。这个推论仍要求所有前提成立；它不是把经验浮点差当作误差界。

若理想下降不足以通过 (14)，不得据此宣布真实上升，也不得宣布真实改善；应保留不确定性，按冻结的原始 rows 重新核对双方的实际一次 trunc0 输出与损失。直接复核需：

1. 冻结完整 row 内容及其内容身份；不能从 Gram/RHS 反推出原始 rows。重新构造统计并匹配合同/样本数/moments 可检查数值接线，但不认证教师或数据来源。
2. 从真实材料化得到 candidate，再用既有 canonical bytes/decoder 读回同一 candidate。
3. 每份 head 使用各自合法的 generation/encoder/cell batch，核对共同数值 feature；不能给旧 batch 换 generation 标签来绕过现有门。
4. 对提供的每行分别获得实际输出，拒绝任何调用错误，以整数累计 (11)。单 action 总和不超过 \(m(2C)^2\le2^{72}\)，所有16个 action 的平方损失总和也不超过 \(2^{76}\)。
5. 分别报告 \(\Delta Q\)、真实 \(E_T\) 的差与全盒输出差预算；不得合并命名为一个已证明的“学习收益”。

若另有完整保证使两个 head 在每个原行上的 N 都是 S 的倍数，则理想与实际预测相等，二次损失差可直接使用。例如所有 feature raw 值都是 S 的倍数时成立；该额外条件也不能单凭一般 G/RHS 默认存在。

这里只能确认提供数值数据的经验平方损失；泛化、教师真实性、真实任务效用与独立留出评价是另外的条件。原 paired-risk 的全支持继续值语义、采样与选择后预算不因一次训练集下降而自动闭合。

## 8. 最小数据到材料化的闭环范围

一个可验收的局部接线可以是：

- 用真实 HeadTrainingRowV1 数值构建 HeadStatisticsV1，调用其 contract.require_head 验证父代数值绑定；明确 action ID 与真实行含义的外部声明。
- 选择一个受支持的 action weight/bias 坐标，求可行区间、精确整数最优 h、理想损失差和输出差预算；无信号或同损失时返回不编辑。
- 把非零 h 精确转成 Q32 raw \(256h\)，提供显式 typed address 与既有材料化所需 bounds/evidence，冻结完整父代身份。
- 材料化、canonical 编码、解码、全域范围分析与实际 rows 评价分别留痕；原始输入与失败候选同样保存。通过 (14) 与真实逐行回验可分别标注，不能互相冒充执行。
- 数据若是合成 fixture，明确写作合成数据上的真实统计计算与真实调用，不把它称为经过认证的真实标签、NDU 内容学习或 RSI。

HeadLearningContractV1 的 generation 绑定的是原统计/特征语义；新 head 的 generation 可以递增，但不能直接令旧 contract.require_head 接受新 head。后续真实消费者需要自己的兼容材料，这仍由既有框架负责。

weight_edit.rs 的 QR 编辑器解决的是另一个明确的 binary64 约束问题，ContinuationQ/NduValue 枚举也只是声明。本文无需重写它，亦不把其 L2/残差检查混充本方案的 Q24 输出域和真实损失验证。

该局部方法能把“手填参数 delta”推进为“由提供的精确统计决定的候选 delta”，并给出量化后的真实损失检查条件；它不创建 owner、自动选择、出版/采用权限，也不证明递归自我改进。
