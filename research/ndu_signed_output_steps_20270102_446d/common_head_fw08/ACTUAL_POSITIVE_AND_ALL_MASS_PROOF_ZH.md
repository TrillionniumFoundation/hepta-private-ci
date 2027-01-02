# M02：同一个 Gram–FW 权重头的四来源正收益与全语音占比下界

日期：2027-01-02。本文记录已完成的唯一候选执行、独立保存量复算，以及由相同保存量推出的全语音占比结论。六个项目级 blocker 仍全部开放；本次闭合的是固定 64 条开发样本上，共享权重头的四来源共同正收益这一子问题。

## 1. 实际结果

四来源 george、jackson、lucas、nicolas 各16条样本，共用同一组已保存、读回的 F32 权重与偏置。实际标量前向采用原固定 F64 分离乘加、偏置最后、math.tanh 的次序。双端质量求值的实际浮点字与精确理想质量之差均已扣除。

在语音占比 m=1/2、任意四来源混合比例、任意前后不变且质量位于 [-4,0] 的其余模态分布下：

\[
 \Delta F_{\rm actual}\ge B_{1/2}>0,\qquad
 B_{1/2}\approx5.0427169288629585\times10^{-6}.
\]

B 是保存的精确有理数，十进制仅作展示。目标为：

\[
 F(Y)=EY-\beta(\sqrt{1+\operatorname{Var}Y}-1),\qquad
 \beta=\operatorname{exact}(\mathrm{binary64}\;0.1).
\]

参考端是同一固定特征提取器的零头，不能换成任意非零线上 checkpoint。

| 来源 | 半语音占比实际 F 下界 | 平均 MSE 降低量（展示值） |
|---|---:|---:|
| george | 5.486126377968034e-6 | 3.6881907770518824e-5 |
| jackson | 5.81722816645632e-6 | 3.760899382384537e-5 |
| lucas | 6.019551000096387e-6 | 3.8071139927881296e-5 |
| nicolas | 5.049662115784217e-6 | 3.593635079706977e-5 |

原求值流水线的平均 MSE 从 0.004929705529560645 降到 0.0048925809314808175。两字之差的精确值是 42801747476119/1152921504606846976，约3.712459807982734e-5；相对降低约0.7530794254791124%。四来源、16角点、全部64行均保留，均值改善没有替代最坏来源和混合目标验收。

## 2. 旧失败与新机制

前一个冻结 gelsd 共享头仍保留为失败结果：lucas 的 MSE 增加，其实际 F 具有严格负上界。其完整原件与推导已写入 PR #8963 的 7eb5eda94c9d5141081b6d0e1b3fe108e4ddf4cf。

新机制处理四来源共同方向条件，沿用相同64行开发输入、有效 mask、F64 特征和零头参考。目标在每行按有效长度归一化、mask 外为零；先构造64行外积核，再构造16角点 Gram，使用 Frank–Wolfe 得到一个共享方向。

冻结选择是：均匀1/16初值、最小索引并列规则、4096轮上限、每轮重新计算Gλ、不作PSD投影或秩筛选。实际执行4096轮和4096次更新。仅组装一个C64，由固定诊断γ/L选择一次幅度，F64值为2191.396733943423，十六进制0x1.11ecb20b6206ep+11。随后保存并读回唯一F32头。

这属于使用开发数据构造头部参数；特征提取器没有训练，没有反向穿过它。迭代次数、幅度选择与最终候选数分别记录。

Gram、组装与最后求值的误差界ε、τ、ξ仍为null，没有精确最优或参数路径的已证γ/L资格。本次正号来自最终实际输出的精确B验收，近似求解器只负责产生候选。

## 3. 精确实际保存量

每行有效坐标集合J_i和长度n_i固定。目标t和实际输出p的浮点字解释为精确实数：

\[
 C_i=\frac1{n_i}\sum_jt_{ij}^2,\quad
 A_i=\frac1{n_i}\sum_jt_{ij}p_{ij},\quad
 Q_i=\frac1{n_i}\sum_jp_{ij}^2.
\]

理想端点质量：

\[
 Y_i^0=-\frac14-\frac{C_i}{2},\quad
 Y_i^1=-\frac14-\frac{C_i-2A_i+Q_i}{2}.
\]

