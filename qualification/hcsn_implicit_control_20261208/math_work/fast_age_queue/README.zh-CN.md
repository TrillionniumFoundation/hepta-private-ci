# 完整 refractory FIFO 的等价观测优化

日期：2026-12-08。此实现继承并校验已封存的 `neuron.Network`，不更改原网络源码、166 个参数、active FV、physical reset、初始化、gains、拓扑或 readout。没有训练数据或任务训练。

**当前状态：** NumPy 的队列代数、完整 hit 脉冲基响应和长时 FP32 检查通过；Torch 代码只完成静态编译检查，本地环境没有 Torch。完整网络前向/所有参数与 input 梯度、独立 dense oracle 及实际 GPU profile 的资格脚本已提供，云端执行前不宣称这些检查通过或取得速度提升。

## 1. 原离散状态与正确索引

设 age 数为 m，`dt=tau/m`。原源码的 `age[...,j]` 是剩余等待时间

\[
s_j=(j+1/2)\Delta t,\qquad j=0,\ldots,m-1
\]

上的质量。令 a_j^t 为第 t 步开始时的状态，h_t 为本步新事件的质量（已乘 dt），则

\[
r_t=a_0^t,\quad
a_j^{t+1}=a_{j+1}^t\ (j<m-1),\quad
a_{m-1}^{t+1}=h_t.
\]

初始 age 全零，所以

\[
r_t=\begin{cases}0&t<m,\\h_{t-m}&t\ge m.\end{cases}
\]

这不是 rate 与 mass 的混用：`_law_step_release` 返回的 hit 与原 `law_step` 一样，等于 `dt*(2D/dx²)*active[...,0]`；release 也是质量，直接注入新坐标下的 reset deposition。

Python ring FIFO 有 m 个 Tensor 槽。第 t 步先读取 `fifo[t % m]` 为 release，再将本步 h_t 写入同一槽。T 步结束后，逻辑 age 顺序为

```python
pointer = T % m
age = stack(fifo[pointer:] + fifo[:pointer], axis=-1)
```

T<m 时前面自动是尚未覆盖的初始零槽；T 恰好是 m 的倍数时 pointer=0。这些分支都已用 dense shift oracle 与全部 hit 脉冲基响应核查。

## 2. 两个量只是完整 FIFO 的线性观测

原 local fields 中，只需要

\[
M_t=\sum_j a_j^t,\qquad
W_t=\sum_jw_j a_j^t,\qquad w_j=e^{-rs_j}.
\]

所以原 age 部分可以精确重写为

\[
\mathrm{Call}_{age}=
\frac{U(a)W-I M}{S_C},\qquad
\mathrm{Risk}_{age}=A_{norm}\psi(a)W.
\]

原 active 观测 `active @ active_call` 和 `A_norm*(active @ active_psi)` 完全保留。U(a)、I、A_norm、ψ(a) 仍由同一瞬时 QVI 合同求值；frozen arm 的 pricing boundary 仍固定为原中点。

由 `w_{j-1}=exp(r dt) w_j` 直接得到

\[
\boxed{M_{t+1}=M_t-r_t+h_t,}
\]

\[
\boxed{W_{t+1}=e^{r\Delta t}(W_t-w_0r_t)+w_{m-1}h_t.}
\]

其中 `w_0=exp(-r dt/2)`、`w_(m-1)=exp[-r(tau-dt/2)]`，正是原 midpoint wait 数组的两端。正号 `exp(+r dt)` 是剩余时间减少带来的价值增长；不能写成负号。

**没有把状态闭包成 M/W。** 完整 FIFO 中每个 hit Tensor 都保留，因为下一次 release 不能由 M/W 唯一决定。对 m>=3，取前三档扰动

\[
z=(w_1-w_2,\ w_2-w_0,\ w_0-w_1,\ 0,\ldots),
\]

则 `sum(z)=sum(w*z)=0`，但 z_0≠0。向正的 age 分布加足够小的 εz，M/W 不变而下一步 release 改变。这说明删掉 FIFO 会改变数学模型；当前实现没有这么做。

