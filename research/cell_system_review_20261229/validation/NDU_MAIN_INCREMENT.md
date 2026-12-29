# NDU 主线增量复核：有限非线性控制已闭合到哪里

## 1. 结论与审阅身份

本增量把 CTRL/NDU 的研究进度推进到：**固定的一维周期 Markov 模型、有限动作与时间网格，在显式单调准入条件下，实际求解未知的非线性 U、Z 和反馈表，并给出有限模型最优性的直接证明、求根误差传播预算及已有 ROG 数值资格。** 它具备作为后续控制器限定问题 oracle 的价值。

“full finite control”可以用于上述有限模型中全部非预见历史策略的控制结论，不能改写为任意连续控制、神经控制器、自然多模态输出或生产 CTRL 已闭合。当前求解器是 NumPy/SciPy 研究代码；本增量没有 Rust 变更、生产调用点或真实工具效应接入。[理论与接口边界][theory-control]、[README][readme]

审阅固定于以下对象，不随 main 后续移动：

| 项目 | 固定身份 |
|---|---|
| 增量基线 | 380dc7fabb66e6516cfb79bb6a2a55d2039009fe |
| 审阅 HEAD | cd7b07de328be75f9cf33b5c9ad877f31026e529 |
| 比较范围 | 24 个新增文件，全部位于 experiments/multimodal_output_portfolio/general_ndu_control_20261229/；没有修改或删除文件，没有 codex-rs 变更 |
| HEAD 单个提交 | 只新增 README_ZH.md、THEORY_ZH.md、SOURCE_FREEZE.json、ARTIFACT_MANIFEST.json 四件文档；不能把它的四文件统计当作相对 380dc 的完整增量 |
| 已有 ROG job | 1a2c0ac2b2f-49c7-130ba |
| request digest | bf1d0337e342907ddc609fb33cd80c6fb6787bff324a0080afdb34d11600ae57 |
| 本轮操作 | 只读 git show/git diff、源码与既有 JSON/日志、文件字节和 SHA-256；只新增本报告 |
| 本轮未执行 | solver/qualify、任何实验或测试、Rust、fmt、部署、commit、push |

差异范围由本地固定 Git 对象直接核对；对应[固定比较][compare]与[固定提交][commit]。下文所有数值结果均来自该 HEAD 已保存的 ROG 产物，本轮没有重跑。TemporalTrace V2 的 361/361、三个消费者 check 0、fix/fmt 0 属于 root 回报的另一阶段，本报告不将其作为 NDU 资格证据。

## 2. 固定源与 ROG 证据链

SOURCE_FREEZE 声明的五件科学源均与该 HEAD 的实际 blob 匹配，字节数、SHA-256 全部一致：

| 文件 | 字节数 | SHA-256 |
|---|---:|---|
| solver.py | 9868 | 8702b4439f45e5c6085cb173a83d6e800a2b875923760eca41f3d3ca2399b11f |
| problems.py | 1376 | 7ee2a0633fec72bd44e90abba227425329c72a5beba6f9d138222842bf057917 |
| qualify.py | 15078 | 3ec2e2bec37daf35e793760c9176200207e850aecf6b46de979017d051d4f110 |
| __init__.py | 58 | 5c47176c78049bae649643fcd1bd045b1a699afb5f007d0299037687adbdbaa5 |
| THEORY_ZH.md | 12115 | b1619b37ac3dcf72736bb2f2d44ee0bc2526455aab995bb113df6a453176484d |

另外六件 frozen ROG 产物也全部匹配：运行回执、摘要、stdout、stderr、原始 QUALIFICATION.json、CONTROL_NUMERICS.npz。其中原始 JSON 为 177409 字节，SHA-256 为 88a14873a266bc30ebe7c021aceb00fcb733689abf8dabed74666ddf0ac59da3；NPZ 为 366708 字节，SHA-256 为 4d46c6fbd004a31dbb1245d1368b5270ad96ff8c2bb45f567c81a006748288bb。[SOURCE_FREEZE][freeze]

