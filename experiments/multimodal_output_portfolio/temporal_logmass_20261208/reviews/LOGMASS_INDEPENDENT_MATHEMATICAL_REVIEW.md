# Log-complement 核的独立数学审查

## 结论

导入的 `sampled_hepta_torch_logmass_v4.py` 是一个有明确边界的数值域扩展：仅允许原来因 binary64 生存概率舍入为 1 而被拒绝的 `S_float=1, 0<F≤2^-54` 情形，使用稳定的负 `log(S)`；forward 的 Brownian bridge、interval-end reset 及原有 conditional-survivor transport 没有换成另一种生成 law。独立微分复核支持它的理想分布一阶公式。

**这不是所有尾部输入可用、机器层严格无偏、完整浮点误差界或全网络 temporal 训练资格。** 新 profile 仍须单独通过完整模型与原注册任务的资格；原实验失败不能被抹去。

## 已审阅的精确来源

本地导入目录：`cloud_evidence/runtime_existing/logmass/extracted/logmass-kernel`。

- 核文件：`source/experiments/multimodal_output_portfolio/joint_hepta_20261029/sampled_hepta_torch_logmass_v4.py`，SHA256 `2c66c672ca9713374d89b55c4035adb8fc5a465038c7ea14cc427a02be99fbc6`。
- `KERNEL_PROTOCOL.json`：语义 protocol hash `a451bf5bb9d6342dca6858f26f12160e9a588dd0fbeb254c0f04fdb1dc70e2c6`；此语义 hash 与文件 bytes hash 是两种身份，不能混用。
- `inputs/TERMS-004-EXCEPTION.json`：SHA256 `a889000bfbb1088a014bb6ca258dc442a4e041e280e2f2874df3065cf50e67e4`。
- `inputs/HIGH_PRECISION_REFERENCE.json`：SHA256 `8e4f65fd31236508d4772d2e274e0e44dc4edf2fcb42eaecf1a16ca67bf3edb3`。
- `scientific_result/RESULTS.json`：SHA256 `f97bad74f1bcffe3b518bc03fe548b61e6d7c35e8d0ad51e8fda93a189759531`，报告89次kernel API attempts、57次成功返回、32次预期拒绝、16个旧域逐字节相同检查。

上述 counts 是已导入的既有执行证据，不是本审查重新执行的模型实验。本次独立新增产物是 `logmass_mathematical_review.py` 与 `logmass_mathematical_review_result.json`，结果 SHA256 `2a8da45f40f8243c36399a855ebedb8cb13757fabb51adb7e1cc139a7121b380`。

## 1. 同一个 first-passage law

令 `x<b, σ>0, t>0`，`d=b−x`、`s=σ√t`、`m=x+μt`。令

\[
z=(\mu t-d)/s,\quad w=(-\mu t-d)/s,\quad A=e^{2\mu d/\sigma^2}\Phi(w).
\]

区间内 hit 概率与生存概率为

\[
F=\Phi(z)+A,\qquad S=1-F.
\]

对 `y<b`，未命中联合 endpoint 的 CDF 和 density 为

\[
K(y)=\Phi((y-m)/s)-e^{2\mu d/\sigma^2}\Phi((y-m-2d)/s),
\]

\[
k(y)=\frac{\phi((y-m)/s)}s
\left[1-e^{-2d(b-y)/s^2}\right].
\]

forward 先取 Gaussian endpoint，再以 bridge probability 决定是否 hit，和“先抽全局 `H~Bernoulli(F)`；hit 时 `V=reset`，未 hit 时按 `K/S` 抽 survivor”给出相同的 `(H,V)` 联合分布。两者不是相同的固定 Gaussian/uniform 路径参数化。代码的 `clamp_min(0)` 只把终点已到/越过 barrier 的 bridge probability 设为数学上正确的1，不是在截断未知损失或丢弃异常。

## 2. score 与 transport 的符号及作用

对任一参数 θ，global-H score 为

\[
\partial_\theta\log p(H)
=H\frac{F_\theta}{F}-(1-H)\frac{F_\theta}{S}.
\]

固定 survivor quantile `u=K(y)/S`，隐式求导给出

\[
\partial_\theta y
=-\frac{K_\theta(y)+uF_\theta}{k(y)}.
\]

hit 原子上的 reset pathwise 导数为1，其余 voltage transport 项为0。光有 survivor pathwise 项会漏掉各分支概率的变化；光有 hit score 又会漏掉 survivor 的连续 transport。

