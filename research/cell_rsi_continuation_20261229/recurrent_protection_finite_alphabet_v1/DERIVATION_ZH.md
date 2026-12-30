# 有限输入字母表下的共同可达空间与循环读出保护

本工作扩展固定输入的 `recurrent_protection_v1`，不改其冻结源码、协议、历史结果或云请求。这里证明有限维仿射系统的精确实数结论，提供可执行的有理数参考及独立短词核对，并指出将旧矩阵指数参考视为所有参数下的严格源码等价所需的范围修正。实际 Torch 多输入模型对照是后续步骤，未由本轮有理数测试替代。

## 1. 对应的实际模型与范围

固定来源：`7fe83f1b372419ed3cf69f3e33bc6d4a9599c06c` 的 `tools/hcsn/direct_stem_20261227/upstream/model.py`。SHA256 为 `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`，Git blob 为 `36f6c71d0b01cfab16bb28f2d6e22041587444cd`。完整只读原件、配置与已有独立标量参考保存于 `upstream_snapshot/`，原路径及身份列于 `UPSTREAM_SOURCE_IDENTITY.json`。

固定源码链接：[model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7fe83f1b372419ed3cf69f3e33bc6d4a9599c06c/tools/hcsn/direct_stem_20261227/upstream/model.py)、[config.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7fe83f1b372419ed3cf69f3e33bc6d4a9599c06c/tools/hcsn/direct_stem_20261227/upstream/config.py)、[qualification_reference.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7fe83f1b372419ed3cf69f3e33bc6d4a9599c06c/tools/hcsn/direct_stem_20261227/qualification_reference.py)。

只考虑一个 `HCSNBlock`、冻结输入投影或 embedding、冻结 drive/time/gate/out 和配置、声明的有限输入字母表 U、固定完整初态，以及下游线性 head 的编辑。每个符号 u 对应固定嵌入 x_u；RMS 归一化、drive/time/gate 前激活因此只由 u 决定。本层速率不依赖上一时刻 boundary/readiness。

若有第二层，第二层输入会随第一层状态变化，不能继续把每个原始符号解释成同一个全局仿射矩阵。这里也不覆盖修改 input projection、embedding、drive/time/gate/out、输入策略依赖新旧 head 的闭环、未声明符号、raw-theta HX、随机采样状态或生产 HIA 安装。保护是在同一个外生输入词上比较两个 head；不是证明两个不同策略产生相同未来词。

## 2. 必须使用更新后的输出索引

设宽度 d，完整增广状态和 head 特征维度分别为 N=2d+1 与 p=d+1：

\[
s_t=(b_t,a_t,1)^\mathsf T,\qquad z_t=(h_t,1)^\mathsf T.
\]

从实际 `affine_coefficients` 的 db/g/rb/da/ra 组装每个符号的矩阵：

\[
A_u=\begin{bmatrix}
\operatorname{diag}(db_u)&\operatorname{diag}(g_u)&rb_u\\
0&\operatorname{diag}(da_u)&ra_u\\
0&0&1
\end{bmatrix}.
\]

令 gate 向量为 q_u、残差尺度为 gamma，定义

\[
M_u=6\gamma W_o\operatorname{diag}(q_u),\qquad
k_u=x_u+\gamma b_o-\frac38M_u\mathbf1,
\qquad
C_u=\begin{bmatrix}M_u&0&k_u\\0&0&1\end{bmatrix}.
\]

这来自 `HCSNBlock.forward` 中先 `renewal_scan` 得到本 token 的 b，再计算 boundary、gate、out、残差；`HCSNStem.forward` 随后对 hidden 使用线性 head。因此对词 w=(u_1,...,u_t)：

\[
s_t=A_{u_t}\cdots A_{u_1}s_0,\quad
z_t=C_{u_t}A_{u_t}\cdots A_{u_1}s_0.
\]

初态 s_0 位于第一 token 之前。记 B_u=C_u A_u，B_u 作用于前缀结束时的状态。head 差值为 Delta D=[Delta W,Delta b]，输出差值是 Delta D z_t。head 不回写快态，所以本范围内新旧 s_t 相同。若实际 head 没有 bias，必须把截距编辑固定为零，并使用后述掩码容量公式。

## 3. 最小共同不变可达空间

对空词定义 A_empty=I，并令

\[
V=\operatorname{span}\{A_w s_0:w\in U^*\}.
\]

