# CoreTab / CoreWSP：严格无拟合合同、可复现材料与 Hepta 迁移边界

本次是原论文与固定官方源码的只读审查，没有启动外部 LLM Agent、构建网络、运行前向、拟合、重算论文统计或下载 353 MB 全量运行包。结论是：**最值得迁移的是把一个已明确的决策规则编译成小型网络，并完整保存规则来源、参数字节与评价轨迹。论文没有证明可以在 Hepta 现有受限参数族内修复真实能力不足。**

官方项目名称存在两种写法：论文摘要称 CoreTab，正文和官方代码称 CoreWSP。已确认的官方仓库为 CORE-COgnitive-softwaRE-Labs/corewsp；本次固定 main 提交 996acb066e45753a0e597afefd0709a8b194ee98。完整 Git tree 有 142 项、未截断；保存并逐字核实 39 个选定文本文件，共 242,411 B，包含 MIT 与数据许可原文。SOURCE_MANIFEST.json 逐文件绑定 Git blob、SHA256 和大小。代码目录是静态审查快照，不是已安装或运行的复现环境。[S1–S3]

## 1. 原论文实际研究的范围

论文研究从表格开发数据及标签出发，构造一个新的稀疏二分类 ReLU 网络，而非阅读并修补一个既有大模型。作者报告 30 个任务、每任务 4 个外部分割，构造成本合计 80.5 小时、26.1M 输出 tokens、1,224 美元；同架构指定梯度对照在 22/30 个任务上较差。报告的中位非零权重约 238，部署时不再调用 LLM。上述均是作者报告，本次没有独立复现这些数值。[S1]

“22/30”是特定实验设置下的结果，不是优化方法不可能找到该网络的证明：被写出的网络本身已经属于那个参数空间。更不是 Hepta 的神经权重、收益或算力成本已经改善的证据。本次重点审查以下可核实的代码机制。

## 2. “无需拟合”的合同并不等于没有数据或反馈

| 事项 | 固定合同的真实含义 | 对 Hepta 的约束 |
|---|---|---|
| 数据 | Agent 可读取全部开发行与标签，统计类别条件分布、相关性、残差等 | 不能称零数据、零评估；开发行始终算已曝光 |
| 权重来源 | 可把选定统计量转换成一个权重，如阈值、平滑率的 log-odds | 统计估计也依赖标签与抽样，仍需要来源和不确定性记录 |
| 禁止项 | 禁止反向传播、迭代拟合、闭式多参数拟合、自动数值搜索、已拟合估计器、逐行记忆 | 我们此前的 LP、BCD、PGD 不符合这个更窄合同，即使某些方法无需梯度 |
| 构造回合 | 同一 Agent 可根据开发评分推理并改网络，论文合同最多 20 轮 | 外层仍有适应性选择；不能把“零梯度”改写成“一次猜中” |
| 第一轮 | 先于评分，但已见所有开发数据 | “zero-shot”仅指未见反馈 |
| 输出 | 固定菜单的逐列预处理，加任意深宽的 ReLU 层和单个 logit | 新架构不是原 LoRA mask、层预算或全局球的等价编辑 |

绑定合同在 src/corewsp/docs/CONTRACT.md；它和 tests/fixtures/paper/CONTRACT.md 的 Git blob 完全一致。docs/contract-changes.md 明列公开版路径与提交方式相对论文环境的变化，不能把公开版目录安排冒充论文运行时的原环境。[S4–S6]

static_check 检查 AST 中的导入、禁止名字与 while，运行时还有导入阻断；这些是具体的机械拒绝条件，不是任意 Python 程序“没有优化”的完整语义证明。合同另外要求人工审阅选中程序。移植时应保留“机械检查通过”和“算法符合无拟合合同”两个不同命题；本次没有尝试绕过检查。[S7]

## 3. 开发分割、选择和资源的源码核对

### 3.1 公式重新构造，字面常数仍可能带开发信息

rounds.evaluate 对每个开发折，用其余折重新调用 build，再评分该折；随后在全开发数据上再 build 一次，保存部署网络。因此一轮常规成功评估包含 6 次 build、5 个折上的前向。重新构造可以阻止统计公式直接消费该折的行，但不可能消除 Agent 先前读过全部开发行后选择公式、结构和字面常数的信息。论文也明确承认字面常数会令开发评分乐观。外部测试才是锁定后的评价；开发 OOF 不能升级为未见验证。[S1,S8]

