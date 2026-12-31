# Parameter Field Theory、Hepta Neuron 与 HIA：研究和实现增量审计 R9

日期：2026-12-31。主线仓库 TrillionniumFoundation/hepta-private-ci；研究分支 research/pft-joint-transport-20261229-9712。本文只把已读取的固定来源、数学证明和真实执行记入完成项。

## 1. 当前可以成立的核心结论

已知动力学、特征、参数族与目标约束时，可以从边界条件构造某些权重编辑，并以明确目标选出最优解。本次新增了单读出行的完整闭式结构风险最优解；多读出联合问题已有 PDHG 与有限精度误差分析；真实 14M 模型的固定 384 维头部编辑已得到精确有理最优参考。

从初始 input 与最终 solution 推出一般大模型全部历史权重，则没有获得可识别性。边界可达、最优控制存在、共享静态权重实现、有限精度写入和实际任务收益是不同问题。仓库中的证明已把这些问题分别写成可检验条件，不能由一项通过代替其余项。

去中心化路线在数学分片和协议层有进展，真实多运营商吞吐与端到端收益仍未闭合。HIA 已能承载部分精确运算和准入逻辑，但当前已测的相关 Gram 完整路径仍未超过强 Python 基线。语言可以帮助实现和验证算法，不能补足缺失的辨识信息、训练目标或泛化证据。

## 2. 全仓增量覆盖与固定引用

七仓主分支引用在 2026-12-31 16:28:40 America/New_York（21:28:40 UTC）读取。并行研究分支随后继续前进，因此以下是可复查的固定观察，不把旧引用称为永远最新。

| 仓库 | 固定主分支引用 | 本增量重点 |
|---|---|---|
| hepta-private-ci | fdaa8797b3fc7a69c9d6d5d5f6c9c883b85166a8 | 二元停止场、非均匀先验、HCSN 时钟及参数编辑接口 |
| hepta-papers | d627651b9670ccaa291eab4f1e040e99c467f9c4 | 沿用此前论文来源，未把新数学稿自动视为论文已整合 |
| Hepta | 9a26894ff9da20a9da97e616205b28c9f58c65ad | 编译/语义来源沿用固定版本 |
| hepta-runtime | e8ae5b5fd2dbf8ced7c7a443581cf4556198efed | schema 根借用优化及正常云任务生命周期 |
| HeptaTorch | 6494132b7515fc587a609c150dd7dcf75587f4ce | 原生构建、源回读和完整变更路径清单 |
| heptatrader | 51bb798efd594d556bd13e6ba0c64b165986656a | 本次没有新增真实交易/NDU 收益证据 |
| Trillionnium-Chain | 660e56ddb933c9a30740599d86ea932d07dc6f5e | 本次没有新增真实多运营商训练/结算吞吐证据 |

HeptaTorch 从 1842ad54400049763646e0c9727b2e4121544925 到上述 head 的 Git compare 输出被 300 文件上限截断。本次逐层读取 129 个不同 tree、处理 115 对 tree，完整枚举 **643 个改变路径：641 新增、2 修改、0 删除**。待访问队列为零、读取错误为零。完整清单在同目录 HEPTATORCH_COMPLETE_CHANGED_PATHS.json。

这完成的是固定树之间的路径、blob、模式及大小覆盖；没有把 643 个文件都记为已逐行审完。关键 README/计划中被输出截断的部分也没有计作完整源码阅读。

主分支增量中，hepta-private-ci 的 compare 为 41 提交、257 文件；hepta-runtime 为 2 提交、9 文件。已深入审阅的数学与实现对象在下面逐项列出，未读取的其余改动仍保留其实际范围。

## 3. 已闭合的数学子问题

### 3.1 边界控制到共享权重

已审的共享实现证明明确：时间变化最优控制不必属于一个共享静态权重场的可实现空间。可达性必须对受限控制空间重检；投影控制不自动保留端点。已知有限维特征时，可以用 Gram、值域条件和残差判断是否存在共享解，并计算受限最小代价。

固定 RKHS 的非线性端点稿已证明路径条件下的最小场、可行有限能量情况下的最小值取得，以及正常/异常乘子的区别。它保留了未知终端乘子、非唯一全局轨迹和 Lipschitz 流不可任意合并/分叉等边界。Brownian hard endpoint 还要求可适应性与有限能量；恒定噪声不能自动通过终端桥条件。

