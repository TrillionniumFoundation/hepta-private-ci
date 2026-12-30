# HCSN、NDU 与原生计算：固定提交范围的独立增量审查

## 1. 范围、方法与结论

| 项目 | 精确值 |
| --- | --- |
| 仓库 | `TrillionniumFoundation/hepta-private-ci` |
| base，排除 | `cf7e98fbf2acaf7f2a1d378460aeb4d8edf922fb` |
| head，包含 | `bba276d9b9d937cc94b1203e3952effa59312b3c` |
| 范围 | `cf7e98fbf2acaf7f2a1d378460aeb4d8edf922fb..bba276d9b9d937cc94b1203e3952effa59312b3c` |
| 规模 | 31 个提交、216 个新增文件；大量内容是源版本、运行记录与审查证据的保存 |
| 本次方法 | 只读固定 Git 对象、原始 JSON 和源文件；核对公式、记录计数与 SHA；没有重跑科学实验 |

固定版本入口：[bba276d9 文件树](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bba276d9b9d937cc94b1203e3952effa59312b3c)。下文源路径和结果身份均对应这个 head；第 7.1 节仅补充它与本研究已有原生门的接口关系。没有重做此前对 `d68bc6326f9a086de786db667bac02e4a5046e0a`、`6761f5787ebd5b86b12fc31ef32dd7326ad73d25` 的审查。除本文件外，没有修改旧源、旧结果或根 README，没有切换分支或推送。

**这些提交与 WSP 主研究直接相关。有限正指数记忆已有完整联合状态的稳定性与再生唯一性结果；新增 NDU 文稿给出带假设的信息损失界；持久上下文有真实函数和梯度资格；原生侧有小型整数 MAC 的执行与独立 ELF 证明。它们均不能改变现有实际 checkpoint 的预算、到达界、样本范围与端到端质量结论。**

没有发现阻止这些限定结论进入主报告的数学错误。31 个提交不能写成 31 轮独立实验，公开记录的算术检查次数不能写成模型样本数。

## 2. 有限指数记忆的完整联合状态收缩

主要源：[MEMORY_FEEDBACK_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bba276d9b9d937cc94b1203e3952effa59312b3c/research/hcsn_continuation_20261229_r2/MEMORY_FEEDBACK_ZH.md)，SHA-256 `ea9c21d1531197da03b1d8232db54d7b989cea1d779307be1cc892d25513b569`。

### 2.1 假设与充分条件

系统有有限个神经元和有限个指数模式。离散 ready 状态为 \(R_i\in\{0,1\}\)，归一化 low-pass 记忆为

\[
q'_{ik}=\lambda_k(R_i-q_{ik}),\qquad q_{ik}\in[0,1],\qquad
y_i=\sum_k w_kq_{ik},
\]

其中 \(\lambda_k>0\)、\(w_k>0\)、\(\sum_kw_k=1\)。恢复率 \(\rho_i>0\) 固定；hazard 在完整域满足 \(h_i(y)\in[\ell_i,H_i]\)，并具有非负 Lipschitz 矩阵 \(L\)。hazard 可以依赖自身连续记忆，因此 \(L_{ii}\) 可以非零。这是 \((R,q)\) 的有限维 Markov 状态构造，不是有限个物理矩闭合，也不声称一般连续转移核的闭式公式。

共同耦合下，令 \(z_i\) 为 ready 不同的概率，\(d_{ik}\) 为连续记忆差的期望，\(D_i=\rho_i+\ell_i\)，则右 Dini 导数满足

\[
z'_i\le-D_iz_i+\sum_jL_{ij}\sum_kw_kd_{jk},\qquad
d'_{ik}\le\lambda_k(z_i-d_{ik}).
\]

选定 \(\alpha_i>0\)、\(0<\gamma<\lambda_{\min}\)，定义

