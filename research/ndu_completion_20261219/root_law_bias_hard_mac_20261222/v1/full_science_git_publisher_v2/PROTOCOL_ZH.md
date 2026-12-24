# S3 完整负结果的有界 Git 发布与独立远端回读

## 1. 本候选闭合的工作

本目录只含源码与已经保存的事实投影。作者没有运行 Git 命令、重算模型、梯度、LP 或任何科学资格；AST/字节封存不等于发布程序已运行。根代理分别拥有发布阶段和远端回读阶段的唯一实际派发权。两阶段共用冻结源码，使用不同的全新私有目录。

固定输入是现成 S3 公开投影：3,489 件、676,920,856 字节，其中 3,407 个分片合成 669,748,600 字节的完整归档。归档 SHA256 为 de5a596a32395f34f2d641be842db3d537771348df1e5499db61677305d853d1。原归档实际 H 为 1a2a5fedc76-d253-179e1，actual 0、完整持久终态与双 EOF；264 个归档成员已由原字节任务逐成员与原件比较。当前两程序重新验证传输身份，不运行原数组里的算法。

固定公开目标前缀见 CONFIG.json 的 prefix。该前缀必须在根实际指定的旧 HEAD 完全不存在。现成分组共 16 组：前两组计划 396/166 行，后 14 组为归档分片；这些计划行数只作索引。每次新提交均再次运行真实 Git numstat，并要求增删行总数严格小于 500；逐组和总 diff 还须恰为预定普通文件新增。

三 seed 的原科学接受均为 false。六次已完成端点共同失败的是期望路径 MAC 不增和平均 pixel error 不增两门。完整文件、负行、成本、原门和阈值均保留；本发布程序不重新作候选选择，也不把成功传输改写为科学成功。

## 2. 根必须明确绑定的动态输入

发布阶段必须给出正常远端分支当前完整 40 位 HEAD；占位符、凭记忆的旧 HEAD 或移动分支简称都不能替代该值。程序首先从固定 HTTPS remote 的正常分支读取实际 ref，再 fetch 同一 ref 并与该 HEAD 比较。根在此窗口暂停该分支的其他写操作，其他研究工作可以继续。

远端回读阶段必须给出发布阶段实际最终 tip 和实际 RESULT.json 的完整 SHA256。它核验成功发布结果、16 个提交的连接、相同冻结源码身份和公开前缀，然后使用另一全新目录从正常远端重新获取。没有成功发布实际 H、完整发布结果和真实结果 SHA 时，不得填入假值继续。

REQUEST_TEMPLATES.json 只是一对待根填入真实 SHA/HEAD 的请求模板。根先审阅并发布本源码，完整回读后才派发。运行时要求 Python 3.14、Linux、-I -S -B，拒绝 -O；要求 Git 至少 2.45.0，实际版本写入结果。程序结果还必须与外层实际 H request/start/status/read 共同使用；程序不会自行制造外层 actual 0 或 EOF。写完 RESULT 后与刷新 stdout 后分别再次作完整时间/磁盘/目录检查；若此时超限，保留既有结果但实际进程非零退出，不能单取 RESULT 中的 complete 当作完成。

## 3. 发布器的具体作用

1. 完整读取固定计划、公开清单、分片清单和 82 个非分片的既有 Git blob 身份。
2. 精确检查公开目录只有 3,489 个预期普通文件；要求单硬链接普通文件，拒绝符号链接、未知文件、路径跳转。完整读取每件内容，同时核验 SHA256、Git blob，并按顺序流式重组整档 SHA256。
3. 新建私有裸仓库与独立 index；正常 remote 获取所绑定的旧 HEAD。原作者姓名/邮箱只从根已保存且有完整 SHA 的私有旧发布参考读取，不写入公开配置或工具输出。
4. 通过一次 hash-object --stdin-paths --no-filters 批量写入完整原字节对象；返回的每个 blob 必须与独立内容计算相同。旧树通过 read-tree 保留，逐组写新树、单父提交，并执行真实 raw diff 和 numstat 门。
5. 推送前再次完整核原输入和整档，核冻结源码，保存 create-only PUSH_RESERVATION.json。只有一次普通非强制 push；没有自动 fetch/rebase/retry 或失败后的远端回滚。
6. 成功 push 后核实际 hook 记录与实际正常 remote tip，第三次完整核源和整档，并保留全部提交、命令与费用记录。

这里不用一次 ls-remote 的结果冒充推送期间的精确旧值。程序安装唯一且逐字节绑定的自有 pre-push hook；它消费这次 Git 握手实际提供的 remote old object，要求恰等于根绑定的旧 HEAD，且只含一个预定分支、一个预定新 tip。hook 未通过便拒绝推送，并在通过前持久保存协商记录。正常 Git update 请求携带 old/new/ref；接收端的 ref 更新仍检查该 old 值。既保留精确旧值条件，也保留普通 fast-forward 限制。

若 push 已开始但未取得正常完成与后续实际 tip，RESULT 保留 remote_effect_unknown；根不得用新 key 重放、强推或猜测成功。若已观测 push 成功但后续源闭合失败，保留已确认远端效果及失败，不能把该次当完整发布通过。

## 4. 独立远端回读器

远端验证使用全新裸仓库，从未导入发布器的对象目录、pack、index、hardlink 或 alternates。首次获取正常分支的 17 层提交，用来绑定实际 tip、16 个提交链和总新增 diff；ls-tree 返回的 3,489 个路径与 blob 必须全部吻合。

