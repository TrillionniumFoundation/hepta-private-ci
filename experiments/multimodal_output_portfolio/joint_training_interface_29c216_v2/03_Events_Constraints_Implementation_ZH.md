## 9. Stop、first passage 与 reset：从连续方程到 Hepta 事件

### 9.1 可停止性与费用位置

进入一个需付 actor/critic 费的节点后选择 Stop，与进入节点前免费停止，不是同一个动作。须分列 pre-entry Stop、entered Stop、continuation、强制 guard/预算耗尽，以及可选择 intervention/reset 的 terminal、prefix、当前费、下一状态和资源扣减。

不能擦掉已经支付的费用，也不能未来逐层重扣。在归一化 CE 中同层共同现金可平移；穿过非平移不变的 F 必须按实际定义计算。

### 9.2 条件 QVI 与强制边界

设即时停止值为 \(G_{\rm stop}\)，可选 reset 算子为 \(\mathcal M\)，在相关正则性与控制/停止适定条件下，形式障碍方程为

\[
 \max\{G_{\rm stop}-V,\ \mathcal M V-V,\
       V_t+\sup_{u\in K}[\mathcal L^uV+
              f_\nu(\cdot,V,\Gamma^\top V_s)]\}=0 ,
 \tag{28}
\]
\[
 \mathcal L^uV=b\cdot V_s-cV_B+
          \tfrac12\operatorname{Tr}(\Gamma\Gamma^\top V_{ss}).
\]

Continuation 区域取 PDE 等号，停止/干预区域相应障碍取等号。本文未证明一般 QVI comparison、最优停止时刻存在或当前 Hepta 代码收敛到该 QVI。

Guard 强制 reset 是边界传输条件，不是可任意拒绝的 max 分支。Reset 若有持续时间、随机后继、非线性递归收费或噪声 law 改变，\(\mathcal M\) 应是该过程的完整递归算子。

只有零时长、同一价值单位的即时加法现金费，以及可行的资源扣减下，才可写

\[
 \mathcal M V(t,s,B)
 =\sup_{\zeta\in K_{\rm reset}}
  \{V(t,R(s,\zeta),B-k_{\rm resource}(s,\zeta))
                   -k_{\rm cash}(s,\zeta)\}.
 \tag{29}
\]

实际若定义 \(F^{-1}(V_{\rm reset}-k)\)，一般不等于
\(F^{-1}(V_{\rm reset})-k\)。改变收费位置会改变目标。

### 9.3 可验证的局部继续判据

在光滑点、固定 θ/φ/ν、停止函数足够光滑且短步转移一致时，以 \(G_{\rm stop}\) 为继续后的 terminal：

\[
 Y_t^{u,h}=G_{\rm stop}(t,s,B)+h\mathcal D^uG_{\rm stop}+o(h),
\]
\[
 \mathcal D^uG_{\rm stop}
  =G_t+b\cdot G_s-cG_B+
    \tfrac12\operatorname{Tr}(\Gamma\Gamma^\top G_{ss})
     +f_\nu(t,s,B,u,G,\Gamma^\top G_s).
 \tag{30}
\]

若 uniform remainder 可控且某可行 u 使 \(\mathcal D^uG_{\rm stop}>0\)，足够短的该步优于立即 Stop。若 f 含 running cash、−βG、−κG³ 和风险惩罚，提升必须超过这些实际成本与风险/延迟项；只看 \(b\cdot G_s>0\) 不够。

若还需先付不随 h 缩小的 entry cost k>0，比较变为
\(h\mathcal D^uG-k+o(h)\)；小步未必回本。须按实际有限步/事件价值判断，不能将固定开销藏进 O(h)。固定 terminal、没有状态改善却只有耗散/风险/费用的控制可能被 Stop 支配；已有 Stop-gap 结论只覆盖其原固定 law/系数/共同域，不自动覆盖新生成 dynamics。

### 9.4 Event-time 导数的精确范围

