# HCSN 新颖性定位与必要基线

核验截止：用户时区 2026-12-13。本文是定向原始文献核查，不是穷尽检索或优先权证明。
检索覆盖 neuron/spiking 与 structural credit、default boundary、Black–Scholes、
call/put activation、He–Xiong/Rollover Risk 的交叉组合，并追查原文相关章节。
“已见先例”依据下面的原始来源；“尚未找到”仅描述本次检索范围。

## 1. 可以保留的候选贡献

本次未找到完整展示以下组合的原始论文：He–Xiong rollover 约束决定内生自由边界，
由它驱动双通道神经状态更新，再以边界／安全裕度进行层间通信和端到端序列学习。
这使该具体组合值得研究，但不能写成整个文献中不存在同类工作。

候选贡献应落在具体方程、适定性、边界梯度、状态通信和可复现任务结果上。
“金融类比”“期权解析函数作激活”“稳定／不稳定双边界”“连续时间闭式更新”
以及“脉冲网络可用精确梯度”分别都有先例，不能单独支撑宽泛首创声明。

## 2. 三组直接影响新颖性表述的先例

### 2.1 结构违约与 integrate-and-fire 的共同数学方法

**已发表期刊论文：** Alexander Lipton，2020，*Old Problems, Classical Methods, New Solutions*，
International Journal of Theoretical and Applied Finance，DOI 10.1142/S0219024920500247。
[作者保留的期刊 PDF][lipton]；另有 [arXiv 记录][lipton-arxiv]。

原文 §2、§3 与 §7 使用共同方法：扩展热势方法把时变边界的抛物 PDE 转为 Volterra 积分方程；
§3 处理结构违约边界，§7 处理 integrate-and-fire 的放电通量和复位再注入。
§7.1 式 (109) 的放电率由吸收边界概率通量给出；§7.2 给出稳态匹配和归一化关系。
这是金融违约／首次穿越与神经元问题的直接数学联系，不能声称此前从未联系过两者。
该文展示的是统一求解方法，不是本文待研究的 He–Xiong 双通道循环网络。

### 2.2 兴奋与抑制的稳定／不稳定潜在边界

**已发表期刊论文：** Podlaski & Machens，Neural Computation 36(5):803–857，2024，
DOI 10.1162/neco_a_01658；[期刊 PDF][latent-pdf]、[作者预印本][latent]、[作者代码][latent-code]。
预印本首发 2023-07-18；本文使用期刊正文及作者预印本交叉核验。

§2 将阈值写成低维输入—输出空间的边界；抑制群体形成稳定边界，
兴奋群体形成不稳定边界，二者交互产生抑制稳定的低秩计算。
§4 特别讨论有限突触速度、边界变软及与率网络潜在动力学的对应。
因此“恢复／再生两种力量通过边界交互计算”已有近邻；此处未使用信用风险价格函数。
论文主要研究小网络，其结果也不能自动转成大规模 encoder 的性能证据。

### 2.3 期权函数基元与显式神经激活解释必须分开

**会议摘要：** Kratsios 在 2025 CMS Winter Meeting 的
[*A Neural Black–Scholes Formula* 作者摘要][cms] 明确称使用 BS put 价格作激活函数。
这是一页报告摘要，不应把其中的速度、最优逼近率或全部理论主张当作已审查完整论文。

**预印本 SANOS：** [arXiv:2601.11209v4][sanos]，首发 2026-01-16，v4 为 2026-05-22；
[原始 PDF][sanos-pdf]。正文 §1 式 (1)–(2) 与 §3–§4 构造 BS call 函数的加权组合，
并利用固定基函数下对系数的线性结构，通过线性规划校准价格曲面。
这里采用的是“期权解析函数作为构造基元”的事实；
不把 SANOS 本身写成显式训练通用神经元、脉冲网络或多模态表征的论文。

