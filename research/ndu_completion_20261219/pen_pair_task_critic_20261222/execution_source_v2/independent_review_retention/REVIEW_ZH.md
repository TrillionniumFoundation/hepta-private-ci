# PEN pair 薄 IO：产物保全 v2 独立补审

## 结论与范围

对最终索引 cd87f3e368fb92c443aeaf2ee7159ffe3fbccc1c 所限定的产物保全后继，未发现新的确定正常路径阻断。原 F1 已在源码消费链上修复：首次完整读出的 Cargo 二进制原字节保存为独立普通文件，后续 science 使用受保全副本，并同时核原产物、保存记录、manifest 和当前 metadata。本结论是静态源码审阅，不是编译、复制、测试或科学结果已经成功。

原 F1 报告 382cfa1022405872287e9a56178fe160ef2f0578 / 原审阅索引 0c89bab150d0003ad9840c3497b17859eb00be95 完整保留；不回改原 8d0d7bea 包。原包 46 对象、2,590,464 B 的完整审阅仍按其原范围引用。本补审额外核两生产源、10 份受影响元数据、两精确 patch、最终索引/MF及原 IO 三源；32 个对象 329,367 B 首末完整文本相同。

只进行了 Git 读取、文本差分重构、哈希与整数预算/字段联接；没有 Python/Rust import、编译、候选测试、模型、H、宿主或 ref 操作。未新增第三方依赖。

## 精确父子与差分

- pen_pair_build.py：旧 defbd7c58d0109bc0e45c033befa81f4a3c97fa6 → 新 6299e431890763b6325ec4945f57b4a005c5adc1，15,040 B / 1d67750a43b67979681f397d9960d8318342bba682196e045e76b266edf68349。7 hunks，+77/−7。
- run_pen_pair.py：旧 4de7c3c97eeac0b63b680d2672e0140142d6c61c → 新 b10f066e9ce231ce16cf3fbc8c711f90793e2bd5，20,453 B / efe78dddb6cd3e8aaeabe0abca442008539250cdb2f949ac6fbf8f75abe79ec4。2 hunks，+23/−3。
- 代码差分 069da8f2f5b59be928324b5ea9eb8d2ed65f6b2d：9 hunks，+100/−10，正向及反向逐字重构相同。
- 元数据差分 d30cc593486cd905a60600e0fea4c6017d8c2149：10 文件、28 hunks，+199/−53，正反精确。IO_CONTRACT 原末尾无换行，新版换行变化也保留在差分中。
- 45 个 payload 合计 2,590,077 B；其中 30 件原 blob 不变。32 native 件 2,472,522 B。原四科学核、四薄科学核、模型、菜单、split、interval exp、Owner、原始准备器和数值 Epoch 不变。128 个静态 pin/字段/预算联接检查全部相同。

## F1 的实际源码修复

### 首次读取与独立保存

pen_pair_build.py 的 retain_artifact（第24行起）只接收 inference / wire_tests 两个固定名，最多两个不重复尝试。两件合计16 MiB，先核剩余复制容量及原 Meter 剩余2 GiB目录容量，再记录 reservation。原 Cargo 文件的第一次完整读取通过既有 bio.read_file，核 canonical、普通文件、nlink1、固定大小、whole SHA及读取前后九字段 stamp。

同一份 raw 交原 pen_prepare.materialize：create-only 写入、file/parent fsync、0755、完整读回。新副本必须和原产物同 bytes/SHA，不同 dev/inode，nlink1，且 executable。原 Cargo 的路径、pin、metadata 和 compiler-artifact 记录仍保存；没有只保副本而删掉原证据。

复制失败保留 attempt、已预约字节、可得的原 pin、原 preparation writes 和 first_error。没有 unlink、overwrite、自动复制重试或重编译。若失败早于保存完成，允许只有部分副本或单个完整副本；这不会转为成功。

### 真正测试被保全的副本

compile_stage 第152行起，--list 与全部八条 wire test 都使用 execution_artifacts/wire_tests，仍要求完整八名称、8 passed、0 filtered，原四个 Owner 的闭合门不变。没有把 Cargo 成功或列出名称当作测试通过。

