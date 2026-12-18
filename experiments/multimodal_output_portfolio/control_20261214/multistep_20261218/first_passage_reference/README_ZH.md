# 有限预算首达动作的数值参考

本目录已按完整源码提交 `ff828405bf5b3f2350f8a14c1de638bd32b3265f` 完成一次冻结 CPU 验证：122/122 项通过，退出码 0，未重跑。原始数据见 [results_v1](results_v1/)，实际时间和终端原文见 [execution_v1](execution_v1/)，范围与误差分析见 [RESULT_ANALYSIS_ZH.md](RESULT_ANALYSIS_ZH.md)。对应 [首达预算推导](../FIRST_PASSAGE_BUDGET_DERIVATION.md) 的单 cell、常系数、有限时域模型；新增工作是将已有首达／killed law 接到物理预算与一次原子 CE，不将既有 F/G、reset 或 renewal 公式计为新发现。

`kernel.py` 返回 hit 与 timeout 的原始概率积分、求积误差估计、CE、固定物理核下两分支 continuation 常数项的导数，以及预算端点。hit 使用真实随机时刻、reset 后状态和剩余预算；timeout 的状态仍按未归一 killed law 积分，没有 reset 物理费或效用费。

物理预算单位与效用单位分开。`c_B` 是每单位时间消耗的物理工作量，`e_B/k_B` 是保留的交付／reset 工作量；`c_U/k_U` 是线性等待／hit 的效用费用。cap 为 `min(H-t,(B-e_B-k_B)/c_B)`。机器算术的预算端点若低于储备，直接拒绝；既不改 cap，也不裁剪后预算。零 cap 是确定 timeout。

continuation 只支持有限系数的时间／预算仿射项与状态 `tanh` 项，在有限动作支持上有界。不接受任意回调，也不声称有限时长保证任意状态函数的指数可积性。正风险数值域要求 `rho>=1e-12`，`rho=0` 单独按物理期望计算；其余浮点适用域、门限和拒绝规则在协议固定。

物理核不按数值总质量重归一，不裁剪 CDF、生存量或积分。小风险采用解析恒等式 `E[exp(z)]=1+E[expm1(z)]`，另外验证原始两分支质量；它保留已知常数积分，不将错误质量强制调整到 1。风险倾斜权重除以指数矩是 CE 导数本身的定义。

独立 oracle 使用现有 mpmath 的 80 位精度：实根合法域的闭式、临界及有限时域超临界的正项不完全 gamma 矩展开、零风险闭式等待时长，以及随机折扣的交错变换级数。固定 40 阶并报告解析截断尾界；这些尾界与 SciPy 的误差估计均不是覆盖浮点舍入的严格区间证书。oracle 独立从输入字段计算 cap，按系数展开 continuation，不调用被测值函数或 cap 属性。

核只返回固定 law 的 value 导数。验证另对常值特例的 deadline、预算 cap 和 drift 完整重建有限差分，对照包含 timeout 转移和边界项的解析导数；不宣称实现一般 encoder、阈值、reset 或移动 cap 的自动微分。预算导数特例预先使用 `c_B=1,B=2.25`，使储备边界的机器算术可精确表示。

## 冻结与执行

先由 root 发布完整源码、核对远端字节，再用固定完整 commit 调用 `verify.py --published-commit COMMIT --output NEW_DIRECTORY`。导入核前校验 Git 中的三份源码与推导、源码 SHA、包版本；现有 NumPy 2.3.5、SciPy 1.17.0、mpmath 1.3.0，单 BLAS 线程。上限为 60 秒 wall、45 秒 CPU、1 GiB 地址空间，预注册 122 项检查。

目录和 `ATTEMPT.json`、`CASES.jsonl`、`RESULT.json` 使用新建语义。逐项保留实际值、参考值、误差及失败项；总记录绑定 Python／包版本、三个文件 SHA、固定 commit、CPU／wall 与峰值 RSS。失败或资源上限会保留已写记录，不覆盖、重跑或放宽门限。

本实现不连接真实 prefix 作业，不训练 actor 或生成器，不覆盖多 cell 相关噪声、无限 reset、一般动态 NDU 递归、四模态训练或全局最优证明。
