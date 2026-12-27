# 保存原字下的 C0 稳定性与有限 NDU 树误差

## 1. 结论与范围

本片对既有实验的 **20 组事件 law、40 个 C0 标量返回、84 个 action-CE 行和 2 个 context-CE 返回**做只读有理数分析。没有导入研究候选模块，没有调用模型、native worker、FD 或 VJP，没有打开 target 文件，也没有改变旧成功或失败原件。

1812 项保存字与算术检查全部通过。实际纯分析约 1.48 秒，CPU 约 1.47 秒，峰值 RSS 35,760 KiB；120 秒工作、60 秒 CPU、1 GiB 地址空间上界未触及。原件在 `first_analysis_v1/PROCESS.json` 和 `RUN_RECEIPT.json`。这不是一次新科学实验的运行计费。

以下小数是阅读近似；正式端点均以精确分数保存在 `RESULT.json`、`C0_CERTIFICATES.json` 和 `TREE_CERTIFICATES.json`。

| 项目 | 结果 |
|---|---:|
| native 归一化权重与 exact raw-law 不同的字 | 8 / 80 |
| 最大单字差 | 精确为 (2^{-54}) |
| 返回权重两字的实数和不为 1 | 8 / 40 对 |
| 这些 8 对保存的 native normalization residual | 全部为 F64 零 |
| 精确原 law 协方差范围 | 约 0.999999999999999856678323 至 1.00000000000000018817247 |
| native 协方差最大绝对误差 | (2.0096394566771495\times10^{-16}) |
| native 均值最大绝对误差 | (5.5024000126636654\times10^{-17}) |
| native cross-moment 最大绝对误差 | (1.1797723566934741\times10^{-22}) |
| native (Z) 最大绝对误差 | (1.6201589284541365\times10^{-22}) |
| 保存 cubic residual 为零 | 34 / 40 |
| 上述零字对应的真实方程残差区间排除零 | 34 / 34 |
| C0 连同扣费舍入的最大局部界 | (<1.730\times10^{-16}) |
| 实际子值 Lipschitz 系数最大值 | (<0.918077<20/21) |

**零 residual 字不是实数方程零残差。** 这不把原实验改判失败，也没有放宽旧门。固定保存字 utility 图的 base/shared raw-log 参考总误差分别不超过约 (4.7079698324\times10^{-16}) 和 (4.8891902640\times10^{-16})。界覆盖此图内的 C0、CE、保存质量的 F64 投影及保存费用字的组合/相减；不覆盖 encoder、400 状态形成、head、系数生成或任意未来状态下的 IEEE 图。

## 2. 三种概率对象

| 对象 | 原输入和参考语义 |
|---|---|
| continue 事件 law | 原 native 请求的两个 F64 权重作为精确实数，除以精确总和 |
| 三动作 policy | 原保存 log-policy 字，合法 (-\infty) 表示零质量 |
| 两个 context | 参考采用精确均匀 law ((1/2,1/2))，直接核实际 context-CE 返回误差 |

不能把 CE 后验当事件 law，也不能用 native residual=0 代替归一性证明。对返回字 (widehat p_i)，另保存 (widehat S=\sum_iwidehat p_i)，只在诊断中定义 (ar p_i=widehat p_i/widehat S)。这没有改写返回，也不声称 native 内部恰按此实数算法执行。

若直接使用未归一字，须另计

\[
\sum_i\widehat p_i f_i-E_{\bar p}f=(\widehat S-1)E_{\bar p}f,
\]

其绝对值不超过 (|\widehat S-1|\max|f_i|)。

## 3. 权重、均值及矩的扰动