## 3. 周期重算与浮点误差

实数运算下，以上递推与每步整数组 shift/reduction 完全等价。FP32 下不能让 W 递推无限持续：其误差乘子为 `exp(r dt)>1`，还存在已存储 wait 值并非逐位精确几何级数的误差。

令 α 为浮点存储的 `exp(r dt)`，w_j 为原 buffer；定义

\[
\varepsilon_g=\max_{1\le j<m}|\alpha w_j-w_{j-1}|.
\]

即使暂不考虑加减乘舍入，递推相对 stored-weight dense sum 的一步误差也包含

\[
\sum_{j=1}^{m-1}(\alpha w_j-w_{j-1})a_j,
\]

其绝对值<=ε_g M。再以 γ_n=`nu/(1-nu)` 表示标准浮点运算界、u 为 unit roundoff，对有界质量可写成

\[
|e_{t+1}|\le \alpha(1+\gamma_5)|e_t|
+\varepsilon_g M_{max}+\varepsilon_{round}.
\]

不重算会累积到约 `exp(rT)` 的放大；这与原 dense FIFO 的有界线性观测不同。

因此每 m 个 completed steps 从完整 FIFO 重新计算 M/W：

```python
age = torch.stack(fifo, dim=-1)  # 此时 ring pointer 恰为 0
M = age.sum(-1)
W = (age * wait).sum(-1)
```

一次周期的精确误差放大因子仅为

\[
e^{r\Delta t m}=e^{r\tau}=e^{0.05}\simeq1.051271.
\]

包含运算舍入时，相应因子为 `exp(r tau)*(1+gamma_5)^m`；重算本身还有约 γ_m 的 dot/reduction 误差。故每段只累积 O(m u) 的局部观测误差，不会把这一递推的误差连续放大到 `exp(rT)`。M 也周期重算，避免长期加减漂移。

这只控制**给定 hit 序列的 age 观测计算**。优化后的观测经反馈会影响整个非线性网络；不能据此声称全网络长时 FP32 差异独立于 T。完整网络差异由单独云资格检查。

### 3.1 不截断梯度

FIFO 保存原 hit Tensor；Python list assignment 只替换引用，没有原地修改 Tensor storage。周期重算直接由这些 Tensor 做 stack/sum，**没有 detach、`.data`、外部 NumPy 转换或截断反传**。

重算会改变计算图的表达式，但在实数代数中是同一函数。因此其所有权重和 input 导数相同。每个旧 hit 对后续 release 和观测的依赖仍在；`qualify_cloud.py` 的随机目标同时包含 logits 和最终 active/age/escape，对最终完整 FIFO 的梯度也作比较，避免只检查 head 而漏掉 delay line。

## 4. 原 active law 和 physical reset 保持

`_law_step_release` 的 active flux、两端吸收、escape、event mass 及操作顺序与封存 `law_step` 相同；唯一接口变化是把 `age[...,:1]` 换成 FIFO 取出的 `release[...,None]`。

注入仍然使用

\[
\text{reset_deposition}(b+\Delta t\,\dot b),
\]

所以在 end-of-step physical frame 中 reset 一阶矩仍是固定 a。没有回退到旧边界注入，也没有删除完整概率 law。

`memory` arm 直接调用 `super().forward(...)`。所有 trainable 名称、参数数量、buffer schema 和 readout 都保持；源加载时校验原 `neuron.py` 的 SHA256，若 Python 已导入不同版本的同名 module 就拒绝。

诊断中的累计 `minimum_probability` 可由每步 active 最小值、新 hit 最小值及初始尚未释放的零槽精确取得，因为旧 age 只是这些已经见过的数值的移动。无需每一步再遍历全 FIFO。

`maximum_mass_error` 使用递推 M，实数意义与原式相同，但浮点数值不保证逐位等于每步完整 age sum。输出同时提供 `final_true_mass_error`、两项最大 rebase discrepancy 及最终 FIFO/observer discrepancy，避免把 observer 自洽当作完整 law 的精确质量检查。

## 5. 已运行的 NumPy 资格

