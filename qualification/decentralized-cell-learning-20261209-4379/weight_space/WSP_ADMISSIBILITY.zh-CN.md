# Hepta 无 BP 权重写入的可解性、容量与实际成本

核验日期：2026-12-09（America/New_York）。本分项绑定 Hepta main `7b19b2269f57776d464d0f5364dd601a2765ba2b`。本次 GitHub 原始读取确认 `hcsn_shadow_readout.rs` blob 为 `a7baf65fc51e0bf8e1920d0521c825bc3541e1a0`；该入口对固定七特征读出进行身份和推理检查，明确把 feature 生成、采用和 dispatch 留给外层。不能由它推出全参数在线训练已经实现。

## 1. 当前可完成的实质工作

本分项新增一个可运行的解析更新前置门：在花费模型推理、梯度或编辑搜索成本前，先判断“写入新残差，同时严格保持现有保护 keys”的约束是否可解。可解则返回最小 Frobenius 范数更新；不可解则返回可以通过直接乘法核查的矛盾向量。它同时报告保护秩、联合秩和每个输出剩余的自由维数。

Python 是任意精度有理数参考；Rust 是无第三方依赖、checked i128 有理数候选。Rust 对超过数值范围返回 `NumericalRange`，与确实不可解的 `Incompatible` 分开。两者都不调用模型、不进行 BP、不采用模型、不结算奖励。这个小门可以接入未来 WSP proposal 的前置检查；尚未接入 `hepta-neuron` 的生产更新或任何支付路径。

初版 12 个解析控制及最终版 13 个解析控制、冻结的 153 个构造案例已在 Python 中运行通过。153 案例输入 SHA256 为 `41df75ec9e658c350834cf85c5196b34e9f67f8d7be49477faf346cdc853467b`。随后已在实际 Linux desktop 运行 Rust 1.95.0：8/8 原生测试、153/153 跨语言控制通过，输入 freeze 与参考完全一致，模型与 backward 调用均为 0。运行任务 `1a25da89c58-e37d-24c03`，远端工作目录 `/home/qian-qi/HeptaRuntimeTasks/hepta-decentralized-437907/native-edit-v1`；原始日志、结果及源码 hashes 由本轮 root 回收。跨语言资格脚本 wall 为 0.490758 秒，该时间含小进程调用，不是训练性能比较。构造案例数量不是独立用户或真实模型任务数量。

原生首次通过的 Python oracle SHA256 为 `ec1249ca4cc4ed466ce66e5d4ae51b4264bd9f32539ca806864a6e303957a9ff`，原件保存在 `native_v1_snapshot/`。v2 加强了结果形状检查，但独立审阅继续发现三个 malformed input 误接受：第二 key 多出坐标、空 guard row 导致空 lhs、零 output 的空真值。v3 已完整校验输入矩阵、非空维度与精确标量，并加入原反例和浮点输入控制。最终 oracle SHA256 为 `8cf30f796dab1ba46551b019ad3156f85b44ac69933774336243ed2a9d28c940`；解析求解、153 案例、Rust 与 runner 均未改变。v1/v2 原件全部保留。当前 v3 的 Python 已通过 13+153 控制，独立 Chain 审阅者也重新运行并确认三个原反例全部拒绝、13 项测试和 153 案例均通过（`WEIGHT_REVIEW_V3.json`），随后 h 恢复，任务 `1a25dcd8fb4-10ced-133` 在同一 Linux desktop 使用原二进制 `55497a89313afe98ea2d32441589935b34f8e07a228cc1e17dde480f5a0caf2d` 完成最终 v3 的 13 项 Python 测试和 153/153 跨语言核对，exit 0；原二进制、旧 oracle 和新 oracle 均执行前后复验未变，无重编译、模型或 backward 调用。完整原始 `REPEAT_RESULT.json` 与 `native_controls_v3.json` 已逐字节回收并核对摘要，分别为 `d09743dde8fd70e8208350dd88de98c7015f8d552f8aa473009d7b2a031d0fdc` 和 `146222f5210aebfc07bc40cee888d0ea159860c06789ec5310a5feb6385e6614`，存于 `native_v3_snapshot/`。首次实际原生结果仍准确绑定 v1；v3 的新执行单独记录，不改写历史。详见 `SOURCE_CHANGE_NOTE.json`。

## 2. 精确可解性与最小范数定理

冻结特征映射及其坐标约定。采用行 key 矩阵：

\[
G\in\mathbb R^{g\times d},\quad
K\in\mathbb R^{k\times d},\quad
R\in\mathbb R^{k\times m}.
\]

读出更新 \(\Delta\in\mathbb R^{m\times d}\) 应满足

\[
G\Delta^\top=0,\qquad K\Delta^\top=R.
\]

定义 \(A=[G;K]\)、\(B=[0;R]\)，则可解的充要条件为

