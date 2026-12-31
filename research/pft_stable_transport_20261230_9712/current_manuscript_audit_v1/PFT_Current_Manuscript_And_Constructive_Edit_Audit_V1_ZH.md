# PFT 当前稿、FBSDE 端点与 Cell 权重编辑：综合审阅 V1

## 结论与范围

**当前 PFT 稿件已经建立了一组有条件的参数场控制、投影闭合和误差核算结果。已知 prompt 与期望答案，仍不足以识别大模型的历史权重；由这对端点直接获得一般未知参数场，也不是受审 FBSDE 定理的结论。可执行的推进方向是：取得已知父模型，在明确编辑空间内求解带保护约束的编辑，再用真实模型与实际存储权重复核。**

当前研究不能继续归为“只有概念”。稿件包含有限步更新、完整优化器状态的 tangent、条件矩价值恒等式、局部随机极限、全耦合标量 FBSDE 和多组实验；这些结果需要与“从答案自动解出全部权重、普遍比训练更快、实现高效物理去中心化训练”的目标分别评价。

论文固定来源为 `TrillionniumFoundation/hepta-papers` 的 `b7d754cd9549595dda77432accbc3c9d0a62b87b`，路径 `papers/LLM_theory/source/`。主分支 `39c49f5c3447ec9ccb5c2b550a933e07820cc571` 已在研究家族记录中指向这一稿件，先前的 `concept_only` 标签属于历史状态。[研究家族记录](https://github.com/TrillionniumFoundation/hepta-papers/blob/39c49f5c3447ec9ccb5c2b550a933e07820cc571/docs/research-families/current/family_89c1844666.md)

本轮取得并按 Git blob、字节数核对 30 个源文件。根节点完整读取 main、framework、analysis、feedback control、全耦合 FBSDE 附录02、主实验及 fresh/scale 相关部分；独立审阅者完整读取附录08和三份相关节，并按依赖阅读另两份证明文件的指定小节。**30 文件来源获取不等于逐行审完全部证明。** 范围与身份见同包来源清单及独立审阅清单。没有重跑论文实验，没有改动原论文。

## 1. 端点的类型

论文使用完整训练状态

\[
X_k=(U_k,M_k,C_k),\qquad X_{k+1}=\Psi_k(X_k,I_{k+1},a_k),
\]

包含参数、优化器记忆及决定未来采样/更新的上下文。参数场是事前固定的观测，例如 \(Y_k=[H(X_k)-H(\bar X_k)]/\sqrt h\)。

|对象|受审结果中的含义|input / answer 之外还缺什么|
|---|---|---|
|Prompt|一次推理的输入|父模型、骨干特征、训练状态|
|\(X_0\)|训练或控制系统初态|参数、optimizer memory、context 的实际值|
|\(\Psi\)、采样 law|给定系统的更新规则|loss、梯度总体、采样时序、可用控制|
|\(H,DH\)|选定观测及方向响应|观测定义、JVP/HVP 或其他系数取得方法|
|期望答案|可用于指定行为目标|解码规则、允许编辑块、保护与成本|
|\(V_T=\Phi(X_T)\)|终端成本边界|成本函数及其与真实行为的对应|

自然语言答案不是伴随变量或终端 value 的数值。把答案转成终端 loss 可以定义优化问题，但没有自动提供动力学、导数与可达性。模型深度、token 步和训练时间也不是同一时间轴。[framework](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/sections/02_framework.tex)

## 2. 端点不识别历史权重

取线性模型 \(f_w(x)=w^\top x\)。给定非零 \(x\) 和 \(y\)，若 \(w_0^\top x=y\)，则任意 \(v\in\ker x^\top\) 都满足 \(f_{w_0+v}(x)=y\)。维数大于一时通常有无穷多解。多组观测后的自由度取决于观测秩。唯一最小范数解是添加选择准则后的一个解，不是历史权重识别定理。

注意力还有函数不变的坐标变换：

\[
W_Q\mapsto W_QA,\quad W_K\mapsto W_KA^{-T},\qquad
W_V\mapsto W_VB,\quad W_O\mapsto B^{-1}W_O.
\]

适用结构下它保持乘积与函数。RoPE 需要与实际相对旋转的交换条件；标量倍单位阵仍给出非平凡例子。即使掌握全部输入上的函数，也不能不加 gauge 约束就识别所有因子。论文的这些不变性支持几何研究，同时排除了无条件的历史参数唯一恢复。[附录08](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/appendix/08_field_estimation_geometry.tex)

可用目标是：在已知 \(\theta_0\) 附近，选择满足行为与保护约束的 \(\Delta\theta\)。它可以有唯一最小代价解，而无需宣称识别未知历史模型。

## 3. FBSDE 已证明的对象

根节点完整审读附录02的全耦合标量族。漂移、扩散、driver、terminal condition 和 admissible controls 已给定，证明使用单调性与 coercivity，包含

\[
A_0=q_u-k_R\lVert R'\rVert>0,\qquad
B_0=a_v-L_\eta\lVert R'\rVert>
\frac{D_0^2}{2A_0}+\frac{E_0^2}{2\kappa}.
\]

在所述条件内，论证给出有限时域适定性、矩与稳定性估计，处理 \(U+\kappa Y\) 的噪声抵消、decoupling relation、动态规划与 HJB。审阅核对能量符号、连续化用途、终端变换和宽度近似估计，在受审范围未见实质公式错误；仍依赖其声明的标准单调 FBSDE 与 comparison 结果，本轮没有从基础重证所有被引用定理。

它们是已知系数、特定标量反馈结构下的边值结果，没有把任意 Transformer 的未知数十亿参数从 prompt/answer 映射为这一族。**给定方程的解唯一，不等于未知方程的系数由两个端点唯一决定。**[附录02](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/appendix/02_inherited_theory.tex)

有限 Bellman 与 adjoint 将真实有限步训练作为受控系统，有独立价值；但 adjoint 中的 \(D\Psi\) 是复合映射的反向链式法则，不意味着 BP 或导数取得成本已经消失。[analysis](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/sections/03_analysis.tex)

## 4. 软跟踪不自动满足硬端点

论文的一步问题为

\[
\min_u\frac12\lVert\mu+hJu-r\rVert^2+\frac{h\lambda}{2}\lVert u\rVert^2,
\qquad h,\lambda>0.
\]

正确的解 \(u^*=J^\top(\lambda I+hJJ^\top)^{-1}(r-\mu)\) 留下残差

\[
r-(\mu+hJu^*)=\lambda(\lambda I+hJJ^\top)^{-1}(r-\mu).
\]

例如 \(J=h=\lambda=r=1,\mu=0\)，可达目标为 1，但最优动作与端点都是 \(1/2\)。这是代价取舍的正确结果。要求精确答案时应另立硬约束问题，检查原模型的实际端点。[feedback control](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/sections/05_feedback_control.tex)

其 effort 作用于缩放控制：局部 SGD 干预每步为 \(h\sqrt h Ba\)。因此 \(h\lambda\lVert Ba\rVert^2/2\) 不是最终存储权重的范数预算；实际编辑还需记录 \(\Delta\theta\)、舍入、写入范围与真实误差。

## 5. 降维与随机极限的条件

### 5.1 相同场不保证相同未来

有限步投影有精确恒等式

\[
Y_{k+1}=F_kY_k+D_ka_k+C_{k+1}d_k+C_{k+1}w_{k+1}+R_kZ_k^X,
\quad R_k=C_{k+1}A_k-F_kC_k.
\]

删掉最后一项才成为近似，误差依赖实际策略分布中的 \(R_kZ_k^X\)。取 \(C=(1,0)\)、\(A=\begin{pmatrix}0&1\\0&0\end{pmatrix}\)：\((0,1)\)、\((0,-1)\) 都有场 0，场导数却分别为 1、-1。Momentum/Adam 记忆、隐藏参数和变化上下文均可能造成该障碍。论文给出的闭合判据与 residual 正是需要测量并保留的条件。[附录08](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/appendix/08_field_estimation_geometry.tex)

### 5.2 弱极限不自动传递无界平方成本

独立审阅核对 fixed-dimension、fixed-population、fixed-batch、有限时间的 controlled fluctuation CLT；每步 \(h\sqrt h\) 干预对应已知参考轨迹附近 \(O(\sqrt h)\) 波动，噪声和余项尺度一致。它不是任意尺度权重重构定理。

令 \(g_i=B=\alpha=0\)、参考为0，\(Z_0^h=h^{-1}\mathbf1_{A_h}\)、\(\Pr(A_h)=h^5\)。有 \(E|Z_0^h|^4=h\to0\)。取光滑 \(H(u)=u+e^{u^2}-1\)，场仍弱收敛至0，但

\[
E\left|\frac{H(\sqrt h Z_0^h)-H(0)}{\sqrt h}\right|^2
\ge h^4(e^{1/h}-1)^2\longrightarrow\infty.
\]

这满足所述 CLT 条件，**没有推翻原弱收敛定理**；它排除无附加条件的二次期望成本推论。需要 uniform integrability、增长限制或适当矩控制。独立审阅全文给出完整反例及全局 Hessian 有界等可用充分条件。

## 6. 可用于 Cell 的硬约束构造

已独立审阅并推送的编辑问题让 Cell i 负责块变量 \(v_i\)，对共同端点的贡献为 \(C_iv_i\)，代价权重 \(M_i\succ0\)：

\[
\min_{v_i}\frac12\sum_i v_i^\top M_iv_i,
\qquad \sum_iC_iv_i=b.
\]

定义 \(S_i=C_iM_i^{-1}C_i^\top\)、\(S=\sum_iS_i\)。可行性恰为 \(b\in\operatorname{range}S\)。可行时

\[
\lambda=S^\dagger b,\qquad v_i^*=M_i^{-1}C_i^\top\lambda
\]

给出唯一最小加权范数的 primal solution，最小能量为 \(b^\top S^\dagger b/2\)。若各 Cell 都独立满足完整的 b，合成一般过冲；共同 residual 与共同 dual 是协议内容。

已发布证明还覆盖零变动保护 \(Gv=0\)、greedy margin 不等式、QP dual、求解残差和写入误差。例如 \(S\succeq\alpha I\)、\(\hat S=S+E\)、\(\lVert E\rVert\le\eta<\alpha\)，若 \(s=\hat S\tilde\lambda-b\)，则

\[
\lVert S\tilde\lambda-b\rVert
\le\frac{\alpha\lVert s\rVert+\eta\lVert b\rVert}{\alpha-\eta}.
\]

这要求实际可用的 \(C_i\)，不是一般未知网络的全局线性化保证；非线性模型还需余项界。固定、独立的最后线性头在 frozen features 上使 logits 对编辑权重精确线性，是当前可检验切入口。

证明及独立审阅已经推到 `hepta-private-ci` 提交 `ee62dd640c6c0c839d419c0f041b6075377756f7`。[已发布理论](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ee62dd640c6c0c839d419c0f041b6075377756f7/research/pft_stable_transport_20261230_9712/cell_gramian_boundary_theory_v1)

### 接到真实 greedy 的条件

Teacher-forced 前缀上的严格正 margin 可用归纳法保证前 T 个目标 token，前提是 tokenizer、状态、argmax 规则一致，生成预算足够，前 T 步没有额外 stopping、EOS 或取消。完整输出还须验证最终终止。实际存储权重及原模型 forward 必须重新满足 margin，不能只检查高精度求解器内的矩阵乘积。

## 7. 当前 Pythia 验收对象

此报告封存时，新八组执行边界资格已唯一运行并通过 **8/8 groups、93/93 assertions**；源前后身份相同。该资格实际仅使用 mock HTTP、synthetic callable 和一个 tiny stdlib 子进程，真实 checkpoint 下载、模型、云调用均为0。其完整 child CPU 为1.428566秒、wall为1.690237774秒。它不证明实际模型成功。**真实模型实验尚未派发。**

下表是已冻结科学协议，不是尚未发生的成功结果：

|项目|冻结设置|
|---|---|
|父模型|公开 Pythia-14m，revision `f1545025bb394553a7f4e547db0874886f05ef9c`，固定 safetensors 字节/SHA|
|执行路线|HeptaRuntime 正常 Colab 公共 profile，资源上限保持原值|
|加载|官方类、strict load、CPU/F32/eager/eval、单线程、无 KV cache|
|编辑|固定骨干；输出头3行，共384个F32标量；1候选|
|目标|4条预先固定的合成序列、12个teacher prefixes，末尾含EOS|
|保护|32个预先固定前缀，全 vocabulary 输出核验|
|求解|保护特征零空间中的指定 score 等式最小范数解；不是一般不等式问题的全局最小编辑|
|调用上限|112次完整forward、900 token positions，按实际调用边界记账|
|目标门|实际F32 logits的精确二进制margin至少1；自由greedy四条全部一致|
|保护门|全词表logits最大差不超过1/5000、argmax一致、hidden bitwise一致|
|存储门|候选重新加载一致、其余参数不变、最终恢复父模型bitwise|

32条保护前缀参与构造和验收，**不是独立 holdout**。四条短合成序列不代表自然语言能力、手机操作或全分布保留。NLL/KL 属诊断，不是未预先规定的高置信概率门。通过也只闭合固定模型与有限集合上的端到端可执行性。

旧私有 checkpoint fetch 仍为 UNKNOWN。新公共实验使用独立、已声明的数据取得阶段；旧状态不能因此登记为成功或失败，不重放原未知请求。历史未知成本与新下载成本分别保留。

协议来源为本线程已完整审读的 `greedy_model_compatibility_v1/review_bundle_v1/`。生产入口80464字节，SHA-256 `84bda1bc85edef9e28e92a3000f5037c258d09299d087fcca4d78d3b06004029`；执行协议6130字节，SHA-256 `5a857efefd97ea5e2a84b31222766288771214f80004f1899d51715e0137fb8a`。资格回执独立保存，后续真实实验将另建实际结果记录，不回填成此报告封存时已发生的事实。

## 8. 固定稿件已有实验的支持范围

以下来自固定稿件，**没有在本轮重跑，也不是本轮新实验**。

1. Directional 方法在所报告6416坐标设置下减少 materialized derivative 的时间与内存；116坐标设置下 materialized 更快。小 field backward solve 可以更便宜，优势依赖维数与构造成本。
2. 14M full-backbone fresh 实验包含24个paired paths、72个rollouts、每cell四seeds和512个disjoint contexts；六cells中NLL改善均值只有三项为正。rolling执行时间约为myopic的2.028–2.133倍。Effort、tracking与NLL不是同一指标。
3. 14M/70M scale 实验各以两个calibration paths选择预定网格强度，再以四个新paired paths评估。14M的reported objective改善为+7.948，70M为-1.047；四路径区间包含零。
4. 70M在所报告 \(\chi=.01\) 下的execution-priced改善为-0.198427，而measurement-inclusive为+0.216461。后者包括测量成本差，不能据它替换前者宣称控制执行更便宜。
5. Scale记录区分44个rollouts执行总时长657.934秒、ready-to-release 1784.259秒、planned-to-collected 2154.930秒。Cell与云实验同样要保留完整生命周期成本。

这些结果说明研究已有可测量对照，也尚未建立跨模型、任务与完整生命周期的普遍收益。[主实验](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/sections/06_experiments.tex) · [fresh结果](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/sections/06_fresh_results.tex) · [scale附录](https://github.com/TrillionniumFoundation/hepta-papers/blob/b7d754cd9549595dda77432accbc3c9d0a62b87b/papers/LLM_theory/source/appendix/11_scale_control.tex)

## 9. HIA 与物理去中心化

HIA可承载分块特征乘积、Gramian汇总、小矩阵求解、typed message、版本检查、有效块写入与回滚。它不会因语言名称自动提供未知系数、可达性、观测闭合或保留保证。

有效分布式编辑需要共同父权重与上下文、相同观测定义、全局residual或dual，以及所有块同时进入或撤回的提交规则。异步更新还需staleness误差界。部分保护约束的投影会引入跨块耦合，独立投影再相加不一定正确。

本线程已有HCSN七逻辑Cell异步及合并读取/缓存实验，但七逻辑Cell在一个物理进程中运行，不证明多运营商网络吞吐。逻辑字节不是实测链路字节。物理效率需同目标、精度、硬件的本地基线，计入特征/系数构造、求解、验证、序列化、传输、等待、失败和资源生命周期。

## 10. Blocker 状态

|Blocker|本轮状态|实际验收对象|
|---|---|---|
|Input/answer唯一识别历史权重|一般情形已严格否定|限定可识别参数化，或定义编辑选择目标|
|当前PFT是否已有正式结果|已核当前稿及受审范围|按固定源区分已审与未审证明|
|Soft optimum自动满足答案硬边界|已给残差与反例|硬约束可达性及真实解码|
|分块最小代价编辑的共同求解|已证明、独立审阅并推送|给定映射、共同residual、Gramian和实际写入|
|真实Pythia有限目标和保护|新增执行边界资格通过，实际实验待执行|全部目标、保护、存储、恢复门实测|
|未拟合集合保留|未闭合|独立holdout及任务分布失败率|
|一般全权重无BP且更快|未闭合|系数取得精度与完整成本，不只小矩阵solve|
|物理多节点净效率收益|未闭合|匹配对照，计通信与失败|
|HIA原生生产路径|未闭合|固定source pair、实际Worker/MCP及生命周期门|
|旧UNKNOWN终态|未闭合|原身份权威终态，新成功不替代|

当前没有依据宣称全部blocker闭合，也没有把长实验时长当作持续研究时长。

## 交付关系

- `SOURCE_MANIFEST_V1.json`：30文件来源身份；获取范围不扩张审阅范围。
- `PFT_FIELD_ESTIMATION_STATIC_PEER_V1_ZH.md`：独立审阅全文、反例和充分条件。
- `READ_SCOPE_AND_IDENTITIES_V1.json`：六源实际阅读范围与前后身份。
- Gramian theory及peer：已发布提交 `ee62dd640c6c0c839d419c0f041b6075377756f7`。
- Pythia/HCSN实际结果另存版本，保留各自发生时的状态与成本。
