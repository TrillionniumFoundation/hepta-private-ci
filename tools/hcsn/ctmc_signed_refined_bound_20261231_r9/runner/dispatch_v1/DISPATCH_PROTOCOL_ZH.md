# R9 正式派发与完整输入传输

本目录冻结唯一请求 hcsn-ctmc-signed-refined-r9-20261231-v1 的实际 ROG 启动参数。科学源仍为 eb8256，包装仍为 cab48，均不改字节。EXECUTION_PLAN.json 是未来 H process_start 的完整参数，当前仅准备，不表示已经启动科学任务。

## 云端适配证据

现行正式 hepta-compute 入口指向 v24-cpu600-current-contract-282018-v2。四个已审 SDK 模块以实际文件 SHA256/长度重新核对，均与正式合同审阅相同；不把私有实现复制进仓库。

原主输入 7,788,518B、第二输入 1,365,978B，共 9,154,496B。现行 Colab privateCPU600 单件 4MiB、总量 8MiB 均不适配；public profile 不接受外部输入引用。原完整节点是本资格数学输入，不用拆件、URL或隐藏压缩绕过准入。Colab 无 plan/execute 提交。

新鲜 Kaggle evaluate 为正式只读准入发现，原件 routing 下完整保留；qiqian/sunfo/tomas 均 HTTP401、ready=false。工具中 refresh 的 remote_effect_unknown 不解释成启动过科学 workload。该观察不是正式 plan 拒绝，且不把旧 401 冒称本次事实。云端科学提交计数为0。tomas 旧未知 workload 的隔离继续保留。

## 新启动器差异

LAUNCH_WRAPPER.py 只在 exec 前设 CPU0，并显式 signal.pthread_sigmask(SIG_UNBLOCK,{SIGALRM})，随后再次读回信号掩码，确认 SIGALRM 不在其中。wrapper 中 SIG_DFL 本身不能解除继承的阻塞掩码，这一步不改变包装或数学源。

启动器读取 /proc/self/cgroup 的实际 unified cgroup，在 /sys/fs/cgroup 读取 memory.max 与 cpu.max；必须实际为1GiB且 quota=period>0，才进入冻结包装。资源未落实则执行前拒绝，不运行科学。外层 H 的请求固定260秒、100%CPUQuota和1GiB MemoryMax；这些是额外实际进程组限制，父/子各自 AS 与240/200/180秒仍由原 wrapper/kernel 设置。实际 CPU affinity 与 signal mask/cgroup 原件写到 H stdout，随后通过 exec 保持同一进程身份。

## 持久源、输入与一次执行

源已经存放于 /home/qian-qi/work/hcsn-audit-3c210f35677b/ctmc_signed_refined_r9_source_v1。执行准备逐文件验证完整源、runner/manifest及两份完整原输入，保存实际 canonical nonRAM mount、可用容量、CPU0可用性与所有准备成本；不导入科学模块。科学输出独占请求目录，目录已存在或任一输入/源哈希不合则不新发科学。

实际唯一执行在根节点核对本包后启动。H UNKNOWN 保留原 request/job 身份，只读恢复或正常取消，不以 FileNotFound 重派。资源失败、误差拒绝、预算耗尽同样完整归档。zip 包含两完整原件、六源、所有已落盘科学节点与结果，不能以 compact 替代；外部 H 终态、启动器输出及最终 wrapper 收据另保存。未落盘 RAM 前缀仍不保证在硬终止后可恢复。

本次没有修改原 q/Omega/Lambda/N/0.02 门、466新jet或180秒科学门；不得结果后调整再使用同一键补跑。准备/正式准入/归档/后续独立保存算术均另计。
