# 矩阵无关的受保护 robust-logit 编辑：实测规模延续

这一模块保持父模块的固定特征、强凸 robust-logit 目标、概率不确定集合和保护空间，只把内层稠密 Newton 系统替换为带正对角预条件的 PCG。5-shot、100 个支持样本的 12 个条件全部在预注册预算内收敛；20-shot、400 个支持样本的 12 个条件中 8 个收敛，4 个保留为时间上限退出。扩大规模的内层瓶颈得到实测改善，整个任务尚未闭合。

## 核心结果

来源为 `SUMMARY.json` 和 `evidence/panel_result.json.gz`。每次拟合在新的 NumPy/SciPy 进程执行，固定 CPU4、一个数值线程。完整进程时间包括导入、输入读取、保护空间/SVD 构造、目标集合构造、求解、评估与结果序列化；进程峰值 RSS 也包含这些部分。

| 条件 | 拟合数 | 达到 gap 标准 | 完整进程时间中位数 | 峰值 RSS 中位数 | 查询 NLL | 查询 Brier |
|---|---:|---:|---:|---:|---:|---:|
| 5-shot，dense | 12 | 6 | 17.0522 s | 160.293 MiB | 1.543581 | 0.601556 |
| 5-shot，matrix-free | 12 | 12 | 1.5942 s | 107.045 MiB | 1.543596 | 0.601564 |
| 20-shot，matrix-free | 12 | 8 | 6.8636 s | 116.174 MiB | 0.928306 | 0.372817 |

5-shot 双方均收敛的六个 direct12 条件，完整进程时间比 dense/MF 的中位数为 **9.6129**，范围 8.0538–16.3211；这六对查询 top-1 完全一致，查询 NLL 最大差约 4.21e-11。其余六个 physical12 条件中 dense 都达到 20 秒求解上限，而 MF 全部收敛，因此不能把包含它们的耗时比解释为双方达到同一精度的加速比。12 对进程峰值 RSS 比中位数为 1.5008。

20-shot 没有执行 dense：它超出父模块声明的 128 支持样本 profile。512,000,000 字节只是该规模下稠密 Hessian **本体**的理论大小，不能冒充测得的完整进程内存；本轮也没有 dense20 的实测时间比较。

![完整进程时间与内存](SCALE_FIGURE.png)

## 质量收益与保留集代价

5-shot 与 20-shot 的查询集不同，因此学习曲线使用共同的、排除了 20-shot 支持样本的查询集。12 个条件都在该共同集合上增加 top-1 命中、降低 NLL/Brier。汇总是重复条件下的样本暴露，不是独立样本数或置信区间：

| 模型 | 共同查询命中 / 暴露 | 共同查询 NLL | 旧任务命中 / 暴露 | 旧任务 NLL |
|---|---:|---:|---:|---:|
| 编辑前 | 4064 / 6552 | 2.645449 | 8764 / 15344 | 2.664124 |
| MF 5-shot | 5866 / 6552 | 1.558925 | 7880 / 15344 | 2.268056 |
| MF 20-shot | 6255 / 6552 | 0.928306 | 7501 / 15344 | 2.085177 |

更多支持样本改善当前任务，但旧任务 top-1 继续下降；旧任务 NLL/Brier 的改善不能替代分类保留率。受保护条件下，160 个旧锚点的最大概率漂移为 2.082e-16，说明有限锚点保护与锚点空间之外的任务保留是两个不同要求。

四个 20-shot 上限退出条件为 speaker11 physical12 的有/无保护、speaker4 physical12 无保护、speaker5 physical12 无保护；全部保留候选、gap、每阶段已执行成本和评估。最大相对 gap 6.8684e-5，不能写成全部收敛。求解上限在阶段边界检查，单个不可分调用可能超过上限；本轮 MF 最大超出约 0.0802 秒，dense 约 0.6992 秒。

## 算法与数值验收

`mf_logit.py` 用解析 Hessian-vector 运算：

\[
H[V]=\lambda V+S^\top\{q\odot[SV-\langle q,SV\rangle_{\rm class}]\}.
\]

