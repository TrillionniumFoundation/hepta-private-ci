# 原冻结科学的独立耐久复现：派发补充

本补充固定新的逻辑请求 `hcsn-ctmc-uniform-r7r2-20261231-v2-durable`。
它是根代理明确授权的一次独立复现，不是恢复或重新标识原运行
`32d50de2-c99b-478d-9025-05d1c25299fa`。
原运行的大 JSON/ZIP 缺口永久保留于 `41d19b71a56488015791f0ad508a375fced4e36d`；
新运行的 UUID、原件、成本和门结果单独记录，任何结果均不覆盖原历史。

## 科学与包装差量

科学仍取 `fbbbf511ddacd43750ce9a0f9e725f3c6130258a` 的全部九个文件、
62174 字节，包括三个科学 Python 文件。每个 SHA256 与原包装一致。
q、Ω、12 项面板、两误差门、Decimal/trig 设置、最大请求、科学 180 秒、
父包装 240 秒含归档均不变。不预设新运行的门结果。

对原已审 `1cd4a540d4190a952d000328a64bdd6385ba8a80` 包装，仅改变：

- child 的 owned-request 字符串为新逻辑请求；
- controller 的自有内目录后缀从 `_v1` 改为 `_replica_v2`；
- builder 的请求字符串及上述两个组件的 SHA256。

没有修改 controller/child 的计算、资源、清理、失败捕获或归档正文。
完整统一 diff 见 `PREPARATION.json`。新 payload 为 110568 字节，
SHA256 `bfa787911496c0562d26181bdab735e93a29fb33ab8b6c8d53c40bc222b4d2aa`。
准备只做原字节读取、AST 和哈希；0 科学模块导入、0 科学求值。

## 资源准入与独立生命周期

先 fresh 调用 HeptaRuntime 的 Colab/Kaggle 正式发现/计划。
旧 tomas 科学 UNKNOWN 在未获停止/释放确认前仍隔离；不能以新 ready 库存覆盖它。
只有明确未提交科学且云不可用，才使用根代理已授权的 ROG CPU 回退。
任何本新请求 UNKNOWN 只恢复该原身份，不派第二份科学。

ROG 路径预定为：

`/home/qian-qi/work/hcsn-audit-3c210f35677b/ctmc_uniform_r7r2_replica_v2`。

科学执行 cwd 为其 `run` 子目录。启动前必须记录解析后的真实路径、
文件系统类型/设备、可用磁盘、payload 长度/SHA、owner/request 绑定；
拒绝位于 /tmp、/run、/dev/shm 或 tmpfs/ramfs 的唯一副本位置，
并要求可用磁盘至少 256 MiB。这个预检是外部派发准备，不修改科学 payload。
不把“固定路径”说成无限耐久保证；依赖正常远端持久文件系统及后续独立归档。

保留原父包装动态地址预算 B、child 1 GiB、父子同一逻辑 CPU、
PDEATHSIG/竞态检查、父信号清理、单文件 64 MiB 和原归档 32 MiB 限额。
额外的 HeptaRuntime/systemd 或 timeout 监督进程单独列示，
不把 B+1 GiB 声称为所有监督进程的总内存上限。
正式回退将记录外部进程 timeout/MemoryMax/CPUQuota 与实际内层读回。

## 原件与门的终态处理

唯一运行无论成功、拒绝、预算停止或异常，均保存原 SCIENCE JSON、
各配置全部 nodes/roots/children/tails、全调用记录、进度、源码身份、
完整资源/终端收据、stdout/stderr 和原 ZIP。
保留原始节点表达式供后续有号时间逆变换研究；
本运行不修改绝对积分规则或偷偷添加新的科学判断。

完成后先从持久路径校验原件大小/SHA，再给远端仓库或第二持久位置保存；
不能只先写摘要便删除大原件。读取/上传与保存算术复核另计实际成本。
退出码、包装完成、科学 acceptance 和十二项门分别报告；
coarse 的 fixed-majorant obstruction 仍只是该充分界的严格障碍，
不能改称真实时间域误差失败。没有事后调参或本面板补考。
