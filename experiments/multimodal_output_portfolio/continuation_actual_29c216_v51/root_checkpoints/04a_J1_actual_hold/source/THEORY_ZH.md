# J1：同父状态、共同事件的四模态联合配置

## 1. 这一新问题是什么

本包把四个配置量同时放进真实物理驱动与 raw-flow，而非从四个已完成单动作中抽签。固定一个原开发观察、一个原 owner、一个真实父状态与一个共同事件 law；负、正事件各生成一个完整的四模态 child。每个 child 都运行四个完整 candidate，再把两份 child continuation 送入**同一个 C0**。没有把四个旧 C0 相加，也没有把四次单动作费用按 gain 比例缩小。

这仍是独立、有限的一步控制族。四个 r 是驱动幅度和 raw-flow 强度，不是经测量校准的 CPU 配额；每个 r 都严格为正，因此全部四块必算。它落实联合生成动力学的一块接口，不构成连续时间 Merton 全局配置求解器、在线部署器或跨输入训练结果。

固定输入为原 ordered row 0（packet identity 见 `j1_contract.py`）；原两行 F 完整来源都接受身份核验，但只对 row 0 生成新图。原 23 个 base 块、kernel、11 个生成/critic 块及 16,255 个 owner 词保持不变；不重新执行 foundation 或 projection。两端点只允许四维 r 变化。

## 2. 外生 PreferenceSnapshot 与效用定义

新的固定系数是

\[
 \rho=1/16,\quad \kappa=1/32,\quad A=1/8,\quad \eta_H=4.
\]

这些数是精确 dyadic F64 词；线性系数取实际 `RN64(1+rho)`，本组恰为精确 17/16。整个定义、系数词和 SHA 均进入实际证据。系数不读状态、不依赖 owner、不训练，也不继承原 `psi` 的值或梯度。它们是本研究预先选定的评价参数，**没有用户偏好校准证据**。

既有偏好切口结果提示“固定映射仍随表示改变偏好值”与“生成质量改善”不同。本包因此以同一新固定偏好比较 before/after；不把旧状态依赖 psi 的 J 当作基线，也不把新目标上的提高解释为旧目标、外部质量或偏好校准提高。原正在运行的 iterative J 及其接受规则完全不改。

硬终端使用原已曝光训练 target law 和原 `media.exact_reward`：四个精确有理质量为 \(h_m\)，联合终端为

\[
 U=\tfrac12\left(\tfrac14\sum_{m=1}^4h_m+\min_m h_m\right).
\]

不能把这个硬 codec、argmax 或字节评分当作可微。用于 proposal 的原 `SmoothTerminal` 是另一条已定义的 SSE/softmin 输出函数；它只给同点平滑代理的导数。

## 3. 一份父状态与一个共同事件

原 root/common-static 实际产生完整 state、raw、output、cache 和 encoded input。原 critic 算一次、保全并收费，但其五个输出不作为联合配置器；本包不声称旧 critic 对新动作族充分。

原 actor 提取当前父状态特征，原 kernel 在固定 template 1 上给共同正事件概率 p。只计算一次 law；两个事件共用它，两个端点也共用它。该 law 不随本次 r 变化。raw weights 是实际词 \(w_- = \operatorname{RN64}(1-p),w_+=p\)，两原子增量是实际词

\[
 x_-=-\sqrt{p/(1-p)},\qquad x_+=\sqrt{(1-p)/p}.
\]

原 wire 门仍要求 p 在 [1/16,15/16]、q 的位等于实际 1-p、两增量异号、child utility 在 [-.35,1]。原 `ContinuationBox` 与 `whole_box` 正性门均保留；不把超出这些条件的一般 C0 反例说成本 profile 已准入的负 child adjoint。

## 4. 真实共同驱动与 raw-flow

令原四组驱动参数为 \(D_m\)，固定常数为 OFFSET 与 DELTA。对共同事件 \(s\in\{-1,+1\}\)：

\[
 o_{m,s}=\mathrm{OFFSET}\tanh(D_m+s\,\mathrm{DELTA}),\qquad
 e_s(r)=e+\sum_{m=1}^4r_m o_{m,s}.
\tag{1}
\]

encoded e 只加一次。两个 child 都从同一个原父 full state 的独立副本开始；各以 \(e_s(r)\) 保持输入运行原 16 个 `q.step`，接实际 readout/head 得到该 child 的 cache。共同事件不是四个独立事件的事后平均。

随后用实际 child cache、原 parent raw/output 和原 owner 建立新的明确 carrier；不构造旧 `modal.Frame`。每个 child 的 `ActiveStep(mask=15)` 实际调用四个 candidate。对某个已选坐标：

