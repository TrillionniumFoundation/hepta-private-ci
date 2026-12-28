# 已保存 278 状态的精确局部优势扫描：V3 冻结方法

## V3 显式修订与原失败保留

V2 的唯一父尝试 9b13bd 已 exit2。原 PROCESS 表明 child_launch_attempts=0、child_pid/returncode/wait4 均 null，unknown_launch_outcome=false，科学原件字节0。完整 traceback 指向第一次 read_pin(interpreter) 的任务 owner 条件；该位置在 Popen 之前，不能混同已启动科学或资源超限。原 claim、源码、失败归档和原回执全部保留。

当前平台解释器的只读实测 uid/gid 为 65534/65534，mode0755，任务 uid/euid1000，完整原 SHA 不变。V3 为这个明确固定路径/完整 SHA 的平台解释器使用单独 read_interpreter：精确 uid/gid/mode、canonical resolve、稳定原字、禁止 group/world write。普通任务文件的 read_pin 和 worker 的 owner 条件均不变；没有通用 owner 放宽或后备入口。

V3 的 attempt_id 为 causal278-platform-interpreter-v3。新 execution 和新 claim 不复用 V2；原 objective/scientific key、worker、页 writer、core、11输入内容以及所有 CPU/AS/wall 数值不变。父在启动前验证原 V2 zero-child 回执及其失败归档完整 SHA，原 V2 claim 的 envelope 身份也必须相同。原 V2 父成本不抹去，V3 若获准将是本问题最多第一次真正科学 child，而不是自动重试。本文及协议仍 source-only，root 单独审定本次唯一 request 后才可执行。

## 1. 本次问题与上游来源

本次只处理既有 exposed128_iid_00、ordinal 49 的完整 278 状态世界。候选固定为已完成原 177 世界运行中的 e6e85… checkpoint，基线固定为同一运行引用的 R3。读取两份原始 reference_r3 全状态价值差、原 e6 动作、完整 12 处动作差记录、原世界 raw_laws、案例身份与原完成回执。11 件输入逐个按完整字节 SHA 固定；所有输入均为已有结果，本次不生成状态、标签、H、Q、Actor 输出或新的价值向量。

e6 回执必须明确原运行完成、子进程成功、完整科学 manifest 已核验且输入未变；七个案例输出的完整字节必须对应其 retained_outputs。同次 H48_IDENTITY 只消费身份字段，关联世界、动作和 e6 checkpoint，不读取 H48 数组。原 R3 全动作由 e6 加原 12 处变化反向还原，随后必须与原 SAVED_BASELINE_PINS 中完整动作 SHA 相同。基线模型与原引用模型身份另行核验。world 与 delta、summary、identity 还必须对应已冻结 saved597 原输入。

原输出中的 learned、independent 是两条固定 evaluator law。这里没有 candidate-owned law 更新或混用另一执行时刻的转移。完整世界的 masks、原状态次序、严格递增 successor 索引与 tick 都保持。原 terminal 动作为 0、4、5。

## 2. 等式与计算范围

设共同固定 law 下的原值为 Vπ、V0，原保存差为 Δ = Vπ − V0。候选策略选中的归一化非终止转移矩阵是 Pπ；终止行是零行。有限 DAG 中 Pπ 为严格上三角矩阵。定义：

a = (I − Pπ) Δ。

由两条固定策略的 Bellman 等式：

a = rπ + Pπ V0 − V0，且 Δ = (I − Pπ)^(-1) a。

本次只计算左式。每个状态读取已经保存的 Δ_i 和 successor Δ_j，完成一次加权边扫描；不按逆拓扑构造新值，不调用原 evaluate、_row 或 verify_baseline。原 continuation 费用在两条使用同一候选动作的差分中抵消。终止行直接得到 a_i = Δ_i。

原完整 raw law 通过逐字相同的 frozen_value_core.prepare_law 验证和归一化。该函数先对每条合法 continuation 收集原二进制浮点字的精确 Fraction，再除以该行总 raw mass。它会处理所有合法动作，虽然残差只扫描候选动作；这项新增归一化不是免费复用，必须计账。_row 本身消费已归一化 p，本次完全不调用它。

对于动作未变的 266 个状态，两 law 的 a 必须精确为零，共 532 条恒等式。出现任何非零都保留完整坏行并将本次结果判为失败；不得舍入、加容差或把它解释为真实因果损失。

T4 = {11,14,17,20} 来自此前“动作变化且全路径 Δ 为负”的选择，不预设等于 {a<0}。本次全 278 行、两 law 都保存，正、负、零都不筛去。

## 3. 可导出的状态策略计划

若两 law 全部绑定与恒等式通过，令 B 是两 law 中 a<0 的状态并集。只在 B 把 e6 动作还原为同一合法 R3 动作，其他状态保留 e6，保存唯一 278 字节状态策略计划。

