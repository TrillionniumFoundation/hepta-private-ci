# 一般 Gaussian 代理余项：完整源码与证明独立审阅

## 1. 结论与审阅身份

**在原稿明确的固定系数、完整 Gaussian 积分、全域导数包络和固定控制域条件内，未发现需要修正的确定数学或源码阻断。** 不要求修改已冻结的13件原字。

绑定原 HANDOFF.json：3314 B / 57395d2f8f2dd6313890ec6ca7dd205ce00f823f7b5201afd4abcdd8bfa97695。
原 SOURCE_MANIFEST.json：723 B / 20d528571a8c605df5e34a17c7bd070bf903cf0f1589f3e5e4b11436b5abc37b。

已全文读 THEORY_ZH.md、POSITIVE_DRIFT_BRIDGE_ZH.md、FINITE_HORIZON_INTERFACE_ZH.md、proxy_constants.py，以及全部静态准备程序、请求、返回、manifest/index/handoff，共13件。13件完整目录、11项索引、4项source manifest和5项先前来源身份均只读核同。还读了原 error_bounds.py 的 action_error 与 project_exact 实际接口；没有执行它们。

本次只做源码、推导与元数据身份核对：0候选导入、0候选函数、0新积分/样本/求根/数值案例、0模型/native/codec/target、0远端/H、0Git。原作者已保存的一次 AST/compile-only 记录按其真实范围保留；本审不重复该准备，也不将它称为数值资格。

## 2. 正核加权比值：省去 exp 幅值因子合法

令 \(f=e^{-u/\tau}\)，\(u\in C_b^4\)，\(\tau>0\)。\(M_0\) 保证 \(f\) 有界、严格正且有正下界；链式法则给
\[
 \|D^jf(y)\|_{\rm op}\le d_j f(y),\quad j=1,\ldots,4.
\]
四阶分割确为 \(1,4,3,6,1\)，故原稿中的
\[
 d_4=M_4/\tau+(4M_1M_3+3M_2^2)/\tau^2
       +6M_1^2M_2/\tau^3+M_1^4/\tau^4
\]
适用于混合单位方向，并非仅同一方向四阶导数。

常系数生成元 \(\mathcal A=b\cdot\nabla+\frac12C:D^2\) 满足
\[
 |\mathcal Af|\le a_1f,\qquad |\mathcal A^2f|\le a_2f.
\]
对同一个正 Gaussian kernel，
\[
 |P_t\mathcal Af|\le P_t|\mathcal Af|\le a_1P_tf,
 \quad |P_t\mathcal A^2f|\le a_2P_tf.
\]
分母 \(P_tf>0\)，因此两个比值分别不超过 \(a_1,a_2\)。它没有把期望假定为1，也没有用 \(\inf f\) 粗除 \(\sup|\mathcal Af|\)。**无需额外乘 \(e^{2M_0/\tau}\)** 正是保留同一正权的结果。

固定系数、四阶有界导数允许用两次 Dynkin/Itô 积分公式或 Gaussian 半群微分；退化 \(C\) 不影响正性和这些公式，不需 \(C^{-1}\)。于是
\[
 E''(t)=-\tau\{P_t\mathcal A^2f/P_tf-(P_t\mathcal Af/P_tf)^2\}
\]
和 \(|E''|\le\tau(a_2+a_1^2)\) 均成立。常数只少了不必要的幅值放大，**没有省掉 \(u\) 有界/指数可积及微分交换的假设**。

## 3. 温度、均值和 moment 常数

### 温度单调性

原稿把 \(K_E(\tau)\) 展为
\[
 \frac12[c_0+(c_1+A_1^2)/\tau
 +(c_2+2A_1D_1)/\tau^2+(c_3+D_1^2)/\tau^3].
\]
逐项对照 _entropy 源表达，所有系数相符且非负，因此
\[
 K_E'(\tau)=-\frac12\left[
 \frac{c_1+A_1^2}{\tau^2}
 +\frac{2(c_2+2A_1D_1)}{\tau^3}
 +\frac{3(c_3+D_1^2)}{\tau^4}\right]\le0.
\]
使用 \(K_E(\tau_{\min})\) 作为整个 \(\tau\ge\tau_{\min}\) 的上界合法。代码固定温度的 leading-model term 仍使用实际 e.tau，没有把风险温度悄换成下端点。若需要变温度主项，仍要按原稿说明取端点包围；统一二阶常数不自动统一主项。

### \(K_Q,K_Z\)

