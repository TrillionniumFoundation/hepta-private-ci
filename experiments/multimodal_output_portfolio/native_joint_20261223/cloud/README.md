# 一阶段合成联合律控制实验 / One-stage synthetic joint-law control

## 中文：科学问题与范围

研究问题：在总体边际分布相同的条件下，保留训练样本中的联合配对，是否能改善风险敏感动作选择？有限样本的不确定性如何随样本量变化？

这是**一阶段合成控制验证**。没有读取原始媒体，没有运行 encoder，没有训练真实多模态模型，也不重复任何 E64 forward 验证。后继值 V 是给定的随机变量，不是本实验训练出来的价值函数。

四个原子的顺序为 `(-0.5,-0.5), (-0.5,+0.5), (+0.5,-0.5), (+0.5,+0.5)`，概率为 `q/2,(1-q)/2,(1-q)/2,q/2`。两个总体边际始终各半。eta=1，STOP 的确定值为 -0.2。

CONTINUE 的真指数矩与 CE 为：

```text
M_continue(q) = 1 + q * (cosh(1) - 1)
CE_continue(q) = -log(M_continue(q))
M_stop = exp(0.2)
```

所有动作都最大化 CE，精确相等时选择 STOP。真 oracle 在 `q < (exp(0.2)-1)/(cosh(1)-1)` 时 CONTINUE，否则 STOP。

冻结设计：q 为 `0, 1/40, ..., 1` 的 41 点网格；N 为 8、32、128、512；每个 N 使用 2,048 个重复种子。每个 seed、N、context 的伪随机流种子不同，具体整数种子与生成公式保存在 `seeds.json`，实际训练 counts 保存在 `training_counts.csv.gz`。全部学习方法共享同一份训练 counts。

比较四个方法：

1. `oracle_joint`：允许使用真分布，仅用于上界。
2. `empirical_joint`：以四个训练原子频数构成经验联合律，计算 entropic CE 后选动作。
3. `marginal_product`：只保留训练得到的两边际频率，以独立积构成分布，再按 entropic CE 选动作。
4. `risk_neutral`：用同一训练样本的 `mean(r+V)` 与 STOP 比较，不使用总体真均值。

学习函数 `policies_from_training_counts` 只接收 counts、eta 和 STOP。q 仅用于生成与独立解析评价，不能进入学习策略。经验联合律没有额外施加已知的总体对称约束。

评价在动作确定之后进行，使用真分布的解析值，不使用训练拟合分数作收益。这里没有评价集抽样误差，也不把它称为真实 held-out 数据集收益。

## Root CE 与条件指标必须分开

初始 context 分布固定为上述 **41 个 q 点上的离散均匀分布**，不是连续 Uniform[0,1] 的积分。每个 seed 形成一条跨 context 的完整策略后，计算：

```text
root_CE(policy) = -log(mean_context(M_selected_action(q)))
mean_conditional_CE(policy) = mean_context(-log(M_selected_action(q)))
```

这两个数通常不同。输出分别保留每个 seed 的 root CE、条件 CE 均值、相应 regret 与错误动作比例，以及联合方法相对其他方法的配对 root CE 差值。root regret 定义为 `oracle_root_CE - policy_root_CE`。

跨 seed 的 root CE 均值只是训练随机性下的描述统计。另行报告的 `training_seed_mixture_root_ce` 才是把训练种子也混入初始随机性后的指数效用值；二者不能混用。

每个 q、N 的动作错误率报告 Wilson 95% 区间；条件 regret 区间由确定动作间隙乘该区间得到。root CE 与配对差值的均值区间为训练重复上的近似正态 Monte Carlo 区间，分位数使用线性插值。不能将这些区间解释为对真实多模态任务的置信区间。

## 数值验证与复现

仅依赖 Python 标准库。Decimal 使用 100 位精度，校验 logsumexp 的大正数、大负数、百万量级、极小尾部、下溢、近相等项、极小质量和零质量情形，同时核验网格上的真 CE。还执行有限的梯度差分、平移等变与 1-Lipschitz 数值检查。有限测试不是全域形式证明。

```sh
python3 -B experiment.py --validate-only
python3 -B experiment.py --smoke --output-dir preflight
python3 -B experiment.py --output-dir results/local
```

