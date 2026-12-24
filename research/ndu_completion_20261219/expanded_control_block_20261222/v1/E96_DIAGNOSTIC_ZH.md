# E96 最小新导数诊断：先测旧对偶在新块上的残差

## 1. 本阶段产物及停止点

仅计划从原 STEP600、同512行/320叶取得 E96 四个新32维参考行 b，核旧64行/基线一致后，精确报告 \(w_\lambda=b_0+\lambda_1b_1+\lambda_2b_2+\lambda_3b_3\) 及其 L1 范数。没有新候选、LP、优化器、endpoint验收或训练长跑。非零残差只是旧 λ 的条件上界空间；是否整个旧最优对偶面都不能抵消新列是另一个尚未执行的问题。

当前文件是可接线方案，不是已完成的运行闭包或已授权请求。下一步需将下列最小函数改动、输入 pins、算术/内存/时间预算冻结，Root 审阅发布后再唯一派发。原118件和所有已执行结果不改。

## 2. 已核真实入口与聚合公式

当前严格 endpoint 冻结目录保留以下真实来源；它们的 bytes/SHA 全读入本包来源表。

- fit_reference.py::fit_reference：只对 theta.image_refiner__2__bias 开 requires_grad；逐512行调用 reference_row；保存 moments/gradients/叶数组，finally 恢复 flags 与原模型。
- reference_graph.py::reference_row：同一个 model.tree/actor/terminal_mass 图；mass/mass.sum 得 reference probability；moment=Σp exp(-5reward)，quality=Σp quality，pixel_error=Σp pixel；每行三次 torch.autograd.grad。
- proposal_core.py::RootAggregate.add_row/finish：先将实际返回 float64 值和导数精确转 Fraction，再聚合。其 finish 接着会做 closest_triangle 和候选形成，本诊断不得调用那部分。
- preparation_review_v2/source/prepare_costs.py::execute → baseline_adapter.model_roles/rows → exact_cost.anchored_gradient：成本行是保存字值锚定的两行动 sigmoid 参考导数，不是同一个 model.tree 的成本 AD。核读 v2 manifest 表明这三个成本核与 core_review_v1 字节一致；当前 endpoint 内 exact_cost.py 也同 SHA。

对新增32维，保持同一聚合：
\[
 b_0=-\frac{\sum_x dm_x/du}{5\sum_xm_x},\quad
 b_1=\frac1{512}\sum_x dq_x/du,\quad
 b_2=-\frac1{512}\sum_x de_x/du . \tag{8}
\]
不是平均各行 conditional CE 梯度。所有求和/除法对返回浮点字值转成的有理数完成；不把浮点 AD 字值宣称为无误差的理想真导数。

最小 reference_row 改动是显式接收 (old_bias64, hidden_bias32)，同图每次 grad(value, parameters) 返回两张量；不增加三个目标的 reverse API 次数，但反向工作与内存会增加，必须实测。完整保存两块返回值，核旧64聚合向量与保存 a0/a1/a2 相等，并核同一 input/source/runtime、moment/叶值和模型身份。若旧64或基线不等，保留不等；不能把新旧行混在旧最优 λ 定理中。需另立新基线参考或显式计入行差，而不是容差吞掉。

若新旧 a 有差 Δa，任一旧 λ 仍给粗上界 \(V_{\rm old}+r\|\Delta a_0+\sum\lambda_j\Delta a_j\|_1+\rho\|b_0+\sum\lambda_jb_j\|_1\)，但旧点的新可行性和下界不再自动成立。本方案正常准入优先要求旧行精确复现。

## 3. 成本新32列必须是旧锚定函数的一致延拓

旧成本源在每个 x、I前缀 i 保存：实际 q+ 上游权重 \(w_{xi}=p0_i a0_{i,I}/Q^2\)、实际 image_i 字值 \(y_{xij}\)、actor2 归一概率再 RN-even 的锚点 \(\pi_{xi}\)。固定
\[
 A_j=(\alpha_{26+j,T}-\alpha_{26+j,STOP})/\mathrm{scale}_{26+j},
 \qquad W_{jk}=\text{image_refiner.2.weight}_{jk}.
\]
旧 c 的公式是 \(c_j=(3200/512)\sum_{xi}w_{xi}\pi_{xi}(1-\pi_{xi})A_jy_{xij}(1-y_{xij})\)。这不是未归一 actor2 原投影或 q+ 的导数。

