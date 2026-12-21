# Pocket4：原四行 W1 与 W3 联合允许集的零拟合上界

## 审阅状态与新增价值

这是执行前审阅稿。已完成工作只有原字节复制、来源核查、源码静态解析和数学静审；`joint_upper_bound.py` 尚未执行，本文没有新数值结果。

原 R7 的 192 个保存 W3 上界已独立核验：固定原捕获 H、固定其他层、相同名义 parent 球时，31 个原错误训练行全部不能修复，唯一未排除的 row 7 原本正确。因此取消 pairwise SVD，没有重新求解已被更大允许集排除的问题。独立核验提交为 `d02476ce7671783849a7e57464abe9c14af0da1c`，路径 `research/hepta-wsp-pocket-original-w3-upper-bounds-verified-20261221-0b80-r1`。

现在回答一个范围更大的问题：保留原编码器与输入，允许原 `scorer.1` 的四个输出行和 `scorer.3` 联合改变，原层预算和总预算是否仍足以排除旧错误行？这是理想允许集的上界，不生成候选，不训练，也不是新的泛化检验。

## 1. 历史排重与源码身份

已检索完整 PhaseA 恢复清单的 1,322 个成员、原 R7 `candidate_plan.py`、`readout_math.py`、worker 清单及既有实际检查点研究报告。该材料已有 PRICE 上界针对固定 H 的 W3；candidate plan 也是固定 W1/H 的 W3 构造。未在这些已核材料中找到本次四行 W1 与 W3 联合 PRICE 分类上界。这个结论限于明确的检索范围。

另有已完成的 ACT 上游统计盒条件界（`hepta-runtime` 提交 `fa2dc968f20d7f61c3348c43838f57ee9bef66cf`），研究 PRICE 统计量变化后 ACT 概率能否达到 5/6，涉及 ACT 第一层尾列、ACT 末层和尚未统一关闭的浮点 anchor 条件；本次不重复它。已有较大 W1 理想重构的范数代价、联合 ACT0 补偿推导也不同于本次原四行、原预算下的 PRICE 间隔上界。

| 来源 | SHA-256 | 用途 |
|---|---|---|
| 原三层 snapshot manifest | `1616fd793dd7328364d0c854152231712320af3f6299ee05389c7f5a0913d8ac` | 实际 F32 parent norm anchor、bias、身份 |
| 原 72 行 capture manifest | `275be5f17c125871fbc7cc319722336d00d0a53db55f8f86a9a0f92796284180` | 仅原 PRICE32 的 X、H、logits |
| 原 R7 worker manifest | `a849f3fd7384e5d9880592a37f295391f0081356f77ae462e38a805d6d08926f` | current 有效矩阵、原预算 |
| `model.py` | `64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d` | 四行 mask、rank、未合并执行、norm_report |
| `resident_model.py` | `5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb` | 三层总范数、固定 current ACT |
| `common.py` | `09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f` | LayerNorm→Linear→GELU→Linear、共享 W3 |

原 `scorer1_input` 已是 LayerNorm 输出；不重新执行 LayerNorm、encoder 或 Transformer head。`scorer3_input` 是原 ROCm 捕获的 GELU 输出。不使用后来 FAILED 552 重放的 H。

实际结构是七个选项共用 `scorer.3` 的 `1×768` 行，不是七个独立读出。`scorer.1` 只允许输出行 S={0,1,2,3} 改变，bias 固定。源码 `base(x).index_add(..., B(Ax))` 只修改四通道；程序将核对原 current 和 parent 的 W1 在 S 外逐字相同。

原 common.py 返回 scorer 的 raw logits；共享 W3 bias 在两类间隔中相消。另从 Pocket4 正在使用的 venv 只读解析了 `torch/nn/modules/activation.py`（62,117 字节，SHA `116c0ef075470a794cccefd74f8b38af4fd8d93be3b6861bc11f28c4151c439a`），GELU 的默认 approximate 参数是 `none`，forward 传给 `F.gelu`。静态出处保存在 `STATIC_TORCH_GELU_PROVENANCE.json`，没有导入 Torch 或调用 forward；这确认理想函数选择，不说明其实际 kernel 没有舍入误差。

## 2. 要包围的族

用原 F32 norm anchor 的精确二进制有理值定义 A_p、w_p、ACT_p。A_c、w_c、ACT_c 是原 R7 保存的 current 有效 F32 字。它们不是保存 F64 近似，也不以理想 BA 乘积替代实际字。

对于原固定输入 x 和捕获 H，定义部分求值的理想函数：