确定性、光滑、横截的 guard \(g(t,x,\vartheta)=0\)，若
\(g_t+g_xb^-\ne0\)，在名义事件时刻比较的一阶扰动满足

\[
 \delta\tau
 =-\frac{g_x\delta x^-+g_\vartheta\delta\vartheta}
          {g_t+g_xb^-}.
 \tag{31}
\]

Reset \(x^+=R(t,x^-,\vartheta)\) 后将轨迹对齐到同一时刻：

\[
 \delta x^+
 =R_x\delta x^-+R_\vartheta\delta\vartheta
       +(R_t+R_xb^--b^+)\delta\tau .
 \tag{32}
\]

这条 event-time/saltation 链不能仅用 R 的反向代替。分母为零的 grazing、同时事件、事件顺序改变和 tie 需另行处理。

Brownian 样本路径不满足这里的普通光滑横截假设。不能直接把(31)用于随机首达时间，声称已证明普通路径导数。离散 Hepta tick/阈值 guard 也不自动成为连续首达模型：要么保留离散 transition 和有限候选比较，要么另证事件离散化、概率 law 与梯度估计的一致性。

## 10. 硬目标、紧域与误差保证的边界

### 10.1 紧参数域不保证硬质量最大值取得

在紧集 [0,1] 上取

\[
 f(\theta)=\mathbf1_{\{\theta>0\}}-\theta .
 \tag{33}
\]

f(0)=0；θ>0 时 f(θ)=1−θ<1；θ↓0 时 f(θ)↑1。因此 \(\sup f=1\) 无任何 θ 达到。紧性加上上半连续性等条件才可用相应最大值定理；codec 跳变不自动满足这些条件。

### 10.2 连续 surrogate 的全域误差下界

若硬函数在某边界两侧极限分别为 a、b，\(|a-b|=\Delta>0\)，surrogate h 在该点连续，且两侧 \(|h-f|\le\epsilon\)，取极限得

\[
 \Delta=|a-b|
 \le |a-h(x_0)|+|h(x_0)-b|\le2\epsilon .
 \tag{34}
\]

所以 \(\epsilon\ge\Delta/2\)。小训练 MSE、更多平滑样本或更宽网络不能否定这个全域 uniform 限制。

在 margin 隔离、EOS/长度固定且所有候选扰动留于同一 codec cell 时，可以有更强局部结论；需实际认证边界 margin 和扰动界。任务一致 hard-lower 提高本身不保证 hard 提高。跨候选接受应使用同偏好/费用下各候选的 hard 区间，或完整实际硬返回，不能只比两个 lower 标量。

### 10.3 50/90 与机器程序不混用

已封 policy Hessian 参照 \(L_H<50,\ L_J<90\) 只覆盖固定 115 参数、固定两步可达图、固定 terminal/费用、特定 sign-aligned raw 域及精确实数 sigmoid、softmax、cubic inverse。十项有理不等式检查不是 F64 整程序资格。[E7]

学习 encoder/generator、改变 terminal、support、reset、预算可行集、state-dependent ν 或深度后，导数和域都改变，同一常数不能无条件沿用。有限 64 次二分、round、argmax 和 IEEE 分支也不是同一个全域光滑函数。原常数可在原范围内作 proposal 参照；实际程序仍须保存并检查严格返回字比较、完整费用与 hard floor。

### 10.4 一个总质量标量不保护所有交付要求

Scalar hard H 的门只保护 H 自身。例如
\(H=(H_T+H_I)/2\)，一项下降与另一项上升可相抵。即使总 H 不降，也可能产生无法使用的文本、失真音频或跨模态矛盾。

因此按交付规格定义可行集合，而不是事后改变权重：

\[
 \mathcal F=\{(\phi,\theta,\omega):
       H_m\ge h_m\ (m=T,I,A,V),\
       C_{\rm cross}\le\epsilon_{\rm cross},\
       \text{格式/安全/时序合规},\
       {\rm resource}\le B_{\max}\}.
 \tag{35}
\]

