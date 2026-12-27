# Gaussian 双通道与固定 H 历史恒等式：开发核对

本目录新增连续群体推导见 [QVI_MEANFIELD_RESET_ZH.md](QVI_MEANFIELD_RESET_ZH.md)，验证脚本为 [verify_gaussian_channels.py](verify_gaussian_channels.py)。本次核对没有训练、优化器调用或自洽反馈求解；它检查推导中的局部 Gaussian 公式和一个可以独立求解的常边界 renewal 特例。

## 方法与实际结果

48 个固定参数点覆盖 4 个 Gaussian 均值、3 个标准差、2 个正 λ 和 2 个正 gain。脚本以 80 位 mpmath 计算推导闭式，再用 SciPy 对正半轴的原始观测函数独立求积。均值导数的求积直接微分 Gaussian density；它没有调用闭式导数或手工添加边界项。因此这一对照能够检出 Risk 公式遗漏阈值项的问题。

| 核对 | 比较数量 | 最大绝对误差 | 状态 |
| --- | ---: | ---: | --- |
| Call/Risk 的值及 Gaussian 均值导数 | 192，来自 48 个参数点 | 1.7763568394002505e−15 | 全部通过预设混合容差 |
| 自由 Gaussian 历史与 killed-cohort 历史 | 30，2 个漂移×5 个终时×3 个观测 | 5.775935285612377e−14 | 全部通过 2e−9 绝对容差 |
| 其中 active+refractory 质量恒等式 | 上述 30 项中的 10 项 | 2.220446049250313e−16 | 全部通过 |
| 吸收源小时间端点极限 | 6，2 个漂移×3 个观测 | 详见原数组 | 全部通过 3e−7 容差 |

历史对照用两种漂移 μ=−0.3、0.2；固定边界与固定绝对 H。事件密度由继承的常系数 first-passage 加固定正 delay 的有限 renewal 和直接得到，而非用待验证的 Gaussian 历史反求 J。一侧把初始、全部吸收、全部固定 H 再生的自由 Gaussian 项相加；另一侧把各 cohort 的 killed transition kernel 相加。两种展开所得 Call、Risk、active 质量相符。它们共用已经由独立半轴求积检验过的 Gaussian 弱读出；没有把这两种展开说成两个独立统计数据集。

Risk 均值导数必须包含 `φ(m/v)/v`。将该项删去，在本固定参数网格中最大误差为 **1.7603266338214973**。这个错误的数量级远大于完整公式的数值误差，说明普通内部导数不能代替截断观测的边界贡献。

## 两轮原件与端点修正

第一轮 `gaussian_run_001` 的 192 项局部比较和 30 项历史比较全部通过，科学段约 1.026995529 秒。随后静态审阅发现辅助函数在吸收端点 t=0、gap=0 的直接返回值没有显式写出历史积分所需的一侧极限。该点未被当时的 Gauss–Kronrod 内点求积采样，所以原历史结果并未依赖错误端点值。

第二轮保留原有参数网格、容差和结果，明确设置吸收端点的 mass/Risk 为 1/2、Call 为 0，并新增 6 项小时间极限核对。科学段约 1.055196598 秒。reset 端点继续使用正间距处的实际特征值。两轮 source snapshot、先写入的冻结身份、原始数组、汇总及逐文件 manifest 全部保留，没有覆盖第一轮文件。

原件包为 [gaussian_channel_development_v1.tar.gz](evidence/gaussian_channel_development_v1.tar.gz)，文件身份与两轮汇总见 [GAUSSIAN_CHANNEL_DEVELOPMENT_REVIEW.json](evidence/GAUSSIAN_CHANNEL_DEVELOPMENT_REVIEW.json)。当前脚本 SHA256 为 `fc4c58a32941a4b0e2b23713244998a1ab7ce58e9ea0db413af8ee80248f7ef0`。原件包 SHA256 为 `64e5184f1d5d5de6c98c7ba0849b384abcc367611581c63ddcad84ceac677dc0`。

## 复现范围

从仓库根目录运行：

```bash
python3 research/hcsn_boundary_only_20261219/theory_dynamic_v1/verify_gaussian_channels.py /absolute/path/to/a/new/result-directory
```

输出目录必须不存在，脚本先保存源码副本和运行身份，再执行固定比较并保存全部结果。运行依赖 NumPy、SciPy、mpmath；原件中的 `freeze.json` 记录实际版本。时间仅是本机小型开发核对的科学段墙钟，不含用户已有数据获取或整条产品执行链，不能用于训练加速比。

本结果没有验证一般非仿射 moving-boundary solver、自洽连续反馈的数值收敛、完整连续伴随、固定绝对 reset 网络的任务训练或 HIA 执行。特别是 binary64 历史辅助函数仅在声明的温和参数网格上使用；80 位参考值与局部正确性不能替代极端 Gaussian 尾部和相消的统一误差控制。
