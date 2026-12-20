# 有界 direct-affine → HMCELL3 导出资格：identity 版本

## 状态与固定范围

这是新隔离候选，先供审阅；冻结源码、协议和输入后才执行检查。未运行、未训练、未读取确认标签，也未修改原始结果、旧 native 文件、生产 manifest、ordinary owner 或 issuer。

只接受固定 `semantic.py` 中 `type(head) is LocalHead` 且 `second is None` 的直接仿射头。`first` 为 n×b、`bias` 为 b；1≤n≤512、1≤b≤32。低秩头明确拒绝，不将一次浮点矩阵乘积冒充其原始精确目标。源类来自研究冻结 `423817d64e5f07251c0dc9d9bf4f0b75506e46af`，SHA 记录在协议。

输入、系数、bias 和正 radii 都是有限 binary64；它们的**精确有理数解释**构成数学目标。实现用 `Fraction.from_float`，不会把 decimal 打印值当源数，也不使用浮点除法或 Python ties-to-even `round` 实现关键量化。输入仅接受 float / numpy.float64，float32、整数隐式转换及非有限数拒绝。

## 构造与完整误差界

设 Q=4096，原始目标为
\[
z_k(x)=\beta_k+\sum_{i=1}^n x_i A_{ik},\qquad |x_i|\le R_i,\quad R_i>0.
\]

所有式子中的 binary64 值按上述精确有理数解释。定义
\(\operatorname{rnd}_+(t)=\lfloor t+1/2\rfloor\)，包括负半整数向正无穷取整。

导出 h=n，隐藏层 \(W=QI_n,\ B=0\)，输出层为
\[
V_{ik}=\operatorname{rnd}_+(QR_iA_{ik}),\qquad
C_k=\operatorname{rnd}_+(Q\beta_k).
\]

任何量化结果不在 [-32768,32767] 就拒绝；不执行饱和。适配器先检查域，再计算
\[
F_i=\operatorname{rnd}_+(Qx_i/R_i),\qquad q24_i=QF_i.
\]

因此 \(F_i\in[-Q,Q]\)，\(q24_i\in[-Q^2,Q^2]\)。既有 Q24→Q12 转换为
\(\lfloor(q24_i+Q/2)/Q\rfloor=F_i\)，不会再次丢失信息。这里是先精确归一化舍入，再构造 Q24；不能先独立量化 x 到 Q24 后声称同一恒等式。

**隐藏层恒等式。** 对角 dot 精确给 QF_i。加零 bias 后，既有舍入给 \(\lfloor(QF_i+Q/2)/Q\rfloor=F_i\)。由于 F_i 已在 [-Q,Q]，hard-tanh clip 不改变它，故原生 H_i=F_i。隐藏层无新增舍入或截断误差。

原生 raw 整数 logit 为 \(L_k=QC_k+\sum_iF_iV_{ik}\)，表示
\[
z_{q,k}=C_k/Q+\sum_i(F_i/Q)(V_{ik}/Q).
\]

令 \(u_i=x_i/R_i,\ a_{ik}=R_iA_{ik},\ v_{ik}=V_{ik}/Q\)，则
\[
z_k-z_{q,k}=(\beta_k-C_k/Q)+
\sum_i u_i(a_{ik}-v_{ik})+
\sum_i(u_i-F_i/Q)v_{ik}.
\]

由 \(|u_i|\le1,\ |u_i-F_i/Q|\le1/(2Q)\)，逐输出得到统一界
\[
|z_k-z_{q,k}|\le E_k=
|\beta_k-C_k/Q|+
\sum_i|R_iA_{ik}-V_{ik}/Q|+
\sum_i |V_{ik}|/(2Q^2).
\]

这三项已分别覆盖 bias 量化、输出系数量化和归一化输入舍入，是该有界仿射目标到实际 native raw logit 的完整端到端界。**不能再叠加一般 HMCELL3 norm 公式的隐藏舍入项**；对当前结构 H=F 已精确，不应重复计算同一步误差。一般 norm 界与本界可分别服务其各自声明的参考目标与结构。

精确有理数实现自身没有机器浮点误差项。对原 NumPy/BLAS `head.predict` 的实际结果，额外舍入不能自动记为零；检查仅保存每个固定输入上的实际差值，不提供普遍 machine bound。

若两端都使用同一个 [-8,8] owner clip，则 1-Lipschitz 性与共同值域给出 \(\min(E_k,16)\)。只裁剪原生端不能沿用此结论。本验证不计算标签损失、不声称原 raw NLL 保持，不保证符号/argmax 保持；这需要相应严格 margin。padding 与不同损失须另定共同目标。后续 paired gate 应先把每个 endpoint 的逐坐标 \(E_k\) 转成对应的损失界，再令 \(E_{\rm pair}=E_{\rm loss,source}+E_{\rm loss,candidate}\)；不混淆这两种记号。

## 工件、绑定与范围

工件是 24-byte `<8sHHHHII` 头：`HMCELL3\0`、version=1、n、h=n、b、Q、count，随后 little-endian signed int16 `[W;B;V;C]`。每层 bias 是最后一行。完整 parser 拒绝多余/缺失字节、错 count、非对角 identity 或非零 B，不只读取一个可信前缀。

