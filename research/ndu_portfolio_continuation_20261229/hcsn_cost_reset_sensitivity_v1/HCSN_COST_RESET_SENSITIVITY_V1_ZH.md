# 连续 HCSN 的真实费用与事件 reset 灵敏度：最小可证条件 V1

状态：SOURCE_ONLY。本文只读冻结源码并作精确实数推导；没有导入模型、读取权重/像素、运行信号或数值夹具、求根、训练、采样事件或执行新资格。原 Δ=1、八个 generation 槽加一个 setup 层及既有收费结果不变。本稿给出条件与导数，不宣布真实连续 HCSN 控制已经闭合。

## 1. 源码首先把三种 event 和三种时钟分开

本次完整读回的七份 basis 原件及 SHA 在 SOURCE_PINS_V1.json 中。S1 是 13,012 B 的 upstream_model.py（3e9df1af…），S2 是 video_adapter.py（6e00ef92…），S3 是 patch_models.py（41972e4c…），S4 是 forward_meter.py，S5 是 budget_types.py，S6 是 durable_bridge.py，S7 是已审 HCSN mean-generator 稿。另复用 S8 已审连续有限 NDU 稿及其独立审阅 S9。这里的文件名只是本地只读副本名，原件身份未改。

| 源码量 | 实际定义 | 不能据此声称 |
|---|---|---|
| S1 `flow_from_preact.events` | (h\int_0^\Delta a(s)ds) 的闭式、每单元期望计数 | 本次运行采样的整数 spike 数、真实 reset 次数或已识别的随机条件核 |
| S2/S4 资源 `events` | stem 输入的 `batch × sequence_length` 整数计数 | 对上述连续期望计数积分后的计费 |
| S3 `events(frames)` | 64 个 patch 的像素/坐标特征张量 | 随机事件流或 reset 日志 |
| S1 `dt` | 每个通道由 time 层与 sigmoid 产生的内部持续时间 | host 墙钟、owner 操作钟或 NDU 折现钟 |
| S2 `elapsed_seconds` | 一段执行的实际性能计时元数据 | 关于权重的已证明光滑函数、完整进程成本或能耗 |
| S5/S6 ticket/commit | 版本绑定、预扣资源、状态与输出提交 | 可直接反传的连续状态或可以退款重算的模型步 |

S2 的固定四轴报价依次为 MAC、neural calls、events、logical output bytes：initialize=(729088,1,256,0)，readout=(229376,1,0,12288)，advance=(182272,1,64,0)，stop=(0,0,0,0)。这些是源码声明及实际 hook 的核对合同，本稿没有重新测量。它们不包括全部 host、序列化、I/O、留存或所有 owner 管理费用。

S3 把单请求四帧变成 stem 的 [64,4,50]，一次反馈变成 [64,1,50]；这解释了资源 event 的 256/64。S1 返回的可微 events 并未进入这份收费表。S2 的 `quote` 与 `observed_cost` 对照不能把内部时间梯度自动变成费用梯度。

S1 同层 rates 不依赖该层旧 boundary；`renewal_scan` 是确定的三角仿射映射复合。它没有依据随机 spike 触发 reset 的采样器，也没有按 guard 首达触发的 reset 分支。S6 的 durable restore 是恢复已提交状态与版本、避免重复计算的系统操作；它不是神经状态的随机 reset 动力学。

## 2. 现有确定性流能证明到哪里

固定一个通道、一个输入段及一代参数，记 channel 值 (c,p,h\in[0,1])、(r=1/2,k=3/4,d_0=(3c+9p)/16)。S7 对应的理想方程是
\[
\dot a=r-(r+h)a,\qquad \dot b=k(d_0+ha/4-b).
\]
它保持 [0,1]²，同外部系数的单通道解收缩。跨层输入、head、生成反馈及预算变化不能直接继承这个单通道收缩率。源码 near 分支采用三次多项式，S7 已单列其截断余项；它与整段浮点舍入误差不同。

