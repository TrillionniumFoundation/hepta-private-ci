# 实际 QVI 时序离散方案：独立收敛证明审查

日期：2026-12-08。审查者：`repository_audit`。对象是封存的 `math_work/scheme_convergence/`，以及它所指向的 **qvi 分支、固定有限 corridor、有限时间窗、精确实数运算**。本次没有运行收敛网格实验，也没有把已有局部矩阵核验当作概率收敛证明。

## 结论

在文中明确的假设下，没有发现阻断其 **forward weak convergence** 结论的实质缺口。证明处理了实际代码最容易遗漏的事项：端点半格吸收的生成元并不逐点一致；移动坐标必须转回物理坐标；吸收类型必须区分 lower firing 与 upper escape；确定性 age queue 不能替换成 Erlang 等待；reset 必须落在新坐标帧；控制器需要时间积分意义下的相位观测收敛。

可接受的结论是：固定参数、固定输入时间安排、固定物理时长与有限空间上限下，实际 centered FV + queue + B3 reset + explicit boundary Euler 的边界、相位路径弱律、积分观测以及最终边界读出收敛到已经证明唯一的连续 corridor 模型。**这没有关闭 finite-grid hidden BP adjoint 到连续导数的收敛问题。**

已核对 scheme manifest 全部 7 个文件，以及它依赖的 feedback wellposedness manifest 全部 13 个文件；无 hash 不一致。实际 `neuron.py` SHA256 与 `SOURCE_AUDIT.json` 相同：`fb9560c4d7d194a40c99e6728cd5a2f4c9161174c3db0b24dc0d76c30d8ac13c`。本报告没有修改任何这些文件。

## 1. 端点 occupation 确实消去了非一致漂移

源码 `qvi_temporal_network/neuron.py:131–144` 在两端仅使用 `2D/h²` 吸收，没有额外的 advective boundary flux。README:155–174 正确承认：在左端，relative mean increment 是 `β Δ/2`、relative second moment 是 `(3D/2+βh/2)Δ`；物理漂移是 `(μ+v)/2`，方差主项也不是内点的 `2D`。因此不能引用统一点态 generator consistency。

对只经历一次 first exit 的 cohort，令 `E_j` 为 step 开始仍在任一端点格的指标。条件吸收概率恰为 `q_h Δ E_j`，所有吸收事件互斥，故

\[
q_h\,\mathbb E\!\left[\Delta\sum_j E_j\right]
=\mathbb P(\text{exit within the observed grid horizon})\le1,
\qquad q_h=2D/h^2.
\]

这给出期望端点 occupation `≤h²/(2D)`，无需假设边界密度正则性。物理漂移偏差的积分绝对值因此 `≤(|μ|+M)h²/(4D)`；括号过程的端点偏差为 `O(h²)`，内点二阶离散误差为 `O(TΔ)`。README:176–205 的逻辑成立，且是吸收前过程的论证，不是把一个会不断 reset 的 cohort 误当只吸收一次。全过程随后由严格正 delay 给出的有限 excursion 数拼接。

## 2. Auxiliary continuation 的用途和 first-exit CMT

README:217–250 在第一次吸收后添加独立 `μΔ+σ√Δ ξ` 增量，仅用于证明。这样可得到确定性的 limiting bracket `σ²t`，适用其实际引用的 martingale CLT。若只写 stopped martingale，括号极限会含随机 stopping time，不能直接冒用这个特定命题。