对任一 law，B 上还原动作的相对 R3 局部优势为零；B 外原候选优势非负。因此新策略的局部 forcing 全非负。其合法有限 DAG 逆算子是有限个非负矩阵幂的和，所以新策略相对于 R3 的所有状态值非降。

这是以已绑定原 exact values 正确、同一固定共同 law 和共同状态语义为前提的充分推论。本次不重新证明旧 DP 的实现，也不重新计算新策略的价值。它不声称保留 e6 的全部正收益，不是全局最优，不是共享神经权重的实现，也不是 NDU、交易收益或全部 177 世界的接受。原失败 checkpoint 与原质量门不改写。

## 4. 精确算术和成本账

冻结规模是两 law × 278 状态：556 个保存 Fraction 解码、556 条局部残差、532 条 unchanged-action 等式。候选选择边最多 2×278×64=35,584 条，每条一次 Fraction 乘法与一次累加，每行一次减法。

原 core 的合法动作归一化边最多 2×278×3×64=106,752。每个成功完成的 core 调用，按其完整返回边数记录同样数量的 raw-mass 加法与归一化除法；记录 1+7×278+2E 次 stored_word 解码以及合法 continuation 行数。核心 started 与 completed 分开；若在核心内部被资源门中断，不把尚未可观察的部分工作写成零。完成块计数不等于所有 Python、大整数或验证比较的机器指令数，独立 wait4 记录覆盖实际子进程成本。

每个保存 Δ、所用归一化 p、乘积、累加及最终 a 都受 8192 位规范化分子/分母界约束。超界保留前缀并失败，不换算法、不降精度。既有 Fraction 字符串须原 canonical 表示且不超过 5000 字符。本次没有 LP、训练、head、Actor、native target 或新的 DP。

## 5. 输出与部分失败

每 law 全 278 行以原状态次序追加保存，每 32 行一页，共最多九页。每行包含 state、tick、原/候选动作、是否变化、原 Δ、传播项、精确 a 和所扫描边数。JSONL 引号、分隔符与换行均计入 16 KiB 行界。每页至多 512 KiB，进程仍设置 1 MiB 单文件硬界；每 law 总页界 8 MiB。

页以 exclusive create 创建，短写累计实际字节和 SHA。写入异常后禁止继续；关闭页执行 fsync。声明的是已完成页的 fsync，不把未完成页说成逐行掉电耐久。失败时保存实际完成行数、字节、页 SHA、close 错误；父进程收集所有真实前缀。每 law 的小报告索引完整页和所有正负零状态，不只写好结果。

科学目录最多 16 MiB/64 个文件；完整原件加冻结源/输入的归档输入最多 20 MiB/128 个文件；ZIP_STORED 不依赖压缩率，最多 24 MiB。实际 archive 每个成员再次逐字核对。过程回执与 archive 分离，避免自身 SHA 循环。资源或硬杀导致 worker 无法写 RESULT 时，父原流、wait4、现有文件仍保留；整体失败或 unknown，不重试。

## 6. 加载、资源和唯一执行

原 core 与页 writer 都通过已经验证的完整 source bytes、ModuleType 和真实被绑定 origin 编译加载。不会由 SourceFileLoader 访问未绑定任务 pycache。原 V1 源逐字保留，V2 只加强来源、页保存、完整计数和受限封套；本次 source-only 静审没有调用这些模块。

父进程 CPU 8/10 秒、AS 512 MiB、wall 60 秒，子进程继承后设置 CPU 7/8 秒、AS 256 MiB、单文件 1 MiB、FD 64、CPU0、nice15。子 hard8≤父 hard10；没有提高任何继承 hard limit。worker alarm10 秒，父观察子 wall15 秒。CPU 与 wall 不混为同一种成本；父子成本分别保留，hard CPU 和界为18秒，父原软预算8秒也独立存在。

正常父进程只发一次 Popen，独立 os.wait4 记录子完整 rusage。使用固定 workspace 路径的 create-only claim 与执行目录；claim 后失败仍不重用。Popen/preexec 异常的未知结果不因缺少 ENTRY 文件而自动改成“未执行”。无自动重投、不修改云 UNKNOWN 账本、账户、registry 或旧实验。

运行的 Python 可执行文件按完整字节固定。这里使用普通 Python 标准库与已核源码的有界执行，不宣称新增 seccomp、完整标准库供应链证明或硬件执行 attestation。必须等 root 审完冻结协议、父源码和唯一请求后，由 root 单次启动。

## 7. 当前状态

当前全部是 source-only。原 T4 一次 LP 已完成，和本次因果扫描是两个独立问题；这里不重跑 T4，不使用其分离向量决定扫描结果。全部 11 输入、三新/旧任务源、协议、方法、解释器及必要原来源都在 READY 中固定。实际行、负优势集合、状态策略计划以及 scan 成本均尚未产生。
