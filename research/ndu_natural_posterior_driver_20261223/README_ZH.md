# 自然原包到公开历史后验的只读 driver

本模块连接已冻结的自然训练原件与 `a237258c…` 公开历史后验构造器。全部实现位于新目录，既有 `3ca1686a…` 原件 driver、`5eb39b93…` typed-law core、`b86afcde…` 完整 reader 和 `a237258c…` 后验源文件均保持原字节。当前先冻结源码并做合成资格，真实结果读取需随后针对具体原件执行。

## 原件和批次合同

入口同时要求完整科学原 ZIP、该 ZIP 的完整独立审计及新 driver source manifest 的三个外部 SHA。沿用未修改的 b86 `Bundle` 核全 ZIP、CRC、全成员和完整 manifest；沿用 3ca 的 `bind_originals`、`bind_checkpoints` 核原审计、完整生成源、全部 checkpoint 字节/layout 以及原训练保留链。checkpoint 有限性、参数域、梯度和更新正确性继承此前完整审计，不重做神经计算。

pilot 只能转换 `pilot/train_actual` 的原八棵树。正式训练必须转换全部七批：初始训练、四个原 proposal 的实际树、初始评价和原保留模型的最终评价。每批八个 context 的原顺序固定；最终 checkpoint 只能沿用原 strict gate 的保留结果，不以新后验或评价结果重新选择。

## 唯一 core 导入实例

最初只加载固定 3ca 的输出保全模块，以便本 driver 自身的来源准入失败也能保留前缀。它不导入 core。完整五组件共 40 文件逐字核对并保存后，由 a237 的 `posterior_sources` 首次加载 `typed_law` 和 `natural_tree_adapter`。再加载后验类型、构造器以及只读绑定函数。**不调用旧 driver 的 `run`**，因此不会由另一条 loader 覆盖同名 core 模块。

同一批的原 typed law 与公开后验使用同一模块实例，并逐项绑定同一个原 ZIP、审计、checkpoint 和原树。每批另存八份原树原字节、完整八-law 记录、完整后验及全部 584 叶投影。终端费用、精确概率、原路径和未用预算保持 a237 的既定语义；没有新的数值 Bellman 备份或 actor 优化。

## 运行与完整完成门禁

```bash
python -B posterior_driver.py \
  --archive /private/original.zip --archive-sha256 ORIGINAL_ZIP_SHA \
  --audit /private/AUDIT_RESULT.json --audit-sha256 ORIGINAL_AUDIT_SHA \
  --source-manifest-sha256 FROZEN_DRIVER_SHA \
  --output /mnt/data/task-owned/new-posterior-output
```

输出为新建私有目录，不能复用或覆盖旧路径。沿用已审 3ca `PrivateOutput` 的 128 MiB / 192 次文件尝试限制，最大单个后验记录另限 16 MiB；完整输入 ZIP 留在外部原件目录，不重复复制进输出。全部源码、完整原审计、前后身份、原树和模型记录保留。此处的 private 包含目标知情奖励及逐 context provenance，不能自动公开到公共仓库。

`RESULT.private.json` 固定为 pending 且 `passed=false`；完成 manifest 后才写独立 `TERMINAL.private.json`。后续异常会写 false override 并保留全部实际前缀。完整 gate 还要求真实原进程退出码为零：

```bash
python -B posterior_driver_gate.py \
  --output /mnt/data/task-owned/new-posterior-output \
  --source-manifest-sha256 FROZEN_DRIVER_SHA \
  --archive-sha256 ORIGINAL_ZIP_SHA --audit-sha256 ORIGINAL_AUDIT_SHA \
  --original-process-exit-code 0
```

只有实际执行确已退出 0，才能传入这个值，不能以残留 JSON 推断。gate 检查完整目录集合和所有原件 hash、全部 40 文件 snapshot、原审计与原包的前后绑定，以及 typed law / posterior / projection 的逐批来源和完整原树字节一致。它不重新执行模型、codec 或后验数学。存在 `FINALIZATION_FAILURE.private.json`、未列出的前缀或任何缺件均拒绝成功。POSIX 写入失败时，另一个错误标记也可能无法落盘，所以原进程状态和 stderr 仍是必要证据。

## 合成资格范围

```bash
python -B qualify_posterior_driver.py \
  --core-snapshot /private/frozen-source-snapshot-root \
  --output /mnt/data/task-owned/new-synthetic-qualification
```

`--core-snapshot` 指向同时含 `SOURCE_ONLY_SNAPSHOT.json` 与 `source/` 的根目录。资格只读取 21 份原生成器源码字节，不导入它们；复用已冻结 3ca 的标准库合成原包 fixture。完整 prior audit、科学质量、checkpoint 有限性和 runtime 声明在 fixture 中明确为 mock，不能称作真实科学审计。实际执行的是 ZIP 和来源绑定、完整批次后验构造以及输出门禁。

八项固定检查覆盖完整七批和原 retained checkpoint、pilot 的 train-only 范围、三个外部身份、缺批/换 checkpoint、长异常及完整前缀、后验构造后的原审计变更、终态写后失败/未列文件/非零进程/重复目录，以及唯一 core 实例和无 ML 导入。第一次执行的成功或失败、原 stdout/stderr、完整 fixture 和全部失败前缀都必须保存，不覆盖首次记录。

这一 driver 提供已审自然原件到可见信息状态模型的具体通路。它不增加任何训练/采样，不独立重放原神经头，不把目标知情的固定 cohort 奖励模型称为可部署策略，也不声称共享神经 actor 能实现公开状态表中的任意自由选择。
