# 冻结生成器的 harmonic actor 倾斜路径：独立推导与有限预算审查

日期：2026-12-08。范围：有限时域、冻结生成核、固定 STOP 边界、正 continuation utility。本文是独立数学审查与纯有理数参考，未调用神经网络、随机采样、优化器或远端 provider。完整源码/资格协议与真实神经运行应另外准入。

## 1. 适用范围与直接结论

根代理提出的辅助路径公式和共享总候选预算采样器成立。可进一步收紧：若 continuation critic 满足统一对数误差不超过 `ε`，则**包含 live edges 和 kill 原子的整个转移核**的 TV 距离不超过 `tanh(ε/2)`，无需再加一个单独的存活概率误差。此常数在即时效用为零时可达到。

有限总预算 `R` 的采样器每个访问状态最多调用原生成核 `R` 次；路径最多 `H R` 次。截断把部分本应存活的质量转给 kill，具有精确误差公式。它是有界偏差的 actor 梯度辅助法，不是原策略的部署输出分布，也不是有限预算下的无偏 exact NDU 梯度。

这些结论只允许 actor 参数变化。encoder、生成器、状态构造、环境核、流效用、折扣、可行动作集合与 STOP 边界均固定。native actor 的 full-public observation 含高斯 voltage，不应无条件套用统一有界 score 假设。本文另给需要二阶矩条件的误差界。

## 2. 假设与符号

状态包含使原生成过程 Markov 的全部信息。时域 `t=0,...,H`，初始状态固定。有限状态/动作时以下所有操作为有限求和；标准 Borel 空间时需相应可测核、可微性、可积性与微分交换条件。

在非 STOP 节点，设

\[
\nu_t(a,s'\mid s)=\pi_\phi(a\mid s)K_t(s'\mid s,a),\qquad
q_t(s)=\int\frac{\nu_t(da,ds'\mid s)}{U_{t+1}(s')},
\]

\[
U_t(s)=i_t(s)+\frac{\beta_t(s)}{q_t(s)},\qquad
i_t(s)\ge0,\quad\beta_t(s)>0.
\]

`i`、`β` 在同一状态不依赖所选动作，且不直接依赖 `φ`。它们可以随真实状态变化；这种变化已由固定核 `K` 的后继状态表示。终端与 STOP utility 固定且正。若 `β=0,i>0`，该节点梯度为零，可单独立即 kill；下文采样公式使用 `β>0`。

策略在固定可行支持集上严格为正且可微，或采用已证明的“零质量方向导数也为零”的局部边界约定。若零概率动作的方向导数非零，仅用 log-score 会漏掉其贡献，本文公式不适用。

定义