\[
\widetilde h_i(A,x)=
\begin{cases}g(A_i x+b_i),&i\in S,\\H_i(x),&i\notin S,\end{cases}
\qquad g(z)=z\Phi(z).
\]

S 外是原捕获常数，S 内是理想实数 linear/GELU。A_p 的 anchor 也按此定义，不能用原 current 捕获 H 替代它。

只允许 A=A_p+D，D 的非零行在 S 内；w=w_p+e。放松 factor 参数化，允许任意这样的有效 D、e。原 rank-2 adapter 相对 parent 的差分不必还是 rank 2，本次不错误添加该约束；四行自由矩阵用于上界。W3 是单行，rank-1 不额外降低有效行自由度。ACT 参数固定 current；原 40 行保护条件不加入上界，正上界不能推出保护条件可满足。

原 R7 名义实数预算为每层相对范数 1/200、总相对范数 1/400。定义

\[
r_1^2=\|A_p\|_F^2/40000,\quad r_3^2=\|w_p\|_2^2/40000,
\]

\[
G=(\|A_p\|_F^2+\|w_p\|_2^2+\|ACT_p\|_F^2)/160000-\|ACT_c-ACT_p\|_F^2.
\]

令 d1=||D||F、t=||e||2，约束为 d1≤r1、t≤r3、d1²+t²≤G。三层完整 norm、current 差分与原记录重新绑定核对。预算中心一直是 parent，不能用 0.005 减去 current norm 当剩余半径。

**这不是对浮点 norm_report 所有准入点的完整外包围。** 原代码使用浮点字面量 0.005、0.0025、F64 reduction 和浮点开根号。名义实数球与实际准入计算的差别单独保留。本次没有放宽生产预算，也不将理想结论扩展到任意 F32 factor 实现。

## 3. 联合间隔上界

对真类 y 与竞争类 j，定义

\[
d_p=\widetilde h(A_p,x_y)-\widetilde h(A_p,x_j),\quad
C_{yj}=\max\{\|x_y+x_j\|_2,\|x_y-x_j\|_2\},\quad a=\|w_p[S]\|_2.
\]

任意行向量 v 满足

\[
|vx_y|+|vx_j|=\max\{|v(x_y+x_j)|,|v(x_y-x_j)|\}\le C_{yj}\|v\|_2.
\]

取 GELU 全局 Lipschitz 上界 L=113/100，逐行应用并取二范数：

\[
\|[\widetilde h(A,x_y)-\widetilde h(A,x_j)]-d_p\|_2\le LC_{yj}d_1.
\]

变化只在 S 内，且 ||w[S]||≤a+t，因此

\[
\boxed{w^T[\widetilde h(A,x_y)-\widetilde h(A,x_j)]
\le w_p^Td_p+t\|d_p\|_2+LC_{yj}(a+t)d_1.}
\]

该式保留 W1/W3 交叉项。程序用有理区间包围 parent 的四通道，得到 M≥w_p^Td_p、D≥||d_p||、C≥C_yj 及 a 的向上界。比较使用 Fraction/整数，display_float 仅供阅读。

### 固定 64 段

可行 t 在 [0,min(r3,sqrt(G))]。用 128 位二进制小数向上根 R 包围右端，将 [0,R] 等分为 64 段 [lo,hi]。lo²>min(r3²,G) 的段无可行点，显式跳过。

其余段取 d1_max=sqrt(min(r1²,G−lo²)) 的向上根，并计算

\[
U_k=M+hi\,D+LC(a+hi)d_{1,\max},\qquad U=\max_k U_k.
\]

系数非负，t≤hi、d1²≤G−lo² 保证外包围。没有自适应加密、改阈值或权重优化。某竞争类 U<0 排除该行在此理想族中 top1 正确；U=0 且 j<y 时，原最小索引 argmax 规则也排除。其他情况记 unresolved，不声称共同约束可行、模型收益或 ACT 保护。

## 4. L=1.13 的严格依据

GELU 定义来自 Hendrycks 与 Gimpel 原论文 <https://arxiv.org/abs/1606.08415v5>：g(x)=x Phi(x)。以下是基本微积分上界，不主张新算法。

\[
g'=\Phi+x\phi,\quad g''=(2-x^2)\phi,\quad g'(-x)=1-g'(x).
\]

最大导数在 sqrt(2)。令 R=Q/phi，

\[
\ell(x)=\frac{x^5+14x^3+33x}{x^6+15x^4+45x^2+15}.
\]

多项式恒等式为

\[
1+\ell'-x\ell=720/(x^6+15x^4+45x^2+15)^2>0.
\]

R'=xR−1。将 R−ell 乘以 exp(−x²/2) 后求导，使用无穷远边界 0，得到 R>ell（x≥0）。ell(sqrt(2))=65 sqrt(2)/173，因此

