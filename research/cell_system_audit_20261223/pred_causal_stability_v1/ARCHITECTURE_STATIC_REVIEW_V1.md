# PRED / Sparse 稳定性独立静态审阅 V1

结论：**GO_STATIC_WITH_EXPLICIT_ASSUMPTIONS**。三项数值推导及延迟梯度界未发现需要否定结论的错误。这里补齐通用梯度表述应显式写入下一实现合同的参数条件；不修改原冻结文稿，不把静态审阅记成生产资格。

审阅对象为 product 47067a56e3dfdb2196e694e8fbbd7bf5037cd43c 的六份源码快照，以及 SPARSE_STABILITY_ZH.md（SHA256 83f5b4602390ee37e2b10e14fd2265ff856683cae497f2399b8e8652c9864f9f）和 PRED_CAUSAL_TARGET_ZH.md（ecd1dbb0ceb722ff5d6a5285d55f340d5cf01db8b2a71124cd7ff40d13f8da76）。六源 bytes / SHA256 均与 SOURCE_DOCUMENT_PINS_V1.json 逐项相同。没有运行 Rust、HIA、Reader、原 equation_witnesses 或新数值脚本；没有读取新任务数据。文献段的实证引用不在本次数学窄审范围。

## 1. 可达 1 LSB → Q 放大：成立

原 sparse.rs 的 mul 是对乘积幅值最近舍入、正中取偶，然后恢复符号。因此 Q/2 与旧值 -1 相乘返回 0，与 -2 相乘返回 -1。两个第一步负输入历史确实产生不同 temporal，而 activation / activity / threshold / eligibility 均为零。

共同第二步 drive 给出 (Q,Q−1) 与 (Q−1,Q)，hard top-k 产生相反的 Q 激活；eligibility_decay=0 且 drive=Q，使相应 eligibility 也为 Q。该例没有 temporal / activation / eligibility 投影，L1=Q<4Q。五个数值向量的自然最大范数距离从 1 增到 Q，原文的放大比和“只否定此度量下全体合法 profile 一步收缩”的范围正确。

## 2. 恒定输入二周期：成立

temporal_decay=activity_decay=eligibility_decay=0 时，胜者由旧阈值决定。旧阈值为 0 的坐标取得 Q，另一个阈值 Q/8 的坐标仅为 7Q/8，故胜者交替。新胜者 raw threshold=7Q/8 截到 Q/8，旧胜者恰好减到 0，其余三个坐标的负 raw threshold 截到 0。

这同时核对了容易遗漏的投影计数：第一步为 1+4=5，之后为 1+3=4。原文从第二步起才把 projection_count 纳入周期，没有错误地声称完整 checkpoint bytes 重复。两个数值状态若被同一度量区分，其交换映射不可能满足统一 q<1 的一步严格收缩；该反例不表示有界循环活动本身是程序错误。

## 3. 条件 3/4 D + Δ 与不变域：成立

这里必须保留原条件：同一输入、零抑制、零固定阈值、同一活跃集合、三个 decay=1/2，且 eligibility 径向投影不触发。饱和截断本身在一维不增大距离。

比较两次 RNE，单次乘法的误差差至多 \(\Delta\)。因此 \(h',a',r'\) 都满足 \(D/2+\Delta\)。eligibility 的两项乘法各给至多 \(\Delta\)，drive 传播给至多 \(8\Delta\)，得到
\[
 \|\delta e'\|_\infty/16 \le 3D/4+10\Delta/16.
\]
所以整体确有 \(D'\le3D/4+\Delta\)，并推出原文 \(4\Delta\) 的渐近邻域界；它不是原整数映射的严格收缩或精确唯一固定点结论。

不变域的 L1 估计也成立。五坐标 eligibility decay 的舍入总误差至多 \(5\Delta/2\)，唯一非零 drive 的乘法再给 \(\Delta/2\)；利用 \(a'_0\le3/4\)，得到
\[
 \|e'\|_1\le 1/2+3/16+3\Delta<1<4.
\]
\(h'_0\) 保持正，其他 \(h'\) 坐标非正，故 \(S=\{0\}\) 保持；r 的逐分量范围保持 [0,1]。从零开始的第一步确实是 \(h_0=a_0=1/4,\ r_0=1/2,\ e_0=1/16\)，其余零，进入声明域。该不变域不是依靠不可达的私有 checkpoint 构造。

同步界与异步调度条件的区分正确。当前推导没有证明实际调度中的逐块共同界、不变域维持、公平性或陈旧度上限；不能把它替换成先前异步定理已经适用的证据。

## 4. PRED 消费路径与陈旧梯度：成立，并补明三个合同条件

原 provider 输出 prediction=0；sparse_tick 仅将 prediction 纳入输入 identity 与最大残差，五个数值向量的递推只使用 drive 和旧状态。runtime_types::calibrate 再将该残差映射 confidence / OOD，cell::decide_cell 继续处理弃权与资源条件。原文没有把数值状态不变混同为完全无消费；也没有把修改 identity 说成改善了预测。

对固定同一 \(\phi,y\) 和 regularization anchor 的二次目标，\(H=\phi\phi^\top+\lambda I\)，陈旧项 \(H(\theta_s-\theta_t)\) 与路径长度上界正确。最近点比较只需要当前 \(\theta_s\) 仍是可行候选和实际投影满足距离最小性；不需要凸域假设，但不能把任意近似投影当成该条件。

下一实现合同应显式规定：

1. **\(\lambda\ge0,\eta>0\)，范数为同一个欧氏范数。** 此时 \(H\) 的算子范数为 \(\|\phi\|^2+\lambda\)，且最近点距离比较才给出所写的除以 \(2\eta\) 的不等式。
2. **当 \(L_t>0\) 时使用 \(0<\eta<1/L_t\)。** 若允许 \(\lambda=0,\phi=0\)，则 \(L_t=0\)，需单列退化分支，不直接写未定义的 \(1/0\)；原平滑界仍可使用任意有限 \(\eta>0\)，该固定记录的精确目标是常数。
3. **\(\epsilon_q\) 必须相对文中同一固定实数代理目标的旧梯度给出有效界。** 量化映射本身不因此获得普通精确梯度；实际量化终端损失还需独立误差项或真实有限编辑复核。

在上述条件下，原式
\[
 \Delta F_t \le -\left(1/(2\eta)-L_t/2\right)\|d\|^2
   +(\epsilon_q+L_t\|\theta_s-\theta_t\|)\|d\|
\]
正确。若 parent anchor 改变而 \(\lambda\) 不变，另加 \(\lambda\|\theta_{\mathrm{parent},s}-\theta_{\mathrm{parent},t}\|\) 也正确。所引 \(L\le1057/1024,\eta=1/2\) 给出 \(991/2048\) 的系数无误；实际下降还要求线性误差 / 漂移项被超过，不能把“系数正”独立当成每次编辑严格下降。

以上三个补明不推翻原 A1 正步长、正则化 profile 的结论；它们限制尚未实现的通用 PRED 更新接口，防止未来把未声明参数域或旧特征映射扩进去。历史 forecast 评价与当前训练预测分别记账、参数不再 CURRENT 仍可评价旧记录但不取得新执行权，这些边界在原文保持清楚。

## 5. 交付状态

仅新增本独立审阅和 JSON 输入身份记录。原两文、六源码、冻结 manifest、16 项已有代数结果和所有原回执均未改、未重跑。本审阅支持下一步冻结受限实现合同，不能充当真实 owner/target/join 学习链、任务收益或 RSI 的完成证明。