\[
\ker A^\top\subseteq\ker B^\top.
\]

即任何 keys 之间的线性依赖，也必须被要求的输出残差满足。否则存在 \(c\) 使 \(c^\top A=0\) 而 \(c^\top B\ne0\)。假设存在更新便有 \(c^\top B=c^\top A\Delta^\top=0\)，矛盾。这是具体不可解的见证，不需要迭代优化或数值阈值。

当系统可解，选出与全部约束等价的独立行 \(A_I\)、对应右端 \(B_I\)。唯一最小范数解为

\[
\Delta_*^\top=A_I^\top(A_IA_I^\top)^{-1}B_I.
\]

证明：该表达满足约束，且每个输出列处在 \(A\) 的行空间。任意其他可解更新可写成 \(\Delta_*^\top+Z\)，其中 \(AZ=0\)。两项正交，因此

\[
\|\Delta_*+Z^\top\|_F^2=\|\Delta_*\|_F^2+\|Z\|_F^2.
\]

全部更新的自由维数为 \(m(d-\operatorname{rank}A)\)。无新约束时保护空间允许每个输出 \(d-\operatorname{rank}G\) 个自由方向。本公式不是可学习语义事实数量；兼容的多个事实可以共享一个方向，而新旧约束也可能在第一个事实处便冲突。

代码使用有理行消元保留变换矩阵。它返回等价独立约束的 Gram 解，避免将浮点 SVD 阈值误说成精确秩。Rust 有理数范围是本实现的限制；真实 FP32 或 FP64 模型需要独立的舍入和部署验证。

## 3. 极小夹角会把参数变化放大

令 \(P\) 为投影到保护行空间正交补的投影算子。只有一个新 key \(k\)，残差为列向量 \(r\) 时，若 \(Pk\ne0\)，最小范数解为

\[
\Delta_*=\frac{r(Pk)^\top}{\|Pk\|^2},\qquad
\|\Delta_*\|_F=\frac{\|r\|}{\|Pk\|}.
\]

若 \(Pk=0\) 且 \(r\ne0\)，不可解。若投影很小，精确可解仍可能要求极大参数。控制案例使用保护 key \((1,0)\)，新 key \((1,10^{-18})\)，目标残差 1，唯一更新为 \((0,10^{18})\)。不能因为浮点矩阵库把该方向裁成零，就把“实际精度不足”与“数学矛盾”混为一类。

这直接给 WSP 一个执行选择规则：真正矛盾转交结构扩展、另选可训练模块或允许经验证的近似保护；精确可解但放大严重则需要数值预算、完整模型效用与保留验证；数据不足仍返回未判定。不能把 `NumericalRange` 转成可解或不可解的肯定结论。

## 4. 局部保护为何不等于通用保留

对任何新 key \(x\)，有

\[
\|\Delta_*x\|\le\|\Delta_*\|_{op}\,\|Px\|.
\]

因此保护 keys 上严格为零，不能限制离其张成空间很远的输入。如果另有经过证明的全域特征 Lipschitz 常数 \(L_\phi\)，且新输入到某个 guard 输入距离至多 \(\epsilon\)，才可得 \(\|\Delta\phi(x)\|\le\|\Delta\|_{op}L_\phi\epsilon\)。有限样本不能自己生成这样的全域常数。

一个三特征反例为 \(\phi(x)=(1,x,x^2)\)。保留 \(x=-1,1\)，在 \(x=0\) 写入残差 1，得到更新 \((1,0,-1)\)。两个 guard 完全不变，但 \(x=10\) 输出改变 -99。这个精确反例已成为控制；无需用大模型试验才能知道有限点保护不是全域保护。

若每次新增独立保护方向，保护秩单调增加，最终 \(\operatorname{rank}G=d\) 时只有零更新能严格保护所有已列 keys。长期训练因此需要表示扩展、可容忍的近似保留、模块分化或重新联合优化。增加语义重复的进程不会创造新功能方向。

## 5. 重复特征会改变参数范数

约束 \([1,0]\delta=1\) 的最小范数是 1；把第一坐标复制成 \([1,1,0]\)，可用 \(\delta=(1/2,1/2,0)\)，范数平方变成 1/2，但两列对应同一个函数，总系数仍为 1，功能秩没有增加。

所以 Frobenius 范数只能在固定 encoder、坐标、尺度和参数化内比较。不能把坐标复制导致的范数缩小奖励成新能力。Rust 控制明确保留这个反例。输入 row 重复和重排序则不应改变本次最小范数解；对应测试也保留。

## 6. 2026 年正式论文与源码核查

以下均由正式会议页面或作者官方源码核验。论文数值只按其原实验范围解释，不移植为 Hepta 实测。