相关固定提交：[d2490d4](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d2490d447da482564f5e52b85dbfd90ddc290820)、[d6c4531](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d6c4531657916daa6ba48b634e247041fe3d911f)。这些相关主稿已全文阅读。

### 3.2 结构保留目标与直接解

完整 LayerNorm 结构域给出的风险为

\[
R(W)=\max_{a\ {\rm 为编辑行差或与未编辑零行的差}}
\left(|\beta^\top W^\top a|+\sqrt d\,\|P\Gamma W^\top a\|\right).
\]

该风险控制整个结构域的 logit 振幅及相应理论 KL 上界。原始 raw 门与其关系是
\(A_{\rm raw}\le R\le2A_{\rm raw}\)；\(R_*>\varepsilon\) 不足以证明 raw 门无解，\(R_*>2\varepsilon\) 才能排除同一完整结构域。实际 body 的可达特征域可能更小，仍须区分。

本次单读出新结论将
\[
\min_{Aw=b}|\beta^\top w|+\sqrt{w^\top Qw}
\]
完整降为一个标量凸问题。奇异 \(Q\)、零成本消均值方向、\(\rho=0,1\)、零二次风险都有显式分支；给出的 \(g\in\mathcal K\cap\operatorname{ran}A^\top\) 同值下界证明全局最优。独立数学复核未发现阻断。下一步源实现使用有理核基和单根式，避免用数值秩阈值冒充精确分支。

固定提交：[f54e5b9](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f54e5b9591ab161fefc7f462a88c2d933437fb66)、[83c311a](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/83c311a025fcfb37aa81a824a32546154538db07)。

### 3.3 分布式求解与有限精度

原联合 PDHG 证明包含全局对偶投影、完整伴随、严格步长、全序列收敛和有限 restricted gap。对于 d=128、k=3、44 个端点、6 个行差的例子，每轮主数值 payload 为 156 个标量；binary64 表示时为 1,248 B，未含额外身份、严格误差界、重传与等待。精确实数通信量和固定八字节近似通信不是同一个精度合同。

本次 inexact 稿新增：
\[
\mathcal G_{B_x,B_z}(\hat x_N,\hat z_N)
\le \frac{C_B+\sum_{j=1}^N(a_jD_j^x+b_jD_j^z+e_j)}N.
\]
这里距离由实际存储点计算，不先假定整个迭代有界。固定每步误差只能得到有条件的误差地板；向量误差及 epsilon 次梯度缺陷可求和时，证明先建立有界性，再证明全序列收敛。proximal 目标误差可求和仍可能调和漂移发散的反例，排除了一个常见错误推论。仅有有界延迟不够获得异步收敛。

精确稿 [9355d04](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9355d04a20fb01f4f409273512d180acd25a046a)，独立补充 [5cc97c2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5cc97c27104d899dc46d924842382ea31e1ce629)，inexact 与根端全文复核 [83c311a](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/83c311a025fcfb37aa81a824a32546154538db07)。现有 F64 程序尚未实现全部逐步严格误差接口。

### 3.4 Attention 与状态触发 Cell

固定输入矩阵 X、严格正 attention 概率 P、无 bias/RoPE/mask/dropout 的单头模型，已审 QK 稿给出中心化 logit 的左右值域条件与 rank 条件，并构造最小绝对因子代价的乘积。它区分了绝对因子范数与相对 checkpoint 编辑范数；也说明最终输出一般不能识别 attention 概率。相关稿在 [5cc97c2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5cc97c27104d899dc46d924842382ea31e1ce629)，已全文读取。

状态触发 reset 稿补上事件时间变分、矩形 saltation、两侧 running cost、junction cost 和显式时间项；静态阈值/reset 参数的事件梯度也已完整推导。共同采用 \(H=p^\top f-L\) 的符号。已有两段恒速 Cell 的阈值可由端点直接反解的正例，以及多个输入必须共享同一阈值的相容性条件。

