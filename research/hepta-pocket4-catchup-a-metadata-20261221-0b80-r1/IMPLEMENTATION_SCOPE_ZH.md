# A 实现范围与资源澄清

旧方案和 DRAFT 原字保留；A 仍只作一次默认 execution/collector 路线的元数据/config 投影及 journal magic 读取，B 未获授权。

探针不创建 Pocket4 文件，只向 H 持久日志输出脱敏 JSON，本地随后保存原请求/终态/完整输出。H 的作业日志不属于 production state。systemctl/journalctl 是两个固定只读命令，允许其内部本地系统 IPC；探针无 socket/network 模块、connect、broker 或业务请求。没有新增 syscall tracing，不声称证明所有库的内部通信均为零。

两个命令 stdout+stderr 合并接收帽为8/16 KiB，以非阻塞管道逐块检查。发现 cap+1 哨兵即拒绝/回收，不先无限 communicate。失败时字节数是已接收前缀且 complete=false，不冒充原命令完整输出长度。192 KiB总额包括哨兵，是进入探针的数据量，不是后台 journal 文件物理 I/O 实测上限。

父 RLIMIT_CPU3 秒、两个串行子命令各1秒，名义分配3+1+1=5；最终 SELF+CHILDREN<=5才可exit0。uid1000的子进程 NPROC1 禁止后代，关闭pager和密码询问。CPU不含独立systemd daemon处理只读请求的工作。父/子AS各128 MiB，最多一个子进程并存，连fork到preexec窗口均不采用192+64的口径。NOFILE32、FSIZE32KiB、Python guard8秒、H wall10秒、一核和nice至少15保留；H CPUQuota100%/MemoryMax256MiB仅requested，未声称实际cgroup核验。

stdlib导入先于Python guard，H覆盖完整进程；CPU累计快照包含导入。快照先于终末输出/teardown，必须结合原H durable exit0。全部stdout进一步限32 KiB，写前检查，stderr不输出私有异常正文；FSIZE不被用作管道硬帽解释。

MainPID非零只读同一PID的两次stat、一次environ和两次exe link；不轮询新PID。MainPID=0时仅按当前EnvironmentFiles精确绑定execution.env，并明确configured_only，不冒称完整systemd求值或历史输入。逐组件NOFOLLOW；普通body读必须NOATIME，权限失败不退化。HFX仅O_PATH+fstat，journal最多2 B，绝不打开Replay/Init/PreparePrivateState。16个逻辑目标、每路径<=12组件、额外<=256组件open，无目录递归。fd稳定不等于全路径/多文件事务快照。

账户、真实agent/domain/client等ID、实际state/credential路径、金额、raw environment和日志自由消息不输出。只导出固定枚举、存在/相等/有限性布尔、匿名合约结构及file-role/stat身份；不输出低熵账户裸hash。异常只用固定码/errno，不用str/repr或含私有值的traceback。配置整文件SHA仅绑定输入文件，不输出其原字。

新增并行证据：已只读 a467 报告，SHA61c12ed59cf648f52ce35278ecf9ae6cc6adc97aedc8ee3bc1f3921508fdda51，固定提交2774fcb798a41622b0f460108866a548cda38aac。它报告独立evaluation-only WATCH的新226行及current GPU noop匹配。我们没有重跑/读取其行级标签或据此拟合。旧默认collector future=0只限当时那条路径，不再推广为全项目无新数据；原552 CPU/NOOP FAILED仍保留。
