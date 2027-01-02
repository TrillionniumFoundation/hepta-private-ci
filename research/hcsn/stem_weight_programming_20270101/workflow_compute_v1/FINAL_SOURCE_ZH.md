# 首轮结果之后的局部格式与最终来源

新增七项合同首轮已通过并保留于 `d7d27d867ecd4dfff7f037ebe0027ad8f1827796`。之后仅用已锁定 Ruff 0.15.13 对三份候选 Python 文件做一次局部格式化；命令 exit 0，输出为三份文件已格式化。没有重跑测试。

## 最终代码

格式源码提交：`9b83023241807f8a7c806a4144b7ee1839556f21`，父提交为完整首轮原件提交。三文件合计 +365 / -126，即 491 changed lines；其余执行闭包文件和父模型保持原受测字节。

| 路径尾名 | 最终 Git blob | 最终 SHA256 |
|---|---|---|
| workflow_owner.py | 06f3c384b91f95b51dc458b0d17399858ed9cd1d | dbf86ea2504eb20182ad07149501d1dde682a1405d2e38a1184ee3437a025046 |
| workflow_compute.py | 659f1a1607a0acd5029dd2aab6c40e8e7ccd4fb7 | 1f1840e18c9a3e68a962c396788367b6ee6eccc71eb577cabea36dce84770592 |
| test_workflow_compute.py | b1ffab360c0953e34c0ff08d91adffc9eefd932a | 7a13b9700bb11263c034917b4a3ef0e7a718b88ef4e8b6549c4d5e205fe79404 |

最终 15 文件来源列表身份：`f09ffd16651e46f65f9a724a0cbc87915aad32951eb8fd7176a6262fe4ba1063`。这是与受测来源不同的身份；`final_bytes_tested=false`。

## 精确语义比较

workflow_compute.py 与 test_workflow_compute.py 的完整无位置属性 AST 前后相同。workflow_owner.py 的完整 AST 有一处变化：Ruff 调整 Workflow 类文档字符串的缩进；不能宣称完整 AST 相同。

三份文件在仅移除文档字符串节点后的 AST 全相同；清理缩进后的文档字符串也全相同。原 Workflow.__doc__ 字符串原始空白会变化，可执行语句、表达式和测试断言没有变化。没有借此把格式后字节标为重新受测。

固定基线 scripts/format.py 的自动 Python 路径只覆盖 scripts、.github 和 sdk/python；tools/hcsn 不在其自动范围。本次按照任务要求显式选择这三份候选文件，未改变仓库 formatter 或 required CI 范围。环境没有 just，使用锁定版本的 Ruff 直接执行相同格式工具。

## 原件

format_attempt1.tar.gz 为 17830 字节，21 个成员、79627 解包字节；SHA256 `560628d6226f49006959424550bf4abd01ac687c22bb3dc23db2690f8e3960a0`。包含完整格式差分、命令与 stdout/stderr、最终三份源码、前后身份、AST 比较、工具获取和版本回执。Ruff 可执行文件 SHA256 为 `e7fe044c1215edf671c497dc77312d329237f827e50ecfcb7266a662a110dc97`。

首轮 qualification_attempt1.tar.gz 保持原字节。RESULT.json 的调用记录、完整七项输出、故障首次来源以及全部 15 输入均保留，没有被格式后的文件覆盖。

## 数据库证据边界

七测试按原 setUp 在临时目录创建数据库，并由 TemporaryDirectory 清理。测试内在每个相关边界真实检查已扣额度、operation 计数和 pending / failed / active 状态；没有额外导出独立的原 SQLite 快照或完整事务事件表。

因此调用记录加逐步断言通过可以支持这些有限合同，不应称为另存的数据库事务日志。薄计算回执仍不能恢复完整 Workflow；读取旧 pending 的证据能力不等于允许继续执行该动作或跨进程恢复。
