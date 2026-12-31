# Joint9：冻结前可审源码阶段

## 交付对象

这是以现有 HCSN 三阶段 Call/Put/reset 速率为来源、`H=0`、常输入的**新九态相关 CTMC**。包含完整联合生成元、Q192 向外均匀化、八个权重坐标的参数响应、有界 payoff 的一二矩与风险、一个有一致二阶证明的有限坐标编辑，以及 Q31/Q62 HIA 接口及总误差传播。

主依据见 [MATHEMATICAL_CONTRACT.zh.md](MATHEMATICAL_CONTRACT.zh.md)，旧源码和系数血缘见 [SOURCE_BINDING.json](SOURCE_BINDING.json)。它没有识别原 speech checkpoint 的九态随机律，没有证明原连续首达网络收敛，也没有已经获得训练速度优势。跨 cell 相关性、常数 payoff、产品分布和输入域边界的负控都预先保留。

## 源码与接口

|模块|职责|
|---|---|
|`model.py`|精确冻结系数、9×9 联合 Q、8×9×9 的 dQ、全域 A/B 响应界|
|`solver.py`|192 次均匀化、严格尾界、p[9] 与 dp[8][9]、联合矩和产品边缘对照|
|`editing.py`|八坐标解析候选、一致 Hessian 余项、Q31 步、接受前复验 128-bit 有理数输入域|
|`fixed_point.py`|行质量守恒 Q31 核、原生 step/dot 回调核对、完整量化和截断误差|
|`reference.py`|独立有向边生成元、SciPy expm/Fréchet、mpmath 100 位块指数|
|`cases.py`|四案例、五 payoff，任何执行前固定|
|`qualify.py`|source preflight、实际 gate、完整失败记录、成本、硬输出预算|
|`native_flow.py`|独立原生完整流阶段，要求真实 HIA admission/build/run 证据|
|`freeze.py`|只做源码 hash，须先独立审阅；不 import 科学模块|

概率是行向量，联合序号 `s=3a+b`，参数序号 `k=4i+2j+c`。Call/Put 系数由原始 binary64 十六进制恢复为 Fraction。公开数值输入只接受精确 Fraction，不自动把浮点输入当作已证明系数。

HIA primitive 的回调为：

```python
step(p_tuple9, kernel_rows9x9)
# -> {"numerators": tuple9_Q62, "rounded": tuple9_Q31, "remainder": int}

dot(p_tuple9, payoff_tuple9_Q31)
# -> int_Q62
```

`NativeJoint` 另要求非空调用标签；`native_flow.py` 对每次调用生成确定标签并写 DurableJournal。主资格的 Python 任意精度整数后端被明确标为 `not native HIA`。

## 执行次序

先独立静审，再运行纯静态冻结命令，最后由 ROOT 将源码推到 GitHub：

```bash
python -m tools.hcsn.joint_flow_20261230.freeze --review-id independent-review-id
```

它生成只可新建的 `tools/hcsn/joint_flow_20261230/SOURCE_FREEZE.json`，绑定本模块、协议、说明及旧 `interval.py`。之后任何变更都必须新冻结，不得把修改后的源码冒充原实验。

优先 HeptaRuntime Colab，其次 Kaggle。当前控制面在首个新科学任务之前出现 `request audit unavailable; dispatch refused`，因此协议已预声明一次 GitHub Actions 备用环境；结果必须按实际环境标注，不可冒充 Colab。

```bash
python -m tools.hcsn.joint_flow_20261230.qualify \
  --execution-context github-actions-fallback \
  --output artifact_out/joint9_v1
```

恢复 HeptaRuntime 时将 context 换成 `heptaruntime-colab` 或 `heptaruntime-kaggle`。命令行只是声明运行上下文，必须另保留真实平台执行 receipt，不能把一个标签当作平台来源证明。`--output` 必须不存在；失败结果、事件日志及所有负控都保留。

依赖是 Python 标准库、NumPy、SciPy、mpmath，以及冻结的 `tools/hcsn/drift_weight_program_20261230/interval.py`。不需要训练数据、Torch、GPU 或原定价核。主资格内部 wall 上限 540 秒，外部任务 CPU/进程限额 600 秒；主报告和 events 合计上限 8 MiB。这些是预注册预算，尚未通过本地试跑估算实际用时。出现超时应保留真实计数，再冻结新的阶段拆分，不能降低精度或删案例。

原生阶段另行调用：

```python
from tools.hcsn.joint_flow_20261230.native_flow import run
report = run("artifact_out/joint9_native_v1", exact_hia_run_freeze_sha256,
             "heptaruntime-colab")
```

需要相邻 `hia_joint_numeric_20261230` 的真实 admission、direct build、ELF 绑定和 RUN_FREEZE；任何缺失都会拒绝，不回退 Python。该阶段进行 192 个 step 和 3,860 个 dot，全部 4,052 次调用写完整分配字节的前后日志。其报告上限 8 MiB、原生日志上限 16 MiB，合计 24 MiB，须外部 600 秒进程限额；它与主资格 8 MiB 报告阶段分开发布。崩溃/中断日志保留 pending 调用，禁止重试覆盖。

## 实验结果如何解释

主资格通过只证明冻结有限模型的概率、响应、相关性、有限编辑及 Python 整数数值合同通过规定诊断。mpmath 是独立数值参考，确定性包络来自有理区间和解析余项。原生完整流只有在独立 HIA 证据和调用日志存在后才能计为完成。连续模型还需识别提升 J、生成元闭合缺陷 δ、平方缺陷 ξ、初值与边界条件；真实任务还需与原 checkpoint 转移律及 payoff 绑定。任何一项都不能由当前有限 CTMC 的通过状态替代。
