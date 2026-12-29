# Call 恢复、Risk 再生的独立连续神经变体

本目录将已核验 HX→renewal 单元的 Call 极性反向。原 `hx_renewal_20261229`、原资格结果和 readout 实验保持原样。新生产源码绑定旧模型 SHA256 `8401fcc3379d07ad098cc1c9d8ee3964285e0df01e9546024c9b262287c7ce49`；旧模型继续绑定原金融 kernel 的 Git blob。

## 方程与语义

静态金融候选边界为 b_fin，股权价值为 E，贴现首达量为 G，有限期限首达概率为 F。通道身份是 c=E/(E+b_fin)、p=G、h=F。新状态方程为

\[
\dot a=\tfrac12-(\tfrac12+h)a,\qquad
\dot b_n=\tfrac34\left[\tfrac3{16}(1-c)+\tfrac9{16}p+\tfrac14ha-b_n\right],
\qquad \dot N=ha.
\]

b_n 是神经边界读出，与金融停止边界不同；a 是可用比例；N 是期望事件数，增量可以超过一。F 被选择为神经时间中的有界 rate，其金融概率定义没有变成物理 hazard。

固定其他通道和初态时，精确有限时间映射满足

\[
\frac{\partial b_n(t)}{\partial c}=-\tfrac3{16}(1-e^{-3t/4})<0,\qquad
\frac{\partial b_n(t)}{\partial p}=\tfrac9{16}(1-e^{-3t/4})>0\quad(t>0).
\]

这定义 Call 恢复与 Risk 再生的方向。真实 HX 的 c、p、h 共同依赖输入及参数；两个偏导符号不单独决定整条轨迹的总导数，也不构成生理验证。代码返回对原始 c 的导数，包括内部互补映射的负号。

## 不变域、收缩和输入增益

初始状态与外生可测通道分别位于 [0,1]^2、[0,1]^3 时，0≤3(1−c)/16+9p/16+ha/4≤1。两个状态方程在盒边界指向内部，因此状态盒正向不变，且 0≤N(t)−N(0)≤t。

共同输入下状态 Jacobian 为

\[
A(h)=\begin{pmatrix}-3/4&3h/16\\0&-1/2-h\end{pmatrix},\qquad
\mu_\infty(A)=\max\{-3/4+3h/16,-1/2-h\}\le-1/2.
\]

所以状态差满足 exp(−t/2) 收缩。通道 Jacobian 的最大绝对行和不超过 1，任意两个外生输入的状态差由初值衰减项加 2 倍输入 L∞ 差控制。状态向量仅含 (b_n,a)，不含累计事件数 N。

上述推导允许不规则外生输入；frozen_step 给出分段常值输入的精确更新。常输入下趋于平衡，不自行产生周期性硬脉冲。运动金融边界、硬 reset、不应期和同状态反馈仍需各自的新定义与分析。

## 独立实际资格

在仓库根运行，输出路径必须不存在：

```bash
python tools/hcsn/hx_opposed_20261229/qualify.py --output /tmp/hx-opposed-fresh-result.json
```

RESULTS.local.json 保存环境、源码 SHA256、360 个逐例数据、实际 HX 序列导数及失败控制。尺度误差为 max|x−x_ref|/(1+|x_ref|)。

| 实际检查 | 结果 |
|---|---:|
| 360 个独立 4×4 矩阵指数值比较 | 最大尺度误差 3.10936e-15 |
| 状态 Jacobian | 4.57967e-16 |
| 三通道 Frechet Jacobian | 9.09793e-13 |
| duration 导数 | 4.13429e-15 |
| 明确 Call/Risk 偏导公式 | 最大误差 0 |
| 盒不变与共同输入收缩 | 最大越界 0 |
| 20-token 实际 HX 序列、10 个总导数方向 | 最大中心差分尺度误差 4.36474e-11 |
| 故意漏掉 Call 链式负号 | 尺度误差 0.18005，被识别 |
| 非法输入 | 7/7 拒绝 |

时间覆盖 0、1e-12 至 1e4，含两衰减率相等及其两侧。参考直接构造新方程的矩阵并使用 SciPy 矩阵指数和 Frechet 导数。原模型的正 Call 导数另作极性控制保存。本地约 2.49 秒为数值资格时间。多模态训练、架构质量与能耗需要独立实验。