NDU 只在可行组合中排序。H_m 可以是保守置信下界或实际冻结集合上的验收值；必须说明究竟保护均值、分位数、每个样本还是最坏情形。当前 scalar hard-floor 候选没有自动实现(35)，不能追认它已经防止单一模态退化。

状态充分、梯度正确、局部光滑、优化进步、逐模态硬质量与自然数据泛化是不同命题；其中一项通过不能替其他项盖章。


## 11. 可实施的联合训练接口

### 11.1 先固定目标，再选择训练算法

以一个冻结的训练集合/context law μ、固定 ν、收费表和终端规范定义

\[
 J_\nu(\phi,\theta,\omega)
   ={\rm NDU}_{\nu,\mu}
       [\,E_\phi,\ T_\theta,\ \pi_\omega,\
          G_{\rm task},\ {\rm actual\ fees},\ {\rm Stop/reset}\,].
 \tag{36}
\]

联合训练问题是 \(\max_{(\phi,\theta,\omega)\in\mathcal F}J_\nu\)，不是同时改变 ν 让数值变高。μ、偏好、法则、费用和质量门改变时，是一个新 profile，必须另列结果。推理时使用同一已冻结目标和实际费用位置；不能训练 smooth 质量却把推理 hard 质量当成自动等价的同一 J。

硬 terminal 下(36)是目标定义，不保证普通梯度存在。可以明确采用一个可微任务一致 lower/surrogate 作 proposal，但接受依据仍是冻结的真实 J/硬质量门，或者已认证的误差区间。不同参数候选必须各自产生完整真实 forward；不能沿用旧候选的状态、actor law 或 target-free probe 代替新返回。

### 11.2 最小接口表

以下是设计合同，不声称它已经是现有 HIA/runner 的 ABI。机器可读伴随文件 INTERFACE_CONTRACT.json 也标记为 design_only。

| 接口 | 必需输入 | 必须保留的输出/来源 | 关键拒绝条件 |
|---|---|---|---|
| Init | public 输入身份、φ/θ/codec/law/ν 身份、预算/时钟、可见 mask | full state、raw/output、cache/tape、实际 encoder 返回及成本 | 旧 encoder cache 冒充当前 φ；目标先泄漏到 public 输入 |
| Step | parent state/tape、控制、真实预算、固定 noise/law 或抽样原字、θ | successor/full raw、实际调用/未调用、费用、事件、完整子 tape | 隐式重置 parent、zero gain 已算却少收费、预算越界 |
| Terminal | 当前 output/codec、冻结任务目标准入、终端规范 | hard payload、每模态质量、跨模态一致性、G、全部费用位置 | 用 proxy 分数冒充 hard；错误 EOS/长度/字节距离 |
| NodeValue | 全部 child Q、实际 law/logits、ν、费用/隐式逆合同 | 两归一分支、F 输入/根/残差、同域证据、Stop/强制终端身份 | 只用观测点替代共同域；忽略 law/费用变更 |
| Pullback | 原 forward tape、父 seed、独立 raw/output/state bars | 每条 child/state/logit/ν/cost bar 与共享参数累加 | 从别的 owner/tape 导数；漏 child Q 或重复 readout |
| Objective | 同 μ 的完整行返回与固定质量向量规范 | 同 NDU 的 J、H_m/一致性/预算门、参考基线 | evaluation 选择模型；改权重掩盖退化 |
| CandidateGate | 初始/当前/候选实际返回、候选构造与 owner identity | 接纳/拒绝/HOLD、失败前缀、返回字或区间比较 | 只看预测 critic；原方向/step 与实际 owner 不同 |
| Finalize | 全部调用链、normal、日志、archive/readback | 完整请求/返回/异常、EOF/身份、最终合取 | 数学 passed 但保存/读回失败仍报告全成功 |

