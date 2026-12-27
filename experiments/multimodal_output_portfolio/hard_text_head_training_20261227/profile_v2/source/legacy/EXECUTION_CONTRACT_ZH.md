# actor72 v2：真实硬输出生产与完成后缓存消费

## 1. 本次确切范围

这是一项新的、分为 G 和 C 两个正常进程的研究合同。当前交付只有源码和静态准备，不表示任一科学阶段已执行或通过。旧的 actor72 v1 自定义三个模块在工作区更换后没有可验证的完整原字副本；本包沿用明确的新 v2 身份。已保存的核心 packet、旧 SHA 和丢失事实保持不变。445 的六个 actor24 模块以及 35 个继承模块按现存逐字来源复制，不修改旧 Bank、Tree、work、evaluate_actual 或 learned22 study。

G 使用固定的两个已暴露训练输入，即原银行索引 8、9。原 825327 个参数、32 个 kernel 词、embedding、missing 和公开 packet 来自已完成 C0 的紧凑 N2 原件。Walsh gain/bias/mix 仅来自已通过局部资格的 `fwd_002_input_*` 三数组。新 learned readout 使用预先写定的周期势 `((arange(3136)%9)-4)/8`、八个 mix=.5；actor_mass 的 24 词全部为零。没有据目标选择特征、j、mix、权重或候选。新 owner 共 829287 词、23 块。

G 实际生成一棵动态 21 节点 N2 树和一棵同 owner 静态 N2 根树，全部末状态均经过原 composed/head、输入掩码、整数序列化和实际 codec 解码。它不是线性 critic、连续叶扩展、旧 M 迁移或只写评分表。动态 42 bundles 加静态 2 bundles，合计 176 个真实 payload。

G 不计算递归 C0/NDU，也不计算或采用参数更新。C 在 G 的真实正常进程成功、两层完整归档和全部返回已经通过后，只对同一 actor 计算一次 full physical-path external CE 与其 72 个 actor 参数的解析 bars。C 不进行梯度 FD，不优化参数，不重新生成或评分；因此其成功仅能说明真实缓存消费和解析接口实际完成，不等于新梯度的独立数值资格。

## 2. 从生成到目标释放的不可交换顺序

固定 input admission 首先读取原银行 manifest 的完整原字、两个观测 quartet 和两个原 F32 embedding，逐字比较紧凑输入。原目标文件尚未读取。旧 `Bank.reward_targets` 的 exact old Tree 门保持不变，G 不调用它、不制造旧 Tree。

独立 `TargetGate` 只接受实际新 actor24 Tree。其私有对象含 Path，因此不进入 generic Meter 的参数或返回；Meter 请求保存明确 bank_root 字符串、完整 primitive fixture、公开 source binding 和随后实际返回。私有闭包不省略影响结果的输入。

动态和静态全部输出返回后，G 对所有 44 bundles/176 payload、观测可见位、两个同 owner 根输出、owner/input/kernel/fee 身份做检查。随后调用原 Store 的一次 checkpoint，完成 fsync 和完整 typed readback。在该 checkpoint 与 reader 之间不插入新的 Meter request，以免使 checkpoint 变成旧前缀。四个树/输出实际返回都必须被 reader 找到；完整 payload/decoded/visible 返回与当前返回相同。原 seal 的 callback 自身保存并 flush 后，私有阶段才进入 SEALED。

此后 `release_once` 再校验同一生成投影，最多一次读取两行原始四模态目标，共八个文件。原 Bank `_take` 的请求、完整原字返回、原 manifest SHA 校验和后置 used-file 检查均保留。八个 target decode 是真实新调用。原 `terminal.score_tree` 对新 Tree 只需要其 validate/packets/nodes/static 接口，不要求旧 exact Tree；因此原函数逐字使用，无适配式重封。全部 44 个真实 score_leaf、44 个 singleton conditional_actual 被保留。

任何 seal、原目标、解码、评分或记录失败使整个阶段失败，不再释放或重试。实际输入/目标读取的前缀与已付模型调用不能因为后续失败被省略。成功门在完整返回上另核所有 source callbacks、seal 帧顺序、八个目标 descriptor/返回原字、19 个后置原文件读回；不是只信 `target_reads=8` 布尔值。

## 3. 固定费用是新规范，不是硬件测量

原 terminal 的 exact Fraction 路径价格仍为 static15 与 dynamic(16+18d)，每单位 1/2000，外加原 setup 和可见 copy。新 profile 另声明每行固定前置三单位=3/2000，代表本研究中新增 initial/readout/routing 的规范惩罚。新 static18、dynamic19/37/55，抽象路径预算55。该三单位只在 C 的每行 full path CE 后、context CE 前扣一次。

