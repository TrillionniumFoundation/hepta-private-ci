# 固定资格的执行与结果解释

本目录当前只完成源码和静态协议。不得将静态审读、AST/compile 或文件 SHA 核验写成 LP 已通过。完整 science/executor manifests 和实际 Git commit 发布后，才允许一次首次资格；失败时不自动重试。

## 发布后的命令

用真实发布的40位 commit、64位 executor manifest SHA 和不存在的任务自有输出目录替换三个占位符。source 与 output 不得相互包含。不得使用不存在的或缩写的发布 pin。

```bash
PYTHONDONTWRITEBYTECODE=1 \
/usr/bin/python3.14 \
SOURCE_DIRECTORY/execution/execute_once.py \
  --source SOURCE_DIRECTORY \
  --output NEW_OUTPUT_DIRECTORY \
  --published-commit ACTUAL_PUBLISHED_COMMIT \
  --expected-executor-manifest ACTUAL_EXECUTOR_MANIFEST_SHA256
```

监督器先核自身闭包、固定计划及全部科学源，复制 create-only 同字节快照，从快照启动唯一 child process group。准入后、intent 和 stdout/stderr streams 创建后，在 Popen 紧前再次检查 entry+120s 期限。等待截至 `min(entry+120s, child_start+110s)`；TERM/KILL各有2s终止宽限，归档与父 I/O 不属于严格实时120s保证。

唯一环境为 CPython3.14.4，解释器 SHA256 `52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41`。仅用标准库，没有 NumPy、SciPy、模型、旧 retained inputs 或网络读取。四线程变量和不写 bytecode 都为1，Python hash seed为0；实际主机和环境记入原件。使用本地环境就明确记本地，不称为 Colab。

## API 与精确数值

`lp_solver.solve(raw, arithmetic)` 接受 PROTOCOL 声明的普通 JSON 对象。算术值只接受二整数 pair；直接传 F64 或 `Fraction` Python 对象都不是该 JSON 接口。每个完整行动须已经给定正 NDU 矩、正外部物理矩、最大路径工作。此 solver 没有读取或证明这张表的生成模型来源。

使用 `Arithmetic(emit=recording_callback)` 可在 final assertions 前取得完整 candidate。默认空 callback 仅适合调用者自己保存返回值；不会凭空承诺任意外部调用的原件已经持久化。本次资格提供有界 durable Store，所有 candidate、独立 oracle 和检查先保存再断言。重复名称或输出目录直接拒绝，不覆盖首个结果。

状态 `optimal` 带精确 primal/dual/λ、全部组/行 q、强制贡献、reduced cost和可能支持 work。`infeasible_moment_budget` 带精确风险下界及达到下界的策略；`no_admissible_shared_action` 表示同一可见组无共同合法完整行动。资源/位长/IO/实现错误抛异常并保持失败，不能改名为数学无解。

## 原件

`work/` 保存输入、returned solutions、所有小维顶点、128维完整见证、每次拒绝、算术前缀以及成功 RESULT 或失败 FAILURE。操作计数是此算术 API 的 entered/returned/validated/refused，不是全部 CPU 指令，也不替代求解器实际费用。

外层 `source/`、`executor/`、`stdout.raw`、`stderr.raw`、实际 child intent/start/exit、全文件 SHA 清单进入 `.original.zip`。ZIP 创建后做 CRC 与每个 payload SHA 读回，再检查32MiB传输门。原 ZIP 不因超限或失败删除/瘦身。archive receipt 位于原输出目录的同级文件，不反向修改原 ZIP。

完整 Library 保存后必须把真实 library file id 和返回 xattrs 绑定到原本地 ZIP，再读回确认。后续只读报告可以重算 SHA、解释保存的有理数见证，不得重跑 solver 来补缺失的首轮结果。

本次待冻结环境为 hepta-runtime 配置宿主 rog，实际 hostname qian-qi-ROG-Flow-Z13-GZ302EA-GZ302EA；runner/supervisor 同时核对该 hostname、解释器原字和版本。后续首次资格由 h 的显式180秒总进程上限包住本文监督器；当前只做源码静态准备，没有启动资格。
