# affine_coefficients 连续性与导数：独立 SOURCE_ONLY 后续方案

状态：仅数学与实现方案，UNRUN。当前冻结模型、原 public-cohort、参数、结果及入口一律不改。本文件没有新模型源码、可派发请求或执行授权；没有模型 import/forward/backward、参考入口、H、编译或 solver 运行。

## 1. 固定父与需要闭合的具体问题

父件来自 `/tmp/ndu_root_recovery_r338_282018/COHORT_BUNDLE.original.json`，482815 B / SHA256 `e65de4efa2678b0179530c9084ea179e3634ecafbf71c6e036b9f39ae83e70df`。

| 原件 | bytes | SHA256 |
|---|---:|---|
| `source/tools/hcsn/direct_stem_20261227/upstream/model.py` | 12653 | `ae37b71c544e7159ed83d7cf728e53e60badd4c351184ad3b82fc3fbbe52cb26` |
| `source/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/model.py` | 7481 | `524ca1199a8e190e3b02030d2f411d7ac315d85baa948c441400adb0de0a32fb` |
| `source/public_cohort/binding.py` | 5650 | `a35279c9182d039db7a70c85a329569df4733d3df5b28708654d3d45efef322c` |
| `source/public_cohort/config.py` | 3990 | `e7229d198f2cc634e9fc352861d16cac023307ff10b06515ad112de43920ec02` |

原函数记 beta=3/4、h=hit、lambda=1/2+h、dt=dt_min+(dt_max-dt_min)*sigmoid(time_pre)，并令 x=(lambda-beta)dt。现行 blend 为

\[
B_{old}(x)=
\begin{cases}
P_3(x)=1-x/2+x^2/6-x^3/24,& |x|<h_0,\\
T(x)=(1-e^{-x})/x,& |x|\ge h_0,
\end{cases}
\]

其中 h_0 是源码 `1e-4` 所代表的正 binary64 常量；数学论述中即使写成 10^-4，也不能在精确机器 pin 中替换其 dyadic 值。

对任意非零实数 x，指数的四阶 Taylor 余项为正，故 T(x)-P_3(x)>0。特别是在两个原切换点，实数分支没有相等拼接。定义 old 函数时怎样选等号分支，都不能消掉该跳跃。

完整 boundary 更新可以整理为

\[
b_{new}=d_b b+(1-d_b)s+g(a-eq),\qquad
g=(3/16)h\,dt\,d_b B_{old}(x),
\]

其中 a 为原 ready、eq=(1/2)/lambda、s 为 steady。其边界跳幅为

\[
\Delta b_{new}=(3/16)h\,dt\,d_b\,[T(x)-P_3(x)](a-eq).
\]

只有 h=0、a=eq 或下游恰好消掉该方向等特殊条件，才可能使某条完整路径的这个跳跃不可见。不能把这种特殊抵消当作所有输入的证明。本方案没有读取实际参数 anchor 来断言旧运行恰好触及阈值，也不否定旧固定参数的前向结果。

需要闭合的是一个**新版本函数定义与其导数的一致性**。不允许仅换 backward、不换原 forward，并把旧分支跳跃隐藏在“梯度修复”中。

## 2. 三层语义必须分别固定

1. **连续实数目标。** 目标系数采用整函数 T，或另行明确一个全域光滑的有限多项式模型。两者的关系是有误差界的近似，不能写成恒等。
2. **机器前向。** 固定 dtype、实际常量位型、运算顺序、是否 FMA、溢出/非有限拒绝与值误差。binary64 运算自身不是处处连续的实函数；不能由此要求或宣称 bitwise 连续。
3. **导数口径。** 可以给连续实数目标的精确解析导数，或同一个声明 surrogate 的精确实数导数，再给机器 VJP 对它的误差。不能将 discrete floating-point 映射的导数、冻结舍入残差的局部扩展和原解析目标混为同一个对象。

旧函数继续使用旧身份、旧事实与旧证明边界。新版本不继承旧全梯度资格，也不因局部系数修复便声称整个带 clamp 模型处处光滑、参数可识别或训练全局最优。