**预印本 AFNO：** [arXiv:2611.12899v1 正文][afno]、[原始 PDF][afno-pdf]，2026 年公开。
§3.5 明确把 SANOS 型结构解释为具有 BS European call-price 激活的浅层网络，
并用作神经算子的 decoder；§3.5.2 给出 BS 平滑 hinge 的具体构造。
“期权价格函数作神经激活／神经算子 decoder”这一显式解释引用 AFNO。
其任务是欧洲期权价格曲面，不是内生违约边界的神经状态演化。
本文不采用这些预印本的全部普适性或性能结论，也不把线性系数校准等同于免 BP 表征学习。

## 3. 现代架构定位与比较基线

| 基线与文献状态 | 原文定位 | 对 HCSN 应检验的问题 |
|---|---|---|
| CfC，Nature Machine Intelligence 2022，另有 2021/2022 预印本 [原文][cfc] | 有界近似得到连续时间更新的闭式形式，减少数值 ODE 求解 | 内生边界是否超过已有闭式连续时间单元，而不只是避免求解器 |
| Gated DeltaNet，ICLR 2025 [原文][gdn] | §3 门控遗忘与 delta 状态更新；§3.3 分块并行；§4 使用 AdamW 训练 | 选择性记忆、定向状态修改和真实训练成本 |
| Mamba-3，ICLR 2026，预印本首发 2026-03-16 [原文][mamba3] | §3 指数—梯形离散化、复数状态、MIMO；§4.1.2 检索；§4.4 与附录 G 的 kernel | 状态跟踪、固定状态记忆限制、训练并行性和设备上的实际延迟 |
| EventProp，Scientific Reports 2021 [原文][eventprop] | Eq. (2)、Table 2、Algorithm 1 的事件伴随和导数跳跃 | 精确事件梯度已存在；需比较梯度条件和事件稀疏成本 |
| Eventax，2026；本文读取 arXiv v3，作者机构另列 NICE 2026 会议记录 [正文][eventax] [机构记录][eventax-record] | §III 数值 ODE 与可微事件处理；§IV–V 含延迟 XOR 等任务及性能分析 | “相对于前向模拟的精确梯度”不同于任意精度的真实连续系统解 |
| Landsmeer 等，2026-12-08 新预印本 [正文][general-snn] | §3–§4 一般神经元、事件／延迟梯度与 JVP；§5.3、§6 数值近似与验证 | 在模型假设内支持复杂神经元；不能只与最简单 surrogate LIF 比较 |

Mamba-3 的专门并行表示和 kernel 是方法的一部分；其论文的设备条件不能直接迁移到 T4。
Gated DeltaNet 的在线 delta 更新作用于状态，不意味着输入投影等模型参数不再经过梯度训练。
最新 SNN 预印本 §3.1 有事件模型约束，§3.2.2 的时刻梯度需要非退化阈值穿越；
其实现仍使用 BPTT，并非免 BP 方法。数值求解误差也不能因“exact”一词省略。

## 4. 对 HCSN 本身的结构性要求

以下是根据构造作出的分析要求，不是上述论文已经证明 HCSN 的结论：

- 静态价格函数有解析式，不等于耦合后的整个神经状态流有解析式。
- 单步闭式计算不保证整段序列可并行；需要另外给出可组合的递推结构或并行算法。
- 光滑双通道不是脉冲现象的充分证据；若宣称保留脉冲行为，应定义快速跃迁、恢复或滞回的可测量标准。
- 边界接触处仍需检查隐式导数的条件和有限精度误差，不能把连续可微直接等同于梯度良态。
- 单个标量激活可称计算基元；函数空间映射、网格迁移等“神经算子”结论需要另有定义和验证。
- 只有固定表示下的系数能线性／凸求解时，才可相应主张该子问题免 BP；整体表征学习不随之消失。

## 5. 最小的区分性消融

保持同一 recurrent scaffold、状态维数、两个输出通道、训练数据划分和超参搜索预算。
通用 C1 双通道应匹配局部接触阶、输出尺度和参数容量，并核验各格的适定性。

