# JF 方程到现有 HCSN 实现的精确映射审计

## 结论与版本

`951e6f06b6b5a0595a3714df7767426f8e71c546` 的 `dynamic_network` **确实使用完整有限期限 He–Xiong 债券与 equity 解析值**，没有把 A7 偷换成一个简单的永久到达指数。它先把这些值编译成固定的空间 force/reward，再训练输入、递归和读出连接。**其实际状态演化的 generator 已改成新的神经扩散；那些金融值不再是新 generator 的原方程解。**

`efba60cdf5e2fb1ed41c0597e023381f349b017a` 的上述五个依赖文件相对于 `951e...` 仅各多一个文件末尾空行，函数与行号不变。该分支新增的 `hx_admissibility/gate.py` 是独立包装器；现有 `dynamic_network` 导入链没有改为调用这个包装器。

主线 `494689d10dde0883f9140b9ed6c42f1c97833fac` 的 `hcsn_pen_phase.rs` 是另一实现：固定双通道表驱动确定性 phase/reset 单元。后续 producer 溯源已补齐：其 1025×2 表确由完整有限期限 HX equity/credit loss 解析器离线产生，并已从固定源逐字节重生。运行时读取此表，不重新求 A7/Eq12；其 phase dynamics 也不是该价格的原 diffusion generator。详细证据见第 4 节。