这是包含 s_0 的最小共同不变线性空间。证明如下：每个 A_u 将可达向量 A_w s_0 送到 A_u A_w s_0，因此 A_u V 包含于 V；反过来，任何包含 s_0 且对所有 A_u 不变的空间按词长归纳包含全部可达向量，也包含 V。

构造 V_0=span{s_0}、V_{j+1}=V_j+sum_u A_u V_j。若任一步 V_{j+1}=V_j，则已经共同不变，后续不会再增长。由于 s_0 最后一维为 1，初始维数为 1，每次严格增长至少一维，至多 N-1 次严格增维。因此长度至多 N-1 的词已足以张成 V；不需要枚举无限词，也不需要假定各矩阵交换。

参考实现使用独立向量队列：仅保存真正可达、精确线性独立的原向量及其见证词；每个保存向量只扩展一次。至多接受 N 个向量、计算 |U|N 个状态转移像。行消元使用 Fraction 精确判零，有独立的尺寸和有理数位数预算；超过预算时拒绝，不把截断当成闭包。

## 4. 任意词保护的必要充分条件与容量

取 V 的任意基 Q=[v_1,...,v_r]，构造特征列矩阵

\[
F=[B_u Q]_{u\in U}=[C_u A_u Q]_{u\in U}.
\]

**定理。** 对上述固定实数矩阵族、初态和下游 head，所有非空有限输入词、所有 token 位置的新旧 head 输出相同，当且仅当

\[
\Delta D F=0.
\]

充分性：任意前缀的状态均在 V，追加符号 u 后的特征属于 B_u V，所以被 Delta D 消去。必要性：若任意词输出相同，则对每个 u，Delta D B_u 消去所有可达前缀状态；由线性性，它消去这些向量张成的 V，故消去 F。一个无限词的每个有限位置也是有限前缀，所以同一精确实数结论覆盖无限词的每个位置；这里没有浮点误差结论。

每个独立 head 输出行的可编辑维数为 p-rank(F)。rank(F)=p 时只能作零编辑。某个目标特征 z_* 能得到非零读出变化，当且仅当 z_* 不属于 im(F)；若目标本身来自受保护的 U*，要求非零变化与保护条件直接冲突。若一行编辑的转置参数化为 M theta，可用参数维数为 k-rank(F^T M)，其中 M 有 k 列且假定参数化独立；有冗余参数时必须另计实际编辑像的维数。

实际 HCSN 的理想实数 A_u 为上三角且 db、da 严格正，所以可逆。有限维不变性与可逆性给出 A_u V=V，因而可以推导 span_u C_u A_u V=span_u C_u V。然而实现仍保留正确 B_u 索引；不能把这一简化推广到可能含 reset 的奇异仿射系统。浮点下溢也不能用理想实数可逆性自动排除。

一个有用的条件推论：若 V=R^N、gamma>0、gate 分量严格正，则

\[
\operatorname{rank}(F)=1+\dim\left(\operatorname{im}(W_o)
+\operatorname{span}\{x_u-x_{u_0}:u\in U\}\right).
\]

理由是每个 M_u 的像与 W_o 相同，且 k_u 的 gate 相关项落在该像中。于是 full-rank out 会耗尽 head 容量；即使 out 低秩，输入残差的方向也可能补齐全部特征空间。此推论有明确的 V 满空间前提，本轮没有把数值满秩当成实际 HCSN 全参数域的精确结论。

## 5. 精确有理数反例和正例

### 5.1 分别保护恒定输入仍会漏掉混合词

取 s_0=(0,0,1)^T，两个转移及共享特征为

\[
A_a=\begin{bmatrix}1/2&0&1/2\\0&1/2&0\\0&0&1\end{bmatrix},\quad
A_b=\begin{bmatrix}1/2&0&0\\1/4&1/2&0\\0&0&1\end{bmatrix},\quad
C=\begin{bmatrix}0&1&0\\0&0&1\end{bmatrix}.
\]

两个快态块的无穷范数分别为 1/2、3/4；区域 0<=x<=1、0<=y<=1/2 对两者不变。反例不依赖不稳定或无界状态。

每个恒定词 a^t 或 b^t 的特征均为 (0,1)。非零 head 编辑 Delta d=(1,0) 因而对两个恒定输入的所有时刻都保持输出。但词 ab 的状态为 (1/4,1/8,1)，特征为 (1/8,1)，读出严格偏移 1/8。共同可达空间维数为 3，特征秩为 2，因此该编辑被共同门拒绝。此例是通用有理数仿射见证，没有声称这些矩阵满足 HCSN 参数约束。

