# 七臂、故障与成本的精确化补充 V1

本补充不修改原五份设计原件，不引入新候选/超参数/执行。它把原方案已有七臂和固定预算写成实现时不能自行选择的规则；执行条件仍未满足。加入新的 DESIGN_FREEZE_V2.json 后，V1 清单保留。本补充第3节明确收窄原 DESIGN §8：未采用候选不运行E；其参数和V结果仍完整保留。该决定发生在0任务数据读取、0执行时，不是看结果后的删选。

## 1. 共同量与三个不同“精确”

所有 θ 指25个实际 V/local/bias 数；θ_ref 是本代真实 adopted parent。X/Q/K/W 完全相同的情况下：

- 原 Reader 的 S 是被测真实 Q24 前向，进入真实 Cell 后的轴值必须相等。
- φ 是从固定整数 W 得到的 exact rational 连续 affine derivative，用于理论和精确参考。
- φhat 是 THEORY 定义的 HIA Q24 eligibility，不被叫作整数程序的精确导数。

每 batch16 的所有原前向在同一 θ 下执行，再更新一次；batch 内不在线改 θ。所有臂优化同一“半平方 + λ/2距离到本代parent”的目标。选择和报告使用不乘1/2的 Brier，不能错用一半阈值。

## 2. 每臂的唯一更新含义

frozen：始终θ0。它不用训练额度，但V/E实际读取仍计费；选择状态可直接标 NO_UPDATE，不能因“没有提出坏候选”记自动采用成功。

hia_local：按 THEORY §4 的三个舍入步骤形成 ĝ，再按 §5 的 lattice projection 更新。η=1/2、λ=1/1024，4个epoch，每epoch16batch。中途不因为训练loss上涨缩步或回滚；候选是第64次更新的原输出，失败则无candidate。

reverse_mode：将 exact rational φ 一次明确转换成float64，构造 f=θ·φ，在当batch的连续affine目标上用reverse AD；无momentum/Adam/early stopping，η/λ/epoch顺序和主臂相同。每步结果以nearest-even量化到Q24并作同box投影。所有训练及评价的实际预测仍从原Reader读取，φ图只产生gradient。不能用straight-through estimator再称这是同一个冻结基线，也不声称它测的是完整网络BPTT。自动微分包/版本待源码冻结固定；不是选择更有利版本的自由参数。

box_lsq：对本代256例同一φ，A=[Φ/sqrt(N);sqrt(λ)I]、target=[y/sqrt(N);sqrt(λ)θ_ref]，bounds分别为24项[-1,1]和bias[1/4,3/4]。固定dense float64、method=bvls、lsq_solver=exact、tol=1e-10、max_iter=500。收敛后独立重算 g=Φᵀ(Φθ-y)/N+λ(θ-θ_ref) 及 G=θ-clamp(θ-g,lower,upper)；要求finite、原primal范围在1e-12数值容差内且 ||G||∞≤1e-8。随后唯一Q24量化/投影形成candidate。未满足不接受candidate，不增加迭代/换solver。它是数值求解连续凸问题，不是严格的精确最优证书或离散目标全局oracle。主效用始终由候选普通Reader输出重算。

two_sided：每个batch用固定方向 z∈{−1,+1}^25，c=1/128。θ±=Π_grid(θ±c z)，分别对16个同例用原Reader计算 F_Q,B(θ±)，包括正则。ĝ_j=[F_Q,B(θ+)-F_Q,B(θ−)]z_j/(2c)，η=1/8，下一点Π_grid(θ-ηĝ)。loss差与投影之前的更新可用Fraction，从而没有未声明epsilon；方向本身不按loss筛选。2epoch×16batch×32forwards=1024。边界投影使两边不对称、量化不光滑，因此不声称对某个原真实梯度无偏。这个臂没有调用HIA学习核，算法费用仍全部计入。