还需新增明确来源的 hidden tanh 字值 \(h_{xik}\)。现有 endpoint arrays 没有这32个 hidden；只保存每次 dense 的输入 SHA，不能从哈希恢复数值。最小无额外 forward 方案是在新的 reference_graph.ReferenceLedger 中，捕获 I分支 image_refiner.2 的实际输入 [1,10,32]（SEQUENCE 的10行调用），并标明它是 reference 批量布局。不能伪称其等于旧 row-wise hidden。若要改用 row-wise hidden，必须另列真实算子/费用和来源，不能悄悄混换。

定义固定锚点的平滑函数 \(H_h(u)=\tanh(\operatorname{artanh}(h)+u)\)（|h|<1）；h=±1 时取常值。对 y、π 的 sigmoid/logit 锚点也在0/1时取常值极限。然后
\[
 Y_{xij}(d,u)=\sigma\!\left(\operatorname{logit}y_{xij}
       +d_j+\sum_kW_{jk}[H_{h_{xik}}(u_k)-h_{xik}]\right),
\]
\[
 \Pi_{xi}(d,u)=\sigma\!\left(\operatorname{logit}\pi_{xi}
                      +\sum_j A_j[Y_{xij}(d,u)-y_{xij}]\right),\quad
 C_{\rm ref}=\mathrm{const}+\frac{3200}{512}\sum_{xi}w_{xi}\Pi_{xi}. \tag{9}
\]
在 u=0，(9) 恰退回旧 d-only 锚定参考；所以其旧64导数必须精确等于保存 c。新成本列为
\[
 c^{\rm new}_k=\frac{3200}{512}\sum_{xi}w_{xi}\pi_{xi}(1-\pi_{xi})
 (1-h_{xik}^2)\sum_jA_jy_{xij}(1-y_{xij})W_{jk},\qquad b_3=-c^{\rm new}. \tag{10}
\]
(10) 对固定字值作精确有理计算，无 exp/log/AD；(9) 只是定义一致延拓。不能用一次新的全模型成本 AD 拼接旧 c，也不能在所有上下文求和后拿一个“平均 hidden 导数”乘旧 c，因 \(1-h_{xik}^2\) 随上下文改变。

批量 hidden 与 row-wise image/π 组成的是已明确声明的锚定参考，不是原物理 F64 程序的精确微分。它保留旧切片 c，实际 bridge 仍须独立验证。

## 4. 可直接计算的新成本参考二阶界

对固定实际步 (d,u)，沿 τ∈[0,1]，令
\[
 D_j=|d_j|+\sum_k|W_{jk}||u_k|,\quad
 H_j=2\sum_k|W_{jk}|u_k^2,\quad
 S_1=\sum_j|A_j|D_j,\quad
 S_2=\sum_j|A_j|(D_j^2+H_j).
\]
因为 \(|H_h'|\le1,|H_h''|\le2,|\sigma'|\le1/4,|\sigma''|\le1/4\)，图像 logit 一/二阶导数受 D/H 控制，故
\[
 |\Pi_{xi}''(\tau)|\le S_1^2/64+S_2/16,\qquad
 |C_{\rm ref}(d,u)-C_{\rm ref}(0)-c^\top d-(c^{\rm new})^\top u|
 \le1600\bar w\,(S_1^2/64+S_2/16), \tag{11}
\]
其中 \(\bar w=(1/512)\sum_{xi}w_{xi}\le1\)。整条线段上 A、W、非负 w 与 h/y/π 锚值固定；上式 D/H/S 使用共同参数与共同步，因而是所有 x,i 的统一界。若采用逐上下文更紧的 D/H/S，必须分别乘 w 后求和，不能用未声明的平均替换。它是沿实际方向的 Taylor 余项界；D含步长，H含步长平方。它包含新 hidden 非线性和交叉项，不能以旧输出-bias-only L 替代。u=0 时退回旧 \(1600\bar w(A_1^2/64+A_1/16)\|d\|_\infty^2\) 的保守形式，\(A_1=\sum|A_j|\)。

