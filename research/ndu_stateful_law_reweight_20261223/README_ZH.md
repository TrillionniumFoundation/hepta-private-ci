# 保存字节上的法则与 payload 四格分解

本目录是事后诊断源码。它针对一次已经完成并经独立读取器核验的 joint update：训练 proxy 改善，而实际 codec 的条件 CE 下降。诊断没有重新生成任何输出，不导入 Torch、NumPy、模型、codec 或旧审计器，不读取 train/eval target 原字节，不运行 encoder、反向、优化器或 DP。源码在看到原结果后编写，此事实进入协议和最终摘要。

## 固定比较

始终保留 before 和 after 两个原检查点的全部八棵树，每树有 9 个决策节点、76 个 payload、81 条边和 73 个叶子。对三个事先固定的法则档，各计算四格：

| payload 与状态来源 | 法则来源 | 含义 |
|---|---|---|
| before | before | 原 M16 档必须精确复现原 before 期望 |
| before | after | 保持 before 路径输出，只换节点概率 |
| after | before | 保持 after 路径输出，只换节点概率 |
| after | after | 原 M16 档必须精确复现原 after 期望 |

法则档为原 M16、连续 same-floor 中心、M256。每个节点从五个已保存 F32 policy 词获得精确有理 p：先把各浮点词作为精确实数，再归一化。连续中心是 r_i=1/16+(11/16)p_i；M256 是 n_i=16+LR(176p)_i 后除以 256。两档保留 1/16 下限。LR 比较精确余数，同分按动作索引 0..4。M256 是重新取整，不能描述成将原 M16 count 乘 16，也不是改变下限的 1+LR(251p)。所有三档、12 格、96 个 context 格和 7008 条加权叶记录都会保留，不选最有利的一档采用。

## 为什么可以固定输出而改概率

绑定的原 stateful_actual.generate_actual_two_step 无目标、无 RNG，完整枚举四种动作及每次两个创新分支；循环不根据 count 裁剪。count 用于 ActualEdge/ActualLeaf 的概率。原 StatefulPhaseMedia.head 只接收状态、模态和创新；observe 接收状态、动作、实际输出反馈、body、projection，不接收 policy 或 count。base head 与 policy 是分别读取同一状态的纯计算。固定 payload 检查点时，改分析用的节点法则不会改变这些已经保存的路径输出与反馈状态。

此论据不是把 after 网络的 policy 在 before 新状态上重新运行。跨格把源节点法则沿同一 context、动作和创新前缀对齐到目标树。这些索引只用于分析接线，不能成为实际 actor 的额外输入。代码重新构造每个目标树的完整 public key，检查该格所有 72 个节点上：相同 public key 是否分配了完全相同的五项概率。若冲突，保留该格全部有限路径重加权结果和冲突原件，但明确它不是可执行的公共策略。即使通过，也只是在这个有限公开状态支持上存在一致表，不声称它是新的共享神经 policy 或有任何未观察状态上的行为。原 M16 before/after 常数模式必须在全部保存节点中真正核到。

原公开 key 包括模型身份、完整初始/当前物理状态、mask、初始/当前 payload 字节和顺序动作/输出历史，不包括 context ID、occurrence index 或创新标签。物理状态和 raw payload 都按原记录核字节，源码推导与先前独立 codec/物理元数据核验的范围分别说明。

## 评分和分解

只复用已完成独立读取器核过的原 q，并再次检查每个 payload 的长度和 SHA、缓存索引、叶子 q、G 和 fee 的精确关系。不解码 target、不重新执行 codec quality；不能把这一步写成新的独立 codec 重算。

每叶 G=sum(q)/8+min(q)/2，先形成叶子 G 再按物理概率求和。固定费为 initial 1/8，首个 live continuation 1/32，四模态 emission (1/64,1/32,1/32,1/16)，提前 STOP 1/256；depth2 没有额外 STOP 费。各加数均为小 dyadic，完整 fee 原 F64 词与 Fraction 必须一致。每格保留四模态、G、fee、G-fee、valid、非空文本、STOP、depth 和三项 depth 分布的精确有理期望。

条件 CE 是每个 context 的 -log E exp(-(G-fee))，另报八个条件 CE 的平均以及均匀八 context 混合的 pooled CE。两者不能混用。使用 max-shift、math.fsum 与 stdlib exp/log；奖励在 [-1,1]、每节点下限 1/16，因此此次域内没有极小概率/指数下溢问题。它是稳定 F64，不是外向有保证的实数区间。保存每个浮点词；原 M16 两个对角的期望差必须与先前审计逐项精确相等，两个 CE 差采用事前固定 1e-12 绝对门，并完整报告实际差异。

对每个量，法则贡献是 [(f01-f00)+(f11-f10)]/2，payload/feedback 贡献是 [(f10-f00)+(f11-f01)]/2；保存两种替换顺序和 interaction。精确期望用 Fraction。CE 的 Shapley 对保存 F64 词的精确 Fraction 做分解，精确相加仅指这些表示值，不是认证实数 CE。payload/feedback 项涵盖检查点改变带来的全部输出和反馈状态，不能解释成孤立参数的因果效应。费用、STOP、depth 的 payload 项必须为零，这是路径费用不依赖内容的内部一致性检查。

## 来源与执行边界

INPUT_BINDINGS.json 固定整原 ZIP 7e9e...、原 CONFIG、独立审计的 TERMINAL/RESULT/byte gate/request 及两份完整 native 返回内容。原 RESULT 是待完成记录，passed=false；只能与真正 passed 的 TERMINAL、完整 byte gate 和两个真实 exit0 共同解释，不改写原件。这里检查原返回内容，不把它们冒称 RPC wire bytes。

ZIP 的语义读取白名单精确 1257 件：32 份 GENERATION/SCORES、1216 份原 payload、7 份绑定的原源码、原 CONFIG 和 FILE_MANIFEST。全 ZIP 在前后流式 SHA 会读 opaque 压缩字节，但不会把未列入白名单的 target、checkpoint、gradient、proxy 结果解码。保留 41 份完整被读元数据原字节；payload 已有完整原包与双副本，仅记录本次逐件原 SHA/长度，避免复制无关输出。原 codec 资格覆盖从先前独立审计继承，不声称再次跑了原审计。

入口在导入任何 sibling 模块前核全部六件源和外部 manifest pin，再从核过的原字节显式 compile/exec 两个标准库 helper；不会采纳 ambient module 或 pyc。请求、输出、ZIP、receipt 都 create-only。输出不允许处于源、原输入或请求目录内，也不能包含它们。source 和全部八项外部输入前后完整核 SHA；失败保存已有文件、trace 和最后完成阶段，不假称尚在 RAM 的半项已经落盘。

唯一实际分析拟为普通 /usr/bin/python3 -I -B 直接执行，native 120 秒、512 MiB、1 CPU、nice15。无新 provider、无额外资格框架、无自动重试。输出 raw/ZIP 各 32 MiB、512 件是完成门，不是可以删字段的许可；超限保留 raw/partial ZIP并失败。成功 ZIP逐件 SHA、CRC、完整 namespace 再读核。native 原请求/返回、实际 stdout/stderr 和真实 exit 在进程结束后由 operator 原样补保全，避免制造进程自身的退出证明。

本目录仍处于 source-only。须 root 审阅并冻结唯一实际请求后才能运行。旧结果、负结果、检查点选择和所有原件保持不变；统计单位不是树的叶子，不添加 IID 置信区间，不称泛化、部署或新的策略训练结果。
