# PFT 源文定点核验与当前权重编辑研究的对应

审计日期：2026-12-31（America/New_York）。这是只读源文核验。下面的实验数字均为论文报告值，本轮没有将其重新运行成新的实验。配套文献笔记：editing_literature.md。

## 1. 结论

当前《A Parameter Field Theory of LLMs》已经包含具体完整状态、有限步 backward recursion、指定 fully coupled FBSDE 族的 coercivity 定理、投影残差、值转移恒等式、低维控制求解和真实 checkpoint 实验。审阅时主分支concept_only标签指向旧稿，不能代替当前源文判断；本轮已在39c49f5c3447ec9ccb5c2b550a933e07820cc571更新导航并保留历史范围。

但是，论文中的初始状态是已知训练系统的参数、优化器记忆和采样上下文；终端边界是已经定义的成本或效用。它们不是自然语言 prompt 与最终答案。当前理论没有证明只凭一对输入输出唯一反推未知全权重，也没有证明所有真实模型上的无梯度、高效、异步去中心化训练。

能落地的接口是：固定checkpoint、干预空间和损失；测量字段与记忆；检验闭合残差；用较小矩阵求解；把模型误差传回真实目标；对所有费用和真实消费者表现逐层验收。

## 2. 固定身份与导航差异

| 对象 | 固定身份 / 路径 | 范围 |
|---|---|---|
| hepta-papers main | faa3ed00f56c7610ef92caa813c501c04c24722f | catalog、家族标签、PFT研究平台 |
| journal/jmlr 实际 HEAD | b7d754cd9549595dda77432accbc3c9d0a62b87b | 从GitHub ref取得，论文读取固定到该SHA |
| 论文入口 | papers/LLM_theory/source/main.tex | blob 5a15f7b0cabe1bf97e8c7628677f6da544598b23，109行 |
| 论文source子树 | 44f243fba7c538c80b7a5504925cc2698d1f9c50 | 递归43项 |
| hepta-paper main | 156938b3f0ddea97660409e7d3f01411839d4501 | 递归2642项，truncated=false，没有.tex或PFT/FBSDE/parameter-field命名文件 |

最后一项是完整路径检查，不是全仓每一文件内容的语义检查。

