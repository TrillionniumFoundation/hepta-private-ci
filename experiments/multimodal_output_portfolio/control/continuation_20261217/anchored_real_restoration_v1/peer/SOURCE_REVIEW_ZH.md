# Anchored 单轮真实恢复链：独立源码审阅

## 结论与身份

本轮逐字静态审阅未发现需要阻止 ROOT 进入最终合同审查的科学或接口问题。最终 coordinator 为 run_anchored_restoration.py，Git c9fc25b68862716430dbc495baef5af68bf64608，112718 B；norm 为 bc98f810dc528246bd07f38d6ed93a5cd653bbdd，27867 B；LP child 为 c985d90eb3f5137b5f92c97f3f7524ba0fee5391，42094 B。本结论不等于已运行，不等于存在可行 θF，也不代替实际运行后的独立数据接收。

coordinator 原完整 1726 行 ec400b490f5b2f4a77e9049ce83b6e02f08eab32 已全文阅读；最终仅增加终态后 stdout/stderr 各 1 MiB 的 2 行检查。最小补丁 7bf39f8767db427ac767343a770feeddd3ce3db1 正反还原全文相等。最终完整补丁 08658edcafad75dbeb999477c64b33fe32ba7a5d 有 25 hunks、554 新增及 316 删除行，对旧 cc3daea598129b95d432422760c15bb182842886 双向全文相等。norm 517 行与 child 769 行全部阅读，亦核原完整差分双向相等。

本审阅只做文本、数学、JSON 和身份核对。没有执行源码、AST、import、Torch、模型、VJP、LP、codec、receiver、H 或项目测试，没有写 ref。报告对象留在现有 Git 项目；没有把未落盘的 Library scratch 路径声称为实际文件。

## 1. 原 θ₀、当前锚点和可行性参照没有混用

原 θ₀ 保持完整 3308492 B，SHA256 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8。当前锚点仍是此前正常独立接收的 lambda_1：SHA256 0f54dab2f46a6f386d1c4677597f4b9d30647c7b054f55596fb65222cdac08f2。它是 79/96 原 κ 通过的部分恢复点，θF 仍为空。

入口核完整锚点 checkpoint/layout/assessment、原 producer manifest、八件 78-member 原树 ZIP，以及前次独立 PARAMETERS、RATIONAL_AND_QUALITY、STRUCTURE_AND_DECISION 的身份。新模型从当前锚点加载，全部 16 个 F32 leaf parameter 显式 requires_grad_(True)，再整 checkpoint 字节回读；没有调用仍硬绑定原 677d 的旧 trainable factory。

新 signed deficit 是 κ−Q(θbar)，filter 参照 Hbar、Sbar。实际最终 L2 编辑却始终比较 candidate 与原 θ₀。以前得到的较好点不成为新的 1/8 球心。原 κ 没有更换为 Q(θbar)，此前附加的逐行 baseline nonregression 没有恢复成硬门。

精确半径输入为正常独立接收 PARAMETERS.json，Git 23eec31ae9c0f91d85e7096baa50cc37f59c94d5；该 pin 又在同一正常 RESULT a24e93d04a6525ab573894288d92e66f618429d2 的 detail list 中。入口不只看一个 norm=true 布尔值，而核两 checkpoint SHA、全部 827123 字、291920 保护字与 535203 自由字、精确平方距离及保护块逐字相等。余量规则没有正值时按预先固定规则停止，不宣称原问题不可行。

## 2. 共享反馈链是真实新增的代理路径，但不是硬 codec 导数

anchored_feedback.py da83ea30476329cf4bb751005b7e6295ee08c425 和 anchored_restoration_proxy.py db4d5a2a4f00264b5a5f7417f05dfa40134e2832 与已审功能包逐字相同。每个 context 只有一个共同 θbar 模型和一份图，先捕获 6 个非文字第一分支反馈参考，再做 6 个 quality VJP；8 contexts 共 48 个完整原生 F32 梯度、48 次反馈 forward 与 288 次 backward callback。

图逐项核实际锚点 initial state、9 个 policy/state、76 个 raw head commitment、实际反馈 F32 字，包括 −0；真实完整字段不由 toy 输出推定。所有 16 块都参加梯度接口，None 明确物化为原生全零 F32 字。每个梯度保存 3308492 B，原始48件合计158807616 B，无有损压缩替代，也没有沿用旧梯度或旧 Gram。

代理包含第一非文字 emission → smooth feedback → shared advance → child policy / 后继 heads 的链式导数。保留的两个原分配代理为 continuous 与当前 Hamilton count cell；fine64 使用 continuous proposal 明确声明。六个质量输出仅在 F64 表示意义上锚定实际有理质量，不把这当精确硬质量验收。参考在 θbar 捕获；离开锚点后重新捕获不能被称为同一个固定参考函数的有限差分。

这仍是声明过的第一阶连续代理。Torch 对 F32 图的 autograd、straight-through feedback、连续概率和 codec 代理均不构成离散参数字、真实 codec 或 Hamilton 跳变的精确导数。新方向后续必须走全部实际端点门。旧 7 个 public child group 的 helper 仅用于当前已核锚点，不能外推任意未来锚点都具有此分区。

## 3. 保护子空间与全新基底

实际更新固定保护 adapter_w、adapter_b、head0_w、head0_b 共291920字；其余535203字可动。全16块共同求导不等于本轮允许所有827123字独立更新。保护范围在构造 h*g、精确 norm、最小 dyadic σ 和全部2304 GᵀB 收缩之前投影掉；因此没有借旧未投影 Gram 为新方向背书。

