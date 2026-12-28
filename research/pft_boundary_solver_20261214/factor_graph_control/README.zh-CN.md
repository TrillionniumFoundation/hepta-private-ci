# 有限 Cell 终端因子图：精确排己量、局部受控速率与联合终点

## 已得到的结果

本分支把独立参考 Cell CTMC 下、已知正终端因子乘积的推断实现为精确变量消元及反向 sum-product adjoint。对给定消元顺序，其计算量由 bucket 的状态数决定，避免先把所有多因子乘积展开为至多 (2^m) 个 CP 项。这是一个有条件的表示成本改进：终端函数必须已经有可计算、低宽度的因子图。单个输入和输出并不会自动提供这种结构。

冻结的三个有限模型首次资格全部通过。源码、协议、输入和阈值未在首跑后修改；完整结果在 `first_run/results.first.json`。随后只读哈希和保存结果，并以独立闭式多项式复核二值链的全部九个 snapshot，没有再次调用科学 core、qualifier、终态枚举或云任务。

这里的“反向”是精确 sum-product 算术图的反向消息计算。实现确实有反向 pass；它与神经网络训练中的参数反向传播用途不同，不能据此声称不存在反向计算。

## 数学对象与成立条件

参考过程为有限状态、非爆炸、各 Cell 独立的 CTMC。固定当前全局状态 (x)、剩余时间 (\tau=T-t)，记

\[
p_i(z_i)=P_i(\tau)[x_i,z_i],\qquad
g(z)=\prod_{a=1}^{m}\psi_a(z_{S_a}),\quad
0<\varepsilon_a\leq\psi_a\leq1.
\]

`THEORY.zh-CN.md` 给出以下恒等式及成本条件：

\[
h(t,x)=\sum_z\left(\prod_i p_i(z_i)\right)g(z),\qquad
M_i(z_i)=\frac{\partial h}{\partial p_i(z_i)}
=\sum_{z_{-i}}\left(\prod_{j\ne i}p_j(z_j)\right)g(z),
\]

\[
H_i(j)=\sum_{z_i}P_i(\tau)[j,z_i]M_i(z_i),\qquad
r_i(x_i\to j)=A_i[x_i,j]\frac{H_i(j)}{H_i(x_i)}.
\]

导数针对 unary 的自由条目；不是约束在概率单纯形上的导数。排己只去掉 (p_i)，仍保留所有含 (z_i) 的终端因子。由于 (H_i(x_i)=h\geq\prod_a\varepsilon_a>0)，受控速率分母有界。某个 unary 条目为零时，(M_i) 仍有定义；实现用 prefix/suffix 乘积，避免从后验边缘除以零 unary 的错误。

输入因子按 occurrence 身份保存。四环模型中的四个数值完全相同的因子具有四个不同 ID，四次贡献全部保留。不同连通分量的 scalar roots 同样用零值安全的 prefix/suffix 计算反向量。

### 宽度、算术、内存和通信

对给定顺序 (\pi)，设 bucket scope 为 (B_i)，separator 为 (N_i=B_i\setminus\{i\})，该 bucket 含 (q_i) 个输入因子，(D(S)=\prod_{v\in S}d_v)。一次前向与反向 pass 同时得到 (h) 和全部 (M_i)，域运算次数为

\[
O\!\left(\sum_i(q_i+1)D(B_i)\right)
\subseteq O\!\left((m+K)d^{w_\pi+1}\right).
\]

这个 (w_\pi) 是提供顺序的 induced width，没有声称已求得最优 treewidth。当前实现以简单下标投影访问表，另计 scope 相关的整数下标步数。存储包括输入表、unary、separator 表和 adjoint 表；未缓存每个完整 bucket 的逐项乘积。

在预先放置因子、每个 bucket 有确定 owner 的逻辑执行图中，非根边传输两张 separator 表，共 (2\sum_{i\notin roots}D(N_i)) 个有理数；多分量的 scalar coordinator 另计。传输位数取决于整数分子、分母和序列化，不能按每个有理数固定 8 字节估计。静态因子放置、跨 owner 的 unary、路由、签名和实际网络延迟均不包含在这条表条目计数中。相同数值但不同输入对象，在有理数位数界中仍分别计入。

每个目标都依赖所有 Cell 时，低宽度前提可能消失。若把各 rank-2 因子的项索引保留为 latent binary 变量，且每个目标触及全部 (K) 个 Cell，就会出现 (K_{K,m})，其 treewidth 为 \(\min(K,m)\)。这只改变可选择的消元方向，没有消除全局目标数量或 Cell 数增长带来的最坏情况成本。文中没有把“朴素展开有 (2^m) 项”写成“最小 CP rank 必为 (2^m)”的下界。

## 首次实际资格与独立读回

`ROOT_STATIC_REVIEW.json` 先绑定六份科学文件并批准冻结。`SOURCE_MANIFEST.json` 在首跑前写入，`first_source_snapshot/` 保存原字节。执行仅一次，退出码为 0，stderr 为空，结果 `passed=true`。

