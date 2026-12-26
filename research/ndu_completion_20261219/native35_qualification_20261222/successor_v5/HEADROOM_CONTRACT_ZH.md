# Native35：剩余增长量与可用空间余量后继（仅源码）

## 唯一政策变化

旧 unit29_v4 在固定 `free >= 12 GiB` 准入处实际失败，未进入安装或 Cargo。该失败保留；新代码不将它改成通过。Root 已批准将固定自由空间准入改成显式增量合同：

- L = 12 × 1024³ B，仍是 warm v6 与整个 Native35 根两者 regular-size-by-path 之和上限。
- A 只能来自本次新 H 内新建 meter 的最近一次完整、strict、21 根扫描；不得读取历史 A 来准入。
- G = L − A，必须非负；随后重新读取同一 filesystem 对当前用户可用的 F = statvfs.f_bavail × statvfs.f_frsize。
- 只有 F ≥ G + 2 × 1024³ B 时才允许现有单文件安装与原 Cargo。
- aggregate 20 GiB、active 12 GiB、old assets 2 GiB、8 GiB 内存、CPU 200、H/work/final/compile/test/读写/输出全部原数值帽保持。

Root 给出的瞬时示例 A=8,619,037,284 B、F=11,029,475,328 B 只用于解释：G=4,265,864,604 B，所需 F=6,413,348,252 B，差额=4,616,127,076 B。候选没有硬编码这些 A/F，也不能以它们代替下一 H 的实际准入。

## 新执行位置与完整旧前态

新 source_v5、unit29_v5、cli6_v5、transport_v5 都在 /home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1 下。旧 source_v1…v4、unit29_v3/v4、原 v16 Owner 文件不覆盖。

运行仍只使用 v3 实际完整安装后 SOURCE_TREE：10,494 文件 / 110,737,394 B。原四 artifact backup 位于 unit29_v3/old_artifact_backup，继续逐字 pin 与 metadata 前后核验。唯一 workspace 更改仍是此前已冻的 continuation loop fixture 三处 usize::from 修正：一个文件 +39 B，结果预期 10,494 / 110,737,433；不重放 65 目标安装、不重做 cache isolation。

v3 原件正常 ref 是 473117042f7714a3ec3c5881323f97d6ce57a835：
RESULT 1,299,038 B / 7cb64657a23f91ed972d8d90987e0510084a275d2cf38f8bb4f168b9f9d53f80；
SOURCE_TREE 1,788,354 B / 37d0a16d92bdd721b94019d41443c37407d188c51b548f34c37c5320493a951f。

Root 已实际核收 v4 RESULT 1,255,569 B / 6546f8005ac50bb78228d63d3300a992617c51b52dd6032e7050e3fb581e45e4，0 Owner / 0 workspace 写、0 Cargo。这里标明事实由 Root 提供；本差分包不冒称重新全文读取了该原件，也不将其装成运行成功父。旧失败目录仍在 Native35 活动根的完整计量中，新输出 create-only。

## 1 秒采样与原 Owner

新增的 owned_command.py 是原 6b52886a069e834bb7a76ec6302da90ab971b423 的独立字节后继。原件 10,535 B / 3c367989a3344b7870ff00065ca9ae222977f16e5e3ffac1fce3787bf2302c1e 不改。不得再称“Owner 字节不变”。

只增加可选 meter.check_free 回调，在原 try 内、Popen 前强制一次、原 selector 轮询处按到期采样、成功收尾前强制一次。任意异常或观察 F<2 GiB 都进入原 except/finally。原一次 Popen、killpg、drain、wait、waitpid/ECHILD、group absence、双 EOF、流上限、fsync 与 receipt 保存代码按字节保留。未启动子进程时 group_absent=false 的原记录不改。

原完整磁盘扫描仍从上一次完整扫描完成时刻起间隔 10 秒。新的 cheap-free 检查独立以最近一次成功 free 样本完成时刻为基准，到期间隔 1,000,000,000 ns。meter 的 retained/active 扫描每个目录/文件节点都调用此检查；旧 assets walker 由小型子类在原 open_dir/lstat 前调用相同检查，原遍历、错误传播与 fd 收尾仍委托原 CargoDisk。重复调用未到期就不发 statvfs。无后台线程、无新进程 Owner。

每次样本保存实际开始/结束时刻、bavail、frsize、F、接受/错误，整体记录最大观察间隔、最小 F、尝试/返回次数、累计耗时和首错。最多 4,096 次实际 free 样本、4,096 statvfs、8,192 lstat，均为只读 metadata；不增加文件 payload 读写帽。样本失败后保持首错，后续调用拒绝，不把失败读数当“空间足够”。

active 两根的实际目录/文件 st_dev 必须与 free 取样根相同。根 dev/inode/mode/uid/gid 前后固定；不会将其它 filesystem 的空闲空间计入本合同。

1 秒是名义到期周期，无法保证操作系统阻塞的同步 syscall 期间严格每秒返回，不能声称硬反应时限。2 GiB 是明确有限余量，不是对其它 writer、文件系统 metadata/分配粒度/延迟记账的证明，也不是独占空间保证。全根 size 扫描仍 sampled/non-atomic；本合同不能证明“全机无写者”。失败编译净增或几次已见峰值不用于证明未来峰值。

## 原测试与预算接线

unit29 仍一条原 locked/offline/default-feature ci-test Cargo -j1 + 八条原 list/run，共九个 Owner 调用、29 个精确测试。CLI6 仍需同本新 freeze 的 unit29 实际成功父，单独四个 Owner 调用、六个原真实 AppServer 测试；CLI 0.159.2 --version 通过不等于六项通过。原35 test table、installer、process observer、Cargo argv、test argv、最终 source/cache/compiler/tree/IO 核对和收尾均未改。

run_native35.py 将新的 owned_command.py 纳入本地 freeze，并明确核 worker_checks.run is loaded["owned_command"].run。旧 Owner 全字节仍作为历史 external 原件首末读取，不能因新 hook 将旧来源删除。新 runtime payload 由八项增为九项；减少一次旧 Owner bootstrap、增加一次新 Owner bootstrap，初始 bootstrap 读取次数保持不变，2 MiB/32 次帽保持。新增 source 字节与有限 metadata 仍计入原总帽，不获得例外。

所有正常与失败输出继续走原完整 JSON/raw-byte snapshot、original receipt 字节一致、8 MiB metadata、1 GiB output、256 output files。采样摘要为固定字段而非累计全部 4,096 行；低空间不能保证报告一定能写成，任何写失败仍保留原实际错误，不补成功 receipt。

## 当前交付状态

本包只含三个完整新 Python、精确 parent patch、静态逐字核对与本合同。没有运行 Python、AST、Cargo、模型、测试或 H，没有宿主/安装/ref 写入。新的实际成功槽保持空。Root 可先独立全文审阅核心，再以完整 source freeze/map/AUTH/request 新路径发布、物化并决定一次实际运行；不能直接把这份 core index 当已派发或已验收。

静态核对确认：24 hunks，总 +154 / −20；原 Owner close-chain 原字；原 main 十二个支持函数、完整 Cargo/test/finalization/external 段原字。新磁盘准入与采样尚无实际运行结论。