对实际质量字\(\widehat Y_i^0,\widehat Y_i^1\)，保存双端误差
\(e_i=|\widehat Y_i^0-Y_i^0|+|\widehat Y_i^1-Y_i^1|\)。

独立复算只读已保存RESULT JSON，核对64行C/A/Q、两端质量和误差、四来源矩、16角点、统一B、质量字位模式与MSE差，全部精确关系通过。没有重读数值数组、重新拟合或再跑模型。

| 半语音占比全局量 | 展示值 |
|---|---:|
| 最小角点一阶项γ | 9.1418994436128168e-6 |
| 已含m=1/2的q_max | 4.5546472385886888e-6 |
| 理想B | 5.042716928882997e-6 |
| 双端误差扣除R_max | 2.0038723260123837e-17 |
| 实际B | 5.0427169288629585e-6 |

证明采用实际输出插值sP，只验收实际端点，不将其写成整条tanh参数路径。

## 4. 对所有语音占比的统一推论

对来源g定义：

\[
 A_g=E_gA_i,\quad B_g=E_g(Y_i^0A_i),\quad
 Q_g=E_gQ_i,\quad E_g^{\rm err}=E_ge_i,\quad K=1+4\beta.
\]

对所有m∈[0,1]，使用共同外包μ∈[-4,0]、θ∈[4β/9,β]。令

\[
 \ell_g=
 \min_{\substack{\mu\in\{-4,0\}\\\theta\in\{4\beta/9,\beta\}}}
 [(1+\theta\mu)A_g-\theta B_g]
 -\frac{1+8\beta}{2}Q_g-K E_g^{\rm err},\qquad B_s=\min_g\ell_g.
\]

一阶项、二阶项与误差按来源对应后求净界，再对来源取最小值。

| 来源 | 全m的每单位语音占比下界ℓ_g（展示值） |
|---|---:|
| george | 6.758381088344434e-6 |
| jackson | 7.420624328641396e-6 |
| lucas | 7.824191955970364e-6 |
| nicolas | 5.881726360236286e-6 |

因此

\[
 \boxed{\Delta F_{\rm actual}\ge m B_s,\qquad
 B_s\approx5.881726360236286\times10^{-6}>0.}
\]

量词为：全部m∈[0,1]、全部四个固定经验来源律的混合比例、全部允许且前后不变的其余模态律，同时成立。m>0严格为正；m=0为零。全m外包更宽，m=1/2时该界比第1节专门计算的B更松，两者均有效。

### 完整证明

对固定实际输出作辅助插值sp，0≤s≤1：

\[
 Y_i(s)=Y_i^0+sA_i-\frac{s^2Q_i}{2}.
\]