| 固定模型 | snapshot 数 | 指定消元顺序 | induced width | 最大 bucket 条目 | bucket 条目和 | 表与 adjoint 逻辑条目 | 每 snapshot 消元+反向 加/乘/除 |
|---|---:|---|---:|---:|---:|---:|---:|
| 二值三 Cell 链 | 9 | 0, 2, 1 | 1 | 4 | 10 | 38 | 32 / 114 / 0 |
| 三值四 Cell 环 | 3 | 0, 1, 2, 3 | 2 | 27 | 66 | 140 | 261 / 979 / 0 |
| 含零 unary 条目的断连模型 | 1 | 0, 1, 2 | 1 | 4 | 8 | 32 | 24 / 88 / 0 |

这些是同一次资格中的三个模型和十三个 snapshot；不是十三个训练实验。保存的 554 个断言包括数据格式、边界、逐终点等式和协议检查，不能当作 554 个独立模型。

| 首跑检查对象 | 精确数量 | 解释 |
|---|---:|---|
| unary cavity 分量 | 96 | 与独立 dense oracle 精确比较 |
| 瞬时允许跃迁 | 47 | 所有这些 snapshot 下的允许边，精确比较 |
| 联合终点概率 | 323 | 全部固定终点条件概率及归一化 |
| 两步网格路径概率 | 64 | 联合终点分布 × 各 Cell 参考桥，与终端倾斜路径概率相等 |
| 逻辑消息 | 60 | 同机生成并验证，未通过实际 peer 网络发送 |
| dense oracle 访问的终态赋值 | 2,523 | 内部基准计算计数，不是数据样本或训练量 |

60 个逻辑消息合计 206 个有理数。其 canonical packet JSON 合计 30,411 字节，仅 values 数组 JSON 合计 2,331 字节。为控制产物数量，首跑只保存每个模型第一个 snapshot 的完整 transcript，共 16 个包；`read_first_results.py` 独立核验了这 16 个包的 body SHA、上下文、scope、唯一性、精确编码和字节计数。其余 snapshot 的消息计数及大小来自冻结首跑的结果记录，没有声称全部 60 个原包都被归档或再次独立核验。

首跑的所有消元和反向 pass 合计 1,095 次有理加法、4,051 次有理乘法、0 次除法及 3,360 个下标步。随后局部控制计算合计 228 次加法、275 次乘法、47 次除法。端点概率 oracle、路径等式、哈希、序列化和其它资格逻辑不属于这两个 kernel 的算术计数，因此这些计数不是资格全成本。

实际资格内部计时为 0.114814042 秒；外层 Python 子进程计时为 0.214703988 秒。内部计时从输出目录创建之后开始，包含冻结文件读取、解析、oracle、检查和 transcript 写盘，到构造最终 result 之前结束，不包含最终结果文件写盘、stdout 和进程启动。外层包含子进程启动、执行和退出，但不含前置推导、协议编写、审阅、文件冻结或任何网络操作。两者都是这个小型本地资格的观测，不是大模型训练加速结果。

### 能定位实质问题的反例

**参考独立不意味着受控独立。** 二值链在状态 000 的 Cell 0 跃迁率为 (35/43)，仅将远端 Cell 2 改为 1 后，同一局部跃迁率变为 (31/35)。低宽度消息仍需绑定同一个全局状态和时间。

**重叠终端因子不能分别取期望后相乘。** 两条边各自期望均为 (13/16)，错误乘积为 (169/256)，真实联合 (h=43/64=172/256)。

**零 unary 条目不能用后验除法恢复排己量。** 断连模型中某一终点的 unary 与后验概率都为零，但相应 cavity 为 (1/2)。前向/反向乘加可以保留它；零除法不能。

**哈希和消息身份不证明数值正确。** 资格保留了“修改一个数值并重新计算 body SHA 后，被身份门接受”的反例。十项拒绝检查覆盖重复因子、表形状、非随机 unary、消元顺序、容量、负因子、旧 epoch、scope、重复消息和缺失消息；这些门不构成诚实计算或数据来源证明。

独立读回采用二值 spin 恒等式

\[
h=\frac{9+3m_0m_1+3m_1m_2+m_0m_2}{16},\qquad
m_i=(-1)^{x_i}2^{-n},
\]

核对九个 binary snapshot 的 (h)、54 个 cavity 分量和 27 条速率；cavity 只需将对应 (m_i) 替换为固定终点 spin (\pm1)。这条闭式来自先利用 (s_1^2=1) 展开终端乘积，再利用参考独立性取期望；没有运行原消元、dense oracle 或新的科学实例。`FIRST_READBACK.json` 的 236 项检查是证据读回检查数。

## 联合终点一次推断与局部参考桥

对固定初态，令 (p(y)=\prod_iP_i(T)[x_{0i},y_i])、(Z=E_P[g(Y)])、(\pi(y)=p(y)g(y)/Z)。终端倾斜的最优路径律满足