同一数据项可以在多层被引用，但只应有一个原字来源；引用、时间、owner 和 path 节点要能追溯。所有调用返回须先保全再执行断言；失败前缀是实际状态，不能靠下一次成功抹掉。

### 11.3 Critic 的角色是估计既定递归关系

价值 critic 可训练拟合

\[
 R_\psi(s_n)=V_\psi(s_n)
       -\mathcal T_\nu
          \bigl(s_n,\{V_\psi(s_{na})\}_a;
                  \text{固定实际 law、费用、transition}\bigr).
 \tag{37}
\]

该残差是估计误差，不是允许 ψ 定义新的偏好。若 bootstrap 使用当前 critic，它可以有自身偏差或不稳定性；低训练 residual 不自动给 uniform error、共同域或真实策略 regret 界。target network、stop-gradient、双估计等实现选择均需写入训练规则。

若 actor 用 Vψ 选动作，其策略误差需由实际完整 forward、独立返回或有证误差界评估。不能把“critic 认为 J 提高”当成“真实 J 提高”，也不能将 residual loss 的下降当成硬质量改善。

### 11.4 一个有限、可拒绝的更新流程

最小闭环可按以下顺序实现，本文只规定流程，不执行：

1. 冻结训练/验证分割、偏好、质量向量门、预算/费用、候选数上限、owner 初值和 codec/law/source。
2. 当前 owner 完整 forward；保存原请求/返回、硬输出、节点值、实际成本和全部 tape。
3. 对所声明的可微图执行完整 adjoint。硬不连续部分若用 proposal surrogate，明确其替代范围；不把 FD 两方向吻合当成所有坐标/全参数证明。
4. 按预声明规则生成有限候选，并核候选 owner 确由保存方向/step 产生。更新 encoder 后生成新 cache。
5. 候选再次完整 forward、按同 Jν 和同费用比较，逐项检查 H_m、跨模态一致性、预算及格式。只有真正可验证的有限范围获得接受。
6. 无合格候选则 HOLD，保留原因和所有返回；不能通过放松质量下限、改偏好或读取验证集选方向制造“改善”。
7. 冻结最终 owner/policy/critic/费用/source 后才做预注册验证；验证结果不再回流到这轮模型选择。

若有严格值区间，可用 \(J_{\rm trial}^{lo}>J_{\rm current}^{hi}\) 及各项
\(H_{m,\rm trial}^{lo}\ge h_m\)；若用保存 F64 词比较，则只宣称该实际程序/固定集合上的比较，不升级成实数统一保证。带 Armijo 的实际规则还需拒绝 threshold 舍入到 current 后把相同 trial 误称进步。原 policy hard-floor 的有限规则并不保证所有可行共同改进都被找到。

### 11.5 公平对照必须分出容量、信息与成本

至少保留免 actor 的 pre-entry Stop、固定静态 schedule、同起点独立 Direct、同信息可见性/同预算的策略参照和实际新方法。相同名义参数数目不等于相同可实现函数类；信息槽被置零是一种信息消融，不证明容量严格相等。静态固定 schedule 没有 actor 调用时，其费用优势应按真实合同保留，另给成本对齐诊断，不能事后改收费让某臂获胜。

DP 或 full-state bounded-logit 参照的动作自由度通常超过 shared-115 网络，属于条件上界/差距诊断，不是该网络可实现性证明。后验挑选 16 菜单中的最好结果与独立训练一个固定 Direct 也不同，应分别报告。

## 12. 从当前实际到自然四模态任务的验证距离

### 12.1 当前能证实的进展与尚缺项

Portable 的真实 raw carry 和可达 alias 证据解决了一个表示问题：粗状态会合并后续最优控制可能不同的历史。其完整保存返回也显示，学习后的 NDU 提高但 hard-net CE 下降，且不及简单固定 schedule。它不是 foundation 模型训练，也不是自然数据上的四模态生成质量改进。[E1][E2]

