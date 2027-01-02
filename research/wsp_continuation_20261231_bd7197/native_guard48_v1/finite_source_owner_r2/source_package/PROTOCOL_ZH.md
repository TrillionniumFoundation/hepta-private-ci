# Guard48 R2 原生边界资格：独立固定小域

## 1. 本轮回答的问题

本包把已静审的 guarded F32/F64 原字解码作者接到固定 329f 正常 HIAAgentService / Session API。它只检查 48 个预声明二进制病例和 8 个 host packet 类型/长度拒绝；不读取真实 708 行、checkpoint、训练标签或开发面板，不生成真实权重候选，不运行参数事务。此前任何成功/失败/UNKNOWN 身份均不复用。

该作者计算的数学谓词为固定原保护式与原父锚 RMS 成本。有限病例成功也不证明编译器全域 refinement，不为实际输入域、策略收益或生产采用授信。Python Fraction 只产生有限独立预期；不得把它作为真实 guard 的计算替代或失败 fallback。

## 2. 必须顺序闭合的阶段

1. 来源物化：Root 对完整 source freeze 逐字校验、Python AST，保持原作者、原九个 u512 helper 的完整旧 Core、packet transport、证明和来源原件。当前包没有生成 Core。
2. 独立 source review：数学、作者、手写预期、生成器、生命周期和正常 SDK 接线通过后，Root 才能签 generation admission。
3. 一次纯源生成：generate_core_once.mjs 在固定 Node 新进程内调用原作者一次，保存 generated_once/guard48.core.json 和 intent/result。Node 版本、真实可执行文件路径、字节和 SHA 必须由真实元数据补齐，模板不构成身份。此阶段 0 SDK、0 HIA verifier/compiler、0 VM/native、0 fixture reference；普通 JSON 解析和 JS author 执行明确存在。
4. 派生 Core 静审：绑定实际生成 SHA，核全部 19 函数、前九 helper 与旧 Core 完全相同、无 public exports、两 borrowed-buffer entry。Root 保存真实外部退出与独审到 GENERATION_BINDING.json。
5. fresh metadata：prepare_metadata.py 核 source、实际生成 Core、生成结果/外部退出/派生独审，以及原 492 compiler 文件、198 已有资源、426 B marker、92 runtime key files和GNU ld。仅 Python AST 和两个 Core JSON 的结构/前九函数对象比对；0 SDK 构造/目标 verify/compile/VM/native。92 文件不冒全 loader/libc 镜像。
6. qualification：Root 以 source review、fresh metadata、generation binding 签新的资格配置/admission。唯一 supervisor 启动唯一 worker，后者创建新的私有研究 store。绝不借旧 released lease、旧 UNKNOWN request 或别的任务 store。

任何阶段失败都保留原目录/前缀；不在本包中重试、改 key、加时间或重新生成。

## 3. 固定病例与计数

| 项目 | 一次资格计划 |
| --- | ---: |
| row entry 病例 | 28 |
| original-parent budget entry 病例 | 20 |
| 成功完成算术、返回 0 | 26 |
| 格式拒绝、返回 1、输出哨兵不变 | 6 |
| 不支持域、返回 2、输出丢弃 | 16 |
| 返回 3 溢出分支 | 0 |
| host packet 类型/长度拒绝 | 8 |
| 手写病例参考调用 | 48 |
| Session.evaluate(built,built) 的 VM batch / native batch | 2 / 2 |
| VM entry / native entry | 96 / 96 |
| emit / encoding 所致真正 compile | 1 / 1 |
| warmup / repetitions | 0 / 1 |
| adopt / acquire / release / 参数 owner / 模型 / RNG | 全部 0 |

两个 role 使用同一个实际 native artifact，目标是 artifact_bytes，允许 unchanged；不把延迟噪声称质量提升。原构造器仍有 discovery identity 小例的 parse/verify/assembly round-trip，它不属于两次目标 compile 或 96 次目标 VM/native，但也不能说所有 HIA parse 都为零。

原 expected 并非部分匹配：329f hia_agent_runner.py 对 observation 与 case.expected 作整对象相等检查。因此：
- 返回 0 的 26 例保存完整 1024 B 独立字节预期。
- 返回 1 的 6 例保存原输出长度的 0xa5 哨兵预期，并要求输入未变。
- 返回 2 的 16 例在原 planned/reference 中省略独立完整 expected。官方服务仍为所有 native cases 加入 baseline VM 投影的 expected；R2 完整核对这 48 个 prepared 对象，不忽略 expected。在保存测量上仍独立硬核 return=2、原输入完整哈希和输出长度/哈希的 VM/native 一致性。输出必须丢弃；VM-derived expected 不是独立 scratch 算术预期。

2 roles × (VM + native) 给 128 个完整独立输出哈希比较、192 个原输入哈希比较和 64 个不支持域丢弃观测；96 对 VM/native 各比较两 buffer，合计 192 个 paired buffer identity。实际输出 buffer 原字未由标准 Session 接口取回；仅独立 expected 原字与实际 hash 观测保存，不能混称 raw native custody。

## 4. 边界覆盖

手写输入覆盖零 margin、精确 TINY 前整数 N=0 与 N=1、符号翻转、负 feature、正/负零、最小 F32/F64 次正规、非零乘积 grid=432 / 433、原 h 上界 fraction=9007 / 9008、posterior 非负、NaN/Inf、居中结构、字段幅度、mu 的符号/网格，以及头/长度拒绝。