\[
Q^*=\frac{g(Y)}{Z}P,\qquad
Q^*(\cdot\mid Y=y)=P(\cdot\mid Y=y)=\bigotimes_iP_i(\cdot\mid Y_i=y_i).
\]

因此可先用 factor graph 得到联合终点分布并抽样，再由各 Cell 独立运行其参考桥。产品只消费终点参数时，可以不模拟中间路径。独立的是“给定完整联合终点后的参考桥”，不是无条件受控过程。联合终点推断、可信因子计算、精确抽样所需位数、目标分发和同步仍有成本。

本实现枚举比较的是端点条件概率与 64 条两步网格路径的概率恒等式，没有模拟连续跳跃路径或做 Monte Carlo。精确 categorical 算法的六位固定 bit-stream 检查验证拒绝采样分支，没有证明外部随机数源质量。

固定有限 CTMC 的可达终点事件若有 (p_y>0)，参考桥相对熵为 (-\log p_y<\infty)。其 near-terminal rate 可以像 (1/(T-t)) 发散，同时在有界参考总速率下保持有限期望跳数。该结论不同于对连续分布零测点强制终点的有限熵条件。

还要区分控制器的信息条件：边缘路径律的 KL 是 (D(\pi\|p))，而先向控制器公开抽样终点后，各条件桥成本的平均为

\[
E_{\pi}[-\log p(Y)]=D(\pi\|p)+H(\pi).
\]

额外的终点熵项不能省略。资格用有理概率的素数对数系数精确验证了这条恒等式，而非浮点对数近似。终点的抽样、众数、均值以及原代价函数最优权重仍是不同对象；本工作没有把它们等同。

## 闭合范围与剩余条件

已闭合的受限问题是：已知正因子图和独立有限参考模型时，精确计算全部 unary cavity、受控局部速率和端点条件分解，显式处理零条目、重复数值因子的 multiplicity、多分量 roots，并报告给定顺序的算术与逻辑通信成本。

尚未由本分支闭合的条件包括：真实 LLM 终端目标能否构造低宽度因子图；因子生成和真实前向模型成本；连续参数离散化的精度；原始输入输出是否可辨识权重；全局状态的可信同步；恶意 peer 的数值来源证明；真实网络运行；生产路径控制；以及完整训练质量、能耗和总时间。本代码没有安装控制器、消费生产模型或修改原父分支的有限控制科学源码。

方法归属采用正式发表的 primary sources：R. Dechter, “Bucket Elimination: A Unifying Framework for Reasoning,” *Artificial Intelligence* 113 (1999), 41–85, DOI [10.1016/S0004-3702(99)00059-4](https://doi.org/10.1016/S0004-3702(99)00059-4)，[作者全文](https://ics.uci.edu/~dechter/publications/r76A.pdf)；F. R. Kschischang、B. J. Frey、H.-A. Loeliger, “Factor Graphs and the Sum-Product Algorithm,” *IEEE Transactions on Information Theory* 47(2) (2001), 498–519, DOI [10.1109/18.910572](https://doi.org/10.1109/18.910572)，[作者正式出版目录](https://www.comm.utoronto.ca/~frank/PUBgraphs.html)。本分支没有把经典变量消元或 sum-product 当作新算法。

## 文件和审计入口

- `THEORY.zh-CN.md`：完整自足推导、条件和全局目标的成本障碍。
- `ALGORITHM.zh-CN.md`：算法设计、反向 adjoint、零值和实现复杂度。
- `PROPOSED_PROTOCOL.zh-CN.md`：执行前已经冻结的资格协议；保留原文件名，不在成功后重命名或改写历史。
- `factor_graph.py`、`qualify_factor_graph.py`、`fixed_inputs.json`：冻结 core、资格程序和三个固定模型。
- `ROOT_STATIC_REVIEW.json`、`SOURCE_MANIFEST.json`、`first_source_snapshot/`：审阅、执行前冻结与原字节。
- `FIRST_EXECUTION.json`、`first_run.stdout.json`、`first_run.stderr.txt`、`first_run/`：唯一首跑的回执、完整结果和首 snapshot transcripts。
- `read_first_results.py`、`FIRST_READBACK.json`：不执行科学求解器的独立证据及闭式读回。
- `source_at_review/`、`SOURCE_AT_REVIEW.json`：父 finite-control 材料的审阅时快照；本分支未执行这些源码。
- `DELIVERY_MANIFEST.json`：本次交付所有文件的字节数和 SHA256，清单自身除外。

核心 SHA256：`7e9d41eb0454ecec085dbbb1b905d242958ffde27ce4c1816a9bc2203dd9d387`。资格程序 SHA256：`38c539b9d88b22accfdd6be25ec0afa8abe10d2438e0c87abe169ada8a455784`。六科学文件的执行前 manifest SHA256：`abbd88fb3c839a98fe70fc7c74d86b47e0b4fa1bfc5d5a88ebdc3e0a71c7f207`。
