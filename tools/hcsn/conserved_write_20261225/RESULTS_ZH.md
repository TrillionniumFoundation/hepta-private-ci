# Guard 与守恒编辑器的实际验收结果

## 已完成内容

修复后的 Guard 和 SumBox/ConservedGuard 已在任务独立的 CPU 环境实际执行通过。它们处理固定特征、已知目标集合下的 minimax 写入，并没有生成未知监督目标。后续完整 SHD 真实数据结果见 [REAL_RESULTS_ZH.md](REAL_RESULTS_ZH.md)。

本轮修改限于原 active/guarded_write.py 和本目录；完整概率集合由相邻 probability_write_20261225 提供。原 Git 基准为 59031e4f17081770275c27619b8ca7d8d5ef52ab。

## 执行与失败留痕

优先尝试的 Colab request 为 hcsn-eff61133a936-independent-20261225-v1。执行返回 AUTH_KEYRING_LOCKED，没有将 readiness 当作成功执行。随后使用任务独立的 desktop CPU 环境：Python 3.12.3、PyTorch 2.5.1+cpu、NumPy 1.26.4、SciPy 1.13.1，单线程。CUDA 不可用，两个 CUDA 设备不一致测试未执行。没有修改 ai395 的生产 ROCm 环境。

第一冻结 Guard 包在 argsort(1, stable=True) 上触发 PyTorch 2.5.1 重载错误，stderr 的公开路径归一化视图保存在 evidence/guard_v1_failure.stderr.txt。后续改为 argsort(dim=1, stable=True)，连同极端尺度守恒检查修复，作为新包重新执行；没有覆盖第一次失败。

第二包命令为：

~~~bash
python tools/hcsn/conserved_write_20261225/check.py legacy_guarded_write.py
~~~

legacy_guarded_write.py 为基准提交的原文件。实际 exit code 为 0，stderr 为空，含解释器与依赖启动的阶段墙钟 3.869140 秒；check.run 内部计时 1.763880 秒。源身份和环境见 evidence/guard_v2_source_manifest.json、guard_v2_environment.json、guard_v2_execution.json。

## 通过的核查

| 核查 | 实际结果 |
|---|---|
| 非法输入、控制参数与保护漂移拒绝 | 25 项通过 |
| 巨大冗余盒界等 adversarial 拒绝 | 5 项通过 |
| 独立活动面/顶点枚举 | 36 个实例通过 |
| 欧氏投影最大坐标误差 | 2.220446049250313e-16 |
| 线性 oracle 最大目标值误差 | 4.440892098500626e-16 |
| 守恒行和最大误差 | 2.220446049250313e-16 |
| 与原 Guard 合法路径数值对照 | 16 例，更新和目标最大差均为 0 |
| 同输入 box 与 box+sum minimax | 18 例全部通过 |
| 原 guarded_check | 12 例各枚举 256 个 box 顶点，通过 |
| 满秩保护 | 更新和保证均为 0 |
| maxiter=0 的未收敛/零回退 | 默认报错；显式近似报告实际返回更新的 gap=0.6612466124661247 |

18 例使用固定 RNG 种子 20261225，依次生成 6 个固定键实例，再各用 3 个区间宽度；不是 18 个独立数据集或训练种子。sum 相对 box 的最坏保证增加范围为 0.0168721111 到 0.2372854171；sum 最大 gap 为 5.674904990371488e-13，最大保护误差为 2.5153490401663703e-16。

两类解析例 X=1、lambda=.25、[0,1]^2 加行和 1 得到目标 (.5,.5)、更新 (.4,.4)、最坏保证 .4，gap 为 5.55e-17。将盒界改为 ±1e100 后仍得到同一投影和 minimax 解；零候选不再被误认为守恒，无法表示单位行和的极端角点明确拒绝。补偿求和正确接受固定点 (1e16,1,−1e16) 的行和 1。

18 例中 box 求解器合计 0.038675 秒，sum 合计 0.980265 秒。更强目标结构需要额外优化成本；这不是训练加速证据。

## 数值保证的准确表述

精确实数证明见 [PROOF_ZH.md](PROOF_ZH.md)。代码使用 FP64、SVD 数值秩及误差检查，未实现有向舍入的机器浮点形式化证明。原 Guard 的满秩数值投影案例保留了约 7.0e-14 的负 gap 舍入残差；完整原始数值见 evidence/guard_v2_checks.json，没有把它解释为数学上的负最优性差。

关键修复使守恒检查依赖候选值而非巨大冗余边界，限制修补到舍入残差，并在活动仿射段直接求解投影乘子。这些测试防止把明显不在集合中的点充当上界目标，或把任意可行修补误认为欧氏投影。

## 证据身份

| 文件 | SHA-256 |
|---|---|
| active/guarded_write.py | 20d48e07dce7d18c7ce4b99bec848bd0034881cbf3c477f617103d2e6f40611a |
| conserved_write.py | 29f678686caa6f025ec56284f31a4ffcfd45971a11018e720cfcceb73e63b41d |
| check.py | c40103e2b1f37a37e0cd6b12c40fd953cf35bf479a6abf2404b25f16390ca2df |
| evidence/guard_v2_checks.json | d3104796be41e79c0d7eb9c30d022b900daa6de5205fa27654f8cb7ee06594d1 |

SHD 输入与编辑器身份、冷/热成本、准确率和输出概率诊断另行记录，未与合成检查混成一个成功率。

## 公开视图的前驱

上述失败日志只替换机器私有路径，行号、异常、退出状态保持。原始日志字节保存在任务私有档案；PUBLIC_VIEWS.json 同时列出原始 SHA-256 和公开视图 SHA-256。路径别名不代表新的执行，科学核与检查结果未改变。
