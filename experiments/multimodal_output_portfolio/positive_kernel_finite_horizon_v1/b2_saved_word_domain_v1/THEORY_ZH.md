# B2 原保存词的单层定义域与费用审核

## 1. 当前状态与对象

本目录只冻结源码、输入身份和运行协议。作者本轮只读原 JSON 的结构与来源源码，并做 AST/compile 准备；没有运行本文审核器或任何区间函数。一次实际审核由根代理单独启动。

唯一数据输入是已发表的 B2 `RESULT.original.json`，1,311,551 字节，SHA256 为 `1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a`。它有 baseline/shared 各两行，每行四个实际 C0 记录。全文输入作为不可变原件保留；审核数值只消费 16 组 `native_primal.input_words`、相应费用和历史 whole-box 证书，以及四个行级 routing log 原字节。不索引或使用 action-values、Qhat、hard score、native mean/z/value/residual，也不推算策略 regret。

每个 `native_primal` 是保留的 list-of-pairs，先拒绝重复字段，再解释六个大端 IEEE-754 binary64 十六进制词：

\[
(w_-,w_+,x_-,x_+,v_-,v_+).
\]

词解码使用独立整数位拆分，包括次正规数；非有限词拒绝。正负零在实数模型中均为零，但原词保留。JSON 对象重复键也拒绝。原始 F64 字段的保全不等于整个原计算图的 IEEE 误差证明。

系数 `rho,kappa,A` 在该公开 JSON 中只有十进制数，没有单独的原 typed-capture 字段。审核把这些数重新编码为 F64，再精确解释为有理数，并始终标为 **PUBLIC_JSON_REENCODED_F64_PROJECTION_NOT_TYPED_CAPTURE**。它们会与历史证书的 contraction/margin 交叉比对；即使比对通过，也不改称取回了另一个 typed 原件。

## 2. 精确二点律及统一余量

设 `w_->0,w_+>0`，严格按原词归一化

\[
q=\frac{w_-}{w_-+w_+},\qquad p=\frac{w_+}{w_-+w_+},\qquad d=x_+-x_->0.
\]

不把总质量强设为 1，也不使用 native 的舍入 `normalized_weight_*` 返回代替这个精确归一化。`scalar_steps.weights` 来自 native 的这两个返回，因而只能与对应公开字段作投影一致性检查，不能认作原 raw weights。

协议固定验证

\[
p,q\in[1/16,15/16],\quad x_-<0<x_+,\quad
64w_-x_-^2\ge49w_+,\quad64w_+x_+^2\ge49w_-.
\]

由符号及平方不等式，

\[
d\ge\frac78\left(\sqrt{p/q}+\sqrt{q/p}\right)
=\frac7{8\sqrt{pq}},
\qquad\min(p,q)d^2\ge\frac{49}{64\max(p,q)}\ge\frac{49}{60}.
\]

因此，对名义共同盒 `I=[-7/20,1]`、宽度 `27/20`、幅度上界 `Amax=1/4`，

\[
\min(p,q)d^2-2A_{\max}\frac{27}{20}
\ge\frac{49}{60}-\frac{27}{40}=\frac{17}{120}>0.
\]

审核只算这些有理多项式，不计算平方根。该结论的实际范围是通过词门的固定律；没有证明任意未来 F64 law 自动满足平方门。

固定实数二点律有 `Z=(v_+-v_-)/d`。对

\[
F(y)=(1+\rho)y+\kappa y^3
=qv_-+pv_+-A\tanh^2 Z,
\]

其中 `rho>=1/20,kappa>=0,0<=A<=1/4`，使用 `|2tanh z sech²z|<=2|z|`，盒内两个 child 偏导均严格正，且其和为 `1/F'(y)<=1/(1+rho)`。这说明固定 law、固定系数下的全盒单调与收缩，不说明物理 state 改变后的共同性质。

原 `whole_box` 采用的是 F64 字面值 `-.35` 的精确值，而非有理 `-7/20`。审核另行重算它的原宽度 `1-F64(-.35)`、精确 d、精确归一权重、`min(p,q)d²-2A*width` 以及 `1/(1+rho)`，与 16 份保存 Fraction 证书逐项相等比较。原证书的 `input_box_invariance_proved_here=false` 和 `IEEE_enclosure_proved_here=false` 保持原义。

## 3. 不调用 C0 的原孩子参考值界

固定保存的两个孩子词位于原共同盒，且上述全盒单调成立。把两个孩子同时替换为它们的最小值或最大值时 `Z=0`，因此根被夹在相应常值的 `F^{-1}` 之间。`F` 为严格递增奇函数；当 `rho,kappa>=0` 时，`F^{-1}(a)` 位于 `a` 与 0 之间。于是

\[
y\in[\min(0,v_-,v_+),\max(0,v_-,v_+)].
\]

这是定义于六个原词和投影系数的实数参考根的粗界，无须计算 mean、Z、tanh 或 cubic 根。它不夹住原 floating-point 求根程序的返回，除非另给该程序误差界。

## 4. 费用位置与两个不同的定义域门

保持原费用记录：

\[
P=1/2000,\quad
e=1297036692682703/288230376151711744,
\]
\[
r=1297036692682703/144115188075855872,\quad
extra=3458764513820541/2305843009213693952.
\]

`e,r` 是旧程序实际 `9*PRICE`、`18*PRICE` 保存 F64 费用的精确有理解释，不能替换为 `9P,18P`。新增名义资源单位 `P` 则明确是有理 `1/2000`。两行固定可见词数为 `V=16459,16455`，令

