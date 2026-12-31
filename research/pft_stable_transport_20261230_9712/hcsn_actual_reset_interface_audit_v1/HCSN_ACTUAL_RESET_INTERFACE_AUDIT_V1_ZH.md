# HCSN 实际 Cell 与状态触发 reset：固定源码接口审计 V1

## 1. 审计结论

在本次逐字读取的实现中，HCSN 不是一个统一的“连续 SDE 首达后 reset”执行接口，而是至少五种不同对象：

1. `leased_stem.Stem.step` 和 `numeric_belief.Belief.step` 是由一次外部输入调用推进的确定性状态映射。
2. `parameter_flow.renewal_step` 对每个固定窗口计算冻结系数 ODE 流及期望事件数。
3. `phase_network.PhaseNetwork` 与 `phase_adjoint.PhaseAdjoint` 积分确定性连续 ODE；固定输入和观察时刻之间保持状态连续，当前准入刻意排除金融 default 边界命中。
4. `first_passage_reset`、`first_passage_refractory` 及 `semantic_weight_compiler.InstalledCell` 确实以 Brownian 首达/reset 律为数学对象，但实现返回分布、期望、通量及其导数，不推进一条带命中时刻的随机样本路径。
5. `binary_stopping_field.LoadedHead` 是离散符号观察格上的停止控制；终态拒绝继续 `observe`，没有连续 guard/reset。

所以，新增 saltation/事件时间伴随定理已有可复用的连续向量场、参数导数、稠密轨迹和反向积分入口；**尚无本次已读实现能够不增加合同就直接消费完整的状态触发事件边界记录。** 最小下一步应在现有确定性 `PhaseNetwork/PhaseAdjoint` 外加一个隔离的单事件 adapter，而不是把期望事件数、首达分布或整数停止阈值当作已有的路径级 reset。

本次是源码与数学接口静态审计：0 Python 导入、0 solver、0资格、0模型步、0数组解码、0云/Runtime请求；所有历史结果只按其原报告范围阅读。

## 2. 固定身份与实际阅读范围

主仓固定提交为 `TrillionniumFoundation/hepta-private-ci@76066dd654595b9daaf4cea419ba67f3859df248`。从该提交根树逐级确认 tools/hcsn，并核对三个 research 子树：

- stem weight programming：`6e2865d796ec60ec358bfef7b0b12013f71e7eb6`；
- free boundary audit：`bf15a7e8ff2c577ec3231a941246eb28c80e7e3e`；
- binary stopping field：`f744b02037c6238374da033bc31fb6ef203bc33a`。

辅助论文仓固定为 `TrillionniumFoundation/hepta-papers@d627651b9670ccaa291eab4f1e040e99c467f9c4`。平台实际文件名是 `README_ZH.md`，不是 `README.md`；后者的一次404保留为读取历史，随后目录映射确认了指定 blob，未重复下载已有正文。

本次全文读取24个文本文件，其中14个Python源码，完整清单、Git blob、UTF-8字节数、SHA256与行数见 `SOURCE_IDENTITIES_V1.json`。目录列表仅用来定位源码，不计作源码阅读。没有读取NPZ、压缩运行档、图表或历史逐例数组，也没有复核所有190个 tools/hcsn 直接条目。

新定理绑定：`STATE_TRIGGERED_RESET_SALTATION_ADJOINT_V1_ZH.md`，blob `2b88c52b53eee88074fd75e4ad172a81c8ac571c`，22118 B，SHA256 `8c58f8e13127478c08e2691027e2175f356411a6e01e4e31affef3f0c0bb900c`；合同 blob `4ca8d9a2b454666ac9fb8a2128fc546433b3cde4`。它们仍是数学合同，不是已执行HCSN API。

## 3. 源码级分类

以下 S 编号对应身份清单。行号按原文件从1起算，不含文件结尾的额外空分割项。