对足够光滑、可交换微分与积分的 payoff `rθ(H,V)`，正确一阶估计含直接/pathwise 导数以及 `r*score`。基线必须在整个 kernel draw 前可测；本轮 unreset Gaussian endpoint 是与 hit 相关的 auxiliary variable，不能随意作为 score baseline，也不能作为只声明保持 `(H,V)` law 的 critic 输入。

核实现中的六个 `Fθ` 也符合上式。例如利用 `φ(z)=exp(2μd/σ²)φ(w)`，可得

\[
F_d=-2\phi(z)/s+2\mu A/\sigma^2,
\quad F_\mu=2dA/\sigma^2,
\quad F_t=d\phi(z)/(st),
\]

并有 `F_x=−F_d`、`F_b=F_d`、`F_reset=0`。因此本次扩展没有偷换为 ordinary gate 或丢掉 barrier/duration 的 score。

## 3. 为什么新增 log-complement 支路合理

binary64 中 1 的直接前驱为 `1−2^-53`，两者中点为 `1−2^-54`。所以 `0<F≤2^-54` 时，精确 `1−F` 在 nearest-even 舍入下为1，但精确 `log(1−F)` 仍是负值，约为 `−F`。

实际异常向量的第29坐标，精确输入的高精度计算给出

\[
F\approx1.4826076502506079005\times10^{-17},
\quad\log S\approx-1.4826076502506079115\times10^{-17}.
\]

旧代码因为 `S_float==1` 直接失败。新代码允许该窄域，并以 `log1p(-exp(log F))` 保留负 logmass。`exp(log F)` 与直接 F 的浮点结果可能略异；原协议对此做了数值资格，没有把它当成精确实数恒等。

### backward 是理想 law 导数的浮点近似

新代码仍使用 `−Fθ/S_float`。在新增支路中 `S_float=1`。单看分母舍入，近似 `−Fθ` 相对精确 `−Fθ/(1−F)` 的相对误差恰为 F，至多 `2^-54`。这不包括 F 和 Fθ 自身的浮点求值误差。

因此不能称其为机器层“精确无偏”：如果在理想 Bernoulli law 下计算这个舍入 score 的平均，残差为 `F*Fθ`，而精确 score 的均值为0。其量级在该支路非常小，但“非常小”不等于通用的浮点/大条件数误差证书。custom backward 的目标也是理想 `(H,V)` 分布的一阶表示，而不是直接微分已舍入的 PRNG forward 程序。

## 4. 独立微分复核

新脚本不导入 Torch 核，不复用其显式 score/transport 微分表达式。它读取 exact binary64 hex，用整数比转为 mpmath 输入，在450位精度下：

1. 直接对 `log F` 或 `log1p(-F)` 做 `mp.diff`，取得六参数 score。
2. 直接微分归一化 survivor CDF `K/S`，再除以其 y 导数并取负，取得 implicit transport。
3. 与导入高精度参考比较，非零项的相对差要求小于 `1e-80`；零项必须精确为0。

9个针对性点包括 captured-29、普通 hit/survivor、三档 rare hit/survivor，最低 F 约 `1.18e-299`。全部通过。源档案 hash 执行前后不变；0次 Torch 调用、0个模型、0个 optimizer step、0个随机抽样。这是独立算式核对，不是对完整训练或所有尾部输入的统计资格。

复现：

```bash
python logmass_mathematical_review.py \
  --archive cloud_evidence/runtime_existing/logmass/extracted/logmass-kernel \
  --output logmass_mathematical_review_result.json
```

结果文件 create-only。已经存在的原结果不能覆盖。

## 5. 必须保留的开放边界

F 下溢为0、F 接近1造成生存消减、survivor CDF 上下尾、killed density 及 near-barrier helper 的原数值 guard 都仍存在。新增支路没有保证所有满足小F条件的 endpoint 都可通过其余 guard。

失败必须维持为失败，不能重抽、删点、clamp 输出或改 loss 的定义。即使标量核通过，完整递归计算图的 score reward-to-go、baseline filtration、action/codec/STOP 项、数值条件数和梯度方差仍须分别核实。

因此支持把该窄扩展作为**新身份的 temporal candidate**，保留既有固定步长、动作、模型、目标与注册数据/seed，并在整模型资格通过后执行原任务清单；不支持把旧失败 run 改写成成功，或将此资格等同于更高模型质量。
