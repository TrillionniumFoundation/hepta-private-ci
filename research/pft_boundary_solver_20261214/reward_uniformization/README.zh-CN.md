# 累计 reward 与 JVP 的非保守增广尾界

本目录补齐已固定研究来源承认的一项数值分析缺口：HCSN `_flow` 使用非保守的累计 reward 增广，已有保守 Markov 状态尾界不能直接用于该块。

- [THEORY.zh-CN.md](THEORY.zh-CN.md)：定义、单步界及完整证明、尖锐反例、多子步误差传播、原始增广与 preserve 变体的区别、浮点限制。
- [PFT_VARIABLE_MAP.zh-CN.md](PFT_VARIABLE_MAP.zh-CN.md)：对最新有效 PFT 正文的变量与端点含义映射；保留原标题。
- [GLOBAL_SUBSTEP_THEORY.zh-CN.md](GLOBAL_SUBSTEP_THEORY.zh-CN.md)：全局先验尾界、边界退化与一个非交换分段扩展；对应 `global_tail_check.py`、`global_protocol.json`、`global_source_manifest.json`、`global_tail_results.local.json` 和第二个独立 cloud worker。
- [AFFINE_INDEPENDENT_REVIEW.zh-CN.md](AFFINE_INDEPENDENT_REVIEW.zh-CN.md)：对另一项仿射充分统计运输的只读代数审阅。
- `reward_uniformization.py`：NumPy 方向核，不使用 autograd 或有限差分；默认重复整块增广的语义与固定来源一致。
- `validate.py`：独立 block exponential、Fréchet exponential、两步长 FD、完整增广多项式与 70 位精度参考。
- `protocol.json`、`source_manifest.json`：云重算前冻结的协议和源哈希。
- `reward_cloud_task.py`：离线、单线程 CPU worker，内嵌上述两段源码、协议和源 manifest。
- `results.local.json`：开发环境实际运行结果。
- `cloud_readback_review.json`：首轮 HeptaRuntime Colab 回收结果的独立原始记录/哈希复核；云运行原始件由统一审计归档保存。
- `global_cloud_readback_review.json`：后来 97 题全局界补充的实际云结果复核；六件数据/协议/日志已逐字节回收，但原七件合同尚缺源码 artifact，生命周期未标为 COLLECTED。
- `exploratory/results_before_precision_comparison_fix.json`：首次高精度比较出现末位假失败的原始结果，保留不删。

在有 Python 3.10+、NumPy、SciPy、mpmath 的环境中执行：

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 validate.py --output results.json
```

云 worker 应在独立工作目录执行，会写出冻结源码和 `results.cloud.json`、`cloud_manifest.json`、stdout/stderr。`cloud_manifest.json` 记录 worker 和结果 SHA256。实际平台与任务证据由 HeptaRuntime 协调层单独收集；本目录不把本地运行标成 Colab/Kaggle 运行。

首轮主 worker 已经实际在 Colab CPU 完成并回收。独立 readback 重新检查 14 项原始记录门与哈希，全部通过；结果 SHA256 为 `ed53dfbc4ef2fa0cbff1cff93f46fff4903fba5e927b5e91e85f74d650ee1bb8`。云环境为 Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3、mpmath 1.3.0；细阶 reward 最大观测误差 $2.393667486\times10^{-10}$，reward 方向 $1.405220384\times10^{-11}$。程序内部约 1.183 秒，不含平台启动、网络及回收。该运行只包含主 worker 的 86/18/4/5 项，不能当成后来全局尾界补充已在云执行的证据。

全局界补充另有真实云结果，SHA256 为 `d5baceb04e8ee96e13c0e9c8b5b9b6bf1adbf10a6bc42793916b3a3803103f31`。独立 readback 的 19 项检查全部通过，包含 96 个同生成元问题、其中 24 个标量尖锐等式，以及一个非交换分段问题。内部运行约 1.196 秒；90 位计算的最大正超差约 $1.0432\times10^{-90}$，处在冻结的 $10^{-75}$ 比较余量内。该余量仍不是严格机器舍入界。原 `.py` artifact 回收失败仍保留，未用本地源码替换缺件或降低整个合同的回收条件。

## 当前可复核的结论

在精确算术中，状态、累计 reward 与生成元方向引起的累计 reward 误差分别需要 Poisson 尾的 $N+1$、$N$、$N-1$ 阈值；一般有限矩阵还有一个可显式计算的增长因子。单步与多步的完整条件写在证明中。

本地冻结源码通过了 86 个 binary64 问题、18 个 70 位问题、4 个尖锐等式和 5 个非法计划拒绝项。高阶集合中累计 reward 最大观测误差约 $2.394\times10^{-10}$，reward 方向约 $1.405\times10^{-11}$。第一次高精度比较的修订、前后实验先后关系以及所有数值比较余量均已披露。

这是独立研究核和误差推导。它没有修改原 HCSN 运行时，没有验证完整网络训练、全部参数反演、端到端加速、去中心化学习或 HIA 执行。所有返回界均不包含机器舍入误差，其浮点评估也没有向外舍入保证。

后续独立目录 `interval_oracle_20261214` 针对小而明确的输入域补齐了舍入与截断合并的向外参考界；它没有修改本目录已冻结的两个 worker。再后的 `reachability_perturbation_20261214` 证明如何在已知完整矩阵误差条件下，将局部段误差传到有限线性边界答案；没有把本目录单个 JVP 误差冒称完整网络矩阵误差。
