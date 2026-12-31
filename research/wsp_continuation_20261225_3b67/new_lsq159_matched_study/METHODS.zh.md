# 方法：learned-only、共同球 LS159 的完整受控比较

## 1. 对象与可编辑范围

固定父工件为 E6 renewal policy，压缩 checkpoint 为 172,222 字节，SHA256 da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d。checkpoint 不是 Laya 交易模型。本实验不改生产服务、交易授权或真实 checkpoint。

实际原接口由 43 个 public features、33 个 mass 分量和 9 个 forecast-bank 分量组成 85 维表示，再经 48 维 tanh 层及四维 head。原 head 三项是 WAIT/READ/REPAIR continuation 分数，第四项是 belief logit。可编辑部分仅三个 continuation 残差行，每行 53 个 F64 参数。53 维由 H48、常数、累计 fee、剩余 tick、风险 shift、风险 scale 组成；encoder、transition tables、合法 mask、deadline、tie 固定；本研究的 wrapper terminal decoder 也固定，但它与原 E6 的 decoder 不同，见§5。

源码入口见 [loader.py](candidate/loader.py)、[graph.py](candidate/graph.py)、[exact.py](candidate/exact.py)。[ASSETS.json](ASSETS.json) 绑定原 source closure 与 checkpoint 身份；本目录不含私有权重载荷。

## 2. 学习信息与分阶段隔离

TRAIN 使用定义白名单 loader，只载入 learned-law 定义、固定 actor 和公共 generator。它不调用会无条件读 truth 的旧 load_context，也不打开独立评价表。两个拟合 worker 只接收一次共同生成并封存的 G、b、c 与约束包；两臂都没有单独调用 teacher、选择新的 occupancy、查询额外 oracle 或更换训练行的权限。

真实阶段顺序为：

1. TRAIN：128 个新 IID 抽样记录，形成完整结构支持、fee 增广节点、原 Actor 特征、共同受限 teacher 标签及 G/b/c。
2. fit_direct 和 fit_adam：同输入、同坐标、同球，各执行一次。
3. SELECTION：64 个新 learned-law IID world；预先固定两臂五尺度菜单，先封菜单再取 entropy。
4. 将每臂唯一候选参数原字及全部选择依据封为 CANDIDATES_FROZEN。
5. TEST：1024 个 IID/OOD 对，每对独立取两个预声明总体的 world；只有候选实际字节/半径/manifest 门通过后，才读取独立 law 原始字节并获取 TEST entropy。

entry 对固定 prior phase receipt 键集、成功状态、来源 pins 做前后复核；ASSETS 本身也在完成前重核。未知 dispatch 只按原 job 查询，不产生新的实验身份。源码见 [entry.py](candidate/entry.py)、[orchestrate.py](candidate/orchestrate.py)、[prepare_request.py](candidate/prepare_request.py)。

这是后取 entropy 的新 generator 抽样，不声称得到一个从未研究过的新 law，也没有完整历史 union 的“全球无重叠”证明。抽到的重复按协议保留，不据结果或 overlap 重抽。TEST 记录显示本次内部重复和与本新研究 prior overlap 均为 0；这不是对所有历史研究的无重叠证明。

## 3. 精确 fee DAG 与受限 teacher

行动为 STOP=0、WAIT=1、READ=2、REPAIR=3、SUBMIT_0=4、SUBMIT_1=5，deadline=6。READ 在完成边界观察当时 hidden sign，目标始终是 deadline 的 sign。teacher 每节点先确认三个 terminal 都合法，再按实际 F64 terminal 分数与最低索引 tie 选一个固定 terminal。teacher 允许该 terminal 和合法 continuation，不用更自由的终端动作偷偷作为可实现标签。

风险 surrogate 阈值 η=1 在任何新 world 前固定；它不是球乘子 λ，也不是全 CVaR 最优阈值。当前 logical call 价 c=1/100。令 f 为 exact accumulated fee，

\[
h_z=(f+z-\eta)_+,\quad
A=1+\tfrac52(h_1-h_{-1}),\quad
1\le A\le6.
\]

U 是 terminal payoff 减五倍 hinge，不含当前 call；V 包含当前及未来 call。固定 terminal 为 b、其实际分数为 t_b，则 continuation a 的理想分数与残差标签为

\[
q_a^*=t_b+\frac{\mathbb E[V_{\rm child}^*]-U_b}{A},
\qquad y_a^*=q_a^*-p_a.
\]

存储目标为 RN64(y*). 当前 call 在相对比较中相消，不再额外重复扣费。根 surrogate NDU 为 V_root−η/4。它是对真实 CVaR J 的下界，不是受三预算约束的最优教师。

TRAIN 另计算全 terminal 的 unrestricted teacher，作为独立计费的诊断，未提供给拟合 worker。其 root 值与 restricted root 值之差只是冻结终端自由度损失，不是 159 参数族的最小表示误差。原 DP、标签及诊断来自 [exact.py](candidate/exact.py)。

## 4. 两臂完全相同的二次型和球

每个训练 world 等权；该 world 内所有合法 continuation 行-动作对等权，名义权重为 1/(128 n_w)。输入行不会按某个候选的 occupancy 再加权。StreamingGram 使用 F64 block accumulation、最终对称化与 ridge 相加，封存的实际 IEEE G/b/c 定义拟合目标：