singleton M 已包含原 terminal 的全部路径价格，不能再按深度重复扣原成本。core 的旧 clock reference cap52 保留为可见 clock 的既有定义，不是本 profile 的新预算或免费 tariff。旧 `work()` 和 actual recursive objective 的拒绝门保持。3/2000 是冻结的研究选择，既不是 measured wall/CPU tariff，也不是对新增运算 MAC 的精确计量。更换这个数值、改成本 placement 或校准新硬件，都需要独立合同，不能追认本轮。

实际离线 G 枚举了所有条件路径，物理计算成本远大于一次部署路径；其所有调用、CPU、wall、I/O 与存储按真实进程报告。抽象路径收费不声称等于本次离线总执行成本。原 N8 历史 B 不迁移到这个两行、不同 owner/费用的新合同。静态两个硬输出完整保留，但本次没有菜单优化或部署声明。

## 4. 固定执行矩阵与返回保全

### G 阶段

固定命名调用合计 1342：load_fixed_input1、input_gate_admission1、tree_forward2、input_forward2、initial_forward2、initial_project2、composed_forward22、learned readout22、legacy readout22、actor22、kernel10、q_rollout20、q_step320、emit_all2、compose44、serialize176、decode360、target_release1、score_tree2、score_leaf44、exact_reward44、conditional_actual44、terminal exp44/log44/fsum88、bank_postcheck1。

360 decode 分为生成176、目标8、实际 score 内重新解码176。320 q_step 是 batched N2 调用，实际640行 tick；20 rollout 代表40行物理边。22 actor batch 中5个非终止节点实际控制、17个静态/深度2节点强制 Emit。owner 建立、字段/质量检查、retainer 与库内部标量算术不伪称包含在这张命名函数计数表内；这些实际开销仍受同一 CPU/wall/内存限制。

原 group recorder 给普通命名调用各一 request capture 和一 return capture；320 q_step 的 request 用原完整输入字哈希/父 rollout 绑定 intent event，返回仍完整。因此命名调用产生 `2*1342-320=2364` captures。55 个固定输入 callback、94 个银行 callback、一份完成科学返回合计 `2514 captures`。q_step 的320 intent加 final counts/index 两事件，合计 `322 events`、`2836 frames`。全部成功计数在返回并落盘后比较，失败保留实际计数，不把计划值写成实际。

### C 阶段

完整新 calls 为20个固定 event log、5个 actor、moment log1、path CE1、context CE1、path mass1、floor pullback5、参数合并1，共35。每次 Trace request/return都单独完整 capture；缓存完成和求值完成再各一 capture，合计72 captures，两个终态事件，共74 frames。完整缓存记录和72词梯度的 typed readback与内存返回逐内容比较。没有新的 q/encoder/head/codec/target/C0/FD，也没有复用旧 C0 handle。

G 和 C 的 n4 记录器五个核心逐字继承。实际 RETURN、完整 graph 追加和 durable group ACK 分开计数。返回后不先检查 deadline 再丢失返回。下次计算的 request 后可以触发协作期限；实际返回记录失败即失败且不重试。最终 close、全部 raw frames SHA、typed reader、source-after、环境-after、science ZIP 与 outer ZIP 仍各自需要成功。末尾报告不把一个成功函数返回升级为整个进程成功。

文件 I/O 的口径独立于首次目标准入计数：核心 `new_target_file_reads=8` 和原 Bank 的 `target_reads=8` 只记录首次 release；`Bank.postcheck` 随后实际重新打开并完整读取同八个目标文件。因此 G 的目标 payload 文件完整返回总数为16，即8次首次释放加8次完整性复读，全部发生在 seal 之后。19个 postcheck 是18个 used files加manifest；94个银行 callbacks已经包含这些复读。r1仅补这项明确记账及相应 reader/success门，不改变任何模型、codec、费用、原目标或1342/360矩阵。原 full-v2 packet保留，不能把它的未标明总数误当实际只读取八次。

## 5. G/C 之间的真实 normal 准入

G 不产生可直接用于 C 的完成 admission。root 完整读取 G 的真实正常 request/start/status/full logs、outer receipt/归档后，才可另建 `ROOT_GENERATION_SUCCESS_BINDING.json`，并为 C 写独立 publication。

