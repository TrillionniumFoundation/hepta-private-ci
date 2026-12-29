# 同一真实图的 J 与四质量梯度列：实现与边界

## 1. 本片实际补了什么

本片有两个不同的可执行 Python 端口。它们都复用已发布 Joint R1 完整源码，MF 为
`a293a7dc5233ed8d21eb196d7de9b07366ed5496bf2db4ea1b9c602701f055e4`。

- `gain_columns.JointFiveColumns`：消费一个真实 JointStepPrimitive context，保留同一四 candidate，产生五列局部 VJP。它覆盖 raw-gain、八生成块及 parent physical/raw/output 边界。
- `full_live_columns.forward_and_columns`：在原 N2 真实生成图上新做一次原 C0 scalar forward，给出 J 与四 H 的完整反向，直到已保存 embedding 输入。它复用原 MM4 生成/物理/actor/initial/input 各反向，并非把 gain-flow 假接成原 overwrite graph。

原 gain primitive没有 C0、actor、context CE，且 physical 为恒等。原 N2 图的 paid branch 仍是 overwrite 语义。本包没有声称二者已有同一生产前向。将 gain-flow 插入新的递归控制图，还必须有对应真实 forward 与每条边的身份、费用、state/raw/output tape。禁止只换反向代码而保留不相容的前向。

作者只读源、恢复 ZIP、核身份和 AST/compile；没有运行任何候选函数、native、VJP、FD、codec、目标评分或 encoder。

## 2. 为什么不能调用旧 reverse 五次

旧 `JointStepPrimitive.vjp` 在 finally 清空 context；旧 `mm4_live_reverse.pullback` 在开始反向时将 `live.reversed=True`。重置这些标志或把旧 native 字典伪装成新 handle 都不合法。

新局部端口把原 context 的所有权移动到一次五列事务，旧 producer 的 context 立即清空。不复制 candidate，不重做 forward，不恢复已结束会话。开始事务后任何失败都永久消费此 ticket，保留完成列和首错。

新 N2 端口只在 J 列调用原 native pullback，总计八次；H 是外部路径质量 CE，根本不经过 C0，故没有额外 native VJP。原八个句柄每个只用一次，不依赖服务是否允许对一个句柄重复 VJP。其余 NumPy 反向函数对原 tape 只读、分配新 cotangent；它们未设置消费标志。对这部分才按同一 primal 重复五个不同 seed。

这不是并发安全 API。生产外层须在事务期间独占 owner、图和 provider 原件；禁止另一个线程更改这些数组、价格或 support。

## 3. Raw/output 两类边不能折叠

