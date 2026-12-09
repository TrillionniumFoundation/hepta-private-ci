# 真实神经整树梯度候选：独立科学接口审查

审查者：`/root/ndu_theory`。日期：2026-12-09。状态：候选封存前的只读源码审查；本审查没有生成神经路径、没有调用 autograd、没有更新参数。文件位于候选源目录之外，不改变其 seal。

## 结论与范围

在以下五份源码的科学接口中，未发现阻止候选按原协议封存并进行资格执行的数学或接线错误。这个结论针对有限树目标 `J_(8,4,4)` 的已声明混合梯度身份及资格程序；不等于证明所有实际浮点路径都有定义、不等于已经观察到无偏性、不等于 population NDU 梯度或训练收益。

| 文件 | SHA-256 |
|---|---|
| `live_tree.py` | `b236f21ad5a0d1fbd2a107067b6d487532d666319c238af18f0c81248a2db9ea` |
| `objective.py` | `a6cf0aeb1b5db89ec991644c990312e6810ff9f51a8c5a2fa3b6391717cfa212` |
| `gradients.py` | `d8d39821909773d5fed4555bd35e343ca20f3db54db11c06b38458f0a70efea0` |
| `qualify.py` | `3d0c1d4f85d367d123e31a3b3c3f91f3123e0f04768dc5231e5398bc7c1edf44` |
| `PROTOCOL.json` | `518f7e7be3660a2aa5af47b4ae218dd299dce6cace151869b0c98dff1592a846` |

辅助读取 `plan.py` 仅用于核对上述五文件调用的地址、seed 和唯一因子定义；没有重做已封 `theory/` 和 `eb/` 的通用证明。所有结论仍以这些已冻结理论的前提为前提。

## 1. 实际状态与唯一随机因子

`live_copy` 对完整状态张量使用 `clone()`，递归保留字典、列表、元组及元数据；没有在状态复制中执行 detach。每条边从完整父状态复制后进行一次原始 shared 转移；前后状态哈希检查用来检测祖先被子分支修改。保存用于审计的 detached 张量不取代仍处于图中的实际状态。

一棵 `8×4×4` 树有 `8+32+128=168` 条真实 core 边。每条边只登记一次该边的 `kernel_log_mass.sum()`，而非把累积前缀分数逐叶复制。每个末端再登记一个原始 raw-media 聚合分数及一个 sampled-text 聚合分数。因此每树共有 `168+128+128=424` 个唯一聚合因子。这里的 424 不是所有神经元随机坐标的数量。

原 core 所用的事件 H 分数与条件存活 V 的 implicit transport 保持原接口语义；程序没有对独立 base Gaussian 再添加一份分数。终端 Gaussian raw 样本在分数评价中固定，live conditional means 仍通过完整父状态图接回参数。原始全文本分数减去媒体 Gaussian 分数，获得仅文本的分数项。固定 shared/STOP 计划没有 actor 分数。

## 2. 整个 subtree baseline 的信息集

对每个边地址，baseline 把受该边创新影响的整个 subtree 置换成该深度已注册 inverse-value 包络的固定中点，然后重算完整根值。被替换 subtree 中的叶子没有进入该 baseline；祖先和其他子树可以进入。这足以排除本次 core H、其自身用于审计的 Gaussian endpoint 及全部后代创新。

baseline 只作为 detached score 系数，不对它求路径导数。raw 配置的 baseline 全为零；centered 配置对三种因子均使用合法 subtree baseline；Gaussian CV 配置仅给 core-H 和 text 保留该 baseline，而媒体 baseline 为零。三种配置不需要相同 baseline。

## 3. 非线性的全树 Gaussian control variate

proxy 用每个实际已采样的文本、同一份完整 raw Gaussian 媒体、固定 full conditional Q，先计算每个叶子的 `sum_Q q/(1+k_smooth)`，再应用与原目标完全相同的多层 harmonic 递推。它没有把 `E[1/(1+k)]` 换成 `1/(1+E[k])`，也没有在外层非线性递推之前对 sampled text 做不相容的积分。

