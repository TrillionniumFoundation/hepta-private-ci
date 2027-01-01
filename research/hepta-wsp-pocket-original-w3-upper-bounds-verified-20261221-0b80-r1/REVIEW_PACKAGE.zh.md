# 旧 W3 精确上界独立核验：运行前审阅包

## 状态

核验程序尚未启动。W3 pairwise 新 SVD、对偶求解和候选拟合均已取消，次数为 0。本包只准备一次纯标准库的旧保存上界记录核验；此前 552 尾部 FAILED 与 15 步初始化探针均已归档，不能在此重跑或更改状态。

- 待审源码：verify_prior_bounds.py，12234 B，SHA256 `77a0df08034052050e67a7aef12386bd3a7ba4ccc6f80fb4d768c8e3aa380402`。
- 待审协议：PROTOCOL_DRAFT.json，5257 B，SHA256 `ba0065bff5c9b6a26f709d238a896bef4409c70aba0c20a848ecd0ecfa060541`。
- 审阅通过后仅将协议 status 改为 `FROZEN_SAVED_CERTIFICATE_REVIEW`，另记最终 hash。
- 准备程序 prepare_inputs.py，9970 B，SHA256 `81225cf788376340749f555adf6b17c5eb77a912af7c5e857e14a2fedd19f3e3`，已完成原字复制与校验；没有 NumPy/Torch import 或线性代数。

## 已有结果为何足以取消 pairwise SVD

原 R7 `TRAIN32_IDEAL_OUTER_BOUNDS.private.json` 的 32 行中，31 行各有至少一个严格负的目标—竞争者间隔上界。唯一未排除的行是 row7；原 latest-noop 保存的 per_row_correct 也恰好只有 row7 为 true。这是旧记录读回，尚不能冒称本次独立算术核验已完成。

设原 capture 的选项特征为 $h_{iy}$ 和 $h_{ij}$，$d_{ij}=h_{iy}-h_{ij}$。父 W3 行为 $w_p$，最终有效行 $w$ 在原 parent 中心的球 $\|w-w_p\|_2\le\rho$ 内。由 Cauchy 不等式，

$$
w^T d_{ij}\le w_p^T d_{ij}+\rho\|d_{ij}\|_2.
$$

旧文件保存该右侧的向上舍入值 $U_{ij}$，使用**名义预算半径**，并没有使用较小的 construction inset。若某个竞争者的 $U_{ij}<0$，目标在整个球内都不可能胜过该竞争者。

完整 H 保护或 pairwise 保护只是同一球的子集。令 $E$ 的行是保护集各选项相对第 0 选项的特征差，则

$$
\{w:\|w-w_p\|\le\rho,\ H(w-w_c)=0\}
\subseteq
\{w:\|w-w_p\|\le\rho,\ E(w-w_c)=0\}
\subseteq
\{w:\|w-w_p\|\le\rho\}.
$$

因此，在旧全空间上界记录正确的条件下，扩大 H 保护零空间到 pairwise 零空间仍不能修复这 31 个旧错误行。此处无需计算新秩或新 SVD，也不需要再跑原 14 个唯一候选。

## 核验内容

检查器先核 88 个输入文件的完整 SHA/长度、72 行原字 H 顺序与标签/合法 mask，再从三层**完整原始 F32 有效矩阵**重新计算 parent 平方范数与 latest 差的平方范数，逐项比较旧预算中的精确分数。所有证明使用整数和 Fraction；输出中的 display_float 不参与接受条件。

原预算为每层相对 L2 不超过 0.005、全局相对 L2 不超过 0.0025。W1 与 ACT 固定在原 latest 时，W3 的名义半径平方是

$$
\rho^2=\min\left\{\frac{\|W_{3,p}\|_F^2}{40000},
\frac{\sum_l\|W_{l,p}\|_F^2}{160000}-\sum_{l\ne3}\|W_{l,c}-W_{l,p}\|_F^2\right\}.
$$