还核对了摘要各主要字段与原始 JSON 的逐项一致性，包括 roots/tree/monotonicity/projection、非线性网格、常动作比较、策略回放、根预算、环境和执行时间；stdout/stderr 文本与回执一致。回执记录 exit_code=0、state=succeeded、output_complete/output_durable=true、日志未截断、reused=false。环境为 Linux、Python 3.14.4、NumPy 2.3.5、SciPy 1.16.3；qualification 自报约 1.12132 秒。[ROG 回执][receipt]、[原始报告][raw-report]、[摘要][summary]

这确认的是仓库内固定源与已保存执行证据的对应关系，并非本轮重新访问 ROG、验证远端当前状态或独立重现数值。NPZ 本轮只核对字节身份，没有重新计算数组。local_v1 的 solver/problems/init 源哈希与 ROG 相同，qualify 哈希不同；local_v2 的四件 Python 源哈希与 ROG 全部相同。旧版结果和旧 qualifier 归档被单独保留，不能混算为新执行。[源演进记录][evolution]

## 3. 求解的实际问题与控制范围

问题为一维圆周状态，长度 \(2\pi\)，终止时间 1，常数扩散 \(\sigma=0.8\)，动作标签 \(\{-1,0,1\}\)。动作同时改变漂移及运行收益：

\[
b_a(x)=0.35a+0.10\sin x,\qquad
g(x)=\sin x+0.3\cos(2x),
\]
\[
r_a(x)=0.15\cos x+0.08a\sin(2x)-0.06a^2,
\qquad
f_a=r_a-0.2u+0.35\tanh u+0.45\tanh z.
\]

终值、收益、动作成本和 driver 系数固定；求解器没有训练或调整效用目标。每个动作候选共享同一个下一时间价值函数，但使用该动作自己的条件转移、均值和 Z 投影。策略返回时间/状态上的动作索引表；不是直接执行这些动作。[problems.py:L7][problem]、[solver.py:L156][solver-action]

这里的“一般非 entropic”仅指受实现支持的 driver 族，同时非线性依赖 U/Z，且不要求 entropic 二次 Z 形式。它不覆盖任意 driver、任意维数或任意神经网络。tanh 曲率改变符号，理论也明确没有证明全局凹性或全局风险厌恶公理。[THEORY_ZH.md:L3][theory-model]

有限模型中的 exact Bellman 算子逐状态枚举所有允许动作并取最大。单调性允许向后归纳：任何只利用已观察状态/分支历史、不预见下一创新的策略，其各分支价值均被 Bellman 值支配；按最小索引处理平局的 Markov 反馈表可取得等号。因此“全有限控制”的依据是该模型上的直接归纳证明，而非只比较三种常动作、只得到零 control_gap，或只做一次策略回放。[THEORY_ZH.md:L128][theory-control]、[solver.py:L170][solver-solve]

F64 程序实际返回近似根和计算选出的反馈表。精确算子定理与该反馈表的数值误差预算应分别陈述，不能将浮点输出直接称为机器级精确最优解。

## 4. 单调门、真实协方差与正交余项

设 \(h=L/N,\Delta=T/M\)。三点概率为
\[
p_-=\frac q2-\frac{b\Delta}{2h},\quad
p_0=1-q,\quad
p_+=\frac q2+\frac{b\Delta}{2h},\qquad q=\frac{\sigma^2\Delta}{h^2}.
\]

圆周索引取模，但创新使用未取模的局部增量 \(-h,0,h\)。代码重新中心化浮点创新，并从实际概率计算协方差，未假定其等于 \(\Delta\)：
\[
\xi_j=(D_j-b\Delta)/\sigma,\quad
\Sigma=E[\xi^2]=\Delta-b^2\Delta^2/\sigma^2,\quad
z=\frac{\sum_jp_jy_j\xi_j}{\Sigma}.
\]

主要求解准入与证明假设一一对应：

| 条件 | 实际实现与意义 |
|---|---|
| 有限 profile | 动作 1–32 个且标签有限、互异；nodes 为 8–4096，steps 为 1–65536；steps×nodes×actions 不超过 16000000 |
| 非负转移 | 每个实际概率均有限且落在 [0,1]；记录 mass_error；实数公式下总质量为 1 |
| 可逆噪声投影 | 协方差须有限且至少为 float tiny；零扩散在 Problem 构造时拒绝 |
| 隐式唯一根 | \(m_u=1-\Delta(|\alpha|+|\kappa|)>64\epsilon\) |
| 全局逐坐标单调充分门 | 每个因子 \(1-\Delta|\beta||\xi_j|/\Sigma>64\epsilon\)；概率可以为零，要求正的是该保守因子 |
| 默认网格的边界 | 默认 steps 预先照顾扩散和 u 门，之后仍显式检查 z 门；不是任意合法系数都自动得到可准入网格 |

