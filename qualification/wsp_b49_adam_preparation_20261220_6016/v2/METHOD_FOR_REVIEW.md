# Protected2271 B49 固定终态 Adam 对照（准备，未执行）

## 数据、目标、边界

这是明确包含梯度的训练对照。仅训练原 BP4 的第四输出头48权重和1个bias（B49），冻结其余全部 checkpoint 原字。共享原 protected2271 的 BP4/R/CURRENT_H48/BASELINE_Q6/标签/掩码/SELECTION/逐行身份/来源证书，不重新挑选状态。

此处 p 是输出头 score belief，不是 represent 中递归更新的 mass posterior 或 forecast bank。B49不进入 core tables/confusion/OwnTableLaw；因此头的动作修复不能称过滤器或状态表示已修复，也不自动推出新策略的根收益。

固定 S=原 SAME50∪原 BP4正确2267，重叠46，共2271状态、7515竞争动作比较、9786合法元素。其余17状态仅用于最后既有曝光集合评估，不参与损失。历史 fresh128/901 已曝光，非OOS；没有新标签、holdout、Actor、世界或NDU/DP。

QP与训练共享数据、49个可改参数、原半径/盒与最终检查，但目标不同。QP寻求硬线性条件可行点；这里最小化平均 masked action cross-entropy。损失下降仍可能违反保护。不能宣称目标相同或最优性相同；QP使用analytic Jacobian也有导数成本，应称免神经反向传播编辑，不称一切梯度为0。

4行头含4个bias共196维。冻结前三行Q147，令其到原R精确平方距离为 C_Q，则 B49 球心 c=R_B、平方半径 r²=16−C_Q；box为 l=B0−1/2、u=B0+1/2。最终须完整196距R平方≤16且全部B49逐坐标距原BP4≤1/2，不遗漏bias。仅允许改原文件 [17384,17576)、[17588,17592)；其余17592B逐字核验。

## 球∩盒投影

最小化0.5||x−v||²，约束盒与球。Lagrange解为

\[
x(\lambda)=\operatorname{clip}\left(\frac{v+\lambda c}{1+\lambda},l,u\right)
=\operatorname{clip}(c+\alpha(v-c),l,u),\quad\alpha=(1+\lambda)^{-1}.
\]

g(α)=||x(α)−c||²在[0,1]连续非降，c在盒外仍成立：逐坐标距c的绝对值先可能恒为最近盒面距离，随后只增大并饱和。先精确检查g(0)=||clip(c)−c||²≤r²；原BP4也须精确可行，否则拒绝固定起点协议，不换起点。

g(1)≤r²则普通盒投影即解。g(0)<r²<g(1)时，最大可行α*∈(0,1)，g(α*)=r²，有限λ*=1/α*−1给出KKT解；平段不影响唯一x。r²=g(0)时交集只有x0=clip(c)，直接返回它，不能保证有限乘子。例如c=(0,0)、首坐标≥1的盒、r=1、v=(2,1)，唯一点(1,0)只在α→0取得。

实际使用binary64固定64次二分，保存较小浮点“可行”端点，这是近似投影，不是精确KKT。浮点点积可能低估距离，所以轨迹不获逐步精确域资格。盒端点向内取最近F64，半径向下取F64，仍不视为球完整误差证明。最后唯一RN32存储点须以原始F32有理数独立完整核R4/eta；失败保留并拒绝，无收缩、补训或候选选择。

## 固定训练

H49是保存H48加精确1，Q0..3取原BASELINE_Q6前四字；z=H49·b，p=1/(1+exp(−clip(z,−700,700)))，双terminal分别为1−2p和2p−1。合法动作上温度1的稳定softmax，逐状态等权mean CE，非法质量0。若π为softmax，未裁剪处

\[
\partial\ell_i/\partial z_i=2p_i(1-p_i)
[(\pi_{i5}-\mathbf1_{y_i=5})-(\pi_{i4}-\mathbf1_{y_i=4})].
\]

裁剪外及恰好±700的固定导数约定0；全梯度为H49转置乘这些系数再除2271。这是标准浮点训练梯度，不是对IEEE离散执行路径求导或解析最优性证明。

原BP4起点、m=v=0，恰好1000次full-batch Adam：lr=.001、β1=.9、β2=.999、epsilon=1e−8（根号外）、标准bias correction，每步后投影。无随机采样、weight decay、early stopping、超参数搜索。CE共1001次，梯度1000次；唯一选点是第1000次更新后，不按效果挑中间iterate。

最多1000次投影，每次最多65次49维浮点范数，另有1次初始化浮点最小距离检查。投影、Adam、目标/梯度、最后验证分别计CPU/wall。预设单进程CPU45/46、wall60、AS1GiB，内部40CPU/55wall留写回空间；预算不是实测成本。训练不是gradient-free，旧matched161/T也不等价本次2271对照。1001次损失都是同一保存Q的训练surrogate，最后一次尚未RN32；不能把它写成存储F32模型在新平台的实际CE。最终存储模型质量由下述真实配对动作门判定。

## 终态与新平台配对

每个最后F64坐标按精确有理数直接RN32一次，只创建一个候选。先核全部非B字与完整R4/eta；失败不启动新head，保留证据，不补修改。

为优先支持正常Colab，不能假称新runtime等于旧本地NumPy/OpenBLAS。因此明确申请在末点几何门通过后，同一新profile分别对原BP4和唯一候选读取保存H的全部2288行，合计上限4576次原row-GEMV head。0 body GEMV/tanh/represent/Actor rollout/DP。这次额外baseline读取是新平台配对的新成本，不冒充已有运行；根执行前须审这个预算。

每行必须W2@h+b2，scalar clip/exp/division→float，再分别计算两个terminal；不换batch GEMM或tanh(z/2)。保存两臂全部4 out/p/6 Q/动作/匹配，新两臂Q0..3逐字相同。新baseline与旧baseline字差/动作差单列；原2271保护集合不重定义。7515保护对按原first-argmax tie：竞争编号小于target需严格大于，否则允许相等。

训练前后与head后完整数值profile须一致，绑定Python/NumPy/OpenBLAS/C lib/libm镜像、FE_TONEAREST、线程/affinity/布局。新配对只给本次实际平台结论，不假称旧镜像逐字同源。质量/修复/回退/17未保护状态/保护比较/成本全部保存，仍无NDU价值/OOS/自动部署资格。

## 状态

1000更新、投影、RN32候选、4576 head、loss/gradient均0。旧依赖观测只作来源证据，不替代新profile。正常230B私有输入探针已真实COLLECTED/released，但不替代本任务16件约1.5MB输入的原字与终态检查。本完整源码/协议仍须根与独立审阅者通过，具体科学执行尚未准入。

## 执行前源码修订 v2

原 v1 全部保留，科学 key 与一次总执行上限不变，尚无训练/head 调用。两臂真实 astype 的 W2/b2 共392个 F32 原字均用既有 exact_f32_lift_bytes 的纯整数 IEEE 解码逐个核对实际8字节F64提升，包含符号零与subnormal；不新增head。分别记录两臂实际 argmax 及 target comparison 次数；7515仍只指 candidate 原2271选中状态的保护比较。分阶段成本仅累加成功返回的完整函数块；失败块的部分消耗由总 CPU/wall 和 entry 进程成本覆盖，不把分项之和当全部成本。