其余模态质量不变。|t|、|p|≤1，所以整段质量位于[-4,0]。有
\(Y_i'=A_i-sQ_i\)、\(Y_i''=-Q_i\)，且Cauchy及|t-sp|≤2给出
\((Y_i')^2\le4Q_i\)。

记μ_s=EY(s)、V_s=VarY(s)、
\(a_s=1-\beta(Y(s)-\mu_s)/\sqrt{1+V_s}\)。
质量范围及β≤1/4保证0≤a_s≤K。直接两次微分得

\[
 F''(s)=E[a_sY''(s)]-\beta\left[
 \frac{\operatorname{Var}(Y'(s))}{\sqrt{1+V_s}}
 -\frac{\operatorname{Cov}(Y(s),Y'(s))^2}{(1+V_s)^{3/2}}
 \right].
\]

舍去最后贡献为非负的平方项，再使用以上界：

\[
 F''(s)\ge-(1+8\beta)m\sum_g\pi_gQ_g.
\]

在s=0有

\[
 F'(0)=m\sum_g\pi_g[(1+\theta\mu)A_g-\theta B_g],
 \quad\theta=\beta/\sqrt{1+\operatorname{Var}Y(0)}.
\]

质量宽度4给出方差≤4；sqrt(5)<9/4，所以θ位于有理外包，μ位于[-4,0]。一阶式分别对μ、θ仿射，矩形上的值不小于四角点最小值。对二阶下界积分，得到理想收益至少为

\[
 m\sum_g\pi_g\left[
 \min_{\rm corners}((1+\theta\mu)A_g-\theta B_g)
 -\frac{1+8\beta}{2}Q_g\right].
\]

沿任意两个[-4,0]质量变量之间的线段，|a_s|≤K给出
\(|F(U)-F(V)|\le KE|U-V|\)。
对旧、新两端各应用一次，扣除
\(Km\sum_g\pi_gE_g^{\rm err}\)。
最后加权和不小于最小ℓ_g，得到mB_s。证明只依赖保存的实际输出与质量字，不需要Gram求解误差资格。

## 5. 可用余量与下一项验收

若完整模型与参考路径的旧、新质量差，对同一整族混合分别有统一期望上界D_0、D_1；真实额外费用按同一质量单位的统一期望上界为C，且扣费后质量仍在[-4,0]，则半语音占比的充分条件是：

\[
 D_0+D_1+C<B_{1/2}/K,\qquad
 B_{1/2}/K\approx3.6019406634735414\times10^{-6}.
\]

该值是余量，真实D_0、D_1、C仍未知。全m条件为
\(K(D_0+D_1+C)<mB_s\)；不能据此为所有m>0提供固定正的费用额度。

原F64特征来自原Torch完整编码器和decoder第一层tanh后的hook，不应再乘2减1。完整复验须恢复原source/config/checkpoint，沿原完整前向分别代入零头与唯一FW头，记录特征与质量差；该步骤尚未执行。

旧FSDD validation/theo和test/yweweler已暴露，不能作为新样本。开发集正号尚未授予新来源总体、语义任务、跨模态改善、生产使用或结算资格。未变图像律参与的是混合目标量词。

## 6. 唯一执行和完整原件

执行开始于2027-01-02 10:45:58.472964 America/New_York。worker用时5.716920924009173秒，外层6.056531982991146秒；退出0、无超时、无自动重试、invocations=1。固定单CPU/线程，输入与运行库前后身份相等。

| 原件 | 字节 | SHA256 |
|---|---:|---|
| worker RESULT.json | 165381 | e53a07e2ed5da6182fb54660eb3f56348d6c606f0a44d7a58ba238b7f1d80283 |
| outer RESULT.json | 1325 | 8dee297b3ece9c8bbba9bdf8a139b9a503875527822fa461c3d39809050da0ee |
| HEAD.weight.f32.npy | 1048704 | 2395c2c5d1101a4245201f5fe75017a75d90a446406842f1cc4d4062ae1b64f1 |
| HEAD.bias.f32.npy | 16512 | 0b7592995628e2ee1fa7a417f4b0097dfe1cb2531b6ce9bd33aa6e867219ec51 |
| 独立保存量及全m JSON | 21022 | 26f0de16255300d26dfc8610d5a6cc591d458e6110be161fa73395656f1b6233 |
| 47成员完整执行ZIP | 7992328 | 6253565c468f8fa35980d28fa0ff80fab49363b899245a8c84169567e9ead068 |

ZIP保存worker/launcher/freeze、每步FW轨迹、精确角点、矩阵、最终权重、输出、结果与完整stdout/stderr。既有输入/运行库通过原custody绑定。

- [M02_Gram_FW_One_Candidate_Actual_Complete_Originals_R1_20270102_446d.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-fa5204c848c88191a4c30b95c8330bf9_8da960a3c0b48191a74898256d846263&account_id=personal)
- [M02_Gram_FW_Actual_Worker_Result_R1_20270102_446d.private.json](https://chatgpt.com/library?file_id=libfile_fde3_f-3adde946e3408191b2c0ea03bd6c8e20_8da960a3c0b48191a74898256d846263&account_id=personal)
- [M02_Gram_FW_Actual_Outer_Result_R1_20270102_446d.private.json](https://chatgpt.com/library?file_id=libfile_fde3_f-958d4bec8d408191b9b95481d36dbe04_8da960a3c0b48191a74898256d846263&account_id=personal)

一般Frank–Wolfe方法来自Jaggi的ICML 2013正式论文：[原文](https://proceedings.mlr.press/v28/jaggi13.html)。Gram恒等式、FW间隙和误差传递条件已另存于本研究分支。本报告新增当前唯一保存头的实际结果与上文全m推导。