设 (w,w'\ge0)，总和 (W,W'>0)，共同有标号有限支撑上逐项对应，缺失项可补零。记 (D=\|w-w'\|_1)。分别用两个分母展开三角不等式，得到

\[
\|w/W-w'/W'\|_1\le\frac{D+|W-W'|}{\max(W,W')},\quad
t=TV(P,P')\le\min\{1,(D+|W-W'|)/(2\max(W,W'))\}.
\]

先给标量矩界。令 (R_x=\max(\operatorname{osc}x,\operatorname{osc}x'))，(R_y) 同理，(e_x=\|x-x'\|_\infty,e_y=\|y-y'\|_\infty)，

\[
t_2=TV(P\otimes P,P'\otimes P')\le2t-t^2.
\]

最后一式来自独立最大耦合，两坐标均匹配的概率至少 ((1-t)^2)。于是

\[
|\delta\mu_x|\le R_xt+e_x,\quad |\delta\mu_y|\le R_yt+e_y,
\]

\[
\boxed{|\delta C|\le R_x^2t_2/2+2R_xe_x},\qquad
\boxed{|\delta B|\le R_xR_yt_2+R_ye_x+R_xe_y}.
\]

证明使用 pair 表达

\[
C=\tfrac12\sum_{ij}p_ip_j(x_i-x_j)^2,\qquad
B=\tfrac12\sum_{ij}p_ip_j(x_i-x_j)(y_i-y_j).
\]

方差 pair 函数的值域是 ([0,R_x^2/2])，cross 函数的振幅不超过 (R_xR_y)。输入项用一个旧差值和一个新差值分解；两组 oscillation 取最大后无需额外 (e_xe_y)。这些式子不假定 (EX=0) 或 (C=1)。

向量推广须指定范数：若 (R_x,R_y) 是欧氏直径，(e_x,e_y) 是逐项欧氏误差，均值用欧氏范数，矩用谱范数，可经单位向量的双线性投影得到同形界；本次实际仅核一维。

## 4. (Z) 的条件数与二点消去

一般 (Z=B/C)，若 (C,C'>0)，则

\[
|Z-Z'|\le |B-B'|/C+|B'|\,|C-C'|/(CC').
\]

双方 (C,C'\ge c_0>0) 时可放宽为 (|\delta B|/c_0+|B'|\,|\delta C|/c_0^2)。矩阵 (Z=BC^{-1}) 在双方 (C\succeq c_0I) 下用谱范数及逆矩阵恒等式得到同形界。

返回字段还须单列 (epsilon_{ratio}=|widehat Z-widehat B/widehat C|)。本片逐行核实 (C,widehat C\ge1/2)，并保存实际精确值；没有把多数 native covariance 字为 1 推广为实数协方差为 1。

对严格正二点 law，(C=p_-p_+\Delta x^2)、(B=p_-p_+\Delta x\Delta y)，因此

\[
\boxed{Z=\Delta y/\Delta x}.
\]

固定增量和子值时，精确 (Z) 与归一概率无关。40 步均精确核同，包括重归一 native 字的对照。该恒等式不消除 native 的实际舍入，也不覆盖零质量、重合增量或任意多点 law。

## 5. C0 系数扰动与真实方程残差

本片采用原实现单位参考时钟 (h=1)：

\[
F_{\rho,\kappa}(y)=(1+\rho)y+\kappa y^3
=\mu-A\phi(Z),\qquad \phi(Z)=\tanh^2Z.
\]

current fee 在求根后相减。因 (\rho\ge1/20,\kappa\ge0)，

\[
F'(y)=1+\rho+3\kappa y^2\ge1+\rho\ge21/20.
\]

故实数根全局唯一、逆 Lipschitz 系数不超过 (1/(1+\rho))。又有 (0\le\phi\le1)，且

\[
\sup_z|\phi'(z)|=4/(3\sqrt3)<1.
\]

本片使用有理常数 1 作保守界。考虑两套参数及两个近似根，令 (R,R') 为各自**同一真实方程、扣费前**的残差。若 (A_{max}\ge\max(|A|,|A'|))，双方满足上述系数域，且 (|y'|\le Y)，则

\[
\boxed{
|y-y'|\le\frac{|\delta\mu|+|\delta A|
+A_{max}\min(1,|\delta Z|)+Y|\delta\rho|+Y^3|\delta\kappa|
+|R|+|R'|}{\min(1+\rho,1+\rho')}.
}
\]

扣费后另加 (|c-c'|)。机器保存的 net 值还须计实际相减误差。本片每步直接使用保存的 pre-fee `value`、fee、net 三个原字；没有用 `net+fee` 再舍入重建根。

每步误差分三层：

1. 从原请求六字精确重算 law 的均值、协方差、cross-moment、(Z)，与 native 字段比较。
2. 在保存根 (widehat y) 上包络 (F(widehat y)-widehat\mu+A\tanh^2\widehat Z)，除以 (1+\rho)。
3. 直接包络 (F(widehat y)-\mu+A\tanh^2 Z)，得到 raw-law 参考下更紧的总局部界，再加扣费相减误差。

第 2 层包括未单独保留的 tanh/RHS 形成和 cubic 求解影响。原记录不足以将其单独归因于迭代或某个 libm 操作。F64 residual 字仍作为独立观测保留，不能自动升级成真实残差外包。

## 6. 有理指数与 CE 误差外包

对 (a=|x|\le16)，精确求

\[
S_{96}=\sum_{k=0}^{96}a^k/k!,\qquad t_{97}=a^{97}/97!.
\]

余尾比率不超过 (a/98<1)，因此

\[
S_{96}\le e^a\le S_{96}+t_{97}/(1-a/98).
\]

所有项非负，上界包含第 97 项。负 (x) 对正区间取倒数并交换端点。最终在 (2^{-200}) 网格上用整数下取整/上取整向外量化；Taylor 求和本身是精确 Fraction，不经过 F64。

每次 `guarded` 检查的 Fraction 分子/分母上限为 32768 位，本次最大 8036 位。Python 内部乘除的临时整数并未逐个计数，不把它描述为固定宽度 native 证明。实际进程另受 1 GiB/60 CPU 秒限制。

利用

\[
\tanh^2z=\left((e^{2|z|}-1)/(e^{2|z|}+1)\right)^2
\]

在 (e^{2|z|}\ge1) 上的单调性得到 C0 残差。实际指数包络调用 332 次、175 个不同自变量；最大绝对自变量为 (7382215778374915/4503599627370496<1.64)。平台 exp/log/tanh 调用为零。

CE 误差无需再求一个对数近似。保存 CE 字为 (v)，动作字为 (a_i)、log-policy 字为 (ell_i)，则

\[
M(v)=\sum_i e^{\ell_i+\eta(v-a_i)}=e^{\eta(v-CE_{raw})}.
\]

若正区间 ([L,U]\ni M(v))，由 (\log t=\int_1^t du/u) 得

\[
\boxed{|v-CE_{raw}|\le
\max(|L-1|,|U-1|)/(\eta\min(1,L))}.
\]

归一化 log-law 的 CE 将该矩区间除以 (S=\sum e^{\ell_i}) 的正区间，分母端点反向使用。raw-log 与 normalized 两种参考分别报告。最外层 context 用精确权重 (1/2,1/2) 构造同样的矩，直接覆盖保存返回相对该参考的差，不猜测内部 log(2) 原字。

## 7. 有限树组合

固定事件 law 与增量，记 (a_i=p_i(x_i-EX))、(C=\operatorname{Var}(X))。隐函数微分给出

\[
\partial_{v_i}C0=(p_i-A\phi'(Z)a_i/C)/F'(y).
\]

无需单调性也有一般 sup-norm Lipschitz 界

\[
L\le(1+|A|\|a\|_1/C)/(1+\rho).
\]

若所有子导数非负，由 (\sum a_i=0)，其和等于 (1/F'(y))，于是 (L\le1/(1+\rho)\le20/21)。不能只凭两个端点的正协方差使用这一结论。本片对实际二点 law 验证更强的全子值充分条件：

\[
\min(p_-,p_+)\,|x_+-x_-|>|A|.
\]

二点 (a_i/C=\pm1/\Delta x)，且 (|\phi'|\le1)，故该门覆盖所有实数子值及比较线段。实际最小余量约 0.81115259；原共同盒 M2 余量另行精确核同。没有把端点资格当作全部中间点资格。

固定 raw-log 或 normalized policy 的 CE 都单调、平移等变，对动作 sup-norm 为 1-Lipschitz。raw 总质量无需等于 1，因为 CE 梯度仍为归一倾斜权重。

设节点误差为 (E_s)，局部 CE 返回误差为 (epsilon_s^{CE})，Emit 质量投影/扣费误差为 (epsilon_s^{emit})，continue 的 C0/费用局部缺陷为 (epsilon_{s,a})。则

\[
\boxed{E_s\le\epsilon_s^{CE}+
\max\{\epsilon_s^{emit},\ \max_a(\epsilon_{s,a}+L_{s,a}\max_e E_{s,a,e})\}.}
\]

只对支持动作取最大；强制 Emit 叶没有 continue 项。此式保留提前停止，不能替换为统一 (L^T) 折扣。root 费用组合/相减误差另加，最外层 context CE 再加自身局部误差并取两行误差的最大值。

不同 law/系数可把第 3–5 节的差加入局部缺陷。policy 变化另计：对归一 policy (P,P')、动作范围宽 (R)、(t=TV(P,P'))，

\[
|CE_P(v)-CE_{P'}(v)|\le\eta^{-1}\log(1+(e^{\eta R}-1)t)
\le(e^{\eta R}-1)t/\eta.
\]

raw 质量另有 (-\log S/\eta) 平移项。事件权重的误差不能代替未保存的 policy 改变。

## 8. 本次有限参考图及数值含义

两套参考图都使用原保存的 21 个节点顺序、实际事件增量、exact raw 权重归一化、原 F64 系数字的实数解释、原 exact gross-quality 分数，以及各 Emit/continue 原 F64 fee 字的实数解释。root 费用是保存的 base fee 与 extra fee 两字的精确和；F64 合并及相减的差另外计入。

两种参考只在节点 actor policy 上不同：

- `raw_log_reference` 直接使用原 (ell_a) 的质量 (e^{\ell_a})，对应原 raw-log utility 语义。
- `normalized_log_reference` 将同一组 log 字先在实数中归一化，是明确另列的参考模型，未改原执行值。

保存的 base/shared dynamic NDU 字约为 0.6509662324663120 和 0.8357027389417868。raw-log 参考下二者差的区间是

\[
[0.18473650647547383348\ldots,
0.18473650647547575292\ldots].
\]

因此，这两个既有、固定数据、固定 utility 图的差值符号不会由上述标量数值误差翻转。这只是旧训练数据上两套动态 owner 的数值比较，不是动态控制对同 owner/强静态的优势，也不是泛化、额外信息价值或整个生成网络的实数误差证书。

本片没有重算 external physical CE，不能将 recursive NDU 的界转移给另一目标。若上游 encoder、head/codec、状态、系数映射或费用模型自身有误差，须另给前提再按第 5、7 节组合。

这里的费用参考是保存 F64 字的实数解释，不是宣称所有 setup/copy/extra 费用字等于理想货币分数。将来若使用不同实数 tariff，可把每处费用差分别加到原扣费位置；不能将其混进 cubic 内核。

## 9. 证据与可核前提

`INPUT_BINDING.json` 固定 16 份既有文件的 SHA/大小，分析前后全部重核相同。主输入是此前已核的 `COMMON_SCALAR_WORDS.json`、`COMPLETE_SAVED_OBJECTIVES.words.json`、`POLICY_LOG_WORDS.json`、`C0_LAW_BINDINGS.json`；后者原 8/80 归一差被本片精确重核。

`C0_ORIGINAL_INPUTS.json` 保留 40 条完整 native 请求/返回原 hex、保存根与残差字段、fee/net 字以及原 frame/capture 身份。根值来自完整 objective 原字投影；原 scalar callback 身份保留作来源关联，并未声称本次又扫描了原 frame。

`ACTION_ORIGINAL_INPUTS.json` 保留递推需要的原 log 字、动作和节点数值、exact gross；完整分数证书在 `C0_CERTIFICATES.json`、`ACTION_CE_CERTIFICATES.json`、`TREE_CERTIFICATES.json`。3 个新 Python 仅调用标准库及同目录的纯算术函数。源码身份、执行请求、stdout/stderr、1812 项检查和新文件清单全部保留。

本次没有重新扫描旧大 frame 或原科学 ZIP；其完整性继承已固定的原字投影、原 manifest 和既有只读验收。未把这次较小输入核验冒称成另一次全部原档核验。

可组合到后续任务的最小前提如下：

1. 明确区分事件 law、动作 policy 和 context law，全部原字来源/归一方式可核。
2. 正质量、共同支撑、原增量和子值一一对应；双方协方差有已证正下界。
3. 双方 (ho\ge1/20,\kappa\ge0)，幅度和费用位置固定，或给出相应扰动预算。
4. 若使用 (L\le20/21)，须证明共同盒/比较线段上的子导数非负；本片使用更强的全子值二点充分门。
5. 使用真正的实数残差包络；普通 F64 residual 字本身不够。
6. 叶质量、CE 局部误差和每次扣费差分别入递推，保留提前 Emit。
7. 上游生成网络误差、外部 CE 和真实硬件成本若无独立界，明确保持未认证。

本片是条件明确的有限 scalar utility 执行链证明，不是对任意 future law、任意 h-profile、native adjoint、目标泛化或全模型的统一保证。
