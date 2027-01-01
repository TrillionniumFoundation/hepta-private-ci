# C2c：从二原子推广到完整有限联合支持

本目录新增 Dirichlet likelihood-mixture 置信集合与 reverse-KL 球上的 entropic 极值。
它处理 C2b 只能使用两个原子的限制，覆盖任意预先声明的有限 K；完整支持、固定条件 kernel 与固定 prior 仍是必要假设。
未修改 C2/C2b 冻结科学源码，TV baseline 直接引用相邻 robust_joint_20261228/robust_joint.py。
审计起点仍为 dcf21de7635ae7f295f87748bee040bc49f62bd5；新增源码身份见实际 qualification 文件。

## 本轮实质推进

- 对固定完整联合支持使用 Dirichlet likelihood-mixture e-process，以 Ville 控制全部 row、全部访问时刻；允许可预测自适应选择 row。
- 将 confidence set 精确写成 D(empirical law || candidate law)<=r，中心是经验 law，保留零计数原子。
- 给出线性指数矩的完整 KKT 解，包括 seen-only 根、unseen 最大原子激活、常数 payoff、并列最大、零半径和单点支持。
- 用 log-gap 求一维根，避免形成 nu=max_seen+gap 后丢失低于 ULP 的距离。
- 区分实数优化定理与 F64 数值资格；对不能表示的概率质量或风险缩放明确拒绝，不静默改变目标。

数学定义、完整证明、数值范围和统计失效条件见 [THEORY_ZH.md](THEORY_ZH.md)。
核心为 dirichlet_joint.py；它是 Python 参考原语，没有自动写入 native population_error_bound，也没有接入自然媒体 decoder。

## 已实际完成的本地与 Colab 资格

冻结入口执行的 8 项 unittest 全部通过，完整实验 exit 0；记录为 qualification_local.json、tests_local.log、experiment_local.log。
32 个随机线性目标直接由 SciPy SLSQP 与 trust-constr 求解 simplex/KL 约束；最佳合格 oracle 与本算法的最大值差为 2.4497e-9。
额外校验含二原子独立 Beta 根、三原子手算转支、并列与常数边界、同一 law 事件中的不同 continuation、稳定指数矩及拒绝范围。

独立架构审阅在隔离目录复核同一固定源码，并运行现有 8 项测试通过。
审阅记录位于 [C2C_INDEPENDENT_REVIEW_ZH.md](../../../research/ndu_portfolio_audit_20261228/C2C_INDEPENDENT_REVIEW_ZH.md)。

qualification_local.json 绑定 runner SHA b5925e2f076fde45f3bb0222041e985f9974370904ecad1d07f750a6e81d65ac 和四份实际科学源（包括冻结 TV baseline）。
Colab 已实际执行同一冻结入口，8 项测试与完整实验均 exit 0，完整资格耗时 15.8456 秒，结果已经回收并释放 runtime。
资格与原始日志为 qualification_colab.json、tests_colab.log、experiment_colab.log；主要科学结果为 results_colab.json。
cloud_comparison.json 对源身份与所有科学字段逐项比较：除 runtime 与耗时外，local 与 Colab 的实验字段完全相等。
本地 Python 3.12.16 / NumPy 2.3.5 / SciPy 1.17.0；Colab Python 3.13.18 / NumPy 2.4.6 / SciPy 1.16.3。
Colab 的 32 个 oracle 最佳合格值最大差为 2.4497184e-9；两端各有 8 个 solver 尝试未通过状态或可行性验收，均保留在各自的 oracle_diagnostics 文件中。

## 实际覆盖失败与保守代价

results_colab.json 与 results_local.json 分别保留完整的实际云端及本地结果。四个 row 的支持大小分别为 2、3、4、5，256 条序列各访问 4096 次。
每条序列对全 row/全时刻的 alpha=.05；实际观察到 3 条失败序列，索引为 39、106、235。
最大 log e 为 7.4795，阈值为 log(80)=4.3820；最终仍有 1021 个已声明原子在对应 row/序列中未被观察到。
这些失败没有删除，有限模拟不充当概率保证的证明。

多原子风险实验共有 36 个条件：K=3/4/5，四个样本数，三个坏概率，每条件 64 次训练计数重复。
每个条件的经验、TV 与 Dirichlet 策略使用相同计数。以下均为训练策略经验混合与真实 outcome law 聚合的 root CE：
每个条件分别使用自己的 .05 失败预算，36 个条件不是一次统一 .05 的总体保证。

| K | n | 真坏概率 | 经验策略 | TV | Dirichlet |
|---:|---:|---:|---:|---:|---:|
| 3 | 256 | .0005 | -.510737 | .4 | .4 |
| 4 | 256 | .0005 | -.548241 | .4 | .4 |
| 5 | 256 | .0005 | -.441325 | .4 | .4 |
| 3 | 262144 | 0 | 1.208886 | .4 | 1.208886 |
| 4 | 262144 | 0 | 1.231005 | .4 | 1.231005 |
| 5 | 262144 | 0 | 1.238290 | .4 | 1.238290 |
| 3 | 1048576 | .0001 | .514587 | .4 | .4 |
| 4 | 1048576 | .0001 | .527522 | .4 | .4 |
| 5 | 1048576 | .0001 | .528933 | .4 | .4 |

零坏概率的大样本条件恢复了部分 TV 丢失的收益，但 p=.0001 到本轮最大样本数仍全部选择 SAFE。
这是真实保留的机会成本，不能描述成方法一致优于经验策略。
这里的多原子好收益不同于 C2b 的二原子例子，不能把跨 profile 的 CE 差全部归因于支持维度。
全部数据由 multinomial 充分统计量产生，没有实际执行这些数量的自然生成。

## 保留的数值与 oracle 失败

oracle_first_failure.json 保存最初一个 SLSQP success 但次优约 1.92e-5 的实例。
oracle_followup_failure.json 保存随后另一个实例，以及初始 barrier 过大时 trust-constr 的有限精度偏差。
测试没有放宽 4e-7 的验收误差；最终使用独立内点法、精确约束 Hessian 和预定低 barrier，并保留每个 solver 的状态和可行性。
oracle_diagnostics_local.json 与 oracle_diagnostics_colab.json 中 accepted 仅表示状态与可行性过关，不单独证明全局最优；最终还进行不同方法与解析解的值核验。

独立审阅还发现极小 eta 下，概率加权指数增量下溢再除 eta 会产生错误效用。
当前版本分别检查 risk span 与概率加权增量，明确拒绝这些范围。它没有假装给全部 F64 输入提供实数精确保证。

## 复现与适用范围

需要 Python 3、NumPy、SciPy；在完整仓库目录内运行：

    python -m unittest -v test_dirichlet_joint.py
    python experiment.py

测试写 oracle_diagnostics.json，实验写 results.json，不覆盖保留的 results_local.json 或 results_colab.json。
冻结云端入口只用于打包执行，重复嵌入的源码不纳入本目录交付。

完整有限支持不能由已观察集合代替；prior、row 家族与评分不能在看完数据后改写。
自然连续输出、未声明状态、选择性保留样本、状态混淆、模型 law 更新和静默漂移仍不在当前保证内。
满足同一固定 law 事件时，可以沿用 C2 的全 continuation、多步上下界与 actor 准入推论；不能据此宣称端到端全模态训练已获统一保证。
