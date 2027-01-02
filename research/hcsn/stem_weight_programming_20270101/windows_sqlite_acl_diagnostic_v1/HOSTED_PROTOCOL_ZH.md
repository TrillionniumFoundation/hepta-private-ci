# Windows descendant ACL 单次托管入口

## 冻结范围

这是 703718b8808df99c9e36f888d806ea12d1e6aa20 聚合源码上的候选入口，尚未触发或执行。
原 PROTOCOL_ZH.md 保留独立诊断阶段的历史冻结语境；本文件只增加托管入口、完整直接入口锁和日志执行判定。
原测试、Python 观察器、PowerShell runner、12 行 Rust 拒绝诊断均复用已经审阅的字节。
不声称旧失败的根因已经确定，也不将其他 Linux/原生测试结果借给本诊断。

继承 703718b 的所有其他路径；不覆盖并行 main。
map 从 b608a1f99ea04ede76be4c75172ca8d8f20998de 派生，仅改三个值：
security blob 到 f09a888ccbee2db48a75606dda4e1f4b254576c5；
observedAtHead 绑定真实祖先 9c6534fce56ebf4b1d72be8b4075eaf404dc554b；
其 tree 为 7ed3980ec9308be3b648e5ad313d68398cc0fe94。
84 条 sourceObjects、路径集合、sourceBase、exact_blob 保留。
其中 build.rs 仍为 63ac0a85988b72f34306eb5b92348e781801d2e3，不退回旧 a041。

## 唯一可执行事件

workflow 为 .github/workflows/windows-sqlite-acl-diagnostic.yml。
仅接收 pull_request synchronize：
PR 8950，before=23cdc787b1e17e3c3566d6f343c2692159392406，
same-repository，run_attempt=1。
没有 workflow_dispatch、schedule、push、reopened 或自动重试。
根代理负责审核、唯一正常 CAS；创建这些 Git 对象本身不触发执行。
如果 GitHub 因 mergeability 或其他条件没有调度，记录为未执行，不是用例失败。

SOURCE_SHA 来自真实 PR head，检出该 head；merge SHA 只记录，不借给源码身份。
检出前固定 core.autocrlf=false、core.eol=lf、core.longpaths=true。
SOURCE_LOCK 包含新 workflow、日志判定器、原两脚本、原 probe Native 绑定、
setup-bazel-ci/setup-ci 及其三个本地 PowerShell 入口，连同原测试/构建直接输入。
锁自身由外部 ExpectedHead 中的 Git blob 约束，逐项 SHA/bytes/Git blob 精确比对。
这不是完整第三方工具链逐字节重现声明，也不是所有 Rust 依赖已资格的声明。

原 setup-bazel-ci action 提供 Dev Drive、固定 Bazelisk 1.28.1、MSVC 环境与路径设置。
观察器实际要求 Windows Python 3.12；runner 核实际 Bazel 9.2.0 输出。
本地 action 与外部 action 均固定 Git commit；实际 Python patch、工具路径/摘要保留。
action 建立的第一处临时根不是实验根；runner 再调用同一原 setup 创建本次独占根。
initial、唯一原测试、final 使用同一实验根；不更改原 setup 或已存在目录 ACL。
构建/准备失败同样保留原 job log、事件和所有已产生输出；不自动再试。

## 原测试确实执行的判定

原 target 和 exact name 保持 PROTOCOL_ZH.md 所列字节。
runner.test_command_attempted 只证明尝试调用 Bazel。
新的 read_windows_sqlite_test_evidence.py 是只读日志判定器，不启动任何测试。
它先校验外部 head、真实 clean checkout、自身源字节和 RUN.json 的 source identity。
它要求原回执恰好一次 test 命令且包含冻结 target/name/exact/cache/retry/sharding 参数。
对原 test.stdout 与 test.stderr 分别保存字节数/SHA，并给匹配行保留 stream/line。
64 MiB 是单流读取上界；超过上界拒绝判定，保留原文件，不截断为通过。

execution_observed 要求恰好一个 running 1 test 和一个指定名字的 libtest 开始行。
completion_observed 另要求唯一结果摘要：passed+failed=1、ignored=measured=0，状态一致。
只有上述证据及原命令/RUN exit=0、INPUTS 前后相同同时成立，才记录 isolated_test_pass_recorded。
未匹配、重复、零测试、初始观察失败、编译失败或中断均不能记为该测试通过。
没有完成标记时只表示日志未证明完成，不能反推过程中没有执行任何指令。
失败用例的开始/完成证据仍保存在 TEST_EXECUTION.json；非零退出与原日志保留。
ANSI 显示转义只在匹配副本中剥离，原两流不重写。

workflow always 上传事件回执和整个独占输出。
如果准备步骤尚未进入 runner，可能没有 RUN.json；必须以实际 step metadata 说明边界。
如果 runner 已启动且 initial 失败，保留 initial、setup、原 stderr、RUN 及可取得后验。
日志判定器失败不能把产品失败变绿；产品失败也不能被一个解析成功的步骤遮盖。

## 解释边界

一次孤立原测试通过，只说明此次未复现；不能关闭原并发/共享 TEMP 污染假说。
只有实际 offending SID 与同根前后 ACL/身份记录支持时，才提出新的进程级 TEMP 隔离。
端点快照不能排除短暂改写，也不能独立确认修改进程。
本次不改权限政策、不设置既有 ACL、不移 ref、不运行设备/应用。
候选冻结时 Windows 执行数、Rust 用例执行数和新 CI 触发数均为 0。