若固定有限 token/层/动作顺序，所有使用的分支在参数邻域内可微，初态 (x_0(\theta)) 和输入映射可微，则实数版本的总灵敏度按链式规则传播。一般分段流写成
\[
x_{m+1}=\varphi_m(\Delta_m(\theta),x_m(\theta),\theta),
\quad S_m=D_\theta x_m,
\]
其完整导数是
\[
S_{m+1}=D_x\varphi_m S_m+D_\theta\varphi_m
 +f_m(t_m+\Delta_m,x_{m+1},\theta)D_\theta\Delta_m.
\tag{1}
\]
这里最后一项适用于起始时点固定、时长可变的流；若起止日历时间都变，必须再含起点移动项。原网络对 time 层、下层输入、decoder 和自身生成反馈的依赖均不能 stopgrad 后仍声称是总导数。

最小平滑条件不是“代码能 backward”。需要核对 channel clipping、输出 clamp、near/非 near 切换、动态控制与离散形状。在所声明参数邻域内远离相关切换面是一个充分条件；不能证明时，只能报分支内或方向性结果。IEEE 运算本身不是这里的 C¹ 实数映射；实际 AD/FD 与严格实数误差界必须另给，当前没有新增该证据。

对固定形状、固定动作序列、固定价格表的整数资源向量，局部参数导数可为零，因为同一分支上它确为常量。这不能说明真实 host 时间导数为零，更不能跨计划切换、失败、提前停止或数据依赖工作量变化继续使用零费用梯度。

## 3. 首达事件的可微性需要横截与固定事件身份

下面是新的条件命题，不是 S1 已执行的机制。令连续状态满足 (\dot x=f^-(t,x,\theta))，第一次遇到 guard
\[
\sigma(t,x,\theta)=0
\]
时跳到 (x^+=R(t,x^-,\theta))，随后使用 (f^+)。对固定有限时间区间，采用以下可直接检查的充分条件：

1. 各 mode 的 (f\)、guard、reset 和初态在所需邻域内 C¹，相关函数与一阶导数有界；流唯一存在于声明域。
2. 固定参数邻域内事件数量有限、没有 Zeno，事件标签和顺序不变；没有同时事件、终端相撞或事件出现/消失。若需要统一导数界，再给统一事件数上限。
3. 每个事件都横截，存在共同 (\nu>0) 使 ( |\sigma_t+\sigma_x f^-|\ge\nu)。离其他竞争 guard 与终端边界有足够间隔。
4. reset 后状态仍在合法域；动作、资源余额和版本条件保持同一可行分支。guard 若依赖余额，应把余额作为状态一起处理，不能将其从导数中删掉。

令 (\tau=\tau(\theta))，(S^-=D_\theta x^-(t,\theta)|_{t=\tau(\theta_0)}) 表示固定名义时刻的导数，所有下式系数在名义事件求值。隐函数定理给
\[
D_\theta\tau=-\frac{\sigma_xS^-+\sigma_\theta}{\sigma_t+\sigma_x f^-}.
\tag{2}
\]
分母是实际流穿越 guard 的速度。设 (v=f^+-R_xf^--R_t)，则同一名义日历时刻的事件后灵敏度为
\[
S^+=R_xS^-+R_\theta+(R_t+R_xf^--f^+)D_\theta\tau
     =\Xi S^-+\Theta,
\tag{3}
\]
\[
\Xi=R_x+\frac{v\sigma_x}{\sigma_t+\sigma_x f^-},\qquad
\Theta=R_\theta+\frac{v\sigma_\theta}{\sigma_t+\sigma_x f^-}.
\]
证明是先对移动事件时刻上的 (R(\tau,x^-(\tau),\theta)) 全微分，再减去事件后流的时间平移 (f^+D_\theta\tau)。只用 (R_xS^-) 会漏事件时间、reset 参数和显式时间项。

