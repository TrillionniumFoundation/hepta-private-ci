# 两细胞闭环概率流：独立数学审查

日期：2026-12-30。本报告针对已核定的标量控制 z、双读出、12 个记忆坐标模型。审查者没有执行建表、轨迹、BP 或数值资格；以下是模型合同和源码的实数数学审查，不是实验通过回执。旧数值模块及旧报告保持冻结。

## 1. 模型合同、不变域及范数

两个细胞各有 near/far/recovery 三态行概率 \(p_i\in\Delta_3\)。固定读出表 \(c\in[0,1]^{3\times2}\) 的两列为归一 Call 与 Put 型特征，恢复行为 \((0,1)\)。R11 的边界、财务参数和所选对数距离固定，存储的 binary64 系数定义本实例的确定性读出，不将其解释为新网络的真实违约概率或严格金融定价包络。

定义

\[
y_{ic}=p_i c_{:c},\quad
\dot q_{icm}=-\lambda_mq_{icm}+y_{ic},\quad
m_{ic}=\sum_mw_mq_{icm},
\]

其中 \(q\) 形状为 \((2,2,3)\)，\(\lambda=(1/4,1,4)\)、\(w=(1/4,1/2,1/4)\)。共有 6 个概率坐标和 12 个记忆坐标；每行概率质量约束减少两个独立方向。

控制场为

\[
z_i=u_{{\rm ext},i}/4+\beta_i+
\sum_{j,c}W_{ijc}y_{jc}+\sum_{j,c}H_{ijc}m_{jc},
\]

\(\beta=(1/16,-1/16)\)、\(|u_{\rm ext}|\le1\)、\(|W_{ijc}|\le1/16\)、\(|H_{ijc}|\le1/32\)。W/H 均形状 \((2,2,2)\)，包含 self/cross 和两个读出通道；两通道汇入一个标量 z，不宣称有两个独立 rate-control 端口。

令 \(s_i=\sigma(z_i)\)，生成元为

\[
Q_i=\begin{pmatrix}-u_i-d_i&u_i&d_i\\v_i&-v_i&0\\0&\nu_i&-\nu_i\end{pmatrix},
\quad
u_i=1+s_i/4,\quad d_i=v_i=1+(1-s_i)/4,\quad\nu_i=1.
\]

连续模型为 \(\dot p_i=p_iQ_i\)，配合上述全部记忆方程。这里 \(u_i\) 是 near→far 的率，与外部输入 \(u_{\rm ext}\) 是不同变量。

初始域为

\[
\mathcal D=\Delta_3^2\times
\prod_{i,c,m}[0,1/\lambda_m].
\]

理想连续解保持此域：Q 是保守 Markov 生成元，且记忆在下边界导数非负、上边界导数非正。固定参数时向量场在此紧域光滑，域内全时间存在且唯一；有界连续或分段连续外部输入可按非自治方程处理。

读出满足 \(0\le y\le1\)。记忆的 DC 增益是

\[
\sum_mw_m/\lambda_m=1+1/2+1/16=25/16,
\]

不是 1。因此 \(0\le m\le25/16\)，从而 \(|z_i|\le1/4+1/16+4/16+4(25/16)/32=97/128\)。

两条轨迹的距离采用

\[
D(X,\widetilde X)=\max\left\{
\max_i\|p_i-\widetilde p_i\|_1,
\max_{i,c,m}\lambda_m|q_{icm}-\widetilde q_{icm}|\right\}.
\]

概率块用 **L1，不是 TV**。若 \(\Omega_c=\max_a c_{ac}-\min_a c_{ac}\)，对零质量差有

\[
|\delta y_c|\le L_c\|\delta p\|_1,
\qquad L_c=\Omega_c/2\le1/2.
\]

证明是从 c 减去其最大最小值的中点，再用零和性。原始 oscillation 的上界是 1；1/2 是这里的 L1 读出 Lipschitz 常数。

## 2. 有向三态的精确瞬时收缩率

保守有限状态生成元的零和行向量 L1 瞬时收缩率，可由小时间转移矩阵不同行的公共质量求得。三对状态给出的重叠率分别为

\[
u+v,\qquad d+\min(u,\nu),\qquad\nu.
\]

零和 L1 单位球由归一化的两点质量差生成，所以转移算子的限制范数由最远两行决定。对 \(e^{\varepsilon Q}=I+\varepsilon Q+O(\varepsilon^2)\)，第 i、j 两行的重叠质量一阶项是 \(\varepsilon[q_{ij}+q_{ji}+\sum_{k\ne i,j}\min(q_{ik},q_{jk})]\)。取最小重叠、令 \(\varepsilon\downarrow0\)，即得下列瞬时系数及其半群指数界。