我独立查看了 [Rebolledo (1980) 原始 publisher PDF](https://link.springer.com/content/pdf/10.1007/BF00587353.pdf)，Section II, Proposition 1。所需的 uniformly vanishing jump bound 与 predictable bracket convergence 在本文均有对应构造；不是以通用的 “Markov-chain approximation” 标签代替假设。局部有界跳量、端点 occupation 和 bounded drift 也足以得到这里使用的 ucp bracket 与 negligible integrated drift。

实际 numerical kill time 等于辅助插值路径的 first hit：每个未吸收 step 的两端 relative positions 均在 `(0,L)`，线性插值保持在其中；吸收 step 恰在 step 末端到达 `0` 或 `L`。这一点在 README:252–260 与源码所定义的事件时钟一致。

极限 Brownian path 在 Lipschitz wall 上接触后立即跨出；强 Markov 性和有限斜率 Brownian crossing 给出所需 almost-sure continuity point。接触前正距离、接触后任意短时间内的严格外点分别控制近似 hitting time 的上下界。两端相隔固定 `L>0`，所以 exit **type** 也稳定。这里只能把有限观察窗外的 exit 理解成被 censor 的事件；README:198 及 finite-horizon 语境已允许这个解释，不能宣称在只观测到 `T` 的路径上恢复 `T` 之后的精确退出时刻。

## 3. 随机 birth、delay、reset 与路径空间

源码 age shift 将 `t_{j+1}` 的 firing 放在最后一格，恰于 `t_{j+1}+mΔ=t_{j+1}+τ` release。README:110–113 没有把该 queue 等同于半离散 age ODE 的 Erlang 停留时间。源码 release 在 `b+Δ b_dot` 下 deposition；其物理支持在 `a±2h`，固定 physical reset 的极限因而是 `δ_a`。

README:296–304 的 sequential kernel 论证处理了随机 birth times：对于每个收敛的合法 birth-time/position 序列，prescribed-wall cohort lemma 都成立；reset 位置距两端有共同正余量，紧性反证可提升为 compact birth domains 上的条件核收敛。极限 kernel 的连续性也由同一 Brownian first-exit continuity 论证得到。因此将这些核对前一段 excursion 的随机终点分布积分是合法的，不需要把随机 release 偷换成固定时点。

每条路径的事件数 `≤1+floor(T/τ)`；正 reset gap 与 martingale maximal bound 排除 release 后立即出现下一个 hit 的相位跳合并。不同 excursions 的有限拼接及 jump-time alignment 支持 J1 路径弱收敛。README:115–131 专门在 active component 中保留闭端点、在 age component 中保留 `0,τ`，因此 firing/release 具备合法左极限；escape 是独立标签。

这证明的是各 cell 在确定性 distribution-feedback 下的 marginal phase law。任意附加的跨 cell noise copula 并未由这份证明唯一指定；此前 feedback 文档也已明确 marginal-law 范围。模型的边界信号耦合不要求把随机 Brownian 样本之间再增加未经规定的相关性。

## 4. 初始 age atoms 与观测的时间积分

实际初始化是 reset 附近的全 active B3 law，没有 initial age atoms。对它，首次 firing 和各次后续 firing/release 均无固定正时间原子，固定 deterministic time 的 marginal-law convergence 成立。

更一般的 initial age atom 会产生确定的 release time。若近似释放时点从左右不同方向逼近，恰在该时点的 tagged phase marginal 不必收敛；在 terminal time 发生该跳时，普通 `[0,T]` J1 结论也需 one-sided/aligned-time convention。README:306–310、400 附近已经保留这些例外。时间积分和连续边界收敛不受有限或可积 release 原子本身影响。这里不能省略“没有 unresolved age-zero mass”的初始条件。

实际 queue bin 的 scheduled remaining time 是 `(j+1)Δ`，而定价使用 `(j+1/2)Δ`。在 step 内两者差至多 `Δ/2`，有界 age derivative 给出一致消失的 quadrature error。相位观测在 firing 可跳跃；文中没有以逐时 marginal weak convergence 冒充对任意 discontinuous observable 的收敛，而是通过有限 phase transitions、路径收敛及 dominated convergence 得到 `L1(0,T)` 观测收敛。固定 corridor 上 C/R 有界正是这一步的关键，不能直接把它外推到无界 Call 的 half-line。

## 5. Feedback identification 与 compact-parameter 范围

边界始终位于固定 box，速度上限为 `α span`。因此 Arzelà–Ascoli 可先取 uniformly converging wall subsequence。该数值 law 正是这些 wall 路径的 prescribed-wall chain；物理漂移消去 `b_dot`，不需要先证明速度逐点收敛。随后 `L1` input、`L1` phase moments 和 uniform wall convergence 允许将 explicit-Euler 的积分恒等式传至极限。此前 finite-corridor uniqueness 使所有子列获得同一极限。

对固定输入时间函数及其共同 bounded、`L1` convergent refinements，固定有限参数集合的 compact closure 给出统一的 controller constants；若参数序列随网格变化，可再取参数收敛子列，用同一 limit identification 和连续模型唯一性证明 uniform-on-compact forward output convergence。实际 `δ_a` initialization 对所有参数的物理位置相同，learned initial boundary 连续，这避免了参数依赖 initial law 的额外不连续。

**范围说明：** README 第 1 节固定 `x(t)` 的约定仍约束第 9 节 compact-parameter 结论。“common input bound”不能单独解释为对所有任意高速振荡的有界输入同时统一收敛；那还需要输入近似误差的共同控制。一个固定有限数据集及其按原物理时钟 refinement 符合当前范围。保持 step count 不变而缩小 `Δ` 会改变 horizon，不能当作本定理的 refinement。

## 6. Sensitivity 文档的结论边界

`SENSITIVITY.md` 的 readout/offset Jacobian 和 CE gradient 结论成立，因为这两组参数不反馈 law，Jacobian 只由已收敛 features 决定。固定非零 perturbation 的 hidden secant 收敛也直接成立。

第一 proof window 的参数/输入 Lipschitz bound 以共同物理 initial law 为前提；它没有把不同参数造成的后续不同 full laws 当作共同 initial law 再循环使用。文中明确将后续 global quantitative sensitivity 留待额外估计，这一点正确。

尚未证明的内容包括：

- 连续 killed law / typed exit measure 的相关 shape derivatives、延迟 release sensitivity 及其 feedback 闭合。
- 实际 differentiated FV + queue + reset 的统一稳定性与一致性。
- finite-grid hidden/initial-boundary/input autograd gradients 收敛到连续导数。

尤其 B3 一阶/二阶导数可随 `h^-1/h^-2` 放大，吸收 rates 随 `h^-2` 放大；**原过程端点 occupation 消失，不自动推出它的参数导数也消失**。已有 forward theorem、finite-grid C2 和有限差分 BP qualification 均不能替代这一证明。

## 审查决定

接受当前封存版本作为其明确范围内的 forward convergence 理论交付。没有要求修改封存代码或证明，也没有通过新增数值实验代替证明。报告范围必须继续保留：exact arithmetic、fixed finite corridor/horizon、指定 refinement、合法 initial law、固定或共同可控 input schedule，以及无 hidden-adjoint convergence/no rate/no task-superiority 的限制。
