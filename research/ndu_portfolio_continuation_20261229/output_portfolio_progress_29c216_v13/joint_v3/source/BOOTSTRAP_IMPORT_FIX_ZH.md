# v2：正式入口导入缓存修复

本版的唯一执行行为修订是在 COLAB_ENTRY.py 的 `import sys` 后、任何项目模块导入前设置 `sys.dont_write_bytecode = True`。官方入口并未承诺使用 Python 的 `-B`；原 v1 导入 RUN_OWNER 及 jp_role_io 时可先产生 `bootstrap_source/__pycache__/*.pyc`，随后原严格 source_snapshot 正确拒绝额外文件。本修订禁止产生这些缓存，保留完整源码命名空间、每件 SHA、原字及前后稳定性检查。没有删除缓存以伪装成功，也没有把缓存列入允许源文件。

父 owner MF 为 24fb65ee8b018c6d2fca445548392996e0625c42148ebf77758c0b94d0a67a53。root 已报告该版正式任务 a5ea0e97-af0e-489d-809e-da84d326e5bb 失败，错误为 ValueError / Complete source namespace，24 归档片为空；H execute 的退出 0 不等于云数学成功。旧源、旧请求及失败原件保留。v2 使用全新 task `ndu-q4-joint-policy-parameter-29c21622-v2`，不能重放旧 key 或继承旧 actual。

数学来源仍唯一为 27e7e98ca147004fddfbd748a436093b05eb564f3559d665c4725dc1c8b53e98，其完整 ZIP、三个科学输入、119 个逻辑原件、13 点/27 表/16 负例、所有资源与关闭期限逐字或逐值保持。新本地备用 namespace 使用 q4_joint_policy_parameter_local_v2。schema 名称继续表明相同结构；新 task、MF、ZIP、entry 与真实 root plan 分别绑定新执行身份。

root 仅授权两个有界、无数值 import 回归：在两个新隔离完整源副本内，以不带 -B 的新 Python 进程执行入口模块的非 __main__ 顶层，再真实导入 RUN_OWNER，并调用原 source_snapshot。旧模式应保留真实 pyc 并拒绝，新模式应无新增文件且完整检查通过。此检查不调用 main、owner、child、数学 producer/reader、H 或云，不取得数学 actual。完整命令、stdout、stderr、退出码、目录差及原字位于并列 delivery/import_regressions。

所有正式 root 审批字段仍为 false，future actual 仍为 null；import 回归证据与后续正式云运行分开。只以最终元数据记录实际回归结果，不把本段预期当作通过。
