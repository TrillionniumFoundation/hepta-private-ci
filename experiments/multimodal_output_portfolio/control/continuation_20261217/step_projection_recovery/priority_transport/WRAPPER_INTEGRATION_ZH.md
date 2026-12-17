# 云端 priority wrapper 的最小接合候选

状态：仅源码、逐字节身份与 AST 检查；没有 import 候选模块、启动 child phase、调用 provider、重跑科学或配置新分配。原 T1–T8 门已由 root 完成，本文件的镜像/监督层不冒用该门作为自身执行结果。

## 固定输入与版本

原科学 commit 为0258ddd19087b9b55c33b6df80abd253eb3ccf2c。原8个执行角色、17个准备输入、18格训练、167个科学文件、480秒source合同、选择split与heldout封存顺序均不变。

新single-file bundle嵌入已固定的common/writer、普通copy镜像、phase supervisor、原6b09 wrapper原文及inventory/base-manifest原件。只将原wrapper作为定义库调用其download/prepare函数；不调用旧main、run_stage或archive。原科学Python仍作为已核SHA的独立子进程执行；数值reader不会执行这些源码。

候选transport id含prospective，尚未提交任何请求。部署前须在新的正常request身份下冻结完整source SHA、声明30个basename并通过provider准入；不得复用旧source SHA、旧request或伪造三锚receipt。重复物化同一18格不增加独立seed数。

## 文件边界

Colab声明文件必须位于现有work/<basename>。冻结PreparedExports仍在新独占private目录维护其原ownership和所有30个占位。

CopyMirror先以create-only普通文件在work建立相同30个typed placeholder/empty ZIP；任何初始化异常阻止prepare与science。它包裹publish方法，不更改writer.owned，不创建hardlink或symlink。

之后每次private publication成功，镜像先核private/work ownership；仅变化的slot复制到新的普通临时文件，边读边SHA，关闭后复核temporary SHA，再replace原work slot。旧slot保留至replace成功。源码/目录的稳定独占条件仍是前提，没有新增抗恶意并发祖先替换保证。

已完成ZIP仅发布一次来自冻结pack的实际写入模式；镜像自身不声称能强制任意调用者遵守ZIP不可变。未变化的相同slot不会再次copy。

任一mirror failure都会传给pack并另行留在mirror.failures；wrapper最后即使获得private pack.complete，也必须检查mirror.failures为空和所有实际work文件逐字节一致。不能用private完成标志替代provider路径上的结果。

## 时间和进程

| 阶段 | 绝对/相对上限 | 失败行为 |
|---|---|---|
| 原17输入prepare | wrapper启动后65秒 | 杀原子进程组，非零；没有第二次prepare |
| 原科学source | 原argv max-seconds=480 | 原科学guard不变 |
| source外层监督 | min(本stage启动+487, wrapper启动+555) | 超时或日志overflow均杀原组；leader先退出仍清理descendant |
| private pack和镜像publication | 成功的最终publication观察≤wrapper启动后590秒 | 原555后总600预算内分配；失败记录可能更晚，不声称硬停止 |
| 实际work30项终验、外层日志、最终成功观察 | wrapper启动后600秒 | 写后再检查，只有最终返回0才可算wrapper成功 |

每个phase的cleanup仅使用同一份2秒deadline，不因多次检查刷新；selector/sleep按剩余时间clamp。系统调度或syscall仍可能使观察超界，源码记录cleanup_elapsed_seconds与cleanup_deadline_exceeded，超界不能成功。这不是硬实时返回保证。失败收据可能晚于phase deadline，但不能扩大后续555/600预算。

如果phase返回未证实进程组消失，或者phase调用异常后无法确定source已静止，wrapper只保留已有work占位/原件及明确失败摘要，跳过读取/打包仍可能被写入的task树。它不声明后台计算已关闭或资源已release。

科学子进程的T4、dtype、thread与determinism由原固定source合同控制；没有CPU fallback，没有新训练seed/epoch/step或条件性重试。

## 日志与I/O

两个child phase每路日志最多262144字节；读到超额会保留合法prefix、记overflow并杀组，不将截断日志当成功。prepare日志以原字节base64放入execution.json；科学stdout/stderr保持原14个provenance路径中的两个log文件。

外层wrapper只发有限JSON摘要/失败trace，每个实际emit须小于262144字节；stdout最终写后仍需600秒内且exit0。Python/provider启动失败属于外部观察，不以本候选承诺覆盖其任意日志。

镜像按源hash读取、复制读取、temporary写入、temporary复核、最终private/work复核分别计逻辑bytes和copy/unchanged次数。这些是已到达、完成的操作计数，既不是OS物理I/O，也不能重建失败syscall中未确认的部分写入；保留错误而不把未知量填0。原冻结writer和science自己的I/O另行存在，不从镜像计数推总吞吐。

## 容量公式

令B=536870912（512MiB）为**provider收集总cap**，包括30个载体、stdout/stderr和预留metadata。K=23068671为最大的单件cap（严格小于22MiB）。

在生产默认预算、单一串行publisher、没有未清理temp累积的条件下，额外传输层的保守**普通文件逻辑payload**包络是：

  private exports B + work mirrors B + private temporary K + mirror temporary K
  =2B+2K=1119879166字节。

这不是实际物理allocation证明：block rounding、目录/inode/文件系统metadata、journal、provider runtime及quota仍在其外。若清理失败，镜像阻止后续创建新temporary并保留失败。

全任务逻辑payload还须加S_peak（task树中的17输入、科学产物、py_compile缓存、execution/logs等的峰值）以及work原始bundle/prepare日志等bootstrap文件。17个准备输入合计1375667字节；不能从512MiB收集cap推出S_peak≤512MiB，也不能根据新小fixture推完整科学输出一定能fit。

当前disk_usage检查只给现时文件系统free的必要条件，不是配额可用证明、空间预约或并发用户不耗尽容量的承诺。实际provider磁盘准入必须另行确定；源/输出容量不足或copy失败均非零，保留原失败。候选只记录phase边界task文件大小，不声称观测到每个瞬时source存储峰值。

## 数值审计与收尾

新数值auditor由runtime_compute在独立文件接合core/primary95/finite131/full167范围。三锚和新wrapper source必须从真实执行/terminal/provider manifest的原字节获得，不能为了通过旧auditor而合成旧schema或6b09身份。

core仅保留reported JSON；primary只验对应选择/heldout/trace，finite再加36个NPZ，full仍需167原文件。未收到的weights/witnesses只可核原manifest metadata，不能声称字节已验，更不执行pickle或模型。

顺序仍为同一job正常status填CAS→真实三锚→字节reader→对应独立数值审计或准确失败/缺失记录→正常router collect及其release。此候选没有collect/release API，也不声称旧19个数据载体已经恢复。

## 后续窄工程门

只需覆盖新增边界：真实work30占位先于模拟prepare；更新copy一次且无hardlink/owned改写；短写或校验失败保留旧slot并非零；mirror failure不能被private成功掩盖；deadline/log overflow/process-group残留拒绝；未知source存活时不archive。

这些均用小合成文件/短stub进程。不得调用原prepare下载、科学runner、Torch、provider、模型或完整18格。具体源码和资源先由root审阅后冻结，当前没有执行该门。