| 工作 | 经过核验的技术含义 | 对 Hepta 的具体决定 |
|---|---|---|
| [Fed3R, ICML 2024](https://proceedings.mlr.press/v235/fani-24a.html) | 冻结预训练特征的联邦递归 ridge 读出；客户端顺序不改变其共同目标解 | 使用版本一致的充分统计量；不要平均各客户端局部最优权重来冒充全局最优解 |
| [MobiEdit, ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/2b35d186908df6fa14a51ba1cae9dc4e-Abstract-Conference.html) | 在特定手机、3B 模型和知识编辑上用量化前向梯度估计、缓存和提前停止替换 BP | 有真实无 BP 编辑路线；部署硬件、精度与重复前向成本必须一起测 |
| [Fine-tuning Done Right, ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/74b8ccb5ad21871fd436867df19c35ac-Abstract-Conference.html) | 恢复 epoch/minibatch 与合理局部层选择可显著强化微调基线 | 必须比较合理局部 BP，不能只选择逐事实过拟合的弱基线 |
| [StableEdit, ICML 2026](https://proceedings.mlr.press/v306/ma26f.html) | lifelong normalization、whitening 与 ridge 控制长期更新稳定性 | 它不是完全无 BP：官方 `editor/stableedit.py` 计算 value gradients，明确执行 `.backward()` |
| [Forward Replay, ICML 2026](https://proceedings.mlr.press/v306/liu26ax.html) | 在第一编辑层优化目标，再向前传播到后续层，取得相容层目标 | 官方 README 明确第一层目标仍经 BP；最后写入有解析式不等于整条链无 BP |
| [Weight Updates as Activation Shifts, ICML 2026](https://proceedings.mlr.press/v306/adila26a.html) | 在给定条件下一阶等价，并将 activation 与 weight 的联合适配作为方法 | 一阶关系不能冒充全非线性网络的精确全局等价 |
| [Revisiting Parameter-Based Knowledge Editing, ICML 2026](https://proceedings.mlr.press/v306/ren26p.html) | 所测编辑方法有一般能力损害，检索基线在该评估中更强 | 编辑成功、重述泛化、旧能力保留、检索成本必须分别报告 |

StableEdit 源码固定到 [be5769232cf5ba160d8f011dfb9a6d0b5a2a6470](https://github.com/MINE-USTC/StableEdit/blob/be5769232cf5ba160d8f011dfb9a6d0b5a2a6470/editor/stableedit.py)，文件 blob `921747983117e76ad0bebc30c4848e22bb97ec54`。它第 115 行调用 `torch.linalg.solve`，第 180 行调用交叉熵 `.backward()`。Forward Replay 的[官方实现说明](https://github.com/jugechengzi/FE)也区分第一层 BP 与后续 forward。此处没有复现这些大型模型的论文实验。

## 7. 同信息、同质量的时间比较

在已有特征的平方损失子问题上，解析解相对迭代有明确机会，但总成本仍为

\[
T_{\rm total}=T_{\rm data}+T_{\rm features}+T_{\rm target}+T_{\rm fit}+T_{\rm validation}
+T_{\rm comm}+T_{\rm deploy}+T_{\rm failed\ proposals}.
\]

对冻结 \(n\times d\) features，稠密 ridge 的统计构造约 \(O(nd^2+ndm)\)，求解约 \(O(d^3+d^2m)\)；一个标准全批梯度步约 \(O(ndm+dm)\)；已缓存二阶统计量时可改为约 \(O(d^2m)\)，其中实现影响常数。大 d、少样本时宜使用对偶或低秩方法；有缓存统计量时增量求解有另一成本范围。解析解没有对所有 n、d、m、精度的统一速度优势。

合适的冻结实验是：所有方法共用同一 source/parent、features、目标、随机种子、保留集合和完整验证集合；明确比较同一平方损失或同一真实模型目标。将解析读出、迭代读出、合理局部 BP、零阶编辑以及检索分别列为适用方法。公开失败成本与停止规则，不能提前看最终留出后调候选，也不能把一个方法准备失败算成另一个科学获胜。

本次 153 项数值门只有 0 模型调用，不是上述性能实验。它提供的是可以省去不可能候选的前置约束判断，以及如何区分表示容量、数值范围和实际学习收益的实现基础。

## 8. 集成边界与剩余工作

建议生产 proposal 绑定 parent、encoder、坐标、keys、目标和保护范围的实际字节；先检查可解性与成本预算，再生成候选，在真实原生推理路径验证输出、旧能力及多 Cell 联合效用，最后以原子 compare-and-swap 更新 parent，并保留回滚点。计算成功和有效收益要用不同结果类型表达。

当前新增门尚不认证数据真实性、不保证跨用户泛化、不执行原生浮点模型、不建立恶意节点共识。Rust 的 32 特征/96 条约束/16 输出与 i128 中间范围只适合小型解析子问题；它没有资格直接处理整个 144 维或大模型参数矩阵。需要更大维度时，用任意精度参考或经过残差与误差界验证的数值实现，并保留数值失败的明确状态。