\[
B=1/1024+V/2^{24}+extra.
\]

审核全部 16 个静态组合费用以及 baseline/shared 两臂的一致性：

\[
static_m=6P+e+B+\operatorname{popcount}(m)P,
\quad terminal=e+P,
\]
\[
current=r,\quad dynamic=11P+B,\quad critic=P.
\]

原孩子已经是 terminal fee 后的字，故不能再次从孩子减 `e+P`。原 C0 根外再减

\[
c=current+dynamic+critic=r+12P+B.
\]

这得到每个 continuation 的行级（含 critic）参考区间。Stop 固定为实际共同前缀 mask15，使用来源评分合同 `G in [0,1]`，而不读取某个实际 G，得到

\[
Stop\in[-static_{15}-P,\ 1-static_{15}-P].
\]

critic 在原 `_ce` 之后扣除；为形成统一行级动作区间，利用固定权重 CE 的现金平移性把**同一个** critic 代数上分配到各动作。它从未移入 C0，也没有打折。

### 单层门

在理想实数 terminal 输入 `G-terminal` 下，粗界给 continuation 下界不小于

\[
-(e+r+13P+B).
\]

协议保留并验证 `e+r+13P+B<=7/20`。它是原费用的单层门。对于实际已保存的 F64 孩子，本审核不用“理想输入等于原浮点图”的假设，而另以第 3 节的原词界直接验证每一个固定 postfee 区间在 I 内。

### 不能隐藏的多步保守门

如果以后每层任意孩子都在 I，且每个未来节点均有共同全盒单调性、`rho>=1/20,kappa>=0`，则

\[
F^{-1}(-7/20)\ge-\frac{7/20}{21/20}=-1/3.
\]

所以仅凭源码统一系数下界保证后置成本后仍不低于 `-7/20` 的充分条件是 `c<=1/60`。它比上述单层门严格。审核无论真假都保存该成本门的完整有理 margin；**false 不是需要放宽的错误，也不被总审核 passed 掩盖**。总审核 passed 只指固定输入与协议检查完成。

可选的更精细诊断仅对当前投影系数：检查

\[
F(-7/20+c)\le-7/20.
\]

这只做一次有理多项式代入，既不算真实 C0 objective，也不求根。在当前固定 law/系数的全盒单调成立且成本非负时，它是当前固定算子的下界保持门。即使 16 份都通过，也不推出所有未来状态/系数的共同不变集。

## 5. 四个原始 raw-log 行质量偏移

每行 `routing_log_words` 必须是原公开 word descriptor：dtype `<f8`、shape `[5]`、40 字节，完整 `data_hex` 与 SHA 一致。保留原 40 字节后，按小端拆出五个原 F64 log 词。仅对这四个固定 tuple 调用已冻结的 `action_ce_intervals.logsumexp_enclosure`，恰四次；其内部采用既有 N=64、192-bit 向外包络，源码逐字继承。没有新增 exp/log 实现或 Qhat 推断。

若 `L=log(sum exp(ell_a))` 的严格区间是 `[Llo,Lhi]`，则

\[
b=L/4\in[b_{lo},b_{hi}].
\]

以这组 raw log 精确规范化后的概率作行级 CE，单调性与常值保持给出所有五个动作区间的共同包围 `[lo,hi]`。未归一 raw CE 满足

\[
C_{raw}=C_{normalized}-b,
\qquad C_{raw}\in[lo-b_{hi},\ hi-b_{lo}].
\]

`b` 是有符号偏移。不能假设非负，不能只减上端，也不能把 raw 区间裁回 I。本审核保留 `raw_domain_inside_nominal_box` 的实际布尔诊断，但不以它改变区间。

四次 logsumexp 的完整 request、原 log bytes 和完整 return 先写入并 fsync/readback，之后才检查返回。归一化概率或 posterior 不会从另一个保存的机器数组补造。

## 6. 未闭合范围

来源 `_context` 使用 `np.full((1,n),-np.log(n),dtype='<f8')`，其质量同样可能不是实数 1。本地 RESULT 没有该实际 context log 词；审核输出 `context_log_word=null`、`global_context_domain_certified=false`，不以 `-ln 2` 或本机重新算词补位。

本片不证明实际 Qhat 误差、critic 全域覆盖、policy regret、共享网络优化、生成硬质量改善或整张 IEEE 图误差。结果定义于原六词、公开系数投影、原费用与原路由词的实数参考模型。前述区间能给后续多层组合器提供**局部定义域与有符号 mass 输入**，不能替代它所需的 epsilon、后继误差或完整 context 原件。

## 7. 执行与失败保全

固定一轮：2 个费用行、16 个 native 词记录、4 个行域、4 次严格 logsumexp。细分字段核验不是独立科学实验。新模型、native、目标文件、tanh/cubic 求解与样本采集全部为零。

继承已审 `run_once.py` 原字：child wall 55 秒、CPU soft/hard 40/45 秒、AS 512 MiB。输出 create-only，单文件 8 MiB、子审核器输出合计 32 MiB；外层控制文件/ZIP 单列。外层归档和全成员读回发生在 child 之外，其时间不是 child 的 55 秒。完整首错与已完成前缀保留，不自动重试，不更改原位数、费用或门槛。

原 JSON 可能包含本来就已发表的质量字段；完整原件的字节保全不算新 target source 访问。本审核不取这些字段参与任何数值结论。`Qhat_or_action_value_consumptions=0` 指语义消费数，绝不把完整 JSON 的物理字节读取伪称为未读取该文件。
