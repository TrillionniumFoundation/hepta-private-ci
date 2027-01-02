# Guard48 有限资格源包独立审查

## 结论与身份

本次静态审查通过。结论绑定 PrivateCI 源树 `26f10da97a73a12a311f31cccf4238d9224659b2`，SOURCE_FREEZE.json 为 5,251 字节，SHA-256 为 `8ceac202f5dc34451347c04bc6ab812cbd178b3fbeb746ac13be22f4eec94ddf`。31 个源文件共 555,357 字节均重新从不可变 Git blob 读取并核对原字；冻结内 30 项共 550,106 字节与逐项描述一致。

运输附件树 `0165a989dee54104bfc95080c696224f4b907a38` 的四件也已读取。745,108 字节 SOURCE_TRANSPORT.json 中恰为上述 31 原件，每份 base64 与原 UTF-8 字节的规范编码逐字相同。752,427 字节 Root-only request 的 stdin、原 materializer 全文、两项 SHA、路径与资源参数均与源模板一致。审查没有调用该请求。

本结论允许 Root 继续按固定源准备分阶段准入；它不授予当前科学执行权限。实际 Node 身份、一次生成后的 Core、派生 Core 独审、成功 metadata、Root 单次资格 admission 及外部真实终态仍缺一不可。模板中的 false 不因本次 source PASS 自动变成 true。

## 有限病例和完整字节语义

固定集合是 28 个 row 病例、20 个 parent-budget 病例，加 8 个仅 host packet 类型或长度拒绝。48 个目标返回分组为：26 个算术完整输出、6 个格式拒绝且输出保持 sentinel、16 个不支持域返回 2 并丢弃输出；没有为覆盖率捏造返回 3 的溢出病例。

参考源用 Fraction 和整数解码处理 F32/F64 原字。正常、次正规、负零、非有限值、符号、中心化、特征上界、严格正 RMS、432 位网格与 433 位拒绝边界均有明确分工。row 的正负项分别积累，V 为绝对项和。原极小 TINY 在整数网格上对应末尾精确 +1；这不是把原有严格保护条件省略。budget 使用原 parent 的全部 96 个词，中心化后两行差仍计入完整成本，没有把 candidate 重新当父锚。

完整输出 oracle 覆盖 1,024 字节：8 个 u64 头字、12 个 u512 工作寄存器、5 个三元解码记录和末尾未用字节。row 最后一列的特征/两权重/mu，budget 最后一列的两权重/两父权重/RMS，以及父权重对齐残留均按最终状态给出。最后一列非零病例会留下非零 scratch；本版不再沿用早期草稿的全尾零假定。旧未执行草稿身份仍留在 SOURCE_PROVENANCE 中。

特别核对了实际固定 runner 的 whole-object expected 语义。对于返回 2，整份 expected 被省略；后续独立核返回码、输入哈希、输出长度和 VM/native 两缓冲区哈希相同，并明确丢弃输出。这不是一个完整输出算术 oracle，也不证明未知域里的数值意义。

## 官方 SDK 路线与计数

资格阶段只发固定原工具白名单：describe、read、artifact、context、candidate、verify、emit、evaluate。一个实际 native artifact 同时作为 baseline 与 candidate；目标为 unchanged，既不宣称优化，也不调用 adopt、lease 或参数 owner。

固定流程的目标计数是 1 次 emit 编译和 1 次 encoding 复编译，2 个各 48 病例的 VM batch，2 个各 48 病例的 native batch，warmup 为 0、repetition 为 1。因此计划为 2 target compile、96 VM、96 native。每个有完整 oracle 的 32 病例经过两角色、两后端，合计 128 次完整期望输出哈希检查；全部病例得到 192 次输入哈希检查。另有 96 个 role-case 对，每对比较两个缓冲区，即 192 个缓冲区 parity 比较。64 个 unsupported 后端观察要求丢弃。

这些计数不包含服务构造内用于 discovery 的内置 parse、verify、render 或 assemble 等工作，也不把那些工作说成零。构造 attempts/completed 单列。profile 只在真正固定源码的 _compile 和 run_native_batch 入口/返回计量；未返回、缺 report、未知终态均保留为未确认工作，不能用缺失记录推出零次原生执行。

成功保存材料包含实际 ELF、官方 measurements/cost ledger、完整期望 bytes 和实际缓冲区 hashes。它不包含实际每次 native 输出的 raw bytes；该限制在结果字段中明确保持 false。

## 绑定、文件访问与失败恢复

原编译器固定为 329f commit 的 492 文件闭包。198 资源须逐一属于原闭包，额外原字 pyproject marker 单独绑定；原 92 runtime key 文件和 GNU ld 同样核验。此范围不是完整 OS 或所有迟加载库闭包。

新的 Guard48OpenGuard 直接继承原 audit 入口，不包一层导致 caller 深度改变。两个新 artifact 叶只允许准确的新 Core 与 workload 路径；CodeType、原模块、父描述符、flags 和文件身份检查继续生效。没有替换原 SDK loader、全局清空 selector、放行任意相对路径或搜索调用栈。

Boundary 在初始化前即保留对象引用，并预先登记已拥有资源。constructor、journal、store 的部分失败会进入分层 close。原 guard 对非路径 fd 的处理与这里的 fdopen 用法相容；这是一份既定非恶意任务契约，不应据此宣传成 OS 沙箱或并发恶意替换的原子防护。

## 生命周期与成本边界

外层在 Popen 到 PID/PGID 登记结束之间屏蔽 SIGALRM、SIGXCPU、SIGTERM；child_setup 恢复原 mask 并设 PDEATHSIG，worker 安装 handler 后再显式解除这三信号的屏蔽。先 WNOWAIT 保留直接子进程身份，再对已拥有组一次 kill，最后直接 reap。失败不自动再派、不退休 UNKNOWN。

资格成功必须在 240 秒内包含 worker 完成、输入后检、日志 fsync、manifest、terminal 和最终 stat-only 总量检查。收尾使用同一开始时刻加 244 秒的目标，而实际 provider 必须提供 245 秒外界。可捕获的 SIGALRM 本身不能单独证明进程在 244 秒被硬杀；正式实际成功仍须外部 exit 0 与持久、完整、确认终态共同成立。

worker CPU soft/hard 是 200/241 秒，owner 是 5/241 秒，AS 虚拟地址界与 1 GiB 实际 cgroup 物理内存界分开。cgroup 必须实际观察到最多一 CPU、最多 1 GiB 和 nice 至少 15。PROCESS_STARTED 中的 required 字段不替代 worker 实测。

每文件 8 MiB、总树 64 MiB、4,096 文件及两日志各 64 KiB 的门在最终 manifest/terminal 写入后再检查。若最后检查失败，早先计划 exit 0 的文件不能被升级为整体成功。失败 journal、已完成计数、active frames 和原错误都保留。

## 本次实际做了什么

本次只读不可变 Git 源与官方 runner/Session，对源字节、清单和运输原文做元数据检查，并作静态数学与控制审查。没有 target source import、Python AST、作者函数调用、Node 生成、fixture 构造、Fraction 参考运行、H process、SDK、HIA verifier/compiler、VM、native、模型、梯度、随机数或 refs 修改。

48 个有限病例的通过尚未发生。即使将来真实全部通过，也只得到该有限集合的算术/ABI 资格，不能推成全部后端正确性、真实 708 行资格、模型质量、收益改善或生产接受权。