| 输出双通道 | 普通可学习边界 | 同一已验证的内生自由边界机制 |
|---|---|---|
| 通用 C1 双通道 | A：容量、平滑性与阈值适应基线 | B：测试内生边界的增量 |
| 财务模型导出的双通道 | C：测试解析函数形状的增量 | D：完整 HCSN |

B 只替换输出双通道，边界仍由同一个已经验证的约束 F=0 计算；
因此它不是“完全去掉金融结构”的对照，而是用于分离输出形状与边界机制。
另加固定边界检查，以区分“可学习阈值”与“由约束内生决定边界”的效果。

- **边界 stop-gradient：** 对 D 保留相同前向，仅阻断边界求导路径；检验边界梯度是否改善任务。
- **单／双通道：** 等预算比较 call、put、双通道；先检查具体函数间是否有可消去关系，不能由名称推断独立性。
- **接触与时间压力：** 改变噪声、采样间隔和序列长度，记录梯度条件、求解失败率、跃迁／恢复统计。

若 B 与 D 的差别不能获得可靠支持，财务输出通道的增量贡献尚未建立；
若 C 与 D 的差别不能获得可靠支持，内生边界的增量贡献尚未建立。
不把“不显著”当成严格等价证明；报告效应量、跨种子区间和失败情形。

## 6. 最小实验与报告协议

先选与财务公式无关的延迟检索、选择性记忆、状态切换或真实不规则时间序列任务。
解析 teacher 拟合只验证算子／梯度链条，不能单独支持新网络的归纳偏置或大模型优势。
CPU 阶段可比较同规模 GRU、CfC、简单门控循环和四格 HCSN；记录所有新增模块成本。
GPU 阶段再用官方优化实现比较 Gated DeltaNet、Mamba 和 Transformer，避免用慢参考循环代表强基线。
同时报告等训练更新量与等 wall-time 两种预算下的质量，另报延迟、峰值内存、边界求解成本。
若比较能耗或事件稀疏优势，应实际测量相应设备／事件执行；浮点操作数量不能替代能耗证据。

可用的定位句：研究由 rollover 约束决定内生自由边界的连续时间循环单元，
检验其双通道更新、边界通信与隐式梯度对序列学习的增量价值。
在机制、泛化和成本证据完成前，保留“候选机制”表述。

## 原始来源

[lipton]: https://static1.squarespace.com/static/57af6f83893fc027c794e637/t/60d7a291ad5d75626b0ee3f1/1624744595175/98%2B2020%2BLipton%2BOld%2Bproblems%2C%2Bclassical%2B%2Bmethods%2C%2Bnew%2Bsolutions%2BIJTAF.pdf
[lipton-arxiv]: https://arxiv.org/abs/2003.06903
[latent-pdf]: https://direct.mit.edu/neco/article-pdf/36/5/803/2366854/neco_a_01658.pdf
[latent]: https://arxiv.org/abs/2307.09334
[latent-code]: https://github.com/wpodlaski/funcapprox-with-lowrank-EI-spikes
[cms]: https://www2.cms.math.ca/Events/winter25/res/pdf/mf-ak.pdf
[sanos]: https://arxiv.org/html/2601.11209v4
[sanos-pdf]: https://arxiv.org/pdf/2601.11209v4
[afno]: https://arxiv.org/html/2611.12899v1
[afno-pdf]: https://arxiv.org/pdf/2611.12899v1
[cfc]: https://arxiv.org/abs/2106.13898
[gdn]: https://arxiv.org/html/2412.06464v3
[mamba3]: https://arxiv.org/html/2603.15569v1
[eventprop]: https://www.nature.com/articles/s41598-021-91786-z
[eventax]: https://arxiv.org/html/2603.08146v3
[eventax-record]: https://pure.royalholloway.ac.uk/en/publications/training-event-based-neural-networks-with-exact-gradients-via-dif/
[general-snn]: https://arxiv.org/html/2612.13289v1