\[
C_j=\sum_i\alpha_iL_{ij},\qquad
G(\gamma)=\sum_k\frac{w_k\lambda_k}{\lambda_k-\gamma},\qquad
s_j=(D_j-\gamma)\alpha_j-G(\gamma)C_j.
\]

若每列 \(s_j>0\)，取

\[
e_j=\frac{s_j}{2G(\gamma)},\qquad
\beta_{jk}=\frac{w_k(C_j+e_j)}{\lambda_k-\gamma}>0.
\]

距离 \(\sum_i\alpha_i|R_i-\widetilde R_i|+\sum_{ik}\beta_{ik}|q_{ik}-\widetilde q_{ik}|\) 的 ready 列余量为 \(s_j/2\)，记忆列余量为 \(w_ke_j\)，均严格为正，因此完整联合状态的 Wasserstein 距离以 \(e^{-\gamma t}\) 收缩。额外的 \(e_j\) 是必要构造：只令 \(\beta\) 正比于 \(C_j\)，会在 \(C_j=0\) 时遗漏连续坐标。

因为 \(G(0)=1\)，固定 \(\alpha\) 的零速率严格门为 \(D_j\alpha_j>C_j\)；存在某组正 \(\alpha\) 等价于相应 \(D-L\) 是非奇异 M-matrix。模式个数与衰减率改变可保证的正 \(\gamma\)，但不改变这个 low-pass 零速率门。

### 2.2 对权重编辑的可用接口

保持 \(\rho,\lambda,w\) 和状态映射不变，只修改 hazard。若完整域中 \(|h_i-\widetilde h_i|\le\varepsilon_i\)，相应扰动界为

\[
W_1(\mu P_t,\nu\widetilde P_t)
\le e^{-\gamma t}W_1(\mu,\nu)
+\frac{\sum_i\alpha_i\varepsilon_i}{\gamma}(1-e^{-\gamma t}).
\]

它为 WSP 编辑规划提供状态稳定性约束。前提是由实际权重变化得到完整域上的 hazard 与 Lipschitz 上界；少量采样点的误差不能替代这个上界。改变恢复率、记忆时间常数或读出映射，需要另外计算扰动项并检查新条件。该式不保证语义能力、分类质量或 NDU 收益提高。

### 2.3 raw convolution 与 low-pass 的差别

若实际 raw convolution 为

\[
q'_{ik}=R_i-\lambda_kq_{ik},\qquad q_{ik}\in[0,1/\lambda_k],
\]

对应反馈增益为

\[
G_{\mathrm{raw}}(\gamma)=\sum_k\frac{w_k}{\lambda_k-\gamma}.
\]

ready 列中出现 \(\sum_k\beta_{jk}\)，而非 low-pass 的 \(\sum_k\lambda_k\beta_{jk}\)。两种准入条件不能互换。

原结果的 151 模 bank 中，\(\lambda_{\min}=4.341746774693848\times10^{-14}\)，\(\lambda_{\max}=2.3032204591676438\times10^{13}\)。low-pass 的 \(G(0)=1\)，raw 的 \(G_{\mathrm{raw}}(0)\approx3{,}379{,}308.8381\)。在 \(\gamma=\lambda_{\min}/2\) 的指定 HX 示例中，两种列和门分别约为 \(0.3654636464\)、\(8.12635\times10^{-8}\)。该 \(\gamma\) 的倒数约为 \(4.60644\times10^{13}\) 个神经时间单位，不是实测混合时间或训练时长。

这个数值门依赖指定固定边界 HX 映射 \(L_{ij}=(2189/1600)|W_{ij}|\)、\(\rho=0.5\)、\(\ell=0\)、\(\alpha=1\)，不能扩大到移动边界扩散或未处理的跨 \(x=0\) 平滑性。实际 Colab 算子使用 raw ZOH 增益 \((1-e^{-\lambda\,dt})/\lambda\)，驱动也未必是定理中的 binary ready 状态；需要明确实现映射。实际 Colab bank 的容差与本节 151 模诊断也不同。

