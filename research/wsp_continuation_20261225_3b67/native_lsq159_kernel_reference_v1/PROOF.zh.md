# 固定 λ LDL159：十二个独立符号期望

状态：冻结前参考准备。本文和参考源码只定义菜单及闭式字节期望；准备阶段不调用菜单、reference、solver、Core、native 或模型。后续正式资格必须另有执行批准与资源合同。它不是当前 direct/Adam 研究的新候选，也没有读其 TEST。

## 1. 既有合同与本次独立性

输入为 68696 字节：三个 row-major 53×53 binary64 G 块、159 个 b 字、一个共同非负 λ 字。输出为 1272 字节 residual δ，顺序为三个 53 维块；它不是绝对父参数 θ。workspace 为 13144 字节：

| 字偏移 | 字数 | 含义 |
|---|---:|---|
| 0 | 1378 | 当前块 strict-lower L；索引 i(i−1)/2+j |
| 1378 | 53 | 当前块 D |
| 1431 | 53 | 前代 y，随后逐字除以 D 后保留 z |
| 1484 | 159 | 三块 δ 暂存 |

外部三个 buffer 必须不别名。workspace 全部预填 0xa5；输出预填八字节 a55ac33c969669a5 重复 159 次。成功比较全部输入、workspace、output 的长度和 SHA，而非只比较 δ。错误正常返回同样比较全部三缓冲区；错误码非零时 output 必须完整保留原 sentinel，但 workspace 的已发生写入不能被隐去。

算序逐字遵循原冻结设计：先 RN(L_ik D_k)，再乘 L_jk；从 RN(G_jj+λ) 或 G_ij 开始逐 k 相减。Ly=b 从 b_i 开始逐项减；D z=y 后 workspace 保存 z。回代从 z_i 开始按 j=i+1,…,52 逐项减，并直接写 stagedδ。不存在预先求和再整体减、FMA、交换结合序、额外 bulk-clear 或诊断写入。

REFERENCE.py 不调用 CASES.py，不调用 RN 原语，也不实现 LDL。它独立从有理数输入公式重建每一个输入字，再用下面的符号终态公式构造 workspace/output。只有这个预注册的有限菜单有此 reference 定义；不能把它用作任意 G 的求解 oracle。CASES.py 的精确 dyadic 编码与 REFERENCE.py 的 Fraction 编码均只接受可精确表示的正常 dyadic，拒绝需要舍入的值。

## 2. mixed_interior 的三块

设 n=53，d_i=1/64，λ=+0。

第一块 G 为 diagonal(2^(i mod 4))，b_i=G_ii/64。上三角位置 (0,1) 特意为 −0，下三角 (1,0) 为 +0，其数学值相同。对称门必须按 binary64 数值而非逐位相等。实际被读的下三角零均为 +0。L 为单位阵、D_i=2^(i mod4)、z_i=1/64，故实际输出全为1/64。

第二块 G_ij=min(i,j)+1。令 L 的单位下三角全为1，D=I，则 (LLᵀ)_ij 正好是共同非零列数 min(i,j)+1。这里
b_i = [ (i+1)(i+2)/2 + (52−i)(i+1) ]/64。
逐步因子化仅对不超过53的整数减去1；得到 D_i=1、L_ji=1。前代具有闭式
y_i = b_i−b_(i−1) = (53−i)/64，b_(−1)=0，
且 z_i=y_i。回代从 z_i 减去 52−i 个1/64，得到1/64。每一步分母不超过64，分子绝对值不超过1431，故都可精确表示，逐次 RN 不改变它们。

第三块除左上 [[2,1],[1,5/2]] 外为单位阵。它的 LDL 为
D=(2,2,1,…,1)，L_10=1/2，其余 strict-lower 为+0。
b_0=3/64，b_1=7/128，其余1/64。前代 y_0=3/64，y_1=1/32；除 D 得
z=(3/128,1/64,…,1/64)。
回代首字为 3/128−(1/2)(1/64)=1/64，其他字不变。所有中间数都是短 dyadic。

最后 workspace 由第三块覆盖为：
L 首字1/2、其余1377字+0；
D 前两字2、其余51字1；
z 首字3/128、其余52字1/64；
stagedδ 的159字全1/64。
外部 output 159字全1/64。

这些输入满足既有 m=1/131072 的 SPD 条件。dense 块 L⁻¹ 是一阶差分，范数≤2，因此 G≽I/4；第三块由 Gershgorin 可取 G≽I，其余对角≥1。||δ||²=159/4096<1/4<R²，因为原 R>1/2。本例是球内已知解，不是最小范数优化的新证据。

## 3. active_common_lambda 与 zero_rhs

active_common_lambda 三块 G 分别为 I、3I、7I，共同 λ=1，b 只有第一个坐标为2R，其余+0。这里
R=708199901541993/1125899906842624
是已冻的原半径，2R 和 R 都是可精确表示的 dyadic。故 G+λI 的块对角分别为2、4、8，实际 δ=(R,0,…,0)。三个块的所有非对角中间量均为+0，最后 L1378字全+0、D53字全8、z53字全+0，stagedδ/输出首字R其余+0。原球等号精确成立，residual为零；既有后验 gap=λ(R²−||δ||²)+||r||²/(m+λ)=0。本例共享一个 λ，不能解释为三块各自使用半径R。