[catalog/papers.yaml](https://github.com/TrillionniumFoundation/hepta-papers/blob/faa3ed00f56c7610ef92caa813c501c04c24722f/catalog/papers.yaml#L1223) 第1223–1238行将 LLM_theory 指向 journal/jmlr。其blob为 b04f8ede801f3210f1b6b27e0e78f380cd89025b。

[family_89c1844666.md](https://github.com/TrillionniumFoundation/hepta-papers/blob/faa3ed00f56c7610ef92caa813c501c04c24722f/docs/research-families/current/family_89c1844666.md#L9) 第9、15行为concept_only，第17行描述旧稿理论问题，第24–25、32行固定指向 dee656b7b4042edfcc254c541f87fe10a4248d2f。该文件blob为950639a7ab41b0cd365423536740cc5f8f80b6b0。因此须补一条当前来源和范围说明，而不是简单把状态改成“全部闭合”。

[main.tex](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/main.tex#L64) 第64、72行标注 revised November 2026 / JMLR-25-1656；这是手稿内部信息，本审计不据此推断外部录用。

## 3. 定义、边界和成本

以下论文路径均相对于 papers/LLM_theory/source/，固定提交为 b7d754cd9549595dda77432accbc3c9d0a62b87b。

| 核验问题 | 文件、blob SHA、行号 | 核验内容 |
|---|---|---|
| 初始状态 | [sections/02_framework.tex](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/sections/02_framework.tex#L4)，3c015f2b4511d16ec2c7b095cbe2481735e684db，4–21 | X=(U,M,C)，即参数、优化器记忆、数据/采样上下文。更新Ψ和采样律已给定 |
| 场的定义 | 同文件31–38 | H(X)是指定观测，例子为面板token loss和投影动量；相对参考状态作归一化 |
| 目标与终端 | 同文件42–53、55–88 | 定义终端Φ、运行成本r；V_T=Φ(X_T)是future cost，不能把目标文本直接当V_T |
| 离散adjoint | [sections/03_analysis.tex](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/sections/03_analysis.tex#L89)，77b99207cddc0194951b3e1ce2d24bd516b24232，89–96 | p_N=∇Φ，reverse differentiation明确出现 |
| 方向微分成本 | [sections/05_feedback_control.tex](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/sections/05_feedback_control.tex#L90)，c952d61f7c9bacc26e73f7d037de6c395a39e495，5、90–107 | 导数来自实际token loss与optimizer；使用JVP/HVP、梯度/Gram谱 |
| 连续极限范围 | [appendix/08_field_estimation_geometry.tex](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/appendix/08_field_estimation_geometry.tex#L392)，6d3dd87f2ac12c6aa41662524e6fc91fcb4751e6，392–435、508–516 | 固定维数、有限梯度总体、独立minibatch、平滑性/有界性、h→0受控fluctuation limit；momentum另用有限步完整状态处理 |

核心边界为
\[
dX_t=b_{T_t}(X_t)dt+\Sigma_{T_t}(X_t)dW_t,\quad X_0=x_0,
\]
\[
dV_t=-[r_{T_t}(X_t)-\delta V_t]dt+Z_t\,dW_t,\quad V_T=\Phi(X_T).
\]
目标文本必须通过模型读出、损失或约束映射到Φ/r及作用空间，不能省略模型和观测。

离散伴随为
\[
p_N=\nabla\Phi(X_N),\quad
p_k=\nabla_xr_k+(D_x\Psi_k)^\top p_{k+1},
\quad
\nabla_{a_k}J=\nabla_ar_k+(D_a\Psi_k)^\top p_{k+1}.
\]
因此“有backward方程”不等于“完全不使用反向微分”。解析、方向微分和无梯度代理各自的信息/计算成本须区分。

## 4. fully coupled FBSDE 已有实质结果，但有明确适用域

sections/03_analysis.tex 第8–67行给出特定标量族：
\[
dU=b_\varepsilon(U,\mathcal Y,a)dt+
[\eta(\mathcal Y)\sigma_u-\kappa Z]dW,\quad U_0=u,
\]
\[
d\mathcal Y=-f(U,\mathcal Y,a)dt+ZdW,\quad\mathcal Y_T=0.
\]
这里效用越大越好，与成本V的约定不同。系数、作用集合、sigmoid宽度均指定。全局有限时域结果依赖
\[
A_0=q_u-k_RM_1>0,\qquad
B_0=a_v-L_\eta M_1>
D_0^2/(2A_0)+E_0^2/(2\kappa)
\]
和给出的平滑/有界条件。

[appendix/02_inherited_theory.tex](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/appendix/02_inherited_theory.tex#L23)，blob bfb74ef426da795091908a49c2fc67b638cd57b6，第23–73行推导交叉能量不等式并调用单调continuation，第76–88行给出可行具体系数，第90–110行得到
\[
Z=\frac{\partial_uw\,\eta(w)\sigma_u}{1+\kappa\partial_uw},\qquad \partial_uw\ge0.
\]
主定理还给出固定控制、同Brownian空间下平滑宽度趋零的状态收敛，以及sharp-HJB envelope结论。

这些命题不能直接推广为“任意Transformer满足这些条件”或“给定输入输出，未知权重唯一”。本轮核验阅读了相关命题与关键推导，没有声称独立认证全部外部定理适用条件。

## 5. 对 Hepta/WSP 实际有用的接口

### 5.1 闭合残差要测量

sections/05_feedback_control.tex 第9–39行保留
\[
Y_{k+1}=F_kY_k+D_ka_k+\cdots+R_kZ_k,\quad
R_k=C_{k+1}A_k-F_kC_k.
\]
第41–70行说明相同loss但不同momentum可产生不同下一步loss。只交换当前loss或终端目标不足以建立同一个完整状态。

appendix/08_field_estimation_geometry.tex 第518–575行给出
\[
R_t=(\dot C_t+C_tA_t)(I-C_t^\dagger C_t).
\]
R=0等价于相同场的所有完整状态具有相同投影漂移；省略RZ造成的轨迹误差由
\[
e^{aT}\int_0^T(\mathbb E\|R_tZ_t\|^2)^{1/2}dt
\]
控制。它是判断低维字段/neuron压缩是否丢失控制信息的可检验接口。

### 5.2 小矩阵求解与端到端收益不同

sections/05_feedback_control.tex 第134–176行用
\[
W=a_0I+D^\top PD,\quad A_{\rm fld}=a_0I_r+PDD^\top,\quad
W^{-1}D^\top=D^\top A_{\rm fld}^{-1}
\]
把m维作用求解化为r维场求解；a0=hλ>0，P可半正定，D可降秩。A_fld一般不对称。主要代数成本为O(r³+mr²)，实际仍需观测、方向微分、参考构造、更新和质量检查。

### 5.3 近似误差回到真实目标

sections/03_analysis.tex 第166–219行把实际条件均值/协方差与名义二次值函数的误差写成residual telescoping identity。它条件化于完整状态，允许观测场非Markov；但需要沿实际策略估计误差，并单独计入模型刷新。此接口可用于保护与候选选择，不能把局部拟合残差直接当generation正确率。

## 6. 实验中的正结果、负结果与统计单元

| 层级 | 固定源文位置 | 报告及限制 |
|---|---|---|
| 方向式构造 | [sections/06_experiments.tex](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/sections/06_experiments.tex#L34)，550cefc519125fdcc4b4ba2fdb97ca7b95694d15，第34行 | 6416 changing coordinates时构造6.32–10.10倍；116维时物化更快。组件优势有规模条件 |
| 小Riccati | 同文件36–45行 | 48 construction cells最大差5.685×10^-14；116作用维组件5.81/5.23倍；16维比值0.66/1.05 |
| adapter首轮 | 同文件47行 | 48cells、110592 paired paths；96 simultaneous mean intervals全含零。另行冻结跟进24cells对fixed-myopic成立，对nonlinear open-loop仍未解决 |
| momentum比较 | 同文件49–61行 | rolling均值48/48改善；bounded-law240 simultaneous intervals全含零。rolling对refreshed myopic执行2.98倍、对nonlinear open-loop16.065倍 |
| fresh whole backbone | [sections/06_fresh_results.tex](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/sections/06_fresh_results.tex#L3)，078fc7c6b66e85ae22683f42d08d3a3da0ea3190，第3–31行 | 6cells×4paired paths，72rollouts，76参数组；tracking+effort均值5/6好，独立512-context NLL仅3/6好；执行2.028–2.133倍 |
| 校准跨规模 | [sections/06_scale_control.tex](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/sections/06_scale_control.tex#L3)，976856012c312468842309ffae7bf0b8435da05f，第3–16行 | 每checkpoint2calibration paths、4evaluation paths，存在70M原目标负结果 |

校准表：

| checkpoint | myopic J | rolling J | ΔJ=myopic−rolling | ΔNLL（nats/token） | 执行秒myopic/rolling |
|---|---:|---:|---:|---:|---:|
| Pythia-14M | 11.981 | 4.033 | +7.948 | +0.097×10^-4 | 2.765/5.825 |
| Pythia-70M | 23.537 | 24.584 | −1.047 | +0.429×10^-4 | 12.147/26.311 |

论文支持“方法可执行，某些定义目标有效”，尚不支持“真实LLM稳定质量提升且端到端更快”。不能把配对路径数量、token数量和独立模型数量混成一个样本量。

## 7. 与主分支工程包的对应

[research_platforms/pft_feature_transport_20261230_f19daf54/README_ZH.md](https://github.com/TrillionniumFoundation/hepta-papers/blob/faa3ed00f56c7610ef92caa813c501c04c24722f/research_platforms/pft_feature_transport_20261230_f19daf54/README_ZH.md#L7)，blob 8c39e3667da20e999d79fef6c810fdc293c605ac，第7行已明确端点不足以一般性地辨识全部参数，并说明HIA不增加端点信息。第15–25行还区别：

- HCSN教师SSE大幅下降与实际正确终端636→637。
- P1/P2达到margin，但终端正确数580/768、585/768，保留失败。
- 11维约束存在精确不相容证明。
- 77维提升有精确可行点，但witness范数约619533，未等于F32可用候选。
- LQ/FBSDE的12个100位控制不包含真实模型。
- 完整Pythia的base40旧特征一致性门失败，权重身份匹配不等于消费者正确。

这是该固定提交的状态，父任务审计后续提交时应分别登记，不能用旧状态盖掉新结果。

[LQ_FBSDE_PROOF_ZH.md](https://github.com/TrillionniumFoundation/hepta-papers/blob/faa3ed00f56c7610ef92caa813c501c04c24722f/research_platforms/pft_feature_transport_20261230_f19daf54/theory/scalar_lq_fbsde_v1/LQ_FBSDE_PROOF_ZH.md#L16)，blob 752bdcf0a5681b30665ac20de97911296a0b850a，第16、83–104行给出软二次费用对应的终端adjoint \(Y_T=\kappa(X_T-y)\)，并非 \(Y_T=y\)；第198–210行明确不将已知系统求解扩张为未知LLM恢复。

## 8. 与公开 WSP 证据交叉后的建议

1. 使用依赖当前checkpoint和任务信息的程序p(W,I)，在当前特征上重算修改。WeightCode中的可迁移程序和固定delta不同；PFT同样需要指定实际状态。
2. 对照必须包含成本匹配的LoRA/BP、解析readout、直接HIA程序及PFT。ROME/MEMIT/AlphaEdit最后更新可解析，但目标向量依赖梯度优化；不能隐去它们或PFT自身的导数成本。
3. 去中心化节点交换共同baseline、字段定义、优化器记忆/残差、特征指纹、保护约束和候选足够统计。不同快照的统计不能未经重基直接合并。
4. 分别验收局部可行、F32可用、真实消费、保留通过、端到端成本优胜。现有工程包与论文都有这些层级不等价的实例。
5. HIA适合把矩阵求解、投影、坐标转换、快照契约与残差检查做成可核验原语；语言本身不能补足不可辨识信息。
6. 公开WSP实验只用于提出控制组、计费和验证协议。其正负结果不能直接外推到HCSN或本项目Pythia。WeightBench/WeightCode/WSP-Scope和12月30日系统研究的模型、训练数据权限、调用预算、预训练状态、任务及评价集合均须保留。
7. 当前阅读的论文没有建立异步多节点多编辑在真实Transformer上的全局收敛与稳定保留保证。联合forward、stale-feature检测、冲突拒绝/重算和通信成本仍需实证。

## 9. 核验范围

完整读取main、introduction、framework、analysis、feedback_control、experiments、fresh/scale results、observation_estimation和conclusion；对大型证明附录读取相关定义、命题与关键推导，未声称逐行认证全部证明。hepta-paper执行未截断全树路径检查。没有修改远端，没有新增模型运行，没有把论文原实验计为本轮执行。