该界只用于明确定义的成本参考 (9)。其系数可以从已固定 A/W 和未来实际步精确算出，当前不计算任何新数值；root/quality/pixel 的曲率/非光滑误差另有来源，不能拿 (11) 一概替代。

## 5. 必须保留的成对 bridge

对于 E96，上游实际 q+ 权重 w 固定。令两端 actor2 的 binary64 返回概率精确归一后为 \(p^\pm_{xi}\)，与 q+ counts/Q 区分。成本实际变化减参考变化可分为节点量化差与
\[
 \frac{3200}{512}\sum_{xi}w_{xi}
       \{(p^+_{xi}-\Pi_{xi}(d,u))-(p^-_{xi}-\pi_{xi})\}. \tag{12}
\]
每端两行动 q+ 的 TV 误差至多3/(2Q)，所以两端量化贡献绝对值至多 \(9600\bar w/Q\)。其余可由实际成对残差界控制，粗界为
\[
 \frac{3200}{512}\sum_{xi}w_{xi}
 (|p^+_{xi}-\Pi_{xi}(d,u)|+|p^-_{xi}-\pi_{xi}|).
\]
基线 anchor 已保存不代表候选项已知。若以后评价 Π，要用包含区间而非把普通浮点评估当作严格界；当前不执行该评估。新 hidden 捕获与 row-wise 内核差、sigmoid/actor F64 的差异都属于这一桥，不能由 source 同形状假定为0。

root、quality、pixel 的新三行也要独立考虑：参考内 probability 是全叶 mass 的浮点归一化；实际端点每节点先 normalize/编译整数 q+，并用实际 row-wise scorer 得到 reward。root 还按全部512上下文先混合 exp moment 再取 CE。总行误差、实际舍入字值、成对值差和曲率须分列。旧 g 只是保留的参考字值，不是 q+ 梯度；不能因新 b 有良好投影就取消实际五门。

E96 不改变 p0/pt 及其 confidence 排序，因此旧 feature0/1 和 feature2 的 p0-confidence 不新增排序切换；image_i→actor2 与 pit 的连续图仍有其实际浮点/量化误差。E80 则还要处理排序并列/切换，不能直接继承这里的平滑延拓。

## 6. 最小接线输出与有限工作范围

诊断最少返回每 seed：原21角色与两块的完整有序字值/pins；三种 reference moments 的全部512值；每行旧64与新32导数；旧64聚合回核结果；I分支 hidden 来源和全部512×10×32字；旧 costs/anchors 的完整 pin 与归一方式；四个 b、旧 λ、wλ/L1、精确代数残差；每个失败/未完成项和实际 work。不得只保存一个“可扩块”布尔值。

每 seed 的预期结构工作为512个 reference forward 图、1536次 reverse API；三 seed 是1536图/4608次新 reverse。每图原注册 forward MAC646432，故机械总量每 seed为330,973,184，三seed992,919,552；新增反向 MAC仍未知，须记录真实时间/内存，不套 forward 比例。新 I-hidden 共491,520个字，新增32维 reverse输出147,456个字；保存旧64输出供精确回核另计。成本 (10) 的有理乘加/GCD工作不属于 forward MAC，需要独立有限预算。

这些是由既有图形状推导的计划计数，不是实际测量；最终 wall/RAM/输出/有理位长与操作上限须由下一小源码静态计数后冻结，不在本包凭空宣称现有资源门已覆盖。新增 hidden 捕获本身不增加 model forward 调用，但其复制和保存成本必须计入。

诊断期间不得调用 RootAggregate.finish 的旧方向形成、任何 LP、旧八槽形成、候选端点或训练优化器。四 b 的来源/旧切片无法核一致则停在不完整诊断。若仅某保存 λ 的残差非零，下一步仍需受约束可实现方向和实际五门；不以该上界替代接受。若实际选定 E96，再在独立源中接96维 schema/字值形成并保留 first-feasible、十路径 witness、全512行、完整证据关闭、模型/observer恢复和真实外层终态。