随后通过正常 HTTPS remote 的 Git fetch --stdin 一次批量请求全部目标 blob OID。该接口与 Git 自身 promisor bulk-fetch 方式一致；它不会从公开原件写入对象。如果远端不支持，任务保留实际失败，不回退到本地对象或其他来源。

目标对象下载后移除自有仓库的 promisor/partial-clone 配置，并在 cat-file 这一步关闭 system/global Git 配置，确认无残余 promisor 或 alternates。因此内容阶段缺对象会直接失败，不能隐式补取或借用外部对象库。认证配置只在实际网络步骤使用，原用户配置文件不被修改。

一次 cat-file --batch 把有界完整二进制输出写到自有 spool 文件。Python 逐件检查 header、精确长度、内容与原件的字节相等、SHA256 和 Git blob，要求完整 EOF。分片按 0..3406 顺序流式重组整档；不再生成第二份重组大文件，也不执行归档中的模型或 NPZ 算法。

最后再次完整核源，读取正常远端分支，要求首、末和 fetch tip 全等，并再次核源码冻结。READBACK_FILES.jsonl 保存全部 3,489 项。整档 SHA 与原已逐成员核过的归档一致，建立传输到原264成员的完整字节对应；本阶段没有重新解压逐成员评价科学内容。

## 5. 明确资源边界

| 项目 | 发布 | 独立回读 |
|---|---:|---:|
| 外层 H 最大时间 | 5,400 秒 | 5,400 秒 |
| 内部合作截止 | 5,100 秒 | 5,100 秒 |
| 外层 MemoryMax / CPUQuota | 2 GiB / 100% | 2 GiB / 100% |
| 单文件 RLIMIT_FSIZE | 2 GiB | 2 GiB |
| 新自有目录逻辑字节最终上限 | 3 GiB | 3 GiB |
| 新自有文件数上限 | 20,000 | 20,000 |
| 启动前可用磁盘至少 | 12 GiB | 8 GiB |
| 持续观测保留可用磁盘至少 | 4 GiB | 4 GiB |

时间是最大有界执行预算，不是要求等待满额。源码不以延长空转换取“持续工作”。网络不保证在该时间内完成；达到边界就保留不完整状态，不扩大上限或重放。

Git 使用单 pack 线程、关闭 delta window、有限压缩和自有 TMPDIR。发布不另建 677 MB 工作树；回读主要新增约 677 MB 的远端对象与约 677 MB 的 spool。裸仓库树/index、传输临时文件和记录均计入目录观测；异常大仓库或网络行为仍会触及实际门并失败。

目录计数和磁盘余量是约每 5 秒的观测门，不是内核目录配额；单文件 RLIMIT 也不是总目录硬配额。外层 H 的内存、CPU 和时间实际约束须由根请求/终态证明。Git 子进程各有独立 session/process group；保留 leader 未回收身份后才能发送 TERM/KILL。发现尚存的同 group/session 后代即失败并清理该自有 group，不清理未知目录或其他任务。

父进程 CPU、reaped children 的 user/system CPU、全阶段 wall、命令实际退出与原始流大小分列。logical_IO 只覆盖明确执行的 Python 读取与命令流字节，不冒充 Git 内部全部文件 IO、网络线上字节、单次推理成本或硬件 MAC。外层 H 费用另由根保存。全部原科学费用保持原范围，绝不与本传输费用混成推理收益。

## 6. 输出与后续交付

所有写操作只进入两个预定新 owned root。输出目录或固定文件已存在即停；不存在续跑分支。失败的 request、stdout、stderr、已造提交或 spool 均保留。私有原始 Git stderr、认证环境、作者参考全文和源外完整控制 envelope 不直接发布。

发布成功仍只表示该阶段已完成；必须有另一实际 H 的完整远端读回成功，才能声称这 3,489 件和完整归档已正常远端核验。根可公开脱敏结果摘要、完整成员核对或其字节包；本候选不替根执行第二次 Git 发布。

## 7. Primary source 依据

- [Git 2.45 githooks：pre-push](https://git-scm.com/docs/githooks/2.45.0)：实际输入的 local/remote ref 与对象字段，以及 hook 拒绝作用。
- [Git v2.45.0 pack protocol](https://github.com/git/git/blob/v2.45.0/Documentation/gitprotocol-pack.txt)：正常 update 请求包含旧对象、新对象及 ref。
- [Git v2.45.0 promisor-remote.c](https://github.com/git/git/blob/v2.45.0/promisor-remote.c)：批量精确对象请求、filter 与 --stdin 的现成实现。
- [Git v2.45.0 receive-pack](https://github.com/git/git/blob/v2.45.0/builtin/receive-pack.c)：ref transaction 更新使用请求的 old/new 对象值。
- [Git v2.45.0 cat-file 文档](https://github.com/git/git/blob/v2.45.0/Documentation/git-cat-file.txt)：batch 原始内容和缺对象输出格式。
- [Git 2.45 fetch 文档](https://git-scm.com/docs/git-fetch/2.45.0)：正常 ref、shallow/filter 和 stdin 请求合同。

以上是接口依据；实际 Git 二进制、外层 H 和远端行为仍由真实执行记录核实，不以文档存在替代实际通过。