`raw+(mean-mean.detach())` 与固定 raw 的前向值逐位相同，提供正确的条件 Gaussian 均值 transport。整个固定 proxy 与 transported proxy 都明确计算并核对相同前向值。媒体项采用 `(F-C) score_G + D_transport C - D_fixed C`，core-H/text 仍采用真实 F 及其合法 baseline。这样没有用旧四粒子 terminal-risk 影响系数替代全树根值的系数。

当前 proxy 使用 sampled text 的字面值，未直接依赖文本 logits；Gaussian transport也不会直接经过文本 logits。因此每个终端文本头的直接偏导应为 `(F-B)(one_hot-prob)`，centered 与 CV 在这些直接偏导上应相同。`gradients.py` 明确把 256 个原始文本 logits 张量一并放入真实 autograd 请求，并检查全部 10,240 个坐标及这项等式。此项门可以检测此处的实际遗漏或多加文本项；它不构成全部模型导数的解析证明。

## 4. 目标读取、人口隔离与统计用途

每棵新树的 128 个完整原生输出全部交付后，才调用 full-target 读取。原 guard 接收到 `(i,0,0), i=0,1,2,3` 四条不同首层分支上的完整路径；在固定输入和确定根状态下，这四条路径使用不同创新。完整 Q 随后的叶值积分不依赖为了 guard 生成的有限 target draws。目标不会进入编码器、树形、分支数量或生成策略。

3 棵旧 seed 的整树 live-parity 用途与 24 棵新 seed 的梯度用途分开。只有角色为 `GRADIENT` 的新树进入 `forests`；最终再次要求其 case ID 列表与注册的新人口逐项相等。每个 mask 的 8 棵新树提供 64 个同输入、同根状态的首层 subtree 给已封 EB reader；旧 parity 树和旧观测树不进入该证书。

统计量的两种单位保持分开：梯度比较仍是每个 mask 的 8 个完整 `J_(8,4,4)` 梯度向量，三种估计器配对；EB 读取的是 64 个独立首层 subtree，以深层偏差修正测量 population 值。重新使用新观测计算值证书，不把梯度目标改成 `J_(64,4,4)`。

每个输入单次 EB 水平为 `1/60`，三个输入总 family alpha 为 `1/20`。随机数地址唯一、相同 root hash 和诚实程序记录只能支持调用契约，不能数学认证 PRNG 独立性或所有真实转移有定义；协议已明确保留这些假设。

## 5. 计数、失败与不可扩大之处

27 棵树应产生 3,456 个完整输出、4,536 次 core 转移、13,824 个媒体文件、27 次编码、72 个完整 55 参数块梯度向量，以及 0 次 clipping/optimizer update。程序对每类操作同时核对 attempt 与 returned；失败保留前缀、实际计数及异常，不自动换 seed、重采样或把部分人口宣称为完整资格。

每棵树真实 native 根值与有理向外区间的 `1e-12` 比较门只证明当前观察到的 primal 数值符合该容差。它没有给出全域浮点梯度误差界。`J_(8,4,4)` 的理想混合分布梯度、确定有限程序输出的数值偏导和 population 递归 NDU 的梯度是不同对象；协议已分别限制声明。

同样，8 个 paired gradients 的样本方差只能描述本次固定输入的有限重复；它们不能证明总体无偏性、训练一定获益、未知输入泛化或连续神经策略的全局最优性。资格执行通过后，可据真实回执更新这些有限结论，不能提前把执行结果写成已经成立。

## 审查状态

只读科学审查通过，未修改候选源。可在完成父 agent 的登记及完整 source seal 后按原固定人口执行。若上述任一 SHA 变化，本记录仅覆盖此处列出的版本，后续需要按实际变更补记。