ledger.lock 在有效回合中，先找最好 cv_auc，再从距最好不超过 0.001 的集合选择非零权重最少者，平局取最早回合。普通异常会保存失败 summary 并消耗回合。另有一个重要的实现边界：被 BaseException 中断、尚未写 summary 的回合目录会被删除；因此 completed-round 计数不等于所有已开始尝试的不可删计数。没有证据表明论文实际因此多用了预算，但 Hepta 不应复制这种审计空隙；应在执行前持久记录 attempt ID，失败和 UNKNOWN 都保留。[S9]

### 3.2 600 秒是返回后的检查

run_build 先调用 build，返回后才测时并在超过 MAX_BUILD_SECONDS=600 时拒绝。该段源码本身没有强制中断一个一直不返回的 build。因而不能把这条检查称为硬执行时限。Hepta 现有的进程 CPU、外部 supervisor、内存和输出限额应继续独立设置，也应把分析脚本、LLM tokens、失败回合、原生资格与回滚成本单列。[S8]

### 3.3 只把实际可强制的隔离写进证据

公开 run 在 Agent 退出且 selection 锁定后才复制 --test 文件并评分。Codex adapter 明确声明自己不能拒绝读取宿主上的外部文件，因此默认拒绝同时传入 --test；源码没有把 workspace-write 等同于保密读取隔离。我们没有运行任何隔离探针，也没有将说明文字当作本机验证。Hepta 的未来验证数据应继续由独立评价器持有，冻结前不得流入候选生成器。[S10,S11]

queue 还保留了值得借鉴的机制：读取提交源码的独立私有副本；同名 pending 请求重接，而非直接重新执行；程序摘要参与客户端恢复匹配。它不替代 Hepta 的服务端完整请求身份、不可变工件与未知结果核对。[S12]

## 4. 小模型的真实成本：预处理也必须计入

network.check 的 nonzero 仅计各层 W 和 b 中的非零项；预处理表、分位结点、分箱边界等另计 pre_values。headline 的“约 238 非零权重”不是全部数据依赖常数、部署工件大小或完整计算成本。网络还有 100,000,000 参数的技术内存上限，不能把“没有研究规模上限”理解为无限资源。[S13]

forward 先运行逐列预处理，再做 F64 矩阵运算与 ReLU。fast.compile_net 主要预编译参数和批量化列处理；它保留参考解释器，并不自动给出所有输入的浮点等价证明。稀疏存储、预处理、矩阵算子、实际 dtype、线程、batch size、冷启动和热运行都应在 Hepta 的 NDU 账本中出现。[S13,S14]

只在同一质量门已通过、成本单位一致、工作负载稳定且每次调用节省为正时，才能讨论构造成本的摊销。若新增构造成本为 C，单次实际净节省为 d>0，则至少需要 N≥C/d 次调用才能抵消构造成本。质量下降、数据更新后的重构、失败试验和回滚都不能从 C 或 d 中消失。这是成本核算条件，不是本次已测得的正 NDU。

## 5. 真实可复现材料已存在，但不同层次必须分开

已通过官方 release API 核实 v1.0.0 是已发布、非 draft、非 prerelease 的 release。文档里仍有“待发布/私有”的旧文字；以本次 API 元数据为当前事实，不据旧 TODO 判定资源不存在。[S15]

| 材料 | 已核身份 | 本次状态与能证明什么 |
|---|---|---|
| 官方源码 | commit 996acb066e45753a0e597afefd0709a8b194ee98 | 39 个文本文件保存；仅静审 |
| 全运行包 | 353,270,127 B；SHA c88f7d470a47888b3d4f318b7a09fdca36116efccf12e814ddac956fdadb9d67 | 只核 release 元数据；未下载 |
| 小 fixture 包 | 102,006 B；SHA 2517f7035e06ee6b42f914e48fb37c38ccfe469e51699c1bd7f47e5ead531e2a | 只核元数据；可作为将来有界复现入口 |
| 本仓 churn 两轮程序 | examples/churn_rounds/round_01.py、round_02.py、script.json | 已保存原字；重放不是新 Agent 发现 |
| 第三方数据 | TabArena-v0.1 / OpenML，固定 task 与 split | 原仓不重分发正式测试数据；当前未取数据 |
| 梯度与其他次级实验 | 官方 README / reproducibility 明列未移植 | 不能声称“拉下仓库即可完整复现22/30” |

