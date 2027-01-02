# HIA 条件编译与精确来源闭包修复

## 源码边界

基线为 0fcb844d1ecc84c1e65a1cbf356f7e2a772c7171。最终生产与测试后像为 fdeedd1e00a88a1e1aae9b0ba10bdfa2d98d613c；后续提交只保存资格原件与日志。FINAL_SOURCE_MANIFEST.json 给出 14 路径相对基线的旧 Git blob、最终 Git blob、字节数和 SHA256。

既有 cfg 修复已在基线：helper 的编译闭包不依赖 feature；是否实际调用仍由原 feature 控制。来源校验拒绝缺失的活跃依赖，target_provenance.py 未改。本次未改变任何 HIA 算术、Pair 状态更新、模型权重、allocator、工具权限、编译器或 workflow。

### 分阶段实现

1. 5fa9677231a287a3d4c8eca0fdb1aa99d5a82db0：consumer 接受精确的新 build.rs 全文身份及新的 include/call 形状，保留原 Cargo/feature/allocator 约束。增加真实源码篡改和 symlink 拒绝。
2. b178fd490d19f5e79a05ed3474a010de582b7ed3 与 cbc0a94e61f07e8952b44ca5f5262fb2b3c1b098：固定 12 份完整源码和 30 项唯一 literal 逆操作，先核当前全文，再恢复并核历史全文。原 Gaussian、Phase、Memory 历史断言保留。逆像说明精确来源对应，不代表语义等价或已有原生执行资格。
3. d48cd2fd8882f81776483978b5e06a5a5db78ed4：Python route 的 54 项 current_sources 中，仅 consumer_manifest.py 更新为已审阅的 A 后像。旧身份、reviewed commit 与资格不迁移记录同时保留。原 Python validator、ABI gate 和 native selection 没有放宽。
4. fdeedd1e00a88a1e1aae9b0ba10bdfa2d98d613c：纳入根代理 44bb768a9ee40027647c989218c4bc32fad0b81b 的准确 BUILD 后像。只向既有 worker-host 包导出三个既有 fixture。新增一项完整 9 行逆操作，总数 31；helper 只更新完整 manifest 的固定 SHA。

Memory ABI 的来源收集先记录实际当前原文，再对历史比较使用逆像。64 个 report.inputs 含原 62 项以及新的 helper 和 JSON；它们记录当前 SHA，不把历史 SHA 写成实际输入。历史资格、native 资格和 performance 资格迁移标志均为 false。

## 实际执行和失败保留

所有命令使用固定 Git 树的文件投影，不是 Git checkout。记录中的 actual_git_head 为 null，source_commit/source_tree 标识每轮实际投影。没有伪造 HEAD。每轮输出目录 create-only，标准输出、标准错误、退出状态、来源前后快照和真实工具回执完整保留。

| 阶段 | 实际源码 | 实际结果 | 保全提交 |
| --- | --- | --- | --- |
| attempt1 | cbc0a94，964 文件 | 前三条命令在导入缺失的固定 package 时终止，尚未进入 unittest；Phase 30/30、Memory source 5/5、Memory composition 8/8 通过 | 123bbbd78f858fe68ffe6c5fc2d5a0cde8873c65 |
| attempt2 | 同一 cbc0a94，补 33 原件，共 997 文件 | Consumer 42/42；Matrix 57 项中 2 error；Gaussian 20 项中 1 error。三处均为 Python route 仍锁旧 consumer 源身份 | c396467123b111bf109374bacaa02330f144f59e |
| attempt3 | d48cd2fd，998 文件 | 仅新增两项及此前失败的 Matrix 两方法、Gaussian 一方法：2/2/1 通过，17.670345851991442 秒 | 188b88bb56091a7f3ec79028c0a8d8d701b964a6 |
| attempt4 | fdeedd1e，998 文件 | 仅新 BUILD 影响的完整 12 源逆像/拒绝与 Memory 64 实际输入回执两个既有方法：2/2 通过，0.9939941519987769 秒 | dd5ae2071d2dcdabe0153f86acc94d2e7fbf957e |

attempt3 前环境断线发生在只读目录查询，未创建测试进程。恢复后原临时目录已不存在，按 Git/cache 恢复全部 998 原件并逐项核验，确认输出目录不存在后才首次执行。没有重跑已完成的 attempt1/2，也没有把恢复过程算作测试。

四轮源码与控制文件的前后身份均相同。已通过的 42/30/5/8/55/19 方法未为修复三处错误而整组重跑。attempt4 的两项属于 BUILD 后继实际影响范围。结果按各自源码和作用域登记，不把跨版本结果拼成一次最终全仓通过。

### 完整归档

| 归档 | 字节数 | SHA256 |
| --- | ---: | --- |
| source_gate/source_gate_attempt1.tar.gz | 197412 | 958f19288513e227feee49b39d6a0590ba36514778bde498106027cb167d15f8 |
| source_gate/source_gate_attempt2.tar.gz | 204341 | 74628019335c520b661386196615ec4e78572a631f6a9886db6e2efb889bc4f7 |
| source_gate/source_gate_attempt3.tar.gz | 203694 | fbe55beb1fd19e2d7a6c8c83ed7272014052d0d1ab1b317f7f6eaa85f284718b |
| source_gate/source_gate_attempt4.tar.gz | 202645 | 11625f9e900c5a89bca15378c07fa315ea055d27ac86410ee8e6c19782cd3f93 |

归档分别含 19/13/13/9 个完整成员，逐成员与原文件相同；全部 Git 二进制读回也逐字节相同。source_gate 下另有各轮 RESULT、成员清单和执行前固定协议/runner/完整来源表。

## 原 CI 失败

run 53258592725 的 consumer-native/default 两 job 在原 57 项 validation orchestration 中各有两处真实 cfg-route error。aggregate 的 MATRIX_RESULT 为 failure。first_failure/GZIP_RECEIPT.json 固定 run/head/job、原解码文本和 gzip 的完整身份。

三份原日志使用 gzip level 9、mtime 0，无损保存；解压逐字节等于原 GitHub 工具返回。原两个 .log 的 Git blob 仍在 5fa967 祖先可达，最终树只保留 gzip，避免把负控日志文本重新当作仓库源扫描。日志没有删改或重跑。

## 未获得的资格

本轮执行的是来源、调度声明和回执身份检查。没有调用 Rust 编译器、HIA 编译器、shared library、模型前向或应用。没有复用历史 Gaussian、Memory、Pair、GPU 或性能资格。

最终组合源码仍需正常 required CI；不能根据这些定向检查声称最新 main 已通过。新 BUILD 导出尚未获得新的 Windows Bazel 执行结论，Windows SQLite DACL 的独立失败也没有被本补丁闭合。原有严格安全检查保持。