## 3. 连续目标与完整导数

用积分定义消除零点可去奇性：

\[
T(x)=\int_0^1e^{-tx}\,dt,\quad
T^{(m)}(x)=(-1)^m\int_0^1 t^m e^{-tx}\,dt.
\]

这在整个实轴解析，T(0)=1、T'(0)=-1/2、T''(0)=1/3。对 x 非零，

\[
T'(x)=\frac{(x+1)e^{-x}-1}{x^2}.
\]

该分式是数学式，不能直接在近零机器 backward 中使用并忽略消减误差。`where(x==0, 1, ratio)` 也不自动解决导数：其零点常量分支可能给出 0，而正确实数导数是 -1/2；未选分支的 0/0 还可能污染自动微分。必须同时设计值与导数。

原 Erlang 系数中的积分为

\[
I=dt\,e^{-\beta dt}T((\lambda-\beta)dt).
\]

当 lambda 不等于 beta 时，它等于 (exp(-beta dt)-exp(-lambda dt))/(lambda-beta)；相等时为 dt*exp(-beta dt)。这是同一个连续整函数表达，不能将直接相减相除当作数值稳定性证明。

完整一阶链式法则必须保留 dt 和 lambda 的共同变化。令 A=dt*d_b，x=(lambda-beta)dt，则

\[
Dx=dt\,D\lambda+(\lambda-\beta)Ddt,
\quad
DA=d_b(1-\beta dt)Ddt,
\]