原产物末次全读仍在第202行起执行。retained_after（第208行起）独立全读副本，核目录身份的前六字段、固定两名、总字节帽、保存记录及原 Cargo pin。目录 mtime/ctime 可因本任务创建成员变化，未误用完整初始目录 stamp 拒绝正常创建；成功分支另外要求两次 attempt 均 complete 且没有 first_error。

### 后继 science 消费

run_pen_pair.py 第161行起从 execution_artifacts_after.inference 取唯一执行路径，要求：

1. 完整成功 build RESULT 使用同一新 SOURCE_FREEZE，原四 Owner / 八测试成功，source及清理没有错误。
2. inference 副本等于原保存记录，pin等于原 Cargo 初末 pin。
3. 两副本都存在于被 AUTH 固定的 build MANIFEST，成员 pin 与 RESULT 相同。
4. science AUTH 的 binary 路径固定为 compile_run_v1/execution_artifacts/inference，pin由 Root 在真实 build 接受后填。
5. 当前副本 metadata 等于保存 metadata；后续原 science 的完整 binary pin 首末核验继续执行。

science 因而不再依赖 Cargo target 中的二进制继续存在。原 Cargo 路径只保留为来源证据；不许可删除、修改或豁免 build 内原产物首末门。

### Manifest 和晚期失败

入口第247行起只对 execution_artifacts 目录增加两个固定成员的完整读取及 metadata join，仍拒未知名。副本纳入原96 MiB evidence总帽；manifest本身完整读回。已写 RESULT 之后如副本或 manifest 核验失败，原晚期失败处理返回非零并保留首错，不覆写 RESULT、不重跑。接收方必须同时接受 H/EOF/RESULT/MF，不能单凭早先 RESULT.passed。

## 预算独立核算

设两件正大小之和 S≤16 MiB。首次原文件完整读取复用原操作；新增的是副本立即读回、最终副本全读、manifest全读三遍：

- 新增返回 payload ≤3S≤50,331,648 B，即48 MiB。
- 原 reader 每次至多1 MiB、完整普通文件正常路径上，两件每遍最多17 payload reads +2 EOF，因此三遍≤57 read calls；短读计原200,000全局调用帽，不能援引正常57。
- 新增两次完整 Meter.sample，仍消耗原96次帽和真实工作时限。
- 写入≤16 MiB，计原1 GiB Python写账和2 GiB目录账；不是免费保全。
- chunks与join同时存在的二进制 payload粗上界32 MiB，只是该部分内存，不是完整Python/Cargo RSS界。
- 32源总长净增8,977 B，首末源全读多17,954 B。

正常 evidence 的保守上界：
34 MiB stdout +34 MiB stderr +4 MiB 已准入 receipts +32,768 B argv +6 MiB RESULT +16 MiB 副本 +65,536 B MANIFEST
=98,664,448 B；低于96 MiB帽1,998,848 B。正常23个MF成员、含MF共24文件，均低于32名门。

Python写入保守上界：
2,008,452 B workspace +128 MiB vendor payload +24 MiB checksum allowance +1 MiB config allowance +98,664,448 B evidence
=261,105,028 B，低于1 GiB，余812,636,796 B。此式有意把部分由Owner直接写出的evidence也计入，未以之扩大实际写帽。

失败 Owner receipt 可以先被原 Owner 写出、再因超过正常准入大小被拒绝。因此98,664,448 B只覆盖已准入正常输出；不是全部失败前缀的事前96 MiB硬保证。源码/文档保留这个边界。新增读取、写入、扫描都可能耗尽原时限或全局帽，不能据算术余额声称实际执行足够。

build 600/540/580秒、8 GiB/CPU200；data 120/90/110秒、256 MiB/CPU100；science 600/480/540秒、2 GiB/CPU100均未变。science48 MiB、含Owner52 MiB也未变。

## 冻结和未完成项

SOURCE_FREEZE、32项map、三AUTH模板、三request及源/core pins逐项相接。AUTH均 approved=false，source_publication及未来 build/data/science H/pins仍空；请求不能直接派发为已授权。源码版本v2保留原提案native source_v1/run_v1路径，只有create-only，没有主张其现在仍空。若已有路径，必须停在准入，不能用新logical key覆盖旧文件。

本审不证明两编译产物实际合计≤16 MiB，也不证明编译耗时、机器可用磁盘、RSS、动态库装载或科学效用改善。必须由 Root 后续一次实际 build/data/science闭合；若超帽或不改善，原失败/不利结果保留。
