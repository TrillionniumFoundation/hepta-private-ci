# B2 两原子 C0／Gaussian law 桥：独立全文审阅

## 结论

原稿的核心条件数学成立：在固定 raw law、同一孩子盒和非负辅助核条件下，两原子 C0 的 pre-root score 有精确同支持 inf–sup 表示；47/120 与 17/120 是两套不同前提下的严格余量；pre-fee 盒不变性、后置费条件、W2 回归误差及 Gaussian/native 归一关系没有发现需要推翻的符号或常数错误。

**当前文档需要两项小型 corrigendum，不能标为无保留全文通过。** §3.4 的 entropic 温度须明确限定 `τ>0`；§9 的 `C03 Action.epsilon` 模块指向错误，实际 dataclass 在 F01。两项可用独立附注或新文档版本纠正；本审阅没有修改原十件、任何源码清单或实际结果。精确建议见 `CORRIGENDUM_REQUEST.md` 与未应用的 `CORRIGENDUM.minimal.patch`。

这里的成立指声明前提下的实数命题，不是原 B2 每行、浮点实现或 Gaussian 替代已获准入。没有新的数值例、模型/native 调用、目标读取或门限调整。

## 1. 原字范围与检查性质

全文阅读原包十件，包括 THEORY、接口、scope、findings、两公式窄 peer 原消息与索引；全文复读 S01–S09 九个 B2 Python 文件、G01–G04 四件 Gaussian 证明/源码、C01–C03 三件 action-CE 证明/源码及 F01 finite-horizon 源。两个 source manifest 核完整元数据与九个相关成员；G00 是完整交接元数据。路径、长度、SHA 与阅读范围见 `SOURCE_READ_LIST.json`。

本轮独立脚本仅做本地文件读写、SHA、JSON/AST 解析和文字差分生成，不导入被审模块，不调用其 Fraction 函数、sqrt、exp、log、CE、C0、模型或 native。`METADATA_CHECKS.json` 的条目是身份与静态表示检查，不能称为科学实验或数学数值资格。

本轮不重审 native Rust 数值实现，不读取 B2 actual 的目标、数值帧或 whole_box 报告。第 8 节单列 root 后续提供的 actual 摘要以及仍需独立原词核验的范围。

## 2. 两原子代数与精确正核表示

固定正 raw 质量，按其精确实数值归一为 `(q̄,p̄)`；固定 `x_-<x_+`、`d=x_+-x_->0`。展开中心矩得到

\[
C=p̄q̄d^2,\quad B=p̄q̄(v_+-v_-)d,\quad Z=(v_+-v_-)/d.
\]

没有使用 `C=1`，也没有把 native 归一输出当成精确 raw-law 定义。S01 的原增量来自 F64 除法与 sqrt；S02 另存 raw 输入、C、cross、Z、normalized weights。原文正确分列这两层。

令 `H(z)=-A tanh²z`，固定孩子盒 I 和 `J=[-R/d,R/d]`。若固定 `L≥Lip(H|J)` 且 `L/d≤min(p̄,q̄)`，

\[
K_\beta=(q̄-\beta/d,p̄+\beta/d),\quad|\beta|\le L
\]

是非负归一核。按先 sup 后 inf，

\[
\inf_{\alpha\in J}\sup_{|\beta|\le L}
\{K_\beta v+H(\alpha)-\beta\alpha\}
=Q+\inf_{\alpha\in J}\{H(\alpha)+L|Z-\alpha|\}=Q+H(Z).
\]

下界来自 Lipschitz，上界取 `α=Z`。不需要 H 凸、凹或交换极小极大。原文保持 J/L、law、state、系数和费用固定，没有把辅助 β 重权解释成新真实观测概率。

同盒单调和 sup-norm 1-Lipschitz 随之成立。`F(y)=(1+ρ)y+κy³` 在 `ρ,κ≥0` 下严格递增且满射，逆唯一、灵敏度至多 `1/(1+ρ)`。固定后置费不影响孩子灵敏度；费用变化的系数为 1。

还有一个可接既有有限核接口的条件结论：若孩子误差由 `e_-,e_+≥0` 包围，则

\[
|T(v)-T(\tilde v)|\le\frac1{1+ρ}\max\{K_{-L}e,K_{+L}e\}.
\]

β 上的线性误差最大值取在两个端点，所以 F01 `Action.kernels` 可在完整下一层索引上嵌入这两个核，其他后继填精确零。这只是误差传播包围，不是已实现连续 α 优化，也没有改 C03 当前 max-child 算术接口。

## 3. 整盒门、两套 margin 与机器边界

在 J 上 `|H'|≤2AR/d`，取 `L=2AR/d` 得充分门

\[
\min(p̄,q̄)d^2-2AR\ge0.
\]