\(\mathcal A^2u\) 的三项分别为 \(D^2u[b,b]\)、一次 \(C\) 收缩的三阶项、四分之一两次 \(C\) 收缩的四阶项。用 \(C\) 的非负特征值求和，得到原 \(B^2M_2+BvM_3+v^2M_4/4\)，积分余项再乘 \(1/2\)。没有漏掉漂移/扩散交叉项的因子。

Stein 等式是
\[
 Z_h=h^{-1/2}E[u(X_h)\xi]=\Sigma^\top P_h\nabla u,
\]
因此 \(\|Z_h\|\le sM_1\) 且
\(\|Z_h-z_0\|\le s(BM_2+vM_3/2)h\)。
向量范数可用单位方向对偶后按同一多线性范数控制，不需要额外乘 \(\sqrt d\)。维数没有被藏掉：\(v\) 是实际 \(\operatorname{tr}C\) 的上界。

### 一阶模型差不消失

\[
 S_D-S_E=h[r_0^2/(2\tau)-\nu\tanh^2r_0]+O(h^2)
\]
与余项 \(K_D+K_E\) 的相加正确。校准 \(\tau=1/(2\nu)\) 仍通常保留一阶模型差；\(\nu=0\) 与有限 \(\tau\) 不能误称两边都关闭风险。主稿已明确这两个边界。

原曲率例 \(u=A(1-\cos y)\) 的二阶符号与系数也成立：
\(Q''(0)=-A/4\)、\(E''(0)=-A/4-A^2/(2\tau)\)，差除 \(h^2\) 的极限为 \(A^2/(4\tau)>0\)。这是手推解析检查，没有运行例子。

## 4. C_b² 的强 Stein bridge 与覆盖门

在每个随机点作确定方向 \(h\Sigma\beta\) 的 Taylor：
\[
 Q_\beta-Q_0-h\beta\cdot Z_h
 =h^2E\int_0^1(1-s)
 D^2u(X_h+sh\Sigma\beta)[\Sigma\beta,\Sigma\beta]\,ds.
\]
由 \(\|\beta\|\le L\) 得统一余项 \(h^2s^2L^2M_2/2\)。没有再展开 base drift 或均值，所以确实不需要 \(M_3,M_4,B\)。

固定 \(A\) 包含实际 \(Z_h\) 时，
\[
 \inf_{\alpha\in A}\sup_{\|\beta\|\le L}
 [H(\alpha)+\beta\cdot(Z_h-\alpha)]=H(Z_h).
\]
下界是 H 的 L-Lipschitz 性，上界取可行 \(\alpha=Z_h\)。inf/sup 对同一 payoff 表的 sup-norm 非扩张，故 (B5) 成立。证明不交换 inf/sup，也没有假设 H 凹。

仅 \(z_0\in A\) 不能直接代替 \(Z_h\in A\)。未覆盖时的 \(2hL\,\mathrm{dist}(Z_h,A)\) 及下界 \(-K_{\rm bridge}h^2\) 方向正确。源码明确要求 alpha ball 半径 \(R_A\ge sM_1\)，这只是**声明的球域**满足充分几何条件；是否实际用了该球和真实导数上界仍是外部前提，代码没有伪称认证。

有限网格 (B7) 的左右误差分别来自 beta 支持不足和 alpha 距离；绝对值取两者最大而非遗漏其中一侧。标量含 ±L 只使线性支持函数精确，不使非线性 \(Q_\beta\) 的极值必在端点；原稿明确保留共同二阶余项。高维固定角网格的不足可能导致 O(h)，不能直接声称二阶。

inner 未归一 softmax 和 outer 未归一 softmin 分别给上偏差 \(\theta_b\log N_b\) 与下偏差 \(\theta_a\log N_a\)，故 (B9) 取最大值正确。单点集合需单列，原稿已指出不能除以 log1。

## 5. 固定求积与噪声坐标

固定正归一 quadrature 上，位移 Taylor 的线性项是
\(\widetilde Z=\Sigma^\top\sum_iw_i\nabla u(X_i)\)，一般不是
\(\widehat Z=h^{-1/2}\sum_iw_iu(X_i)\xi_i\)。
因此走“固定 moment direct”路线时，必须保留 \(hL\|\widehat Z-\widetilde Z\|\) 及对应域覆盖。两点 sin 例与非零样本均值的常数函数反例均正确；“样本来自 Gaussian”不等于这组固定词满足 Stein 恒等式。

