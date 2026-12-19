# Hildreth 冻结包的 Colab 原生移植边界
## 结论与本次范围
1. 可以准备独立的 Colab 原生版本；现有 8edd16e65b89f1fd09bf3d08b315070252776c0c 不能直接换 host 执行。当前训练准入为 false；新 Python/Torch 锁、远端硬资源、完整输入通道及 490 原件收件能力仍有未绑定项。
2. 本次只读 immutable Git 原字、做文本/JSON/身份计算并写研究原件。没有 H、账号/路由/profile 修改、候选/AST/模型执行、安装、运行请求或 ref 更新；不修改当前 desktop 包，不将它本轮结果借作云结果。
3. 本文的 JSON 合同是待审设计，不能传给原 parent。所有未来 source、environment lock、normal plan/start/terminal/result 身份均为 null。完整针、原字长度/SHA 和阅读范围见 SOURCE_AND_OBSERVATION_INDEX.json。

## 当前正常原件真正证明了什么
4. LP V2 的 report abff5a875639b5123cad89d89e446da6bb361919 与 collect 394b31ddb68df80d8b015014cca180a9e26c9f57 均已完整取回并重核 SHA/Git。实际为 /usr/bin/python3、CPython 3.13.18、GCC 13.3.0；237/237 检查、2116 策略表、10 个新结构例通过。ROOT reception b661e7b070cb5a756c5e0d56f4e3290b37a22caf 声明 16 原件共 156951 B 全部接收；本次没有重跑 LP 或再取远端文件。
5. 该 LP 自设 RLIMIT_AS=256MiB、CPU=55/56、FSIZE=1MiB、NOFILE=32。它证明这一小 stdlib 任务的实际限制和完成，不证明未来 Torch 作业的 1GiB cgroup、1CPU quota、600 秒完整作业组监督，也不能把自设限制恢复成另一个任务可提高的继承 hard limit。
6. 正常 collect 绑定 CPU/NONE、STANDARD、DEFAULT；bind 和 release 的 owned_kernel/owned_runtime 为真，运行 succeeded 后正常 released。它没有声明训练级 memory.max/cpu.max。控制器终态 af2535ad12f20c7e6b20ce2941bf2e46bcb02d14 不能单独代替远端子进程组事实。
7. 历史 probe 1847bf32ecd10bb0fe54c712f1e9d09a18abdf23 才记录 torch 2.14.1+cu130、numpy 2.4.6、Pillow 13、无 av，以及 FSIZE soft/hard=32MiB；它是安装元数据观察，ABI 未验证、没有模型导入。当前 LP 没有重新观察这些包，不把旧 probe 当下次租约。
8. 旧 probe 的 membership 是 0::/../../jupyter-children，挂载根 memory.max=max、cpu.max=max 100000。当前 parent 的路径/有限值门会拒绝这种形状；挂载根也不能冒充 namespace 映射后的任务组或全部祖先。需要当前 membership/mountinfo/namespace 对应和有效祖先界，不能靠去掉 ..、猜路径或读取一个 max 值宣称全平台永远无界。
9. 当前 collect 的 router_version 是 0.1.6-live-capacity+private-inputs-review-v2+exact-mount-layout-v1+adoption-v1；本次可完整取回的历史 router 7b440647992d6a19747b72552a3be602a9542584 没有最后的 adoption-v1。两者不能当逐字同一部署。

## 必须拆开的两条身份链
10. admission 51318c39e852753ffb2c5ed098b25cd6d85b5bfb 的 runtime(96–122) 要求当前 Python 3.12.3、desktop 路径及 8014048 B/SHA665275…解释器、完整 distribution map、torch 2.14.1+cpu 与固定 d42873…锁。
11. 同一 LOCK_SHA 又用于 bank 的 spec/result/64 forward 记录；bank 的原 evidence/runtime_lock.original.json 必须等于 runtime 返回的当前 lock_raw（155–157、179、214）。全局替换 LOCK_SHA/Python/Torch 会破坏原已验 bank 身份，并不是合法移植。
12. restored_runtime(233–363) 固定实际 desktop v3 成功及前两次失败历史，346–355 进一步把该历史恢复的路径、解释器和 lock 等同当前执行环境。云版必须把这部分变成完整的“producer 历史验证”，不把成功桌面安装声明成 Colab 安装。
13. 原 P/E、295 bank、九个 origin 原件、旧 V6 安装、v3 成功和两次失败/未知成本全部按原字保留；生产者锁仍是 2971 B/SHA d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623。新训练环境使用另一个明确版本化的 execution lock。
14. 只迁移外层 path→同 bytes/SHA 的位置绑定；原 JSON 内的 desktop 路径、历史 stat 和来源原文不重写。云中复制文件具有自己的 before/after stat，不要求新 inode 与旧生产观测相等，也不把单文件稳定性说成集合原子快照。
15. 新 execution lock 至少独立绑定当前解释器原字/完整版本、标准库/平台身份、完整 installed-distribution map、实际 Torch build/CPU native library 来源与正常 profile/owned runtime 原件。若只取得版本字符串，不称已完成原 desktop 安装/RECORD 同等级验证；原 v3 RECORD 成功仅继续证明生产环境历史。
16. “不依赖 av 的训练路径”成立于实际 import/执行范围；这不等于可以沿原完整 39 包锁省略 av。云版用真实 native 环境锁取代当前执行角色，须单独冻结，而不是伪造 39 包安装或静默重装。

