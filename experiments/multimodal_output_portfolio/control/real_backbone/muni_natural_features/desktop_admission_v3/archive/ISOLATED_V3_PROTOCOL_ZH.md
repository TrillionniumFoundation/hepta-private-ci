# Natural36 原始数组独立 Git 传输 v3

## 目标与已知状态

这是同一科学作业 `1a286f5a904-774e-3f92` 的十一件原始文件归档。
固定总字节数为 5,469,231；文件名、长度、SHA256 与 Git blob ID 全部逐项固定。
不再次运行 Natural36、模型、编码器、随机数、训练或指标计算。

旧 v1 在 write-tree 超时，v2 及旧候选 `cc721153114aed5a126b0c725157244695b2b54c`
的后续普通 push 均未得到成功证据。旧部分克隆和旧研究分支父提交保留。
v3 是不同传输机制：新建独立 bare SHA-1 仓库，只构造上述十一 blob、一个根 tree、
一个没有父提交的 commit；对该图完整性做本地检查后，单次普通 push 到本任务专属临时 ref。
源文件目前仅已冻结和静态检查；本文件不记作执行成功。

## 不变的字节与独立对象图

输入根为：
`/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/science`。

每个目录组成部分以 O_DIRECTORY / O_NOFOLLOW 打开，每个文件以相同目录 fd 和
O_NOFOLLOW 打开；要求为单链接普通文件，长度与内容摘要一致，读取前后身份与元数据不变。
每件独立匹配预先固定的内容，故不依赖跨文件原子快照。

Git `hash-object -w --stdin` 将内存中已验证的原始字节写入新对象库。
不传 --path；Git 官方说明这种 stdin 用法保持原始内容，不应用属性转换。
用 `mktree -z` 检查所有对象存在，然后比较完整 `ls-tree -z`；
`cat-file --batch-check` 再逐项核实对象类型和原始长度。
`commit-tree` 不传 parent，并读回 header 确认没有 parent 行。
这个待传图只有十一 blob、一个 tree、一个 commit，不需要旧研究树或其历史。
不执行 clone、fetch、checkout、read-tree、LFS、模型下载或旧 push。

## 有限副作用与原资源上限

仅新建：
`/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/artifact_archive_isolated_v3`。

该目录已存在便失败；任何旧目录或原始科学文件都不删除或改写。
唯一远端写入目标是：

`refs/heads/artifacts/ndu-natural36-originals-20261218-v3`。

推送前要求这个完整 ref 不存在；候选是无父 commit，因此普通 push 也不能快进覆盖
不同的既有 commit。源不含 --force、+refspec、mirror、通配 ref 或 branch 删除。
推送只调用一次，随后仅 ls-remote 读取同一 ref；返回码和读回 commit 必须都正确。
普通账户凭据、TLS、Git 配置、服务器接收规则保持由既有正常环境处理。
继承到会改对象库、索引或命名空间的特定 Git 环境覆盖时直接失败，不修改其配置。

执行仍为 desktop 正常 H job：150 秒外层，MemoryMax 1 GiB，
CPUQuota 100%，nice 15；源读取自身 cgroup v2 实际限制并要求不弱于这些值。
每条 Git 命令最多 60 秒；内部调度截止缩短为 120 秒并预留每次清理 2 秒。
这不是“120 秒内最终持久化”的硬实时证明，外层原 150 秒才是任务期限。
源进一步把单文件 RLIMIT_FSIZE 收紧到至多 8 MiB，关闭 core dump；
没有放宽既有更小的文件限制。Git stdout+stderr 的 256 KiB 限制是命令完成后的
观测验收，communicate 期间内存仍由原 1 GiB cgroup 上限控制。

每个成功的 Git 命令返回后都用 killpg(pgid, 0) 观察该进程组是否已消失。
发现残留、异常或超时则在同一个 2 秒清理预算内 TERM/KILL、等待并再次核对；
组未消失不能通过成功门。记录的是各次观察时的组消失，不声称 PID 永不复用。
超时只保存每个流至多 32 KiB 的已观察 partial prefix，并明确 captured_complete=false；
不把 partial 日志记作全量日志。原 H job 权威终态仍须另行读取。
150 秒外层与 Linux cgroup 保持由正常 H 管理，源不改宿主 profile。

新 RUN 的 -c 引导代码先检查 stdin 的完整长度与 SHA256，然后 compile 同一字节串。
此绑定与最终 source blob 一致后才执行；不是在运行后声称“审核过类似源”。
本地 executor 当前不可用，未声称已通过本地 AST、Python 执行或 just fmt。

## 成功、未知状态与后续接入

验收要同时具备原 H job 权威 exit 0、无超时、receipt.complete、
5,469,231 原字节与十一固定成员、各命令组的消失记录，以及临时 ref 的远端 commit/tree 读回一致。
remote commit 必须无父，tree 必须恰为这十一普通文件，blob ID 和 size 全相符。
只看到启动回执、push 意图、候选 commit，或没有收到返回，都不能记成功。

若 push 后失联，先只读核对原 job、candidate.json 和同一个临时 ref；
不能换 key 重放，不能再推旧 cc721 候选，不能重新跑科学作业。
失败记录保留 push_may_have_occurred 的保守状态，未确认副作用时不删除该 ref。

远端归档成功之后，root 独占研究分支写入权：对当前研究 head 做正常 CAS 提交，
将十一原 blob 接到既定 desktop_science_20261217_v1 目录。
已经发表的五件必须保持相同 blob，补齐其余六件；不把无父 archive commit 合并为研究历史。
然后再次读回研究分支中的十一对象，确认都由研究提交可达。
只有这一步成功且临时 ref 仍指向本次记录的 archive commit，root 才可删除自己创建的该 ref。
若归属或当前值变化就保留并记录，不能碰别人的分支。
源脚本本身不删除 ref、不更新研究分支，也不声称完成了原始 NPZ 的指标复算。

## 依据

- 原 science manifest：blob `b47526826e25e68866a5b747c8be127f6a8199e1`。
- 原十一件 Git ID 读回：blob `9f44fe8aa7d0bce5952831e95df72dc0621364c2`，
  内含原 push_intent.json 的完整 2,600 字节与 SHA256。
- 旧机制源码：`ed22faba8e7f91b98552ddcc448935018baf28e2`。
- Git 官方 [hash-object](https://git-scm.com/docs/git-hash-object)、
  [mktree](https://git-scm.com/docs/git-mktree)、
  [commit-tree](https://git-scm.com/docs/git-commit-tree)、
  [push](https://git-scm.com/docs/git-push)。文档语义用于选择独立对象图，
  不据此推断本主机网络耗时或实际归档成功。