对角预条件为 `lambda + (S*S).T @ (q*(1-q))`。PCG 在候选收敛、每八步和最后一步重新计算真实残差；检查方向下降性，用父模块的稳定损失差执行 Armijo。详见 `PROOF_ZH.md`、`INEXACT_DETAILS_ZH.md`。本轮 20-shot 的 3097 次 PCG 调用全部达到其真实残差标准，零下降方向 fallback；这不意味着外层稳健优化都已收敛。

最终标准仍为同一可行原始上界与对偶下界的差：`best_gap <= 1e-8 * max(1, abs(best_upper))`。FP64 报告不是区间算术包围证明。`CHECKS.json` 保存与父模块相同的八个完整小问题，独立 SLSQP oracle，以及显式 Hessian/PCG 对照：24 个 Hessian-vector 的最大差 6.66e-16，八个 dense/MF 权重最大差 7.41e-12。另有真正执行乘法后触发的失败，核查失败成本不会被漏记。

这些更新针对固定特征，不调用反向自动微分；整个基线预处理并非无 autograd，因为固定源码导入时有一次标量校准。没有训练新的 encoder，也没有证明能替代端到端 BP。

## 数据与失败证据

`DATA_PROTOCOL.json` 在准备新数据前冻结。沿用 speaker11/4/5、seed151 的同一逐类别随机排列，5-shot 精确复用旧划分和编码目标，20-shot 取每类前 20 个作为新扩展。每类均有额外查询样本，5-shot 支持集是 20-shot 支持集的子集。20-shot 教师只使用支持数据和标签；查询标签用于预设分层划分及最终指标，不用于温度、超参数或模型选择。

重建必须与原缓存的基线 W0、160 锚点、所有规范化特征和标签逐位相等，成功准备耗时 4.2844 秒。原始 16×70 序列采用累计事件量时钟，不是物理时间时钟。本实验的实际模型输入仍是已有的 960 维固定特征。

数据准备的两个开发失败均保留：首次遗漏原代码的 `torch.no_grad`，进程退出 137、shell 报告 Killed；没有可用内核 OOM 证据，所以没有断言内核 OOM。第二次在 no-grad 中导入依赖，触发基线标量校准的 autograd 错误。最终仅在导入时恢复 grad，准备正文保持 no-grad，所有身份检查通过。失败源码、日志、说明在 `evidence/`，成功准备的进度/RSS 和收据同样保存。

## 重现

工作目录为本模块；原始 SHD 数据与大型特征/权重缓存不入 Git。先按严格输出父模块的依赖准备脚本恢复已钉住的原始预处理源码。以下路径是本次实际位置，可换成具有相同哈希的授权本地缓存：

```bash
env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 taskset -c 4 \
  /workspace/scratch/4ee13ef21c5c/py/bin/python -c \
  'import json; from pathlib import Path; from check_mf import run; Path("CHECKS_REPLAY.json").write_text(json.dumps(run(), indent=2))'

env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 taskset -c 4 \
  /workspace/scratch/4ee13ef21c5c/py/bin/python prepare_scale.py \
  --source-root /tmp/hcsn-strict-eff61133a936/pinned/paired \
  --mass /tmp/hcsn-strict-eff61133a936/data/mass.npz \
  --cache /tmp/hcsn-strict-eff61133a936/price-targets.pt --out /tmp/mf-data-replay

env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 taskset -c 4 \
  /workspace/scratch/4ee13ef21c5c/py/bin/python panel.py \
  --data /tmp/mf-data-replay --out /tmp/mf-panel-replay
```

输出目录必须全新。`verify_delivery.py` 对本次 36 个独立权重/日志/结果、注册协议、输入哈希、嵌套划分及父模块不可变性做检查；`VERIFICATION.json` 保存结果。原始完整结果的 SHA256 是 `eda1732945dc17ac9cbf1f6142b5208b7df70f6d402fb958e072337646a0fc05`；`MANIFEST.json` 冻结本模块全部交付文件。

## 下一项明确 blocker

20-shot physical12 的四次预算退出需要消除，同时不能改换目标集合或掩盖旧任务 top-1 下降。实际成本记录显示，目标投影、目标可行性检查及目标线性优化已占显著时间；这些调用中没有 bisection 容差搜索，已有 RowWedge 是有限断点的精确分段算法。下一阶段首先针对 Python 逐行开销和相同几何的批量实现取证，再决定是否需要有误差控制的外层加速。当前冻结结果不包含该后续修改。