151 模检查对存储 F64 常数的精确有理数计算，并把权重精确归一化为和 1；记录的 L1 改变量是 \(6.956327562497396\times10^{-17}\)。这是明示的数学输入处理，不是整个实际浮点网络已满足条件的证明。无限 erfcx 谱的 \(\inf\lambda=0\) 与 raw DC 积分发散，阻止直接外推到无限历史。

## 3. 有限记忆的再生唯一性不要求小增益门

主要源：[MEMORY_REGENERATION_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bba276d9b9d937cc94b1203e3952effa59312b3c/research/hcsn_continuation_20261229_r2/MEMORY_REGENERATION_ZH.md)，SHA-256 `f192b913d592b15d281377bcf139c7bdf33830adc7886339301b29e4553caf35`；已有独立审查源 SHA-256 `4a39c2c0a77dadf85eff2ec09c2904905c8efac96fd60486bcf0a55234cef09d`。

新证明允许有界 hazard \(h_i(R,Y)\) 对离散 ready 状态具有任意反馈，只要求相同 ready 状态下对连续 \(Y\) Lipschitz。令 \(Q'=\lambda(R-Q)\)、\(Q\in[0,1]\)、\(Y_i=\sum_kb_kQ_{ik}\)，其中有限个 \(b_k,\lambda_k>0\)。raw 模型可由 \(Q=\lambda q\)、\(b=w/\lambda\) 转换，但必须使用由此扩大的实际 \(Y\) 域。

准备时段长 \(\Delta\)，其中 \(0<\tau\le\Delta\)。共同事件要求准备时段没有 firing proposals，且每个坐标在前 \(\tau\) 内至少恢复一次，概率为

\[
\epsilon=e^{-\Delta\sum_iH_i}\prod_i(1-e^{-\rho_i\tau}).
\]

准备后 ready 已对齐，记忆差按各自 \(e^{-\lambda_k t}\) 衰减。令

\[
A_k=\Big(\sum_{ij}L_{ij}\Big)b_ke^{-\lambda_k(\Delta-\tau)},\quad
C=\sum_k A_k/\lambda_k,\quad
D=\sum_k A_k/\lambda_k^2,\quad
p=\epsilon e^{-C}.
\]

证明以可观察的 envelope proposal 作为失败重启时刻；准备后仍不同的连续记忆没有被误当作共同原子。可选

\[
\eta=\min\left\{\frac{\lambda_{\min}}2,
\frac{p}{2(\Delta+2\epsilon D)}\right\}>0.
\]

在直径 \(D_0=2n\) 的指定距离下得到

\[
W_1\le D_0\min\{1,\;2e^{\eta\Delta}e^{-\eta t/2}+e^{-\lambda_{\min}t/2}\}.
\]

这是统一 Wasserstein 遗忘和唯一稳态结论，不是乘以初始距离的局部收缩，也不是 TV 收敛。零 firing 反例中，两个确定性连续记忆分布越来越接近，但任意有限时刻的 TV 距离仍可为 1。

实际 bank 的保证率极其保守。151 模 low-pass 的 \(\log_{10}\eta\) 约为 \(-2.93525\times10^6\)，raw 约为 \(-2.72816\times10^{19}\)；指定诊断时间 \(10^8\) 时上界仍是整个状态直径。严格正的数学率不能解释成实际快速混合，F64 下溢为 0 也不能解释成真实率为 0。

## 4. 有限记忆原始结果与源文件绑定

以下均读取原始 JSON，并对记录所指 Git blob 逐项重算 SHA-256。第一次再生结果绑定保存的原始源码，而不是修正后的同名工作文件。

| 原始结果路径，相对仓库根 | 计数与状态 | 结果 SHA-256 |
| --- | --- | --- |
| `tools/hcsn/memory_feedback_20261229_r2/RESULTS.local.v1.json` | 5,040 项全通过，失败 0；5.209798411 秒 | `a3bb1f1f5a29523e4deb3944bd4d1f9743943cb4667942f3000d75226a7ad75b` |
| `tools/hcsn/memory_regeneration_20261229_r2/RESULTS.local.v1.json` | 首次 130/130；17.210441406 秒 | `85ac9b395c0a5db659a445d4f01c06341e353ca2d8317a9f2ca8f0bcdc02a851` |
| `tools/hcsn/memory_regeneration_20261229_r2/RESULTS.raw_conversion.v2.json` | 精确换算补件 19/19；0.096668819 秒 | `141f1885c741d6ff6501684c88a90d3cd016814e2da428f831865f1aa7d3e72a` |

第一组 180 个小案例中，77 个准入、103 个未准入；后者是预期判定，不是 103 个检查失败。每个 low-pass/raw 变体各有 576 个点态 PDMP 配对检查，不能称为真实网络训练。

| 绑定组 | 源路径，在对应 `tools/hcsn/` 目录下 | 已匹配的 SHA-256 |
| --- | --- | --- |
| memory_feedback 首次结果 | `memory_feedback_20261229_r2/PROTOCOL.json` | `02eb3cfe4d63d9650b73ccbd8eb37bc105db6f44045439d0b1474e817797471c` |
| 同上 | `memory_feedback_20261229_r2/admission.py` | `9bf28761f84546900aff5c05349c8b0825fed8ea263522639b8a653c4ae792ff` |
| 同上 | `memory_feedback_20261229_r2/oracles.py` | `6ce3dd4b77b736ec89bc72955ac598f45eac783b0b73ba13c8ffafe87ed55524` |
| 同上 | `memory_feedback_20261229_r2/qualify.py` | `785d5ed3468916ad6e14318a2df95ae62e76cfdba89a386e086d464086cbc64b` |
| regeneration 首次结果 | `memory_regeneration_20261229_r2/archive_v1/bounds.py` | `e872bf21c9afa65b9a7a20c9b755fb6e701919feaeac9d5ea3fa21c4a29c17cc` |
| 同上 | `memory_regeneration_20261229_r2/archive_v1/qualify.py` | `885e271b45e8992821d98581fd891de3cf48347a3f87b6c8e29230b234df5cd3` |
| 同上 | `memory_regeneration_20261229_r2/PROTOCOL.json` | `96931e4ff10c106272ce0786cd305d0a9d07ecc444c866164acda92b26fc33c0` |
| raw_conversion 补件 | `memory_regeneration_20261229_r2/bounds.py` | `73d8b88693e5a6f76b7c41395ecec38e0b8d80965c8085d3710002bc88e26c6f` |
| 同上 | `memory_regeneration_20261229_r2/qualify_raw_conversion.py` | `b4b1d47b9e30da788545f9a11b3bdc8f94f9043dc89f9cd57d3693a2cdbc8c5d` |
| 同上 | `memory_regeneration_20261229_r2/RAW_CONVERSION_PROTOCOL.json` | `9aadc8e66be82f8758cc84d5ac2af9d4d39dcd0a8ad206634951d9efde04002f` |

首次再生结果中的 raw 转换先在 F64 中形成 `w/λ`。补件从原始浮点 hex 对应的精确数值重新形成转换，并与独立高精度公式核对，保留 low-pass 值及原结果的 parent SHA。它没有重跑原 18 个积分案例；19 项补件不能表述为整组实验重跑。原结果、原源码和修正来源均保留，没有覆盖修订历史。

## 5. source-only NDU 信息损失理论

主要源：[THEORY_SOURCE_ONLY_V1_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bba276d9b9d937cc94b1203e3952effa59312b3c/research/ndu_portfolio_continuation_20261229/stochastic_encoder_ndu_v1/THEORY_SOURCE_ONLY_V1_ZH.md)，SHA-256 `5c57a0500a36d99052f90d754c240d526af65606192f3ce2729976233df2dacf`。独立审查 JSON 的 SHA-256 为 `dfa08bf03deb2a31e09fa91a67d1e568c0432b7eeb62955911ffaaa8a2e2c35c`，12 项 source-only 检查通过；不包含新增模型执行。

指定共同 profile 满足 \(\Delta>0\)、\(\rho>\lambda\ge0\)、\(\beta\ge0\)，二元诊断的正确收益为 0，错误收益为 \(-d\)，其中 \(0<d\le M\)、\(\beta M\le1\)。令

\[
H(u)=(1+\Delta\rho)u+\Delta\lambda\log\cosh u,\quad g=H^{-1},\quad
a=1+\Delta(\rho-\lambda),\quad b=1+\Delta(\rho+\lambda).
\]

有 \(0<a\le H'\le b\)。错误概率为 \(e\) 的指定 ex-ante NDU 值为 \(g(F_d(e))\)，其中

\[
F_d(e)=-de-\beta\Delta\left(\sqrt{1+d^2e(1-e)/\Delta}-1\right).
\]

条件 \(\beta M\le1\) 给出 \(F'_d(e)\le-d+\beta d^2/2\le-d/2<0\)，因此相同 profile、动作、成本和损失下，NDU 值随错误率严格下降；最优错误率 \(e^*\) 对应的价值损失至少为 \(de^*/b\)。

均匀二元任务的 Bayes error 为 \((1-\operatorname{TV}(Q_0,Q_1))/2\)；互信息约束与有限码字数给出进一步下界。均匀 K 类、最多 L 个码字时，错误率至少为 \(\max(0,1-L/K)\)。应用到有限存储时，计数须包括全部可读状态、随机种子、cache 和原始输入指针；实数向量维度不等于有限 bit 数。

成本 \(c\) 必须按指定的逆映射前单位进入 \(g(F_d(e^*)-c)\)。同一设置内，升级条件是新增成本小于 \(F_d(e^*_{\mathrm{new}})-F_d(e^*_{\mathrm{old}})\)，不能直接把 MAC 或毫秒从非线性 NDU 值中相减。有限时域递归还假设共同且与动作无关的 profile、规定的负值不变域，以及后续不再观测新的原始隐藏变量，才有以 \(de^*/\prod_tb_t\) 控制的损失下界。文稿没有把单次 ex-ante 公式冒充一般递归条件 NDU 的等式，也没有提供任意时域长度统一常数。

该理论明确连接编码信息损失、决策错误与特定 NDU 值，因此不应再笼统写“没有 NDU 数学桥接”。但它没有估计当前模型的 TV、互信息或 Bayes error，没有定位具体权重缺陷，也没有市场收益实验。

持续保存编码结果只能保留编码后已有的信息，不能恢复编码前损失。反过来，微小梯度或弱有限差分信号本身不能证明信息丢失：有限时刻的无限精度实数仍可能通过阈值区分输入。量化合并、固定 decoder 无法读取已有信息、前端不可恢复损失必须分别论证。本研究 32 行拟合不能提升为 Bayes 最优质量或泛化结论。

## 6. 持久上下文的真实函数与梯度资格

来源目录：[persistent_context_qualification_v1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bba276d9b9d937cc94b1203e3952effa59312b3c/research/ndu_portfolio_continuation_20261229/natural_inputs/persistent_context_qualification_v1)。

实际运行使用图像、语音各 4 个原 TRAIN 输入及原 checkpoint 的 CPU FP64 副本。固定随机 context head 为 flatten 后的 32 维 Linear+tanh，种子为 3301、3302。编码结果 C 作为扩展状态在后续事件中持续注入；快速状态的两层从 0.5 初始化。decoder 使用原 affine readout，没有输入或 C 到输出的直接旁路；输入投影只执行一次。图像 28 个事件、语音 64 个事件，padding 的快速状态保持，实际调用仍计费。

它改变了 initial-only 架构。原 initial-only 的 54 项资格失败记录、其中 8 个语音弱信号及退出 1 仍应保留，不能由这次成功覆盖。

| 项目 | 实际记录及解释 |
| --- | --- |
| 原资格结果 | `actual_rog_v1/results/QUALIFICATION.json`，1,766,225 字节，SHA-256 `2388405c54554697f39822fb3433a20be9ee531365aed3669577c99a78d7f7fa`；`passed=true`、`execution_complete=true` |
| 执行源冻结清单 | `source_freeze_sha256=e1d698ad475fd3d048c6ae5eba869faea4debca962fbb1bb11662ff37b8d83ca`；原记录声明源、输入和 prior 前后不变 |
| 函数资格 | 相同 C 的逐步/完整参考比较用 `atol=2e-12`、`rtol=2e-10`；reset 同 GEMM 位级一致；终态和 poison 拒绝通过 |
| NDU 科学调用 | 每模态 19 次完整 episode，共 38 次 NDU forward、3,040 次二分迭代、2 次 implicit backward、2 次显式 chain backward |
| 有限差分 | 16 组全通过，weak signal 为 0；最大绝对误差 `4.0658008383653854e-9`，最大相对误差 `2.2125173488951205e-6`；最小原始信号 `2.5772126654999283e-9` |
| 梯度关系 | AD 与显式 chain 梯度差为 0；没有 optimizer 或 training update |
| 接口拒绝 | 45 个固定拒绝与 2 个终态额外 advance 保护；拒绝过程已经发生的工作仍计费 |
| 工作账本 | 23,742 条 hook、81 个 episode、174 条部分记录；输入投影 56 次、head 54 次、block 3,870 次、decoder 48 次、block events 16,200 次 |
| 成本范围 | Dense MAC 125,575,168；不含 backward、非线性、root、hash/copy 与 I/O；输出 tensor 字节 3,747,840；不能因 `model.forward` 入口为 0 就声称零执行 |
| 资源与时间 | ROG 单 CPU、Torch `2.9.1+cpu`、Python `3.12.3`；科学部分 4.398614491 秒；峰值 self RSS 302,372 KiB；聚合 cgroup 2 GiB 与 AS 16 GiB 不同，重叠阶段时长不能相加 |
| 独立公开算术审查 | `independent_review/results/REVIEW.json`，8,379 字节，SHA-256 `e253593e9bce19537653b3f55868d2e7207dc506aa9d0182d99220d16b6cf2f1`；63,669 项通过 |
| 独立审查的范围 | 新模型调用 0、新 root solve 0、新 backward 0、tensor 反序列化 0；63,669 是记录检查数，不是样本数或模型实验数 |

原资格声明 `quality_improvement_claim=false`、`native_calls=0`、`optimizer_steps=0`、`training_updates=0`。48 个私有 tensor 文件未放入 Git，公开独立审查没有重新反序列化它们；公开 tensor 字段检查不能写成独立 tensor 重算。ROG 执行也不能描述成 Colab/Kaggle GPU 或云聚合内存准入已经完成。

闭合的是固定样本上的持续上下文接线、函数一致性和梯度可用性。没有证明训练质量、跨模态共同语义、泛化、原生持久状态或交易收益；使用 AD/backward 的资格也不能支持直接编辑优于传统训练。

## 7. 原生 MAC：真实执行与精确范围

来源：[HIA_NATIVE_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bba276d9b9d937cc94b1203e3952effa59312b3c/research/hcsn_continuation_20261229_r2/HIA_NATIVE_ZH.md) 及 `tools/hcsn/hia_weighted_aggregate_20261229_r2/`。本节 ELF/object 与逐条 native 记录由并行审查者 `runtime_wsp` 对同一 head 独立核对；本审查没有重跑 native。

该审查者从 Git 对象读取 ELF、object、canonical core，重算 SHA 与原表匹配；解压原 measurement 为 1,823,804 字节、ledger 为 1,535,447 字节。471 个唯一输入的两侧原记录共 942 次 native 调用：926 次返回均符合 Python 精确整数 `a*b+c+d`，16 次 trap 均为 `rc=-6`。baseline 与 candidate 的完整 artifact 相同，结论为 `unchanged`。supplied-ELF 的 5 项证明义务有完整 SAT/UNSAT 记录，deadline、complete、ok 均为真。

原生范围只有 `mac32(4u64, 8 ops)`。carry、符号、151 项遍历与最后 RNE 仍在 host。172 个向量、918 个乘积和 259,720 个参考 limb 检查不是 native 调用。账本 6,924 行，仍声明 `full_search_cost_complete=false`、`net_optimization_benefit_proved=false`；约毫秒级 FFI 不证明完整模型加速。

Q48 系数 L1 门与状态盒 `[-8,8]^151` 的统一输出误差门不同。合法端点 `8 * L1 ≈ 1.02203497e-12` 否定的是追加的统一 `1e-12` 要求，不否定原 Q48 资格。保守精度门的拒绝不能自动归为 native 数值实现错误。

可以新增“真实 HIA 标量 MAC 及其独立 ELF 证明已有证据”。不能扩大到整条 151 buffer 原生化、完整 HCSN 时序证明、当前 checkpoint 的公开参数编辑路由、NDU 全过程或市场收益。

### 7.1 本研究已有单列门与最新记忆理论尚未接通

本研究的 `hcsn_margin_native` 以及新增 `hcsn_two_cell_proof` 源于 d68 的 ready-only 门，合同要求零对角。最新 `MEMORY_FEEDBACK` 允许 \(L_{ii}>0\)，其门依赖 \(G(\gamma)\)、各 \(\lambda_k\)，并使用含连续记忆权重 \(\beta_{ik}\) 的联合距离。旧核没有接收这些信息，也没有执行这些新条件。

因此，旧单列核通过不能替代 memory PDMP 准入；两单元实例的证明也不能自动扩展到包含连续记忆的完整模型。尤其不能把 low-pass 的准入授予 raw convolution。只有另行证明且保守覆盖完整状态、参数、作用域与数值误差的转换，才可建立这一接口；当前没有这样的接入。此处只声明接口边界，没有重审两单元证明或新增实验。

## 8. 对主研究结论的精确修订

| 主题 | 新证据允许的表述 | 仍未由这些提交证明 |
| --- | --- | --- |
| 连续记忆 | 有限正指数记忆 PDMP 已有联合状态收缩、编辑扰动界和越过小增益门的再生唯一性 | 任意历史、无限谱、当前网络实现映射、实用快速混合 |
| 表示与 NDU | 指定共同 profile 下，编码错误与 NDU 值有明确理论关系 | 当前 checkpoint 的缺陷位置、Bayes error、最优修改、实际收益 |
| 持久上下文 | 固定图像/语音 TRAIN 输入通过持续接线的函数和梯度资格 | 原 initial-only 失败被消除、训练质量或泛化、WSP 优于 BP |
| 原生计算 | 小型整数 MAC 有真实调用和独立 ELF 证明 | 151 项完整原生管线、连续记忆门接入、模型质量或端到端速度优势 |

**对现有 checkpoint 结论无改变。** 原 92 臂和补充 24 臂仍是固定已见 32 行的诊断，五个优化种子不能作为独立数据样本或显著性证据；原 parent 预算下的到达界没有被这些提交推翻。无约束线性残差拟合的巨大权重改变量、实际 F32 误差门失败和原预算拒绝仍有效；最小残差拟合范数仍不等于最小分类翻转代价。

本范围没有新增市场 holdout，没有新增获准晋级的实际 checkpoint 编辑，也没有证明直接权重编辑相对传统训练的端到端 NDU 收益优势。应保留这些新进展，同时分别陈述已证明的结构性质、固定样本资格、参数可行域与真实收益。
