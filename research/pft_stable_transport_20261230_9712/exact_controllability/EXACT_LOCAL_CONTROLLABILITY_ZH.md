# 固定捕获特征上的精确秩与局部 GELU 可达性

## 1. 结论与边界

对绑定的 42×768 捕获特征矩阵，本次以整数恒等式核实其**精确满行秩 42**。固定原始 `B1` 第一列，只编辑 `A1` 第一行的 42 个输入坐标，即形成物理秩至多为 1 的四行 body 更新。对两个明确区分的实数图，42 个样本的该方向导数均被严格包围在负半轴。因此 raw score Jacobian 的秩精确为 42，六个七候选组的相对 score Jacobian 秩精确为 36。

这是局部可达性结论。保守定量证明给出的 raw score 变化邻域半径仅约 `6.03e-13`，相应充分物理更新半径约 `8.12e-7`。它既没有证明历史标签大幅翻转可在原 1% 或 10% 预算内完成，也没有推翻已有必要半径排除，更没有恢复未知的完整权重场。原来的 12 个候选及其负结果不作修改。

本稿把此前“浮点秩为 42 / 36”的诊断推进为指定有限数据与指定实数图上的精确结论。使用的线性代数、交错级数、逆函数与压缩映射方法均为基础方法；不把这些基础方法声明为新的理论发明。

## 2. 数据、图与可复核范围

唯一数据输入为 `LAYA_GELU_INPUTS.private.npz`，SHA-256：

`e50855d23abb9c3e69af82bada9d10b4a902abe808794efdd8e2ad1f82a73592`

计算只读取既有数组，未调用模型、encoder 或 native forward。`H1` 和 `B1` 的每个值均验证可以由原 F32 数值精确表示。后续 `Fraction` 把所有已存浮点位型解释为精确二进制有理数；超越函数另以有理区间包围。

使用两个图，分别独立作结论：

| profile | 固定 head 与第一层 preactivation | 结论适用对象 |
|---|---|---|
| `f64_anchored_reference` | 输入 `head`、`z4` 的 F64 位型是精确常数 | 原先以 H3 为锚、加 GELU 差值的实数替代图 |
| `original_stored_real_block_at_captured_H1` | 用原 stored `base + B A` 精确合并 head；在固定捕获 H1 上用原 stored 线性系数精确重算 z | 指定捕获 H1 上原 stored 系数对应的实数 block |

第二图不重新证明捕获 H1 等于全模型实数 LayerNorm/encoder 输出，也不模拟 native 浮点运算。两个图不能不加说明地互换。下文全部更新均固定 H1、B1、head 与其它通道，不编辑 encoder。

## 3. 以整数乘积核实精确满行秩

令 H∈R^(42×768)。浮点 pivoted QR 只用于挑选 42 列，得到方阵 S；浮点 QR 的 rank 判断不进入证明。选出的列索引保存在私有回执中。

S 的元素均为 dyadic。对第 i 行取共同的正二次幂分母 D_ii，令 A=D S，得到整数方阵。分数消去产生整数矩阵 R 与非零整数 d。程序逐次检查消去除法余数为零，且在结束后重新对原始 A 检查每个整数元素：

\[
 A R=d I_{42},\qquad d\ne0.
\]

这个独立的最终乘积恒等式本身足以证明 A、S 可逆，无须信任浮点列选择或消去算法的中间状态。于是

\[
 S^{-1}=R D/d,\qquad \operatorname{rank}H=42.
\]

同时精确计算

\[
 \|S^{-1}\|_F^2
 =d^{-2}\sum_{i,j}(R_{ij}D_{jj})^2.
\]

对该有理数的平方根用整数平方根给出有理上界。实际运行共检查 142,926 次精确除法、零次换行，并核实上述全部 42×42 个乘积元素；所得 `||S^-1||F` 上界为 `2057.9204757556254`。完整整数不公开，保存在私有回执供独立复算。