Joint 的新连续 gain 确实写入候选 raw 采用量，并有完整因果 adjoint 的源码设计；原实际却在 typed request 保全阶段失败，不能把尚未完整验收的 probe/reverse 说成实际成功。零 gain 仍全算四个候选。[E3][E5]

H2 math 子进程产生了完整两方向 FD 检查等返回，但旧独立读回超时，outer 失败；新分片 reader 的源码本身也不是旧整档验收成功。H2 probe 不访问新目标且不衡量真实硬质量，不能把其数值改善称为用户生成任务进步。[E4]

这些事实指向同一缺口：需要 **任务 terminal、真实 state transition、完整耦合梯度、实际多质量门和闭合证据** 同时成立。单独改 actor、gain 或 utility 尺度不够。

### 12.2 预注册的分层验证

| 层 | 对象 | 必须验证 | 不允许外推 |
|---|---|---|---|
| A | 自有合成输入、固定小图 | 可达 alias、真实 carry、完整精确/经验梯度范围、有限质量门 | 自然泛化、全模型训练 |
| B | 真实 encoder/generator 的小量完整 forward | φ/θ 实际消费、raw/codec 语义、每模态指标、预算/缓存/事件 | 全训练集、生产效益 |
| C | 同任务训练对照 | 同起点、同偏好、独立 Direct、静态与动态、公平成本 | 共享 NN 全局最优 |
| D | 冻结后自然验证 | 参与者/episode 隔离、目标暴露史、质量向量、跨模态一致性、失败全计 | 未记录暴露的样本“绝对 untouched” |
| E | 后端与部署 | 同 profile 的 ABI/数值/资源/故障恢复、真实 latency/cost | 小整数资格等于全模型加速 |

每种模态必须说明实际进入 encoder 的是什么：原文字节、图像像素、波形、视频帧/时序，还是已计算特征、摘要或文字描述；说明 resample、截断、压缩、mask、PTS、EOS 在何处丢信息。把四种名字拼接到 prompt 不构成 raw 四模态模型。现有固定 embedding 和保存目标只能支撑其已执行范围。

当前 Portable 48 行评价及已评分自然七视频均属已曝光；后续可另预注册可达 progress cohort，但重复的 input patterns、后继状态及参与者必须如实标注。七视频也不等于七个独立 participant。自然验证应在 owner、policy、critic、费用、source 和所有选择规则冻结后才准入目标；未知历史不能标为从未曝光。

### 12.3 HIA ABI 与后端能力

当前已读 native C0 numeric ABI 处理两原子 weights/x/u 的有限 F64 统计量与其 VJP，通过 HELLO/LINEARIZE/VJP/QUIT 管理生命周期。它没有因此成为 full400/raw/readout/encoder/generator 的原生整图算子。原 Python/NumPy 生成、真实 codec 和多数状态反向仍须独立承担来源、预算与保全。[E5]

Q13 官方有限整数返回的 R7 全 join 是另一类实际证据：24 批的保存整数及组成边闭合，92 个分页 artifact 与 4 个 Git 完整 artifact 通过；历史字段仍明确“所有旧页面未重新审”。新 reader 没有重新执行 HIA，也不产生性能收益。[E6] 不能把 u64 packing/整数 Core 的资格推成 F64 exp/tanh/implicit root、随机首达或整个 BSDE 的 backend 资格。

一个新 HIA profile 至少需要明确：输入 dtype/shape/字序/有限性、law 与噪声坐标、raw/output/state 分账、费用位置、forward 完整返回、VJP seed/参数映射、handle/source/owner 生命周期、资源与中断、异常前缀、完整 readback。量化改动需要新的误差桥和具体任务 margin；不同设备/编译器的实际身份必须分别验证。服务能力发现、编译/证明、数值资格、完整实际消费和任务收益各有不同成功门。

