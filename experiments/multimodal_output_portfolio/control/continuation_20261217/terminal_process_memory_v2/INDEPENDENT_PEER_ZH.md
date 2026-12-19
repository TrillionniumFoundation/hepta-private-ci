# Terminal reported-process memory V2：独立静态审阅

结论：PASS_STATIC_WITH_EXECUTION_STILL_REQUIRED。本范围未发现需要阻塞源码候选的数学、Rust 递归类型/可见性、失败保留或权威接线问题；不冒称已编译、测试、格式化或验证真实 Linux 观测。
绑定基线 fc6733d6e51548528c5a2c9a9ea077eecc23f677；合同 9ad2490c25931758605f78e195b7fb473a8fd8a9；SOURCE_MANIFEST c226cce9541b99232fe63843e6017a4018c2c8f4。
核心 e97f9e7b018c203182b28b3e9290ddf10d978c16；parser tests f46c12794e5caa81a0875828138bad55c332e22c；真实 native fixture 扩展 c34c574c7edab36689f114dfe02caa67a19f6306。
其余五源绑定 manifest：runtime 8ab5dcef75f5f747b8bce65ecb79754b3c560640，protocol 680f50bf438da2bbf17468cefb17cff6e0364212，observed ef3c0ad658e3d0d2d7cea79fde75fbf3a844130c，training tests dca98e319e25b681c679ad8ca71d96ae5a0ebeec，lib 6b42eb1b1f86bd5759e0e679564d05245a2ef60b。

## 实际审阅范围

全文读新核心 272 行、独立 tests 43 行、真实 fixture helper 106 行、66 行合同和完整 manifest；读全部新增 wiring diff，另读 protocol 的请求/回复/error/recovery 定义与 native dispatch、原 observed helper 全文。
以标准库纯文件 reader 重算八源及五前像的 bytes/SHA256/Git 内容 SHA；全部与 manifest 相同。SequenceMatcher 只用于文本差分：独立得到 +464/-0，五旧源都只有新增块。
没有 AST、Rust parse/compile/test、候选函数调用、/proc 观测、模型、RNG、H、Git ref 或原科学重跑。未宣称重审全部外部 workspace exhaustive enum consumers。

## 成本口径与真实源

构造器只接收正 u64 的预算值；ProcessMemorySample、ProcessWork 和 attempt 的字段私有。生产 sample 只能由固定 /proc/self/status 的有界读创建；公共访问器及 Clone 不允许 caller 向实际包装注入伪造观测。
两次读取各至多 65,537 B，实际超过 65,536 B 拒绝。PID、VmHWM、VmRSS 要求字段唯一、非零、单位 kB、checked×1024、当前 PID 一致及 resident≤peak；原 bytes 与 Digest32 一起保留。
预算含已有历史峰值，after 不得低于 before；缺测、超额、身份/高水位异常均拒绝。Linux 报告值是明确新 V2 口径，不是独占 fit allocations、旧 working_bytes 或物理 RAM 硬上限。
观测不是完整峰值采样，不包括子进程，也不证明两次读之间无 reset；读本身、回复构造及之后的工作不能由这两个读数自动覆盖。合同已准确保留这些边界，不用差分 RSS 伪装本次成本。
原 TerminalCellFitWorkV1 的 memory=None 和 require_cell_update_memory 拒绝保留；此新成功并未补齐 CellUpdatePort、NDU credit、SparseConfig 或实际发布权限。

## 控制、失败与借用/类型

新包装复用 train_bound_observed，仍经原 source relation、with_writer、签名/owner freeze-fit、ledger 与 Memory 复核；没有开放私有 plan、caller artifact 或伪造 meter。
control.clone 复用原 WorkControl；after 之后按实际 required_units 再 checkpoint，不能通过此包装延长原 deadline。读 /proc 与等待并非可抢占硬超时；队列等待/全程 CPU 也不被 observed_elapsed 改名成已测范围。
before 超额时不进入 fit，fit_work=None。fit/source/runtime 原 Err 优先保留，独立 memory_admission 仍可检查；成功候选若末端 control 或 memory 失败则被销毁。
最终 Fleet admission 变化仅将仍成功的 outcome 改为 AdmissionChanged，完整 fit/process work 保留；此前 Err 不被后来 admission 替换。panic、进程死亡、回复丢失没有耐久清账保证。
RuntimeError→Box<ProcessAttempt>→ProcessError→Box<RuntimeError> 的递归由 Box 打断，不产生无限大小结构。process_memory 的 pub(super) 方法用于父 runtime 及同父 observed 子模块；供 fixture 的 admission_changed_reply 仍为既有 pub(crate)。
新增 enum 变体在本地 dispatch、admission change 和 recovery 已对应；未声称公开 enum 的所有外部 exhaustive 匹配已编译通过，正常工程门仍必需。

## 必要测试范围

两个新 unit test leaves 检查历史高水位、边界、缺测、倒退、PID/单位/重复/溢出/长度等。它们的 synthetic status bytes 只进私有 parser tests，不进入 production owner。
既有签名 native fixture 中四个 request 分别为成功、旧峰值即超 1-byte ceiling、取消、样本不足；不是四个新 test leaves。
Linux 成功要求真实 /proc 及原 artifact/source equality、(2,2) 完成单位、旧 memory 拒绝；样本不足保留 (2,0) 与原 Err。非 Linux 分支只证明明确缺测拒绝，不可报告 Linux meter 成功。
本审阅没有执行这些测试；后续实际输出须按新固定源保存，不能借旧阶段的工程通过结论。
