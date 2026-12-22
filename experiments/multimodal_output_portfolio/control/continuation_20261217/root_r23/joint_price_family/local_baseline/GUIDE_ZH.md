# J1：已绑定实际 ROG 后端的单次 baseline 载体

本交付只运行共同 TRAIN8 baseline。科学 core 7df2baa1e8daac7fb930845b40462c78b96fcb2e 和零 argv caller ca73850f68c5376e256ae06c2db56c0aa76d4ce4 原字节保持；不运行训练 proposal、优化器、foundation encoder、encoder VJP 或 EVAL。此处的“完成”是源码/实际输入绑定完成；作者没有调用 H、执行 Python、编译或运行模型。

## 唯一实际来源

实际同限 backend 回件 6bafb11743d2216576a93b53a6736a0044066cc8 已完整读取：Python 3.12.3、Torch 2.14.1+cpu、CPU、affinity [0]、nice 15、单线程，两标量功能检查；1.468703318 CPU 秒、1.656651687109843 wall 秒、242941952 B 进程 RSS 高水位。该检查为零 model/encoder/backward/optimizer calls，不代替共同 baseline 的模型资格验证。

新解释器是 regular copy，requested 和 resolved 均为：
/home/qian-qi/HeptaRuntimeTasks/ndu-j1-cpu-env-r23-v1/venv/bin/python
其 8020928 B、SHA256 e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f、0755、UID1000、single-link，由完整 H file_info 95eb4ad0a2b9d8a14754cc76a1070b3b2e780af1 绑定；没有把它写成 /usr/bin 的 symlink。完整独立 pip 安装报告为 5ef9d03cdcaecdfb8ec539e0d3d5d09f35cf4151，安装在科学运行之外。

三份大原件已按原字节恢复到 /home/qian-qi/HeptaRuntimeTasks/ndu-j1-local-input-recovery-v1/ 下的 THETA0.f32、CURRENT.f32、BANK_ORIGINALS.tar.gz；完整恢复回件 ee59c900bc2ccb6927feab2e8c3da202e7264cd1。旧路径实际不存在，不重建或借用。载体在准备与结束时再次整读新文件，核 owner0600、single-link、稳定元数据、全 size/SHA。

## 正常入口和固定预算

ROOT 使用最终 REQUEST 的原生 process_start 字段一次派发：executable、argv、stdin 均为完整结构化参数，没有 shell。REQUEST 的稳定 idempotency_key 绑定整份 cfg。丢失确认后只查该原 job；没有第二账户、第二 key 或自动重放。

科学子进程仍为 CPU45soft/46hard、60wall、AS1GiB、FSIZE4MiB、NOFILE64、CORE0、单固定 affinity CPU、nice至少15。原 caller 的33CPU/43wall科学阶段、38CPU/48wall含发布门保持。H 外层额外请求100% CPU、512MiB aggregate MemoryMax、nice15、120wall；512MiB 比子进程 AS 更严，二者范围明确分开。outer只读取自己的 cgroup-v2 值；不运行 systemctl 或修改其他任务。

准备/核验/发布为独立 outer 成本，固定90秒 work、110秒 publication deadline。进入子进程前保留完整60秒加3秒 reap余量。阶段只有一次 capture。单次 baseline 若完整，模型方法总数3248，四头生成2304，实际 codec emits2304、tree decodes/feedback2336，72 policy、288 pre-flow、576 post-flow、8 initial，共584叶；新梯度、optimizer、encoder、encoder VJP 均为0。载体不把失败中途计数冒称全部完成。

九个科学输入总7977079 B，小于8MiB；每个不超过4MiB。cfg实际245695 B，小于其524288 B上限。五个普通内联原件、三份恢复大原件与703 B J1_REQUEST 共同构成清单。环境依赖安装、探测、staging、接收不计入原127个科学 phases 的配额，需在 ROOT 操作账本另计。

## 接线和进程边界