\[
Dg=(3/16)\{AT(x)Dh+hT(x)DA+hAT'(x)Dx\}.
\]

另外

\[
Dd_b=-\beta d_bDdt,\quad
Dd_a=-d_a(dtD\lambda+\lambda Ddt),\quad
Deq=-\frac{1/2}{\lambda^2}D\lambda,
\]

\[
Dr_b=\beta d_b sDdt+(1-d_b)Ds-eqDg-gDeq,
\quad
Dr_a=-eqDd_a+(1-d_a)Deq.
\]

其中 Dlambda=Dh，且

\[
Ds=(3Dcall+9Dput+4eqDh+4hDeq)/16.
\]

在原上下限固定的光滑 sigmoid 域，Ddt=(dt_max-dt_min)*sigmoid(time_pre)*(1-sigmoid(time_pre))*Dtime_pre。boundary/ready 更新还要对原输入状态求导：

\[
Db_{new}=d_bDb+bDd_b+gDa+aDg+Dr_b,
\quad
Da_{new}=d_aDa+aDd_a+Dr_a.
\]

这里 Da 是原 ready 的微分，Dd_a 是系数 d_a 的微分。不能把原状态当常量来冒充整个序列的 VJP。原 channels 的 clamp、where 等保留自己的实际分支前件；本项只处理 blend 切换，不消除其他非光滑边界。

## 4. 推荐的最小可审实现方向

### 4.1 优先：一个不切换的有限光滑 surrogate，并明确其误差

对当前 InitialStatePortfolio 的冻结调用，原 dt_min 和 dt_max 是 `.05`、`.8` 的实际 dyadic 常量，h 被原 channels 限在 [0,1]，lambda 在 [1/2,3/2]。精确实数常量域给出 |x|<5/8 的保守包围。未来机器域证明还须计入 sigmoid、乘减及常量舍入；不得仅把十进制 [-.2,.6] 当成机器精确闭区间。可将 R=5/8 作为待逐操作验证的保守包络，不缩小原合法输入域。

候选全域多项式为

\[
P_N(x)=\sum_{k=0}^N\frac{(-x)^k}{(k+1)!},\qquad N=16\ \text{为待审固定候选}.
\]

它没有 +/-1e-4 或零点分支；实数函数与导数均在全轴连续。选择 N=16 只是后继源码设计，不是新执行结果，也未授权增加旧运行预算。

对 |x|<=R，积分 Taylor 余项直接给出

\[
|T-P_N|\le\frac{e^R R^{N+1}}{(N+2)!},\qquad
|T'-P_N'|\le\frac{e^R R^N}{N!(N+2)}.
\]

若 R=5/8，可用不依赖浮点对数的解析界

\[
e^R\le1+R+\frac{R^2}{2(1-R/3)}=\frac{569}{304}<2.
\]

因此两个误差上界都可保留为明确有理表达。本文件没有调用该表达的计算入口或执行向量；后续只需审阅后的有界参考将这些界与系数位型核对。

机器源必须固定实际系数 c_k 的位型。若 c_k 是有理系数的 binary64 舍入，则实际实数 surrogate 为 P_hat(x)=sum c_k*x^k，不是字面有理 P_N。应另加

\[
\epsilon_c=\sum_k|c_k-(-1)^k/(k+1)!|R^k,
\]

\[
\epsilon_{c'}=\sum_{k\ge1}k|c_k-(-1)^k/(k+1)!|R^{k-1}.
\]

Horner 浮点值误差和 VJP 浮点误差再单列。在无溢出且满足所用舍入假设的通常乘加实现下，可用 gamma_(2N)*sum |c_k|R^k 作为值误差推导的起点；subnormal、FMA、实际 dtype 与其他变换需按目标后端确认，不能只复制这条形式当资格。

解析值与导数可用同一组 c_k 的伴随 Horner 关系设计：起始 p=c_N、dp=0，降序每步先 dp=dp*x+p，再 p=p*x+c_k。实数中 dp 是同一 P_hat 的导数；机器返回仍有各自舍入误差。完整 body 的自动微分也必须按同一个新 forward 图解释，不另偷偷替换旧 backward。

这个选项的准确声明是：**新模型采用同一个无分支光滑多项式 surrogate，值和导数一致，并有相对解析 Erlang T 的误差界。** 它不是“精确 T 已被机器实现”。

### 4.2 若必须把解析 T 保持为模型定义

可固定 T 为第 3 节的实数目标，另实现稳定的值/导数数值 evaluator。它可以使用级数、区间求值或经证界的近零算法，但必须证明输出包围 T 与 T'，并明确不同算法分支只服务于同一个目标函数的近似求值。

在此口径下，有限精度值在算法分界的末位差异不等于目标函数不连续；同时不能声称机器输出形成精确 C1 函数。若 evaluator 输出点值，则伴随梯度是有界误差估计；若输出区间，则下游必须按该区间传播。只以若干小误差采样、finite differences 或“切换差值很小”不能完成全域资格。

4.1 与 4.2 必须在新 SOURCE contract 中择一作为模型语义，不能一边用 surrogate forward，一边把梯度标成解析 T 的精确导数。

## 5. 需要额外证明的状态与目标误差

新的 blend 差异会改变 g、r_b 和下一 boundary。即使 |blend error| 很小，仍须沿上面的共同项关系推界；例如在原其余标量固定时，

\[
|\Delta b_{new}|\le(3/16)|h\,dt\,d_b|\,|a-eq|\,\epsilon_T.
\]

不能只分别放大 g 和 r_b 而漏掉或重复它们共享的误差；反过来，也不能假设共享误差恒完全抵消。后续 rates 依赖联合状态，因此还需沿实际两步生成图传播误差，包含 readout 和终端 bounded loss。

若已有各路径 g_p 的误差界 epsilon_g 与确定 clock K_p，则流的单调 Lipschitz 界给出 |delta J_p|<=exp(K_p)*epsilon_g；比较 max 包络可取所有路径统一上界。near-tie 只能给最优值区间或候选集合，不能用无证浮点 tie-break 宣称解析赢家唯一。若更改 clock 或 law，须另保留对应误差与导数项。

原状态不变量、channel 范围、g/r_b/r_a 的合法性和所有 finite/abs<=8 参数门仍需保持；一个连续 polynomial 本身不证明原状态不变量。没有严格余量的边界不能仅凭近似误差很小放行。真实物理时长与估值 kappa 的接线也不在本次局部修正中闭合。

## 6. 最小后继源码集合与身份

建议将来建立独立 versioned namespace，而非 monkeypatch 当前冻结类：

1. 一个新的 blend helper：精确目标、系数/域、值与导数接口、误差说明，少量明确的 nonfinite/domain 拒绝。
2. 一个 versioned affine_coefficients：复用已固定 channels、beta 和其余原算序，只在明确 delta 中替换 blend 定义；其余完整 body 原字来源可核。
3. 一个 versioned InitialStatePortfolio 绑定与 source freeze：仅准确导入新的 affine_coefficients，保持原结构、参数几何、路径菜单和 train/eval 公共输入合同；不假称仍是旧 exact class/source。
4. 一份未运行资格向量/解析证明，以及完整 before/after/diff、原错误定义和新语义差异。

若实际最小接线需要改 binding 中 exact class/method/pin 校验，必须作为新版本显式列出；不可为了加载新 helper 放松旧 `model_binding`。旧 29-present 梯度门与新的自由控制包络 actor-unused 问题也应分别处理，不混入这一个 blend 修正。

原运行预算没有被本方案自动继承成“新多项式也在同帽内”。新增乘加和 VJP 工作先计数并冻结；只有新的正常源码审阅/资格授权后，才可运行一个明确有限的回归。不得重放旧模型入口来制造新版本通过证据。

## 7. 后续有意义回归设计（全部 UNRUN）

下列是未来必须落实的断言类别，不是本次已通过的测试：

| 类别 | 应验证内容 | 不能替代的事实 |
|---|---|---|
| 原错误见证 | 保留原 +/-h_0 两边定义，解析证明不相等；不修改旧值 | 不要求真实旧训练恰好命中边界 |
| 零点 | T(0)=1、T'(0)=-1/2；新 surrogate 同样显式核其常数和一次项 | 不接受 where 常量分支给 0 梯度 |
| 连续性 | 新实数定义在 +/-h_0 及零点无算法定义跳跃 | 不将有限左/右采样当完整证明 |
| 全域值误差 | 对原合法 gap 包络证明 Taylor、系数和舍入三项界 | 不只测几组有限输入 |
| 全域导数误差 | 对同一函数证明 T' 或 P_hat' 的界 | 不以旧 backward 或单点 finite difference 代替 |
| 完整链式法则 | 同时变化 dt、lambda、hit、ready、boundary，核 Dx、Dg、Dr_b、Dr_a | 不冻结应当变化的 rate/time/state |
| 共享误差 | g 与 r_b 的共同 blend 项按完整更新表达接合 | 不删共享项或重复记两次 |
| 旧不变量 | 原输入域、参数门、状态/系数有限性、路径/shape 与错误语义 | 连续性不等于状态不变量成立 |
| 非光滑边界 | clamp/其他 where 保留原分支或明确拒绝的资格范围 | 不声称整个网络全局 C1 |
| 同一 tape | 新 forward、参数版本、VJP、dtype、源码和误差证据同身份 | 不把旧 output/tape 当新模型 tape |
| 信息与数据 | 公共图不读 hidden target，train 与 eval 保持原隔离 | 不用 eval 选系数、degree 或路径 |

建议先让一个有界 exact/interval 参考仅处理新的 scalar helper 与上述链式等式，再作独立新模型同源 VJP 资格。参考次数、位数、输出和 wall/CPU 预算必须随具体入口源码冻结；本方案没有授权该未来执行，也没有预先标注结果 PASS。

## 8. 当前闭合与未闭合

本次已闭合的是：原问题定位、连续实数目标、正确一阶导数、无分支 surrogate 的具体可实现方向、误差分层、最小版本化接线和有意义回归要求。

尚未闭合：实际新源码、系数机器位型、完整浮点误差与状态不变量证明、正常 build/test、同 forward tape、真实 VJP/训练、模型收益、物理 clock/account。现有冻结模型和已保存实验完全不变。
