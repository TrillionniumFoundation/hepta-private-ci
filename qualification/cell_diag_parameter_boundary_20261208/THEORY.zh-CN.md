# 跨参数更新的状态与导数边界：数学合同与冻结方法

这是一次有界研究的冻结方法。实际源码固定为经独立数值修复验证的 Model 文件，精确 SHA 见 PLAN。所有初始参数与输入在首次 Model import/构造前保存；新参数由唯一声明的实际更新产生后保存，随后才供边界消费。完整源清单在导入前核验。此前 #8211/#8217 的源和原件保持不变。

## 要否证的具体命题

“参数从 θ⁻ 变成 θ⁺ 后，保留 h 和旧 E 并继续原递推，仍得到新固定 θ⁺ 的完整历史梯度。”
一般不成立。需要分别定义目标，不能把不同语义混在一个 reset 标志里：

| 模式 | 边界状态 | 边界导数 | 对应目标 |
| --- | --- | --- | --- |
| 新参数完整历史重放 | 从参数独立的 h₀，用 θ⁺ 重算全部固定输入 | 从 E₀=0 重算 | 反事实地用同一 θ⁺ 解释全部历史的 full gradient |
| 保留旧状态，显式 stop-gradient | 保留 θ⁻ 实际产生的 h_b 原字节 | 对当前 θ⁺ 的 E_b=0 | 条件目标 L(θ⁺; stopgrad(h_b), suffix) |
| 只换读出且编码器字节不变 | 保留旧 h_b | 保留旧 E_b | 同一固定历史、同一编码器、新读出下的 full gradient |
| 不声明边界而沿用旧 E | 保留旧 h_b | 继续旧 E_b | 编码器变化后通常既非上述完整目标，也非条件目标的梯度；只作负对照 |

若要对初始参数或改进器求元梯度，必须进一步对真实更新算子、optimizer state、旧轨迹求导；本方案不提供该第三类跨更新元梯度。这里的 θ⁺ 是本地求导的独立变量，而非默认穿透 SGD/Adam 的输出。

## 一个真实 diag kernel 的解析反例

取 batch=1、D=H=A=1、K=2，实际更新为 h' = αh+(1−α)tanh(xw+b)，h₀=0。
固定 α=1/2（decay=0）、b=0、x₁=x₂=1。旧 w⁻=ln(3)/2，使 tanh(w⁻)=1/2。
一步后 h₁=1/4，旧 E_w=∂h₁/∂w⁻=3/8。边界把 w 改成 w⁺=0。

- 沿用历史状态时 h₂=1/8；旧 E 直接续接给 E_stale=(1/2)(3/8)+1/2=11/16。
- 将 h₁ 当固定输入的正确条件导数是 E_detach=1/2。
- 新参数完整两步重放给 h₂_replay=0、E_replay=3/4。

使用真实原 Model 的读出结构：Wh=(1,0)ᵀ、bh=0、Wy=(1,−1)、by=(0,0)、action=0、标签只允许 class0。
令 q=tanh(h)，logits=(q,−q)，L=log(1+exp(−2q))。
教学向量为 λ(h)=−2 sigmoid(−2tanh(h))·(1−tanh²(h))。
因此 stale 梯度为 (11/16)λ(1/8)，条件梯度为 (1/2)λ(1/8)，完整重放梯度为 −3/4。
由于 −1<λ(1/8)<0，三者严格不同；不依靠某个随机 seed 或弱基线。
保留 h 的 class0 损失小于从零重置的 log2，仅说明该人为构造中的历史信号仍可读；不把这当任务分布上的持续学习收益。

## 一个可独立核对的误差恒等式

对相同的保留状态路径、相同固定 θ⁺、相同后缀，stale 与 detached 的即时导数 B 完全相同。
故对 encoder 参数 p 所属坐标 j(p)，s 步后：
E_stale[p]−E_detach[p] = (α⁺_j)^s E_old[p]。
对应 loss 偏差为 Σ_rows λ_row,j (α⁺_j)^s E_old[row,p]；四组 head 的直接梯度在这两个相同状态路径上相同。
这提供独立于“实现和自己比”的解析诊断。它不比较不同状态路径的全历史 replay。
只有额外得到 α≤ρ<1，才能说该项按 ρ^s 衰减；实际浮点 α 可以饱和为1，不能无条件声称会消失。

## 最小可测接口

新增明确的研究边界描述；#8217 原件不变，仅研究副本的 SOURCE_SHA 字面量适配新的固定 Model 文件：
- 固定 old/new 全参数身份、source/layout、旧联合 h/e 快照、stream/row IDs、全局 cutoff、目标语义和边界模式。
- ReplayFromIndependentStart 必须给出完整固定历史、独立初态及其外部已固定摘要；记录重放后的新 h/e，不伪装为保留了旧 h。
- CarryStateStopGradient 保留旧 h 原字节，产生新参数版本的 E=0；记录它是外部固定的初态条件和被截断的前缀。
- RebindReadoutOnly 逐字比较实际 encoder 参数、递推源码、config/layout；相同则 h/E 仍对应同一 encoder，对新的 head 教学向量及直接项仍成立。仅有“当前梯度为0”不足以通过：旧 Adam momentum 也可能改变 encoder。
- 相同维度只保证这次数学计算有定义，不证明历史表示对新模型在语义上仍有用。
- 新段有独立 segment/boundary identity 与 global offset，局部序号0不能抹去历史 cutoff。
- 本轮只允许相同维度/layout；不设计跨表示空间的隐状态搬运。
- 旧 pending ticket 仍属于旧 checkpoint/head/目标。若继续教学，必须保留相应旧冻结模型；不能拿新模型冒充旧版本。本接口只接受 running origin，pending/taught 必须在旧版本处理；它不修改或删除旧 ticket，也不引入多版本调度器。
- 产物仍为 raw proposal，不更新第二次参数、不签发 EVAL、不宣称可信 custody/全局 exactly-once。