| 源码 | 实际入口与已读关键范围 | 已实现的对象 | 不能由此推出的对象 |
|---|---|---|---|
| S10 leased_stem/model.py | State 69–78；affine_coefficients 45–66；step 175–242 | F32参数、F64状态；一次输入推进 boundary/ready/memory/cursor | 随机路径、状态阈值命中、事件时间、物理reset |
| S17 evidence_cell/model.py | make_cell 15–38；duration_report 46–52 | 手工填写Stem参数；time.bias决定内部步长 | 新的事件执行器；噪声扩散 |
| S15 parameter_flow/model.py | renewal_step 63–96；forward 119–148；loss 153–179 | 固定dt内矩阵指数流；n从0累计期望事件；离散反向tape | 采样脉冲、连续状态触发时点 |
| S14 phase_network/model.py | _flow 83–122；forward 124–176 | 四维连续ODE与前向变分；DOP853按固定时间段积分 | guard根定位、reset、SDE |
| S21 phase_adjoint/model.py | forward 92–109；observation jumps 112–130；backward 133–177 | 沿原稠密前向轨迹积分连续伴随，固定观察损失跳跃 | 状态jump或事件时间伴随 |
| S23 phase_network/feature_chart.py | _expand 32–42；pullback 44–51 | 每层七坐标到原八坐标的常量插入与导数抽取 | guard或reset参数坐标 |
| S11 first_passage_reset_20261229_r2/model.py | _hit 26–56；evaluate 59–120 | 单日期Brownian真实首达/reset计数律及3×7 Jacobian | 可从任意旧状态继续的Markov路径接口 |
| S12 first_passage_reset_20261230_r2/model.py | point 37–55；RenewalOperator 185–248 | 窗口renewal均值/通量与区间误差界 | 实际采样命中时间和动态状态迁移 |
| S13 first_passage_refractory/model.py | PARAMETERS/BOX 21–26；evaluate 78–117 | 具有确定不应期的有限项均值/通量/六参数导数 | 一条模拟路径的hold/active状态机 |
| S18 semantic_weight_compiler/compiler.py | NAMES/STATE_RULE 23–33；FreshState/InstalledCell 376–406；CellSlot 409–445 | 四个F32系数、fresh-origin期望查询、安装epoch/回滚隔离 | 连续路径reset；旧路径状态跨参数迁移 |
| S20 free_boundary_renewal_network/model.py | _layer 219–269；forward 271–319 | 两个冻结Brownian窗口的期望/通量组合及完整参数链式导数 | 任意streaming过程的精确有限状态闭合 |
| S16 numeric_belief/model.py | message 34–38；step 109–121；DividedBelief 173–211 | 离散观测Bayes更新，分组后全局归一化 | 连续动力学或多owner去中心化实测 |
| S24 binary_stopping_field/field.py | document 132–173；LoadedHead 235–275 | 精确有理Q表、整数posterior格、停止动作 | 连续自由边界、reset或native资格继承 |
| S19 stochastic_renewal/qualify.py | tilted/generator 36–46；main 64–146 | CTMC生成元、PGF和矩的确定性核对脚本 | Monte Carlo、Brownian样本路径或本次执行 |

### 3.1 Stem里的 boundary、hit 与时间不是 guard/event

S10的 `State.boundary` 是每层每宽度的有界动态状态数组。`distance=.825-drive`、`call/put/hit` 在 `affine_coefficients` 中直接形成每次调用的系数，再按
`b=db*b_old+g*a_old+rb`、`a=da*a_old+ra` 更新。没有判断旧状态是否穿过某个guard、没有事件时刻搜索、没有reset函数调用，也没有Brownian增量。

`physical_time` 加的是外部 `elapsed`；内部每层dt则由 `time` 预激活经sigmoid在 `dt_min/dt_max` 间给出。即使 elapsed=0，内部b/a仍执行一次更新，而theta记忆的衰减冻结（S10 185–186、206–211、219–237）。这已经足以排除“把每次step自然认作以physical_time统一推进的同一个连续SDE”这种未经声明的解释。

`exact_receipt` 是输入坐标为−1/0/+1时保存显式记忆与事件游标，不是Brownian hitting证据。系数公式含clip/max/where；若要求其整体导数，需核相应实数分支与可微域，不能把程序分支自动当作光滑ODE guard。

### 3.2 现有ODE最接近新定理，但它故意不命中原金融边界