## 4. 物理秩一编辑及解析 Jacobian

记 b=B1[:,0]∈R^4，b≠0。只更新 A1 第一行选定的 42 个坐标，以 t∈R^42 表示。对样本 i，四个可变 preactivation 的变化是

\[
 \Delta z_i=b(S_i t),
\]

物理四行权重场变化为 b t^T 嵌回 768 个输入坐标，故

\[
 \|\Delta W_{1,4}\|_F=\|b\|_2\|t\|_2.
\]

设 φ(x)=xΦ(x) 为 exact GELU，w∈R^4 是固定 head 的前四项。其它通道贡献记为常数 c_i，则

\[
 f_i(t)=c_i+\sum_{j=1}^4w_j\phi(z_{ij}+b_j S_i t),
\]

\[
 \ell_i=\sum_{j=1}^4w_j b_j\phi'(z_{ij}),\qquad
 Df(0)=\operatorname{diag}(\ell_i)S.
\]

这里显式计算解析导数；没有把 GELU 当作固定激活模式的仿射层，也没有声称求解不需要任何导数。只要全部 ℓ_i≠0，Df(0) 就可逆。六个组分别取六个独立 logit 差的算子 T 秩为 36，因此 `rank(T Df(0))=36`。等价地，组内中心化投影的像维数为 36。

为避免 LoRA 因子规范改变预算，改用物理坐标 u=||b||₂ t。此时物理更新范数恰为 ||u||₂，且

\[
 J_0=\operatorname{diag}(\ell_i/\|b\|_2)S,
\qquad
 \sigma_{\min}(J_0)\ge
 \frac{\min_i|\ell_i|}{\|b\|_2\|S^{-1}\|_F}.
\]

右端使用 ℓ 的严格下界和两个范数的严格上界，得到可用于证明的有理下界 σ。

## 5. GELU 导数的严格有理区间

使用

\[
 \phi'(x)=\tfrac12+c\left(I(x)+x e^{-x^2/2}\right),\quad
 c=(2\pi)^{-1/2},\quad I(x)=\int_0^x e^{-s^2/2}\,ds.
\]

π 的区间来自 Machin 恒等式

\[
 \pi=16\arctan(1/5)-4\arctan(1/239).
\]

其分支可直接核验：`tan(4 arctan(1/5))=120/119`，再减 `arctan(1/239)` 后的正切为 1，而所得角在 (0,π/2) 内，故为 π/4。两个 arctan 分别累加 80、24 项交错级数，以首个省略项包围尾项。程序额外检查 `3<π_lower<π_upper<22/7`。

对非负有理 a=x²/2 使用

\[
 e^{-a}=\sum_{n\ge0}\frac{(-a)^n}{n!},\qquad
 I(x)=\sum_{n\ge0}\frac{(-1)^n x^{2n+1}}{2^n n!(2n+1)}.
\]

第二式先在 x≥0 求值，再利用奇对称。两级数在达到 n≥a 后，余项的绝对值单调下降，故真实值位于当前部分和与“当前部分和加首个省略项”之间。程序继续到省略项绝对值≤2^-120；本次最多 88 项。所有运算均为整数或 Fraction，不用 SciPy 的 CDF、erf 或导数近似。

对正有理 q 的平方根，整数平方根在分母 2^160 的格点上构造 l,u，并直接验证 l²≤q≤u²。应用到 `1/(2π)` 得到 c 的有理区间。区间乘法枚举四个端点；乘负系数时交换端点。最后把每个 ℓ_i 区间朝外舍入到 160 位 dyadic，故对消和负权重不会破坏包围。

### 原 stored 实数 block 的扩展

原 stored 系数在固定捕获 H1 上的 z_real 由 Fraction 完整计算，最大 `|z_real−z_ref|` 的向上显示为 `8.618746459953041e-16`。无需为每个 z_real 重新计算昂贵的级数，因为