S06 `whole_box` 实际要求严格 `>0`，并核正质量、非退化增量、`ρ_min>0,κ_min≥0,A_max≥0`。弱等号只给非严格正核，不给严格 child partial 或唯一最优动作；cubic 根唯一性是另一结论。全实数孩子域上 `4A/(3√3)≤min(p̄,q̄)d` 的充要非负偏导条件也正确，它与所用盒内充分门不同。

理想实数 source-formula 增量且两 raw 质量均在 `[1/16,15/16]` 时，

\[
\min(p̄,q̄)d^2=\frac{w_-+w_+}{\max(w_-,w_+)}\ge16/15.
\]

`A≤1/4,R=27/20` 的扣项至多 `27/40`，余量为 `47/120`。此推导不依赖未归一 raw 质量之和恰好为 1。

另一套原词充分门是符号正确以及

\[
64w_-x_-^2\ge49w_+,\quad64w_+x_+^2\ge49w_-.
\]

它使两个绝对增量分别至少是理想值的 `7/8`，因此 d 也至少为理想 d 的 `7/8`，平方后得 `49/60` 和余量 `17/120`。这不是已测的 sqrt 误差，也不是已经核过实际词；只是可对保存 F64 词的精确有理解释独立检查的谓词。

S03 对系数实际返回有范围拒绝，S01 对实际孩子有原 F64 盒门。它们不替代全机器图外包；F64 `-.35` 与纸面 `-7/20` 也不能称逐字相等。

**normal 成功不蕴含 whole_box 成功。** S04 遇其 ValueError 会保存 `passed:false/no_contraction_claim:true`，然后继续 objective。任何实际失败门必须原样保留。理想 47/120、条件原词 17/120、实际整盒 Fraction 报告是不同证据；本报告不会互相替代它们。

## 4. Pre-fee 不变性与收费位置

正性成立时，两常数角的 score 为 l、u，因此 `S(I²)⊆I`。跨零盒满足 `F(l)≤l,F(u)≥u`，从而 `F^{-1}(I)⊆I`；pre-fee 结论成立。

取 `l=-7/20`。后置费 c 的充分条件是 `0≤c≤7/20` 且

\[
(1+ρ_{min})(l+c)+κ_{min}(l+c)^3\le l.
\]

因为 `l+c≤0`，增加实际 ρ/κ 只使左侧减小。由 F 单调可得 `F^{-1}(l)-c≥l`。`c≤1/60` 是 `ρ_min=1/20,κ_min=0` 的保守门，不是原代码已执行的 gate。

逐字核 S07 与 S04 后，当前一层 B2 分解正确：

| 位置 | 精确模型费用 |
|---|---|
| 两硬孩子进 C0 前 | `e+P0` |
| C0 反解后 current | `r` |
| 动作值 dynamic root | `11P0+B_copy` |
| 五动作 CE 后 critic | `P0` |
| routed Stop mask15，含 critic | `e+11P0+B_copy` |

故一层充分条件确为 `e+r+13P0+B_copy≤7/20`。没有把 root/critic 费衰减到 inverse 内，也没有将免 critic 的常数静态比较者等同 routed Stop。e/r/extra 使用保存浮点词的精确解释，P0 使用原规范 Fraction；实际 float 转换误差须另计。

一般 fee-admission 逐项 `[0,1]` 不推出这个总和条件。多层递归仍须共同后继域与逐层后置费不变性，不能仅引用一层可达界。规范化 CE 保持区间，raw logmass 偏移与数值误差必须另给裕量。

## 5. W2、moment 与 Gaussian/native 尺度

### 5.1 同 scalar 坐标

φ 在完整共同支持上 Lφ-Lipschitz，P/G 具有同一中心 μ 与正方差 c。对任意耦合 (R,S)，中心化乘积差由

\[
L_\phi(|R-μ|+|S-μ|)|R-S|
\]

包围。二阶矩和 Cauchy–Schwarz 得 `2Lφ√c W2`，再除以 c，即原稿的 `2LφW2/√c`。均值界 `LφW1≤LφW2` 正确；不假定 C=1。

只有幅值 M0 时，Z 需要加权 variation，粗界 `2M0/√c` 正确。原子与非退化 Gaussian 的 TV 为 1，不能从这一路径自动得小误差。两个 hard 值或割线斜率不提供全支持 Lipschitz 常数。

非识别性 bump 论证成立：可在避开两个原子及镜像的区域放置关于 μ 对称、非负、非零的光滑紧支撑函数；P 输入不变，G 均值改变而 centered cross 仍为零。因此未声明的 Gaussian continuation 不能由两个孩子推断出来。

### 5.2 归一与时钟

取 `ξ=(χ-μ)/√c,X_h=x+hb+√hΣξ`，直接有

\[
Z_{native}=\frac1{\sqrt c}E[u(X_h)ξ]
=\sqrt{h/c}\,Z_h,\qquad Z_h=h^{-1/2}E[u(X_h)ξ].
\]

(5.5) 的方向与 h/c 次方正确。(5.6) 将 `A tanh²(γz)` 与 `hν tanh²z` 拆成幅度误差加 tanh² 的全局 Lipschitz 误差；沿 G01 的 `h>0,ν≥0` 参数域成立。下一可执行合同应显式写这些域。