锁版本文件给出 Python 3.13.12 及指定 numpy、pandas、scipy、pyarrow 版本。作者说明即使锁环境，重评分也存在近似平局和求和顺序的差异；这是作者复现记录，不是我们的实测。重算已保存 Table 1、重放固定程序、重评分测试行、重新调用 Agent 生成权重是四种不同事件；任何一个都不能冒充另一个。[S3,S16]

对 reproduce.py 的近似分组有一项额外静态边界：near_tie_range 按相邻分数间隔连接成组，再允许组内所有顺序。相邻都很近的长链，其首尾可以相距很多个容差；因此这是一种宽松排序诊断，不是对某个真实 BLAS 误差界下所有可实现排列的精确刻画。roundoff 分支主要按 AUC 差值容差分层并记录最大预激活；它也不是形式浮点证明。不能用这种诊断把 Hepta 已失败的 NOOP 或不同数值生产者自动判成相同。[S17]

### 可审的最小复现路径，尚未批准或执行

第一步只恢复并核实官方 102 KB fixture 包，确认其中确有 churn 所需开发数据与许可，固定原两轮程序与环境；缺项就报告，不自行扩成全量下载。随后可拟一个单独协议：两个原程序、原5折、原锁规则和全开发构造，明确至多12次 build及10次折前向，不调用LLM、不搜索阈值、不新改源码。实际计数还要以正式执行入口是否附加评分/检查为准，冻结前不得把这里的计划当成完整计数。

若只验证论文已有程序能重放，正式测试数据不是必需输入；应先验证缓存构造与网络字节，保留数值环境差异。若后续要比较梯度质量，先补齐缺少的原控制源与精确协议，或明确命名为我们自己的新对照，并独立冻结目标、初始化、数据、参数族和实际预算。

## 6. 向 Hepta 迁移：先编译已知程序，再谈 Agent 推断电路

CoreWSP 的 churn 例子从类别条件极值选阈值、从平滑率计算输出 log-odds，并把部分单列阶跃放进预处理。第二轮减少权重的方式也改变了若干规则的幅值：某些单元在阈值外继续增长。保存训练排名相近不意味着对所有输入的概率或校准完全等价。Hepta 应先指定要保持的是动作、数值 Q、分布、风险效用还是概率，而不是只看权重个数。[S18]

下面是本次提出的数学迁移方案，**不是论文作者的 Hepta 实验，也没有运行或实现**。

### 6.1 阈值与合取必须带定义域

令 σ 为 ReLU，k>0：

\[
s(z)=\sigma(k(z-t))-\sigma(k(z-t)-1).
\]

它在 z≤t 时为0、z≥t+1/k时为1，中间是斜坡。合取单元
\[
c(s_1,\ldots,s_d)=\sigma\left(\sum_i s_i-(d-1)\right)
\]
在输入都是0/1时是 AND；若输入可取分数，则正激活并不要求每项等于1。将它用于 First-Passage / Reset、合法动作门或停止条件前，需要声明边界带、平局语义和实际浮点误差；不能把训练集中没有落入边界带当成全域定理。

### 6.2 固定风险规则可编译，但连续状态的乘法不能被忽略

根线程已推导固定 root η、λ 和累计费用 f 下，二元终端提交相对 STOP 的效用差：
\[
\pm A(f,\eta)(2p-1)-\rho(f,\eta).
\]

若 f 连续变化，在某些分段 A 随 f 非常数地线性变化，就含非退化 p·f 项。有限 ReLU 网络给出连续分片仿射函数，不能在这样的开集上精确表示双线性函数。因此不能只写“几个 ReLU”便宣称全域精确编译整个风险控制器。

若允许状态中的费用只能取一个**事先声明的有限枚举**，令 g_r 为互斥 one-hot 指示，p∈[0,1]，则
\[
h_r=\sigma(p+g_r-1)=g_rp.
\]
每层级的 A_r、ρ_r 为预先解析计算的常数，可得到
\[
Q_+=\sum_r[2A_rh_r-(A_r+\rho_r)g_r],\quad
Q_-=\sum_r[-2A_rh_r+(A_r-\rho_r)g_r].
\]
这是在该离散定义域上的精确实数构造，不需要训练。枚举必须来自 Actor 允许看到的真实状态字段，不能来自评估器的隐含 law、truth transition 或测试标签；若原状态缺少该字段，先承认表示不充分，不能用新读取路径悄悄补全。

