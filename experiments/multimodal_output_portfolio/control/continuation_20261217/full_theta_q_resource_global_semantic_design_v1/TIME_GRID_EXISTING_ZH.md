# 固定三次逆核与时间细分：已有证据和当前接线缺口

## 1. 查阅结果

项目已经处理了 ROOT 提出的退化，不能将它写成此前完全缺失的新理论。已有三层证据：

| 原件 | 已明确处理的内容 | 不能扩大的结论 |
| --- | --- | --- |
| `continuous_time_ndu_scaling_v2/THEORY_ZH.md`，Git `f83a68616f5bcd495d539a8daad17ddd3b07a700`，§1.1、§2、§5、§8–9 | 固定逆核重复趋0；\(F_h=u+h(\beta u+\gamma u^3)\)；方差一阶率；确定性有限网格对照 | 不是实际媒体 kernel 的时间校准或共享 θ 全局优化 |
| 同目录 ROOT_NORMAL，Git `478a47af3b67370dd69e92809de07571084bfe4c` | 保存一次正常的20条确定性轨迹、4092步和10个误差区间比较；0model/LP/random | 是 ROOT 原始结果记录。本次只读，不重跑，不扩成随机 HJB、Markov性或实际质量证明 |
| `continuous_time_stochastic_ndu_consistency_v1/THEORY_ZH.md`，Git `4a60c581ac4235978197331c6c1fea9503aebfd5`，§1、§3–4、§7 | 扩散/事件的均值与方差展开；uniform remainder；同域单调稳定；有限强度 reset/STOP 与误差累计条件 | 当前神经 forward 是否满足这些条件、完整非局部比较/存在性和全局训练仍须另证 |
| `finite_recursive_to_continuous_ndu_v1/FINITE_TO_CONTINUOUS_ZH.md`，Git `43dccbf71726f5fe79c9918272e5b2aa610c3b25`，§1–6 | 原 dt=1/8 参数化、STOP floor 瞬停、费用与 Q32 联合精度条件 | 有限2-refine媒体结果不等于已观察 h→0 |

这些原件从已发布 research commit `7c29494335d29fc18627a3eb4569c28d8b0b5b6a` 下的目录定位，并按完整 Git blob 读取。时间缩放 THEORY342行、随机一致性 THEORY284行、有限桥接稿99行、ROOT_NORMAL254行已读。它们是本项目明确假设下的推导和有限记录；本次没有重做旧验证器或新造数值案例。

## 2. 严格的零动力反例

令 \(F(u)=9u/8+u^3/64\)，\(K=F^{-1}\)，终端值 \(g\in(0,1]\)，无动力、无随机性、无阶段收益。每步 continuation 的方差为0，因此风险参数不影响此反例。对 \(u\ge0\)，
\[
F(u)\ge \frac98u,\qquad
0<K(x)\le\frac89x \quad(x>0).
\]
固定物理时限 \(T>0\)，取 \(h=T/N\) 却每步仍用同一个 \(K\)。递归给
\[
0<V_0^{(N)}=K^{\circ N}(g)
\le g(8/9)^N\longrightarrow0 .
\]
有限 \(N\) 的精确值严格正；有界精度把下包围端点记成0不能改写这一点。对任意固定测试常数 \(v>0\)，\(K(v)-v<0\) 是不随 \(h\) 变化的量，所以 \((K(v)-v)/h\to-\infty\)：该固定核不是一个有限连续生成元的细网格一致近似。

这里否证的是“原偏好系数不缩放也可在同一固定物理时限任意加密”的说法，不否证当前明确为有限事件、最多两次修订的模型。既有 scaling THEORY §1.1 已给同一反例，本段仅将适用对象写清。

## 3. 正确缩放及一阶局部关系