论文来源：[He and Xiong, Rollover Risk and Credit Risk, Journal of Finance 67(2), 391–430 (2012)](https://www.princeton.edu/~wxiong/papers/rollover.pdf)。以下方程编号均指正式 JF 版本。

## 1. 原始方程与实际调用链

为缩短路径，定义：

- `HX = qualification/hcsn_reset_identification_20261204/hx_reset_bridge/`
- `DF = qualification/hcsn_reset_identification_20261204/dynamic_flux_qualification/`
- `DN = qualification/hcsn_continuation_20261205/dynamic_network/`
- `VAL = qualification/hcsn_validation_20261207_99105/hx_admissibility/`

下表 `HX/DF/DN` 行号可在 `951e...` 或 `efba...` 用 `git show SHA:path | nl -ba` 复核；`VAL` 用 `efba...`。

| 论文对象 | 实际文件、函数及起始行 | 保留的内容 |
|---|---|---|
| GBM 的对数 generator | `HX/native_source/theory/he_xiong_reference.py`, `RolloverCell.__init__`, L64；`_roots`, L87 | `q=r+premium`；`variance=sigma²`；`drift=r−delta−sigma²/2`，不是神经网络后续的空间 force |
| Eq8 债券价值 | 同文件 `passage`, L102；`bond`, L140 | 到达质量 `F`、折现到达 `G`、票息、到期本金、违约回收全部进入有限期限债券公式 |
| Eq12 自由边界 | 同文件 `__init__`, L76 | 用两个加权到达积分直接计算 boundary；对应 smooth-fit 方程的闭式重排 |
| Eq11 equity 的 cash flow | 同文件 `source`, L150 | `delta*B*exp(x)+bond(x)−[(1−tax)C+p]`，含 rollover cash flow |
| A7 等价解析 equity | 同文件 `_power_resolvent`, L153；`_passage_resolvent`, L159；`_equity_resolvent`, L168；`equity`, L178 | 用解析 killed-resolvent 积分实现 equity；`equity_gradient`, L182 为固定参数对 `x=log(V/B)` 的导数 |
| 实际双通道定义 | `HX/native_source/contract-edit/contract_edit.py`, `prices`, L15 | `Call=E(x)/B`；`Loss=[d_free−d(x)]/p`，其中 `d_free=amortized+terminal` |
| 特殊双平滑参数族 | 同文件 `smooth_contract`, L22 | 固定其他参数，解两个线性约束取得正的 coupon/principal，满足 `B=1` 与债券左右导数匹配 |
| 全状态网络建表入口 | `DN/model.py`, L12；`Network.__init__`, L52 | 导入 `DF/study.py`，调用 `geometry(grid)`；没有另写简化金融公式 |
| 建表进一步追踪 | `DF/study.py`, `geometry`, L37；`HX/study.py`, L19 | 导入桥接层，调用 `smooth_contract(.6,premium=.08)` 和 `prices(cell,x)` |
| 合法 equity 区域 | `VAL/gate.py`, `assess`, L28；`AdmissibleRolloverCell`, L62 | 区分局部 QVI 失败、充分可接受域与域外未证明；并非把所有正边界根都当合法 equity |

这里的第二通道是 **normalized credit loss**，不是普通 vanilla put，也不是 `F` 本身。设 `R=alpha B/m`、`p=P/m`、`c=C/m`、`q=r+premium`，则

\[
d_0=\frac c q+e^{-qm}\left(p-\frac c q\right),\qquad
d(x)=\frac c q+e^{-qm}\left(p-\frac c q\right)(1-F_m(x))
+\left(R-\frac c q\right)G_{q,m}(x),
\]

\[
C(x)=\frac{E(x)}B,\qquad L(x)=\frac{d_0-d(x)}p.
\]

`prices` 在 x<0 时使用即时清算 `d(x)=R exp(x)`。`smooth_contract` 又显式选择 C、P，使 `d_x(0+)=R`；因此这个**特定参数族的 credit-loss 延拓**左右斜率均为 `−R/p`。Call 的斜率为零。二者可以同时 C1，但其原因包括新增的合同参数约束，不能推广成任意 default probability 或任意 He–Xiong 参数都有“双 smooth-pasting”。

该固定研究实例的参数为

\[
(r,\delta,\sigma,\ell,m,\pi,\alpha)
=(.08,.02,.23,.08,1,.27,.6),
\]

\[
C=0.10811663121159082,\quad P=0.7453629947722588,\quad B\approx1.
\]

数值来自 `HX/results.json` 的 `financial_contract`，本次也从固定源独立求值重现；smooth-condition error 为 `5.55e−16`。它不是原论文 Table I 债务规模原封不动的使用，而是用于神经建模的受约束重标定。

## 2. 从价格函数到神经网络：真正新增的假设

`DF/study.py` L16 固定

\[
M=1.3,\qquad D_N=.004,\qquad a_0=.48,\qquad d=.05.
\]

`geometry` 在 L50 定义两个 active reward，在 L51 定义 force：

\[
R_C(x)=\frac{\max(C(x),0)}{1+\max(C(x),0)},\qquad
R_L(x)=\frac{L(x)^2}{L(x)^2+.03^2},
\]

\[
H(x)=x+.1C(x)+.6R_L(x).
\]

负 equity 的 `max` 仅用于被记录的极小舍入误差；L47 对小于 `−1e−10` 的 equity 直接报错。该剪裁不构成一般参数域的 QVI 修复。

`DN/model.py` 的 `rate` L82 定义实际神经漂移

\[
b_i(u)=a_0-H(x_i)-\frac{D_N}{M}u,
\qquad u=30\tanh(\mathrm{raw}/30),
\]

其中 `raw=W_in input+bias+W_rec output`，见 `forward` L125。这些项是新的神经动力学定义；原 JF 模型没有该 force、输入反馈、reset 混合、refractory 队列或这个饱和控制。

Scharfetter–Gummel 离散率为

\[
u_i=\frac{D_N}{h^2}\mathcal B(-Pe_i),\qquad
d_i=\frac{D_N}{h^2}\mathcal B(Pe_i),\qquad
Pe_i=\frac{b_i h}{D_N},\quad \mathcal B(z)=\frac z{e^z-1}.
\]

它是**每个 node 的同一 Pe 配对**，不是两张不同 face 上的漂移。最后一个向上率被置零，形成数值反射上边界；下边界吸收。证据：`DF/study.py` 的 `rates` L63；`DN/model.py` L90。

`HX/study.py` L23 固定 reset 支持 `[.15,.40,.65]` 与质量 `[.25,.50,.25]`；`DN/model.py` L17 使用 26 active nodes、`dt=.025`、两个 refractory queue slots。`step` L93 先作 implicit-Euler killed solve，再用最旧的 refractory 质量补回 reset 分布，并把本步吸收量加入队尾。该离散时钟并非原金融模型的解析时间传播，也不等于连续确定性延迟的精确 semigroup。

网络在每个 cell 内保存 active/refractory 全状态，跨 cell 的三个量是 refractory mass、价格构造的两个 active reward 均值（另有固定 scale/offset），见 `Network.__init__` L60 和 `forward` L125。**没有每步把 Eq12 的新 B 作为跨层消息传递。** B 与价格表在构造阶段固定。训练的 265 个参数是输入、bias、递归、readout、offset；`initialize` L43 可直接核对。

### 价格 generator 与神经 generator 的差别可以直接量化

原价格方程在对数坐标下使用

\[
\mu_H=.03355,\qquad D_H=.02645,
\qquad D_HE''+\mu_HE'-rE+g_H=0.
\]

新的神经算子对同一个 E 的方程残差为

\[
\mathcal R_N(x,u)
=[b(x,u)-\mu_H]E'(x)+(D_N-D_H)E''(x). \tag{*}
\]

在 u=0、x=.15,.4,.65,1 时，本次固定源求值得到 `(*)` 分别约为
`−.2903591, −.1278605, −.5880686, −2.0036667`，记录于
`price_generator_mismatch.json`。此处 E'' 使用原价格 ODE 计算。
这说明当前模型保留的是**精确价格特征及其形状**，并没有保留“它们仍是新神经动力学相应价值方程的解析解”这一更强性质。

可用以下只读源审计脚本重现四点结果；它从上述本地 Git 对象读取两个固定源到临时目录，不扩充持久化源副本：

```sh
python qualification/hcsn_boundary_mechanism_20261208/audit_price_generator.py
```

要取得后一性质，必须对新的 generator 与神经任务 reward 重新建立 backward equation，或者反向约束 generator 使目标价值场满足指定方程。本轮 generator compiler 是后一方向的局部算子工具，尚不自动使任意任务目标符合这些方程。

## 3. 对新 generator compiler 的原模型成员条件

任意正 birth-death rates 可属于一个扩展状态模型，但挂回上述固定 HCSN 需要全部满足：

1. **同网格、同拓扑。** 26 nodes、h=.05、下吸收、上反射 `u_n=0`；不能把上反射换成第二个吸收出口。原模型上侧 hitting field 为零，需同侧不同折现 probe，而非两侧同折现。
2. **同扩散。** 未被截断的每对率须满足
   \[
   b_i=h(u_i-d_i),\quad
   D_i=\frac{h^2(u_i-d_i)}{\log(u_i/d_i)}=.004,
   \]
   相等率取连续极限 `D_i=h²u_i`。上端只有 d_n，不能凭一率同时辨认 drift 和 D；给定 D 后可解单调 Bernoulli 方程。
3. **同空间 force 与单一 scalar control。** 每个 node 反算
   \[
   \widehat u_i=\frac{1.3}{.004}\,[.48-H(x_i)-b_i]
   \]
   必须全部相等，且落在控制范围内。固定 D、反射拓扑仍不够：任意逐点编辑 b_i 通常违反这一条件。用同一个 u 重新生成全部率，包括上端未保留的 Pe 和实际 down_n，才完成该项检查。
4. **同输入/反馈参数。** 对多个输入与状态实例，还需同一组 W_in、bias、W_rec 实现
   `30*atanh(u/30)=W_in input+bias+W_rec output`。有限权重要求严格 `abs(u)<30`。每个实例单独可达不等于存在共享连接权重。
5. **同状态与时钟。** 原 reset 支持/质量、refractory 队列、implicit-Euler 时间语义、特征 scale/offset 均要保留，或者显式作为模型变更重新验证。连续 generator 的折现 field 与离散 clock 的 field 不能直接混用。

如果扩大为可编辑金融参数族，还要由同一 admissible 参数组重新生成 Eq12、A7、loss 与 force，并重新验证 `smooth_contract`/QVI 条件。若 B 发生真实移动，则还需要本轮 `boundary_transport/` 所处理的全状态运输。

`efba...` 已有 `qualification/hcsn_rollover_audit_20261206/birth_death_compiler/compiler.py`：`BirthDeathRiskCompiler` L50 已绑定原 force、reset、clock 与 FP32/FP64 对照；`compile_single` L142 已做 bounded scalar control/bias 的风险反解。新全场逐行 compiler 应表述为对**空间率场识别**的扩展，不能称仓库此前完全没有 generator-level 风险编译。

还须区分两类 target：新全场 compiler 的 probe 是无限时域折现到达 field `E[exp(−q tau)g(exit)]`，满足齐次 Dirichlet 方程 `Qf=qf`。现有 equity 有 running cash flow，固定 m 的债券/loss 含期限导数。**不能把现有 Call/Loss 表直接当两份齐次风险 probe。** 若编译这两种价值场，需要正确的 source term，或把期限加入状态。

本轮进一步增加独立 `known_source_compiler.py`，在给定完整 field 与独立已知 source 时编译 `Qf=qf−s`，同时支持 reflecting cap。`KNOWN_SOURCE_COMPILER.md` 明确推导：债券 `s=c−partial_tau d`，normalized loss `s=−partial_tau Loss`，equity `s=净现金流`。这关闭了**已知 source 条件下**的非齐次逆算子缺口；不声称已得到实际金融场的离散 SG 完全拟合、source 监督或多模态任务的目标场。

## 4. 主线 phase 实现的单独边界

主线 `codex-rs/hepta-neuron/src/hcsn_pen_phase.rs` 的 `load` 在 L113 读 1025×2 表，只验证端点与单调；`predict` L162 插值，L174 用两通道 gains 构造 signal，L178 把 drive 限制到 `[.15,1.85]`，L179 开始确定性 leaky phase 积分，L181 检查阈值 .5 并 reset，L194 输出 `z+2v+.2*bump`。

这是固定阈值 phase 模型，不是上述 26-node 概率状态网络，也不是运行时求 Eq12 的自由边界模型。`fixtures/hcsn-pen-phase-v1.md` L3–L4 指向的旧 producer 现已从固定提交 `bba0205d677fb42bbecf570df7d08dc55883b30b` 取回并核对：

| producer 层 | 固定源函数与行号 | 实际对象 |
|---|---|---|
| `deep-native-direct/native_contract.py` | `RolloverCell.__init__`, L68/L90；`bond`, L152；`_equity_resolvent`, L180；`equity`, L190 | 解析内生 B、Eq8 债券、与 A7 等价的 killed-resolvent equity |
| `finite_link.py` | `price`, L28–L32 | equity 原值；`amortized+terminal−bond` 为 credit loss 原值 |
| `gpu_pen/build.py` | `build`, L13–L19 | 在 log-margin `[0,.65]` 采 1025 点，分别按端点仿射归一化为上升 equity/下降 loss，转 float32 |
| `pen_phase_reader/qualify.py` → 主线 fixture | `runtime/TABLE_SOURCE_LINEAGE.json` 完整 source graph | 将离线表随 checkpoint 打包；主线只作插值与 phase/reset 推进 |

上表 `native_contract.py` 的原 git blob 为 `76ee56692d6a4b376cab94b26ba666ff27cabe32`；七份精确源快照在 `runtime/lineage/`，完整 SHA256、git blob 与原 URL 在 `runtime/TABLE_SOURCE_LINEAGE.json`。`runtime/verify_phase_table_lineage.py` 从这些源重生表后，2050 个 float32 与主线 fixture **逐字节相等**，最大绝对误差 0；表 SHA256 为 `6ccc0c2ba1dbf4293d43ba91918a4b8ae9c1467779869ca77db08335e9b704fb`，该 producer 的 B 为 `67.44151539060368`。结果保存于 `runtime/TABLE_REGENERATION.json`。

因此，主线表的完整 HX 解析来源已确认；保留的区别是**离线金融值表与在线神经状态方程的职责不同**。这项 lineage 验证本身不是新的 PDE 正确性证明。主线 phase 方程的已验证代数性质见 `runtime/PHASE_ALGEBRA_AND_INTEGRATION.md`。

## 5. 保持同 generator 的可比较路线及解析边界

可以另建一个严格比较臂：在每个输入 block 内固定一组 admissible 金融参数 theta_k，并令 active 对数状态使用**这同一组**

\[
\mu_k=r_k-\delta_k-\sigma_k^2/2,\qquad D_k=\sigma_k^2/2.
\]

在该 block 内采用固定 boundary/reset margin/refractory contract，便可同时使用该 frozen generator 的 Eq8/Eq12/A7 特征与 exact first-passage/renewal kernels。这会移除当前价格 generator 与神经 generator 的差异，但还必须区分以下三个层次。

**第一，局部方程一致，不等于网络全生命周期 value 一致。** A7 是假设参数将保持不变、并在 default 后终止的无限时域 equity；Eq8 的债券也对剩余期限有自己的边界条件。未来 block 改变参数、有限 block 终值或 default 后继续 reset，都改变全局 valuation 问题。相同 drift/diffusion 只保证局部 differential operator 一致，还要有相同 reward、terminal value 和 intervention condition 才能直接称为同一个 value。

例如，固定 reset 到 a、refractory d、reset cost K，且 refractory 期间没有 running reward 时，循环价值必须满足

\[
U(b)=-K+e^{-rd}U(a),
\]

而原 A7 满足 `E(b)=0`。一般加上 reset 后必须重解此条件。可以刻意选 `K=e^(−rd)E(a)` 使原 E 满足该接口，但这是一个额外受约束的 cost 设计，并不自动等于神经任务的目标。

**第二，单点起始的解析 count 不是完整状态更新。** 对固定 generator、固定正 reset gap g 和 d>0，已有理论给出

\[
M_\theta(t;x)=\sum_{k\ge0}F_\theta(t-kd;x+kg),
\]

只含有限个非零项。若输入 block 开始时已有 active law p(dx) 与 refractory-age law q(dalpha)，正确计数是

\[
\int M_\theta(t;x)p(dx)
+\int M_\theta(t-d+\alpha;g)q(d\alpha),
\]

并计入本次 boundary transport 的即时事件。正确的 active density 下一步是

\[
p_{\rm next}(y)=\int \rho_\theta(t;x,y)p(dx)
+\int \rho_\theta(t-d+\alpha;g,y)q(d\alpha),
\]

这里负时间的核按 0 处理，零时间核是 reset 位置的 Dirac 质量；尚未释放的质量继续留在 refractory-age law，不能加入 active density。新的 age law 还要由整段 firing flux 及未释放年龄队列构造。`rho_theta` 有已推导的有限项点初值表达，但**对一般输入分布的这些积分依然存在**。

有限原子初态可以对解析核作有限加权求和；下一 block 的 active state 通常已经有连续密度。单个 Call 均值、Loss 均值或 mean margin 不足以传递该状态，旧 `STATE_CLOSURE.md` 已有明确反例。特殊输入与分布族可能继续解析积分，但本仓没有证明对任意多 block、reset 与参数改变存在固定维数、固定成本的闭合表示。数值 quadrature、有限体积、谱展开、混合压缩或可证明闭合的受限族，仍须明确选择并评估误差。

**第三，边界与耦合变化须按物理时间处理。** 本轮 `boundary_transport` 精确处理 block 接口上的瞬时 boundary jump，保留 active/refractory 全态，并对正则密度提供正确梯度。若 block 内 boundary 或输入连续变化，常系数到达公式不能直接套用；需要 time-dependent PDE、受控过程求解或有误差分析的时间分块。把耦合输入固定在 block 开头属于 sampled-data 网络定义；若声称它精确求解连续反馈网络，则还缺一层逼近/收敛论证。

| 比较路径 | 可以精确保留的对象 | 跨 block / 全网仍需完成的工作 |
|---|---|---|
| 当前空间 force 网络 | 冻结金融价格特征；指定 SG 离散递推 | 价格 generator 与实际 generator 不同；网格/时钟误差、任务收益与梯度优化 |
| 同 generator 的常系数 frozen blocks | 局部价格 ODE/PDE；固定 block 的点初值到达与 renewal kernels | full active/age state 的积分推进与运输；原子例外；未来参数/终值对全局 value 的影响 |
| 真正的全局价值一致网络 | 采用实际 generator、reward 与 intervention/terminal 条件的 Bellman 方程 | 跨 block backward matching 或控制 HJB/QVI；一般没有原 A7 的单次闭式替代 |
| 全场 generator 编译 | 给定兼容全状态 field 后的局部率反解；固定图上的 forward 一致性 | 取得任务需要的 field、source/期限条件、参数族成员性与全网目标的 credit assignment |

因此，这个常系数比较臂有真实价值：它能检验金融局部解析结构本身，以及 exact event kernels 对离散误差与优化的作用。它本身不构成“全网一次解析更新”或“从终端标签直接无 BP 得到所有权重”的证明。

## 审计口径

以上是固定提交的实际 source graph 与方程对应，不是对所有 7,400 个分支逐行完成审阅的声明。本文只读既有实现；本轮没有修改原价格源码、旧 force、现有 checkpoint 或部署路径。