设选中坐标的实际新分支为
\[
a_m=1-\exp(-g_m\tau),\qquad
R'_m=(1-a_m)R_m+a_m C_m,\qquad O'_m=\phi_m(R'_m),
\]
文本的 \(\phi\) 为恒等，数值模态为 tanh。physical state原样 carry；candidate由同一实际 parent cache 计算。本端口要求所有 \(g_m>0\)，不宣称零 gain 的源分支具有同一 ambient 导数。

给独立输出/raw seed \((\bar O',\bar R')\)，在选中坐标
\[
b=\bar R'+\phi'(R')\bar O',\quad
\bar C=a b,\quad \bar R=(1-a)b,\quad \bar O=0,
\]
\[
\bar g=\tau e^{-g\tau}\langle C-R,b\rangle,\qquad
\bar\tau=\sum_m g_m e^{-g_m\tau}\langle C_m-R_m,b_m\rangle.
\]
未选中坐标实际是 \(R'=R,O'=O\)，因此必须分别取
\(\bar R=\bar R',\bar O=\bar O'\)。不能把整张 output seed 先乘 tanh 再当作 raw carry。

文本 parent 的合法状态约束是 R=O。返回两个 ambient bar 后，合法方向满足 dR=dO，方向导数为两项之和；不能丢掉其中一个。数值 product-state 可有独立 R/O 方向。原 V1资格的 `with_raw` 会重算选中输出，它对应另一个受约束方向，不能作为本 product-state 的任意坐标扰动器。

四 candidate raw bars分别经过原 `h2_raw.candidate_raw_pullback`。四 feature bars求和后，每列恰一次 `learned_mass_readout.pullback`。直接 physical carry 与该 readout state bar相加。这里使用的是 raw candidate，不再乘候选 tanh。原 forward实际已计算的候选 tanh 仍付全额；新接口不改费用、不声称按 gain 节约计算。

本端口给八生成块 bar、gain、duration与完整 parent边界；drive/critic、固定 head 参数及 encoder 参数不在这条局部被消费路径中。readout 权重仅给原函数诊断，不在本 profile 更新旧23块。要越过 warmup/root，必须接它们自己的真实历史 tape，而不是把 parent当作初态。

## 4. 五个目标的精确定义

J 保持原 `mm4_live_reverse.forward` 的 raw negative-exponent CE、同一两原子 C0、ETA=4、逐行原费用。此处不改成 normalized J，不抹去保存机器 log-mass 的偏移。所有价目规则在两行必须一致；不同 visible_count 引起的实际费用可以不同。

四 H 是新增且显式声明的约束指标：
\[
H_m=C_\eta^{\mu}\!\left(
 C_\eta^{\pi_i}\left[
 h_{i0m},\
 C_\eta^{(1-p_{ia},p_{ia})}(h_{ia-m},h_{ia+m})
 \right]\right), \quad\eta=4.
\]
这里每个 \(C^\ell\) 是 normalized CE：
\[
C_\eta^\ell(q)=-\eta^{-1}
 \{\log\sum_a e^{\ell_a-\eta q_a}-\log\sum_a e^{\ell_a}\}.
\]
它是同一 actor和event law下、单模态 gross质量的路径CE，现金费不再次扣入 H。可行性/预算仍须单独核真实全路径费用。H是新的规范指标，不冒称旧 scalar external CE 已包含四个独立质量返回。后续若用户要 mean质量、CVaR或不同η，应另定义，不静默换这里的函数。

固定η下，嵌套normalized CE与同一条件路径law的单层CE相容；原 J 的非线性 C0没有这条指数 tower 等价。因此本包H不能直接取 J 的四组 children权重当梯度。

H的 provider每个实际终端必须提供四个精确 Fraction值、四个定义身份、value source身份、output身份和每个模态的梯度范围声明。共有两行×九终端=18份。没有这些原件便拒绝，不从旧 joint quality猜四质量。

三种合法范围如下。

| kind | generator边 | 可声称的内容 |
|---|---|---|
| retained_hard_constant | None | 当前保存 hard 值不随参数变化；仅条件策略/law及其它显式图边 |
| declared_smooth_quality | 四完整连续输出梯度 | 明确给定的光滑质量函数 |
| declared_hard_lower | 四完整连续输出梯度 | 声明的下界函数；其上升不是 hard质量上升 |

所有类型都禁止 `hard_gradient=True`。真实 codec的 argmax/round/长度/离散评分闭包没有在这里实现。源中 definition/source hash是绑定入口，不是对 provider数学正确性或目标授权的自证。外层仍须独立审核原 provider与原值来源。

## 5. Actor/value双路径

令 \(\pi=\operatorname{softmax}\ell\)，
\(\omega_a\propto e^{\ell_a-\eta q_a}\)。则
\[
dC=\sum_a\omega_a\,dq_a+
 \eta^{-1}\sum_a(\pi_a-\omega_a)d\ell_a+
 {E_\omega q-C\over\eta}\,d\eta .
\]
对 raw log-mass CE，log-mass bar是 \(-\omega/\eta\)，再通过实际 log-softmax时仍须累加它的归一化路径。费用即使固定，仍改变 \(q\) 和 posterior，不能先算无费posterior再统一补价。

若同一 q同时进入 logits=\(\alpha q\)，
\[
\nabla_qC=\omega+(\alpha/\eta)(\pi-\omega).
\]
\(\alpha=\eta\) 时退化为 \(\pi\)；\(\alpha>\eta\) 可以有负分量。固定策略的单调/非扩张结论不自动适用于这个耦合映射。`ce_columns.shared_value_pullback`只对 normalized CE实现这条公式；它不是声称实际 MM4的 critic估值就是 native action value。

实际原N2中，critic估值只用于策略，真实 action value来自终端/C0。二者仍共享 state/readout/input/上游参数。`full_live_columns._row`先保存策略路径返回，再将 generator、event law、C0、critic的 feature/state bars相加，最后一次 root readout、initial和input反向。不会将固定π VJP冒充完整 actor学习，也不会把同一共享参数的两条贡献择一保留。

η与 policy inverse-temperature均按原 profile固定。模块只提供η诊断式，不把它作为训练变量。若以后令 logits=ηm且同时训练η，必须再加 logits对η的链；不能只取上式的固定logit偏导。

## 6. C0、状态依赖偏好和后置费

本仓负风险号为
\[
(1+\rho)y+\kappa y^3=m-A\tanh^2 Z,\quad v=y-c.
\]
因此
\[
dv={dm-A R'(Z)dZ-R(Z)dA-y\,d\rho-y^3d\kappa
       \over1+\rho+3\kappa y^2}-dc.
\]
原 native adapter的 feature/full_state已含固定偏好映射 \(\psi(s)\) 的链。固定映射权重不意味着固定数值ρ、κ、A；改变 state仍改变它们。本包只加原 pb.full_state一次，coefficient bar另列诊断，不再乘一次偏好Jacobian。

同一 kernel p同时改变归一law和native increment的两条链，仍由原 adapter处理。外部H的两原子 CE 则按实际 event p传播
\[
\bar p=-\bar\ell_-/({1-p})+\bar\ell_+/p.
\]
这些 payoff branch的physical trace来自原sign drive，不把native increment另塞进未消费它的物理图。

同一价格的后置 current/dynamic/critic费用不穿越不属于它的inverse重扣。子终端费作用在children处，外层critic费作用在row处。新模块的J完全沿原位置。固定ν是外部偏好，不是可自由提高输出值的trainable reward head。若希望冻结中心实际ρ、κ、A而不是固定ψ映射，那是另一个目标，必须更换forward及其定义，不能只把pb.full_state置零。

## 7. Embedding边界和训练容量

两条 embedding路径必须合并：input fusion路径，以及initial Walsh场直接使用embedding的路径。`full_live_columns`返回它们的和，绑定原input tape身份。event law、paid physical inputs和critic/readout的上游链均在此前汇总。

该embedding是原4×768 unit-F32字精确提升到F64的输入。此处没有 foundation encoder 的真实forward tape、原始raw embedding、归一化反向、量化/混合精度语义或encoder参数VJP。返回embedding cotangent不是“完成encoder训练”。

`parameter_columns.new11_columns`输出16255×5矩阵：八生成块16120词、drive20、critic115。旧23块梯度在完整返回中是诊断；此接口不会自动把它们或冻结kernel加入optimizer。矩阵是F64求得的实数表达式VJP近似值，不是已证明的真实Jacobian区间。质量向量QP所需统一误差、共同segment界与hard接受原件仍缺，`uniform_gradient_error_bounds=None`，不能将浮点词转Fraction后宣称误差为零。

## 8. 验证义务与实现出口

同一固定primal的VJP对seed线性，这是多列反向的依据。前提是同一平滑分支、实际tape一致、support/positions/mask固定、原物理与偏好导数有效。Floor/deposition边界仍沿原源选择的分支；不因此得到全域经典可微。

固定资格仅检验两个出口：

1. 一份真实positive-gain context：四个目标无关线性raw/output/state probe，Jprobe为四者之和；5列共享同一primal，核逐字段线性关系。它不是任务J/H，不运行FD，也不证明所有方向精度。
2. 一份已准入原N2完整生成图：新明示affine诊断终端与四质量，8次新LINEARIZE、8次新VJP、完整五列反向和16255×5布局。它证明接口能闭合的范围仍须由未来实际原件决定；有限数组/计数本身不是数学导数证明。

上述函数已写，尚无host准入/normal/actual。旧实际Joint成功、原full-pullback资格和本源审核不能替代这次五列实际。真正任务训练需要实际质量provider、对应图与独立硬输出比较；这三项缺失时不得自动更新或接受新权重。