### 5.2 共同不变空间仍可留下有用编辑

`common_invariant_positive` 的所有可达状态满足 y=2x；两个不同 C_u 都保留这个特征关系。共同可达空间与特征空间均为二维，而增广特征有三维。Delta d=(1/16,-1/32,0) 非零且严格消去所有受保护特征；对声明范围外的 z_*=(0,1,1)，变化为 -1/32。这只说明几何上存在可编辑方向，不是任务质量改进。

### 5.3 两个范围错误的独立见证

奇异 reset A=diag(0,1)、C=I、s_0=(1,1) 的所有更新后特征都是 (0,1)；Delta d=(1,0) 应被接受。错误使用 C V 会包含未观察的初态并误拒绝。另一例保持 A 相同、改变符号对应的 C，证明不能只保存一个共享输出映射。

再将混合反例的非恒定特征缩小 2^-60。共同特征的精确秩仍为 2，但 NumPy 默认容差数值秩为 1；混合词偏移为严格非零的 2^-63。它虽远小于 2e-5，仍不满足严格全词保护。这明确区分容差验收与精确判零。

## 6. 本轮独立核对与实际模型的下一步

核心精确消元与 Fraction 轨迹之外，测试使用独立 NumPy 矩阵乘法和 SciPy null_space 比较。对两个主例枚举二字母长度 1..6 的全部词，共 252 个独立起始词、1,284 个 token 转移；不是把短词枚举当成无限词证明。有限闭包定理负责无界词长，有理数程序负责这些明确矩阵的数据验收，独立浮点核对负责发现实现错误。Fraction 算法不把 exp/sigmoid 等超越数运算精确化，当前可执行入口只接收明确提供的有理数系统，未实现实际 HCSN 全参数域的精确秩判定。

后续实际模型对照必须从原 `affine_coefficients` 返回的真实系数组装 A_u，而非无条件以 exp(G_u) 替代；必须实际调用单层 HCSNStem、使用相同完整 b/readiness 初态和外生词，并同时核对状态、hidden、旧新 head。需要绑定输入投影、每个符号、所有体参数、head 旧版本及存储后候选；实际工程 owner 安装、回滚和任务结果不在本参考内。

参考接口的结论也必须绑定实际数据。首次 15 项版本遗漏了可直接构造 dataclass 的边界：伪造同 identity 的零特征空间会错误接受混合词编辑。该源码与结果已原样归档；修订 2 的所有公开求值入口重新规范化并核对系统数据、形状与身份，`assess_head_delta` 自行重算共同空间，不信任调用方的 basis、rank 或 feature_columns。新增反例回归单独保存旧源失败和修后通过，旧 15 项结果不为新源背书。此收口保证参考报告与其运算数据一致，仍不把它变成生产授权边界。

一个可供下一阶段证伪的实际 d=2 候选已列于协议：U={(0,0),(3/4,3/4)}、rms_eps=7/16、两行 drive=(1/2,1/2)，time 两行为 (-1/2,-1/2)、(1/2,1/2)，bias=(3/4,-3/4)，gate=1/2、out=I，初态取第一个输入的两通道相同平衡态。两个恒定输入保持通道相等，而切换后的不同 duration 可能暴露差异。该候选尚未执行，不能计入本轮实际 HCSN 成果。

四个算术层次必须分开：理想连续 ODE；按照源码分支及常量作实数提升的仿射图；将已算出的 F64 系数当成精确二进制有理数的递推；逐操作舍入的真实 Torch 浮点执行。只有为各层独立建立所需界限后才能互相迁移结论。数值 rank、短词重放或两条浮点路径相近，都不证明实际浮点系统的无限时严格保护。

## 7. 对冻结 v1 的适用范围修正

原 v1 用 exp(G) 构造理想更新矩阵，并对原 Torch 模型作有限容差核对。这是有效的有限数值对照设计；但 `affine_coefficients` 在 |gap|<1e-4 时使用近似多项式，不能一般地把 exp(G) 与源码实数图说成严格同一矩阵。

固定输入的 Cayley-Hamilton 结论本身仍对任意固定 A 成立。修正的是“由哪个 A 代表被保护过程”：exp(G) 对应理想 ODE；若要绑定源码实数图，则要用真实分支的 db/g/rb/da/ra。原协议结果只按原协议、原冻结源码报告，不能覆盖历史，也不能由有限通过补成全参数严格等价。具体误差公式、阈值内外的真实可实现参数与数值对照见 `NEAR_INTEGRAL_SCOPE_ZH.md`。