\[
 R'_{m,s}=R_m+a_m(r_m)(C_{m,s}-R_m),\qquad
 a_m=1-\exp(-r_m\tau),\quad\tau=1.
\tag{2}
\]

text 保持原无激活输出；numeric 的被选输出用实际新 raw 的 tanh，未选 raw 与 output 各自沿 product-state identity carry。candidate 自身与原 head 已实际计算的 tanh 仍算入离线工作，不能说只算最终一次 tanh。

控制域在首次执行前固定：

\[
 r^0=(1/4,1/4,1/4,1/4),\quad
 |r_m-r^0_m|\le1/64,\quad \sum_m r_m\le1.
\tag{3}
\]

所有 r 均至少 15/64，因此本实验没有 active-mask 切换，也没有 r→0 后免除整块费用的情形。

## 5. 一次共同 C0 与费用位置

令 p 的实际 raw 权重在 native 内按原契约归一化；native 从两组实际 continuation 词给 mean \(\mu\)、协方差 C 与回归 \(z=B/C\)。不把 F64 的 C 强制设成 1。

每个 paid child 的精确硬联合值先减共同 terminal fee \(c_T\)，再提升为实际 F64 utility 词。原 finite cubic search 计算 y：

\[
 (1+\rho)y+\kappa y^3=\mu-A\tanh^2z,\qquad
 J_{\rm joint}=y-c_O.
\tag{4}
\]

外扣费用与进入逆函数的 terminal fee 不可互换。记原 P=1/2000、原 emit 词精确 Fraction 为 E、原 refine 词精确 Fraction 为 F，原静态总费减掉 emit 为 G：

\[
 c_T=4P+E,\qquad c_O=G+P_{critic}+P_{entry}+F,
 \qquad c_{Stop}=G+P_{critic}+E.
\tag{5}
\]

因此每条 paid path 收四个完整 candidate/flow 的固定 tariff，和 r 大小无关；物理 refinement 只收所选 joint branch 一次。该 frozen tariff 不是硬件测量。原 `paid_prefix` 在 ActiveStep 中用于预留最终完整 path 费用，包含末端 emit 预留，不表示 emit 已在那一时刻执行。

实际枚举两个 child、Stop、反向、目标评分、QP 与保全所耗工作另计。它们不能用一条部署 path 的费用掩盖。共同前缀、actor/kernel 均为本离线完整求值实际执行；这里没有实现在线 Stop 提前结束或真实路径抽样。

两个端点都真实 serialize Stop 并评分；其 payload、输出 identity 和精确 hard 返回必须相同。定义

\[
 J(r)=\max\{U_{Stop}-c_{Stop},J_{\rm joint}(r)\},
\tag{6}
\]

词值相等时选 Stop。四个 H 只报告该选中动作的 gross 质量：Stop 取其四个硬词；joint 取共同事件 law 的 eta=4 归一 CE。两 payoff 词相等时直接返回共同词，law 导数若被请求则为零，避免两个舍入 CE 相减；不裁剪不等回报。

## 6. 同点完整平滑反向

平滑 proposal 的两组 \(\widetilde U_s\) 来自同一真实 child 输出及原 SmoothTerminal。它们减去同一个 \(c_T\) 后进入另一个明确标识的 C0。没有将 hard 评分替换成 smooth 接受指标。

对隐式实数表达式，设 \(D=1+\rho+3\kappa y^2>0\)、t=tanh z，则

\[
 \bar\mu=\bar y/D,\qquad
 \bar z=-2A t(1-t^2)\bar y/D.
\tag{7}
\]

原 native VJP 给 ambient raw-weight、increment、utility bars。p 的完整链式为

\[
 \bar p=\bar w_+-\bar w_-+
 \bar x_-\,\frac{x_-}{2}\left(\frac1p+\frac1{1-p}\right)
 -\bar x_+\,\frac{x_+}{2}\left(\frac1p+\frac1{1-p}\right).
\tag{8}
\]

wire 的 q=1-p 门与 ambient raw-weight VJP 是不同层次。本式把约束 law 的链式补上。概率通过真实 kernel 回传到父特征/encoded；本次 r 不控制父 law，因此这条路径不额外进入四维 r 梯度。它仍作为完整 owner/embedding 诊断保留。

每个 child 的 utility seed 只乘一次：先乘 SmoothTerminal 的 output gradient，再消费该 child 原 live ActiveStep 一次。其输出分成 generator、parent raw、parent output、parent physical、gain 与 duration bars。

物理反向是原 `q.pullback`；16 个 held-input bar 求和为 \(\bar e_s\)。由式(1)：

