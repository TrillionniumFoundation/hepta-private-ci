# 跨后端二次读出误差：已完成的有限证明与控制

## 本批结果

固定源码 b581300f171bf45207348101dbb9b40b80830a53 的 **11 项新算术控制全部通过**。完整 unittest 原 stderr 为 11 passed、0 failure、0 skip，测试计时 0.142 秒；包装器观测 0.308519499 秒。实际解释器为新环境 Python 3.12.16，源码八项、freeze 和解释器二进制前后身份一致。测试包含 12 次固定 2×2 有理方程的封闭代数计算；它们不是原四 seed 的拟合，也没有模型、teacher、自然数据训练或新 forward。

原实际 A/B forward 由 root 的独立对象执行，仍属原 200 次、0 fit 的事实。本批只读取其原 COMPARISON 字节，不重跑它。

## 现在得到的理论与接口

PROOF_AND_SCOPE_ZH.md 给出完整推导；backend_perturbation.py 提供精确 int/Fraction 实现：

- 两层共同 normalizer 下，32→528 quadratic→560 feature 的误差界，显式保留两层尺度和两臂 normalized hidden 范数。
- 独立的 elementwise binary64 RN/gradual-underflow 误差项，未覆盖的 BLAS/moments/solve 误差不补零。
- 真设计系统 ridge 的残差恒等式、权重差及同一个原无 1/2 目标的变化；存储 covariance 系统另走 Gamma/Xi 或直接系统界。
- 实际 score 到理想 simplex+mix 的非扩张界，以及基于完整 score/intermediate/final 向量的 variational-gap certificate。
- 原 sum-of-class Brier、NLL 正概率下界、同动作上下文有界效用、严格 argmax margin；缺可证正 floor 时 NLL 返回 None。
- 各自重估均值/尺度的额外项；有限策略和递归 NDU 仍需合法统一行界及既有 forest 常数。

真设计矩阵 XᵀX/n+lambda I 可以代数地用 lambda 作谱下界，但计算权重必须有相对此系统的真实残差。不能把这件事转换成“浮点 covariance 的最小特征值至少 lambda”，也不能把报告的数值 residual 直接认证为严格外包。

## 实际 report 能支持的数值结果

在原比较器的 binary64 round-to-nearest 减法、有限 F32 输入及报告数字正确往返前提下，读取器使用每批 changed-word 数和最大绝对差，并保留 1/(1−2⁻⁵³) 外包。原件的 100 批、51200×32、642030/1638400 changed words 完整匹配。

| 量 | 严格有理上包 | 仅供阅读的近似 |
| --- | --- | --- |
| 隐藏差 Frobenius 范数 | 5975423174199249 / 18446744073709551616 | 3.2392833934935273e−4 |
| 每行 L2 统一上界 | 6219777023951 / 2305843009213693952 | 2.6973983046972398e−6 |
| 行 L2 RMS 上界 | 6601972260837 / 4611686018427387904 | 1.4315745335777025e−6 |

近似列不是认证值；正式比较用前列有理数。这里是由原摘要导出的保守上界，不是从完整原数组重新测得的精确范数。RMS 不能替代逐行界。

A 仍精确复现 r3，B DEFAULT 仍不等于历史缓存；第一已记录差异站点 blocks.0.out.input 不是全部运算的因果定位。本批没有认定历史根因。

## 尚缺的真实应用条件

actual common normalizer、q scale、normalized row/query 范数、二次 head、严格真实正规方程 residual/存储差与概率实现误差证书尚未提供。因此 OBSERVED_HIDDEN_BOUND.json 明确设置 downstream_ridge_or_utility_numeric_bound_available=false。没有将小隐藏差写成真实效用等价、全硬件等价或 BP 优势。

所有原 cache/moment/validation 精确身份门保持。参考模块不授予来源权限，不切换 owner，不发奖励，不签发 proof-of-useful-work。

## 原件与后处理

controls_v1 保存原 EXECUTION.json、stdout.log、stderr.log、OBSERVED_HIDDEN_BOUND.json；SOURCE_FREEZE 和 CONTROL_INTENT 保留真实执行前状态，CHECKPOINT_ZH.md 是更早源码恢复时的历史记录。

新环境 command -v just 实际退出 1，stdout 为空；按 root 要求未调用已断开的 H。因此 just fmt=NOT_RUN，有原工具回执，未声称格式化完成，也没有格式化后重测。本批运行通过不替代日后同项目格式化收尾。

同一分支还保存了固定 main630 的 adaptive/controlled-drift 数学与 dda22492 漂移实现的独立只读审阅，路径为相邻 controlled_drift_ledger_20261231/provider_independent_review；该审阅未执行 root 的控制。
