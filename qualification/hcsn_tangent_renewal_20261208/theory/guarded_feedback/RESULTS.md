# Guard 与局部网络谱：验证记录

## 这次闭合的结论

已把瞬时 flux 输入改写为累计事件输入：`tau dq=(b0-b)dt+w dLambda`，并用 `b=ell+(u-ell)sigmoid(q)` 表达边界。给定任意非负局部有限 count measure，这个控制器自身有唯一全局 càdlàg 解；若 mean count 绝对连续，才得到普通 `J in L1_loc` 的连续边界版本。两者都不需要假设 `J(t)<=1/d`。

对 admissible renewal 过程，确定不应期给出路径级 `N(T)<=1+T/d`。因此任意有限 horizon 都有明确的 logit 上下界及端点距离，且 `a-b>a-u` 提供统一正 reset gap。完整 population 是否存在、count 是否绝对连续、何种弱解承接级联，仍是不同问题。

## 数值复验

| 项目 | 结果 | 范围 |
|---|---|---|
| logit/physical boundary 往返 | 五个内部点误差 `<1e-14` | 不声称任意极端 q 的 binary64 坐标仍严格内部 |
| 单步隐式梯度 | 与重新求解后的中心差分最大误差 `3.46e-11` | 对给定 count 增量；其 population 导数仍需外部传播 |
| 独立物理 b-ODE 对照 | 网格加倍误差比 `1.968,1.984,1.992` | 验证一阶隐式 Euler，不把它称作精确任意步长更新 |
| 固定质量 0.8 的窄 pulse | 峰率 `8,800,800000`，q 逐渐收敛到有限 jump 极限 | 外源 prescribed input；没有声称该具体 population 自动产生这些 pulse |
| 窄 pulse 对 jump 极限 | 最短 pulse 的 q 差 `3.06e-8` | 独立物理坐标 ODE |
| 最小级联 | 3 个有限粒子场景与全子集独立枚举一致 | 包含 inactive mask 与所有粒子 slots 的归一化 |
| 原封存成果 | 旧 manifest 中全部文件 hash 验证通过 | 未改旧 14 文件、未重复旧谱实验 |

### 不能在物理边界上直接做 Euler jump

取原 guard `ell=-2,u=.8`，初始 `b=.7`，时间常数 `.1`，一次 count 原子质量 `.1`：

- 精确 logit jump 给 `b=0.799626035997924`，严格位于允许区间。
- 把跳前 mobility 直接乘 count 原子做物理 b-Euler，得到 `b=1.242410714285715`，已经越界。

因此 mobility 公式的数学不变性不自动传给任意数值离散。当前实现明确区分精确 logit jump 与近似 drift step。

### 浮点端点不能静默隐藏

当 `q=1000` 时，数学上仍有正 gap，但 binary64 的 physical boundary 已舍入到端点。实现保留有限 q 和有限 log gap，标记 `boundary_rounded_to_endpoint`；调用需要严格可表示边界的接口会明确拒绝。没有用 clipping 伪造解析 guard 仍被逐位满足。

### 最小级联规则确实是额外模型选择

三粒子例中独立枚举得到两个自洽集合 `{0}` 和 `{0,1,2}`。迭代选择的是最小集合 `{0}`。因此有限粒子路径唯一性明确依赖所声明的最小级联规则，不能从“有限 count”直接宣布任意自洽级联唯一。

## 两种不同的网络连接方式

共同使用 `ell=-2,u=4/5,a=9/10,L=1,tau=50` 和目标边界 `(-1,1/2)`。两个 mobility 为 `9/14,15/56`，有效时间常数为 `700/9,560/3`，均大于旧证书的 50。整个 guard 的 mobility 上界是 `7/10`，所以 `tau>=35` 已是统一的充分迁移条件；35 不是精确稳定阈值。

### A. 非零双向 rate coupling

\[
 W=\begin{pmatrix}45/8&1/10\\1/10&45/8\end{pmatrix},
 \qquad b_0=(-383/150,-379/150)^\top.
\]

正确的 flux 反馈矩阵为

\[
 \operatorname{diag}\left[\frac{\chi_i}{1+\tau_{i,\mathrm{eff}}s}\right]W.
\]

继承两单元已经独立复核的全频界，网络行和上界为

\[
 \max\left(\frac{201146959}{225000000},
            \frac{11923801}{12500000}\right)
 =0.95390408<1.
\]

这是该选定归一化工作点的局部特征谱充分证书。flux 与 boundary 两种写法的 determinant 和直接分量残差另做数值交叉检查，未混用 receiver 行因子与 source 列因子。

### B. 直接跨层传递 boundary

另取 `B_21=1/10`，其余 B 为零，保留各单元自己的 rate feedback `W=diag(45/8,45/8)`。精确基线为 `(-5/2,-12/5)`。B 严格下三角，使特征矩阵下三角；它的对角元就是两个旧单元特征式。因此非零跨层边不改变该工作点的特征根。

该结果不限制有限 feedforward 边的幅度，却不保证瞬态增益或训练梯度小。例子的 DC inverse 为 `[[5,0],[5/2,5]]`。若加入 B 对角项或反馈环，必须重新证明，不能继续沿用这个三角论证。

## 证明强度和未闭合项

- **解析证明：** 给定局部有限 measure 的控制器全局唯一性；正 gap 与有限时界；局部有效时间常数迁移；选定工作点的两种网络谱条件。
- **构造性有限粒子结论：** 正权重、正确定不应期、固定 guard、admissible 初态及指定最小级联下，逐事件反射路径构造不发生有限时事件积聚。有限粒子的 b 可以跳跃，这与严格连续的 mean population 是不同构造。
- **数值检查：** 控制器/步梯度、独立物理 ODE 对照、极端算术域、级联全子集枚举及网络精确有理参数。
- **未证明：** 无限 population 的全局适定性、count 的绝对连续性、非线性全局稳定、所有多稳态组合、稳态跨 fold 的全局可微性、有限维精确闭合及训练性能优势。

稳态两外根的 `db*/db0=5`，在 fold 上发散。增加 tau 改善动态谱但不会改变这个 DC 易感度。全域统一 contraction 与保留双稳态也不能同时成立。

## 复现与来源

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 python verify_guarded.py --output guard_recheck.json
```

`RESULTS.json` 保存完整输入、数值、误差与源码 hash；`MANIFEST.json` 封存交付。独立理论与源码审查见 `INDEPENDENT_REVIEW.md`。

最小 physical cascade 的通用思想已有文献先例，本工作不宣称其全新。参见 Delarue–Inglis–Rubenthaler–Tanré, *Particle systems with a singular mean-field self-excitation*, pp.11–12、Eq.(3.5)、Lemma 3.3：[作者论文](https://arxiv.org/pdf/1406.1151)。本目录单独论证其在 guarded boundary 与正确定不应期设置下的有限粒子构造，未套用该文的 mean-field 极限定理。