S14的 q=(z0,a0,z1,a1)，`_flow` 直接提供 f、f_y、f_p、f_u。每段输入固定，`solve_ivp` 没有 events 参数。原资产图整体下界必须大于0.01（S14 139–142），`CachedFinancialCell.primitive` 对 asset≤boundary直接拒绝（S14 41–49）。因此其完整金融边界参数导数不等于“触边时刻的导数”；前者已接，后者在这个合同内根本不发生。

S21的 `observation_jumps` 只把固定段末平方损失导数加到伴随。前向state在段间连续，跳的是costate。源码也明确：它对连续ODE损失求导，不是对DOP853自适应程序的离散执行求导（S21 1–5）。域说明S22明确要求另定义触边事件/reset才能扩展。

另外有一个必须落实的符号接口：S21的 `lambda/adjoint` 是正号损失梯度；它在观察点加正的residual导数。新增定理采用 p=−grad V、H=p·f−L，故应统一使用 **p=−lambda**，不能把p跳跃式原样塞进现有lambda变量。

### 3.3 Brownian首达律确实存在，但查询均值不是路径执行

S11返回计数尾概率、概率、均值、二阶矩、log MGF及导数，scope明确是“single-date … not a Markov restart state”。S12/S13分别对无不应期和有不应期的renewal律求和并返回误差包围；`duration/T` 是查询窗长，`active_indices` 是非零求和项，不是实际观察到的发放事件列表。

S18已存 x、mu、sigma、delay及明确秒/状态单位，引用S12/S13固定SHA，且安装/回滚每次创建新installation。可是 `evaluate` 要求传入state与本安装的 `fresh_state()` 完全相等；没有“evaluate后更新elapsed/event_count再继续”的接口。FreshState里有 elapsed_seconds/event_count 字段，不能仅凭字段存在宣称路径推进已实现。

该restricted模型的数学过程可以取活动态dX=mu dt+sigma dW、g=X、命中后等待delay再从距离a重启；但若delay>0，路径级Markov状态必须包含active/hold模式与剩余不应期（或等价age），不能把确定hold悄悄删成瞬时reset。当前期望算子正确保留了delay；欠缺的是可消费的路径级状态/事件合同。本次没有判定现有期望公式有错误。

S20把两个这样的窗口期望组成神经映射，其文件开头已准确限制“不为任意streaming状态提供精确闭合”。其中金融sigma_f与神经sigma_n分别命名；S14中的金融sigma也不等于神经ODE里已经有sigma dW。

### 3.4 离散停止阈值不是连续guard

S24的状态是整数posterior索引；`forward`只读已验证Q行并按固定平局规则选动作。只有observe动作的children为相邻两个索引；terminal的children为None，`observe`在此明确抛ValueError（268–275），不是终态self-loop，也没有独立 `stop()` 方法。它可研究离散Bellman/停止策略或阈值切换的敏感性，不能借“首达阈值m”一词套用连续saltation或Brownian路径梯度。独立peer对该文件和README给出相同结论；本审计随后也全文读取同一blob。

## 4. 新边界定理的字段映射

“已有”只指上述固定源码真的提供该对象，不表示本次重新验证数值准确性。“缺失”限本次已读执行路径。

