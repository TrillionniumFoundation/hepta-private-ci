# Stationary QVI 网络候选的完整舍入误差界

对应 [`enclosed_network.py`](enclosed_network.py)。给定旧程序保存的二进制浮点候选 b，本模块不重做权重编辑或固定点迭代，而是计算真实数学映射的区间残差，证明候选到唯一 stationary 固定点的距离上界。

单元区间算术严格绑定 [`enclosed_boundary.py`](enclosed_boundary.py) 的源码 SHA256 `7328d93f7c8f4bb74f11666b9f389e527f3e82c21d77337971f1c600ef8f2145`。本次没有修改该文件；其基础数值审阅见 [INDEPENDENT_REVIEW_ZH.md](INDEPENDENT_REVIEW_ZH.md)。完整网络界新增了 affine center、行和、残差及最后除法的舍入控制。

## 1. 被验证的数学问题与输入语义

固定每 cell 的有限物理参数，网络定义为

\[
F_i(b)=\mathcal B_i\!\left(u_i+\beta_i+\sum_jW_{ij}b_j\right),\qquad b^*=F(b^*).
\tag{1}
\]

𝓑_i 是 stationary 两 regime reset-QVI 的真实边界函数，在全实轴上 C¹、单调且 1-Lipschitz。具体地，令 λ 为正特征衰减率、q=exp(−ρr)、ε=1−q，z=λ(H−𝓑(c))。已审阅标量引擎求解

\[
\varepsilon z+q\bigl(z_++e^{-z_+}-1\bigr)
=\varepsilon[1+\lambda(H-c+\mu/\rho)]+\lambda\rho K/a.
\]

左端导数是 `1−q exp(−z₊)`，处于 `[ε,1]`。因此隐函数给出

\[
\mathcal B'(c)=\frac{\varepsilon}{1-qe^{-z_+}}\in[\varepsilon,1].
\]

这个导数在 z=0 两侧连续，从而全实轴上的单调性、C¹ 与 1-Lipschitz 性直接成立；网络收缩证明不依赖未验证的局部经验斜率。当前数值接口与已审阅标量引擎一致：扩散、折现、不应期、奖励斜率和事件成本严格为正；漂移与 reset 水平为任意有限实数。零成本等被排除输入不是数学模型不可解的证明。

输入数字须是实数标量（拒绝 bool、字符串、Decimal 和把单元素数组隐式压成标量），再显式转换为有限 binary64；随后**它们对应的确切二进制数值**就是被验证数学问题的参数。Decimal.from_float 精确保留该数值，不把十进制显示串误当作原始真实量。返回的 `request` 保存转换后的完整参数和候选，调用方输入不被修改。

误差容差也以其确切 binary64 值为准。以下声明不包含外部测量误差、观测噪声、模型误差或“原本想输入的十进制数”与 binary64 的差异。它验证的正是保存的实际输入。

## 2. 所有 affine center 和收缩因子都向外计算

设每个输入 point interval 都是精确 singleton。以有向舍入执行每次乘加，得到

\[
c_i=u_i+\beta_i+\sum_jW_{ij}b_j\in[c_i^-,c_i^+].
\tag{2}
\]

该计算不能先用 NumPy/普通 float 得一个 center，再把结果装进区间；后一做法已经遗漏矩阵乘加误差。模块还对确切 |W_ij| 的行和逐项向外求和，取得

\[
\kappa:=\|W\|_\infty\le\kappa^+.
\tag{3}
\]

只有 κ⁺<1 才继续使用此全局收缩充分条件。例子 `[0.8,0.2]` 和 `[0.7,0.3]` 的普通 float 和都可显示为 1，但其确切 binary64 行和分别略大于和略小于 1；区间算法保留这种差别。κ⁺≥1 时返回 `not_proved`，不宣称没有固定点。

## 3. 中心区间端点不会再转回 float

利用 𝓑_i 单调性，分别在**确切 Decimal 端点** c_i^-、c_i^+ 调用已审阅标量区间引擎的内部入口；这里绕过的只有公共入口的 float 转换，全部几何、求根和最后输出区间仍由同一引擎执行。若两端相同只需一次标量调用。

以较小端点标量区间的下端、较大端点区间的上端组成

\[
F_i(b)\in[\ell_i,r_i].
\tag{4}
\]

即使一个端点不是 binary64 可表示数，它也不会被压成最近 float。原标量引擎返回的点值和点误差都保留在证据中；网络残差直接使用 (4)，**不把标量返回点当作精确 𝓑 值**。因此没有遗漏最终 scalar float 转换误差，也不需要将同一误差再重复加一次。

标量端点引擎仍要求自己的有限 float 代表值满足分配的误差预算。如果预算小于该代表值可达到的精度，验证可能返回 `not_proved`；增加 Decimal 精度并不自动消除最终 binary64 表示误差。这是一条保守的准入限制，不是宣称候选或数学解不存在。

## 4. 完整残差到固定点误差的证明

