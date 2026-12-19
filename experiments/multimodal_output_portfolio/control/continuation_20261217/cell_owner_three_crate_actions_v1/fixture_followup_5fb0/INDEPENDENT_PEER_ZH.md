# 5fb fixture 修复后 whole Neuron / NDU / Agentd 工程门：独立窄审

结论：最终候选在本次精确增量范围内未发现静态阻断，可交 ROOT 决定正常单次新 push。此结论不是编译、测试或后处理通过。
固定产品 source 为 5fb0eb7c9f749048d5fdaf6ed03cc10f92b88a7d，tree 为 0af932e739cd61cafaea22cda4b12e3adf6170a2；base 保持 856d7e28dbc5bc5a542535f05688f4f2808e360e。

## 1. 最终身份与实际审阅范围

本次正常 Git 原字取回并重算身份：helper eb24458dcf0294a1dd6cc4a03fc0eaf4efc1669e，workflow 1e955c0b963ee31d23d7c204bf4c717f09336e2a，RUN ebe5295fde89f14cbc68008c9aa4453a51328d65。
最终协议 237394afcf3e3339da6c3a58941c02d9c9bf3f92 的 87 行全文、完整差分 5e26d319b69f6409ef1dc9971df15064dade3894 已读；旧协议、中间修辞稿均不混为最终身份。
对已审 e11d72d / b62250a / 38373aa / ef274f5 的精确替换独立正反重放：helper 5 处、workflow 2 处、RUN 13 个顶层字段、协议 15 处加末节，均逐字恢复原件。
helper 从首个 def need 起的全部字节保持不变；16 个定义包括嵌套函数。新首部、完整 workflow、新叶实际正文及必需叶/JUnit、source/base、NUL 差异、归档与最终通过谓词上下文另行实读。
完整树证明 2bfc6c660b699bbef78fc7ec2320ac1079a842b4 属作者正常 Git 身份证据；本轮没有重复读取全部 268 个目录 JSON，不将路径广度说成全仓语义审计。

## 2. 两份真实 fixture 与新增叶

275 路径集合完整保留，其中 273 份 tuple 逐字段相同；仅 shared_terminal_runtime_test_support.rs 与 shared_terminal_runtime_tests.rs 更新为 4ca48c359de539063afced4416202e8e91eb834e / 951733238cbbe569379f747c7411dd726099bfd9。
这两源已由本人此前全文独审，peer 为 4bce4c18376a76c573a10ae5015ae71997e231e4：生产改动为零，正常注册独立 source owner/workspace 后再打开其 Memory。
新增 native_source_memory_preserves_a_complete_reloadable_fleet 本次再次核正文及实际测试源针：真实 FleetRegistry::open_existing/load，完整 snapshot 相等、两 owner、Memory 所属目录、source Stopped/consumer Running 和工作区隔离均有断言。
原 41 叶逐字保留，总数 42；helper 的 classname 加唯一末级名字匹配保持原逻辑，新增名字只出现一次且指向实际 Agentd 测试源。
三个完整 crate 的 test 命令、旧 retry/profile、CLI 构建和新旧测试均不裁剪。whole_testcase_count 仍为 null，不预填旧 814 或任何新结果。

## 3. 身份、预算与收件边界

独立 JSON 核对：275 份共 6,053,507 B；初始加六份相同快照为 42,374,549 B。原 320 路径、单件 8 MiB、快照 64 MiB、JUnit 验收 8 MiB保持；旧 16 MiB 接收器明确不适用。
64 个变化 Rust 的 46 实际/18 归档集合及各归档身份原样；新 1687 路径集合包含旧 715 路径。运行仍须真实 NUL diff、归档 mode/blob 与未物化检查，不依赖静态摘要代替。
source/base 距离 61 与原 fetch-depth 64 相容；运行另验 merge-base ancestry 和 rev-list count。该结论不保证未来 checkout 网络成功。
90 分钟 job、79 分钟 step、4500 秒共同窗口、1800/1800/600/120 四命令、90 秒最终捕获与 2 秒清组全部保持；没有新增物理内存或 aggregate CPU 保证。
完整失败 XML 保留可能超过其 8 MiB验收门，aggregate artifact 硬上限仍为 null；实际 ZIP 后续须单独按完整 metadata 冻结接收界，不能省略失败原件。
postprocessed_content_tested 仍为 false；fix/fmt 后像不能继承测试前源的通过。新事件沿同 workflow/RUN 路径触发，attempt=1，不改旧失败事件。

## 4. 独立检查与结论限制

独立纯文本/JSON记录 b9eabf3f5966471facf0f71962b6d44dbc8e8ff6 包含 97 项通过核对及一次已保留的 reviewer 计数失败：初次只数顶层 def 得 5，修正为包括 11 个嵌套 def 的 16；候选源码未因此修改或执行。
本轮没有 AST、Python import、编译、Rust 测试、fix、fmt、H 调用或 ref 变更；旧实际 26 个 fixture 失败及原 test_source_unchanged=false 未被回写。
可以继续 ROOT 的正常单次工程事件；真实通过、全原件收件和任何后像采用仍待各自实际结果。
