# TRAIN30 decision-cell r2 独立源码审查

## 结论与精确身份

结论为 PASS，限定于源码、数学接线与 metadata 准备资格。科学执行许可仍为 false。本审未运行目标模块、Fraction 运算、LP、输入数组、C.score、模型、H 任务或 native；没有更新任何 Git ref。

审查对象为 hepta-private-ci 不可变树 cbd33d5010cf452735493b87269c9e2ef979ddb0，共 42 个文件、255540 字节。SOURCE_FREEZE.json 为 blob 6dd3276cab6fb25f02363f34e76c8e9215dceec2，9089 字节，SHA256 d22f718ec30b2ea51be7de58f3d380c54f8d78934436b00f0cb52ed3e93c0a86；39 个绑定均独立按原字长度、SHA256 和 Git blob 核对通过。15 个活动 Python 中，仅 root_outer.py 改动；其余 14 个以及全部 12 个数学、输入和包入口文件与原 v1 字节一致。

本审保留原 v1 树 ec036e720f2d52499739058aa8e18157763483c2 及 freeze fd8b0c726c322c1368d50fb25a542b0e1aadabcd42a475679ce0557d1eb9d56c 的未签控制缺口。r2 的 history/root_outer.v1.py.txt 与原入口 8306 字节完全相同；没有把修订解释成原版已经通过。本次只读取作者已有 AST/compile-only 回执，未将其冒称为本审执行或科学验证。

## 固定输入、域与本次问题

唯一科学输入为原 Stage A ZIP：748086 字节，SHA256 6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e。384 个既有 TRAIN 标签会被明确使用，其中 354 用于固定保护符号与正确数核验，30 用于新真值约束。原混合文档的 latent 值可能词法解析，但没有参与目标。64 条已暴露流不在本任务输入中；这也不使本任务成为新的盲测，因为它是在 selected704 观察之后设计的 TRAIN 诊断。

原 12 参数与 379 行完整保留：12 个非负约束、1 个原 parent 加权 L1 预算约束、354 个保护约束、12 个有限半词外壳约束。预算保持 4，保护锚是 current/nonnegative residual，费用锚是原零 posterior parent。parent 的旧 48 词无需等于 current；旧词差额费用仍计入原预算。可变物理四词结构沿原映射，固定旧 48 词不变；q 的成对总质量没有被擅自归一化为 1。

354 中 332 个正确、22 个错误以及上界 362 是固定样本、固定实际保护动作条件下的结构事实；源代码会从原标签和角色重核。上界不保证可达，不证明总体收益或 NDU。该任务不删除任何保护，不搜索最大正确子集，也不把对偶正支持解释为最小冲突集。

## 三个精确 LP 的量词

对每个未保护样本，理想差分为 f=b+d^T a。条件 binary64 包络为 e=Gamma99(A_old+sum mass_j*a_j)+196*2^-1074，其中 Gamma99=99/(2^53-99)。误差常数及线性系数沿原合同构造，非负 a 域不可省略。

固定三种 margin 为 I=y*f、S=y*f-e、N=y*f+e。每个 LP 在同一原域上最大化共同 delta，新增 30 个 margin-delta>=0 约束，总计 409 行、13 维。初值为原可行 a0，delta=min margin(a0)-1，提供严格满足新真值约束的起点；原域的已有紧约束仍允许存在。

原域闭、有界且非空时，margin 连续，所以最大 margin 存在；delta 向下不受限不妨碍有限最大值取得。这个存在性不保证有限 active-set 程序在 128 轮、位宽和墙钟预算内完成。

IDEAL 的正可行 margin 只证明连续理想分数的严格分类可行。SUFFICIENT 的正 margin 仅在声明的 IEEE binary64 读出误差模型成立时是充分条件；它的非正最优值不能排除真实分类。NECESSARY 的独立精确上界严格小于 0 才排除该条件模型下的闭正确性域。上界等于 0 保留 unknown：原动作是 score>0 才为 +1，其他为 -1，负标签可以在零分数正确，而正标签不能。源代码对 strict margin impossibility 的 <=0 判断与 necessary closed correctness 的 <0 判断分开。

这些包络没有资格化实际 NumPy/BLAS 路径、FTZ/DAZ、设备或全部舍入实现，也没有解决 F32 可存储性。因此 actual_joint_correctness_impossible 保持 null，F32_candidate_found=false，NDU/generalization 结论为 false。精确有理计算不自动消除这些模型层之间的差异。

## 提案算法与独立证书

提案器在 working set W 上构造 p=e-W^T(WW^T)^-1 W e，并保持 p 与 W 正交、e^T p=||p||^2。对全部 409 行的负方向斜率取最小非负阻挡步长，按原行号处理并列；新阻挡行有非零方向投影，因此不在当前行空间。每步重核全部可行 slack。p=0 时使用正确符号的乘子，负乘子按固定原行号删除；全部乘子非负才提出最优证书。空 working set、秩不足、循环、位宽和期限有显式分支。