这些条件还给有限灵敏度界：流段上若 \(\|f_x\|\le L,\|f_\theta\|\le A\)，则
\[
\|S(t+\ell)\|\le e^{L\ell}\|S(t)\|+A\frac{e^{L\ell}-1}{L}
\]
（L=0 时后项为 Aℓ）。事件处用
\[
\|\Xi\|\le\|R_x\|+\|v\|\|\sigma_x\|/\nu,
\quad \|\Theta\|\le\|R_\theta\|+\|v\|\|\sigma_\theta\|/\nu.
\]
有限次复合给出显式的有限上界；不能把只知道“每条轨迹非 Zeno”换成已取得共同事件数或共同横截常数。

**必要警示反例。** guard (\sigma(t,\theta)=(t-1)^2-\theta) 的首次命中在 \(\theta>0\) 时为 (1-\sqrt\theta)，其导数无界；\(\theta<0\) 时无事件。在 \(\theta=0\) 是擦边而非横截。若首次命中收取固定 κ，则费用还可因事件出现/消失而跳变。不能由普通 AD、固定邻域 FD 或原单通道收缩消除这个不光滑点。

## 4. 真正收费的事件导数必须包含移动积分边界

在同一真实时钟上增加累计费用坐标 (z)，流段 (\dot z=\ell^\pm(t,x,\theta))，事件时 (z^+=z^-+\kappa(t,x^-,\theta))。令 (Z^-=D_\theta z^-)，则由增广系统的 (3) 得
\[
Z^+=Z^-+\kappa_xS^-+\kappa_\theta
 +\{\kappa_t+\kappa_xf^-+\ell^- -\ell^+\}D_\theta\tau.
\tag{4}
\]
最后的 \((\ell^- -\ell^+)D\tau\) 来自事件前后积分长度变化；即使 κ 不含参数也不能删去。费用预算的 guard 可以在 (x,z) 增广空间使用同一公式。

对一般末端函数 \(J=F(x(T),z(T),\theta)\)，在终端固定且上述条件满足时，可顺序应用 (1)–(4)，或用其转置构造伴随。事件处伴随的状态部分使用增广 \(\Xi^\top\)，参数项累计增广 \(\Theta\)；没有跳过费用的独立“免费 reset”规则。

这里 ℓ、κ 必须来自同任务的明确计价合同。对已预扣后失败的动作，累计费用不能因为没有成功输出而清零。恢复旧状态也不能恢复已花掉的预算；retry、新进程、checkpoint 读写的新增成本需照实际合同另列。未知 W、host 时间价格、失败后不可取得的计量仍为 null，不能放进 (4) 当作已知零导数。

若只是原 S2 固定结构报价，最小结论是“固定事件/动作序列内，报价整数常量的导数为零”；对实际秒数、能源或整图 HIA 成本，必须有额外可验证模型及误差，当前源码没有授予这样的可微费用接口。

## 5. 随机 jump 与可预测边界不是同一个极限

S7 的出生死亡族 (L_K) 可复现同一 a,b 一阶矩，但改变 K 会改变平方场；当前源码 events 仅对应每单元期望离开计数。这不识别真实 spike law，也不识别实际每次跳转的执行费。K 是离散机制选择，不能把改变 K 视为原同模型参数的一次光滑编辑。

对新的已识别有限强度 jump 模型，若事件 i→j 同时收取 κᵢⱼ，且合同将费用与后继置于同一个联合 law，则一步随机值是 \(V_j-\kappa_{ij}\)。在未缩放 \(\Phi=E Y-\beta(\sqrt{1+\operatorname{Var}Y}-1)\) 的小步极限中，跳转项为
\[
\sum_{j\ne i}q_{ij}\left\{(V_j-V_i-\kappa_{ij})
       -\frac\beta2(V_j-V_i-\kappa_{ij})^2\right\}.
\tag{5}
\]
这是把稀少 jump 的联合净增量逐项展开；若另有已知运行费用率 c，还要减 c。先把事件费平均成 \(\sum q\kappa\)，风险却只使用 \((V_j-V_i)^2\)，会漏掉费用与后继的相关项。式 (5) 要求所有后继净值、强度、费用及 remainder 满足对应合法域/有界条件；不能沿用忽略 κ 时的常数而不重核盒。