旧记录显示层约束实际限制该半径，约为 $4.3355063586419805\times10^{-6}$。核验器还检查 latest W3 原字距离不超过该半径。因此，任意以 $E(w-w_c)=0$ 为保护条件的球截面都有 $w=w_c$ 这个可行点；不能把数值 SVD 截断制造的“空集”当作真实不可行证据。

对全部 $32\times6=192$ 个旧上界，检查器从原 F32 $H,w_p$ 重算精确 parent margin $m$ 与 $\|d\|^2$，从旧文件取 $t=U-m$，验证：

1. $t\ge0$，$t^2\ge\rho^2\|d\|^2$；
2. $t$ 是 $2^{-128}$ 网格上的数，且前一个网格点的平方小于被开方量（零值单独处理）；
3. 旧负上界、零上界 tie 规则与行级布尔全部一致；
4. 所有原错误行都被至少一个原上界记录覆盖。

程序不调用 sqrt 求新上界，不改变预算，不使用数值秩，不求候选解。它是**已有精确上界的独立核验**，不是新的权重生成或模型实验。

## 输入身份与语义边界

原 capture manifest SHA256 `275be5f17c125871fbc7cc319722336d00d0a53db55f8f86a9a0f92796284180`；原三层 snapshot manifest `1616fd793dd7328364d0c854152231712320af3f6299ee05389c7f5a0913d8ac`；原 R7 worker manifest `a849f3fd7384e5d9880592a37f295391f0081356f77ae462e38a805d6d08926f`。准备后输入 manifest 为 `8bb1bf6977ebcaba6f0b463db213b7ec936c1b0da4a860148ce51993f309694d`。

父 W3 是原存储 F32 norm anchor（SHA256 `e24759b2dfe6a7ebe00455aee6d4a81f533ebf517aa8aec2010ad312c343e929`），当前 W3 是原 R7 norm 路径保存的 F32 effective row（`38ac10f97af2ee61e54e361fb447d76a6bb0821889df911eb3aa1fb825f8d5e9`）。没有将保存的 F64 近似矩阵或实数 BA 重构冒充这两个原字矩阵。

结论只覆盖原固定 H 与理想实数合并 W3 家族。实际 `base(x)+B(Ax)` 的 F32 算术、softmax 舍入、W1 变化、新输入和其他 mask/预算均不由本上界记录排除。原 480 是已曝光历史审计；本程序不读取它。本程序也不读取 FAILED 552 的任何 H。

## 执行与保留

计划在 Pocket4 独立 `/tmp/wsp0b80-pocket-prior-bound-verification-v1` 下，以 `/usr/bin/python3 -S` 单次运行；不加载训练 venv 的第三方库。预算为单 CPU、nice15、512 MiB、60 CPU 秒、90 wall 秒，监督超时 120 秒；RESULT 上限 512 KiB。实际成本与运行版本将记录。

无论核验通过还是失败，都保留完整 stdout/stderr、固定源与协议、全部输出和 manifest。发生不一致时停止并报告，不换输入、不调预算、不重试以制造通过。成功后将结论、原上界记录和复现入口一并归档到 Library 与 GitHub。

随后单独检查 W1+W3 联合可达界是否已有；W3 的固定表示上界不能替代联合权重分析。

## 审阅后已批准的执行前补充

协议已冻结；正式核验尚未在本写入步骤启动。新增 88 文件数量、6708315 B 内容总字节数（不含 manifest 本身）、旧预算摘要的绑定断言；源内固定 RLIMIT_AS=512 MiB、RLIMIT_FSIZE=512 KiB、RLIMIT_NOFILE=64，外部 cgroup 限额保留。历史接口字段含 certificate 的名称保持原样，以免改变既有数据接口；正文统一称精确上界和独立核验。最终 protocol SHA256 `88e22d3d1638a28b3dce1ec8cbb0f0938b409f189bda3646bca448561ee3a33a`。