\[
P_t(da,ds'\mid s)=\frac{\nu_t(da,ds'\mid s)}{q_t(s)U_{t+1}(s')},\qquad
\kappa_t(s)=\frac{\beta_t(s)}{q_t(s)U_t(s)}
=\frac{\beta_t(s)}{\beta_t(s)+i_t(s)q_t(s)}\in(0,1].
\]

`P_t` 为概率核。辅助 killed kernel 的 live 部分为 `κ_t P_t`，其余 `1−κ_t` 进入无后续奖励的 kill 原子。固定 STOP 节点直接结束。

## 3. actor 路径恒等式及 kill 的必要性

固定状态求导，记 `g_t=∇_φ log U_t` 与 `S_t=∇_φ log π_φ(a|s)`。由

\[
\nabla q_t
=\int\frac{\nu_t}{U_{t+1}}(S_t-g_{t+1}),
\]

可得

\[
g_t=\kappa_t\int P_t(g_{t+1}-S_t).
\]

终端/STOP 的 `g` 为零，对有限时域递推即

\[
\boxed{\nabla_\phi\log U_0
=\mathbb E_{\kappa P}\!\left[-\sum_{\text{alive returned edges}}S_t\right].}
\]

因此只有**存活且实际返回的 edge**计入负 actor score。被拒绝的 proposal、导致 kill 的 accepted proposal 均不计为 actor reward。它们的真实计算成本仍须完整计费。若忽略 kill，把所有 `P` 路径的负 score 相加，即遗漏 `κ`。

精确反例：一个二动作节点，高动作概率 `α=2/5`，两个后继 utility 分别为 `1,2`，`i=β=1/2`。此时 `q=4/5,U=9/8,κ=5/9`。正确 `∂_α log U=25/72`，忽略 kill 得 `5/8`。本参考另外检查 8 个同类参数点。

这里只把 `−score` 当作估计量求均值；不再对辅助采样器自身的随机选路作第二次反向传播。critic 应冻结/stop-gradient。对 generator/encoder 参数求导还需完整 transition/path/score 项，不能由此推出 value-only critic 足够。

## 4. critic 近似必须重算局部聚合器

对后继状态使用正 critic `V`，并假设

\[
m\le V(s')\le M,\qquad
|\log V(s')-\log U(s')|\le\varepsilon.
\]

定义 `q̄=E_ν[1/V]`，并重新使用 `Ū=i+β/q̄`，从而

\[
\bar P=\frac{\nu}{\bar q V},\qquad
\bar\kappa=\frac{\beta}{\beta+i\bar q}.
\]

不能拿任意当前节点 critic `V_t` 写成 `β/(q̄ V_t)`；它未必小于等于一，也未必满足该辅助路径恒等式。

### 4.1 整个 killed kernel 的 sharp TV 界

采用 `TV(μ,ν)=½‖μ−ν‖₁`。令

\[
z=e^\varepsilon,\quad l=z^{-1},\quad u=z,\quad
r=U/V\in[l,u],\quad h=E_P[r]=\bar q/q,\quad c=iq/\beta\ge0.
\]

则 `κ=1/(1+c)`、`κ̄=1/(1+ch)`、`P̄=rP/h`，完整 TV 为

\[
D=\tfrac12\left(|\kappa-\bar\kappa|
+E_P\left|\kappa-\frac{\bar\kappa r}{h}\right|\right).
\]

固定 `h` 后，绝对值为 `r` 的凸函数，故将 `r` 质量移到端点 `l,u` 且保持均值只会增大右式。端点高质量为 `(h−l)/(u−l)`，低质量为 `(u−h)/(u−l)`。

若 `h≥1`，则 `κ̄≤κ` 且低端 live 差为负。若高端 live 差也非正，则

\[
D=\kappa-\bar\kappa
\le\frac{\sqrt h-1}{\sqrt h+1}
\le\tanh(\varepsilon/4).
\]

否则存在一正一负的 live 差，此时 TV 等于低端的负质量：

\[
D=\frac{u-h}{u-l}\left(\frac1{1+c}-\frac l{h(1+ch)}\right).
\]

括号对 `c` 的导数为 `−1/(1+c)²+l/(1+ch)²≤0`，故最大值在 `c=0`。

若 `h≤1`，则 `κ̄≥κ` 且高端 live 差为正。若低端也非负，完全类似有 `D≤tanh(ε/4)`；否则

\[
D=\frac{h-l}{u-l}\left(\frac u{h(1+ch)}-\frac1{1+c}\right),
\]

其括号导数为 `−u/(1+ch)²+1/(1+c)²≤0`，同样最大在 `c=0`。

在两个混合符号情形，`c=0` 时

\[
D\le\frac{(u-h)(h-l)}{(u-l)h}
\le\frac{\sqrt u-\sqrt l}{\sqrt u+\sqrt l}
=\boxed{\tanh(\varepsilon/2)}.
\]

第二个不等式等价于 `h+ul/h≥2√(ul)`；`ul=1`。`z=1` 时两个核相同。

此界可达到：取 `i=0`，令 `P(r=u)=1/(1+z)`、`P(r=l)=z/(1+z)`，则 `h=1`，整个核的 TV 正好 `(z−1)/(z+1)`。也可由某个原核 `ν` 与正 utility 实现；端点表述不是不可实现的独立概率拼接。

单独的 `|κ−κ̄|≤tanh(ε/4)` 也正确，但再把它与 normalized-tilt 界相加会丢掉 live/kill 的关联，产生不必要的松弛。

## 5. 不需显式 q̄ 的共享总预算采样器

在固定访问状态，令

\[
p=m\bar q\in[m/M,1],\quad
a=\frac{\beta m}{\beta m+i},\quad b=1-a,\quad d=1-p.
\]

每轮仍在 race 时，独立以概率 `a` 转入永久 alive；随后抽**一个**原联合 proposal `(action,next_state)~ν`，用独立 uniform 以 `m/V(next_state)` 接受。接受且处于 race 则 kill；接受且处于 alive 则返回该 edge；不接受则保留阶段进入下一轮。第 `R` 轮仍未接受则 kill。所有 proposal 均从相同冻结原状态生成，不能因 rejection 修改模拟预算或 native state。

未截断时，首次被接受的轮数 `J~Geom(p)`。第 `j` 轮前至少一次 race→alive 的概率为 `1−b^j`。被接受 proposal 的条件分布是 `P̄`，且与 `J` 及独立 race coins 无关。因此

\[
P(\text{alive})=\sum_{j\ge1}p d^{j-1}(1-b^j)
=\frac a{1-bd}
=\frac\beta{\beta+i\bar q}=\bar\kappa.
\]

总 proposal 数为 `J`，期望 `1/p≤M/m`。这同两阶段分别无限抽样的实现有相同目标 law，但共享实现直接给出一条 proposal budget。

### 5.1 有限 R 的精确分布、误差及成本

\[
c_R=P(\text{return live by }R)
=\sum_{j=1}^R p d^{j-1}(1-b^j)
=\bar\kappa-d^R+(1-\bar\kappa)(bd)^R.
\]

返回 edge 在 live 条件下仍严格为 `P̄`。因此有限核为 `(c_R P̄,1−c_R)`，与未截断近似核的完整 TV **恰等于**

\[
\ell_R=\bar\kappa-c_R
=d^R-(1-\bar\kappa)(bd)^R
\le d^R\le\rho^R,\qquad\rho=1-m/M.
\]

超时概率是 `d^R`，与新增 kill 质量 `ℓ_R` 一般不同；不能将二者混称。后者扣除了未截断时最终也会 kill 的那部分。

\[
E[\min(J,R)]=\frac{1-d^R}{p}\le\min(R,M/m).
\]

每路径最多 `H R` 次原 proposal；期望最多 `H M/m`。在 `i=0` 时 `κ̄=1`、`ℓ_R=d^R`；在 `p=1` 时单轮精确，`ℓ_R=0`。

该上限计算所有 rejected、race-killed 和 returned proposals，而非只计算最终 accepted edge。它不构成墙钟上限：一次真实 proposal 自身的时间、媒体 codec 和 verifier 成本仍需有界或独立超时处理。若硬超时后的输出与本文的额外 kill 不同，也必须重新计算目标或误差。

## 6. 有限预算、value error 与 actor bias

对每层可使用统一行误差

\[
\delta_t\le\min\{1,\tanh(\varepsilon_{t+1}/2)+\rho_t^{R_t}\}.
\]

这里 `ε_{t+1}` 控制该层需要的所有后继 continuation，`ρ_t` 由用于该层接受门的合法 `m_t,M_t` 给出。最大耦合两条 killed paths；只要先前路径相同，使用当前核的最大耦合。因此到第 `t` 个 edge 为止发生分歧的概率至多

\[
p_t\le\min\{1,\sum_{j=0}^t\delta_j\}.
\]

相同 edge 上 actor score 相同；kill 后奖励为零。若所有相关状态/动作满足 `‖S_t‖≤B_t`，则

\[
\|E\widehat G-\nabla\log U_0\|
\le2\sum_{t=0}^{H-1}B_t p_t.
\]

### 6.1 只假设二阶矩的版本

令 `G_t` 与 `Ĝ_t` 分别为 true 与 approximate/capped 路径的阶段奖励，live 时为负 score，否则为零。若

\[
E\|G_t\|^2\le C_t^2,\qquad E\|\widehat G_t\|^2\le\widehat C_t^2,
\]

则耦合分歧事件 `E_t` 上才有非零差，由 Cauchy–Schwarz 得

\[
\|E\widehat G-EG\|
\le\sum_t E[(\|G_t\|+\|\widehat G_t\|)1_{E_t}]
\le\boxed{\sum_t(C_t+\widehat C_t)\sqrt{p_t}}.
\]

这些矩需在两条**倾斜路径**各自的占用分布下成立；仅有原部署策略的 score 二阶矩不自动给出相同常数。native Gaussian voltage 使统一 `B_t` 不可直接假定，有限时域 moment 证明或可审的相应矩证书仍是后续 gate。

## 7. 与真实实现的边界

1. 当前 critic 的统一 `ε` 和正值范围不是参考程序验证过的事实。positive parametrization 只保证正值，不保证 calibration。必须另证或另测可声明的误差范围。
2. 每次 proposal 都需克隆同一完整 native state，并使用独立 owned randomness。实际计算费用记入独立 planner ledger；若为每个 rejection 扣掉模拟路径的剩余 budget，后续 proposal 的 `K` 改变，以上几何分布与目标不再成立。
3. 此辅助 law 会有意改变 state/action visitation。它只用于离线 actor 梯度估计；不能将其生成的倾斜媒体当作原 `π` 的 deployment-quality 评估样本。
4. 本公式优化固定初始状态的 `log U_0`。对随机数据平均 `E log U_0`、`log E U_0` 或把数据放入 harmonic inverse 内的全局目标并非同一目标，需要明示数据 filtration 和其外层求导。
5. action-dependent `i,β`、学习 STOP 边界、学习环境/encoder/generator、admissibility 随参数变化，均需要相应新增导数或不同控制模型。不得继承本文的纯 actor 结论。

## 8. 实际执行证据与 scope

执行命令（输出为 create-only，独立复跑请改输出路径）：

```text
python -B tilted_actor_sampler_exact_reference.py --output TILTED_ACTOR_SAMPLER_EXACT_REFERENCE_RESULTS.json
```

| 文件 | SHA-256 |
| --- | --- |
| `tilted_actor_sampler_exact_reference.py` | `1b9f1549bde4a519d9e17b316f8905da5181269d5c1f732a24eadb14fee9c252` |
| `TILTED_ACTOR_SAMPLER_EXACT_REFERENCE_RESULTS.json` | `99c9f96dfeea57ddd0a583932755423804f6539fa224bd6b5666d9e3f9a79f37` |
| 更早的 TV 单项检查 `TILTED_ACTOR_FULL_KERNEL_TV_EXACT_CHECK.json` | `c675307cee0d5096abf8784da91cc0af062cbd75649bc5832aaecb52a09f6769` |

原件实际通过：1,050 个端点分布/流效用 TV 参数组合、3 个 sharp 极值、80 个独立 finite-automaton cap/成本组合、9 个 actor/kill 系数组合。cap 参考从每轮 race/alive 概率质量独立推进，再与闭式比较，不靠直接重写闭式产生自身预期值。

参考执行没有随机数、Torch、神经调用或 optimizer。它验证有限参数实例及实现中的概率记账；一般结论由上面的解析证明提供，不由有限 grid 推出。

最初只读完整根代理 `tilted_actor_path_reference.py` 当时 SHA `6bf052e265fdded5396a0449ca312bc42183797527d1ba5c91d023154428564a`：独立 backward Dual、forward occupation、phase enumeration 的三个接口与本文一致，未发现数学阻断。随后根代理的原参考执行遇到大整数十进制 JSON 序列化限制；原 source、trace 与纯输出修复 diff 留存于 `tilted_actor_path_prepublication_failure/`，未将该失败计为通过。

根代理将大分数输出改成可逆的精确十六进制表示后，本审查方按明确要求完整独立执行一次最终 source，输出到不同文件，并直接比较两份完整字节：

- 最终 `tilted_actor_path_reference.py` SHA `3c08c4993bfb17b2bbbe6f8b40153d3e369cf116a3854cb5315d286e841e7c99`。
- 独立输出 `tilted_actor_path_control_independent_results.json`，2,706,199 bytes，SHA `dded642037223282df4dd7f59a3ad56390e9fec5a0fd8d3ba9c1f2bc87d81237`；与根代理 `tilted_actor_path_reference_results.json` 完整 bytes 相等。
- 32 个有限模型、2 个 actor 方向、320 个 path cases、2,440 个独立 phase rows、32 个错误 physical-score 反例全部通过。收据 `TILTED_ACTOR_PATH_CONTROL_INDEPENDENT_RECHECK.json` 保存原 source/双输出身份和人口。

该独立执行仍为纯 Fraction：0 neural、0 random、0 optimizer。没有修改根代理源码，没有扩大有限模型网格；它与上方单独的 133 行 sampler reference 是两套分别留存的执行证据。