## 最小源变化与应保留的科学部分
| 组件 | 必须显式版本化的变化 | 保持的内容 |
|---|---|---|
| admission | producer lock/restoration 与 current execution lock 两角色；新路径和环境来源谓词 | 原 bank 295 inventory、原 P/E/来源/目标身份、16 participant/split、旧失败历史 |
| parent | 新 native Python/argv/task 路径/schema、SOURCE_MANIFEST、正常资源/owned-group 绑定 | 600/576 共享绝对时钟、cleanup、失败前缀、原输出与实际门；不能删除有限 cgroup 门后称同预算 |
| worker | 精确 native Torch build guard、明确环境版本标签及源身份 | CPU/F32、线程1、determinism、原训练算法正文与 4 臂×4 轮、完整 CE∧B |
| manifest/RUN/stager | 级联新源、current environment 原件和重定位输入身份 | 原科学 bank 内容与 producer 五源身份不变；当前 RUN 不再复用 |
17. model b004898b17f7009d9dc299ac0dde498530b3bf6e、tree a7a224d1490d709f61f760cd1213bbcb05403793、codec 1e6ede5207f0a41ab642e5d551460e025e1b5f97、interval e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40 可作为待保原字目标；phase b6e6ffa8e1fad77d9f23b217582d38409198567e 只有在当前 Linux owned-session/pipe/signal 行为受原监督约束时才能直接沿用。
18. γ=1/256、生成 margin=1/128、合并 R8、64 sweeps、4 CPU/8 wall cooperative 子窗、固定 24 train-only 视图/顺序、持久 λ/box 残差、无 radial rescale、盒与全部实际 F32/bytes 终检不变。有限停止仍仅 unknown/soft fallback，非不可行证明。
19. 4×4 共16 proposal、28 tree batches、17024 canonical emit/decode、新增上限768、8 train/8 eval 与原 CE∧四个严格正 fixed-μ quality gains 不变；ungated 对照仍明确无门提交。无新 encoder、eval 调参、候选补跑、自动 retry。
20. +cu130 构建在 CPU 上运算不等于 +cpu 构建身份相同。确定性开关只能限定给定实现/环境；不能跨 Python/Torch/native kernel 保证相同 F32 words。手算 F32 的 (2^24+1)−2^24=0，而 2^24+(1−2^24)=1：两种固定归约都可各自确定。新环境须从实际输出重新核全部整数 R8/margin、目标 bytes 与严格 CE∧B，旧 checkpoint/门结果不能代填。
21. 原 seed/初始化调用顺序可保持，但不同构建的实际初态 SHA 必须新记录；不得宣称这是旧 desktop 轨迹的逐字再现。数学 oracle/有理评价源一致，也不能替代新 F32 提案的实际接受。

## 同资源合同目前的缺口
22. 原 parent21d8a51d85ecda8c7c1d9ee8e6c6b8da1aa886ab 的 resource_state(65–80) 要求有限 cgroup memory.max≤1GiB、cpu.max quota/period≤1、单 allowed CPU affinity、nice15、CPU soft/hard480/481、FSIZE4MiB。CPU480/481是继承的每进程限制，不冒称总 parent+child 的统一480秒 CPU quota。
23. RLIMIT_AS 约束地址空间且是每进程属性；它不能代替 parent+child 所属任务组 MemoryMax，Torch native 映射也不能由 RSS 反推 AS。线程1不代替 quota，affinity/rusage 不自行证明整个 owned group 的内存界。
24. 需要当前 normal profile 证明新作业拥有正确 scope，并能在不修改平台/他人组的情况下提供原硬资源。若只提供平台默认 RAM 或源内 setrlimit，这个“资源同义”版本仍不可派发。原报告中的 max、不完整 namespace 和未知字段如实保留。
25. 600 秒须从约定的本次监督起点覆盖新增控制开销，child 只能得到扣除已耗时后的≤576秒窗口；4/8 子窗不能重置主截止。已有 LP 60 秒 source timeout/控制器等待不证明 600 秒含 native call 超时、parent 被杀后子组终止与完整停机观察。
26. 未来观测应记录 inherited soft/hard AS/CPU/FSIZE/NOFILE/NPROC/CORE、当前 affinity/nice、线程设置和组归属。只收紧可收紧的继承限制；不提高 profile hard limit，不复用 LP 已降为 CPU56/FSIZE1MiB 的进程，更不接管其他 active runtime。
27. 若标准 profile 确实无法提供原 owned-group 内存/CPU/停机保证，可另提如实标注不同资源语义的 native 实验，但那是另一合同，不能在本研究里通过修改 guards 放行同一包。