Brownian 首达则使用 Markov value matching 与切向 trace；漂移横截分母非零仍不足以套用 ODE 跳跃导数。已审反例明确给出漏掉扩散二阶项会错一倍的情形。主稿、静态参数补充均已全文读取，固定提交 [5eb0e3a](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5eb0e3aa04fe4f31016dee5ffe851f1334102bc3)。真实 HCSN 程序若使用离散 step，其实现仍需单独映射，不能把连续模型证明直接当作程序语义证明。

## 4. 真正执行过的求解与验证

### 4.1 有限 PDHG 和结构几何

一次冻结的本地 PDHG 资格完成10项检查，其中只有一条4,096步求解轨迹。三维例的最终坐标误差约 \(4.06\times10^{-11}\)，端点残差约 \(1.17\times10^{-11}\)。显式仿射修复及一次 F32 写入后得到 \((0,-2,-1)\)，精确结构平方风险为6，独立有理下界给出的最优性 gap 上界约 \(1.36\times10^{-11}\)。全子进程 CPU0.515417 s。此例不能作为全模型、全局一般 F64 收敛或真实多节点性能的证明。

结构几何验证器对有限 F32 按精确 dyadic 解释，完成24类检查，包含14个正例和23个拒绝，52个行差、4,642个坐标、53次整数平方根包围。该验证没有模型调用、Gram重算或新的优化轨迹。

固定结果：[d5062be](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d5062be761f0bda6b30b779f6c601c5d957ef37d)、[d673020](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d67302013b6338db6c3242e569da646e7889a57a)。根端已读相应完整摘要与进程终态；几何验证器的101,396 B完整逐项输出由执行代理读回，未重复算作根端逐项重算。

### 4.2 真实 14M 模型的固定头部问题

原运行只编辑3个输出行、每行128坐标，共384个存储参数。既有教师12/12和4条EOS生成链通过；原拟合32点保持通过；新32个已曝光开发前缀的严格保持为0/32。两候选的 argmax 保持均为31/32。平均KL下降约28.59%，但中位数上升约19.52%，17点改善、15点恶化；不能仅凭平均值宣布全局保持闭合。[cd22ed7](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/cd22ed74ebb6943f146a3e62225a9d8e825d9a96)

后续真正的 Colab 精确仿射求解完成一次 core 调用。44个特征约束的 Gram 精确秩为44；每行有84个仿射自由度，三行共252。最小范数准则选出唯一实数最优点。264/264个 optimum/repaired 原等式核验通过，原Y的132个残差另列；Work906,554，最大返回有理数位数5,906。完整子进程 CPU20.484124 s、wall20.749444121 s。四个物理块在同一进程串行，网络训练加速没有发生。[a70d423](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a70d423807d68f5ef85ccedc47e8e273e2614922)

本审计读取了该固定结果的README、展示量和完整结构化summary；没有重新运行消元，也没有把全部2.56 MB witness称为已逐项重算。

### 4.3 精确解的 F32 落点与保持失败定位

后续唯一一次后处理完成22个固定舍入控制、384次绝对权重直接RNE，以及新旧各132个精确残差。得到的新1,536 B权重与旧候选Y完全相同，SHA256均为 ec4d3bcfa142c962a25308b1be9b8300083116e91c099b88a556a1d6aeba978e。

根端从固定 Git blob 72fe6bb5a55b11deb8d24cb6edc936470241e551 取回字节，与已曝光42,008 B capsule 的候选段独立比较：**0/384个权重字不同，与父行384/384不同**。这次比较只检查身份，没有重复cast、点积、消元或forward。记录为 RNE_CANDIDATE_BYTE_IDENTITY.json。

这项结果排除了“把这次仿射求解做得更精确就会得到不同存储候选”的路线。它不提供新的质量提升，旧保持失败继续成立。精确等式与容差必须分开：所有132个存储等式残差都非零，但原32保护点的96个标量残差都小于1/5000。存储代价略小于精确可行最优值，是因为不在该精确可行集内。[31f4fe4](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/31f4fe4efcc7a23cd67945cfb1c379ea2855d2c1)

另外，一次已冻结的精确真实特征分析完成768个目标—保护距离、4,608个行差判定：旧32点理想线性raw门32/32通过，新32点0/32通过；但同一候选范数预算下的pairwise必要条件没有一个严格排除见证。结论是实际候选失败，同时这个下界还不能证明任务本身无解。完整127,585 B结果保留全部比较，子进程CPU0.551988 s，0模型调用。[f7d5baa](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f7d5baa217a870ac586a21b01e50467656fed4a4)