复核已发布的冻结证据时，先按[恢复与复核步骤](../independent/README.md#restore-and-audit-the-archived-inputs)
把原始包和读取器物化到仓库外的新目录。仓库根目录的
[`qualification/native-joint-20261223/EVIDENCE.json`](../../../../qualification/native-joint-20261223/EVIDENCE.json)
固定四个大型文件的原始身份；恢复不重新执行随机抽样。

Colab 使用同一个源文件与默认配置，产出 `experiment_bundle.zip`。平台路由、账号和内部路径不写入实验源代码或数据。实际创建、提交、运行和产物核验须由单独的平台回执证明，程序自报 Linux 或成功不能证明云端执行。

输出目录可以已有字节一致的 `experiment.py`，但任何已存在的科学输出都会使程序立即拒绝运行。科学文件与压缩包使用排他创建模式，不覆盖已有结果；同一输出目录不得用于第二次执行。最终云 job 提交后不修改源代码来回写执行身份。

主结果为 `results_summary.json`。`root_distributions.json.gz` 保存每个 seed 的指标与逐 context 动作位串；`context_metrics.json` 保存各 q、N 的结果；`run_manifest.json` 绑定源代码、配置、种子、训练 counts 和结果摘要的实际字节摘要。较大的逐 seed 数据压缩保存，以适应 profile 的单文件上限。

不要求任何学习方法在每个有限 N 都优于其他方法。总体边际相同只说明总体独立积无法识别配对参数；此实验没有证明所有可能利用边际统计波动的算法都不能推断相关性。

## English: protocol and interpretation

This is a one-stage synthetic control experiment with known four-atom support, fixed eta=1 and deterministic STOP=-0.2. It is not real multimodal training, encoder validation, or a long-horizon control benchmark. No original media are accessed.

The population marginals are identical for every q. Only their pairing changes. The empirical joint, empirical marginal-product, and empirical risk-neutral methods use exactly the same training counts. The learned-policy function never receives true q or true CE. Only the oracle is allowed to use the true distribution.

The frozen initial context law is discrete uniform on 41 points from 0 to 1. A complete context policy is fitted for every seed and sample size. Its root entropic CE is computed from the mean of the true selected exponential moments, not from the mean of conditional CEs. Both quantities, their regrets, all per-seed distributions, and paired differences are retained separately.

Evaluation is exact analytic population evaluation after selection. It has no evaluation Monte Carlo noise and is not a claim of gains on a real held-out dataset. Confidence intervals describe variation over the training pseudorandom streams only. A complete engineering prerun preceded the final frozen-source fallback; their scientific configuration and seed schedule are identical. The later source change adds I/O overwrite protection only. This is not a first blind result or an additional independent replication.

The program is self-contained and standard-library-only. The retained seed schedule regenerates every training dataset; the compressed counts make the actual sampled inputs independently inspectable. Numerical validation uses 100-digit Decimal references and finite gradient/Lipschitz checks. Source and output hashes establish byte identity, not scientific correctness or cloud execution by themselves.

The release directory must retain a separate sanitized platform receipt or actual cloud failure evidence. Internal execution-host paths, account identities, credentials and active endpoint URLs must not be published. This work does not modify or commit any shared source outside this directory.

## 本次交付状态 / Delivered execution status

实际有两次完整的 2048 次重复执行：validation_local/ 是 source 3cd5f6d4… 的工程预跑，local_fallback/ 是 source 7543e1af… 的最终冻结 fallback。科学 config、种子和 7 个非源码科学产物逐字节相同，不能合并为 4096 个独立重复。旧源码、config、run_manifest 与 engineering_to_frozen.diff 保留供复核。

Colab CPU 已创建、专属 kernel 已绑定、科学 job 已入队并派发一次；结果观察/刷新返回 FileNotFoundError，云端 terminal 和科学产物未获确认。完整交付包原始路径为 local_fallback/experiment_bundle.zip，来自本地 full run；当前通过上述固定清单和恢复器在仓库外重建该路径及原始字节。它不是 smoke 或云端成功回执。具体阶段、原始错误码和未确认事项见 platform_receipt.json；科学结果见 RESULTS.md。

父端后续只读诊断见 `parent_reconciliation.json`：原 IOPub 直接记录
`ValueError: public_resource_contract_mismatch`。private CPU600 合同与
`private_inputs=null` 的组合进入 public 合同校验，在科学子进程和 status.json
创建之前被拒绝。因此本次云 kernel 调用没有启动科学程序。
父端已经沿原 job 请求取消并尝试规范 release；状态仍 unknown，release 返回
`RELEASE_BLOCKED_BY_ACTIVE_OR_UNKNOWN_JOB`。没有绕过 guard 或改写 ledger，
runtime 的停止/释放仍未确认。后续回执保留了直接观察、代码路径推断和恢复边界，
没有覆盖先前平台回执。