每个模型最多 128 轮，共最多 384 轮；Gram 维度最多 13。没有重启或外部 optimizer。循环、迭代耗尽及期限是 INCOMPLETE，不是不可行证据。成功返回的 incomplete 点仍需独立检查；异常中断但没有检查完成的点不能升级为可行结论。

独立 checker 不导入提案器或其消元函数。它单独检查全部 409 个 primal slack、缺省为零的全部对偶乘子、非负性、互补性、13 个 stationarity 分量、30 个真值乘子和为 1，以及精确 primal=dual。对约束 c_i+M_i x>=0 的最大化 delta，使用 e+M^T nu=0 与上界 sum nu_i*c_i，符号正确。稀疏支持至多 13；索引使用 exact int，拒绝 bool。只有该证书完成后才可称精确 LP 最优。

## 控制、资源与证据

metadata 先于 target import，只核来源、输入原字与运行环境。science 必须绑定真实 metadata、相同 config/source freeze、独立 review 和 Root 对外层成功的确认。模板均保持 false；本审不能替代当前 runtime 准入。四个 create-only 输出目录不覆盖、不续跑、不自动重试。

父进程使用 WNOWAIT 保留 leader，先 killpg 再 waitpid/reap；Popen 登记及 waitpid 登记两处均屏蔽 ALRM/XCPU/TERM。子进程安装处理器及资源限制后解除对应屏蔽。首个退出观察须在父 60 秒窗口内，清理最多 2 秒，Root 仍需提供真实 64 秒外层截止。CPython alarm 是信号触发，不是独立系统墙钟证明。

工作域保持一 CPU、nice>=15。父子地址空间分别 64/448 MiB；父 fork 前 CPU<1 秒，fork 后软/硬 1/2 秒，child 38/40 秒，成功还核父子累计 CPU<=40。原合同 40/42 秒总提案与这组实施门对应，而非宣称 RLIMIT 以微秒精确切断。child 工作 50 秒、alarm 52 秒直接退出；构造 5 秒、每 LP 12 秒、每 checker 3 秒均在总工作界中计费。原始有理输入 32768 位、工作 2^20 位只是拒绝门，不保证任何真实 LP 完成。

每条事件先预留预算，再完整写入、fsync 和读回；部分写入使 journal poisoned，不重试补成完整记录。日志分片、512 事件、12 MiB 前缀预留及最终四目录合计 16 MiB/128 文件/单文件 4 MiB均保留，stdio各1MiB。AFTER与diff先保存再比较 source/input/runtime。任务模块从runtime列表排除，但由源码冻结、实际加载位置和源前后身份另核；旧 ZIP 的惰性 codec 在 metadata 前预载。

raw目录是证据主体，无自动 ZIP/Library。硬停或最终IO失败时只能保存实际存在的前缀，不保证每条清理路径都有TERMINAL。内部RESULT/TERMINAL、预收尾OBSERVATION均不能替代真实外层退出；后续 collector 必须取完整目录及外层状态。

## r1 缺口与 r2 修订

原 r1 在最后 OBSERVATION 写入、全树读回和 fsync 之前计算唯一 success/signal/CPU 样本，随后沿用该值返回；因此收尾期间的信号或累计CPU超限可能未反映为非零退出。本审在源码阶段指出此阻断，没有签原版执行资格。

r2 明示 OBSERVATION 的边界位于自身写入、全树读回和最终fsync之前；完成这些动作后重采样父子累计CPU与信号，任何信号或CPU>40使 success=false。stdout 声明 final_gate_after_fsync 和 observation_is_pre_finalization，之后再采样一次CPU及信号决定真实exit。原观察不被覆盖。此修订关闭所报窗口；不声称一次软件采样可覆盖无限晚的信号或替代外部进程终态。stdout中短时的success意向仍须与实际exit联合解释。

root_outer.py 当前为 9356 字节，blob 3e981ddd4408ae3b54d4510755d9261a3dc2918f，SHA256 15e7905f8f6ff845a17c6137d5b6c9def08853fa43bb7b86482589810a7a7732。OUTER_R2.patch 仅包含上述收尾变化；数学、输入、worker、common与全部资源不变，原未执行身份的源码修订有明确历史。

## 允许的下一步及仍未建立的事实

源码与 metadata eligibility 可以为 true。Root 仍须物化精确42件闭包、取得当前解释器/运行库/输入的实际前后身份、核真实 metadata exit0、提供匹配外层64秒与完整前缀收集，再独立签一次 science admission。任何真实LP数量、结果、资源使用、F32字段、实际分类或完整NDU结论在本审均未建立。