继续向外计算 (4) 减去确切候选 b_i，设得到的每维残差区间为 R_i。以区间端点的绝对值最大值取

\[
\|F(b)-b\|_\infty\le\delta^+
=\max_i\max(|R_i^-|,|R_i^+|).
\tag{5}
\]

由 𝓑_i 的 1-Lipschitz 性和 (3)，F 是 R^n 上的全局严格收缩。Banach 定理给出唯一实数固定点 b*，且

\[
\begin{aligned}
\|b-b^*\|_\infty
&\le\|b-F(b)\|_\infty+\|F(b)-F(b^*)\|_\infty\\
&\le\delta^++\kappa\|b-b^*\|_\infty.
\end{aligned}
\]

令 g^- 为向下舍入的 1−κ⁺，只有 g^->0 才除法。最终上界是

\[
\boxed{\|b-b^*\|_\infty
\le\operatorname{roundUp}(\delta^+/g^-)=E^+.}
\tag{6}
\]

E⁺ 以完整 Decimal 字符串保存，与确切 tolerance 比较；只有有限 E⁺≤tolerance 才 `accepted=true`。没有先将上界舍入为普通 float 再比较。后续消费者也不应丢掉该向外性。

预算不足、中心/根区间太宽、未证明全局行和收缩、最终残差上界超阈值，都返回 `not_proved` 并保留每次尝试。它们不等价于“候选必错”“所有可行解被排除”或“网络没有解”。若收缩已经证明而标量预算失败，结果仍独立记录 `contraction_proved=true`。

## 5. 成本、资源限制与可信基础

默认使用 64、128、256 位 Decimal 精度；至多允许六档严格递增的 24–1024 位精度、64 个 cell，以及每个标量端点至多 4096 次求根迭代。默认单元预算为向下舍入的 tolerance·g^-/8。最终是否通过始终由真实残差界 (6) 决定，而不是仅凭某个局部预算。

结果记录所有 scalar 调用、完整端点输入、成功返回的求根迭代数及未完成调用数。未完成的内部迭代数没有被假装已准确计数。整个验证的墙钟包括其所有尝试。网络固定点迭代数与权重优化步骤均为 0；标量区间求根仍有实际计算成本。

证明依赖 Python Decimal 所文档化的有向基本运算和正确舍入的 sqrt/exp 契约，沿用标量引擎对相邻可表示数及极小指数的区间处理。它属于**可信数值算术契约下的误差证明**，不是对解释器、libmpdec、操作系统和 CPU 的机器级形式化证明。独立 mpmath 根与有理数检查为实现证据，不代替该可信基础。

## 6. 对保留的实际编辑结果回放验证

[`run_network_development.py`](run_network_development.py) 固定读取已保存的 [`constrained_edit_v2`](../constrained_edit_v2/README_ZH.md) 第二轮原始输入和结果。旧 archive SHA256 为 `7cc1f552a726dcd7b54e9a94addc8b70b231605f56668a6c987d8275386e88e9`；其中 `run_002/RAW_CASES.json` SHA256 为 `692a02120bf0f803b43a26f891d3bd440a3645745257404953ba26469ae44722`。验证过程不调用旧编辑优化器，不重新产生教师观测。

对每份成功编辑，分别验证旧/新权重下的保留观测、旧/新保存预测，以及新权重下的目标边界。给定相同保留观测 y，若两个模型分别有完整误差上界 E_old(y)、E_new(y)，则

\[
\|b^*_{\mathrm{new}}-b^*_{\mathrm{old}}\|_\infty
\le E_{\mathrm{new}}(y)+E_{\mathrm{old}}(y),
\tag{7}
\]

最后一次求和也向上舍入。这直接约束两个**真实数学固定点**的变化，闭合了旧“仅计算残差、未控制全部舍入”预测检查的缺口。新模型的目标误差则直接以 E_new(target) 约束。

它不验证 LP/QP 编辑的全舍入最优性，不证明未观测输入或动态轨迹保留，也不把 stationary 边界精度当作任务质量或无 BP 训练优势。旧失败、旧近似解和新完整区间证据分别保留。

两轮开发运行均为 6/6 单元测试、70/70 必要网络验证通过；最终候选误差上界的最大值小于 `2.293e-11`，13 个保留输入对应的真实定点变化界最大值小于 `4.471e-11`。这是上述固定原件的验证，不是独立任务资格或性能试验。详细结果与域检查修订说明见 [NETWORK_RESULTS_ZH.md](NETWORK_RESULTS_ZH.md)，完整原件见 [network_evidence/network_enclosure_development_v1.tar.gz](network_evidence/network_enclosure_development_v1.tar.gz)，身份、成本和核查结果见 [network_evidence/NETWORK_DEVELOPMENT_REVIEW.json](network_evidence/NETWORK_DEVELOPMENT_REVIEW.json)。每轮先保存源码和输入身份，再执行，不覆盖前一轮。
