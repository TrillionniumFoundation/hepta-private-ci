# 固定 J 的有界非线性纠正：条件定理与注册解释

本实验沿用原两行标签 log-prob、原完整 J、原 \(K=JJ^\top\) 和父参数 \(\theta_0\)。令
\[
P=J^\top K^{-1},\qquad
\theta_{\rm inst}(z)=\operatorname{RN32}(\operatorname{RN64}(\theta_0+Pz)).
\]
代码用固定原 K 的2×2 solve后调用原 block_direction/installation，实现同一名义右逆的作用；不更新 J、metric、数据或 epsilon，不新增 reverse AD/JVP。浮点线性求解与逐块乘法并非精确实数 P，实际安装和 Ju 均按原接口记录。

对每个原 \(\epsilon\in\{0.001,0.01,0.05\}\)，固定
\(y_\star=F_{\rm old,grad}(\theta_0)+\epsilon(1,1)\)，
从 \(z_0=\epsilon(1,1)\) 开始：
\[
e_k=y_\star-\widehat F_{\rm inference}(\theta_{\rm inst}(z_k)),\qquad
z_{k+1}=z_k+e_k.
\]
目标不改用本次 inference 父值，因此既有模式零点差不会被偷偷消掉。实际残差按显式 F64 target−actual计算；与旧记录的 (actual−parent)−requested只可能有括号顺序尾数差。

## 1. 连续 section 的条件收缩命题

设 \(H(z)=F(\theta_0+Pz)\) 在闭球 \(B_R\subset\mathbb R^2\) 的邻域连续可微，且
\[
\sup_{z\in B_R}\|I-DH(z)\|_2\le q<1,\qquad
\|y_\star-H(0)\|_2\le(1-q)R.
\]
令 \(T(z)=z+y_\star-H(z)\)。积分均值公式给出
\(\|T(z)-T(w)\|\le q\|z-w\|\)，且
\(\|T(z)\|\le\|T(0)\|+qR\le R\)。故 T 在该球内自映射并收缩，有唯一 section 固定点；从球内任意初值迭代收敛。该点只是在给定二维 section 中满足观测，不是全参数唯一性或全局最优定理。

若 \(DF\) 在对应参数区域有 Lipschitz 常数 L，则一个充分界是
\[
q\le\|I-DF(\theta_0)P\|_2+L\|P\|_2^2R.
\]
若 \(\|DF(\theta_0)-J\|\le\varepsilon_J\)，且精确实数 \(JP=I\)，第一项可上界为 \(\varepsilon_J\|P\|\)。原实测2×2 Gram、一次 JVP 或三个差分点均没有证明这里整域的 L、\(\varepsilon_J\) 或 q。

本注册取 \(R=2\|z_0\|\)，超出立即拒绝，而不是投影或调阻尼。因此即便连续定理适用于某个更大区域，也不保证此注册必定成功。若连续路径满足上述条件且下一点仍在域内，则残差递推有 \(\|e_{k+1}\|\le q\|e_k\|\)。

## 2. RN32 与实际执行不继承该定理

实际 \(\widehat H\) 包含参数量化、F32 forward、F64 log-softmax和执行路径；没有证明它连续或收缩。若额外知道 \(\widehat H=H+\eta\) 且 \(\sup\|\eta\|\le d\)，可以推得实际更新残差
\[
\|\widehat e_{k+1}\|\le q\|\widehat e_k\|+2d.
\]
但本任务未给出这个均匀 d，也就不能保证 \(10^{-6}\) 阈值低于数值误差平台。单点成功仅说明该点实际观测残差达标。

在一次run内，candidate forward前比较完整参数+buffer state SHA与全部已观测state（含父状态）。重复即终止该arm，保存先前state引用，不重复forward。若z不同而RN32状态相同，继续积累z理论上可能越过量化边界，所以这里是保守预算规则，不是目标不可达证明，也不一定是z本身的严格周期。

## 3. 固定执行与诚实失败

每arm最多12个提议点，首次实际L2残差≤1e-6停止；每次先检查z有限且 \(\|z\|\le2\|z_0\|\)。所有新点均从同一父状态绝对安装，不在先前F32候选上累加。三个epsilon按固定顺序运行；不读取旧求解后的系数作为新纠正结果，不根据保护或质量选择点。

所有实际观测、z、dual系数、安装SHA、安装summary、逐tensor详情、残差、终止原因和成本保留；异常先恢复全部参数/buffers/flags，恢复不成立时终止整次实验。父inference开始和结束各一次只作控制，不重定义目标；最多36 candidate observation operations加2 parent controls，loader两次probe另计。

protocol_completed表示三arm按固定规则终止且父状态恢复；all_targets_solved表示三arm实际达到原固定阈值。顶层complete还要求后者，未解出的完整协议退出2，保留全部证据。该实验没有新保护、final/test或留出数据forward，没有训练加速、全局权重恢复或去中心化执行结论。