fresh root 为 /home/qian-qi/HeptaRuntimeTasks/ndu-j1-rog-baseline-v1，0700目录及0600独占新文件，不覆盖既存 root。源码只作 compile 检查，不通过编译执行科学内容。新的 bootstrap 记录实际 resource limits、affinity、nice、PID/PPID/PGID、解释器全字节、六个 thread env，再以 sys.argv=[caller_path] 进入原 caller。原 caller 不负责证明 transport receipt 正文，外层逐字段绑定它。

input/resource receipts 使用 hepta-rog-* schema，保留 caller 所需的两个固定文件名；没有 cloud endpoint/kernel/session 声明。注册科学 projection 与原 bb85318813bb2e34bea9c33644b05773fbdc18b9ca11764e84df48f0fb7fc75a 相等。除了原三个操作域，唯一新增操作变更是顶层 status pending→frozen；求 projection 时将此操作状态归一回原值，所有其余科学字段精确相同。

capture 源自已接受 FIRSTHIT d2d26061236e7e0dfb968f6e9e6cc64364928d6d，10个普通 helper 原字节相同。capture只有4处记账增量，记录实际 pid/reaped/group_sigkill_sent；WNOWAIT、唯一 waiter、deadline、完整 spool、killpg、wait行为保持。原 ordinary Linux/non-root/default SIGCHLD/WNOWAIT/CORE0 前置也保留。没有等到 leader 回收就宣称稳定输出；reap未知时明确关闭 stable full-read 和准入，不用新job重放。

## 严格结果验收入口

1. ROOT 先核最终完整 REQUEST 的 bytes/SHA，再使用正常 H 单次入口。当前唯一 outer 是325747…，唯一 REQUEST 是144ce…；旧77ae5源和旧ed33 REQUEST 不作准入。
2. 原 H job 必须取得完整终态：exit0、succeeded、未超时/取消、完整且持久的 stdout/stderr，无截断或同步错误。H exit0 单独不证明科学成功。
3. 外层 final JSON 必须同时 science_completed=true、baseline_backend_qualified=true、whole_output_readback=true，且 status=BASELINE_COMPLETE_SEPARATE_SCIENTIFIC_ELIGIBILITY。ROOT 依据其完整 pin 接收 root/ROG_RESULT.json 与 root/ROG_MANIFEST.json。
4. ROOT 按 manifest 整份接收 J1_BASELINE_CHILD.stdout/.stderr、work/hepta-input-attestation.json、work/hepta-process-resources.json、work/J1_RESULT.json、work/J1_BASELINE.json.gz、work/J1_AUDIT.json.gz，逐份核完整字节/哈希；仅存在文件、局部预览或 child 自称 whole_readback 不足。
5. 载体已核 caller 最终JSON和nested result一致、原九输入、原全F32球、同后台配置、八个固定TRAIN IDs、完整九节点/73叶/292payload descriptors、全调用数、共同 assessment SHA、全部三价 cross-score、source/input/interpreter前后像及真实 local receipts。stdout多行、输出缺失、资源不同、未回收、超时或非零状态均不准入。
6. baseline_backend_qualified 与 baseline_logical_eligible 分开。三个价格全部报告，可真实阴性；没有为了通过改变实际[0,1]域、质量门、费用或价格全集。baseline 的完整模型回件不等于训练改进，不等于full-media独立cold通过；原cold门仍待后续实际完成。N12原UNKNOWN保持隔离。
7. 外层出错仍尝试保留全部稳定spools/中途实际输出及错误；根目录尚未建立或 leader 回收未证时明确说明限制。若发布不完整，ROOT保留原job并对原件reconcile，不重放。

## 纯JS复核范围

checker 通过76项：整包UTF8身份、actual backend完整stdout/观察一致、copied解释器元数据、三输入恢复路径、科学projection、九输入/manifest/request闭合、10原helper和capture四增量，以及完整baseline调用算术。它没有执行Python、编译、运行模型、读取本地ROG文件或认证未来H终态。实际staging和唯一baseline仍由ROOT原生执行，独立peer后才能登记SOURCE gate通过。
