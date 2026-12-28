# Exact-latent SOCP：独立数学资格包

本包实现一次带精确 latent 盒、protected row-space 和累计权重范数约束的解析算子编辑。它是新研究代码，复用已发布 V3 的 F/J 与不可变分片；原 V1/V2/V3 源码、门、结果均不改。

**当前状态：源码/协议冻结准备；未执行本包资格，未运行任何新模型训练。** 此声明描述冻结时状态。后续执行必须以独立结果目录和远端冻结提交标识报告，不能把本说明当成执行成功回执。

数学推导见 THEORY_ZH.md；更完整的稳定预算、训练条件化二阶矩及 CE 界见 research/hcsn_audit_20261219/WEIGHT_STABILITY_BUDGET_ZH.md。两者没有为已见 heldout 选择新参数。

## 实现边界

- 直接使用 Clarabel 0.11.1 的 conic 接口；不引入 cvxpy。
- 变量为 R=ΔZ 与共同 γ，A_trial=A+α R S†。标签通过 margin 约束决定 encoder A 的候选；不能把它说成只解 readout。
- 方向使用解析 Jacobian 和 SOCP；没有 autograd/BP 调用，但这不是“完全无导数”，也没有训练速度证明。
- 保存 conic 矩阵、全部 primal/dual 数组、解析导数、参数/权重、每个接受和拒绝候选。NPZ 按候选不可变分片，末尾写索引。
- 本包只提供单次编辑及 12 个预设数学微例，不提供经验数据加载器、heldout 访问、超参数搜索或多步训练循环。

## 固定资格面板

| 类别 | 数量 | 内容 |
|---|---:|---|
| 可解析正例 | 5 | 标量预算、半 slack 极点、Q 保护、预算边界向内、非单位度量 |
| HCSN 正例 | 1 | 一个人口、4 维解析图表、5 维输入基向量、固定读出及解析 Jacobian 数值检查 |
| 严格不可行负控 | 4 | 重复输入标签冲突、输入完全位于保护子空间、预算边界向外、真类非 exposed |
| 前置域拒绝 | 2 | 当前模型已超累计预算、Q 非正交归一 |

各个标量最优解和 γ 均预先写入 protocol_v1.json。严格不可行负控固定 γ_floor=0.05；一般 γ≥0 程序中的零方向可行性不能被误报为“整个问题不可行”。微例中的 ρ 是数学定义，不是从 V3 heldout 选择的训练超参数。

Solver 的 Solved 与 PrimalInfeasible 都必须经保存数组独立数值检查；AlmostSolved 等状态不能悄悄视作通过。固定 α=2^(-k), k=0,…,30；每个真实 margin 和每例真实 CE 均须严格改善，并满足固定 Armijo 和状态/范数门。资格通过不等于泛化、扩展性或 BP 替代成立。

## 依赖与隔离

CAPABILITY_PROBE.json 是唯一实际只读能力检查的干净回执。rog 的 Python 3.14.4、NumPy 2.3.5、SciPy 1.16.3 可用；Clarabel/cvxpy 不可用。该检查没有创建隔离目录、安装、优化或训练。

DEPENDENCIES.json 固定官方 Clarabel wheel 的 URL/SHA256。原生 ABI 导入以及 cffi/backend/pycparser 的实际版本尚未验证。后续获准执行时，调用者提供该精确本地 wheel，runner 仅在新 output/vendor 中解包，检查 METADATA、依赖和真实导入来源，记录所加载文件哈希。不联网、不调用 pip、不修改系统包。任何依赖缺失都留下 preflight_failed，12 例保持未执行；不得切换 solver 或补装整个环境。

官方接口依据：

- https://clarabel.org/stable/python/getting_started_py/
- https://clarabel.org/stable/api_settings/
- https://pypi.org/project/clarabel/0.11.1/
- https://github.com/oxfordcontrol/Clarabel.rs/blob/main/pyproject.toml

## 冻结后的执行入口

需要先发布本目录及 manifest，再由协调者给出执行授权。下列命令仅说明接口，当前没有执行：

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /usr/bin/python3 -B -m research.hcsn_continuation_20261218.inverse_target_learning.exact_latent_socp.run_qualification \
  --source-commit PUBLISHED_FREEZE_COMMIT \
  --manifest-sha256 PUBLISHED_MANIFEST_SHA256 \
  --clarabel-wheel /tmp/clarabel-0.11.1-cp39-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.whl \
  --output /tmp/hepta-exact-latent-socp-20261219-b963/qualification_v1
```

output 必须不存在，不能覆盖失败目录。manifest 校验先于 SOCP。运行前后再次核对冻结源和已加载依赖；最终 stdout 给出最后摘要落盘后的总 wall 与 ledger。全局 case_wall 包含各 case 的完整运行；每 case 的分项是嵌套明细，不能再次相加。新目录和原始 stdout 均须归档，失败不得删除或重新命名成成功。

## 归因限制

这一 exact-latent 框架同样适用于其他光滑图表。线性资格对照正是用于核对优化器与约束，不证明 HCSN 先验的独特收益。后续经验研究须将“相同优化器比较图表”和“相同 HCSN 比较优化器”分开，预先定义数据/validation 及总成本；不能重复已有 heldout 调参后称新验证。