\[
 \phi''(x)=(2-x^2)\varphi(x),\qquad
 \sup_x|\phi''(x)|=\sqrt{2/\pi}<1.
\]

证明该上界可令 a=x²：在 0≤a≤2 上 `(2−a)e^-a/2≤2`；在 a≥2 上 `(a−2)e^-a/2` 的最大值为 `2e^-2<2`。于是对 exact stored head，先在 z_ref 包围导数，再把总区间两侧各扩张

\[
 \sum_j|w_j b_j|\,|z_{\mathrm{real},ij}-z_{\mathrm{ref},ij}|.
\]

这一步严格覆盖两个 preactivation 中心的差异，且不把 F64 merged head 当成 exact stored `base+B A`。

## 6. 定量局部可达性及证明

在物理坐标 u 下，记 `r_i=S_i`。使用上面的全局二阶导数界，标量 f_i 的 Hessian 满足

\[
 \|D^2 f_i(u)\|_2
 \le C_w\|r_i\|_2^2,
 \qquad C_w=\frac{\sum_j|w_j|b_j^2}{\|b\|_2^2}.
\]

因此向量映射 f 的 Jacobian 是全局 Lipschitz，且可以取

\[
 L=C_w\sqrt{\sum_i\|r_i\|_2^4}.
\]

计算时对平方根取有理上界，故所得 L 是有效上界，虽未必紧。令 σ>0 是前节的最小奇异值下界。对任意 raw score 变化 d，若

\[
 \|d\|_2\le\frac{\sigma^2}{4L},
\]

则存在物理秩至多为 1 的该类更新，使 `f(u)−f(0)=d`，且

\[
 \|u\|_2\le\frac{2\|d\|_2}{\sigma}
 \le\frac{\sigma}{2L}.
\]

**证明。** 写 `f(u)−f(0)=J0 u+R(u)`。Jacobian 的 L-Lipschitz 性给出 `||R(u)||≤L||u||²/2`。在半径 `r=2||d||/σ` 的闭球上考虑

\[
 \Psi(u)=J_0^{-1}(d-R(u)).
\]

因为 `r≤σ/(2L)`，有

\[
 \|\Psi(u)\|\le\|d\|/\sigma+Lr^2/(2\sigma)
 \le r/2+r/4<r.
\]

对球内 u,v，由 `||DR(x)||≤Lr` 得 `||Ψ(u)−Ψ(v)||≤(Lr/σ)||u−v||≤||u−v||/2`。球为完备空间上的闭集，压缩映射有唯一固定点；其对应所求更新。d=0 时直接取 u=0。这里的唯一性只属于该局部坐标球，绝不是完整参数场的唯一性。证毕。

组内中心化变化 d 也可直接代入该结论；零和子空间维数为 36。任意大的标签翻转或指定概率目标未必落在这个极小邻域内。

## 7. 实际输出与未关闭项

下表数字是有理界的向外 F64 显示；精确分子分母保存于私有回执。

| 项目 | F64 锚定图 | 原 stored 实数 block / 捕获 H1 |
|---|---:|---:|
| 严格负的 ℓ_i 区间数 | 42/42 | 42/42 |
| min abs(ℓ_i) 的下界 | 3.603100377632774e-5 | 3.603100377632773e-5 |
| 最大区间宽度上界 | 4.521731779971825e-41 | 4.6629001798691335e-20 |
| raw / 组相对 Jacobian 精确秩 | 42 / 36 | 42 / 36 |
| 物理坐标 σ 下界 | 1.4838608713724094e-6 | 1.4838608713724088e-6 |
| Jacobian Lipschitz 上界 L | 0.9131992024963008 | 0.9131992024963008 |
| 保证可达的 raw score 球半径下界 | 6.027827990790996e-13 | 6.027827990790991e-13 |
| 在保证阈值处充分物理半径的上界 | 8.124519093513009e-7 | 8.124519093513006e-7 |

