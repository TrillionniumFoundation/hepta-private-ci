# v6：保留原终端语义的安全动作间隔权重编辑

## 研究问题与固定边界

这次实验从真实 E6 的原始 147 个 F64 参数入手：`w2[:3,:48]` 和 `b2[:3]`。完整网络共有 4,324 个词，其余 4,177 个词保持逐位相同。状态表示、第四个 Belief 输出、合法动作 mask、终端分数与首个最大值规则均保持原样。零编辑必须保持完整原 gzip 字节；非零编辑的预算使用每个保存后词与原词之间的精确有理差，而不是先做浮点相减。

本研究没有承诺修复 147 参数空间以外的表达能力。原 E6 的费用输入列为零，改最后一层不能恢复已经丢失的费用信息；相同隐藏表示但不同累积费用可能要求不同动作。我们对这些别名状态取安全动作交集。共同的原动作总在交集中，因此交集不会空，但可能只剩原动作。这个结论表示特定充分约束下缺少改进自由度，并不等价于证明整个模型或所有 147 参数都无解。

最新已核对上游为 `da9e4800954dba524804a4e5ad93ca60c29af66e`。此前的共享三偏置前沿、1,024 留出研究和 `ndu_antichain_plan_v1` 不作为新方法的测试数据。本轮使用新的 TRAIN 和 selection 种子；新的 test 熵只在候选封存、完整原 checkpoint 物化之后产生。旧 TRAIN 仅用于事前功能与成本资格，未拟合新候选。

## 从原全局目标到可检验的安全条件

保留原目标

\[
J(\pi)=\mathbb E_\pi R-\tfrac14\operatorname{CVaR}_{.95}(-R)-\tfrac1{100}\mathbb E_\pi N,
\]

其中 R 已扣除环境费用，N 包括终止动作在内的每次调用。定义

\[
F_\eta(\pi)=\mathbb E_\pi[R-5(-R-\eta)_+]-\tfrac1{100}\mathbb E_\pi N-\tfrac14\eta.
\]

则 `J = max_eta F_eta`。对整组世界按相同权重混合原策略的 PMF，选择一个全局 baseline CVaR 最优阈值 eta0，使 `J(pi0)=F_eta0(pi0)`。不可分别优化各世界的 eta 后再平均 CVaR。

在包含精确累积费用的有限 DAG 上，Q0 表示执行首动作后继续使用原策略的价值，而不是可任意调整后续动作的 oracle。记 `A0(s,a)=Q0(s,a)-V0(s)`。相同转移律、终端收益和调用费下，有精确恒等式

\[
F_{\eta_0}(\pi)-F_{\eta_0}(\pi_0)
=\sum_w \omega_w\sum_s d_{\pi,w}(s)A_{0,w}(s,\pi(s)).
\]

占用量必须来自候选策略。只约束旧策略访问过的状态不能保证候选到达的新状态安全。若所有候选可达状态上的优势非负，则固定有限混合的 J 不下降；要有严格改进还需正候选占用下的严格优势。这不是对未见世界、总体或真实市场的保证。

根代理的独立精确推导和枚举资格位于已发布 commit `d41e7663870ad0cdebbdacc98a1d11986b31911c` 的 `root_theory`：包括 145 对策略的路径枚举/反向 DP 恒等式、旧占用反例、逐世界 eta 反例、费用别名和 tie 顺序；统一对偶式另外通过 3,328 组有理组合与三个 tight 例。该证明不依赖本轮优化器返回 success。

## 别名类、安全包络与四个固定 witness

用隐藏 49 维特征的字节、mask 和三个固定终端分数的字节定义别名类。三个 continuation 动作是 WAIT=1、READ=2、REPAIR=3；STOP=0、SUBMIT_0=4、SUBMIT_1=5。只把原终端解码器实际可选的终端 winner 加入有效动作集。按每个类的全部费用增广状态取安全动作交集。

原动作 a0 对每个 unsafe 动作 b 的原分数差为 gap。施加仿射约束

