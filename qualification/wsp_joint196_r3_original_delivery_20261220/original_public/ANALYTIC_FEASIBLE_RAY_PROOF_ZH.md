# r3：失败后单方向解析可行修复的证明与冻结边界

## 事件身份

r2 的唯一 SLSQP 子进程被 SIGKILL 终止，监督器记录的 `timed_out=false`。原因没有得到内存或系统日志证据确认。r2 保留失败身份，其中间迭代从未成为 r2 候选。

r3 是显式建立的**失败后新保守修复算法**。科学问题仍是原 33 个设计世界、196 个 Q/Belief 头参数及 36,348 条原约束。它只从完整保存的 r2 `LAST_ITERATE.npz` 取 `x` 作为方向 $d$，以固定 reference 为起点，不继续 SLSQP，不训练，不重编译，不做数值步长搜索，也不主张全局或固定问题最优。

方向文件为 3,490 字节，SHA256 `fc3a2eaf35327d70aec6ddae274494fa14871bc3d0badb95fdb3c36c7e0f62e1`。已被动确认 `x` 和 `theta` 都是 196 个有限 binary64 数，且 `theta` 与 binary64 的 `reference+x` 逐字一致。这证明保存包完整；不证明那个中间点可行。原始输入、r2 编译物、比较模型、方向和事件记录都由独立清单冻结。

## 1. 逐约束化为一元凹二次式

把 $\theta(\alpha)=\theta_{\rm ref}+\alpha d$ 代入原始精确多项式约束。每个 slack 变为

$$
s_i(\alpha)=a_i+b_i\alpha-c_i\alpha^2,
\qquad a_i>0,\quad c_i\geq0.
$$

19,943 条动作比较约束来自同一有理 tanh 切线内近似。对某 hidden 行 $h$，令 $u=h^Td_B$，$v$ 是 witness 与 unsafe 的 Q 方向分数差，则

$$
a_i=k_i^{\rm exact},\quad
b_i=v+\beta_i g_{i,\rm mid}u,\quad
c_i=|\beta_i|u^2/10.
$$

16,404 条 trust 约束分别是 $1\pm\alpha u$。最后一条半径约束为

$$
16-\|r+\alpha d\|^2,
\qquad r=\theta_{\rm ref}-\theta_{\rm parent}.
$$

因此它的系数为 $a=16-\|r\|^2$、$b=-2r^Td$、$c=\|d\|^2$。算法保留全部原约束，不删行、不换 witness、不调 margin。

## 2. 不需要浮点平方根的半余量可行步长

当 $c_i=0$ 且 $b_i\geq0$ 时，该行不限制正步长；当 $c_i=0,b_i<0$ 时，取 $u_i=a_i/(-2b_i)$，则 $0\leq\alpha\leq u_i$ 保证 $s_i(\alpha)\geq a_i/2$。

当 $c_i>0$ 时，方程 $s_i(\alpha)=a_i/2$ 的正根是

$$
\alpha_i^*=\frac{a_i}{\sqrt{b_i^2+2a_ic_i}-b_i}.
$$

通过整数平方根在固定的 $2^{128}$ 网格上向上包络，得到严格有理上界 $U_i\geq\sqrt{b_i^2+2a_ic_i}$。取

$$
u_i=\frac{a_i}{U_i-b_i}\leq\alpha_i^*.
$$

故 $0\leq\alpha\leq u_i$ 仍保证半余量。源码还对每个构造出的有理边界直接验证 $s_i(u_i)\geq a_i/2$，失败立即停止。此处没有数值调参或候选筛选。

## 3. 同时保证对 parent 的头范数严格降低

记 $g=r^Td$、$q=\|d\|^2$。只有 $q>0,g<0$ 才进入构造。已被动确认该方向 $g\approx-0.00324073322740477<0$；使用的判断始终是精确有理比较。

范数平方改变量为 $2\alpha g+\alpha^2q$。若 $0<\alpha\leq-g/q$，该改变量至多为 $\alpha g<0$。

冻结算法选择

$$
A=\min\left(1,-g/q,\{u_i\}\right),\qquad
\alpha_{\rm target}=A/2.
$$

把 $\alpha_{\rm target}$ 转为 binary64；若舍入向上，只用一次 `nextafter` 向零取相邻数，保证实际步长 $0<\hat\alpha\leq A/2$。由每个 $s_i$ 的凹性，

$$
s_i(\hat\alpha)\geq\frac34 a_i>0.
$$

因此**理想精确射线**上的点同时具有严格约束余量及严格较小的头范数。该步长是保守构造，不声称最大可行步长或最佳射线步长。

## 4. 浮点候选与真实 Actor 是两道额外门槛

实际参数采用冻结数值 profile 下 binary64 的 `reference + alpha*x`。乘法及加法的舍入意味着它不一定精确位于上述有理射线上。因此，理想射线证明不直接充当浮点候选验收。

先把 196 个参数保存到 NPZ 并重载，确认逐字一致。随后调用**未改动的原始 `exact_check`**，重新计算全部原约束。验收要求所有比较、trust、radius slack 严格大于零，且相对 parent 的头范数严格小于 reference。任何失败均保留，不缩步重试。

通过这道门槛后才冻结完整 JSON checkpoint，并再次要求所有 binary64 参数逐字重载一致。最后只进行一次原 Actor 的 13,452 次状态调用和两个 law 共 66 次候选 DAG 求值，逐状态比较 reference，并同时保留 parent 与 v1 的差异。实际动作不安全或任意 reference 状态价值下降均判失败。旧 `validation` 世界也属于已暴露设计输入，没有独立 OOS 声明。

## 5. 固定执行与成本口径

本事件唯一一次解析构造、唯一一次独立完整候选 exact check、至多一次完整 Actor/DAG 验收。SLSQP 调用为 0，训练与网络反向传播为 0，新的世界和种子为 0，重编译为 0。全事件硬上限 900 秒，失败无自动重启。监督进程每 10 秒被动采样自己的子进程内存状态；采样不影响候选选择。

r1 与 r2 的失败成本继续累计，r2 被杀的 SLSQP 调用不会从总成本中消失。报告分开列出 196 头范数、固定 W1 列删除范数以及二者合成的全网络范数。即使通过验收，结论也仅是同一固定设计问题上的保守可行改进，不能改写为原 SLSQP 成功、传统训练对比胜出或当前 HeptaTrader 已改善。
