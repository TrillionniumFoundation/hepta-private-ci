# v2 本地冻结资格执行工作流

本工作流仅负责来源、执行归属、资源限制、原始结果保存与完整成本记录。科学入口为 `research/hcsn_boundary_only_20261219/run_joint_multistart.py`；原 v1 资格失败保留在 `../evidence/`。

## 执行约束

- 执行归属固定为 `local_cpu_fallback`，不申请新的 Colab runtime。此前同一研究任务的官方 Colab 请求已确认释放，且从未提交科学 kernel；其结果不计作云端科学成功。
- 仅从已经审核并发布的完整 Git commit 提取代码，核对原七份依赖的冻结 SHA256；v2 入口、执行控制器与测试代码同样读取该 commit。控制器本身必须与该 commit 的字节一致。
- 将源码恢复到独立目录；科学入口内部的 `git show` 使用原仓库只读对象库，原工作区不作 reset、checkout 或修改。
- 新资格种子固定为 2301、2302、2303。每个种子运行 W10=-0.5 与 +0.5 两个预先声明的起点，其余初值相同，每起点上限 80 次迭代；仅按最终训练 loss 选解。两个起点的所有结果、数组、失败与成本均须保留。
- 默认只准备代码，不导入科学模块。只有显式 `--execute` 才在冻结回归通过后执行一次资格。输出目录、归档和归档身份文件均不得已存在；不自动重试。
- 科学任务串行运行，OMP/OpenBLAS/MKL 线程均为 1，科学子进程最多 600 秒，冻结回归子进程最多 60 秒。超时和失败原样保存，不改门槛或筛掉失败起点。

## 命令

以下 `PUBLISHED_COMMIT` 须替换成审核通过、已推送的实际 40 位 commit。`NEW_PREPARATION_DIRECTORY` 与 `NEW_QUALIFICATION_DIRECTORY` 必须是不同的未存在目录。

```bash
python -B research/hcsn_boundary_only_20261219/cloud/local_multistart_execution.py \
  --repo /absolute/path/to/hepta-private-ci \
  --source-commit PUBLISHED_COMMIT \
  --output NEW_PREPARATION_DIRECTORY
```

该命令仅解析已提交源码的字面量 `PROTOCOL`、恢复源码、验证身份并打包，不触及资格数据。确认准备 receipt 中 `scientific_execution_started=false` 后，执行授权的一次资格：

```bash
python -B research/hcsn_boundary_only_20261219/cloud/local_multistart_execution.py \
  --repo /absolute/path/to/hepta-private-ci \
  --source-commit PUBLISHED_COMMIT \
  --output NEW_QUALIFICATION_DIRECTORY \
  --execute
```

默认运行原 `test_boundary_only` 与 `test_direct_identification`。若审核新增了多起点专用测试，显式多次传入 `--test-module`，同时列出原两组测试与新测试；这些模块也必须存在于同一冻结 commit。

## 成本和可复核证据

每个起点的 `complete_seconds` 包括生成数据、梯度检查、所有优化评估、最终验证和 NPZ 保存。科学入口另记录包含两起点、选择、JSON 持久化与来源复核的完整时钟。控制器核验每个种子的 `total_attempt_seconds` 恰为两个起点完整时间之和，并核对全部六份 NPZ 的字节数与 SHA256。

最终交付包含三种时间，分别报告：各起点完整时间与其总和、科学主程序完整时间、控制器完整时间。控制器记录源码准备、回归、科学子进程、原始证据与成本检查、打包阶段；不只计算选中起点，不把子进程导入/启动时钟混作纯优化时间。

输出目录包含精确源码、协议快照、来源清单、原始 stdout/stderr、全部尝试 JSON/NPZ、选择记录、科学摘要、执行 receipt 与 artifact manifest。相邻的 `.tar.gz` 保存这些原始字节，`.archive_identity.json` 单独记录归档大小、SHA256、打包时间和含打包的控制器完整时间。

科学退出码为 1 或科学门失败时，控制器保留失败并返回失败；准备或来源/执行错误返回 2。`all_passed` 只反映已冻结的有限双细胞机制门，不能推广为全局收敛、真实数据任务能力或最优自由边界证明。

本文件建立时尚未执行 v2 资格。任何后续执行状态须以原始 receipt 和结果为准。