| 新定理需要的量 | 现有可复用字段/函数 | 必须新增或澄清的内容 |
|---|---|---|
| 事件前后状态q−/q+及模式 | S14/S21四维state、S10完整State | ODE分支没有mode/事件前后状态记录；安装epoch不是动力学mode |
| 连续f−/f+ | S14._flow的flow；参数内连续光滑域 | 明确两侧mode、输入延拓与reset后flow；不能从Stem的单步映射唯一反推出f |
| f_q、f_theta、f_u | S14的fy/fp/fu；S23七列抽取；S21反向积分 | 两侧分别绑定同一参数版本及坐标图，增加事件直接参数项 |
| g(t,q,theta)、n、g_t | S14有金融margin和严格继续域拒绝 | margin不是已有的event guard；需新guard函数、方向与导数 |
| gamma=g_t+n·f− | 没有对应返回值 | 横截合同、有效邻域；gamma为0或无法排除0时拒绝使用该公式 |
| R(t,q,theta)、R_q、R_t | S10.initial、S18fresh_state/rollback不是这个R | 新物理reset与两侧维度；不能用重新初始化冒充已声明reset |
| 事件时间tau/根定位 | S14/S21仅固定segment时间；S12/S13只有查询T | 在连续插值上定位并记录根、方向、容差/误差范围；固定mode顺序、孤立事件和无Zeno |
| running L−/L+ | S15/S14/S21为固定观察平方损失 | 若选择0须显式固定；一般running cost及L−−L+项目前未接 |
| junction ell、ell_q、ell_t、ell_theta | 无此执行入口 | 新合同，不能把固定观察损失jump自动视为状态触发junction cost |
| terminal Psi与伴随符号 | S21固定观察residual跳跃；初值梯度 | 显式p=−lambda转换；terminal若0也须声明 |
| S与costate jump | 现有仅平滑段fy和固定观察jump | S=R_q+(f+−R_qf−−R_t)n^T/gamma及完整成本项 |
| 静态阈值/重置参数 | S23已有金融七坐标 | 新g_theta/R_theta/ell_theta独立字段；旧金融boundary_gradient不替代它们 |
| 扩散sigma、滤过、路径状态 | S11–S13有固定标量Brownian-law参数；S18有存储源绑定 | 不存在通用神经SDE路径接口；须另给噪声、Markov状态、采样/首达误差与观测合同 |
| stochastic value matching | 现有Call/risk/mean/Q各有不同目标 | 不存在同一reset代价下V−、V+及边界迹合同；法向导数不能由值匹配独自决定 |
| 来源/预算/成本 | S10模型/runtime身份；S18source_pins/epoch；S20调用账本；S21nfev和稠密存储 | 新guard/reset源与版本加入身份；事件定位/导数/失败/总资源另计，不能沿用旧资格为新分支背书 |

## 5. 最小可实现的下一步：单事件确定性Phase adapter

### 5.1 复用范围

新建隔离adapter，保持S14、S21、S23原字节和现有正常资格不变。使用原四维state和固定分段输入，复用 `_flow` 的flow/fy/fp/fu、现有七坐标映射与稠密前向轨迹。先限定一个事前声明、位于段内部的孤立事件；不同时引入随机扩散、多guard竞争、可变mode图和通用owner框架。

可以选神经状态guard `g=z0-h(theta)`，配显式reset参数；这是一个新的神经事件设计，不能把它叫作原金融自由边界default。原金融资产图的继续域准入继续保留。若目标确实是asset=b的default，则现有 `CachedFinancialCell` 会拒绝该点，需要另外定义边界外模型与单侧导数，已不属于这个最小adapter。

若reset只更改部分坐标，必须完整定义其余坐标如何保留；不能因某个坐标被清零就默认所有历史敏感度消失。也不能通过隐式 `initial()` 丢失其余动态状态。

### 5.2 最小事件记录

一条事件至少应保留：原flow/参数图/guard/reset/代价源身份，mode_before/after，tau与定位范围，q−/q+，f−/f+，g/n/g_t，R_q/R_t，L−/L+，ell/ell_q/ell_t，gamma、v、b_ell，S，以及所用伴随符号。阈值或reset可编辑时，再保存g_theta/R_theta/ell_theta。所有量必须来自同一事件、同一参数版本及同一左右输入合同。

固定段端已有输入切换与观察损失。本次最小合同排除事件恰落在这些时刻；否则需要声明同刻顺序与联合变分，不能随实现调用顺序决定数学含义。最多一次事件是明确的有限合同；它不是对一般多次reset系统的无Zeno证明。

### 5.3 已有lambda代码的正确接线

新增定理中
`v=f+−R_q f−−R_t`、`b_ell=L−−L++ell_t+ell_q·f−`。
若继续使用S21的正梯度lambda变量，则由p=−lambda得到

`lambda− = S^T lambda+ + ell_q − (b_ell/gamma)n`。

这不是现有观察jump公式的替换；固定观察jump仍按原损失和顺序处理。新事件是另一个有自己身份的边界操作。无junction cost时，只要两侧running cost不同，就仍有最后一项。

静态theta进入guard/reset时，事件时间与切向映射为

`delta_tau=−(n^T z−+g_theta^T delta_theta)/gamma`，

