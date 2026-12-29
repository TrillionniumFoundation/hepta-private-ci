# Secondary 固定 η=1：一次 LP 与精确策略资格结果

本轮没有取得 secondary 相对 own root SUBMIT_0 的严格正增益见证。两个实际验证候选（exact active-budget reconstruction 与原 Q40 fallback）都给出 root SUBMIT_0 的完整终端分布，真实增益精确为0。冻结的 η=1 hinge-gain 最优值被夹在

0 ≤ optimum_η1 ≤ U，U·2^64 ∈ [26270,26271]，

保存 display 为 1.424124460467761×10^−15。U 是正的严格有效有理上界，不能写成“精确0”，更不能写成 secondary 全 η 容量为零。

## 本次执行与参照

唯一 durable job：1a2af706f83-d253-2a29c；稳定 request：wsp25-3b67-secondary-capacity-eta1-q1。可信终态 succeeded、exit0、output_complete=true、terminal_publication_confirmed=true，未超时或取消。

RESULT.json：19199 bytes，SHA256 7a1fa35fb58d8392006b6dd4b1029cea2cc54c3f21f001f7c82b196c6746bcf5。

原 E6 只提供原三预算。增益参照始终是 archived_independent law 自己的 root SUBMIT_0（action4），不是 E6，不是 STOP。Root 的 mean 约.2860678232、CVaR=1、calls=1、J约.0260678232；这些数值与原保存 Fraction 绑定。

只优化这个已曝光 source law；没有新 holdout、world、概率拟合、模型 forward、梯度、权重写入或 native 调用。原 primary、共同控制与旧 Farkas 结果没有重跑或改写。

## 精确门与数值提议

一次 highs-ds 返回 status0，107 iterations。这个数值状态本身不作证明。

实际只产生两个候选，少于协议上限4。各候选从明确导出策略做一次完整 PMF 传播，共2次。Exact basis 的1453占用坐标与实际传播一致；两候选各自的全部 flow/Markov 因子化及三预算均通过。最大安全 root 混合系数都精确为1，没有借助混合改善 gain。Q40 fallback 与 exact proposal 的保存最终 policy/PMF 原字节身份相同，但两次完整验证都保留并计费，没有把重复结果称为独立质量证据。

完整计数包括：

- 1次 LP intent、dispatch、return；
- 437条控制边、396节点、792独立终端后验来源绑定；
- 2个候选、2次实际策略 PMF；
- 1453个 exact-basis 与实际 flow 坐标相等；
- 2906个最终 policy-flow 因子化检查；
- 1980条 flow 方程检查；
- 2906列 dual 修复前/后精确检查；
- 2903次保存 rational 解码（含重复引用，不是互不相同的有理数数量）；
- 原 E6 PMF 仅解码一次，root 原两终端原子直接构造一次。

## 上界的真正来源

修复前 dual RHS 约 −8.881784197×10^−18，同时存在约 −2.047151778×10^−16 的列残差；不能拿修复前负数证明无可行解。

令 e=max(0,−min column)。在所有列系数为1的 calls 行乘子上加 e，RHS 加7e。修复后1453列全部非负，最小列为0，得到上述正上界 U。

最终 retained upper=min(结构上界,修复dual)。结构上界约.7139321768，明显大于U，因此本次实际取值确实来自精确修复dual。源码的 upper_from_exact_dual 字段仅表示dual可用；这里依据两个保存值另外确认了实际来源，不把该字段泛化为所有未来实例的来源断言。

全部权重、两套完整列向量、原 exact matrix、原 solver arrays/marginals 和证书已留档。该证书的目标是固定 η 的 J_1，不能把它套到任意 true-CVaR 策略的所有 η。

## 成本和资源

从 SOURCE.run 入口到最终序列化结束，保存 stdout 的 wall 为.8580963260秒，CPU为.6920194670秒。RESULT 写入前口径为.8557851401秒/.6915751760秒；进程自启动至 RESULT 写前的 process CPU 为.722243705秒，另包含入口前 stdlib/launcher 成本。三种口径均保留，不互相替换。

数值模块冷加载 wall约.243185093秒、CPU约.132596712秒；LP本身wall约.054363672秒、CPU约.049481041秒。最大RSS92496KiB。

实际进程 getrlimit：CPU45/50秒、AS1GiB；affinity=[0]、数值线程环境均1。环境为 Python3.14.4 / NumPy2.3.5 / SciPy1.16.3 / HiGHS1.8.0，没有安装或切换后端。

H已提交1CPU/512MiB/nice19/75秒外层请求。H请求、实际RLIMIT与RSS分别记录；没有取得运行中cgroup独立读回，不把请求本身说成全部内核约束的实测证明。

## 对新信息设计的含义

这关闭的是“η=1 子问题尚未做真实资格”的执行空白，未关闭 secondary 全 η 正容量问题。当前只知道一个精确零可行策略，以及该固定 hinge 子问题极小的正上界；没有合格正见证。

因此不能因为历史双 probe 的信号TV越过一个必要信息下界，就进入大规模新世界采样或宣称新信号能带来原严格共同正增益。还需独立解决其他 η 的容量或给出实际正策略。

同时，另行冻结的 observable-context 设计已证明：若两次完整 READ→WAIT→STOP 主动 probe 都计入原总calls≤7，目标只能root终止，再扣确定采集成本后 gain严格负。这是该明确采集/账本合同的解析排除，不是本 LP 结果，也不排除合法既有日志的边际复用或明确改变预算/摊销的新问题。

## 可复核范围

公开包保留原SOURCE/PROOF、结果摘要、dual证书及明确不可执行的去敏协议。完整 source-bound 原私有输入、原 exact matrix/duals/PMFs、所有前缀、原 H 回执和全体输入/输出manifest留在私有归档。缺少这些私有输入不能独立复现实机，本报告不冒称公开源码本身已足够。

这次 before/after 对7个输入、SOURCE、PROOF和PROTOCOL全部逐字匹配。数学结论仍依赖原 source 的条件 T/K、reward/fee/calls 合同；没有泛化到真实市场、原159 actor或现场训练质量。
