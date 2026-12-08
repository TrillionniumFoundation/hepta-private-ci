# HCSN generator、reset 与连续边界的本轮理论增量

本目录交付两项不同适用域的推导、实现和原始数值记录。它们承接现有固定 generator 的 reset 算子及冻结块之间的 boundary transport。两项结果不能拼接成任意输入、任意网络反馈下的闭环可解性证明。

## 适用域与计算方式

| 项目 | 已处理的模型 | 精确部分 | 数值部分与边界 |
|---|---|---|---|
| 非线性 generator 的最优 reset | 一维状态反馈漂移，恒定外部参数，固定绝对 reset，正确定 refractory 时间，明确反射上端；`g'>0, mu'<r` | QVI 验证、括区间内唯一性、形状/隐函数梯度、直接 reset 成本编辑公式 | 价值/首达因子的 Neumann BVP 与标量根使用数值求解；不是全闭式模型。实现的非负 leak/feedback 是全域充分条件，不代表强正反馈激发分岔已证明 |
| 连续运动边界的 renewal | `b(t)=b0+c*t`，常数资产漂移/扩散，固定绝对 reset；有限时间内 reset gap 严格为正 | 首达核、非平稳 renewal 方程、有限核展开、切线与反向伴随 | Volterra 积分用梯形求积；当前参考为二次时间复杂度。任意弯曲边界或依赖全网历史的边界需要另外求首达核及耦合系统 |

`NONLINEAR_GENERATOR_RESET.md` 与 `AFFINE_MOVING_BOUNDARY_RENEWAL.md` 给出完整推导和与既有工作之间的差异。新价值通道始终以实际 generator 为准，未声称金融模型的旧价格仍然满足改变后的神经动力学方程。

## 文件与证据

- `nonlinear_reset.py`：带参数域检查的非线性 BVP、自由边界、隐梯度与目标边界成本编辑。全部参数须有限；正扩散、贴现、奖励斜率、成本与 delay；非负 leak/feedback；reset 与反射端点几何合法。未收敛或非有限求解结果报错。
- `nonlinear_reset_validation.json`：首次数学实例记录；`nonlinear_reset_validation_admissibility.json`：增加输入域检查后的完整复验记录，含八项错误输入拒绝。
- `affine_boundary_renewal.py`：非平稳首达核与有限 renewal 传播、JVP/VJP、质量恒等式、网格细化和独立无时间离散 Monte Carlo。
- `affine_boundary_renewal_validation.json`：首次记录；`affine_boundary_renewal_validation_adjoint.json`：增加独立反向伴随后记录。原记录保留，不因复验覆盖。
- `receiver_jvp_independent_review.json`：对接收器 JVP 的独立审查记录，使用实际 law/parent 271 与新合成的无标签 keys；不是 AudioMNIST 任务性能证据。接收器实现与其任务实验位于同级 `../receiver/`。
- `independent/policy_iteration_check.py`：另一路正率 CTMC 策略迭代，逐状态允许 continue/reset，没有预先限制成阈值。BVP 只用于策略求解完成后的比较。相对原脚本仅将 `--reference` 改为本目录中的默认路径，数学代码不变。
- `independent/policy_iteration_neumann_result.json`：原始独立 CTMC 结果，其 `reference_sha256` 与本目录 guarded `nonlinear_reset.py` 一致。

## 独立 CTMC 检验的准确含义

全部五种网格的最优 statewise intervention 集合都自然形成下端阈值区域，支持连续 QVI 的策略结构。状态数从 129 增至 2049 时，最大值函数误差从约 `6.09e-3` 降至 `2.34e-5`；最细网格最大 QVI 残差约 `1.24e-11`。下端人工反射位于立即干预区域之外，不进入所得 continuation 策略。

**阈值网格误差不单调。** 用最后 reset 节点与第一个 continue 节点的中点衡量，1025 状态误差约 `6.84e-5`，2049 状态误差反而约 `1.41e-3`。连续边界也并非始终落在这两个离散切换节点之间。不能把该网格区间当作严格边界误差区间；这是一组独立数值一致性与细化检查，不是区间算术证明或已证明的收敛率。

## 复现

依赖 Python 3、NumPy 与 SciPy。进入本目录后，以下命令分别写入新文件，不覆盖原记录：

```bash
python nonlinear_reset.py --output nonlinear_reset_recheck.json
python affine_boundary_renewal.py --output affine_boundary_renewal_recheck.json
python independent/policy_iteration_check.py --out independent/policy_iteration_recheck.json
```

第三条命令默认读取同目录的 `nonlinear_reset.py`，也可以显式传入 `--reference`。第一次命令不运行任务训练；第二次包含 400,000 条精确 inverse-Gaussian 首达轨迹的 Monte Carlo，使用固定种子；第三次搜索全部有限状态 continue/reset 策略，并在求解完成后比较 BVP。

本次整合另做默认相对路径的独立 CTMC 复验，结果为 `independent/policy_iteration_portability_recheck.json`。运行时间是环境相关记录，不作为算法训练加速结论。

## 已验证结论的范围

这组证据支持指定模型的共享 generator 一致性、再生边界、可执行梯度及一个有明确目标的参数直接编辑。它没有提供全模态模型质量、端到端训练提速、任意闭环稳定性，或直接编辑替代全部 BP 的证明。对于可解子类之外的实际网络，仍须单独验证状态充分性、输入历史、边界运动、正反馈区以及全局任务目标。