来源：[solver.py:L47][solver-profile]、[solver.py:L76][solver-grid]、[THEORY_ZH.md:L88][theory-gates]。

对隐式根 \(T^a(y)\)，
\[
\frac{\partial T^a}{\partial y_j}
=\frac{p_j(1+\Delta f_z\xi_j/\Sigma)}{1-\Delta f_u}.
\]
正分母和上述保守 z 门给出各偏导非负；利用 \(E[\xi]=0\) 得到 sup 范数 Lipschitz 界 \(C_\Delta=(1-\Delta L_u)^{-1}\)。门是充分而保守的条件；拒绝 profile 不等于证明其连续模型无解。资格保存了门外代数反例：提高一个 successor 值 1，当前值变化为 −0.125；同时另测非法 profile 被拒绝。[理论单调门][theory-gates]、[资格实现:L81][qualify-gates]

三点创新一般还需要 \(R_j=y_j-m-z\xi_j\)，满足 \(E[R]=E[R\xi]=0\)。主 solver 保留完整三分支值并直接计算均值/投影，没有假设 \(y=m+z\xi\)；但 solve 返回对象不输出每个时刻/分支的 R，资格程序另外重构并检查它。故“正交余项在数学分解和资格中已处理”成立，“完整路径级 U/Z/R 生产接口已交付”不成立。[THEORY_ZH.md:L51][theory-noise]、[qualify.py:L45][qualify-projection]、[solver.py:L208][solver-return]

## 5. 根残差预算的确切含义

