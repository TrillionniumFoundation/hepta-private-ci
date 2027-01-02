# MCP postprocessing-only 资源与输出合同

原上限按值继承，无新测试或资源加码。

| 项目 | 上限 / 语义 |
|---|---:|
| GitHub ubuntu-24.04 单 job | 360 分钟 |
| 安装前开始的共同 work clock | 19,800 秒 |
| owner / child RLIMIT_AS | 每进程 8 GiB |
| 命令 CPU soft/hard | 有效命令秒数 / 加 5 秒 |
| FIX / FMT wall | 2,400 / 600 秒，另受共同剩余钟裁剪 |
| 原进程组 cleanup | 5 秒 |
| 失败观察 grace | 60 秒 |
| 实际 target filesystem free floor | 16 GiB，各阶段前后检查 |
| 完整 stdout/stderr 共同帽 | 192 MiB |
| 全 evidence 共同帽 | 512 MiB |
| RESULT 留存预留 | 16 MiB |
| command 数量门 | 192 |
| 新 saved TEST packet 单次完整读帽 | 2 MiB |
| archive join / 单个控制 helper / 普通 Rust 文件 | 1 MiB |
| index / 固定 build guard 读帽 | 16 MiB |
| FIX catalog / extra files | 4,096 / 128 |
| extra Rust 每 snapshot | 8 MiB |

8 GiB AS 是每进程虚拟地址上限，不是整个树 cgroup 物理内存上限。本任务没有运行 V8 的测试体，仍保原普通 clippy/formatter 的资源门；不得借用新 combined 的 4 TiB/cgroup 成功声明。若实际正常 build 不能完成，保留实际失败，不临时放宽。

## 静态调用结构

正常成功路径五 snapshots：BASE、BEFORE_FIX、AFTER_FIX、BEFORE_FMT、AFTER_FMT。每份七个 Git 命令，BASE 另有 INDEX_ROWS 一条。控制/marker 四条，原工具版本十五条，FIX catalog 一条，format-base 三条，正常阶段两条，共 61 条；如发现 extra，单次 cat-file batch 再加一条。失败时最多另取一个七命令 FAILURE_AFTER。因此结构上限 69，小于原 192。此为源码结构计数，不是实际执行次数。

原 TEST、fixture producer、Cargo metadata/binary producer 的执行数为零。冷 FIX 的内部 Cargo 编译属于正常命令，不能把外层 command 数当成其全部子进程数或 CPU 工作量。

## 输出空间

两个原参考输入合计 1,546,722 B，完整保留一次。八目标每 snapshot 109,087 B，六份最多 654,522 B。index 按真实 SHA 去重，保守六份每份 16 MiB 即 96 MiB。extra 最迟在 AFTER_FIX 或 FAILURE_AFTER 发现，最多四次额外 snapshot 的 8 MiB，共 32 MiB；固定 Git before 容器已计入共同 stdout 帽。再加 192 MiB stream、16 MiB final reserve、原参考和元数据，仍处于继承的 512 MiB 共同硬帽内。

这是固定结构预算，不保证任意 I/O/外部工具无限诊断能完整写完；原 Evidence.write 对真实可写前缀更新长度/SHA，超帽即失败，不称完整。最后 RESULT 可反映完整内存前缀但仍受共同硬帽；GitHub always upload 只收确已产生的普通文件。原 bytes/EOF/close/fsync 与 first/secondary 都保留。

跨 process-group 终止仅沿原 owner 的 leader wait、完整 outer EOF、owned group absence 语义，不扩大为任意主动逃逸 session 的证明。GitHub job 是外层 owner。无法产生 RESULT 的退出不是零启动；应保原 job logs 和已上传前缀，保持失败/未知。

## 本次作者实际

已执行一次有界保存数据接合：只完整读旧 ZIP、CRC/hash、JSON 和创建新 source/reference 文件；CPU30/35、AS512 MiB、wall45 秒。未导入/调用任何新 controller/helper，未执行 Rust、FIX、FMT、TEST、fixture、模型、H 或 CI。source AST/JSON/YAML 检查仅解析。