预算覆盖原父锚、cost=4、相邻上下 F32 字、同号与异号差值、原父幅度较大分支、次正规成本、严格正 RMS 和 ±0 RMS、网格边界、非中心 parent、最大合法幅度。多个病例在第 48 列有非零输入，以覆盖最后一个 F32/F64 字和 scratch record。R21 与 B15 是完整 48 列压力例。

溢出返回 3 在声明幅度/网格/居中域内由原证明排除。不能为“覆盖率”伪造一个合法输入会溢出的预期。本轮核合法大值与越界拒绝，返回 3 未执行；源级位宽证明与有限机器资格是两条不同证据。

## 5. 正常 API 与输入身份

保留固定 Hepta commit 329f2fa161091262ae6f24bff91256a66047e4f5 的原 Session、服务、编译器、runner、artifact capture 和 profile。Core 和 workload 都通过正式 source.kind=path 捕获；不使用超过 inline 限制的文本，不增大 profile，不改 selfhost_execution，不清空 inherited selectors。

actual 八个 selector、native helper selector 必须本来为 None/空，否则拒绝。仅新 task private store，artifact root 为唯一新 artifact_inputs。两个 leaf 的相对 fd 读取由原 code-shape/module/namespace/父 fd/路径/flags/leaf identity 检查；audit 方法直接继承，不能增包装帧或跨祖先栈搜寻。

生成 Core 上限 1 MiB、workload 上限 512 KiB，且原 SDK profile 仍可能更严格；不满足则失败。输入不接受调用者“已经验证”的布尔来代替实际原字检查。原运行时/编译器历史 descriptor 仅来源，fresh metadata 才确认此次现存字节。

## 6. 资源合同

这是新的独立有限资格预算，不是延长任何旧任务：
- source generation：10 s 内部成功界，VM script 最多 8 s，Root 外部 15 s；实际 cgroup ≤1 CPU、≤256 MiB、nice≥15；Node --max-old-space-size=128。只有一个 Node 进程，无 SDK 子进程。
- metadata：45 s 内部总界、CPU 30/31 s、AS 256 MiB；Root 外部 50 s、≤1 CPU、≤1 GiB、nice≥15。原 runtime 文件按固定列表流式散列，不扫全 host。
- qualification：240 s 成功界，额外固定 4 s 仅清理，Root 外部 245 s；worker CPU 200/241 s，owner CPU 5/241 s，整个 H unit ≤1 CPU/≤1 GiB/nice≥15。worker 虚拟 AS 4 GiB 与物理 cgroup 1 GiB 分列。SDK context 保留 max_native_wall_ms=10000、max_memory_bytes=536870912，不改原 profile。
- 单日志 65536 B；单证据文件 8 MiB；原件合计 64 MiB、最多 4096 文件，manifest/terminal 自身也受最终只读 inventory 检查。
- 固定两 entry 每次只访问 48 列、有限 512-bit limbs；最坏 normalise 52 步，shift 至多 7 轮。不据这些代数上界保证 Python VM/编译会在预算内完成。超时保留失败，不自动提高预算。

supervisor 在 Popen/PID/PGID登记临界段屏蔽 SIGALRM/SIGTERM/SIGXCPU，子进程 exec 前恢复原 mask，父 finally 恢复。WNOWAIT 保留 leader，唯一 killpg 后 wait/reap，退出后再检查两日志长度。所有 source 后验核、store 闭合、manifest/terminal fsync 和最终 inventory 均在同一成功期限。失败不能把缺失计数解释为零；profile 未返回帧、原 journal、provider 实际终态需保留。

## 7. 保存与后续真实权重路径

全部 source、生成前后原件、fresh metadata、Root admission/config、真实 SDK journal/measurements/cost ledger、实际 ELF、闭合 store、stdout/stderr 和外部 provider 记录需私有保全。capability URI/nonce 只能做显式公开投影，原字不能公开替代。

本轮无稳定权重 target/parent 写入、无参数 commit/restore，因此不能报告“完成 checkpoint rollback”。input 为正式 borrowed immutable buffer，output 为 fresh exclusive buffer；拒绝输出丢弃。真正 708 行候选和两份原父 RMS 成本仍需恢复后的独立原字身份、域检查、预算/质量门、事务与精确 rollback 合同。此包只为那个路径准备原生算术组件。

## 8. R2 修订与未改变边界

本轮唯一接口修复与保全规则见 R2_CUSTODY_CONTRACT_ZH.md。原 reference list、native prepared list 分别按各自官方语义完整匹配；baseline/candidate VM 原返回先保存再投影，candidate 的 value/first_trap/resources 同步硬核，native 原返回也独立保全并与最终 measurements 相等。原 fixed_cases、independent_reference、author、old Core、open guard、生命周期和预算保持。新增保存和检查在原预算内，不保证执行时限足够。

v1 实际失败和缺失的原完整 VM 返回不修写、不补造。v2 的 Core 生成、metadata、资格均是新身份且当前未执行。history 中的失败/成本是 Root 报告记录；未给完整原件 descriptor 的字段保持 null。所有模板 false，Root 分期单次派发。
