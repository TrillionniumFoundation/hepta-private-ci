# Encoder 初值与 NDU 控制：条件误差界及有限模型资格

本阶段把“输入经过 encoder 后仍足以支持最优输出组合”写成受控状态抽象条件，并实际检查其实现。原始输入信息可以作为完整状态中的不可变坐标，抽象系统保留编码、可观测生成进度以及精确预算。该构造适用于初值编码，但不能由重建误差小直接推出控制误差小。

## 数学结果

沿用 `moment_ndu_risk_20261229` 的完整后继方差 profile：

\[
T_r(Y)=H^{-1}\!\left(\mathbb EY+\Delta r-\beta\Delta
  \left[\sqrt{1+\operatorname{Var}(Y)/\Delta}-1\right]\right),
\quad H(u)=(1+\Delta\rho)u+\Delta\lambda\log\cosh u.
\]

令 \(C=[1+\Delta(\rho-\lambda)]^{-1}\)。在宽度为 \(D\) 的共同值域内，\(\beta D\le1\) 保证单调性和 \(C\) 倍上确界稳定性，不要求离散概率有统一正下界。对耦合后继 law 的扰动，得到

\[
|T_r(v(Z))-T_{\widehat r}(v(\widehat Z))|
\le C\left[(1+\beta\sqrt\Delta)L W_2(P,\widehat P)
  +\Delta|r-\widehat r|\right].
\]

若终值、逐动作奖励、受控后继分布分别满足统一误差界 \(\varepsilon_G,\varepsilon_{r,t},\varepsilon_{P,t}\)，并精确保留合法动作和资源约束，则

\[
E_H=\varepsilon_G,\qquad
E_t=C_t\left[E_{t+1}+\Delta_t\varepsilon_{r,t}
 +(1+\beta_t\sqrt{\Delta_t})L_{t+1}\varepsilon_{P,t}\right].
\]

完整与抽象最优价值之差至多 \(E_t\)；把抽象最优策略应用于完整系统时，其策略损失至多 \(2E_t\)。证明也要求抽象状态在线可计算、两系统使用同一 driver 和已证明保持的共同值域。完整证明见 `THEORY_ZH.md`。

## 实际运行

独立审阅全部源码和证明后，按 `SOURCE_FREEZE.json` 固定的文件执行一次本地资格运行。该运行属于小型 CPU 实现检查，未申请训练资源。

| 项目 | 实测 |
| --- | --- |
| 科学执行次数 / 训练步数 | 1 / 0 |
| 有限控制模型 | 36，全部通过 |
| 完整状态 / 抽象状态每层 | 32 / 16，预算均为 0–3 |
| 时域 / 输入信息扰动 | 1、2、4 / 0、0.01、0.05、0.15 |
| 耦合检查 / 独立标量求根 | 64 / 128 |
| 独立运输线性规划 | 16，含零质量原子 |
| 最大独立求根误差 | 4.440892098500626e-16 |
| 最大运输成本差 | 5.551115123125783e-17 |
| 最大运输边际残差 | 8.326672684688674e-17 |
| 最大有限模型隐式残差 | 2.220446049250313e-16 |
| 科学运行 / 进程墙钟 | 8.654620320005051 / 10.328440180994221 秒 |
| 资源 | 单核 affinity、BLAS 1 线程、512 MiB 地址空间上限、30 秒时限 |
| 环境 | Python 3.12.16，NumPy 2.3.5，SciPy 1.17.0 |

保留全部 36 个模型、180 个值与策略数组，以及每个时点的误差和界。充分抽象的 9 个模型中，最优值差最大为 2.220446049250313e-16，策略损失为零。其余模型包含压缩导致的非零策略损失；这里只检查误差界覆盖，不把较小观测损失当作自然 encoder 的性能结论。

单步丢失输入 bit 的反例给出：完整信息价值为 0；常数编码后的价值为 -0.45090918933465274。该反例说明后续求解精确并不能补回 encoder 已丢失的任务信息。

## 复现与适用范围

在仓库根目录运行：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
PYTHONDONTWRITEBYTECODE=1 python -m \
experiments.multimodal_output_portfolio.encoder_abstraction_20261229.qualify \
--output-dir /absolute/new/output-directory
```

输出目录必须不存在；程序首先核对源文件和固定 moment 模块身份。上面的科学入口可由资源管理器施加运行回执中的 affinity、内存和时间限制。`RUN_RECEIPT_LOCAL_V1.json` 保存实际执行参数、返回码、资源实测与产物哈希。

自然文本、图像、语音和视频 encoder 是否满足这些统一误差条件仍需独立识别与验证。这里的完整方差 NDU 不替代不完备创新基上的一般 Z driver，也没有给出连续时间离散收敛或统一浮点舍入证明。修改 encoder、decoder 或真实受控转移后，需要重新评价相应界。