\[
q_{a_0}(s;\delta)-q_b(s;\delta)\ge \tfrac12\mathrm{gap}.
\]

零编辑满足这些约束。对原 gap=0 的情况，原 a0 的索引更早；实数首 argmax 保持安全。这是安全动作集合的一个保守凸充分子集，不强制某个 oracle 动作，也不声称覆盖所有安全权重。

TRAIN 上按 WAIT、READ、REPAIR、terminal 四类各选至多一个 witness。候选必须在完整类安全交集中，并有正原占用加权优势。先选择包含 root 的候选；再按精确优势最大、首世界/状态/动作的固定顺序选。缺类保留明确零编辑臂。witness 动作相对所有其他有效动作要求额外 `1/4096` 间隔。

仿射分数只是规划近似。F64 矩阵乘法、加法顺序和权重保存舍入可以改变排序。最终动作只能由写回后的原 Actor 决定；逐状态计算实际动作的安全性和完整 PMF，不能以优化间隔或残差分数替代。

## 三方法同题与两个消融

每个 witness 的主问题为

\[
\min_{\|\delta\|\le R}
f(\delta)=\frac{\lambda}{2}\|\delta\|^2+
\frac12\sum_i[b_i-a_i^\top\delta]_+^2,
\]

其中 `lambda=1/65536`，`R=708199901541993/1125899906842624`，这是半径 R，不是 R 平方。每个去重的类/unsafe 对与每个 anchor 比较都权重 1，不按组或行数归一。

| 方法 | 固定计算规则 | 相同项 |
|---|---|---|
| Direct | 最多 64 次活动二次子问题；共享球乘子 96 次二分；完整分段二次线搜索 | 相同 A、b、147 支持、R、初始零点和 f |
| Head-Adam | 4,096 步，lr=1/64，beta=.9/.999，epsilon=1e-8；返回最小 f，首同分 | 同上 |
| APG | 4,096 步、最多 32 回溯、重启；返回最小 f，首同分 | 同上 |

Direct 使用凸求解器内的解析一阶/二阶量。它没有对网络反向传播或训练 trunk，但不被描述为完全不使用导数。数值 proposal 球缩至 `R*(1-2^-40)`；最终保存差值与证明仍使用原 R。

统一报告 exact rational Fenchel 对偶下界。任取 y>=0、tau>=0，

\[
D=b^\top y-\tfrac12\|y\|^2-
\frac{\|A^\top y\|^2}{2(\lambda+\tau)}-\tfrac\tau2R^2\le f_*.
\]

requested delta 和真实保存后差值分别报告 primal、下界与 gap。对偶式认证的是编译后的有限 F64 系数凸问题，不是 J 的全局最优性。

两个 Direct 消融仍使用同四个 TRAIN witness、同 147 支持和预算：一个删除全部 safety rows，另一个只用原正占用状态重新取交集。后者必须排除未访问的别名成员，不能偷偷保留它们产生的限制。20 个原始臂全部保留。selection 不为消融另挑 witness，而由主 Direct 选中的 witness 固定继承；不存在的候选保持 unavailable。

## 数据预算、门控与失败处理

新 TRAIN=32，selection=16。TRAIN 实际 Actor 验证预先拆成 2×16；各片只使用 compile 阶段整组 32 的 eta，保存完整 PMF 和局部支持恒等式。合并后再计算整组 pooled CVaR/J 与门，不平均片的 CVaR/J。主方法只在 TRAIN 和 selection 全状态安全且精确 pooled J 严格优于原模型时有资格，按 selection J 最大、固定 witness 顺序选择；否则返回原 E6。

封存后完整原 E6 加载 nominal law，用同一个 recipe 真实写回原完整 gzip，核对已封存的 147 个保存词和所有其他字段。测试有 E6、zero147、三个主选择与两个继承消融，共七个逻辑标签、至多六个不同 Actor。若五个选择的完整 checkpoint 与 staging 都逐字等于原 E6，且零编辑证明成立，则在产生 test 熵前返回精确无差异结果；这不代表算法的一般等价性，所有拟合、TRAIN 和 selection 负结果仍保留。

