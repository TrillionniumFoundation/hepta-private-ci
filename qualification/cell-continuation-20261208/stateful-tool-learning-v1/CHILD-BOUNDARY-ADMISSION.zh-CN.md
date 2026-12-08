# 三进程实际边界：来源冻结与发布状态分离

child 六文件 ABI 在本地提交 `6c4dbee63537d23680f9775c0cc8895199f52a5e` 固定，五项针对性测试通过。其完整增量 bundle 为 `6dcfd905206772db734152dbcbbb6bd96a1fa4f884ce6da467a6ce28bf9cf084`（10722 bytes），已完整上传 ROG、bundle verify 成功并导入原 Git 对象库。远端分支 push 90 秒超时，第一次及后续 GitHub ref 读取仍 404，所以发布状态保留 UNKNOWN；没有重发原 push。

child 的执行正确性、源码持久固定与 GitHub ref 发布确认是三件事。父线已确认：完整源码包、执行前 source/runtime pins 和协议固定即可执行原定唯一三进程检查，无需让工程验证停在远端 ref 暂未出现。普通 feature checkpoint 后续继续发布；不得把远端状态补写成已确认。

本提交冻结 `public_child_boundary.py`，只消费 SHA 固定的原 public MANIFEST。三项入口测试已验证：manifest 改变在创建尝试/启动 child 前拒绝；同 output 已存在绝不再启动；私有原摘要或 native outer 字段出现于真实 stdin 会拒绝。测试全部没有新子进程、工具动作或模型 forward。

实际执行沿用 CHILD-ABI 事先指定的 2→20→20 公开正文、fit→continue→restore、720→24→24。每个 worker 独立 `-I -S -B` CPython，只复制六文件闭包，环境仅 LANG/LC_ALL。预期三个 worker 的当前 source 条目共 42，另外 prior 载有 0/2/20 个已允许正文副本；这不是 42 或 64 个独立环境曝光。完整 stdout、stderr、退出状态、pre-outcome stdin 和执行成本都保留。无法完整核对的 worker 结果单独记 unresolved；缺失 CPU 为 null，不以零代替。

这是已知公开固定样例的工程检查。原 SQLite 二十次调用不会重跑，不调用待定 cloud cohorts，不生成新确认样本，不授予 native 权限或 Artifact 采用。完成后还需要真实原生 ToolObservation owner / Memory / Dataset / ModelUpdate / Artifact / 下一任务普通入口连接；当前阶段不替这些剩余接缝填完成状态。