求根方程为
\[
F(u)=(1-\Delta\alpha)u-\Delta\kappa\tanh u
-\{m+\Delta[r+\beta\ell(z)]\}=0.
\]
在隐式门内 \(F'(u)\ge m_u>0\)，根唯一；由 \(|\tanh u|\le1\) 得到封闭根区间。程序使用区间保护的 Newton/二分，最多 64 次更新；残差条件为 \(|F(u)|\le4\times10^{-14}(1+|u|)\)，未达条件则报错。其返回值是本步所有动作/状态最大绝对残差，不是以迭代次数代替残差。[solver.py:L125][solver-root]、[THEORY_ZH.md:L70][theory-root]

令 \(r_n\) 为各步最大根残差，代码按
\[
E_M=0,\qquad E_n=C_\Delta(E_{n+1}+r_n)
\]
反向累计。对精确系数、精确条件聚合及相应真实残差界，精确 Bellman 值和计算价值之差至多为 E；计算所选反馈表的精确固定策略评价同样满足 E 界，因而
\[
0\le V_n-W_n^{\hat\pi}\le2E_n.
\]
源码第 203 行与此递推一致。[solver.py:L192][solver-budget]、[THEORY_ZH.md:L147][theory-budget]

ROG N128 的记录为 \(E_0=8.560606423233432\times10^{-12}\)，根误差项对应的策略差距预算 \(2E_0=1.7121212846466865\times10^{-11}\)。这**没有包围概率/协方差/聚合/残差求值/预算递推自身的完整 F64 舍入**，也未覆盖连续离散化误差、Z 误差或真实任务效用偏差。没有区间算术或向外舍入证书，不能把这个数宣传为实际机器输出相对连续最优控制的总误差上界。[SUMMARY_ROG_V2.json:L188][summary-grid]、[理论预算限制][theory-budget]

另外，c_n 是计算候选与计算所选动作的值差；全枚举 argmax 时为零本就是选择操作的结果。最小动作分离度也有保存，但当前没有据此提供每个状态“动作与连续最优控制一致”的证书。[solver.py:L194][solver-budget]、[qualify.py:L221][qualify-evidence]

## 6. 已有数值结果及 oracle 独立性

以下为固定 ROG 产物，不是本轮新执行：

| 资格 | 已保存结果 | 能支持什么 |
|---|---|---|
| 独立 Brent 根 | 256 例；最大根差 9.28146e-14；主求根器最多 4 次更新 | 两种求根实现的一致性，限于抽样系数与输入 |
| 坐标单调性 | 432 个坐标导数；中心差分最大差 2.20576e-11；最小解析导数约 0.182108 | 公式/实现数值核对；全域结论仍来自门与证明 |
| 独立完整小树 | 8 状态、3 时间步、3 动作；6560 节点、2184 个根；最大值差 2.55351e-15 | 不用 memoization；树自行计算转移/协方差/Z，并用 Brent 根，没有调用主 solver 的 transition/root |
| 线性解析配置 | 9 个参数配置×4 网格，共 36 次求解；原始记录的 U/Z refinement 标记均为 true | 解析公式只在 qualifier 中调用，未用于生成未知非线性解 |
| 计算策略回放 | 最大差 0 | 同一主算子的内部一致性，不是独立 oracle |
| 实际协方差对照 | 错用 dt 分母的单步动作值差 0.0156350753；beta=0 时差 0 | Z 通道确实影响该目标，不能偷换协方差 |
| 正交余项对照 | 三点余项方差最大 1.131219076；二点对照约 1.97e-32 | 单个创新不足以表示一般三分支中心化随机变量 |
| 拒绝案例 | CFL、z 单调门、隐式唯一性、零扩散、非法策略五类均记录拒绝 | 不是所有可能边界或任意 callback 的穷尽覆盖 |

来源：[摘要][summary]、[原始报告][raw-report]、[独立根实现][qualify-root]、[独立树实现][qualify-tree]、[线性资格实现][qualify-linear]。

非线性 refinement 使用同一个 solver 的 N512/M5313 解作参考，参考 work_cells_actions=8160768。不是解析解，也不是独立数值算法：

| N | M | U 对 N512 的最大差 | Z 对 N512 的最大差 |
|---:|---:|---:|---:|
| 16 | 6 | 0.0190620885 | 0.0821900972 |
| 32 | 21 | 0.00544400581 | 0.0215037343 |
| 64 | 84 | 0.00132384068 | 0.00566247536 |
| 128 | 333 | 0.000319878964 | 0.00133784102 |
| 256 | 1329 | 0.0000640249697 | 0.000269423967 |

每级改进和最终阈值有实际断言。N128 反馈值的均匀网格均值为 0.1417471019；常动作 −1、0、+1 的均值分别为 −0.0568628390、−0.00468373349、−0.0754681353，每状态最小增益分别为 0.00229734896、0.0353723307、0.00363059016。这些是固定 sin/cos 数值任务的效用值，不是文本、音频、图像或视频质量。[摘要网格与策略比较][summary]、[refinement 实现][qualify-refine]

## 7. CTRL/NDU、连续模型与多模态计划的闭合矩阵

| 层次 | 本增量已闭合/已获得 | 尚未闭合 |
|---|---|---|
| 有限标量控制 | 固定合法模型的唯一根、单调算子、全有限动作 Bellman、对非预见历史策略的最优性、稳定性、根误差传播；有固定源 ROG 资格 | 任意 driver、任意维数/动作空间、机器级全误差证书 |
| 连续价值 | 光滑测试函数下的一致性推导；在比较原则、正则性及持续准入等条件下讨论价值的 viscosity 极限 | 无本实例有限网格的连续总误差率；不自动得到 Z 强收敛、反馈表收敛或连续动作最优性 |
| 神经 NDU | 可为限定任务提供目标值/反馈表，作为后续近似控制器的数值参考 | 无神经求解器训练、学习 driver 偏差界、近似 Bellman/策略误差资格 |
| HCSN/多模态 | 明确未来接入所需的状态、噪声、动作、效用契约 | 无真实 encoder/decoder；未证明 HCSN 输出为该一维 Markov 状态；未实现预算结转、随机截止和真实资源动作 |
| HIA/生产 CTRL | 有可参考的有限 profile、admission 和证据字段 | 本增量无 HIA/Rust adapter、operation owner、durable state 或生产预算计量；静态 work 上限不等于实际内存/时延资格 |

来源：[THEORY_ZH.md:L163][theory-continuous]、[THEORY_ZH.md:L192][theory-interface]、[solver.py:L76][solver-grid]。

连续极限还要求近似根局部误差除以 dt 趋零。固定 F64 求根容差、固定 nodes/steps/work 上限不提供任意细网格极限；不能从五级同算法 refinement 反推这一条件已经验证。精确有限算子的理论证明与当前有界程序的渐近资格是两件事。[THEORY_ZH.md:L180][theory-limit]

对七族进度的建议记录是：**CTRL 新增研究级有限非线性 NDU 控制参考及资格；VERIFY 可引用这些源/门/结果作为数值审查证据。** 不据此提高 PERC、MEM、PRED、ACT、LEARN 的生产完成度，也不把数值动作标签解释为真实外部动作授权。

进入 HCSN stem 或真实多模态控制前，最少还需明确并核验：状态的充分性与条件转移；真实创新/协方差及必要正交余项；预算/截止如何进入状态与合法动作；固定任务终值及效用的独立验证；近似或学习算子的额外误差预算；最终生产 owner/资源/效应契约。这些是接口缺口，不是本次 24 文件已经提供的能力。[接口限定][theory-interface]

## 8. 审阅发现与交付边界

在已读固定问题、有限门、根求解、Bellman 递推及声明的精确算术范围内，未发现需要报告为 P0/P1/P2 的具体运行缺陷或证明与实现的直接矛盾。没有提出源补丁，本轮也未修改任何实验/Rust/门限/已有结果。

需要保留的覆盖边界是：独立完整树只测 N8/M3；较大非线性网格仍用同算法参考；固定策略回放是内部一致性；浮点整体误差、连续 Z/策略收敛、高维与真实媒体没有资格证据。原始报告的 all_passed=true 只表示已定义 qualification 的断言成功，不能升级上述范围。

本文件是唯一新增交付。没有重复执行实验或测试；未创建代理；未触及其它工作区文件、既有门限、核验数据或 CODEX_SANDBOX_*。

## 固定源索引

以下全部绑定 cd7b07de328be75f9cf33b5c9ad877f31026e529；文中定位为该固定版本的源行号。这里只引用本增量的一手源码与产物，不重复外部文献综述。

[compare]: https://github.com/TrillionniumFoundation/hepta-private-ci/compare/380dc7fabb66e6516cfb79bb6a2a55d2039009fe...cd7b07de328be75f9cf33b5c9ad877f31026e529
[commit]: https://github.com/TrillionniumFoundation/hepta-private-ci/commit/cd7b07de328be75f9cf33b5c9ad877f31026e529
[readme]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/README_ZH.md
[freeze]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/SOURCE_FREEZE.json
[receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/ROG_RUN_RECEIPT.json#L61
[raw-report]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/results_rog_v2/QUALIFICATION.json
[summary]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/SUMMARY_ROG_V2.json
[summary-grid]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/SUMMARY_ROG_V2.json#L188
[evolution]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/LOCAL_SOURCE_EVOLUTION.json
[problem]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/problems.py#L7
[solver-profile]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/solver.py#L47
[solver-grid]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/solver.py#L76
[solver-root]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/solver.py#L125
[solver-action]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/solver.py#L156
[solver-solve]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/solver.py#L170
[solver-budget]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/solver.py#L192
[solver-return]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/solver.py#L208
[qualify-root]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/qualify.py#L20
[qualify-projection]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/qualify.py#L45
[qualify-gates]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/qualify.py#L81
[qualify-tree]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/qualify.py#L129
[qualify-linear]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/qualify.py#L161
[qualify-refine]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/qualify.py#L180
[qualify-evidence]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/qualify.py#L221
[theory-model]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/THEORY_ZH.md#L3
[theory-noise]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/THEORY_ZH.md#L51
[theory-root]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/THEORY_ZH.md#L70
[theory-gates]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/THEORY_ZH.md#L88
[theory-control]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/THEORY_ZH.md#L128
[theory-budget]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/THEORY_ZH.md#L147
[theory-continuous]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/THEORY_ZH.md#L163
[theory-limit]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/THEORY_ZH.md#L180
[theory-interface]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd7b07de328be75f9cf33b5c9ad877f31026e529/experiments/multimodal_output_portfolio/general_ndu_control_20261229/THEORY_ZH.md#L192
