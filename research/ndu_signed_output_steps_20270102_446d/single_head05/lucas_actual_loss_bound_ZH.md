# 单一共享输出头在 lucas 来源上的实际目标下降上界

本文依据已经完成的一次固定候选执行及其已保存精确矩，推导实际目标差的严格负上界。没有新增模型执行、权重拟合、输入数组读取或新样本。

## 结果与证据身份

候选 worker RESULT 为 886,469 字节，SHA256 `c853aa806e9781977e64c7f9f680943d0fe8eb54a4f458935989bb1274d33de8`。冻结摘要为 `fdd2ed8cb11200719dd63d117aa142e3abcdfd96439dca6e25344ebb6fd78102`。唯一执行退出码 0、无重试，A/B 统一收益检查均未通过。

进一步可证明：语音部分全部取原 lucas 开发来源，保持语音／图像质量权重各 1/2，图像质量律任意取值于 [-4,0] 且前后不变，则实际质量字的目标差满足

\[
 F(\widehat Y_1)-F(\widehat Y_0)\le U_{\mathrm{exact}}<0,
 \qquad U_{\mathrm{exact}}\approx-5.6045261037507323\times10^{-11}.
\]

严格负号来自配套 JSON 的精确有理数，显示小数仅供阅读。比较对象为本次共享 F32 头经固定 F64 标量前向得到的质量与原零头基线；来源条件分布为原 16 条 lucas 开发语音的均匀经验分布。这个允许混合中的实际下降情形足以拒绝此候选的“所有四来源概率混合下正收益”要求。新来源和完整部署模型仍未获得资格。

## 1. 目标的凹性与单调性

保持原目标
\[
 F(Y)=\mathbb E Y-\beta(\sqrt{1+\operatorname{Var}(Y)}-1),
 \qquad 0\le\beta\le\tfrac14,\quad Y\in[-4,0].
\]
记 \(PY=Y-\mathbb EY\)，则 \(\sqrt{1+\operatorname{Var}(Y)}=\|(1,PY)\|\)。范数与仿射映射的组合是凸函数，因此 \(F\) 是凹函数。

记 \(s_Y=\sqrt{1+\operatorname{Var}(Y)}\)。对平方可积扰动 \(Z\)，
\[
 DF(Y)[Z]=\mathbb E\left[\left(1-\frac{\beta(Y-\mathbb EY)}{s_Y}\right)Z\right],
\]
\[
 D^2F(Y)[Z,Z]=-\beta\left(
 \frac{\operatorname{Var}(Z)}{s_Y}
 -\frac{\operatorname{Cov}(Y,Z)^2}{s_Y^3}\right)\le0.
\]
最后一个不等式由 Cauchy–Schwarz 与 \(s_Y^2=1+\operatorname{Var}(Y)\) 得到。点态导数权重满足
\[
 1-4\beta\le1-\frac{\beta(Y-\mathbb EY)}{s_Y}\le1+4\beta.
\]
所以 \(F\) 在质量盒上逐点单调，关于平均绝对质量误差的 Lipschitz 常数可取 \(K=1+4\beta\)。

## 2. 固定实际输出的辅助路径

使用已经保存的输出字 \(p_{ij}\)，构造分析路径 \(a p_{ij}\)，\(a\in[0,1]\)。有效长度为 \(n_i\)，归一化目标为 \(t_{ij}\)，定义
\[
 Y_i(a)=-\tfrac14-\frac1{2n_i}\sum_{j<n_i}(t_{ij}-a p_{ij})^2,
 \quad A_i=\frac1{n_i}\sum_{j<n_i}t_{ij}p_{ij},
 \quad Q_i=\frac1{n_i}\sum_{j<n_i}p_{ij}^2.
\]
因此 \(Y_i'(0)=A_i\)、\(Y_i''(a)=-Q_i\)。目标和输出均位于 [-1,1]，整段语音质量位于 [-9/4,-1/4]，图像质量不变。辅助路径只用于连接要比较的两个端点，并不要求中间输出来自缩放头参数后的 tanh 前向。

固定来源 \(g\)，记语音概率质量 \(m=1/2\)、\(q_g=m\mathbb E_gQ\)。链式法则给出
\[
 \frac{d^2}{da^2}F(Y(a))
 =DF(Y(a))[Y''(a)]+D^2F(Y(a))[Y'(a),Y'(a)]
 \le-(1-4\beta)q_g.
\]
积分至 \(a=1\)，得到
\[
 F(Y(1))-F(Y(0))\le F'(0)-\tfrac12(1-4\beta)q_g.
\]

## 3. 所有允许图像律的一阶上界

记 \(S_g=\mathbb E_gY_0\)、\(d_g=m\mathbb E_gA\)、\(h_g=m\mathbb E_g(Y_0A)\)。原冻结矩形为
\[
 \mu\in[(\min_gS_g-4)/2,\max_gS_g/2],
 \qquad\theta\in[4\beta/9,\beta].
\]
它包含所有允许基线均值和实际 \(\theta=\beta/\sqrt{1+\operatorname{Var}(Y_0)}\)。质量范围保证 \(\operatorname{Var}(Y_0)\le4\)，且 \(1/\sqrt5>4/9\)。

来源 \(g\) 的初始方向导数为
\[
 \Gamma_g(\mu,\theta)=d_g+\theta(\mu d_g-h_g).
\]
该式对两个坐标分别仿射，矩形上的最大值在四个角点取得。令四角点最大值为 \(\overline\Gamma_g\)，则对每个允许的不变图像质量律，
\[
 F(Y(1))-F(Y(0))
 \le\overline\Gamma_g-\tfrac12(1-4\beta)q_g.
\]
这里取角点最大值，得到上界；原正收益验收则使用角点最小值。

## 4. 精确矩代入与双端实际误差

从同一 RESULT 的精确分子、分母直接取得：

| 量 | 显示值 |
|---|---:|
| lucas 四角点最大导数 | −4.5414036333691953×10⁻¹¹ |
| 已含语音质量权重的 \(q_g\) | 3.5437468771431923×10⁻¹¹ |
| 理想端点目标差上界 | −5.6045276965121526×10⁻¹¹ |
| 已含 \(K\) 与概率权重的双端质量误差罚项 \(R_g\) | 1.5927614207682379×10⁻¹⁷ |
| 实际端点目标差上界 | **−5.6045261037507323×10⁻¹¹** |

\(\beta\) 使用原 binary64 0.1 的精确值。\(q_g\) 已含 \(m=1/2\)，没有再次乘除模态权重；\(R_g\) 已含原 16 行的语音质量权重和两个端点误差。图像律前后完全相同。由 Lipschitz 界，
\[
 F(\widehat Y_1)-F(\widehat Y_0)
 \le\overline\Gamma_g-\tfrac12(1-4\beta)q_g+R_g<0.
\]

配套 `M02_Single_Head_Lucas_Actual_Loss_Bound_20270102_446d.json` 保留参与计算的精确有理数、原 RESULT 身份与严格符号。其计算只是既有矩的加减乘除，没有重新拟合或评估输出。

## 对下一步构造的含义

该头的总体 MSE 小幅改善不能满足来源稳定收益目标；此处还获得了允许来源混合下实际目标下降的上界。原负结果保留，后续共同参数构造应直接约束各来源方向，并以固定实际输出再次验收。旧 64 条开发数据不能充当新样本；真实部署、独立新来源与成本验收仍未完成。