## 冻结的三个案例与对照

1. 上述解析 w⁻→w⁺ 切换：三个状态/梯度目标分开，验证严格反例和偏差恒等式。
2. 真实 readout-only fit 正控：历史 h 非零，初始 Wh 的 hidden 行为0，Wy=(1,−1)，Adam m/v 全为0。对固定 class0 调用真实 fit_step 一次。该步实际 encoder 参数必须逐字不变，而 head 确实变化；此时 RebindReadoutOnly 与新参数完整 replay 的 h/E 必须逐字相同，梯度须等于原 full BPTT。Stop-gradient 仍是刻意截断目标，不要求与 full gradient 相同。
3. 真实完整 fit：初始 Wh hidden 行为1，对固定单步 class1 调用原 Adam 路径一次。实际 encoder 与 head 都必须变化；保存全部新 params/m/v/step，再分别建立 replay/detached 新段，readout-only 则前置拒绝。此例验证真实更新边界，不能冒称训练效果评估。

两次真实 fit 均为 lr=0.003、clip=5，prefix/suffix各1步，末端目标均class0。正控不能靠旧momentum“碰巧没有影响”的假设，因此保存并检查真实训练前后数组。新版本 identity 来自该实际已发生的更新，先落盘固定，再供边界消费；不伪装成事前已知更新产物。

全部保持 batch=1、10个参数，prefix/suffix 各1步。没有 sweeps、挑 seed 或重训。
Full replay 的参考是实际原 Model.loss_and_grads。
原 Model.forward 不接受外部初态，因此不把 detached 路径冒称直接调用了原 full-BPTT API；其 oracle 是固定旧 h 下的真实 _step/_head/loss 组合、解析链式法则与独立中心差分。
每个目标的有限差分明确冻结其起点语义：full replay 每次从 h₀ 重算全历史；detached 每次使用同一个 h_b 字节，绝不随扰动重新生成旧状态。
对 replay/detached 的10个全参数均用预先固定的3档差分，逐档全部坐标过门；不在结果后选步长。stale 仅作负对照，不赋予假的 oracle 身份。

固定预算：3 cases、2次实际 fit_step、360次新的FD目标求值（3×2目标×10坐标×3档×2符号）、564次真实 _step、375次真实 _head/原loss、185次forward、5次loss_and_grads、6次Model构造和195次initial_state；一个 Colab CPU campaign。
解析/梯度 atol=5e−12、rtol=5e−11，FD atol=5e−7、rtol=2e−5；三档扰动为(1e−4,1e−5,1e−6)×max(1,|θ_p|)。上述计数已由独立只读review逐条核准；执行器仍观察实际code-object调用/返回并与冻结预算比较。
9个拒绝检查覆盖旧origin承诺、新版本、缺少模式、缺少/替换历史、与origin不一致的完整history prefix、两例encoder变化的readout重绑及旧pending ticket。每项须精确错误码、旧状态/参数不变、真实源方法调用数不增加。没有重复旧17项生命周期campaign。

## 成本与停止条件

Full replay 需要可取回的完整历史输入及 O(T·batch·P_encoder) 导数工作；压缩 e 的状态量仍为 O(batch·P_encoder)，另外有真实输入存储/读取成本。
Detached 只复制/绑定旧 h 并清零新参数 trace，保留历史数值记忆，但放弃前缀对新目标的梯度责任；不能把这种低成本说成与 full replay 等价。
所有身份哈希、完整参数序列化、日志与新边界记录也计入成本。
任一预定 oracle、语义身份、计数或负对照不符即保留失败，不改案例或放宽阈值凑通过。
有限正确性通过后停止扩测；是否有用须另设不泄漏的持续任务与预算匹配实验。本模块只先证明数学对象和版本边界。

## 已记录历史的条件

“同一固定历史”是重要前提：原 Model 的 head 不回写 _step，故只换 head 不改变对已记录输入的编码。它不意味着新策略曾会产生同一组外部行动或观察；本研究不求环境/策略反事实梯度。
本轮旧 origin 是从参数独立零初态生成的一个普通 trace；只验证一次cutover，不实现链式边界、多版本调度器或新wrapper的冷恢复。
错误前置检查、完整参数哈希和快照带来额外成本；所需 source.initial_state 调用含构造新研究对象时的零态模板分配，不能据方法计数宣称最优实现。
全量 before/after 数组、stale负对照、原BPTT、每个FD正负求值及每档向量都在过门断言前落盘，失败保留而不重选控制参数。