该构造只回答终端选择，不能把 Continuation Q 留在另一尺度后声称全局 CVaR 等价。继续动作必须使用相同 root η、λ 与累计费用语义，或明确仅作为新候选策略接受独立评价。它也不是原196参数、原 W1 四行 mask 或既有小范数预算的等价权重编辑。

独立数学静审另外确认三个条件：软或非法 one-hot 不在证明域内；枚举须覆盖所有合法新路径的费用，不能只取父策略到达过的桶；实数恒等式不等于 F64 逐字相等，例如按先加1再减1的顺序可能丢失极小 p。真正执行时必须另行限定归约顺序或比较门并验证，不能直接套用实数式。

此外，准确编译 p 的使用规则不证明 p 是正确后验。CoreWSP 的主要选择指标是排序 AUC；保持排序的单调变换可以改变校准与按概率阈值采取的动作。Hepta 必须独立评价 Belief、概率支持、风险阈值和实际回报，不能从 AUC 推出 NLL、校准或 NDU 变好。其公开二分类合同也没有直接定义 PRICE 七分类或多动作 continuation 问题。

### 6.3 一个有实质价值、尚待冻结的候选方向

先做源码层映射：查清 p、f、η、legal mask 和 continuation 的允许输入，固定一份目标程序及其作用域；如果 f 枚举条件不成立，就停止上述有限编译路线，而非临时加拟合近似。若成立，再准备一个新候选 family：固定小型稀疏风险终端读出，0 encoder，0拟合，以参数表/稀疏算子生成明确工件。需分别验证：

- 目标程序和理想参数网络在声明域一致；
- 存储字和运行顺序的实际数值误差不翻转所需动作门；
- 与完整 continuation 及 NDU 目标接线一致；
- 基线、候选、拒绝和回滚共用同一数值生产者；
- 开发结果仅用于开发，正式效果需独立冻结的评价。

这条路线可能打破“只动既有 W3 或固定四行 W1”的必要障碍，因为它明示改变候选家族；**改变家族本身不是成功，也没有推翻已完成的不可达上界**。真实 Pocket4 当前 552 CPU/NOOP FAILED 仍独立存在，必须另有可验证的数值与控制路径才能谈生产部署。

## 7. 必须保留的零执行边界

本次：外部 Agent 运行0、网络构造0、模型/读出应用0、训练0、数据采样0、论文数字重算0、native调用0、生产修改0。只进行了公开原文检索、Git元数据/文件读取、源码保存和摘要核验。全部新的 Hepta 构造、fixture 重放和质量对照仍是待审提案。

## 原始来源与定位

- S1：[原论文 v1](https://arxiv.org/html/2612.01168v1)，特别是方法、开发折、控制与成本；检索 ref turn651629403view2 / turn656581266view0。
- S2：[固定官方仓库提交](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/tree/996acb066e45753a0e597afefd0709a8b194ee98)。
- S3：[README](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/README.md)。
- S4：[绑定合同](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/docs/CONTRACT.md)。
- S5：[合同说明](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/docs/contract.md)。
- S6：[公开版合同差异](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/docs/contract-changes.md)。
- S7：[AST与导入检查](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/contract.py)。
- S8：[折评价和计时](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/rounds.py)。
- S9：[失败回合与锁规则](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/ledger.py)。
- S10：[运行与测试接入](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/run.py)。
- S11：[Codex adapter边界](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/agents/codex.py)。
- S12：[请求队列](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/queue.py)。
- S13：[网络语义与大小统计](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/network.py)。
- S14：[批量执行实现](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/fast.py)。
- S15：[正式release](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/releases/tag/v1.0.0)，实际元数据保存在 RELEASE_METADATA.json。
- S16：[复现范围与数值限制](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/docs/reproducibility.md)。
- S17：[重评分、近似分组与计时](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/src/corewsp/reproduce.py)。
- S18：[原churn第二轮构造](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/blob/996acb066e45753a0e597afefd0709a8b194ee98/examples/churn_rounds/round_02.py)。