## 输入与收件的第二个具体阻断
28. 当前科学输入是已冻结295件 bank，共2767770 B，不是1.49GB基础模型；源闭包9件169581 B，九origin原件187274 B。旧 RUN 的逐角色数据总计315件/3133557 B（含RUN5961和外部producer锁2971，未去重），尚未计新云环境原件；不是新云传输清单。
29. 原最大 checkpoint 3308492 B、科学单件 cap4MiB，均低于历史32MiBFSIZE；因此大编码器权重限制不适用于此小bank训练。仍需当前继承 FSIZE，不能用历史值预填，也不下载 encoder/wheels 来“适配”。
30. 历史 router 的 validate_provider_intent(343–360) 明确 Colab source≤262144 B、artifact≤32，并拒 private-input-manifest、Kaggle refs/internet 标志；CLI虽列该 manifest 参数，却不是 Colab 支持的输入通道。当前 adoption-v1 未取完整新实现，不能据版本名猜它已支持 mounted bank。
31. 因此需文档化、正常、鉴权、task-owned 的完整输入能力和原字挂载验收；不能靠超长 inline、隐藏网络下载/公开私有bank、猜绑定参数或拆单科学文件绕上限。仅源码169581 B可能装入 source envelope，但不会凭此消失295件输入。
32. 成功490件、总≤96MiB、单≤4MiB的科学原件合同仍保留；直接列490 artifact与已读32门不符。可独立设计完整原字 archive+manifest 使 transport 名额受控，但必须完整成员/SHA/CRC与最后whole身份，超过文档化单件上限即失败。
33. 归档压缩不会保证96MiB内容必缩到32MiB；不能因为旧实际archive较小就预填新大小。归档本身的CPU、磁盘、时间和失败出版须另有显式、正常有界收件合同或计入同一已定窗口；不能偷用原34676 B静态余量或悄增600秒。此处尚未选择/实现方案。
34. 原科学485+5=490、合计cap100663296、静态cap和parent reserve合100628620/余34676 B；parent_receipt单件64KiB、root manifest128KiB等仍约束新环境摘要。完整 native lock/provenance 放外部已绑定输入，不把大环境清单无限塞入结果；最终新源仍须重算实际shape/最坏界。

## ROOT 后续所需的最小正常原件清单
35. ENV：当前 owned runtime 的完整 Python版本/realpath/可执行原字身份、平台/ABI、完整 distribution lock、Torch metadata与实际 CPU build/config/本机库来源；明确哪些只metadata、哪些实际import或文件完整性验证。此处没有要求 ROOT 立即发新 probe。
36. GROUP：当前 /proc/self/cgroup 与 mountinfo/namespace 对应、实际任务scope及有效 memory.max/cpu.max/ancestor原文、当前 affinity/nice/继承limits；同时给正常profile/ownership绑定，不能读取任意其他任务组代替。
37. SUPERVISION：正常源/intent/plan、唯一新 request/runtime、实际超时与终止责任范围、正常 terminal/stopped/collect/release；保 parent/child 资源关系和不重置的起止点。当前 LP ownership/release只约束它那次执行。
38. IO：当前router/adapter准确源码或文档化接口，证明完整私有bank的正常入站与完整490原件出站范围，含字节/文件cap与鉴权；由此才可冻结 input manifest/archive布局，而不是先写猜测上传代码。
39. SOURCE：新 admission/current-lock schema、native parent/worker标签、SOURCE_CLOSURE/RUN/正常请求及必要外部原件完整 pins；先独审，再由 ROOT 决定可否派发。actual complete/收益/RSS/全产物均继续 null。
40. 当前无需更改 desktop8edd 或新增科学实验。该轮结果独立保存；未来云版只在其自己的环境、原字输入、硬资源和真实输出闭合后作有限跨环境比较，不借先前小LP成功、桌面成功或版本字符串宣称已完成移植。