使用
\[
F_h(u)=u+h(\beta u+\gamma u^3),\quad
R_h=F_h^{-1}\{\mathbb E X_h-\alpha\operatorname{Var}X_h\},
\quad\beta,\gamma\ge0 .
\]
在共同合法区间内，假设光滑测试值与固定动作核满足
\[
\mathbb E X_h
=v+h(\partial_t+\mathcal L^a)v+o(h),\qquad
\operatorname{Var}X_h=h\Gamma^a(v)+o(h),
\]
且所需余项对准许动作统一。由 \(F'_h\ge1\) 及 RHS 与 \(F_h(v)\) 相差 \(O(h)\)，先有 \(R_h-v=O(h)\)。代回定义、除以 \(h\)，得到
\[
\frac{R_h-v}{h}
=(\partial_t+\mathcal L^a)v
-\alpha\Gamma^a(v)-\beta v-\gamma v^3+o(1).
\]
扩散情形 \(\Gamma^a(v)=\|(\sigma^a)^\top\nabla v\|^2\)。有限幅事件必须保留其非局部平方增量；仅有协方差 \(O(h)\) 不足以将稀有大跳称为 Brownian。若把 \(\alpha\) 再乘 \(h\)，则此式的一阶风险项消失。若加阶段收益，必须声明 RHS 中的 \(hr\) 及成本归属，不能重复扣现有 terminal fee。

在适当共同域与矩/尾条件下的严格版本、\(O(h^{3/2})\) 与更强 \(O(h^2)\) 条件，已有随机一致性原文 §3 完整给出。本段不声称只凭二阶矩、局部一致性或确定性20例就得到 PDE 收敛、存在性、同一 θ 可实现性或训练全局最优。

## 4. 原系数有两种时间单位写法

当前实际数值同为 \(F(u)=9u/8+u^3/64\)，但以下两种基准时间单位都可写出它：

| 基准步长 \(h_0\) | \(\beta\) | \(\gamma\) | 基准 \(F_{h_0}\) |
| --- | ---: | ---: | --- |
| \(1/8\) | \(1\) | \(1/8\) | \(9u/8+u^3/64\) |
| \(1\) | \(1/8\) | \(1/64\) | 同一数值多项式 |

早期 finite 桥接稿和现 `joint_ndu_bundle.py` 用第一行；后来的 scaling THEORY 用第二行。它们是时间单位约定不同，不是当前 cubic 系数应改成1/32，也不是经验校准。下一连续模型必须固定一个真实时间约定，不可将每个 public-DAG 聚合层自动计成同样长度的物理时间。

源证据：

- `recursive_ndu_adjoint.py` Git `12d44ff17840810bf24348e1d89343cb5563cf9f` 第13–24行有 Profile.dt、beta、cubic；第93行确实计算 \(a=1+\mathrm{dt}\,\beta,b=\mathrm{dt}\,\mathrm{cubic}\)。这是通用有限局部核已有的参数能力。
- `joint_ndu_bundle.py` Git `629c309072f0d4a79d86c4131af92b53462667b6` 第34–38行固定 NDU Profile(alpha=0.25,beta=1,cubic=0.125,dt=0.125)，没有已连接的 h-grid。
- `actual_ndu_assessment.py` Git `496220f29ebef58f818ae9a0331ce38c8f664295` 第177–198行是固定 \(9u/8+u^3/64\) 的80位有理逆核；第211行非mean固定 \(\alpha=1/4\)。
- `neural_media_tree.py` Git `ae8ae423f7811f6b896e9da2039fe07a426b9b0f` 第410–441行固定4个初始输出、9个actor节点、73叶、最多2次refine。该循环不是随 \(h\) 加密且有共同 \(T\) 的动力网格。

因此结论应写为：**理论、通用局部 dt 参数和一个有限确定性缩放验证已存在；实际媒体科学链仍是固定事件模型，连续时间接线尚未闭合。**

## 5. 真正还需要接什么

下一步若确实要声明 continuous Merton 对接，需要另行冻结而非悄悄改原实验：

1. 物理状态与时间：可观察充分信息/必要history或belief、共享 θ 生命周期、动作持续时间、同一固定时限与事件层对应关系。
2. 动力与风险：实际可解释的 drift/diffusion 或有限强度jump核，联合噪声、条件一二阶矩及尾部/统一余项。categorical动作混合 q 不自动成为同时物理资源 w。
3. 停止/成本：原各步 STOP floor \(1/16\) 若复制到 \(T/h\) 个机会，生存概率至多 \((15/16)^{\lfloor T/h\rfloor}\)，期望时间至多 \(16h\)，会瞬停；须另外选 hazard/free-stop/真实事件持有时间。固定每次收费也不能无声明复制为 \(O(1/h)\) 次。
4. 数值精度：每步误差 \(\varepsilon_h\) 的有限时域最坏累计为 \(O(T\varepsilon_h/h)\)。固定Q32/F32/fine64误差帽本身不保证趋0；需 \(\varepsilon_h=o(h)\) 或另给非零整体误差界，不能把原8/9固定收缩沿用为所有 h 的统一严格收缩。
5. 目标/策略与验收：保持同一原 κ、同一信息和合法共享参数/控制类；自由Bellman逐状态sup不是现共享θ类的已求全局最优。比较原理/边界、可行恢复和真实控制实现各自需要证据。

这些内容不能由 HIA 一个固定逆核执行成功补齐。本次 q/w 小菜单仍是有限事件语义诊断，不执行网格细化，不改变原 F、α、κ、codec、floor、未知历史或任何在途/已完成作业。