C reader 自己核四份 normal 原文及完整 EOF/字节数/无截断/持久/exit0/同 job；核固定 G key/argv/host/资源，不接受重试出来的别名。它重读两层 ZIP 的全部成员 SHA/CRC/EOF及展开文件，核原 SOURCE/EXECUTOR manifest、source-after、原科学 RESULT/PROCESS、完整 typed readback、frame ACK。随后读取五个确切 capture：真实动态 Tree、emissions、score_tree、generation_seal、target_release。先完成上述证据，再用白名单 dataclass 的已保存字段恢复**新 actor24 Tree**；不调用 constructor/forward，不补字段、不重封旧 Tree。

这个 reader 不打开银行路径，目标身份来自已经真实产生且封存的 hard score/目标释放返回。普通 content identities 不是防对抗不可伪造 token。它们证明的是本研究的来源与执行合同；外部生产权限仍未授予。

## 6. 缓存不变量与外部 CE 的精确数学对象

固定全部20个非 actor 块、initial.mode、原32词 kernel、input/packet/mask、readout/head/driver/ψ映射、所有条件状态、target law 和完整费用，仅允许 actor_w45、actor_b3、actor_mass24 改变。给定动作/sign历史时，core 的子状态不消费 actor 概率，所以同一条件历史的 head/hard output/conditional M 不变；只有达到/终止该历史的物理质量改变。全部21终止路径已经保存，不能将一条已采样路径当完整缓存。

对 context i 和终止历史 h，记固定 conditional moment 为 M_ih>0，固定事件因子为 K_ih，actor路径概率为 Π_ih(θ)，前置费为 c_i。定义

    S(θ)=Σ_i (1/2) exp(4c_i) Σ_h K_ih Π_ih(θ) M_ih，
    J_ext(θ)=−log S(θ)/4。

这里原保存 M 是实际 hard singleton exp 的 F64 返回；它不是 exact outward interval，raw saved log-law 的质量也只通过原3e-14数值门。因此解析导数是明确的固定实数表达式在这些保存 operands 上的导数，不是整张 IEEE 图的导数/外包，更不是未知真实总体分布证明。

全局倾斜权重 ω_ih=(1/2)exp(4c_i)K_ihΠ_ihM_ih/S。节点 h 的每个动作 a 的 logπ bar 为 `−Σ_{descendants via a}ω/4`。必须先合并全 context×physical terminal 质量，不能把 N2 row CE 算术平均、NDU信用或单叶 soft代理 posterior 代入。深度2强制 Emit，三 actor bars全零。

π=floor+(13/16)s，s=softmax(l)，则 raw bar为

    r_j=(13/16)s_j[β_j/π_j−Σ_k s_kβ_k/π_k]。

固定15维旧actor feature f和8维 learned feature u，参数bars为Σ fᵀr、Σr、Σuᵀr。actor_mass=0 保留旧 logits 的实际算术次序，但不意味着第三条梯度为0。当前 C 在原actor处只求这一次接口，owner_with_actor 的可调用合法子类接口先提供而不执行试探。

改变任一非 actor 块或输入/kernel/费用/target law，缓存准入拒绝；不能用连续G扩展或旧保存 M冒充新的硬输出。若未来接真实 recursive NDU，虽然条件物理状态与系数可缓存，递归 child values仍因路由而变；所有相关C0 primal与factor必须重新计算，不能复用旧值/handle。这些新增调用不在本次 C 中。

## 7. 固定资源、失败与执行前状态

G work180秒、child wait188秒、normal300秒；C work60秒（含此前成功生成原件准入）、child wait68秒、normal150秒。两者1 CPU、nice15、AS/normal memory2GiB，CPU软/硬上限分别work+6/+7秒；core0。G raw768MiB、C raw384MiB；science归档1536MiB、outer归档2GiB；现场minimum free3GiB。正常工具的完整stdout/stderr原字由root保存，冻结模板要求正常durable与完整终态。

这些是上限和准入门，不承诺任意最坏尺寸都在期限/磁盘内成功。归档额外保守空间不足、短写、期限、源变化、类型门或计数不符都必须保留失败和实际前缀；不自动重跑、不放宽成本/计数/容差。science成功和保存成功任何一项不成立都不能进入 C。两阶段各用独立固定key；目前没有它们的科学 START。

本文件、七个新执行/读回模块、协议和两份manifest构成完整可审闭包。旧 core snapshot 和所有失败/UNKNOWN 事实保留。只有root完成新源码审阅、发表并提供实际publication后，才可启动各自唯一的正常科学请求。