原 reference h1 不是 QVI 步长或 wall time。两原子在任意嵌入空间的中心协方差秩至多 1，不能通过加列冒充多噪声单位协方差。

### 5.3 Moment 抵消与离散 Stein 缺项

同维共同零均值/单位二阶矩下，`ΔZ_h≤2M1s√mW2` 正确。Taylor Q 的三阶余项与 Z 的二阶函数余项分别用 K3；要提升到 Q 的 h²、Z 的 h，须整个三阶张量匹配，偏斜两点通常不满足。

物理 drift-shift 核不同于同支持 reweight 核。其一阶项是 `ΣᵀE∇u`，离散 law 未必等于 regression moment。(7.2) 保留 `hL‖Z_grad−Z_h‖` 正确；Gaussian Stein 不能交给固定两点/求积。scalar 的弦积分恒等式与 Hessian 界 (7.4) 正确，但原 hard 值没有定义共同弦上函数。

Gaussian 更换、physical shift、entropic 风险、clock/系数变化要分别选择路线。G04 固定 Gaussian positive→Gaussian entropic 预算没有自动核 P→G。仿射特例不能当作 max、inverse 或 NN 递归闭包。

## 6. finite-horizon／action-CE ABI

F01 `action_error` 的 score 项只乘一次 `1/(1+hρ_lower)`，post-fee 系数 1。保持原 B2 时使用 reference h=1，候选 Gaussian h 单列。true-F residual 是扣费前真实方程残差的外包；普通保存 residual F64 并非自动上界。

F01 定义 `Action(name,epsilon,sensitivity,kernels,stop)`。C03 没有 Action，只有 `action_errors`、`node_envelope`、`uniform_envelope`。value 层局部 epsilon 可进 C03 `local_errors`，合成后继误差后再进 `node_envelope` 的五项数组。原指向须按 C02 修订，不能据错引实现不存在的类。

固定同一 π/support 后，CE 的正权 1-Lipschitz 或 posterior 指数包络传播 value 误差。saved posterior 不是跨域固定导数；真值比较不能重算 softmax。raw logmass 偏移只在同一局部 CE 同表差中抵消，不能穿过非线性 C0 成为全图平移。Stop 的未来误差零不删除最优比较者的其他动作误差。

## 7. 两项更正的性质

C01 是必要定义域遗漏：τ=0 未定义；τ<0 时对非恒定两点值，严格 Jensen 给 `E_tau>Q`，(3.10) 的非负 D 不再成立。G01 已有正温度条件，局部新路线应写清继承。C02 是已核实的模块/字段引用错误，不改变数学不等式。

修正不需要任何新模型、数值资格或 B2 重跑。原文与历史结果保持原字；随附补丁仅供另版采用。除两项更正外，未发现中央 inf–sup、margin、W2 或尺度公式的确定新问题。

## 8. Root 最新 actual 摘要与可执行的只读原词门

审阅过程中 root 报告：已从保存 B2 RESULT 元数据恢复 16 条 `whole_box_checks.passed=true`，覆盖 baseline/shared × 两行 × 四模态；visible_count 为 16459、16455；`native_primal` 是 list-of-pairs，含六个原 `input_words`。这是 **root 的已读摘要**，不是本轮独立打开/核算过的 actual。本报告不再把源码可能产生的失败分支描述成这 16 项的已知实际失败，也不把该摘要当本轮数值资格。

可以另做有界、只读的 exact-rational 原词核验，且不调用候选/native：

1. 先核保存 RESULT、相关 capture/源/normal 的原字身份与行/动作绑定；正确解析 list-of-pairs，拒绝重复键，定位真实六词与系数词。
2. 用标准库把有限 F64 原词解析为精确有理值。核正权、符号/非退化 d、原权重区间、系数域和孩子盒；独立重算 raw-law 归一及原 whole_box 的 Fraction margin，并逐字段与原证书比较。另可核 (3.6)，但不能把两个 gate 结果混写成一次实际 native 执行。
3. 以 fee_policy 原字和逐行 V 重建原规范费用的有理定义，核前后位置与 (3.8)。若沿实际 float 收费链，则另存每个转换字相对规范 Fraction 的误差；若以 exact gross−fee 为参照，则孩子 F64 转换差也另列。
4. 保存 raw-reference 与 native/F64 返回的分层身份。该检查可认证 **这些固定 source/owner/law/系数和已声明共同盒上的实数参考算子** 的单调、误差传播和条件不变域；它不是 Gaussian 替代认证，也不是 actual 浮点图的外向误差包围。

费用门和机器裕量不能因 16 个 whole_box 已通过而省略。root 所报 actual PASS 与本稿理想公式之间仍通过明确 raw-word 检查连接，而非凭 sqrt 实现名称连接。本轮没有执行上述新门或取得任何实际 epsilon。