云资源 ready 快照不是已分配 session，更不是实际模型执行。合法 ownership/busy 门须保留；未有正常成功请求时不能通过换账号、改身份或绕过准入“兑现”理论计算预算。

## 13. 数学保证与实际交付的边界表

| 命题 | 本文给出的依据 | 仍需外部满足 |
|---|---|---|
| 状态压缩不丢控制价值 | 同可行集/转移/费用/terminal law 的有限后向归纳 | 所用 encoder 真满足这些同态条件 |
| HJB 验证 | Itô、标量 BSDE 比较、argmax 反馈 | 解正则、可测性、闭环解、可容许性；非一般 DPP/QVI theorem |
| CE/隐式层/整图 VJP | 明确全微分与计算图累加 | 实际 forward/tape/同 owner、数值误差与支持固定 |
| 局部继续有利 | 正 Hamiltonian 停止差额 + 可控小步余项 | 固定 entry、风险、预算与事件边界实际合规 |
| joint quality 改善 | 可行质量向量内，同 NDU 候选接受 | 完整 hard 返回或可信区间；验证集隔离 |
| 50/90 步长参照 | 原固定 policy 实数域的证明 | 不扩到新 θ/φ/codec/支持或 F64 全图 |
| 可部署后端 | 已保存特定 ABI/原件范围 | 新整图编译、数值、资源、回读与性能真实验收 |

## 14. 文献与本包证据索引

### 原始研究来源

- **[P1]** Robert C. Merton (1971), *Optimum Consumption and Portfolio Rules in a Continuous-Time Model*, Journal of Economic Theory 3(4), 373–413. DOI [10.1016/0022-0531(71)90038-X](https://doi.org/10.1016/0022-0531(71)90038-X)。[期刊元数据](https://www.sciencedirect.com/science/article/abs/pii/002205317190038X)，[原论文大学镜像](https://www.sfu.ca/~kkasa/Merton_71.pdf)。本文使用其受控 wealth、协方差与动态规划结构作为类比，没有迁移其金融假设或内点结论。
- **[P2]** Darrell Duffie and Larry G. Epstein (1992), *Stochastic Differential Utility*, Econometrica 60(2), 353–394。[作者大学来源 PDF](https://people.bu.edu/lepstein/files-research/SDU1992.pdf)。本文引用其递归效用及 §6 的条件经典验证框架；没有声称该文证明当前 Z-dependent driver、硬 codec、随机 reset 或 Hepta QVI 的全部适定性。

未复制两文正文。上述原文已通过公开原始来源读取；本包不把现代神经计算的新增推导归给原作者。其 jump/Brownian 延伸讨论也不被用作通用 QVI 已证明的依据。

### 实际证据与源码

SOURCES.json 给每个 E 编号的本地原件路径、字节和 SHA；inputs/ 只保存与本文直接相关的公开小原件/源码。本文没有复制目标/媒体/凭据或大模型权重。

- **[E1]** Portable 原完整公开 RESULT（103,869 B，SHA 8d140cf3…）。
- **[E2]** Portable 已封独立完整 typed 读回 HANDOFF 和保存值分析。
- **[E3]** Joint 原 failed RECEIPT 与 PROCESS 身份；原 75 MB 失败归档不重写。
- **[E4]** H2 math RESULT、control RESULT、outer RECEIPT、实际 pins 与原 h2_contract。
- **[E5]** Joint actual frozen gain_primitive 与已封 native/Joint 接口评估。
- **[E6]** Q13 R7 根唯一完整 reader 的 RESULT；全档完整核验继承根已保存结果，本次不重跑 reader。
- **[E7]** 50/90 精确实数 policy 参照的独立同行审阅及原输入身份。

DERIVATIONS_ZH.md 保存另外一组纯代数手算核对，不包含可执行科学程序。INTERFACE_CONTRACT.json 是新设计，不是 production 配置。OBSERVED_STATUS.json 将数学条件、source-only 与实际终态分列；本文没有将 source-only 封包视为 scientific PASS。

