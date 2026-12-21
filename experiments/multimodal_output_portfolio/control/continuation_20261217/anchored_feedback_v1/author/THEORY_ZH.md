# 历史保留点上的反馈代理与共享参数链：独立静态扩展 v1

## 1. 固定范围和来源

这是新的局部质量代理及有限功能验证准备。原 288 坐标诊断另行冻结；本包没有读取其数值来选择常数、追加候选或修改门槛。作者未导入、编译或执行本包，没有模型、VJP、codec、LP、H 或 Git ref 调用。

原始完整 F32 参数 theta0 的 SHA256 为
677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8。
局部锚点 theta_bar 固定为已保留的 norm2d lambda1，
SHA256 0f54dab2f46a6f386d1c4677597f4b9d30647c7b054f55596fb65222cdac08f2；
它不是根据这次 LP 家族的通过行数重新选点。现有报告仍没有全部原 96 质量门通过的 thetaF。

原件：

- restoration_proxy.py：Git e2fe98c1f1bd987f744150571c7db139699da156，10725 B。当前 48 条梯度已经使用 codec 对齐 MSE，不能把它误称为历史指数 soft_partition。
- neural_media_model.py：Git 281650ab9c84f747bf87d44b771c5837e12ae51b，42699 B。同一 827123 参数、16 块覆盖 adapter、flow、policy 和四 heads。
- neural_media_codecs.py：Git 1e6ede5207f0a41ab642e5d551460e025e1b5f97，11489 B。真实质量、反馈尺度、解码和 serialization 均不改。
- PyTorch 2.14 官方接口：https://docs.pytorch.org/docs/2.14/notes/extending.html 。custom Function 允许显式 backward；本包用 once_differentiable 声明只支持一阶。接口文档不是本包已执行的证据。

## 2. 新增的是输出反馈路径

原代理把第一步输出的真实 decoded observation 当常量交给 advance。它仍有共享模型参数、连续 actor 概率和非文本质量的梯度，不能描述成没有训练整个网络。

对第一步非文本分支 b，令 raw head 为 x_b(theta)。连续反馈 s_b 定义为：

- audio：每样本先乘 32767/32768，再按原来的 15 个整数切片取均值，附加有效标志 1；
- image/video：按同样 15 个切片对 raw 取均值，附加 1。

实际音频先 round(32767*raw)，反馈却除以 32768；图像/视频先 round(127.5*(raw+1))，反馈再除以 127.5 并减 1。因此音频不能把 s_b 简写成 raw。

在 theta_bar 捕获一次固定 reference：
\[
 \widetilde o_b(\theta)=o_b^{hard}(\bar\theta)+s_b(\theta)-s_b(\bar\theta).
\]
改变 theta 后重新捕获 reference 会改变函数，不能用来验证同一个固定代理的有限差分。新状态分支为
\[
 \widetilde h_1(\theta)=T_\theta(h_0(\theta),a,\widetilde o_b(\theta),1,\mathrm{mask}).
\]

文本分支反馈保持原实际常量。每 context 六条非文本反馈，八 context 共 48 条。文本 head 仍只使用 h0；保护 adapter 与 head0 四块保证原文本输入与权重不变。实际文本 bytes 仍是独立端点门。

## 3. 实数代理与 F32 forward 的区别

实数定义有
\(\widetilde o_b(\bar\theta)=o_b^{hard}(\bar\theta)\)、
\(D_\theta\widetilde o_b=D_\theta s_b\)。
实现先在 F64 形成偏移，再给出 F32 observation。某坐标偏移恰为零时，forward 显式选择原 actual F32 坐标，所以锚点的负零也逐字保持，而非先做 add-zero 再假设位保持。

_AnchoredFeedback.backward 把下游 F32 adjoint 转成 F64，固定 reference、actual 及非 Tensor 参数返回 None。它实现声明的一阶连续代理 VJP；它不是 round、F32 RNE 或 Hamilton 边界的数学导数。普通 gradcheck 若跨越 F32 格点，不能被当成 hard-codec 导数证明。

质量输出也只在锚点捕获一次 soft 常量，用
\[
 \widetilde Q_i(\theta)=Q_i^{hard}(\bar\theta)+J_i(\theta)-J_i(\bar\theta)
\]
作值锚。代码的前向值只是 exact \(Q_i^{hard}\) 的 F64 表示。原 signed RHS
\(\kappa_i-Q_i^{hard}(\bar\theta)\) 仍必须由精确有理数形成，不能用 F64 代理值替换原质量门。

## 4. 同一参数的完整链

若一个输出写成 J(theta,h1(theta))，则
\[
 dJ=J_\theta d\theta+
 J_h\{T_\theta d\theta+T_h dh_0+T_o ds_b\}.
\]
ds_b 包含当前 head、innovation 变换和 h0 的真实共享依赖；J_theta 包含下游 head 和 actor 等直接项。所有分支对同一 theta 累加，不把 context、head 或节点变成独立参数。

两层 tanh flow 的反馈 Jacobian 为
\[
 T_o=\mathrm{diag}(1-h_1^2)W_2\mathrm{diag}(1-u^2)W_{1,\mathrm{obs}},
 \qquad u=\tanh(W_1\,\mathrm{input}+b_1).
\]
初始化清零 W1 的 observation 列 21:37，不证明保留 checkpoint 仍为零。实际 T_o 若为零，新增一阶项就是零，不能预称改善。未来若下游绕过 h1 直接消费 observation，还须加入直接项；本次原 model 通过 advance 消费它。