可预测首达边界的 reset 在到达时不是 O(d) 概率。若 reset 有有限标记 j，边界 law 是
\[
Z_j=V^+(R_j)-\kappa_j,\qquad
B=\Phi_p(Z),\quad \mu=\sum_jp_jZ_j,\quad s=\sqrt{1+\operatorname{Var}_pZ}.
\tag{6}
\]
此时应使用完整 Φ，而不是把它改成式 (5) 的稀少事件近似。已知确定费是否放在 Φ 外，必须由原合同固定；随机费不能不经证明挪到外面。Z_j 与 B 均须符合边界域；若有实际耗时 setup，则按其原时钟处理，不把时长设为零或额外创造风险层。

固定 β、有限同支持且可微的 p、Z 下，直接微分均值和方差得到
\[
DB=\sum_j\alpha_j DZ_j+\sum_j\eta_j Dp_j,
\quad \alpha_j=p_j\left(1-\frac{\beta(Z_j-\mu)}s\right),
\quad \eta_j=Z_j-\frac{\beta}{2s}(Z_j^2-2\mu Z_j).
\tag{7}
\]
在同一 [-M,0] 盒与 βM≤1 下，αⱼ≥0、\(\sum\alpha_j=1\)。DZ 必须含 reset/state/fee 的全链，Dp 含变化后的边界信息；只传原 θ 的 state 梯度不完整。零概率项可直接使用 Dp，不能除以零写 score；可微非负固定支持在内部零点的导数须兼容其约束。

若边界后还有固定或可变时长 d 的隐式步，\(h_d(U)=\Phi-dc\)，则
\[
DU=\frac{D\Phi-dDc-\{c+\rho U+\lambda\log\cosh U\}Dd}
 {1+d(\rho+\lambda\tanh U)}.
\tag{8}
\]
当 d、c 对参数固定时相应项才消失。S1 的 channel dt 不能无代价替换此式中的任务时钟 d。

## 6. 期望导数与率模型：不能只固定一条抽样路径

对随机机制，逐路径的 (1)–(4) 不自动允许与期望交换。一个充分版本是：使用共同基随机变量，参数邻域内事件机制一致，几乎处处有上述导数，且差商/导数有可积的共同控制；若采用无界 jump 数，须另外给其尾部及导数增长的可积界。固定上限样本不能代替这个条件。

另一版本是已知 path law 对共同测度有可微密度 pθ，满足可交换导数及积分的控制。对可微回报 Yθ，令 score=∂θlog pθ，则
\[
D E Y=E[DY+Y\,score],\qquad
D E Y^2=E[2YDY+Y^2\,score].
\tag{9}
\]
对已知强度、固定标记路径的点过程，score 的候选组成包含初始 law、每次 \(D\log q\) 与 \(-\int D\sum q\,dt\)；这里 q 必须包含该标记的率，另有 reset 标记密度时也须加入其导数。零强度和支持改变须先满足共同密度及可微条件，不能对零率取 log。状态依赖的 q 必须沿同一状态变分求全导数。若用随机时间变换，则要把累计 hazard 纳入 guard 状态并证明其横截/可积条件。两种推导不能混用成少记 hazard 项的“固定随机种子就是全导数”。

当前 HCSN 均值图及数字资源表没有提供这些真实 path-law 条件。内部人工随机族、外部未来图像 law 与 host 失败 law 要分别声明；某一族的梯度不能充作另外两族的已校准梯度。