新的工作因此针对联合保护约束及全局结构风险。新32点已经曝光，只能继续作为开发约束或开发比较；任何总体保持结论都需要独立的新评估域。

### 4.4 322M checkpoint 与完整物理先验

另一条真实 checkpoint 来源有321,908,998个标量、170个tensor。当前实际编辑对象是共享 \(1\times768\) scorer 行；它与14M模型的3行读出不是同一对象。零先验二次问题已有两次QR和两次求解的结果，两个父来源的相对gap上界约 \(1.49\times10^{-7}\)。这没有把整个322M模型解出来。

完整物理先验分四批计算，所有原始B及28个输入/来源文件已独立按字节核对。运行环境的完整653项distribution multiset已经修复为保留重复项的版本；12个有限正/拒绝检查通过，原15项owner资格没有重跑。

第一批 pft-real-prior-configured_parent-rows0-512-20261231-v1 已通过正常计划并唯一派发。随后 tunnel-client 连接中断，最后的科学终态尚未取得；没有把超时或连接404写成成功，也没有重发同一计算。其余三批已准备，尚未派发。原输入、四批预算、目标与最终10项产物合同保持不变；旧98次forward未重复。

已确认的环境元数据采集是独立的成功任务：Python3.13.18、NumPy2.4.6、threadpoolctl3.8.0，正常COLLECTED/released。它是运行环境证据，不是四批Gram已经完成的证据。运行与连接检查点均已存Library。

## 5. HIA 的真实作用与尚未跨过的性能门

原始F64输入加四字累加器的新版本已完成一次构建、26个准备oracle、72次原生资格、20个host拒绝/准入检查及10次实际原生调用。总计82次native、46次bigint参考；新SO为54,776 B，SHA256 e4516ff09a2c86171dfed718502428decff1a2df6c432a4a52bf2ab28e254d8b。

两组实际输入各为原始B中的32×32块，使用单位权重。来源是原F64字节，不是从旧整数lift重造浮点输入。新输出的完整wide序列化哈希与历史相同。这个合同不自动覆盖任意124位整数、全部物理先验或整个语言的内存安全。

| 完整路径中位数，含公共序列化 | configured parent | latest retained |
|---|---:|---:|
| HIA raw-F64 + bank4 | 2.206547 ms | 2.173074 ms |
| 同原始字节 Python rowwise | 1.459249 ms | 1.5023595 ms |
| 同原始字节 Python columnsum | 1.5896585 ms | 1.695757 ms |
| HIA / 最快预定Python基线 | 1.512111倍 | 1.446441倍 |

每算法每父来源4个正式样本，预热单列，全部样本保留；没有为改善结论追加样本，也没有显著性声明。上述路径计时包含准入、guard、FFI、解码与序列化，不包含源码I/O、已缓存ELF加载、durable日志和原始allocation写盘。四阶段完整递归子进程CPU合计2.425675 s，四阶段观察wall合计3.135496305 s；准备来源恢复、传输和后来归档单独计，不声称这就是整个研究或部署成本。

根端已从保存的原件完整读取actual结果、全部样本、终态、进程限制，并核对四阶段终态/COST。actual结果36,491 B，SHA256 4455b42ef22a6fd5ea49f082d1041474d4c4bf3e0eee5b480fa39a12f03222a0。164份原allocation、26份oracle与新SO的完整远端原始字节尚待取回做独立byte peer；完整归档请求的连接未知未被覆盖成成功。

执行代理基于既有FFI日志的成本分析显示，FFI范围约占59%–61%，公共序列化约8%；FFI范围同时含wrapper、raw准入、累加和终结，不能再无证据拆成“纯ABI开销”。源码路径分析中，仅删掉odd规范化约省bank项0.9%，不足以解释完整差距。下一优化针对主要bank累加路径，先保留数学/溢出边界并审源码，再决定是否值得新的原生实测。

这说明HIA在精确表示、显式准入、可追踪机器码实现方面已有可验收对象；本例尚无“比强基线更快”的证据。

## 6. 相关工程进度如何影响该研究

