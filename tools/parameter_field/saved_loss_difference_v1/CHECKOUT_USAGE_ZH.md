# 从 Git checkout 使用保存后损失验证器

本页对应发布后的包路径 `tools/parameter_field/saved_loss_difference_v1`。原 50k 科学执行及完整快照保留在 `evidence/saved_loss_difference_v1_20270102.tar.gz`，新检查入口是单独增加的发布适配，没有改写归档。

## 独立检查

从 hepta-private-ci 仓库根目录运行：

```bash
python -B -m tools.parameter_field.saved_loss_difference_v1.run_independent_checks
```

它运行原 16 项数学/API 检查和 12 项小型入口检查，自动在 tempfile 中创建并清理 fixture，不运行 50k 科学实验。可选 `--result-json /tmp/hepta_saved_loss_new_checks.json` 保存新结果；已有文件不覆盖。

发布前已在新的隔离 checkout 以这个完整模块名实际执行一次：28 通过、0 失败、0 错误、0 跳过；unittest 6.866 秒，外层进程 7.361 秒。所有实际 imports 来自该新 checkout，执行前后源码一致。具体记录见 [release_validation/README_ZH.md](release_validation/README_ZH.md)。这些是已计入原 16+12 的同一批检查，不增加新的独立方法计数。

## 创建新的保存与验证请求

先核对实际导入位置：

```bash
python -B -m tools.parameter_field.saved_loss_difference_v1.portable_runner inspect
```

以下示例路径必须尚不存在。每个请求有自己的累计 2m 预算，两请求成本需相加报告。

```bash
python -B -m tools.parameter_field.saved_loss_difference_v1.portable_runner prepare-production --request /tmp/hepta_saved_loss_prod01
python -B -m tools.parameter_field.saved_loss_difference_v1.portable_runner execute --request /tmp/hepta_saved_loss_prod01
python -B -m tools.parameter_field.saved_loss_difference_v1.portable_runner prepare-verification --request /tmp/hepta_saved_loss_verify01 --production /tmp/hepta_saved_loss_prod01
python -B -m tools.parameter_field.saved_loss_difference_v1.portable_runner execute --request /tmp/hepta_saved_loss_verify01
```

默认历史 scale 路径从实际导入的 hierarchical_probability_v1 core 推导；也可在 prepare 时指定 `--scale-dir` 指向完整冻结 scale 目录。输入、历史 manifest/result、实际源码与快照必须匹配。production 成功仅表示已保存；随后 verification 的结果才判断实际训练损失变化。始终读取结构化 result.status。

已经 prepare 的请求仍绑定当时的绝对 origin 路径。搬移代码后应创建有新身份的新请求；已有开始标记、输出或失败残留的请求拒绝重启。该入口没有把旧请求改成可任意搬移重放的执行包。

## 数据与原始执行证据

网页可直接阅读的 `results/` 是原协议、结果和完整逐样本损失区间的逐字节映射。完整实际 f64、重复输入、执行源码及独立审阅原件在归档内，大小和 SHA256 由两个 delivery manifests 记录。原审阅脚本的工作区路径作为历史来源保留；新的 `run_independent_checks` 是适用于新 checkout 的执行入口。

严格训练 NLL 下降、原 η 接受门、当前 global gap、真实任务质量是不同条件。该包实际完成的是保存后训练 NLL 下降核验；原 η 和 global ε 状态仍为 not_evaluated。