因此“该秩一方向在捕获点附近是否存在结构性不可控”已经有严格答案；“历史目标是否在小预算内可达”仍需必要条件、构造或优化单独判断。存储为 F32/F16 后是否保留结论，也须重新检验实际字段。有限捕获点没有提供未见输入的泛化保证。

原 12 个候选中两次普通 F64 步长记录的 analytic lower 比记录的实际下降高 2^-52，本稿不修改该事实。对最终 stored 字段的独立区间包围可以证明另一个端点命题，不能倒推修复 70 次历史步记录。

## 8. 可复用区间 API

`rational_gelu_intervals.py` 是独立的纯 Python/Fraction helper，无 NumPy、SciPy 或模型依赖。其 API 为：

```python
gelu_bounds(x)                 # (Fraction lower, Fraction upper)
gelu_derivative_bounds(x)
normal_cdf_bounds(x)
normal_constant_bounds()
exact(value)                  # float 按实际位型解释为 dyadic
add_bounds(a, b)
scale_bounds(value, interval)
multiply_bounds(a, b)
square_bounds(interval)
sqrt_bounds(nonnegative_value, bits=160)
outward_bounds(interval, bits=160)
```

helper 对 `x²/2<128` 使用前述交错级数。对更大绝对值，令 a=x²/2，利用 e>2 及正态 Mills 上界

\[
 0\le1-\Phi(x)\le\varphi(x)/x\quad(x>0),
 \qquad e^{-a}\le 2^{-\lfloor a\rfloor},
\]

得到 `0≤x−GELU(x)≤c_upper 2^-floor(a)`，负 x 利用正态对称性；其导数再组合 CDF 与 `x varphi(x)` 的区间。指数超过 100000 时改用 100000，所得上界只会变宽。Mills 界由 `∫_x∞ exp(−t²/2)dt≤(1/x)∫_x∞ t exp(−t²/2)dt` 直接得出。这样大 preactivation 不会触发巨大的交错级数。

已执行的结构检查包括 GELU(0)=0、GELU′(0)=1/2、正负参数的对称关系和有理平方根包围；这些检查不替代上述证明。调用者仍须正确传播输入区间、组内中心化、符号、质量权重与存储中心。对于完全不变的 body，应直接置 GELU 差为精确零，不应把同一函数区间独立相减而引入虚假宽度。

## 9. 复算与来源绑定

入口：`exact_local_controllability.py`。默认路径读取绑定私有 NPZ；也可传 `--input`、`--private-dir`、`--output`。输入哈希不同即拒绝继续。脚本、结果、helper 与本稿由同目录的 `EXACT_THEORY_MANIFEST.json` 逐文件绑定；该清单生成后不包含自身，以避免自引用。

公开来源文件：

- `exact_local_controllability.py`：精确秩、导数区间、实数 block 中心漂移与局部定量界。
- `exact_local_controllability_results.json`：本次实际执行结果，包含生成源码哈希和输入哈希。
- `rational_gelu_intervals.py`：供独立端点检验使用的纯有理函数区间。
- `SINGLE_BASE_ROW_INTERPOLATION_ZH.md`：另一个无半径约束的有限点构造；不能与本稿的小预算局部命题混用。

私有回执目录：`/tmp/hepta_pft_stable_9712/exact_local.private/`。

| 文件 | SHA-256 |
|---|---|
| `exact_rank_right_inverse.private.json` | `bb328895581ce2b5377a813a1c29a466c8fc0e3c07c98fdc00340a3b517adf82` |
| `exact_gelu_direction.private.json` | `a0ce12558c240a68702a61fe86382893bac19a45bb6ee07229b2ed111ee1cc2e` |

前者保存选列、整数 A、R、d 和逆范数有理数；后者保存常数区间、42 个方向导数区间及所有定量界的分子分母。公开文件不披露私有矩阵、选列、标签或权重值。路径属于本次执行环境，持久化副本由上层交付流程保存。