在已审连续有限状态模型 S8 中，固定反馈、固定 ρ/λ/β 与完整确定费用率 cθ，令
\[
F_i=\sum_{j\ne i}q_{ij}(\theta)\psi(u_j-u_i)-c_i(\theta)
 -\rho u_i-\lambda\log\cosh u_i,\qquad \psi(z)=z-\beta z^2/2.
\]
本段 θ 表示一个标量参数或一个预定参数方向；向量参数可逐方向应用。若 q、c、G 在邻域内可微且合法域统一，则 z=∂θu 满足
\[
\dot z_i=\sum_{j\ne i}q_{ij}[1-\beta(u_j-u_i)](z_j-z_i)
 -(\rho+\lambda\tanh u_i)z_i
 +\sum_{j\ne i}(\partial_\theta q_{ij})\psi(u_j-u_i)-\partial_\theta c_i.
\tag{10}
\]
正的非对角系数及行和至多 −a₀、a₀=ρ−λ 给比较界。若 \(\sum_{j\ne i}|\partial_\theta q_{ij}|\le L_q\)、\(|\partial_\theta c_i|\le L_c\)，则
\[
\|z(t)\|_\infty\le e^{-a_0t}\|\partial_\theta G\|_\infty
 +\frac{1-e^{-a_0t}}{a_0}\{(M+\beta M^2/2)L_q+L_c\}.
\tag{11}
\]
这是固定已知模型/反馈的灵敏度界；不是对任意两套控制的同一导数。最优动作切换或并列点须使用已有有限分支方向导数/完整策略比较，不能给 argmax 填一个普通梯度。含 (5) 的随机事件费须重写 forcing 与域条件后再导出其界。

## 7. 最小可实现接口与仍缺证据

不改现有 Binding。若将上述机制落实为新版本，至少要先固定以下对象；这是一份接口提案，没有新增可执行 evaluator：

| 对象 | 必须携带的内容 | 拒绝或保留未知的条件 |
|---|---|---|
| State/Clock | 各层 b/ready、已知输入/生成 pending、资源/owner frontier、模型和费率版本；internal、task、host 时钟映射 | 仅神经均值不足以决定合法动作；没有时钟映射不得互换 |
| Flow/Guard/Reset | f、guard、reset、标记法、终端规则；声明域及横截、事件顺序/数量条件 | 擦边、竞争事件、Zeno、未知 reset law 不报告普通导数 |
| EventObservation | 实际整数事件/标记/时点与期望事件分别命名；失败和未完成项保留 | 不把 S1 events 或 S2 token count 重贴为 spike observations |
| Cost/Failure | 预扣、实际执行、存储/输出/host 项、失败结果与费用联合律 | 只有四轴整数不可声称全物理成本；未知不填0 |
| DerivativeScope | 固定完整策略/分支、参数邻域、同一 primal、initial/state/fee/time/概率链 | 换生成元、权重、费用或动作集须重建 identity，不能只改 SHA |
| Evidence | 每条事实的 source/model/profile、版本、范围与实际取得方式 | 仅 digest 或一个 passed 布尔值不建立机制/校准/费用真实性 |

“固定分支局部梯度”和“新旧完整任务净价值改善”是不同判据。实际编辑需要同一合法问题、所有费用、选择有效的统一误差和数值区间；未知真实 q、target law 或 host 价格不能用本稿替代成零误差。旧请求仍绑定旧权重、旧状态和旧费用版本，不能在恢复时默换新代。

最小后继顺序是：先确定实际想实现的是确定流、有限强度随机 jump，还是首达 reset；固定状态/时钟/费用和失败合同；给导数存在条件与域证据；最后才另冻有限资格的具体调用预算。当前不添加该资格，也不复用参数32、E+C 或旧四模态的通过记录来声称这些新条件已实测。

## 8. 本稿范围

新得到的是固定模式流、横截首达事件、累计费用、有限 reset-law 与已知率模型的条件导数及其界。S1 的实际代码仍是 frozen-rate 确定仿射 scan；S2 的实际 event 资源仍是整数 token 工作量；S7 的随机族仍是数学相容性构造。真实 q/Γ 校准、事件路径、完整 host 成本、全图 HIA、一般混合控制和自然总体最优性均未由此建立。

本稿引用 SOURCE_PINS_V1.json 中的已读项目原件，并直接给出 (1)–(11) 的推导。没有新增外部文献查找或借用未读文献作为已证事实。所有源码副本只用于证据，不导入、运行或替代原项目源。