工件本身不含 R。规范化 manifest 同时保存 source head digest、全部 binary64 hex 参数、radii、exact adapter profile、代码身份、原生库身份、artifact SHA 和误差分项。bundle digest 是 manifest 全字节的 SHA；调用者必须持有并传入预期 digest。恢复时重新构造 direct head，推导量化、全部误差字段和工件，再逐字节比较。

这些检查提供一致性和可复核重建，不认证调用者提供的 digest；不是生产签发、同 artifact custody 或 currentness 机制。Python 对象只应由导出/验证恢复入口取得；原生执行的无别名、稳定缓冲区和宿主持有完整 bundle 仍是使用前提。生产 manifest 尚未接入 radii/adapter，不能把裸 HMCELL3 用于未经适配的原始 features。

整数范围：\(|F|\le4096\)，identity dot 的非零和至多 \(Q^2=2^{24}\)；加半格也远小于已有内核上界。raw logit 的绝对值不超过 \((n+1)Q32768\le513\cdot2^{27}<2^{37}\)，在原生偏移和 signed64 范围内。这里 h≤512，不扩展既有 ABI 的 h≤1024 上限。

最大 n=512,b=32 时，W 524288B，V 32768B，完整工件 558168B，dot/clip 状态 4104B，logit 输出 256B。全部单缓冲区都在原资格 1MiB 上限内。

## 固定功能验证方案

协议中的 11 个案例、2139 个输入在首次执行前固定；正常完整运行计划调用每个既有原生 phase 2139 次，共 6417 次。这些是**计划数量，不是通过记录**。

六个合成小例覆盖零、identity、正负参数 ties 与 int16 端点、非二进制比例 radii、最小 subnormal radius、最小 normal radius 配最大 finite coefficient。四个 512×32 头的 V 依次覆盖全部 65536 个 int16 值；每个头采用固定正、负、交替、半格输入，实际执行三个共享库。检查实际整数 raw logit、H=F、零处 `>=0` 以及第 31 位的 bit 顺序。

另有一个真实学习后 direct 头：原全量 v2 档案第一个已封存 case 的 `initial-mem.npz`，即 post-warmup 的 11×2 头。选择依据已在 `original-weight-selection.json` 固定；不按本次结果选择。其 SHA 和原 `semantic.py` 只读副本写入协议。R 固定为全 1，测试全部 2048 个 ±1 角点，以及零和每轴 {-1,-1/2,+1/2,+1} 的 45 个点。原任务 Gaussian/Laplace 的支持无界；这个数值资格**不证明已经覆盖或接管原任务分布**。

每个案例保留原权重 digest、完整 artifact、manifest、每行输入/适配/整数原生结果/精确有理参照/实际 BLAS 结果、界与误差、SHA 和实际成本。检查器从磁盘重新读取 artifact/manifest，必须经 `load_bundle` 重推导验证后再执行原生调用；这次同一进程内的恢复不能称为独立冷进程恢复。它还须拒绝 artifact、radii、数学字段或外部 binding 的不一致。

固定负控包括低秩头、形状超界、radii 零/负/非有限、系数和 bias 两侧溢出、域外/非有限/错形状输入、截断/附加/坏头工件、修改 radii、修改误差界以及错误预期身份。负控前后 native call 计数必须不变；不以再次执行补齐拒绝。

不重新编译或复制改写旧 native 库。`check.py` 复用已发布 `hia_gate_numeric_check.py` 的 pinned Native caller，校验原三源码与三共享库 SHA、canary 和状态约定。Q24 转换在本轮用精确主机整数实现；实际执行的是 dot/clip/logits 三 ABI，不声称已经部署 Rust Q24 Reader 或 ordinary 链。

## 成本与执行边界

源 direct head 每行有 nb 个不含 bias 的 dense 项；identity 方案为 \(n^2+nb\)，不能因为 W 稀疏就报告未实现的稀疏加速。另列输出 bias 的 b 次乘法，以及既有 two-ops 记账 \(2[n^2+(n+1)b]\)。实际适配 Fraction、导出、持久化、原生调用和验证墙钟/CPU分别记录，不把 MAC 当系统总成本或能耗。

11×2 示例不含 bias 的 dense 项从 22 变为 143；功能闭合不等于性能改进。h=b 的列分解属于另一候选，不进入这个 identity 版本。

运行前由根代理审阅并生成 `hepta.affine-export.freeze.v1` 清单：`files` 精确覆盖本目录四文件，`inputs` 精确覆盖协议四个输入文件。检查脚本验证这些 SHA、协议中的仓库依赖与旧 native pins，运行后再次核对。输出使用全新目录；失败保留，不更改协议或阈值后覆盖。当前先交付候选，冻结后才允许执行。

入口为 `check.py --repository ... --inputs ... --native-sources ... --libraries ... --freeze ... --output ...`。进程启动前将 `OPENBLAS_NUM_THREADS`、`OMP_NUM_THREADS`、`MKL_NUM_THREADS` 设为 `1`；脚本只核对，不在导入 NumPy 后修改这些变量。固定上限为 120 CPU 秒、768MiB 地址空间且禁止 core dump。计时与 NumPy/Python 版本留在实际结果中；预声明上限不是实测运行成本。
