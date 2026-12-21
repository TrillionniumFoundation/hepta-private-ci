# 真正整数 actor 主资格：调度与独立生命周期协议 v1

本目录补齐已分组审核的 `quantized_actor_native_20261221` 接线，旧数学五源、18 个已准备 profile、原 native 七文件均不更改。当前是静态候选；身份冻结、正式构建、native 和模型只能在完整源发布、根代理明确授权后执行。本协议不把任一源码审阅或准备状态写成资格运行通过。

## 1. 预定样本、工作量与边界

固定 raw/pre × 1103/2207/3301 × confidence/state/blind 的全部 18 actor，不选通过子集。profile、旧源、编译器关键八源、GNU ld、合成 ABI v2 整体原件、ownership 源和本批七源全部进入身份冻结。只哈希三个生成器 checkpoint、既有 prepared train_inputs 与其 manifest；不打开 targets、原 train.npz、validation、test 或 external。身份检查会读完整所列文件的字节，但不解码数组。

输入阶段只解码 prepared train_inputs 的 x/id 各前两行，固定 id 1059/205；用压缩 NPZ 中 NPY 头与前两行读取，不能解码其余行后声称只解码了两行。`FrozenGenerator.__init__` 则确实解码一个 joint.npz 的全部数组，包含未被新路径执行的旧 actor 层。每个 profile 的 path worker 独立加载同 seed checkpoint，记录所有已加载键、shape、dtype 和 bytes；它与实际 Linear 调用库存分开报告。

预算固定 `5791,5792,6080,6367,6368,10143,10144,11871,11872,14783,14784,15071,15072,18000,36000`，坐标 physical/virtual18k。计划 18×2×2×15=1080 请求：288 个 B<6368 在 draft 前拒绝；792 条实际单路径。随机种子沿用 `SeedSequence([20261220, seed, input_id]).generate_state(1,uint64)[0]`，同一输入/seed 在不同预算、坐标、actor 共用该配方；greedy 不另抽样。

每个真实 profile 的整数 worker 固定 228 次（正常198、拒绝30），共4104次；每项必须获得独立 owned stage 的真实 exit0、完整输出和最终 ECHILD，才进入合格目录。数据/路径之前，全部18项都必须完成；一项失败就停止，未执行项列明。

独立 Python fixture 不调用 native、不读取数据数组、不运行模型。18 profile 合计978个输入舍入/域检查、414个动作检查，加55个菜单检查，合计1447项。舍入以独立 Fraction RNE 比较，保留±0、半格及邻值、次正规数、±1024、域外有限 r 和 NaN/inf。动作检查覆盖每个有序动作对的 T−1/T、first-index tie、STOP singleton、越界 score 和非法 mask。`T=floor(D(Ea+Ek))+1` 是接受阈值，gap=T接受；不把它等同于实数误差界。菜单分别覆盖首决策及已付288/576后的后续责任。

这些手工 feature/score fixture 属于保守公共域及控制组件检查，不是生成器可达性或真实路径分布证明。它们不伪装 native 输出，也不把 Python oracle 用作真实 kernel 的替身。路径中是否实际出现某个回退分支须按观测另报；未访问的分支不写成已覆盖。

## 2. 逐阶段真正闭合，再允许消费

调用顺序固定为18个build、18个integer、1个fixture、18个path，共55个 owned stage。每一阶段都由新的 `Owner` 实例复用已通过 v2 的固定 ownership.py；检查鲜活父进程初始 ECHILD、单线程、同PID namespace、SIGCHLD 默认处置与 subreaper。每个 leader 都是自己 Popen 创建的新 session/group。不得调用或改写原 synthetic outer_v2.py 来替代本任务调度。

阶段主进程在 waitid 观察退出后仍不回收 leader，先针对确认属于该 leader 的 group 作一次收尾，再实际 wait 回收 leader，最后 drain adopted children。成功要求真实 exit0、timed_out=false、complete=true、final_waitid=ECHILD、observed=[]。None 不是空集合。任何异常、非零、超时、未知/不完整收尾都不发布成功供下一 consumer 使用。

逐 stage 保存命令、stdout/stderr、fsync事件、真实退出/收尾与前后身份。成功后才绑定完整 inner MANIFEST 和 RESULT，建立包含这份已完成 stage 回执的 catalog。path worker 要检查全部18 build/integer 的完整 manifest、真实终态、profile与对应工件 hash；只看到内层 passed 不足以放行。统一大外层也必须完整成功，才构成这次整体资格成功。

预声明墙钟上限：build90秒、integer90秒、fixture60秒、path180秒；整体7200秒。正常完成立即前进，无固定等待填时。原 ownership 只等待实际子进程，不承诺超时后能强制终止任何已经逃离被拥有 group 的任意后代；无法证明收尾就明确失败。CPU/地址空间限制由内层 worker 保留，不能缩小测试范围来过门。全流程无自动重试。

子进程限定 Python3.12.16、路径 NumPy2.3.5、Linux x86_64/LP64/little-endian。新外层只在自己的进程环境将 OPENBLAS/OMP/MKL/NUMEXPR 线程值固定为1并记录原值；不改安装、用户配置、默认MCP/slot或其他任务环境。编译器仍要求没有 HEPTA_HIA_* helper 选择。

## 3. 实际路径及独立账本

调用封存的 quantized_path.rollout；每步 native 与F64回退、特征构造、实际refiner、STOP载荷和RNG原件均保存。另从结果逐项回放层库存、shape/MAC、物理576责任、实际288/576扣费、坐标、一次性refiner、终态预算和文本采样数；不枚举生成树，不评分或读取标签。拒绝请求检查事件与RNG皆未动，不能补一个免费STOP当作通过。

每个实际路径同时保留旧 F64 softmax、同一次F64点积的直接logit argmax、精确实数动作和整数 oracle。严格动作判据只承诺精确实数线性 argmax；旧F64动作差异按每次已访问状态记录。它不承诺softmax概率相同、不把后继轨迹等同或NDU regret归纳出来。真实fallback会进入后续spent/r，不能拿固定288旧账本替换。

报告策略Linear MAC、额外F64诊断MAC、整数oracle乘积、dyadic乘积各自总量。pure FFI、choose、诊断、整路径、装载与所有stage/outer窗口分别定义；嵌套窗口不相加。整路径含事件fsync与资格诊断，不是部署性能。公平F64 dot→argmax基线留在每次动作诊断，后续性能实验必须实际单独测量，不能把省softmax归因HIA。

## 4. 冻结与失败留存

native七源 SOURCE_FREEZE 独立固定；本目录 SOURCE_FREEZE 的 identity 绑定本批七源、native源/冻结、旧量化闭包、18profile/manifest、ABI完整原件、ownership、唯一允许的开发输入/manifest、三个checkpoint及compiler/linker。冻结身份前后必须一致，不解码任何数据或参数数组。执行时每个stage及整体前后重复该同一集合，不扩大到raw targets。

正式root命令传入预先发布的commit、两个freeze身份及各输入根目录。源commit仍是额外发布依据，逐文件hash才是运行字节门；本地其他不相关worktree变化不替代本闭包。所有输出目录必须全新，首次失败的日志、部分输出、实际exit和未完成范围保留。顶层最终manifest只在所有受管进程收尾后封存；未能收尾的输出标为不完整，不能供后继消费。正式解释分别报告合成ABI、真实整数、真实路径和整体生命周期，不用一个pass覆盖全部层次。