continuous law 保留 p_F32.double()/sum 和 q=(1+11p)/16 的附着链。legacy law 用当前锚点的真实 Hamilton 叶计数，作为固定计数局部代理。fine64 没有被冒充为单独平滑梯度；每个最终 checkpoint 上三 law 全部真实评估。

图的原菜单仍每 context 76 head、9 policy、8 advance、73 物理叶；八 context 为 608/72/64/584。六条反馈各接收六个质量反向，总 48 references、288 custom backward。48 条 native VJP 顺序仍 context -> modality(1,2,3) -> (continuous,legacy)，每条完整 16 块、827123 F32 words。结构未使用块以显式零词保存；这不是独立重证数学 VJP。

## 5. 固定功能请求

test_anchored_feedback.py 只有确定性合成图，14 请求=9合法+5预期 ValueError，无真实数据、codec、NeuralMedia 或优化器。

合法菜单：16 个有限 F32 字零偏移保持（含正负零/subnormal）；dyadic 非零偏移；identity VJP；完整 image/audio/video 长度的反馈尺度；共享 theta 两分支；冻结反馈控制；零反馈耦合。

共享例固定 theta_bar=1/4，actual observations 为 1/2、-1/4，soft references 为 theta_bar、2 theta_bar：
\[
 h_1=3\theta+1/2,\quad h_2=9\theta-3,\quad
 J=\tfrac34\theta h_1+\tfrac14\theta h_2
  =\tfrac92\theta^2-\tfrac38\theta.
\]
因此导数为 15/8。固定 delta=1/256 的两侧中心差分也是 15/8；这里中间量均为足够短的 dyadic。冻结反馈导数为 1；两个反馈系数置零时两种图均为 1/2。这是链式接口诊断，不是媒体 benchmark。

五拒绝：soft shape、soft dtype、actual dtype、可训练 reference、非有限 soft。固定计费：8 autograd、2 FD 前向、3 smooth feedback/31360 raw values；custom forward entered16/returned11，backward entered=returned5。未请求二阶测试，不能把声明 once_differentiable 写成已验证高阶行为。

## 6. 量化误差和真实端点

在没有额外 clipping 超出最近量化误差且 \(|e|\le1/2\) 的域，令 z=round(s)、e=z-s、y 为 target：
\[
 Q-Q_{soft}=
 \frac{-2\langle z-y,e\rangle+\|e\|^2}{nL^2},
\quad
 |Q-Q_{soft}|\le\frac{\sum|z-y|}{nL^2}+\frac1{4L^2}
 \le\frac{\sqrt{1-Q}}L+\frac1{4L^2}.
\]
这是给定样本界，不是网络线性化误差证书。Torch reduction 和 codec F64 运算与实数表达的差异仍需另计或由实际端点接收。

实数反馈的每-bin 单点量化误差至多 image/video 1/255、audio 1/65536；锚定后的差是
\[
 o^{hard}(\theta)-\widetilde o(\theta)
 =[o^{hard}(\theta)-s(\theta)]-[o^{hard}(\bar\theta)-s(\bar\theta)],
\]
故粗界为两倍。该简界不含 F32/F64 表示误差。还需乘真正的后续敏感度；没有已实例化的统一 Hessian 或反馈放大证书。

原诊断 R=DeltaQ-lambda Ac 是总代理差，不能只因非零就把全部误差归因反馈、量化或 LP 精度。新代理能否减小它仍待实际运行。

## 7. 原 theta0 总半径

每轮 1/8 不能累计叠加。令
\(d^2=\|\bar\theta-\theta_0\|_2^2\) 为完整 F32 差的 exact squared norm，预定保守规则为
\[
 n=\lceil1024\sqrt{d^2}\rceil,\qquad \rho=(127-n)/1024.
\]
n 可由整数平方比较定义，无近似 sqrt。若 n>=127，报告本规则无正名义半径，不称原问题不可行。

fresh VJP 先应用四保护块 mask，再计算 norm/headroom。令
\(h_j=\min(1,4-|\bar\theta_j|)\)，每列 B=h*g/sigma；
sigma 是满足
\(\sigma\ge\|g\|_\infty\) 和
\(\sigma^2\rho^2\ge\|hg\|_2^2\)
的最小预定二次幂。零列原位保留。若 represented coefficient 的 exact L1<=1，则
\[
 \|Bc\|_2\le\rho,\quad |(Bc)_j|\le h_j,\quad
 \|\bar\theta+\lambda Bc-\theta_0\|_2\le127/1024.
\]
全部新 G^T B 必须重算；旧 A 不能只改 RHS 复用。

最终仍核实际 F64 组合、box 投影、F32 RNE。投影相对 box 内 theta0 不扩距。在明确逐坐标形成误差<=2^-40 的条件下可复用保守裕量
\[
127/1024+\sqrt{827123}(2^{-40}+2^{-23})<1/8.
\]
实际 exact squared edit<=1/64 始终是最终门。

## 8. 实际实验仍待独立冻结

本包只有 kernel、局部图/VJP 收集及合成功能菜单；尚无新的实际48梯度、2304矩阵、LP或三个checkpoint。实际后继另需新 INPUT、有限预算、正常 prior anchor 证据、正常功能结果、ROOT 全源审阅和唯一 dispatch。

后继保持原8 train、96 signed kappa、四保护块原字、theta0总半径、三law、真实文本/domain/actions/codec质量、完整 public partition、三个lambda先冻结再评估；heldout不用于提案或选步。无thetaF不进入双目标臂。CELL_EXIT/PARTITION_CHANGED仅记录局部分析适用性，不能变成隐藏的新科学门。