norm 采用五组299指数桶、每桶精确 int64 非负累加，再导出1495整数，平方和共同分母2^446。298个固定 exponent 候选覆盖−149至148，以当前收到的剩余 L2 余量选 σ。8个原固定 norm fixtures 保留为13词独立功能案例；48 native norm 与2304 contraction 不因 fixtures 通过而视作独立重证。

每列构造保存完整原梯度 SHA、σ、精确平方和及最小性 witness；第二轮逐块读取全部48原件，4096词固定块顺序重做2304项 F64收缩；再次全流 SHA 对账。A 仍是实际 binary64 收缩的保存矩阵，不能称为实数神经导数的严格区间证书。direction 按48次独立 mul/add 固定顺序重构，不用 fused multiply-add，也没有只修改 policy115。

## 4. 一个有界 LP child，与父任务共同计费

child 仅消费当前 ANCHORED_MODEL.json 与固定输入、源码，使用既有隔离 SciPy1.17.0 / NumPy1.26.4 Python。没有安装、模型导入或 H 调用。父任务只 dispatch 一次，要求至少还剩27wall/17CPU的固定子包窗口；子进程继承唯一科学 cgroup，自己再核相同 /proc/self/cgroup 路径、单CPU5、nice15、1GiB、swap0及原 quota。

父 check 使用 max(自身CPU+已回收子CPU, 整个新cgroup累计CPU)，不为启动前费用扣信用。child 尚运行时 cgroup cpu.stat 也包含其费用；不只等 reap 后才计费。child 自身12CPU/20wall、发布15CPU/25wall、RLIMIT15/16，不可加到父180CPU/240wall之外。父实际 kill/wait 仅针对自己创建的 child；没有观察到终态不能正常出版。

正常路径必须完整接收 child 原8文件与7-payload manifest，逐字 hash、实际 exit0、同 model/source/cgroup，以及完整单次 solver 结果。日志循环中的终态 break 过去绕开尾段1MiB检查；最终仅2行补丁已在 adopt 前补上 stdout/stderr 各1MiB校验。这个修正不改变 LP 或实际候选。失败前缀、非零终态、超过资源帽都不能算科学负例；强制终止或出版尾段失败也不能保证有完整正常 receipt。

195行、97变量和全部96原质量位置保留。HiGHS-ds只调一次，4秒/10000次迭代；threads=1、parallel=False、两feasibility tolerance=1e−10、small_matrix_value=1e−12。源码记录所有完整缩放矩阵小项（包括τ列），不以Python无警告证明C++没有删小项。数值status0并非原矩阵最优证书。

child保存原单位 d 与向上F64 dbar 的独立 primal/weak dual；父又重做全部4608项原单位primal，精确L1与两种t-bound布尔值逐项一致。父明确没有重算 child dual，也没有独立重做 VJP、native norm或Gram。

## 5. 全三端点实际门与目标边界

同一方向的 λ=1、1/2、1/4 三 checkpoint 在首棵新实际树之前全部冻结。保护块跳过add-zero，最后仍复制原 θ₀ 的完整字节并核相等；自由块按当前 θbar →独立F64乘加→box4→F32 RNE。随后完整 actual model factory回读所有16块。

每个新端点都评估8训练contexts、73物理叶、76媒体、三种实际分配律及三profile。总24树、1824 head/各codec操作，全部288质量位置保存；不可用law保留其32个位置，不能从报告中删掉。root和跨context child的真实literal-key分区在profile验算之前记录，不能按root拆child来隐藏alias。

proxy exact/upper flags false 仍完整评估三个实际端点，也不直接否决实际候选。真实 domain、完整性、文本19字节及73叶等号、保护字、box/有限值、原θ₀总L2、全部原κ和精确finite filter分别验收。CELL_EXIT/PARTITION_CHANGED独立报告；没有把它们与实际κ失败混成一个原因。

filter只允许预先规定的H/S进展，排序为(H,S,对原θ₀的精确F32编辑平方范数,固定λ顺序)，不使用NDU或heldout挑点。三profile和原训练资格比较仍完整保存。共同θF必须满足全部96原κ及所有其他实际门；否则即使正常exit0也最多为部分恢复/无恢复。历史旧点可保留，不篡改旧决策。

这是可行性恢复步骤，不是原“全模态 encoder→全局 NDU optimal portfolio”目标已达成。本包没有新的foundation encoder前向/训练，没有paired mean/NDU目标臂，没有全局最优或部署声明。下一目标训练只能在 ROOT 独立接收共同可行θF以后另行固定。

## 6. 观察与验收范围

正常日程215 scopes、430边界；连同origin和publication snapshot共432份原始snapshot。RUSAGE_SELF是父进程累计/inclusive数据，child/cgroup总量另列；不得把嵌套时长相加为独占耗时，也不得把父peakRSS称为整个cgroup峰值。recording_failed=false本身不是完整证书：必须核expected各计数、栈、errors、全部边界和正常终态。

已阅读ROOT实际功能接收 f31aba56c14603db825d8455c12fee2a6603988e、终态488770e0d5ac38a345c33a3984568bb0ef0c415f、13612B功能RESULT及694B MANIFEST。它们绑定CPU5正常14请求、8autograd、2固定FD，并保留此前CPU0超时原因未证。它们只确认固定合成功能，未执行本新实际模型链。最终 PROCESS、预算与作者DEL另由合同附审绑定；本源码结论不代替ROOT实际资源准入、一次执行及后续独立接收。
