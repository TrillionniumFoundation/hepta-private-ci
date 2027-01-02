# Codespell 双历史修复：实际单测与边界

固定源码基线：`144a6be6ab67a2ec2c4ad76c35b22011097879a3`。
候选源码对象：`f5d06b7063948fe6073b7f747df98d34f67b4fa2`。
此处记录维护代码单测；尚无本候选的历史 scanner 或当前全仓 scanner 结果。

## 实际执行

命令与原 required workflow 一致：
`python -I -B -m unittest discover -s scripts -p test_codespell_evidence.py`。

| 执行 | 测试数 | 结果 | 实际原因与变更 |
| --- | ---: | --- | --- |
| unit_attempt1 | 65 | 1 error | 精简镜像漏装原版 scripts/codespell_reviewed/.codespellrc，完整 traceback 保留。 |
| unit_attempt2 | 65 | 全部通过，exit 0 | 从固定基线补回原 .codespellrc 和 .codespellignore；实现与断言未修改。 |

两次运行前后均核验四份候选源字节不变。
新增测试由另一代理独立编写；执行前已审完整差分。
保留原 63 个测试方法，新增两项测试包含三份输入的 staged/unstaged 篡改、恢复正控制、
两份历史代的精确重放和复制时再 hash。
原 sealed-diagnostic 测试增加坏 seal、两代别名、目录逃逸、未知代、错误字段拒绝；
换行矩阵包含新归档的 `-text` 条目。

## 证据

每次执行均保留 INPUTS.json、RESULT.json、完整 stdout.log 和 stderr.log。
stdout 原件均为空，仍按零字节文件保存，不以缺失日志代替空输出。
首次错误 stderr：1359 B，SHA256 `567177a8608732a8ffe8d61a118f5dace249a358422602ba4c8bc715e8cc8beb`。
通过 stderr：164 B，SHA256 `ff2714c7ef96a9d625e238c54f5b107e8c1957d87fff40a803632b8b3dc1c597`。
两个缺失输入补齐后分别重算 Git blob，与固定基线完全相等。
当前目录是精简依赖镜像；没有以它模拟完整仓库扫描。

## 尚须实际完成

让新候选 PR 的既有 required Codespell job 在完整 checkout 执行。
按真实输出逐项审查新增诊断，并保留所有失败与新扫描原件。
仅当当前完整扫描与字节绑定及受审诊断精确相等时，该维护阻塞才可称闭合。
本地 65 项通过不表示全仓 Codespell 已通过，更不代表 HCSN foundation 或 RSI 已完成。