last_row：以本例最后目标行 i=n-1 的 μhat_i/2、X_i/2（分别nearest-even）替代全窗 φhat_v/φhat_l，bias仍为Q；其余主臂规则相同。不是把梯度全置零，也不是只截取输入让前向任务变简单。全固定前向仍16行；本臂的梯度偏差不受THEORY主臂ε_g保护。它与主臂计划call数相同，但scalar工作/内存可不同，按实际记录。

shuffled_credit：先得到当batch16个原实际残差 r_i 和原完整φhat_i，再把 φhat_(i+1 mod16) 的前24坐标乘 r_i；bias项仍用 r_i。梯度形成/正则/投影/epoch均同主臂。排列是在已经冻结的batch顺序上固定循环位移1，没有按标签避开“碰巧同类”；实际同类/异类配对数只在结果中描述，不改变实验。

独立 CPU signed-integer/Fraction 检查器不能作为第8个独立学习臂；对同一次HIA原件的复核不新增科学执行分母。

## 3. 失败分母与意向采用

优化器、HIA、CURRENT或预算失败产生 FAILED_NO_CANDIDATE/NO_ADOPTION，不给该generation记成功。下一generation如继续，明确从最后实际adopted parent开始；这不是重试同一generation。连续两代成功标记要求两次真实accept和两次next-use都存在。

E上若学习阶段失败但旧parent仍合法，可对该真实保留parent执行原计划E，作为“保留原模型”的意向采用表现；失败原因仍在同一行、不能仅把其效用当successful optimization。若E本身没有完整原预测，整个相应跨seed均值标 INCOMPLETE，不对剩余seed算一个貌似完整的平均，更不把missing预测填0或oracle。

各generation被拒绝的candidate可以在E解封后的同一次预先列明批次作描述性评价，但不会再改变adopted选择；其费用必须单列。若资源合同只覆盖adopted和θ0，应在实际source冻结前删掉这个可选描述性输出并记录更窄范围，不能运行后挑是否展示。为了本版避免这种选择自由，固定只评价θ0、adopted1、adopted2；所有未采用候选保留V原预测与参数，不额外读取E。

## 4. 共同预算的严格解释

每臂每代最多1024次普通Reader训练前向、同一256训练label，candidate数1、固定V机会1，same shape/parameter class。box_lsq可用更少forward解决连续优化问题；算法不会因没用满ceil而被扣分，也不要求做无用重复。每seed/arm额外共享1200秒active phase总wall预算与2GiB RSS上限，包含实际train/validation/next-use/final-E（不含等待其他seed的空闲时间）。报告同时保留端到端calendar耗时和active phase累计，不能把多个phase各自1200s冒充一个unit预算。

共享源码build与data preparation有独立一次性ledger，记在全实验总成本，并另给按56个unit分摊的口径；不把它们从总成本抹去。共同shape/labels/forward+wall+RSS上限是多约束matched-budget定义，实际消耗可不同。只有实际共同cost区域上的utility差能支持同预算比较；资源耗用曲线没有观测点时，不靠插值/外推宣称优势。

reader输出、参数publication、CURRENT、真实Cell提交、scorer/evaluator和原件写出在科学路径中都计费。资格阶段的build/测试/工具成本独立列为工程成本，不能把学习器运行的额外计算错放工程栏。当前没有任何实际成本数值或性能结论。

## 5. 方案冻结与可执行冻结的区别

DESIGN_FREEZE 固定的是本假设、算法、阈值、数据划分规则与边界；不是已经获得科学执行GO。R1完整资格、归档数据SHA/固定ID、真实HIA源/库和oracle、runnable harness/依赖锁仍是明确空缺。不能为了完成本片而把待填hash随意换成当前任意文件。

将来首次source freeze必须将以上0执行状态转为可检查的具体文件/命令；开始前root再审。若未完成，则本轮交付是完整可实现计划，仍应列为待实现LEARN任务，而不是已经关闭效用/RSI blocker。
