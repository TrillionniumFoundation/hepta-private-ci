# 固定边界 Brownian first-passage 写入信用

本模块把“窗内是否曾触达边界”直接作为写入事件，学习线性 drift 权重。每段从固定正距离开始，第一次触边后该段停止，下一时钟重新初始化膜距离；只有最后写入的符号跨段保存。它与此前 Gaussian-score gate 的模型身份不同。

输入仅含 features、固定 distance/sigma/window、候选符号和最终 label。训练不使用实际触边时间、潜在路径、真实写入历史或生成权重。

## 交付

- first_passage.py：稳定触边概率、hit/survival 停时矩、最后写入前后向、观察梯度与完整 EM。
- check.py：80 位高精度、独立密度积分、历史枚举、EM 单调性及五点有限差分。
- PROOF_ZH.md：密度比、充分统计、ν=0 极限、数值域、证明与不适用范围。
- CHECKS_MAIN.json：实际验收，包含环境和源码摘要。
- EXECUTION.json：原始执行观察的公开状态投影。

## 实际通过的核查

| 核查 | 结果 |
| --- | --- |
| 121 个 (z,u) 高精度对照 | hit 相对误差 ≤1.797e−14；survival ≤1.622e−14 |
| hit 条件时长 | 最大相对误差 2.516e−14 |
| survival 条件位移 | 最大尺度化误差 6.945e−14 |
| 独立 hitting-density / killed-kernel 积分 | 12 组，最大误差 1.227e−29 |
| 不同 σ/τ 尺度 | 最大相对误差 2.501e−15 |
| 最后写入历史独立枚举 | 36 条匹配标签的历史；最大后验矩误差 2.776e−16 |
| 20 次完整 EM | 每步观察目标下降；14.9695677674 → 13.2983406484 |
| 3 个迭代点的五点有限差分 | 最大相对尺度误差 3.711e−11 |
| 非法或域外参数 | 9 例全部拒绝 |
| 最终目标值 / 梯度溢出 | 2 类输入、3 个 API 调用全部显式拒绝 |

全部是小型合成数学核查，没有扩大训练 benchmark 面板。本轮整套核查耗时 3.044 秒，不是加速证据。stderr 为空，退出码 0。依赖 NumPy、SciPy、mpmath；主验收为 macOS arm64、NumPy 2.0.2、SciPy 1.13.1、mpmath 1.3.0。

## 复现

结果输出必须尚不存在：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python -B check.py --out CHECKS_REPLAY.json
```

固定边界背景见 [He–Xiong 作者版本](https://www.princeton.edu/~wxiong/papers/rollover.pdf) 式 (1)、附录 (A1)–(A2)。停时 EM 与独立 clock restart 是这里新增的具体学习模型，并非论文给出的神经网络或训练算法。

## 数值和方法合同

z=distance/(sigma*sqrt(window))，u=drift*sqrt(window)/sigma。当前 FP64 实现只接受 1e−8≤z≤12、|u|≤8；正的 distance/sigma/window 各在 [1e−12,1e8]、|drift|≤1e12。端点证据至少 1e−200。非法值和域外值拒绝，不把裁剪后结果当作原模型。

ν=0 的奇点可去。实现用 erfcx Mills 积分和正 divided difference，避免 (B−A)/ν；小区间用到 13 阶奇导数的有限展开。较小概率单独计算并保留其 log。概率归一化、后验归一化、时长范围均重新核对。实数恒等式、有限展开和 FP64 实测精度分别陈述，没有机器算术的形式化证明。

M 步最大化固定条件下的完整辅助目标，但时间矩导致加权法矩阵每步改变，不能沿用 Gaussian-score EM 的一次 Cholesky 缓存结论。没有速度胜出或全网 BP 替代声明。

## API overflow 防护修复与历史快照

当前源码为独立审查后的 API 防护修正版。有限输入不保证中间求和或二次项在 FP64 中仍然有限：两条 1e308 特征可在合法零 drift 下使梯度求和溢出；零特征和巨大有限权重可使 ridge 目标项溢出。objective() 与 objective_gradient() 现在在返回前检查最终目标值及梯度，非有限结果抛出 ArithmeticError。局部屏蔽溢出警告只用于将这种失败转成明确异常；不裁剪、不返回替代数值。

新增两个微型回归用例：梯度求和溢出，以及 ridge 目标溢出。后者分别覆盖 objective() 和 objective_gradient()，因此共验证三个拒绝调用。没有增加训练面板或修改模型、矩公式、EM 更新及正常数值域。当前 121 个高精度点、12 组独立积分、36 条历史枚举、20 步 EM 及有限差分结果与初始快照逐项完全一致。

修复前的全部 7 个文件和原 DELIVERY.json 逐字节保存在 evidence/initial_snapshot/；SNAPSHOT.json 记录其字节数和 SHA256。该子目录是历史证据，旧验收不代表当前源码。当前 CHECKS_MAIN.json、EXECUTION.json 与根 DELIVERY.json 对应修复后的实际重跑；公开执行记录保留新原始观察摘要和初始观察摘要，原始私有执行记录仍留在原任务私有目录。这里没有发布运行路由或新增 issuer 身份。

## 仍未闭合

此实现只学习 drift。可学习自由边界、diffusion、观测窗，以及一般 moving boundary、窗口内反馈或多次放电，都需要新的后验或辅助目标。已知线性移动边界是可通过显式 drift 变换处理的特例。本模块未把两个金融价值通道组成完整神经元，未训练多模态 encoder/backbone。

ν=0、distance=sigma*sqrt(window) 时触边概率是 0.3173105，终点 Gaussian tail 是 0.1586553；混用两者会使该例的事件概率错一倍。
