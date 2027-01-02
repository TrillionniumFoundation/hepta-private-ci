# 发布路径下的 28 项独立检查

本次新增三个文件，供合并到 CI 仓库的 `tools/parameter_field/saved_loss_difference_v1/`。没有修改已冻结的原测试、科学源码、历史请求或已打包 tar。

| 本目录新增源码 | 发布目标 |
|---|---|
| run_independent_checks.py | tools/parameter_field/saved_loss_difference_v1/run_independent_checks.py |
| independent_math_checks.py | tools/parameter_field/saved_loss_difference_v1/independent_math_checks.py |
| independent_entry_checks.py | tools/parameter_field/saved_loss_difference_v1/independent_entry_checks.py |

从能够导入该 tools 包的 CI checkout 根目录运行：

```bash
python -B -m tools.parameter_field.saved_loss_difference_v1.run_independent_checks
```

可选择将结构化结果写入一个尚不存在的新文件：

```bash
python -B -m tools.parameter_field.saved_loss_difference_v1.run_independent_checks --result-json /tmp/saved_loss_independent_result.json
```

入口默认使用 `tempfile.TemporaryDirectory` 管理 fixture，检查结束后清理。测试日志输出到 stderr，结构化 JSON 输出到 stdout；测试失败或入口错误返回非零。`--result-json` 不覆盖已有结果。

## 迁移范围

保留原 16 项数学/API 检查与 12 项 portable 入口检查的判断逻辑。数学测试的 16 个 test method 的 AST 完全不变。portable 测试只有两个 test method 中的子进程 import 字符串改为发布全名，其余变动限于加载合同：从实际 import 的模块位置解析 package/core、fixture 中的 tools 包布局、完整 CLI 模块名及 tempfile 默认目录。

迁移源码不再包含 `/workspace/scratch/…` 或本次 `/tmp/pft_…` 根路径。原始测试哈希、精确迁移范围和发布映射记录于 `MIGRATION_SCOPE.json`。

## 本轮执行结果

本轮在新建隔离 checkout 内，以指定的完整模块名执行了一次入口：

- 28 项测试全部通过，0 failures、0 errors、0 skipped。
- unittest 测试墙钟 6.866 秒。
- 外层 Python 子进程与结果收集总墙钟约 7.361 秒。
- 所有实际导入的 package/core 源文件均位于该新 checkout。
- 执行前后 checkout 的源码哈希一致。
- 新入口执行次数 1；50k 科学运行次数 0；远端运行次数 0。

核心结果文件是 `independent_checks_result.json`，外层执行身份与边界见 `invocation.json`、`execution_receipt.json`。原始日志为 `independent_checks_stdout.log` 和 `independent_checks_stderr.log`；隔离 checkout 的完整源码清单为 `ISOLATED_CHECKOUT_MANIFEST.json`。

数学检查继续包括 80 组 exact-rational log 参考比较、共享 log2 正负收费与抵消、dyadic 权重、actual codec roundtrip、同一预算耗尽及 parent/retention/unseen 拒绝。入口检查继续包括 actual-import 哈希、历史 manifest/result、非零失败退出、六并发 O_EXCL 恰好一个成功、新 checkout prepare 和已 prepare 请求搬移的保守拒绝。

“已有冻结请求搬移后会拒绝”是原合同的已知范围，仍作为明确测试保留，没有通过改变断言把它写成支持任意搬移。

## 合并说明

将本目录三个新增 `.py` 文件合并到上表目标位置即可；它们依赖同包现有的 meter、bounded_log、loss、runner、portable_runner，以及已发布的 hierarchical_probability_v1 core。实验记录和本 README 可作为发布验证 evidence 保留。隔离 checkout 只是本次验收副本，不需要重复作为项目源码发布。