zero_rhs 使用 mixed 的原 G、λ=+0，但 b 全+0。所有正 pivot 除法和乘加保持精确零；RN(+0−+0)=+0，使用的 lower 零也为+0。因此输出及 stagedδ 全+0；最后 L/D 与 mixed 相同，z全+0。workspace 非零初始值不会被数学上假定为零。

REFERENCE 使用的正常字常量：
1/64=0x3f90000000000000，
3/128=0x3f98000000000000，
R_word=(1022<<52)|((708199901541993<<3)−2^52)。
这些来自格点表示，不通过执行 LDL 求得。

## 4. late_pivot_refusal 的完整 scratch

前两块与 mixed 相同；第三块是单位阵但 G_00=−0，b全+0，λ=+0。全体输入有限且数值对称，所以通过前置门。前两块完成后 scratch 当前块为 dense 第二块：
L1378字全1，D53字全1，z_i=(53−i)/64，前106个 staged 字为1/64，后53字仍是0xa5 sentinel。

第三块首 pivot 起点 RN(−0 + +0)=+0。k 循环为空；严格 positive 检查失败，返回7，且发生在保存 D_0 之前。第三块未改 L/D/z，未改 staged 第三块。output 直到三块成功才进入复制，因此完整1272B sentinel 原字保留。

这一结论依赖 root 已确认的无 bulk-clear、D 正性检查前不写 D、前代/除法复用同一 z 区、回代仅写 staged 的具体实现。未来 emitter 若改变 scratch 合法内容，不能只改期望来掩盖差异；必须保留此冻结版并另行审核变更。该例违反 SPD 优化前门，是裸 ABI 拒绝路径，不是优化候选。

## 5. 其余八例与状态

input_short、workspace_short、output_short 分别将一个 buffer 截去1字节，首先返回3，全部初始字节不变。nonfinite_input 将最后一个 b 字置固定qNaN，有限性全扫描在数值操作和任何 scratch 写入前返回1。negative_lambda 的 λ=−1 返回5。asymmetric_gram 仅将第三块(52,51)置1、对称位置仍0，返回6。

first_zero_pivot 的第一块 G_00=+0、λ=+0，首 RNadd 得零，正性检查返回7，尚未写任何 scratch。first_add_overflow 仅将第一块 G_00和λ置max-finite，有限性/λ/对称门都通过，但首 RNadd 溢出，返回2且不保存其内部保留字。其余输入为mixed，所以所有前门失败没有隐藏的其他修改。

注册状态4是 scalar division-by-zero 的传播码。固定核中除数均先通过严格positive检查，所以它在合法控制流不应出现；除法原语已单独覆盖该码，不伪造一个通过positive门却为零分母的kernel fixture。

上述正常返回错误保持输出的证明不涵盖进程被杀或复制期异常。此类运行须报告 UNKNOWN/不完整执行，保存实际 snapshots，不得用数学错误码冒充原子发布。HIA数值核也不授予patch、quality、adoption或inverse权限。

## 6. 有限索引与菜单成本

输入字数8587；最后λ字索引8586。G块最大索引8426，b最大8585。packed L 最大1377；D最大1430，z最大1483，staged最大1642；乘8后的最后有效字都在各自固定 extent 内。矩阵地址计算最大量远小于u32上界，53的所有循环有固定界，借用缓冲区不得别名。

每完整成功求解三个块的算序计数为：
157092 mul，82839 add/sub，4293 div，共244224个RN调用。
前三成功为732672；late为两完整块162816加第三块首add一次，即162817；first_zero_pivot及first_add_overflow各一次add；其余均0。因此全菜单每后端一次的规定RN路径共895491调用。这是静态整数计数，尚无执行计数/墙钟外推。

12例外部字节总量
12×(68696+13144+1272)−3=997341，
单buffer最大68696字节，满足既有1MiB每buffer与32MiB workload外部快照限制。实际JSON hex和保存expected向量另计输出资源；采用已有artifact-path workload入口而非假定任意大的inline请求。

现有 borrowed Core 调用上限10,000,000 ticks不足一个full53成功例。具体源和保守下界见 CORE_BUDGET_EXTENSION_PROPOSAL.zh.md；在明确新预算合同落地前不执行必败full53。12例当前只冻结定义，不能记录为12已生成/已通过，更不能继承scalar RN原语的数值资格为整个LDL已经通过。

## 7. source-bound 范围

源设计、RN64原语、division原语和Runtime读取证据均按各自pin保存。最初数值参考只比较固定合成菜单的完整三buffer字节与状态；它不包含一般有舍入的真实Gram系统、不做λ搜索、不读TRAIN或TEST、不证明模型收益。后续真实G/b功能必须另冻源输入/预算及后验门，实际输出δ还须exact residual、球与KKT gap检查。数值status0本身仅是proposal。