更明确地，若 A 覆盖 \(\widehat Z\)，可先把每个 payoff 的线性项 \(\beta\cdot\widetilde Z\) 替成 \(\beta\cdot\widehat Z\)，损失最多该 defect，再用 (B2)；若 A 覆盖 \(\widetilde Z\)，先得到 H(\(\widetilde Z\))，再用 H 的 Lipschitz 比较。两种足够条件都需要实际验证，不能只报一个未指明对象的“覆盖通过”。

当前 score_budget 选择另一条清楚的路线：正漂移与 entropic 两侧相对完整 Gaussian 积分各有外部 score-error 界。它不接受固定 moment direct 的数据，故没有单独 Stein-defect 参数不是漏项；**不能把 moment 路线硬塞进这个 API 而忽略缺陷**。

同一 m 内若 \(\Sigma'=\Sigma O\)，须同时 \(\alpha'=O^\top\alpha,\beta'=O^\top\beta\)，并变换两个控制域/有限网格。原式逐项相等证明正确。对球形连续域可直接用集合不变；未联动的固定网格、不同列数或添加噪声坐标不由这条证明涵盖。完整 Gaussian 均值/entropic 只依赖 C，不意味着带噪声坐标控制域的有限网格 game 也仅依赖 C。

## 6. 源码与有限时域 ABI

逐段核 proxy_constants.py：

- _validate 用精确 Fraction、正 d/m、tau≥tau_min、27L²≥16nu²、R_A≥sM1；拒绝 float 暗转。
- _entropy 的 d1…d4、a1、a2、K_E 与证明逐项一致。
- constants 的 \(K_Q,K_Z,K_D,K_{\rm bridge}\)、主项绝对包络及低温统一常数一致。
- score_budget 输出明确 pre-root-score；包括 direct/entropy 模型差、P–D bridge、grid、soft、两侧积分误差，尚未作用外层 inverse。
- action_error_arguments 的7个 kwargs 与原 error_bounds.action_error 签名相同；四类 score 项由原 action_error 统一乘 \((1+h\rho_{\min})^{-1}\) 一次，post_fee_error 系数1。根残差需传真实 F 残差；两侧都数值反解则相加，不能只计一侧。
- 返回字典只含 Fraction、tuple、整数、字符串、bool等，和原 project_exact 支持范围兼容；Envelopes 输入对象未直接写入返回。普通 json.dumps 仍不能替代该明确投影。

标签/代数检查不构成导数、law、域或积分的真实性认证。输出都保留相关 authenticated=False；source scope_id 是标签，不是一个自动批准或完整来源身份门。应用应连同完整原 budget/source pins 保留，不能只凭最后 kwargs 字典建立科学来源。

## 7. 正确进入 B2 action CE 的位置

本片与 repo_audit_b2_action_ce_finite_horizon_v1 可兼容，但需以下顺序：

1. 在同一个明确固定动作问题上，以完整正核 \(T_P\) 为真参照，对被查询的平滑 \(U_{t+1}\) 建立 score 误差。导数包络只需覆盖这些查询 U，不必无依据地宣称最优 V* 光滑。
2. 通过一次 action_error 变成 **value 层的单动作 \(\epsilon_a\)**；或已是 value 层时直接进入，不再乘 inverse。
3. 和 \(D_aE_{t+1}\) 合成动作误差后，才进入固定推断 \(\pi\) 的 action CE 误差盒。独立的 gamma 策略 gap、raw-log mass 偏移和数值误差仍保留。
4. Stop 不调用 Gaussian continuation，不加该代理项，且其未来敏感度0；已付 critic 或查询费不退还。

**原 B2 的实际 event law 是两原子，不能把本 Gaussian 常数直接叫作原 B2 已验证的动作误差。** 若实际方法从二原子改为完整 Gaussian/正漂移，须独立新 profile 或另有 law-change 误差桥。本包已明确不覆盖物理 law、系数和输入变化，本审保留这一限制。

同样，固定正核的全函数单调性不能移作 direct Gaussian radial 的全函数单调性。模型差的小步界不等于有限 h 等值；硬 codec 光滑性、全域 M_j、shared NN 全局最优和全 IEEE 图误差均未获证明。

## 8. 最终处置

接受本包作为**条件实数证明与未运行的 Fraction 源码设计**。无需更改已冻源；上述应用边界应随本 peer 一起保留。没有要求重跑旧案例或新增矩阵。

原静态记录是一次 AST/compile-only exit0，四主源前后同字；13件完整身份与原5来源 pins 已独立核同。它不等于新的积分/求根/数值实验。此 peer 也没有做任何候选执行。
