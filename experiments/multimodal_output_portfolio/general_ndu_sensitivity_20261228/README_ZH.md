# 一般标量 NDU 的连续参数敏感度：解析资格

本目录验证一个明确含 Z 依赖的标量 BSDE 的完整参数梯度。
它连接前向输入初值/动力学、后向 driver 和终端评价，补充固定 eta 的 entropic 训练公式。
数学条件、线性化 BSDE 与伴随恒等式见
[GENERAL_NDU_SENSITIVITY_ZH.md](../../../research/ndu_portfolio_audit_20261228/GENERAL_NDU_SENSITIVITY_ZH.md)。

## 被核验的模型

固定原始输入 x、Brownian 参考测度和有限 T，定义

\[
S_0=w x,\qquad dS_t=b\,dt+\sigma\,dW_t,
\]

\[
dU_t=-(r+\alpha U_t+\beta Z_t)\,dt+Z_t\,dW_t,
\qquad U_T=g\cos S_T.
\]

七个坐标依次为 `(w,b,sigma,alpha,beta,r,g)`。前向状态模拟与参数微分均使用同一个固定 Brownian 测度。
令 tau=T-t、kappa=b+sigma*beta、F(alpha,tau)=integral_0^tau exp(alpha*s)ds，则

\[
U(t,s)=g e^{(\alpha-\sigma^2/2)\tau}\cos(s+\kappa\tau)+rF(\alpha,\tau),
\quad Z(t,s)=-g\sigma e^{(\alpha-\sigma^2/2)\tau}\sin(s+\kappa\tau).
\]

F 在 alpha=0 时为 tau，其 alpha 导数为 tau²/2。实现使用连续延拓与小参数级数，避免在零附近消减。
状态全导数在固定 Brownian 路径上包含 `dS_T/dw=x`、`dS_T/db=T`、`dS_T/dsigma=W_T`。
driver 的显式参数偏导包含 `partial_alpha f=U`、`partial_beta f=Z`、`partial_r f=1`。

伴随乘子为 `Lambda_t=exp((alpha-beta²/2)*t+beta*W_t)`。
`adjoint_gradient()` 对终端全导数及伴随加权 driver 偏导分别积分，
用 48 点 Gauss–Hermite 处理各时刻的 Gaussian 边际，用 32 点 Gauss–Legendre 处理时间积分。
它直接使用解析 U、Z；这是敏感度参考模型，不是训练或离散求解未知 BSDE 的算法。

## 原始输入 law 与可优化参数

资格使用原始输入 `[-.8,.6]`、固定概率 `[.3,.7]`，外层目标明确选为线性平均 `E_mu[U_0(x)]`。
它不把一般 NDU 的 pre-input 聚合自动设为 entropic root；不同聚合器须单独定义并保留其导数。

对 driver/终端系数求导是数学敏感度核验，不授予改变外部目标的权限。
实际最大化固定 J 时，可优化的参数组由既有 objective/owner 合同规定；
不能通过任意放大 terminal scale 或改写 driver/成功标准来提高内部 utility 数字。
效用估计器参数应拟合固定外部观测，采用时保持相应目标、单位和版本语义。

## 资格设计

`qualify.py` 固定随机种子 281501，包含 48 组中等系数配置，
以及 alpha=0、+1e-12、-1e-12 与 beta=0、.6 的六组边界配置，共 54 组。
每组分别检查两个输入、全部七个参数，共 108 个输入/配置组合、756 个坐标：

- 解析梯度与独立伴随积分一致；
- 解析梯度与 root value 的五点有限差分一致；
- 固定输入 law 的线性梯度平均一致；
- 省略伴随乘子中 f_Z 的随机项作为错误消融，保留其实际偏差；beta=0 时该差别消失；
- alpha=0 连续延拓、非法时间与非有限时间拒绝。

资格输出记录所有配置、误差、源文件 hash、实际环境及耗时。
固定 F64 参考范围与残差阈值不构成统一有向舍入误差证明。
此模型不包含离散路由、真实 first-passage/reset、跳跃、未知过滤、最优策略的包络导数，或自然 decoder。

## 复现与保存结果

需要 Python 3 与 NumPy，从仓库根目录运行：

```bash
python -m experiments.multimodal_output_portfolio.general_ndu_sensitivity_20261228.qualify
```

新运行生成 `QUALIFICATION.json`。冻结本地结果另存为 `qualification_local.json`，
真实 Colab 原件另存为 `qualification_colab.json`。

## 实际执行与结果

相同两份科学源码分别在本地、独立隔离副本和 HeptaRuntime 的 Colab CPU 上执行。
三次均通过 54 组配置、108 个输入/配置组合及全部 756 个坐标检查。

| 项目 | 本地 | Colab |
|---|---:|---:|
| Python / NumPy | 3.12.16 / 2.3.5 | 3.13.18 / 2.4.6 |
| 最大伴随积分误差 | 6.66e-16 | 6.66e-16 |
| 最大五点有限差分误差 | 1.30418e-12 | 1.30418e-12 |
| 固定输入 law 的线性聚合误差 | 5.55e-16 | 6.66e-16 |
| 删除随机 f_Z 因子的消融最大误差 | 0.4131125181 | 0.4131125181 |
| beta=0 时消融差异 | 0 | 0 |
| 资格程序内部耗时 | 1.18546 s | 1.05416 s |

独立副本的资格内部耗时为 1.68297 s，其审阅和执行身份见
`INDEPENDENT_REVIEW_ZH.md` 与 `INDEPENDENT_REVIEW.json`。
独立审阅绑定的是补入本节之前的 README 版本；本节新增的云端数字由原始云端结果与 `CLOUD_VERIFICATION.json` 支撑，两份科学源的身份均保持不变。

Colab 的资格进程外部耗时为 1.27440 s，plan/execute/collect 三阶段实际合计 98.64330 s；
任务一次提交、收集三个预期产物后释放资源。运行时间不是训练时长或速度优势证据。
冻结原始公共回执中的 `kernel_submit_attempts=0` 来自 allocate 阶段快照；
同任务 bind/release 阶段均为 1，逐阶段澄清见
[RUNTIME_COUNTERS_ADDENDUM.json](../../../research/ndu_portfolio_audit_20261228/RUNTIME_COUNTERS_ADDENDUM.json)。
原回执字节未修改。

本地和 Colab 存在 25 个科学数值字段的浮点差异，最大绝对差为 1.48e-13；
逐项 `math.isclose(rel_tol=2e-12, abs_tol=2e-12)` 均通过。
`LOCAL_COLAB_COMPARISON.json` 保留实际差异、环境与耗时信息。
`CLOUD_VERIFICATION.json` 核对收集压缩包、结果原件、两份科学源及公共执行回执的身份。
这是已知解析 U/Z 的敏感度核验；一般非线性 BSDE 的数值训练误差、真实事件导数和自然多模态质量仍由相应实现另行检验。
