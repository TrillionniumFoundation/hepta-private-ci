# ParameterFlow 实数输入准入修复

固定原始来源为 `b33629dd4317cc12ca359cb4fa611385dc905b7d`。本次实际复现了五个原入口接受复数、丢掉虚部并继续运行的情况：金融参数、外部输入、监督目标、renewal channels、renewal initial state。五项均留下 NumPy ComplexWarning，结果按 np.array_equal 无容差逐元素等于丢弃虚部后的实数结果。它们不是金融方程的错误，也不是模型质量实验失败，而是声明的实数接口没有及时拒绝不属于该域的输入。

修复只给 `parameter_flow_20261230/model.py` 增加八行：在 constructor step、renewal arguments、forward parameters/inputs、loss target 四个入口先检查复数。target 在 forward 之前拒绝，避免为无效监督执行整条状态链。原金融核、矩阵指数、Jacobian 和 reverse tape 均未修改。删除这四个新 guard 后，整个模块 AST 与原模块完全相同。

## 实际验证

2026-12-30 纽约时间晚间执行两阶段有界功能检查。第一阶段实际复现五项旧行为，同时在两层、两时点的实数原实例上比较新旧完整执行；outputs、state、margins、boundaries、assets、prediction、18 个参数梯度、输入梯度、初态梯度和 loss 共十个字段按 np.array_equal 无容差逐元素数值相等。原始数值保存在 `ORIGINAL_AND_REAL_PARITY.json`。

第二阶段新增六项 unittest 全部通过。除了四类入口拒绝，还验证 `GaugeFlow` 与 `FeatureFlow` 的转发入口继承相同 target/input 拒绝行为；spy 明确核对无效参数没有进入金融求值，无效 target 没有进入 forward，无效 renewal 参数没有进入矩阵指数。拒绝过程无 ComplexWarning。有效实数实例的完整梯度保持有限。

两个原命令退出码均为 0，壁钟分别约 0.800 秒和 1.265 秒，所有冻结源码执行前后相同。环境 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0，BLAS/OMP 各 1 线程。没有训练、拟合、参数优化、改变已有 teacher 或重跑原十二步训练资格。

## 文件与版本

| 对象 | Git blob / SHA256 |
| --- | --- |
| 原 model.py | `939701b21871b1a049943ca2de24078074bb9503` |
| 修复后 model.py | `95c99514167e3e3f627d7ecb69e94b535f051337` |
| 修复后 SHA256 | `f6880e137f968cbd9a4a908596a3e83c357698425d358bf4de1fe0ea7c2350ed` |
| 未变金融 kernel.py | `509a4811d9f6ac9b96ef8933e82bd8ad6045f040` |
| 原行为/实数比较 JSON SHA256 | `9afa0b3be14c476f9295e4b3b78737bda8cfec463a0578fdd18f79e9171e01b6` |

原模型、gauge 和金融核的四份 source 各保存一份逐字节副本用于这次独立比较；原仓结果不被覆盖或重贴成新执行。原 `results.json` 中的训练结果仍属于其原源码身份。本次新证据只覆盖实数输入合同修复及上述实数回归；不会把六项输入控制写成全域数值资格或新的学习优势。

新增普通回归可在完整仓库中运行：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B -m unittest discover \
  -s tools/hcsn/parameter_flow_20261230 -p test_real_inputs.py -v
```

本次独立原行为比较脚本与 before/after 源码、RUN_INTENT、EXECUTION 和原 stdout/stderr 一起保存。它们给出实际执行对象；旧数学和科学资格记录保持原归属。

## 独立审阅后的比较口径

实际比较器使用 np.array_equal，未直接比较 dtype 或字节视图。因此精确口径为“无容差逐元素数值相等”。原 stdout 的 valid_real_fields_bitwise_equal 字段及首个源码提交中的 bitwise 措辞保留为历史记录，不能解释为本次另做了字节级比较。独立审查未重跑实验；本次只更正文义，不改变源码、阈值、原日志或结果。