\[
\max g'<1+108/(173e\sqrt\pi)<1.13.
\]

最后一步用 e>1957/720、pi>157/50 后平方交叉相乘，以纯整数核对；对称关系控制负导数绝对值。程序保留多项式系数恒等式和有理常数检查。

## 5. 四通道 anchor 包围

不调用 math.erf、Torch GELU 或 NumPy。preactivation 是原 F32 字精确解码后的点积，bias 固定。

1. Machin 恒等式 pi=16 atan(1/5)−4 atan(1/239)，每个 atan 固定 32 项交错级数及下一项，得到 pi 区间；用向内/向外根包围 1/sqrt(2pi)。
2. |z|<4 时，q=floor(|z|·2^12)/2^12。exp(−u) 的 Taylor 余项保证 32 次偶多项式在上、33 次奇多项式在下；逐项积分包围 integral_0^q exp(−t²/2)dt 和 g(q)。g(−q)=g(q)−q 处理负点，再加减 L·||z|−q|。端点向外舍入到 128 位二进制小数。
3. z≥4 时 g(z)∈[z−1/4096,z]；z≤−4 时 g(z)∈[−1/4096,0]。使用 zQ(z)≤phi(z)、phi(4)<1/4096；后者由 e>8/3、sqrt(2pi)>12/5 做有理核对。

只缓存固定输入用到的网格点，是确定计算的复用，不是候选选择。32×7×4×2=1,792 个 parent/current 解析 neuron 区间明确计入新成本，包含 1,376,256 个 preactivation 标量乘积；不能把零模型 runtime 写成零计算。

## 6. 当前点误差与运行时边界

程序同时包围 current 四通道理想 hidden 与原捕获 hidden 的差，以及原 unmerged PRICE margin 与 w_c 在原 H 上精确 merged margin 的差。这些是固定 current 的点态诊断，不是未来任意 A/B factor 的统一误差界。

若未来候选四通道“实际 hidden 差分减理想差分”的范数≤eta，PRICE 未合并执行相对有效 w 的 margin 误差≤sigma，且其他固定图条件成立，则

\[
\text{actual margin}\le U+(a+r_3)\eta+\sigma.
\]

对 U<0 报告条件余量 (a+r3)eta+sigma<−U。两个 allowance 输出只是该不等式与坐标轴的截距，没有将 eta/sigma 擅设为零，也没有建立全体生产 F32 候选的统一误差界。

原 A/B 未合并乘法舍入依赖因子尺度，有效矩阵球不能控制任意重参数化的中间值。外 S 固定缓存、admission rounding、F32 linear/GELU、因子乘法误差分别保留。原 552 父子尾部共 1,104 次计算的 CPU/NOOP FAILED 和 15 步设备打开探针记录不变，本事件不反填旧运行时记录。

## 7. 一次执行与判读

根审阅源码/协议后，状态改为 FROZEN_APPROVED_ONCE 才单次执行。拟在 Pocket4 原私有输入上用 `/usr/bin/python3 -S`、nice 15、单 CPU affinity、CPUQuota 100%、512 MiB、CPU 60 秒、wall 90 秒、监督超时 120 秒、单输出文件 8 MiB、64 fd。0 Torch/NumPy、0 encoder、0 模型 runtime、0 fit、0 SVD、0 参数写回。

输入为原 PRICE32，53 个内容文件共 6,496,285 字节，另有 7,248 字节 manifest。字节复制 preparation wall 1.413450953 秒，0 neuron 计算。没有重跑 480 历史输入或新世界。

保存 192 个 pair 上界、分段最大项索引、1,792 个 anchor 区间、逐行状态、当前点误差、输入/源 hash、完整日志和资源计数。任何来源、算术或资源失败保留，不自动重跑、不加预算、不改 mask/阈值/分段。正界不自动触发训练。

内部 CPU/wall 计时明确截至输入核验与分析完成、输出序列化之前；外层 durable process 回执另外保存，不把内部计时冒充完整传输、归档或审阅成本。

即使排除全部原错误行，也只解释明确参数族和名义预算下的能力边界；不证明所有上游不可修，不证明交易收益，不是未见数据结果。

## 8. 独立数学静审

`/root/hia_runtime_audit` 已只读审阅联合不等式、分段和 L=1.13，未跑模型/优化。其确认推导成立，要求固定 bias、只改 S、d_p 来自同一混合理想族、显式跳过空段、全部根/范数向外包围、正界仅表未排除。这些已进入本稿和源码。静审不代替正式程序唯一一次输入与算术核验。