hepta-runtime 的schema根借用优化已将两组固定验证负载的CPU比值降至0.33049和0.31476，错误顺序和返回体保持；对应源提交09ec47190688310adff9b43b14dc4bf64873669d的CI run52992067963成功，随后合入上述主分支。它是Rust验证器的真实优化，不能改称HIA数值内核或完整Worker生命周期速度提升。[源码提交](https://github.com/TrillionniumFoundation/hepta-runtime/commit/09ec47190688310adff9b43b14dc4bf64873669d)

HeptaTorch 当前候选来源报告4,483函数、44,388块、210,013赋值。旧原生构建曾超过16MiB代码门；原3,043-case bulk在1,200s上限后以-9退出，已比较384项无mismatch，但不能把超时称为完整通过。组合压缩版本的源准备不等于最新机器码已经通过全门。本增量读到的Scalar独立回读run53015340656为success；组合native run53033591531当时仍queued。固定run身份与结果范围分开记录，未重跑这些工作流。

HCSN二元停止场稿已证明给定半先验、条件IID精度与观测成本下的全策略最优停止，包含成本为零时有限停止不取得极限的边界；任意有理先验扩展给出有限状态策略迭代思路。它不等于一般部分观测博弈或真实交易收益已解决。相关主稿已全文读取，仓内所列大量有理检查的原始执行没有在本轮全部重算。[固定主分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fdaa8797b3fc7a69c9d6d5d5f6c9c883b85166a8/research/hcsn_binary_stopping_field_20261231)

## 7. 距原目标仍需闭合的事项

| 事项 | 当前准确状态 | 下一项可检验工作 |
|---|---|---|
| 从端点选出权重 | 已有明确可解族；一般历史全权重不具备仅凭端点的辨识依据 | 固定模型族、可观测量、正则/物理目标和共享实现条件 |
| 单读出结构最优 | 完整闭式解及独立数学复核完成 | 精确有理/单根式实现及有限正反例 |
| 多读出结构优化 | 精确PDHG和inexact误差定理完成；toy实际完成 | 实际完整特征/LayerNorm参数绑定、逐步误差与质量核验 |
| 已曝光32点保持失败 | 原候选与精确最优的F32落点相同，失败保留 | 同目标、原阈值下的联合约束与代价，而非重复训练同一候选 |
| 完整物理先验 | 四批准备完成，第一批已派发但终态待连接恢复 | 原身份收取/核验，按原顺序完成其余批次 |
| HIA数值速度 | 正确性有限门通过；当前路径慢1.45–1.51倍 | 优化主bank累加成本，独立完整路径对照 |
| HIA完整原件验收 | 返回回执已保存；远端原allocation/新SO归档待取回 | 同一不可变产物的完整字节读回，不重跑计算 |
| 多运营商分布式学习 | 数学分片与接口已明确 | 多host真实数据驻留、同步/掉线、字节与等待成本及收益 |
| Cell/reset接线 | 连续模型事件公式完整 | 固定真实离散源码、guard、首达、reset与存储语义对应 |
| 全局NDU/跨任务收益 | 本增量没有新增可迁移收益证据 | 固定真实任务、独立评估集、执行成本和失败回滚 |
| 全量HIA工具链 | 源、局部CI和单独原生结果各有进展 | 当前最终组合的完整机器码、ABI与任务验收 |
| 泛化保持 | 有限点和结构域结论分开 | 明确分布/漂移条件、独立新评估及实际全链行为 |

这些事项没有因为产出更多文档而自动关闭。数学反例排除的无条件命题，应据事实记录；可解子域继续以实际数据、源码和结果推进。

## 8. 本增量的执行方式

本轮持续并行推进证明、源码、有限实验、真实结果审阅与Git提交。没有创建每小时续研任务，也没有把单个长作业的等待当作已完成的研究时长。已存在的失败、UNKNOWN、原阈值和原预算保留；同一候选不重复计算来制造进度。

证明稿和结果采用固定来源标识，Git更新使用当前head的CAS且force=false，保留并行改动。私有执行原件已保存Library。后续结果继续作为新的、可核对的增量发布；本报告不宣称全部blocker已闭合，也不宣称已完成20小时无人值守持续推理。

本增量后段，本地执行环境也被标记为offline。已经完成的Git提交、V8保全内容和Library原件仍可用于审阅及发布；尚未执行的单读出精确资格保持准备状态，不把环境中断写成测试通过。