`qualify_numpy.py` 不导入 Torch。比较独立 dense age shift/reduction 和 ring 递推；测试 m=1/8/32/128 的初期、整周期、跨周期和部分终止帧。用每个时刻的 impulse basis 检查整个线性 hit→release/M/W 映射，而不仅测试一个随机轨迹。

每个 long case 有 32,768 步，synthetic hit mass<=`1/(2m)`，使真实 refractory mass<=1/2。结果见 `NUMPY_RESULTS.json`：

| FP32 long case | m=8 | m=128 |
|---|---:|---:|
| 最大 M 误差 | 1.49e-7 | 3.87e-7 |
| 最大 W 误差 | 1.79e-7 | 2.24e-6 |
| release / 最终 FIFO 误差 | 0 / 0 | 0 / 0 |
| 无 rebase 首次 W 误差>1e-3 | 第 1198 步 | 第 8851 步 |
| 无 rebase 首次非有限 | 第 16499 步 | 本次未溢出 |
| 无 rebase 最大有限误差 | 3.40e38 | 11.77 |

所有预注册 gate 通过。该负对照说明重算是数值稳定性的实质要求；没有仅凭解析恒等式默认长期 FP32 等价。

## 6. 云端完整资格与同批 GPU profile

运行入口：

```bash
python math_work/fast_age_queue/qualify_cloud.py --device cuda --profile
```

该脚本只生成 synthetic inputs / cotangents / profiling labels，完全不读取训练数据集。它包含：

- FP64：qvi/frozen/memory 的原版与 fast 全可观察输出；32/128 age 的细网格 cases；全部 166 个参数和每个 input 项的梯度对比。
- FP32：**同 batch256×80** 的原版/fast 可观察输出和全部参数/input 梯度对比。
- 独立 dense NumPy oracle 的 qvi/frozen/memory 全字段对比。
- 1/7/8/9 步的初始/周期/部分帧检查；active update 与 fixed physical reset 的专门对比。
- 2048 步 FP32 的完整网络字段、概率正性和质量诊断。
- cut 下的 input→upper logits 梯度精确为零检查。

资格失败时保留失败文件并退出，**不继续 profile 或训练**。实际 profile 为同一 GPU runtime、相同参数和 inputs，包含原版与 fast 的 batch256×80，以及 batch4 的 8/32/128 age 对照；记录 CUDA 同步后的 wall time、peak allocated memory 和独立 untimed 的 autograd saved-tensor 统计。

`saved_tensor_accounting` 的 payload bytes 可能重复计算同一 storage，因此另外记录 unique storage bytes；真实 CUDA peak 又是第三个量，不能互相替换。报告 ambient allocations，避免把运行环境已有张量误记为单一模型开销。

**没有“必须更快”的门槛。** 小 age 数时，新增的标量递推或 Python 管理开销可能抵消节省；profile 必须保留实测 slowdown。没有实际云结果之前，不给速度或显存改善数字。

## 7. 复杂度与范围

原版每步构造/移动 age 数组并形成两组 age 价格乘积，age 相关工作和反传保留量可达 `O(T*B*C*m)`。当前每步 FIFO slot、M/W 和 age 观测为 `O(B*C)`；每 m 步重算一次 `O(B*C*m)`，摊销后仍为 `O(T*B*C)`，另保留 `O(B*C*m)` 的真实 FIFO。

这只减少 **age 部分**。full BPTT 仍保留全部时间的 b/active 动力学依赖，active FV 的 `O(T*B*C*G)` 计算和存储没有消失；没有把整个网络宣称为常数内存，也没有获得 SNN 的稀疏事件执行优势。

此优化仅适用于封存网络的固定 midpoint exponential wait 核和初始零 refractory law。不能任意把 wait buffer 改成非几何核后仍套用该递推；那需要另行推导。原接口没有外部 initial age 或 recurrent-state 输入，本实现没有新增这些未经验证的能力。

当前文件中的数学与局部数值资格支持进入完整云资格。若通过，也只证明同一个有限离散模型的更经济实现；不改变局部 frozen-QVI 与全网络外部任务最优性之间的研究边界。