\[
f(\theta)=\sum_{a=1}^3(\theta_a^\top G_a\theta_a-2b_a^\top\theta_a)+c_0,
\qquad\sum_a\|\theta_a\|^2\le R^2.
\]

R=708199901541993/1125899906842624，ridge=1/65536，认证矩阵下界 m=1/131072。球中心为零残差；没有白化后悄悄更改坐标度量。

**谱解。** 三次 53×53 eigendecomposition，使用同一个 λ 调整三块总范数；预定 96 次二分，最多 64 次上界倍增，不截断特征值。实际结果只用了 0 次倍增。没有模型 backward 或优化梯度更新。

**Adam。** 同一 G/b/c 上 4,096 次一阶更新，β₁=.9、β₂=.999、ε=10⁻⁸、学习率 .01；同球投影、零初始化。以实际 F64 编译目标选最佳 step，严格改善才替换，保留最早 tie。它是同坐标一阶优化，不是整模型 encoder BP。两臂都不再执行 model forward、teacher 或 PMF。

实际参数词被解释为 Fraction，核球可行、λ≥0、G−mI 的 exact LDL 证书。令 r_a=(G_a+λI)θ_a−b_a，则

\[
f(\theta)-f^*
\le\lambda(R^2-\|\theta\|^2)+
\frac{\sum_a\|r_a\|^2}{m+\lambda}.
\]

该式认证完整声明球内的封存编译二次型；不直接认证未舍入逐行 MSE、完整策略的最小 regret 或原 NDU 质量。源码见 [gram.py](candidate/gram.py)、[solve.py](candidate/solve.py)。

## 5. Selection：保持原三预算与严格 J

预定尺度为 0、1/4、1/2、3/4、1。两臂共享一次 canonical zero，因此每 world 为 9 个参数文件加 E6 共 10 个 policy label；总共 640 个实际条件 PMF。对完整 world 分布等权混合后计算 CVaR，不平均逐 world CVaR。

原 source grid 覆盖与 Q48 outward 区间给 mean/risk/calls/J 上下界。可选候选必须 mean 下界≥E6 上界，risk/calls 上界≤E6 下界，并且 J 下界>E6 上界；逐 world 完整 PMF 与 E6 相同只用于精确相等处理，不能给出严格 J 改善。符合条件者按 J 下界最大、最早尺度 tie 选取；无可选项时按冻结规则回退 zero159。

**zero159 不是原 E6 的同义词。** 非 E6 label 使用固定 learned posterior 与风险 terminal shift；E6 使用原 belief head 的 terminal 分数。即使 residual 参数全零，也可能改变动作。因此回退本身不是 E6 安全证明。源码见 [selection.py](candidate/selection.py)、[lazy_eval.py](candidate/lazy_eval.py)。

## 6. TEST：同 world、同 law、五比较与成对二阶矩

四个 label 是 E6、zero159、selected direct、selected Adam。每个 world 在 learned 与 independent 两个固定 law 下分别计算完整 PMF，共 2,048×4×2=16,384 次。策略选择始终只读 learned posterior，不读取评价 law 身份；独立 law 只决定环境转移及 terminal payoff 分布。

五比较为 D−E6、D−zero、A−E6、A−zero、D−A。每个 law 分别给 IID、OOD、pooled 三 cohort，共 30 行。pooled 对每对使用同一 pooled η/grid 的两个 functional 先平均，再更新一次矩；平方包含交叉项。每 cohort 的独立观察数均为 1,024，不把两个 half 或精确 PMF atom 当成额外独立样本。

固定 candidate η=1，parent 使用覆盖所有合法政策 payoff/fee 的 grid；grid penalty=2⁻³⁸。15,150 个单侧 LCB 坐标，family failure α=1/20，log upper=14。它不同于 CVaR tail mass=1/20。原六项 primary 是两个 law 下 pooled 的 D 相对 E6、zero、A：mean/risk/calls 的改善 LCB 非负且 J 改善 LCB 严格为正。

描述性 24 行表使用完整 world mixture 的 CVaR 区间，不是 population CI。其 pooled CVaR 也不能用 IID/OOD 的 CVaR 平均替代。完整定义见 [pair_gate.py](candidate/pair_gate.py)、[describe.py](candidate/describe.py) 和原 [PROTOCOL.json](PROTOCOL.json)。

## 7. 数值与资源范围

实际环境为 Python3.11.15、NumPy2.3.5、OpenBLAS0.3.30/SkylakeX、单线程，任务私有 threadpoolctl3.6.0 的原字 SHA 被入口强制核对。原 q1 因缺该依赖在资格层失败；v2 固定依赖并保留原失败。真实阶段使用同一已记录 profile。

最新执行前官方 Colab/Kaggle discovery 记录为 0 ready：3 Colab AUTH_KEYRING_LOCKED、3 Kaggle HTTP_ERROR；未登录、改凭据或分配资源。已批准在 ROG 的隔离任务目录执行。每阶段声明 1 CPU、nice19、AS2GiB；拟合 MemoryMax512MiB，selection/test 1GiB。TEST 原 CPU1800/1810、alarm2400、outer2520、输出640MiB。entry 实际记录进程限额和 RSS；未把提交的 MemoryMax 冒充独立观测的运行中 cgroup enforcement。

所有阶段输出封存后按原字 before/after 验证。测试 source hash、参数原字、阈值、样本数及失败定义在完成后未更改；后续诊断只读取已保存数据。