`z+=S z−+[R_theta+v g_theta^T/gamma]delta_theta`。

在定理的p符号下，事件的直接参数梯度为
`ell_theta−R_theta^T p+−mu*g_theta`，
`mu=(p+·v+b_ell)/gamma`。
换成lambda则为
`ell_theta+R_theta^T lambda+ + [(lambda+·v−b_ell)/gamma]g_theta`。
这只补事件项；连续段、终端和初态的参数链式项仍要保留。若固定policy也依赖theta，要明确相应总导数，不能无条件用包络原理消去。

### 5.4 第一轮真正可验的闭合条件

准备代码后再独立冻结和准入一次有限新实验，目标应是：

- 同一前向轨迹上的单事件时间、reset结果与新导数记录齐全；
- 独立的小型闭式事件例和实际Phase实例各自按预定范围比较，而不是重跑旧控制套件；
- 比较完整事件时间导数与故意只用R_q的负对照，能暴露漏项；
- 保留grazing、无事件、额外事件、同时事件、reset越域等拒绝/未覆盖状态；
- 记录前向/反向flow求值、插值、guard定位、reset、Jacobian/事件pullback、源读取、整体CPU/wall/RSS和失败partial计数。

旧ODE容差不是严格浮点误差证书；若只用普通F64事件定位与差分，本轮结论只能是声明容差下的数值资格。数学上使用gamma非零仍需明确局部条件；若要宣称机器级严密包围，需新增对应区间界，而不能把一次非零浮点gamma改称已证明横截。这些是下一次实验应冻结的验收边界，本次没有执行其中任何项。

## 6. Brownian分支的下一步为何不同

S11–S13已有很有价值的固定首达律及其参数Jacobian，S18能把合法目标编成实际F32参数。它们可以继续作为**分布级接口**：输入参数/期限，输出mean/current/Laplace及误差范围。没有必要为了调用新ODE saltation而把现有分布接口改成伪路径接口。

若后续必须实现真实SDE首达/reset Cell，需要先补：

1. 完整Markov状态，包含活动/不应模式、坐标、时钟或剩余不应期、版本与观测前沿；
2. 固定的漂移/扩散、Brownian信息集与随机数/驱动身份，以及实际hitting采样或近似方法的误差合同；
3. 同一任务成本下的value matching：V−=ell+V+∘R及其允许的切向导数；一般法向导数还要由PDE/边界问题决定；
4. 与有限差分/路径耦合或分布参考对应的验证方式、实际成本和失败留痕。

不能因为g=X且mu≠0，就用`delta_tau=−deltaX/mu`替代Brownian first-passage变分。也不能将现有operator的sigma正值门改成sigma=0来强行借用确定性定理。原已审数学稿已给出带扩散二阶项的边界关系与反例；本次源码审计发现的缺口正是这些路径/代价/边界字段尚未接上，而不是缺少一个形式上的FBSDE名称。

## 7. 版本与证据范围保留

论文仓neuron/README明确是重建执行的证据，绑定旧 `30b15bf...` 源快照。其SOURCE_PROVENANCE中Stem为blob `8f8a92a1b9516e702660f2f103d491989348666c`、15362 B、SHA `9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b`；本次现行Stem为blob `c3feaf2f06fb22f424b668a4c3076c7284ff2ba9`、15886 B、SHA `886f48b9295c16763c3c0e8caa8dd3df5caf86171bf16a3cfc2c595787d9f9b1`。两份不同身份不能自动共用执行结论，旧快照本身并未因此失效。

本次没有重新统计README中的模型步数、1536面板、原生调用或binary stopping资格；没有根据报告中的同种子恢复、平均误差或小型数值示例制造新泛化/速度结果。也没有重新验证金融核、mpmath/NumPy/SciPy依赖实现或HIA生成机器码。

给Root的可操作结论是：**优先完成一个与现有Phase伴随同源、符号明确、单事件有限范围的guard/reset adapter；分布级Brownian首达编译器继续保留独立接口。** 无需重跑既有模型来确认这个源码层区别；新分支是否正确、是否有任务收益及完整成本，只能由其之后独立冻结的实际实验回答。
