# Affine floor 固定 35 调用资格协议 V1

状态：SOURCE_ONLY；尚未导入、构造 fixture、执行候选、执行检查器、调用原量化器或 directional_moments。此包供 ROOT 独立源码审阅；一次实际运行还须 Runtime 的具体 RUN 与最终命令门。

## 1. 唯一科学范围

固定 28 次 joint_observation_floor：10 正例、18 拒绝。随后固定 7 次 request_from_quantized_bridge：2 正例、5 拒绝。总计 35 次入口、12 个返回值、23 个拒绝；不是 35 个成功模型结果。候选返回的完整 WorkSnapshot 总 attempts=4727、completed=4725；两个顶层 Python 拒绝发生在 Work 构造前，work=null。源级纸面计数还未实测。

本资格不调用 quantize_endpoints、directional_moments、NDU 根、神经网络、媒体、native 或任何 provider。EntryGuard 观察实际函数 code object，原两个科学入口的进入数必须为零。它不是抵抗任意 Python 篡改的安全边界；运行基于完整封存、受信、单进程来源合同。

所有 7 个桥输入都由本资格显式合成，使用原已冻结类的完整名义字段。source_wire/evidence_wire 是标明 SYNTHETIC 的固定字节，不是旧量化器的实际输出，合成 work 的零值不是观测回执。桥的 original_wire_bytes_verified 必须为 false，物理校准、真实条件律 floor 和完整主机费用继续为 null；所有结果 execution_authority=DENY_ALL。

## 2. 顺序与不可变原件

必须由新的 CPython 3.12 Linux 进程启动，禁写 pyc、单一实际 affinity CPU，RLIMIT_AS 软硬均 512 MiB，RLIMIT_FSIZE 均 2 MiB。未承诺 aggregate cgroup；是否另有真实聚合限制由 Runtime 如实记录，不从这些 rlimit 推断。

先核 SOURCE_FREEZE_V1.json 的外部 SHA、全部 payload 字节与加载模块来源，保存资源及来源 before。source/output 必须是分开的绝对 ASCII 路径，长度各不超过 256；输出根必须新建，已存在即拒绝。不能清除 sys.modules 重装同名类。

fixture 仅构造一次。每案先完整保存带名义类型、tuple/list 区别、Fraction 分子分母及精确 bytes 的 INPUT_BEFORE，再 fsync ENTERED 和 enter 事件，才进入唯一候选函数。返回或异常的 type、args、code、全部 work 及 traceback 先保存；随后独立序列化 INPUT_AFTER，逐字比较输入未变，保存 DONE 和 done 事件。F_P01–F_P10 的原 source/evidence 字节另存，不重编码代替原件。

35 案全部完成、固定计数匹配且 201 个候选前置原件齐全，才生成 CANDIDATE_SEAL；它列全部 201 路径的实际 bytes/SHA。seal 自身创建后锁定；所有文件都是 create-only，事件文件只在指定阶段 append+fsync，封存后禁止追加。

q_decode/reference/anchors/work/wires/adapter/direct/reader/checker 在 seal 前不得已导入。完整 seal 读回后才 import checker，记录实际加载来源与时间。独立检查器不接受 live 候选对象、不调用候选或原验证器；只读已封存的原字节，并在结束再核 seal。独立检查逐案产生 entered/done 和各自的完整检查记录，失败立即停止，不改样本、不补调用、不重试。

## 3. 独立数学与首拒检查

检查器独立边缘化 next state，再在五个有理节点 0、1/4、1/2、3/4、1 插值 b 与观察行；利用端点及中点恢复二次系数，核其余节点与全观察概率和。另解每个二次式在闭段上的精确最小值，并核候选下界没有超过该最小值。10 个纸面锚是另一独立比较，不由候选生成。

输出检查覆盖全部分支身份、原顺序、a/c/s、基础及 Bernstein 改进分子、公共分母、全局最小值、支持类别、两份完整 wire 及 SHA、binding 和 null/权限范围。桥检查覆盖 b、K、db、dK 全部轴和精确有理坐标、radius、declared identity 的传递、原始 wire 未验证标志；不为桥再调用 floor。

18+5 拒绝按真正的首拒 code 和该位置的 Work 计数验证；F_R11 巨大正整数先被 FLOOR_COUNT_RANGE 拒绝，不能称覆盖 INTERMEDIATE_BITS。F_R16 是预先过期 deadline=0，只覆盖首个 require 前的时限拒绝，不声称覆盖晚到异步信号、半成品或 native failure。F_R17/R18 没有 Work 对象，保留 null。

所有比较均为整数、Fraction 和逐字关系；没有浮点容差或自报 residual。候选 work 与独立检查器逻辑 step 属于不同单位，不要求相等。未知物理来源、校准、费用不因数学检查而变为零或 true。

## 4. 时限与失败保留

每个候选有 min(phase_deadline, now+5s) 的合作式时限，原内核仍有其自有 5s 时限。全科学阶段 300s，包括输入构造/序列化、35 调用、封存、最多 45s 的整组独立检查与最终输出。35×5+45=220s 只是调用帽之和，余 80s 为本阶段来源/原件/宿主开销余量，不是费用为零的声明。

单次 SIGALRM 设置持久 expired 标记；所有新候选/独立检查前还查 monotonic。科学失败后关闭科学阶段，只准最多 15s 的有限保留；清理到期也持久记录。即使早期 QUALIFICATION.passed=true，后续 flush、容量、source-after、清理或时限失败仍必须非零退出。成功必须同时满足原 Q、完整 244 文件、所有外部收取门及 authoritative exit=0。

第一异常对象和 traceback 保留。文件 close/fsync、source-after/resource-after、诊断、最终 print(flush=True)、disarm 都在保护回调中；后错写 secondary，不覆盖首错。不存在保护外的 exists/stat 后续诊断。失败时原已写字节不删不覆盖，未完成文件仍保留；超过保留时限或磁盘故障可使部分诊断缺失，不能据缺文件推断没有执行。

建议未来运输 child 330s、tree 360s，均须 Runtime 具体绑定；此包没有创建任何实际 RUN/provider 请求。原件允许 246 文件、32 MiB、单文件分类帽，名单见 BUDGET_AND_RETENTION_V1_ZH.md。成功 244，另两项仅用于 FAILURE/RETENTION_ERRORS。

## 5. 未来唯一入口与接受

未来 CLI 为：
`python3.12 -B -m affine_floor_qualification_v1.q_entry --source-root ROOT --source-manifest ROOT/SOURCE_FREEZE_V1.json --source-sha256 EXPECTED_SHA --output NEW_OUTPUT`。
PYTHONPATH 必须只把已核 ROOT/science_repo 置于对应位置；wrapper 还必须核固定解释器、来源和资源。本包不会自行设置较宽资源或获取执行权。

正常总数固定：35 候选、35 独立检查记录、70 候选事件、70 检查事件、12 返回、23 拒绝、28/7 实际入口、两个旧入口均 0。这不是自然数据资格、真实 encoder 变化证据、实际 joint-law floor 或训练改进，也不改变任何旧 false/UNKNOWN 结果。

所有这些断言在当前仅由源码/纸面合同给出；真实记录必须留给 Runtime 的一次获准执行。作者自查不替代 ROOT 独立审阅。
