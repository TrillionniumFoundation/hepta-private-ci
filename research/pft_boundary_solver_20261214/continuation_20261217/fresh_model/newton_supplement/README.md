# 发布布局与最短复现入口

本说明只补充迁移路径，不改冻结源码、清单和历史回执，也不表示 ROG16 或自然数据补充已经执行。

## 可移植性结论

最终四份 Python 文件与 NEWTON_SOURCE_FREEZE.json 直接并列放在本目录即可。runner 和 qualifier 按各自 __file__ 所在目录核对新源；原七份 v5 源、原 freeze、原 seal、原审计和输出位置都通过参数传入。迁入仓库 fresh_model/newton_supplement 后不依赖原 bundle 路径。

原 seal 必须与原 TRAINING_OBSERVATIONS.npz、各候选工件和报告保持原来的同目录关系。原审计器和训练补充都相对于 seal 定位这些文件。

independent_review/ 的 observe_initial_failure.py 和 verify_initial_accounting_v2.py 保留当时的 /dev/shm 或 /tmp 源路径以及 create-only 输出；它们是历史证据，不能当作迁移后的通用入口或覆盖其回执。可迁移的14项主测试已经包含相同两条初始失败回归。

evidence_v2_local_test/ 保留实际14项运行时的四源，runner 是3fe47a6。正式目标资格使用本目录顶层最终runner3fc4f85；本地14项并不证明这个最终runner已实际执行。

## 动态基准

先进入仓库中的 fresh_model 目录，再设置：

```sh
PFT_BASE="$(pwd -P)"
PFT_NEWTON_DIR="$PFT_BASE/newton_supplement"
PFT_V5_SRC="$PFT_BASE"
```

若原七份最终v5源不在 fresh_model 顶层，仅将 PFT_V5_SRC 改为它们的实际目录。PFT_V5_FREEZE 另设为原 v5 freeze 原件路径，必须匹配 SHA256 ce7543fa51df8ec93caa5b76aaedd9d88370eae8eec3d71e5aed8e1b7aad1c91。CONTINUE_COMMANDS.zh-CN.md 的其他变量继续取权威作业读回的实际值；其中的 /tmp 打包位置只是来源记录。

## 本地数学14项

有NumPy的本地参考环境即可，不需要Torch、模型或自然数据：

```sh
env OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 \
  python -B "$PFT_NEWTON_DIR/test_ce_newton_reference.py" -v
```

预期14项、0 failures/errors/skips。已保存的本地回执来自Python3.12.16/NumPy2.3.5；这条命令只复跑断言并输出日志，不覆盖或冒充旧JSON回执。这14项不能替代目标环境16项。

## 未来ROG16项

须先恢复原作业状态，串行运行以免干扰原计时。下列解释器/依赖路径是已经核验的ROG环境，与仓库检出路径无关：

```sh
env OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 \
  PYTHONPATH=/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-canonical-env-v1/deps \
  /home/qian-qi/.venvs/rocm10/bin/python -B \
  "$PFT_NEWTON_DIR/qualify_newton_against_v5.py" \
  --worker-source "$PFT_V5_SRC" \
  --original-source-freeze "$PFT_V5_FREEZE" \
  --supplement-manifest "$PFT_NEWTON_DIR/NEWTON_SOURCE_FREEZE.json" \
  --supplement-manifest-sha256 36cd0fee8c9191e7e7335d54159bc8c7744a8de7c009c8db525fbfc1e2388cba \
  --out "$PFT_NEWTON_DIR/qualification_v2_01"
```

输出目录必须是新的；状态不明时只读回原durable job，不换key重投。实际资格需核QUALIFICATION.json为16项（14核心+2旧Torch接口）、0 failures/errors/skips、successful=true，且前后源SHA与freeze相同。此入口不读自然缓存、不加载模型、不评估校准或测试。

原sealed-selection audit与这16项都实际通过后，才使用 CONTINUE_COMMANDS.zh-CN.md 的训练九项命令；其实际seal/audit SHA不得猜测。物理安装、校准和泛化评测仍是后续独立阶段。

freeze内 publication_status/local_receipt_scope 是冻结时的历史状态；后续上传或新资格由新提交/回执证明，不回写原件。本次路径审阅未重跑测试、未用Git API、未改四源或freeze。