\[
 \bar r^{drive}_m=\sum_s\langle\bar e_s,o_{m,s}\rangle,
 \quad \bar e=\sum_s\bar e_s,
 \quad
 \bar D_m=\sum_s r_m\,\mathrm{OFFSET}\,
 (1-\tanh^2(D_m+s\mathrm{DELTA}))\odot\bar e_s.
\tag{9}
\]

由式(2)产生 \(\bar r^{flow}\)，最后只相加这两条 r 路径。两 child 的 parent state/raw/output/feature/encoded bars 先合并，再调用一次原 common-prefix pullback：四个 common candidate、一次原 root readout、一次 initial、一次 input。embedding 端点为 input+initial，foundation 参数梯度为 None。固定外生偏好没有 psi 反向，未使用的 critic 输出没有伪造梯度。

这证明的是所声明平滑实数表达式的同点链式与源码接线范围。原 F64 计算、finite root-search 程序、hard codec、argmax、byte metric 都没有因此变成可微，也没有在作者端新增 FD 或科学调用。

## 7. 一个精确小 QP，仅作为 proposal

把返回的四个有限 F64 g 词精确解释为有理数。预先限制 maxabs(g)≤2^20，非零时除以精确 maxabs(g)，全零才取尺度1；逐坐标按 nearest-even 量化到 **2^-40** 网格。原 g 词和有理值、原 norm、归一尺度、归一化精确向量、逐项量化误差与 proxy 全保留。

这保证任意非零有限g至少一项归一后恰为+1或−1，该项量化不变，所以“非零g被量化成全零proxy”不可能；每坐标误差≤2^-41，源码精确核这两项。它不保证存在可行共同上升方向：例如正的共同梯度与活动总预算仍可能使最优r保持中心。小norm被归一放大只是固定proxy策略，不证明真实目标对大相对位移平滑；trust和实际硬端点门仍必需。

固定 proximal step 为 1/16，因此代理曲率是 16I，而不是 1/16I。解：

\[
 \max_{r\in K}\quad (16r^0+\widehat g)^Tr-8\|r\|_2^2,
\tag{10}
\]

K 就是式(3)。它等价于忽略常数后的 \(\widehat g^T(r-r^0)-8\|r-r^0\|^2\)。复用 bb681 原 exact solver 的 162 个有限面与独立 KKT verification；曲率是预先假设，不是当前模型 Hessian 的估计。精确 KKT 只验证这个代理的全局解。

精确有理解转为 F64 后，如 rounded word 超过原正有理数，则最多向下一个 nextafter。重新以 exact word fractions 核 box、sum≤1；不得用近似比较放行。另用原未量化 g 计算

\[
 d=g^T(r_{word}-r^0)>0.
\tag{11}
\]

不通过就把候选设为 r0，仍执行第二个完整硬端点，以保留固定矩阵。式(11)只是同点平滑词方向过滤，不证明任何有限步 hard 改善。

## 8. 有限实际词单调命题

两次硬求值必须在同一输入、原 owner、新外生偏好、law、target law、费用位置和 Stop 规则下完成。候选合格且精确 F64 词差 J_after−J_before>0 时接受，否则保留 before。于是本次选择后的**已实现词值 J 不下降**；若接受则严格上升。

该命题只用两份实际词和选择规则，不需要声称 g 是 hard 梯度，也不需要代理 Hessian 是真 Hessian。它不保证 strict word 差对应某个统一实数参考的正差，不保证超出两点的单调性、泛化、偏好校准或全局动态最优。四 H 逐项非降只报告，不作为用户全局 NDU 目标的必要约束。

若 Stop 持平区、代理与 hard 不一致、硬量化无变化、QP 方向过滤失败、费用占优或真实 joint J 降低，合法结果就是 HOLD。不会改步长、换 target、换输入、再挑支持或自动重试。

## 9. 与真正连续 portfolio 的关系

本包已有“同时配置进入真实联合 forward、共同风险进入一次递归效用”的最小结构。仍缺连续时间/多步预算状态的策略、联合噪声模型识别、路径抽样部署、非同温风险/偏好校准与全局状态充分性。

在更一般受控联合 SDE/HJB 中，只有真实联合漂移/扩散和预算代价进入同一 Hamiltonian，曲率/互补收益/协方差才可能给内部配置。一个共同事件因子只提供有限秩风险耦合，不自动使四维 Hamiltonian 严格凹。当前 QP 的 16I 不能被当作这种识别结果。旧 categorical π 的熵混合也不能被重新命名为该联合动力学。

本包的下一证据应是实际两端点、完整双路径反向原件、代理 KKT 与接受/拒绝；若之后研究多步，必须另定状态、预算、停止/重置、共同 law 和完整费用，而不是外推本次 N1 一步结果。