因此最大统一瞬时系数为

\[
\alpha(Q)=\min\{u+v,d+\min(u,\nu),\nu\}
=\min\{u+v,u+d,\nu\}.
\]

对一般正 offset 设计，可用 \(\alpha_0=\min\{u_0+v_0,u_0+d_0,\nu_0\}\) 作下界。本已定实例有 \(u+d=u+v=9/4\)、\(\nu=1\)，故 **\(\alpha=1\)**，不需要额外 teleport 项。零和行向量满足 \(\|r e^{tQ}\|_1\le e^{-t}\|r\|_1\)。

本实例的率联动不能当作四个独立率变化。精确地，

\[
\delta Q=\frac{\delta s}{4}
\begin{pmatrix}0&1&-1\\-1&1&0\\0&0&0\end{pmatrix},
\quad
\|\delta Q\|_\infty=|\delta s|/2\le|\delta z|/8.
\]

这里矩阵无穷范数是最大绝对行和；\(|\sigma'|\le1/4\)。若改用 TV 概率距离，forcing 系数也须相应除 2，不能与本文的 L1 常数混用。

## 3. 全部记忆的小增益证明

记 \(x_i=\|\delta p_i\|_1\)、\(e_{icm}=|\delta q_{icm}|\)。两条轨迹使用相同参数和外部输入时，概率差分方程可写为零和传播项加 \(\widetilde p_i\delta Q_i\)，给出

\[
D^+x_i\le-x_i+
\frac18\sum_{j,c}|W_{ijc}|L_c x_j+
\frac18\sum_{j,c,m}|H_{ijc}|w_m e_{jcm},
\]

\[
D^+e_{icm}\le-\lambda_m e_{icm}+L_c x_i.
\]

这形成 14 维 Metzler 比较矩阵 M：2 个概率块、12 个记忆距离。其四个块是

\[
M_{pp,ij}=-\delta_{ij}+\tfrac18\sum_c|W_{ijc}|L_c,\quad
M_{pq,i,(j,c,m)}=|H_{ijc}|w_m/8,
\]

\[
M_{qp,(i,c,m),j}=\delta_{ij}L_c,\qquad
M_{qq}=-\operatorname{diag}(\lambda_m).
\]

取正权 \(\omega_p=1\)、\(\omega_{q,icm}=1/\lambda_m\)。全参数 box 的概率行有

\[
(M\omega)_{p_i}\le-1+
\underbrace{1/64}_{\rm instant}+
\underbrace{25/1024}_{\rm memory}
=-983/1024.
\]

记忆行有 \((M\omega)_{q,icm}\le-1+1/2=-1/2\)；除以对应权重后是 \(-\lambda_m/2\)。所以

\[
M\omega\le-\gamma\omega,\qquad\gamma=1/8.
\]

所有 self/cross、双通道、三模态均已计入。完整加权 max 范数满足

\[
D(X(t),\widetilde X(t))\le e^{-t/8}D(X(0),\widetilde X(0)).
\]

这是连续解的结论，尚未把离散冻结误差或浮点舍入包含在内。

## 4. 同步旧状态冻结映射的独立收缩界

固定 h，在同一旧状态同时算出所有细胞的 \(y^n,m^n,z^n,Q^n\)，再更新

\[
p_i^{n+1}=p_i^ne^{hQ_i^n},\qquad
q_{icm}^{n+1}=e^{-\lambda_mh}q_{icm}^n+
\eta_m(h)y_{ic}^n,
\quad\eta_m=(1-e^{-\lambda_mh})/\lambda_m.
\]

记忆不能使用已经更新的 p 或另一细胞的新状态。理想映射保持 \(\mathcal D\)：概率转移矩阵随机，记忆是旧 q 与 \(y^n/\lambda\) 的凸组合。

由完整参数 box 和权重可得

\[
\|Q_i(X)-Q_i(\widetilde X)\|_\infty
\le\kappa D(X,\widetilde X),\qquad\kappa=41/1024.
\]

差分不能只用粗的 h 因子。Duhamel 恒等式中，

\[
e^{hQ}-e^{h\widetilde Q}
=\int_0^h e^{s\widetilde Q}(Q-\widetilde Q)e^{(h-s)Q}\,ds.
\]

左侧概率乘积仍是概率，乘 \(Q-\widetilde Q\) 后成为零和行向量，因此末段半群可用 \(e^{-(h-s)}\) 收缩。于是概率块比值最多为

\[
r_p(h)=e^{-h}+\kappa(1-e^{-h}).
\]

记忆块乘权 \(\lambda_m\) 后的比值最多为

\[
r_{q,m}(h)=e^{-\lambda_mh}+\tfrac12(1-e^{-\lambda_mh})
=\tfrac12(1+e^{-\lambda_mh}).
\]

利用 \(\kappa\le1/2\)、\(e^{-h}\le e^{-h/4}\)，统一得到

\[
D(X^{n+1},\widetilde X^{n+1})\le\rho(h)D(X^n,\widetilde X^n),
\quad\boxed{\rho(h)=(1+e^{-h/4})/2<1}\quad(h>0).
\]

两条离散轨迹必须使用相同的外部输入表和参数。固定 h 的 N 步界为 \(\rho(h)^N D_0\)。这是理想实数同步映射的结果，不要求把 h 误当成无穷小。

连续速率不能直接套给这个映射。事实上

\[
\rho(h)=e^{-h/8}\cosh(h/8)>e^{-h/8}\quad(h>0),
\]

所以离散每单位时间的这条保证速率小于 1/8。状态保持、收缩以及无 CFL 的上述实数结论，都不自动变成 float64 的严格性质。

## 5. 全状态和 W/H 参数切向

金融表 c、外部输入表、bias、时间、步数、记忆率和记忆权固定；本接口的可变输入为 \(p_0,q_0,W,H\)。令状态切向为 \(S_p,S_q\)，参数方向为 \(\delta W,\delta H\)。完整旧状态链必须为

\[
\delta y=S_pc,\qquad\delta m=\sum_mw_mS_{q,m},
\]

\[
\delta z_i=\sum_{j,c}\left[
\delta W_{ijc}y_{jc}+W_{ijc}\delta y_{jc}
+\delta H_{ijc}m_{jc}+H_{ijc}\delta m_{jc}\right].
\]

取 \(\delta s_i=s_i(1-s_i)\delta z_i\)，再用第 2 节的 \(\delta Q\) 矩阵。其 near 行对角方向为 0，因为 u+d 恒定；所有行和为 0。

记 \(E_i=e^{hQ_i}\)、\(L_i=L_{\exp}(hQ_i,h\delta Q_i)\)，完整离散切向为

\[
S_{p,i}^{n+1}=S_{p,i}^nE_i+p_i^nL_i,\qquad
S_{q,icm}^{n+1}=e^{-\lambda_mh}S_{q,icm}^n+\eta_m\delta y_{ic}^n.
\]

所有右侧均为旧状态/旧切向。不能漏掉 Hδm，也不能把旧 p 换成已更新 p。相应连续切向方程是 \(\dot S_{p,i}=S_{p,i}Q_i+p_i\delta Q_i\)、\(\dot S_q=-\lambda S_q+\delta y\)，其中反馈在连续当前状态计算。

**收缩及以下方向界要求每个概率切向行的和为 0。** 记忆方向没有零和约束。18 个存储状态坐标中的两个概率质量方向不属于此切空间；不能对任意 18 维 ambient 初态 Jacobian 宣称收缩。对参数 box 边界的方向，还须区分形式导数和实际可行的参数线。

定义切向范数 \(\|S\|_\omega=\max\{\max_i\|S_{p,i}\|_1,\max\lambda_m|S_{q,icm}|\}\)，以及

\[
G=\frac18\max_i\left\{
\sum_{j,c}|\delta W_{ijc}|+
\frac{25}{16}\sum_{j,c}|\delta H_{ijc}|\right\}.
\]

因为 \(0\le y\le1\)、\(0\le m\le25/16\)，直接参数 forcing 在概率块不超过 G；记忆单步没有直接 W/H 项，其反馈已包含于完整状态切向。比较不等式给出

\[
\|S(t)\|_\omega\le e^{-t/8}\|S_0\|_\omega
+8G(1-e^{-t/8}).
\]

离散直接 forcing 由同一零和 Duhamel 估计不超过 \((1-e^{-h})G\)，因此

\[
\|S_N\|_\omega\le\rho^N\|S_0\|_\omega+
G(1-e^{-h})\frac{1-\rho^N}{1-\rho}.
\]

并且

\[
\frac{1-e^{-h}}{1-\rho}
=2(1+e^{-h/4}+e^{-h/2}+e^{-3h/4})\le8.
\]

这给出完整状态方向的统一界，已包含记忆反馈。它不是任意 loss 梯度界，更不是训练收敛或大模型优化结论。

## 6. 连续模型与离散映射的状态误差

本节针对案例中的两类理想外部输入：常值，或 \((\tfrac12\sin t,\tfrac12\cos t)\)。后者满足 \(\|u'_{\rm ext}\|_\infty\le1/2\)，离散表取每步左端输入。不能对任意输入表默认为存在同一光滑连续驱动。

在不变域中，\(u+d=9/4\) 给出

\[
\|p'_i\|_1\le9/2,\quad |y'_{ic}|\le9/4,
\quad|q'_{icm}|\le1,\quad|m'_{ic}|\le1.
\]

因此，包括真实输入的步内变化，

\[
|z'_i|\le\frac4{16}\frac94+\frac4{32}+\frac18
=13/16,\qquad\|Q'_i\|_\infty\le13/128.
\]

从同一精确初态出发，将一步真解与旧状态冻结映射比较，零和 Duhamel 估计给出概率缺陷

\[
\|p_i(h)-p_i(0)e^{hQ_i(0)}\|_1
\le\frac{13}{128}\int_0^h se^{-(h-s)}ds
\le\frac{13}{256}h^2.
\]

记忆缺陷逐坐标不超过

\[
\frac94\int_0^h se^{-\lambda_m(h-s)}ds\le\frac98h^2.
\]

乘以权重 \(\lambda_m\le4\)，统一一步距离缺陷可取

\[
\delta(h)\le\frac92h^2.
\]

用第 4 节相同冻结输入下的离散收缩，误差递推为 \(e_{n+1}\le\rho e_n+\delta(h)\)。同初态、固定 h 的 N 步理想实数状态误差满足

\[
\boxed{e_N\le\min\left\{2,\ \frac92h^2
\frac{1-\rho(h)^N}{1-\rho(h)}\right\}.}
\]

2 是 \(\mathcal D\) 在本文范数下的直径：概率块 L1 至多 2，缩放记忆差至多 1。此上界较保守，不能用观测误差较小来宣称其常数已最优。若有初始误差，几何和项外须另加 \(\rho^N e_0\)，再利用域径限制。

### 切向误差须另证，不能对状态界求导

这条状态上界不能直接求导得到梯度误差界。对本固定布局、固定参数域和两类光滑驱动，sigmoid、读出、记忆和矩阵指数的实数表达式足够光滑；完整冻结映射可单独作 C1 一致性展开：

\[
\Phi_{t,h}(X,\theta)=X+hF(t,X,\theta)+O(h^2),
\]

\[
D_X\Phi_{t,h}=I+hD_XF(t,X,\theta)+O(h^2),\qquad
D_\theta\Phi_{t,h}=hD_\theta F(t,X,\theta)+O(h^2).
\]

在固定有限 T 和包含轨迹的紧邻域上，用完整状态/参数 Jacobian 的稳定性及混合导数界，可另得一阶切向一致性。本文没有给出该切向 O(h) 项的显式常数，更没有把它等同于资格的数值容差。

实际 `reference.py` 的 Fréchet 链参考的是**同一个离散映射**；`continuous_rhs` 是 18 维状态 ODE，不是增广连续切向 ODE。因此，离散 BP 与 Fréchet 一致，并不表示它已经与真实连续切向达到同一误差门槛。此前仅适用于外部仿射生成元的误差公式也不能直接套到这里的状态反馈生成元。

## 7. 源码数学审查要点

已只读审查 `tools/hcsn/closed_loop_flow_20261230/` 中的 `model.py`、`features.py`、`reference.py`、`cases.py`。对应模型合同未发现必须修复的数学或图错误：

- `_stage` 的 W/H 广播与 j,c 求和顺序正确，两个细胞使用相同旧 p/q；率矩阵按 near/far/recovery 排列。
- `trajectory` 同时计算 next_p、next_q，再更新状态；整个 18 坐标轨迹保留图。只验证初态的精确存储质量，内部没有重新归一化或裁剪。
- `direction_metadata` 对概率零和、记忆上下界和 W/H 双侧 box 的方向约束正确；它没有把资源/浮点可表示性等同于物理可行半径。
- `stability_contract` 的 14 维 Fraction 比较矩阵、正权、行积及 25/16 DC 增益与上述推导相符，包含全部记忆坐标。
- 独立参考不导入生产反馈函数。其四项 δz、近态对角 δQ=0、旧 p 乘 Fréchet、完整记忆切向均正确。
- 固定 c 与外部输入拒绝 requires_grad；偏置、记忆谱及权重固定。全参数切向结论明确限于 W/H，并未暗中遗漏一个声明为可变的金融边界或时间参数。
- 预设 full 案例的 W/H 各通道、self/cross 均非零；另有明确 zero-feedback 控制。参考的连续状态对象与离散切向对象分别标明。

源码最终冻结身份见第 9 节。此处没有读取数值结果，也没有把静态审查或精确参数不等式当作已执行的资格测试。

## 8. 解释边界

1. **实数与浮点分开。** 数学证明依赖精确概率质量、不变域、Markov 半群和完整切向。实际 Torch/SciPy 的指数、sigmoid、输入采样、乘积和 backward 有舍入；未给这些误差外向包络。有限的质量/收缩诊断不能自动升级为全域 float64 保证。
2. **这是概率状态网络实例。** 两个概率向量本身是演化状态；若解释为两个有限随机神经元相互作用的真实联合边缘，还需另给联合过程或闭合假设。本文不替代该建模步骤。
3. **金融特征固定。** 本例没有学习或传播移动自由边界，R11 提供固定的两点特征表。Call/Put 读出与神经率之间的符号和尺度属于明确的工程设计，没有证明风险中性金融机制就是神经元物理定律。
4. **弱耦合域有含义。** 固定自治输入时，全局收缩支持唯一吸引平衡，而非证明持续自发振荡或多稳态相变。外部驱动仍可产生瞬态和受迫响应；强耦合相变区不在这个参数 box 的结论内。
5. **通量不是事件计数。** 模型返回的 \(p_{\rm near}d\) 与 \(p_{\rm recovery}\nu\) 是旧状态瞬时触发/恢复通量，没有将其冒充已经积分或采样的 spike 数。
6. **没有训练结论。** 本报告不宣称全网络训练、无 BP 权重编辑、HIA 执行覆盖或优于 SNN/Transformer。适用的稳定性、方向界和一致性阶数是这个有限闭环实例的数学性质。

## 9. 最终冻结身份与审查状态

协议 frozen 已设为 true，所有源绑定逐字节一致，AST/JSON 静态检查通过；没有执行科学模块 import、建表或数值资格。数学审查无剩余必须修复项。

以下文件位于 tools/hcsn/closed_loop_flow_20261230。model/features/reference/cases/diagnostics/README 的相关数学路径已阅读；qualify/rejections 的完整资格和计数审查由另一独立审查记录负责。本表绑定冻结包，不把身份核对冒充运行通过。

| 文件 | 字节数 | SHA256 |
|---|---:|---|
| `model.py` | 8,477 | `cc6afa38a32c76f948568aaa923f6bb7adf4b71ae339c52e73494b5d1c4ba408` |
| `features.py` | 3,828 | `2bef9d71454ceedf67caa736f68aec5030bc30d2b3e6f406764d12fb1f713a2a` |
| `reference.py` | 11,785 | `2197a63363377e37a59c2d68e4a32e883774e1b2f9281a48638c1974e90d0e81` |
| `cases.py` | 3,562 | `7332e09500c1797bbfe5457b9d778e5cbd01df9abce33196d93882096300f4e8` |
| `diagnostics.py` | 6,038 | `c2435e3dcb84072d57f7e951a6361c7e9ec1d4e0289bebeb2cf2f5cdd46f6370` |
| `rejections.py` | 3,688 | `de513c96440f247715382ec4b1ea12ddb41b3e3995cfd7c43b241e1e106dae54` |
| `qualify.py` | 17,170 | `9136328b17017b0cccc4120d74c167447be9355fe8c217e087bc328c6d0dce48` |
| `PROTOCOL.json` | 7,518 | `f80eb90b8588a99e7f32803054451d6e206c6043672fe0a8d4abd96e6c74e35f` |
| `README.md` | 10,410 | `50bb38e1d02e409e8242ca97c6b6e602f297b41887e54d3d80d6460ad93f1074` |

固定金融核为 tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py，SHA256 `1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6`。其 first_hit 的第二参数是 horizon，第一返回项为有限期限未贴现首次触及概率 F；本例把存储数作为固定特征，不对该期限或边界求导。

本报告冻结时没有数值通过结论。301 项是协议的事前设计数；实际结果、环境与费用须由之后的原始 JSON 和回执单独支持，不会反向修改模型域、证明常数或已冻结旧文件。
