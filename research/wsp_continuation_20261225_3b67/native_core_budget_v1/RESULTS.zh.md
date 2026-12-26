# 隔离 Core 步数预算：工程恢复 v2 已通过

原 q1 在安装 manifest 读取时失败，未导入测试；失败原件和原因保留在 engineering_q1 与 engineering_recovery_v2/RECOVERY_SCOPE.zh.md。新 v2 仅补齐原安装已有的 426 字节 pyproject.toml 路由标记，没有改变 12 个测试方法、overlay、资源上限或数值规则。

原 v2 stage 作业 1a2b030a5ea-d253-2b550 和工程作业 1a2b03135b0-d253-2b569 均可信 succeeded/exit 0。工程的 12 个方法全部通过，实际执行 5 次直接 tiny Core 与 3 次子进程 tiny Core，子批次 2 次。完整 LDL、RN64、native HIA、model 和 fit 均为 0。1180 个冻结输入在 after 门一致。

显式研究 profile 为 hepta.hia.agent.borrowed-core-budget.research.v1，每例最大 100,000,000 Core 步。管理员构造器先选择 profile，wire 参数不能自行提升权限。默认 profile 仍为 10,000,000；scalar 与旧 owned native 路径不继承研究预算。返回的 policy、预算耗尽位置、完整已达前缀、worker/backend/catalog 身份与 replay manifest 逐项绑定。

实际 v2 wall 5.126275419 秒，parent CPU 0.977704769 秒，max RSS 56,180 KiB；parent CPU 不包含所有子进程总成本。RLIMIT AS 为 1 GiB，CPU 30/35 秒；H 请求的 512 MiB、单 CPU 和 nice 19 是请求字段，不改写为独立观测到的 cgroup enforcement。

完整原 [RESULT.json](engineering_recovery_v2/RESULT.json) 为 2,059 B / f0cdce2609cfa3dd82c9202a4e8f608f56f52384eb1ab5fa313a5aa77b6e96f4。安装身份 before/after 完全相同：

- worker：04e4127693499c2eb6e25b9e2551d5c3ee1969c0878e1a8c0504a138b80da94c
- backend：f945dba0decc9c0b0bca13574b88da569c9ff46d6619d8abe5eca6678a2805b4
- catalog：e1cbb7889780268d2e41a94daf9f867323065a00b27b0f28df981c37b4c50163

这是固定 tiny Core 工程资格，尚未证明完整 12 例 LDL 运行成功。完整 LDL 的固定用例静态上界为 90,911,072 步，仍需独立协议下的实际 oracle/Core/native 比较。所有准备文件保持原冻结状态，不将历史 prepared 状态重写为运行结果。