否则固定执行 32×32=1,024 个新 IID public worlds。每个 world 用同一 actual Actor 动作，在 learned 与 independent law 上分别计算完整条件 PMF。不得因中途结果缩小样本、换菜单或重选。之后所有安全证书块只读已保存图和动作，不新增 Actor 或随机世界。

研究 staging 的最终门：两条 law 都必须满足 candidate-reachable safety 和经向外舍入证明的经验 pooled J 非劣。mean、CVaR 和 calls 全部报告，不把每个分量非退化当作 J 最大化的定义。失败只把研究 staging 恢复为 before snapshot 的整原 gzip；immutable 候选和失败指标不删除。无生产采用。

## 1,024 世界的精确点值边界与统计范围

每世界 PMF 为精确 Fraction。跨 1,024 个条件分布的完整通分可能产生巨大分母，故每个原子概率向外舍入到固定 `2^-128` 网格，不重新归一。负收益均值计算反转概率端点。对每个 loss 原子 eta 计算

\[
H_\eta=\eta+20\sum p(L-\eta)_+.
\]

逐 eta 的下界最小值和上界最小值包住真实全局 CVaR。eta_test 选 `H_upper` 的最小值，首同分；它不是声称精确最优阈值。baseline 的 J 与该支持的差上界为四分之一 CVaR 区间宽度。所有全局支持差证明扣除这一界。

若 a 是平均正概率原子数、u=`2^-128`，宽度界分别为 mean≤3au、CVaR≤80au、calls≤u、J≤(23a+.01)u。配对均值和调用量直接对每 world 的差值向外包围；CVaR 差保留共享 baseline。这里的区间是数值边界，不是总体置信区间。

主要比较是 independent-law 的 selected Direct−selected Adam 的 J。另报告 Direct−APG、五个选择−E6、Direct−两个消融。4,000 次 whole-world paired bootstrap 对所有臂与 law 使用相同计数；每次重新混合全部 PMF 并重算 CVaR，而不是平均每世界风险或固定经验 eta。报告 pointwise approximate percentile95，条件于冻结 fit/selection。36 个 mean/calls 坐标另给 family error .05 的同时 Hoeffding 界；没有多候选 J 的同时覆盖或训练随机性置信声明。

纯合成资格已检查：分片恒等式及错误重新选 eta 负控、未访问 alias 消融、10 组固定重采样指标和 exact PMF 对照。混合 CVaR=2 的例子，其平均条件 CVaR=0.1，直接排除了两种混用。全部无新科学 fit 或 holdout。

## 有界执行与工件接口

每阶段独立硬限 CPU soft/hard=45/46 秒、wall=60 秒、AS=1 GiB、单文件≤4 MiB。输入 1–16 个，总≤8 MiB。`stage_entry.py` 在导入 NumPy 前设 BLAS/OpenMP 单线程，再实测线程池；所有阶段绑定 compile 环境，包含 Python/NumPy/SciPy/zlib。原始 `source_entry.py`、每个源码、输入、候选、上游 receipt 均 hash 绑定，独占创建输出，不原地覆盖。

`prepare_protocol.py` 只做源码 pin、MODEL 身份和 TRAIN/selection 种子封存，不生成世界。`prepare_packet.py` 只打包已经声明的逻辑文件，需要 root 提供 Git 预注册 commit、逐字远端 readback 和当前资源 readiness 收据。公开源和协议先于一切科学阶段。计算优先真实官方 Colab；不可用时必须明确为获授权有界 ROG fallback，不能把文件 staging 说成云科学计算。

每阶段输出 `results/STAGE_OUTPUTS.zip` 与 `results/STAGE_COMPLETE.json`。后者包含完整新/变更文件成员 hash、输入快照、源、request、实际 runtime 和成本。fit 按 family/anchor 分开，test/support 按固定块分开。超时、资源或身份失败记作未完成，不改半径、步数、世界数或方法去补成已完成。成本报告分别列 compile、求解、exact 证书、Actor、selection、test 和聚合统计；solver-only 时间不能当作端到端节约。
